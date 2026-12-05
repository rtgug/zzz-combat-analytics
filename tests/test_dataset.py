"""数据集生成测试：列契约、分组、缺失值形态与反超点回归（01 §8、03 §13）。"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from src.etl import DATA_DIR, load_environment_grid, load_perturbations, load_team_recipes
from src.schema import EnvironmentGrid
from src.sim.dataset import (
    DATASET_COLUMNS,
    digest_param_tables,
    generate_dataset,
    outlier_flags,
)


def mini_grid(
    base: EnvironmentGrid,
    *,
    defs: tuple[float, ...] = (952.8, 1200.0),
    res: tuple[str, ...] = ("neutral",),
    weather: tuple[str, ...] = ("none",),
) -> EnvironmentGrid:
    """从真实网格里切一个小矩形，测试用（网格里没有邦布维度）。"""
    return EnvironmentGrid(
        schema_version=base.schema_version,
        updated_on=base.updated_on,
        enemy_def_levels=defs,
        daze_threshold=base.daze_threshold,
        stun_duration_sec=base.stun_duration_sec,
        res_profiles=tuple(item for item in base.res_profiles if item.profile_id in res),
        weathers=tuple(item for item in base.weathers if item.weather_id in weather),
    )


def _read(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = [dict(row) for row in reader]
        return list(reader.fieldnames or []), rows


@pytest.fixture(scope="module")
def dataset(tmp_path_factory) -> tuple[Path, dict]:
    out = tmp_path_factory.mktemp("dataset")
    recipes = load_team_recipes(variants="all")
    grid = mini_grid(load_environment_grid())
    digest = digest_param_tables(
        tuple(path for path in (DATA_DIR / "params").glob("*") if path.is_file())
    )
    summary = generate_dataset(
        recipes=recipes,
        grid=grid,
        perturbations=load_perturbations(),
        out_dir=out,
        param_digest=digest,
    )
    return out, summary.model_dump()


def test_row_and_group_counts(dataset) -> None:
    out, summary = dataset
    # 10 个队伍配置（5 队 × 专属/不带邦布）× 2 档敌防
    assert summary["groups"] == 16 * 2
    assert len(summary["team_configs"]) == 16
    assert summary["perturbations"] == ("p0", "p1", "p2")
    assert summary["rows"] == summary["groups"] * 3 * 3  # × 3 盘 × 3 扰动
    _, rows = _read(out / "samples.csv")
    assert len(rows) == summary["rows"]
    assert len({row["sample_id"] for row in rows}) == len(rows)
    assert len({row["base_recipe_id"] for row in rows}) == summary["groups"]


def test_columns_match_contract(dataset) -> None:
    out, _ = dataset
    header, rows = _read(out / "samples.csv")
    assert tuple(header) == DATASET_COLUMNS
    assert all(set(row) == set(DATASET_COLUMNS) for row in rows)
    for forbidden in ("total_dmg",):
        assert forbidden not in header


def test_first_stun_is_empty_only_for_anomaly_team(dataset) -> None:
    """03 §3.1：未触发失衡写空串；只有三异常队应当为空。"""
    out, _ = dataset
    _, rows = _read(out / "samples.csv")
    for row in rows:
        if row["team_id"] == "t_remielle":
            assert row["first_stun_sec"] == ""
        else:
            assert row["first_stun_sec"] != ""


def test_labels_are_group_consistent(dataset) -> None:
    out, _ = dataset
    _, rows = _read(out / "samples.csv")
    groups: dict[tuple[str, str], list[dict[str, str]]] = {}
    for row in rows:
        groups.setdefault((row["base_recipe_id"], row["perturbation_id"]), []).append(row)
    for group in groups.values():
        assert len(group) == 3
        best = max(group, key=lambda row: float(row["cycle_dps"]))
        for row in group:
            assert row["best_slot5"] == best["disc5_choice"]
            share_sum = float(row["direct_share"]) + float(row["anomaly_share"])
            assert share_sum == pytest.approx(1.0, abs=1e-5)
    best_rows = [
        row
        for group in groups.values()
        for row in group
        if row["dps_gap_vs_best"] == "0.0"
    ]
    assert len(best_rows) == len(groups)


def test_run_meta_is_written(dataset) -> None:
    out, summary = dataset
    meta = json.loads((out / "run_meta.json").read_text(encoding="utf-8"))
    assert meta["rows"] == summary["rows"]
    assert meta["param_digest"] == summary["param_digest"]
    assert meta["teams"] == list(summary["teams"])
    assert meta["disc5_choices"] == ["atk_pct", "elem", "pen"]
    assert meta["perturbations"] == ["p0", "p1", "p2"]


def test_crossover_lands_between_953_and_1200(dataset) -> None:
    """03 §13 的硬指标：953 属伤领先、1200 穿透反超（02 §13 的排序一致性）。"""
    out, _ = dataset
    _, rows = _read(out / "samples.csv")
    for team_id in ("t_miyabi", "t_ye", "t_remielle", "t_wanchang"):
        by_def: dict[str, dict[str, float]] = {}
        for row in rows:
            if row["team_id"] != team_id or row["perturbation_id"] != "p0":
                continue
            by_def.setdefault(row["enemy_def"], {})[row["disc5_choice"]] = float(row["cycle_dps"])
        low = by_def["952.8"]
        high = by_def["1200.0"]
        assert max(low, key=low.get) == "elem", team_id
        assert max(high, key=high.get) == "pen", team_id


def test_rupture_team_never_prefers_penetration(dataset) -> None:
    """命破完全跳过防御区（02 §3.2），所以穿透盘永远不该赢。"""
    out, _ = dataset
    _, rows = _read(out / "samples.csv")
    for row in rows:
        if row["team_id"] == "t_yixuan":
            assert row["best_slot5"] != "pen"

def test_perturbation_moves_features_and_labels(dataset) -> None:
    """01 §7：扰动必须同时改变特征与标签，不能只给标签加噪声。"""
    out, _ = dataset
    _, rows = _read(out / "samples.csv")
    picked: dict[str, dict[str, str]] = {}
    for row in rows:
        if (
            row["team_id"] == "t_miyabi"
            and row["enemy_def"] == "952.8"
            and row["disc5_choice"] == "elem"
            and row["res_physical"] == "0.0"
            and row["weather_id"] == "none"
            and row["bangboo_id"] == "b_butler"
        ):
            picked[row["perturbation_id"]] = row
    assert set(picked) == {"p0", "p1", "p2"}
    quiet, medium, heavy = picked["p0"], picked["p1"], picked["p2"]

    # 特征侧：增益覆盖率、轴损、站场时间占比都要动
    assert float(heavy["buff_uptime_mean"]) < float(quiet["buff_uptime_mean"])
    assert float(heavy["dmg_bonus"]) < float(quiet["dmg_bonus"])
    assert float(heavy["atk_pct"]) < float(quiet["atk_pct"])
    assert float(quiet["dead_time_sec"]) == 0.0
    assert float(heavy["dead_time_sec"]) > float(medium["dead_time_sec"]) > 0.0
    assert float(heavy["field_time_share_carry"]) < float(quiet["field_time_share_carry"])

    # 标签侧：同样的盘，DPS 与 cycle_sec 都要跟着动
    assert float(heavy["cycle_dps"]) < float(medium["cycle_dps"]) < float(quiet["cycle_dps"])
    assert float(heavy["cycle_sec"]) > float(quiet["cycle_sec"])


def test_bangboo_is_a_team_config_column(dataset) -> None:
    """bangboo_id 来自队伍配置档：每队一条专属、一条空串（不带邦布），各占一半行。"""
    out, summary = dataset
    _, rows = _read(out / "samples.csv")
    by_team: dict[str, set[str]] = {}
    for row in rows:
        by_team.setdefault(row["team_id"], set()).add(row["bangboo_id"])
    for team_id, ids in by_team.items():
        assert len(ids) == 2, team_id
        assert "" in ids, team_id
        assert len([item for item in ids if item]) == 1, team_id
    # 带邦布与不带邦布是两组不同的底稿（不会并成一组）
    recipes = {row["base_recipe_id"] for row in rows}
    assert len(recipes) == summary["groups"]
    assert set(summary["bangboos"]) == {
        "",
        "b_belion",
        "b_butler",
        "b_prism",
        "b_rocketboo",
        "b_sleepwalker",
        "b_snap",
    }


def test_sample_ids_include_perturbation(dataset) -> None:
    out, _ = dataset
    _, rows = _read(out / "samples.csv")
    assert len({row["sample_id"] for row in rows}) == len(rows)
    same_disc = [
        row for row in rows if row["team_id"] == "t_miyabi" and row["disc5_choice"] == "elem"
    ]
    assert len({row["sample_id"] for row in same_disc}) == len(same_disc)

def test_outlier_column_exists_and_is_binary(dataset) -> None:
    """03 §3.1：IQR/3σ 标记 is_outlier，保留样本；被标记比例应低于 5%。"""
    out, _ = dataset
    header, rows = _read(out / "samples.csv")
    assert "is_outlier" in header
    values = {row["is_outlier"] for row in rows}
    assert values <= {"0", "1"}
    flagged = sum(int(row["is_outlier"]) for row in rows)
    assert flagged / len(rows) < 0.05


def test_outlier_detector_flags_planted_extreme() -> None:
    """把一条样本放大 100 倍，3σ 规则必须恰好标出它。"""
    dps = [100.0] * 19 + [10000.0]
    teams = ["t"] * 20
    flags = outlier_flags(teams, dps)
    assert flags == [0] * 19 + [1]


def test_outlier_detector_is_team_scoped() -> None:
    """跨队伍的量级差不该被判成离群：每队内部各自标准化。"""
    teams = ["a"] * 10 + ["b"] * 10
    dps = [1000.0 + index for index in range(10)] + [30000.0 + index for index in range(10)]
    assert sum(outlier_flags(teams, dps)) == 0


def test_outlier_detector_rejects_length_mismatch() -> None:
    with pytest.raises(ValueError, match="长度不一致"):
        outlier_flags(["a", "b"], [1.0])
