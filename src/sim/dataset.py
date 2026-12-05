"""数据集生成：TeamRecipe × 环境网格 → 样本表（对应 01 §7、§8）。

一层循环 = 一个**队伍配置档**（含邦布）× 一个环境格子 × 三种 5 号盘；每个底稿产出三行，
`best_slot5` / `dps_gap_vs_best` 由组内比较得到，所以行必须成组写入。

邦布在**队伍配置**上（02 §9.1）：10 个配置 × 42 个环境 = 420 底稿（重构前的 5 队 × 84 环境等价）。
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from src.schema import EnemyEnv, EnvironmentGrid, Perturbation, SampleRow, StageEnv, TeamRecipe

from .sample import BaseRecipe, build_sample_rows

#: 样本表的列（顺序即契约；改这里必须同步 01 §8 与 tests/test_dataset.py）
DATASET_COLUMNS: tuple[str, ...] = (
    "sample_id",
    "base_recipe_id",
    "team_id",
    "carry_id",
    "rotation_id",
    "disc5_choice",
    "perturbation_id",
    "dodge_count",
    "hit_taken",
    "atk_panel",
    "atk_pct",
    "crit_rate",
    "crit_dmg",
    "pen_ratio",
    "pen_flat",
    "dmg_bonus",
    "hp_panel",
    "anomaly_mastery",
    "anomaly_proficiency",
    "impact",
    "energy_regen",
    "sheer_force",
    "field_time_share_carry",
    "dead_time_sec",
    "buff_uptime_mean",
    "disorder_freq_per_cycle",
    "ult_count",
    "effective_element",
    "enemy_def",
    "res_physical",
    "res_fire",
    "res_ice",
    "res_electric",
    "res_ether",
    "res_wind",
    "res_lumiflux",
    "daze_threshold",
    "stun_duration_sec",
    "weather_id",
    "bangboo_id",
    "cycle_dps",
    "cycle_sec",
    "first_stun_sec",
    "direct_share",
    "anomaly_share",
    "best_slot5",
    "dps_gap_vs_best",
    "is_outlier",
    "source_commit",
    "sim_version",
    "seed",
    "schema_version",
    "generator",
)


class DatasetSummary(BaseModel):
    """一次生成的清单，落 `run_meta.json`。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rows: int
    groups: int
    teams: tuple[str, ...]
    #: 队伍配置档（`team_id#bangboo_id`，不带邦布写 none），每次生成 10 条
    team_configs: tuple[str, ...]
    enemy_def_levels: tuple[float, ...]
    res_profiles: tuple[str, ...]
    weathers: tuple[str, ...]
    bangboos: tuple[str, ...]
    disc5_choices: tuple[str, ...]
    perturbations: tuple[str, ...]
    param_digest: str
    samples_csv: str


def environment_cells(grid: EnvironmentGrid) -> tuple[tuple[EnemyEnv, StageEnv], ...]:
    """把网格展开成 (敌人, 场地) 的笛卡尔积；顺序固定，保证可复算。

    网格里**没有邦布**（02 §9.1）：它属于队伍配置档，由 `TeamRecipe.team.bangboo` 带进来。
    """
    cells: list[tuple[EnemyEnv, StageEnv]] = []
    for level in grid.enemy_def_levels:
        for profile in grid.res_profiles:
            for weather in grid.weathers:
                enemy_id = f"boss_{level:.1f}_{profile.profile_id}_{weather.weather_id}"
                enemy = EnemyEnv(
                    enemy_id=enemy_id,
                    enemy_def=level,
                    res=dict(profile.res),
                    daze_threshold=grid.daze_threshold,
                    stun_duration_sec=grid.stun_duration_sec,
                    weather_id=weather.weather_id,
                )
                cells.append((enemy, StageEnv(weather=weather)))
    return tuple(cells)


def generate_dataset(
    *,
    recipes: tuple[TeamRecipe, ...],
    grid: EnvironmentGrid,
    perturbations: tuple[Perturbation, ...],
    out_dir: Path | str,
    param_digest: str = "",
) -> DatasetSummary:
    """跑完整个环境矩阵，写 `samples.csv` 与 `run_meta.json`。"""
    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    cells = environment_cells(grid)

    rows: list[SampleRow] = []
    groups = 0
    for recipe in recipes:
        for enemy, stage in cells:
            base = BaseRecipe(
                team=recipe.team,
                agents=recipe.agents,
                loadouts=recipe.loadouts,
                enemy=enemy,
                rotation=recipe.rotation,
                stage=stage,
                buff=recipe.buff,
            )
            rows.extend(build_sample_rows(base, perturbations))
            groups += 1

    flag_values = outlier_flags(
        [row.scenario.team.team_id for row in rows],
        [row.labels.cycle_dps for row in rows],
    )
    flags = {row.sample_id: flag for row, flag in zip(rows, flag_values)}
    csv_path = output / "samples.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(DATASET_COLUMNS))
        writer.writeheader()
        for row in rows:
            writer.writerow(row_to_record(row, flags.get(row.sample_id, 0)))

    summary = DatasetSummary(
        rows=len(rows),
        groups=groups,
        teams=tuple(dict.fromkeys(recipe.team.team_id for recipe in recipes)),
        team_configs=tuple(recipe.team.team_config_id for recipe in recipes),
        enemy_def_levels=grid.enemy_def_levels,
        res_profiles=tuple(profile.profile_id for profile in grid.res_profiles),
        weathers=tuple(weather.weather_id for weather in grid.weathers),
        #: 用到的邦布（空串 = 不带邦布），按队伍配置档统计，不再来自环境网格
        bangboos=tuple(
            sorted(
                {
                    recipe.team.bangboo.bangboo_id
                    if recipe.team.bangboo is not None
                    else ""
                    for recipe in recipes
                }
            )
        ),
        disc5_choices=tuple(sorted({row.scenario.disc5_choice.value for row in rows})),
        perturbations=tuple(item.perturbation_id for item in perturbations),
        param_digest=param_digest,
        samples_csv=str(csv_path),
    )
    (output / "run_meta.json").write_text(
        json.dumps(summary.model_dump(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary


def row_to_record(row: SampleRow, is_outlier: int = 0) -> dict[str, float | str]:
    """把一行样本摊平成表格记录。`first_stun_sec` 为 None 时写空串（03 §3.1 的缺失形态）。"""
    features = row.features
    labels = row.labels
    record: dict[str, float | str] = {
        "sample_id": row.sample_id,
        "base_recipe_id": row.base_recipe_id,
        "team_id": row.scenario.team.team_id,
        "carry_id": row.scenario.team.carry_id,
        "rotation_id": row.scenario.team.rotation_id,
        "disc5_choice": row.scenario.disc5_choice.value,
        "perturbation_id": row.scenario.perturbation.perturbation_id,
        "dodge_count": row.scenario.perturbation.dodge_count,
        "hit_taken": row.scenario.perturbation.hit_taken,
        "atk_panel": features.atk_panel,
        "atk_pct": features.atk_pct,
        "crit_rate": features.crit_rate,
        "crit_dmg": features.crit_dmg,
        "pen_ratio": features.pen_ratio,
        "pen_flat": features.pen_flat,
        "dmg_bonus": features.dmg_bonus,
        "hp_panel": features.hp_panel,
        "anomaly_mastery": features.anomaly_mastery,
        "anomaly_proficiency": features.anomaly_proficiency,
        "impact": features.impact,
        "energy_regen": features.energy_regen,
        "sheer_force": features.sheer_force,
        "field_time_share_carry": features.field_time_share_carry,
        "dead_time_sec": features.dead_time_sec,
        "buff_uptime_mean": features.buff_uptime_mean,
        "disorder_freq_per_cycle": features.disorder_freq_per_cycle,
        "ult_count": features.ult_count,
        "effective_element": features.effective_element.value,
        "enemy_def": features.enemy_def,
        "daze_threshold": features.daze_threshold,
        "stun_duration_sec": features.stun_duration_sec,
        "weather_id": features.weather_id,
        "bangboo_id": features.bangboo_id,
        "cycle_dps": labels.cycle_dps,
        "cycle_sec": labels.cycle_sec,
        "first_stun_sec": "" if labels.first_stun_sec is None else labels.first_stun_sec,
        "direct_share": labels.direct_share,
        "anomaly_share": labels.anomaly_share,
        "best_slot5": labels.best_slot5.value,
        "dps_gap_vs_best": labels.dps_gap_vs_best,
        "is_outlier": is_outlier,
        "source_commit": row.provenance.source_commit,
        "sim_version": row.provenance.sim_version,
        "seed": row.provenance.seed,
        "schema_version": row.provenance.schema_version,
        "generator": row.provenance.generator,
    }
    for element, value in features.res.items():
        record[f"res_{element.value}"] = value
    for element in ("physical", "fire", "ice", "electric", "ether", "wind", "lumiflux"):
        record.setdefault(f"res_{element}", 0.0)
    # 落盘保留 6 位小数（01 §5.4），避免 0.29000000000000004 这种浮点尾数进表
    return {
        column: round(record[column], 6)
        if isinstance(record[column], float)
        else record[column]
        for column in DATASET_COLUMNS
    }


def digest_param_tables(paths: tuple[Path, ...]) -> str:
    """参数表/排轴/场景的联合哈希，写进 run_meta 用于回查版本。"""
    digest = hashlib.sha1()
    for path in sorted(paths):
        digest.update(path.name.encode("utf-8"))
        digest.update(hashlib.sha1(path.read_bytes()).hexdigest().encode("utf-8"))
    return digest.hexdigest()

#: 离群判定阈值：|z| > 3（03 §3.1 的 3σ 规则）
OUTLIER_SIGMA = 3.0


def outlier_flags(team_ids: list[str], dps: list[float]) -> list[int]:
    """队伍内对 log1p(cycle_dps) 做 3σ 判定；只标记、不删样本（03 §3.1）。

    DPS 跨队伍差一个数量级，所以先按队伍分组、再取对数，避免把「强队」整队判成离群。
    返回与输入等长的 0/1 列表。
    """
    if len(team_ids) != len(dps):
        raise ValueError(f"长度不一致：{len(team_ids)} vs {len(dps)}")
    by_team: dict[str, list[float]] = {}
    for team_id, value in zip(team_ids, dps):
        by_team.setdefault(team_id, []).append(math.log1p(value))
    stats: dict[str, tuple[float, float]] = {}
    for team_id, values in by_team.items():
        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / len(values)
        stats[team_id] = (mean, math.sqrt(variance) or 1.0)
    flags: list[int] = []
    for team_id, value in zip(team_ids, dps):
        mean, sd = stats[team_id]
        z = (math.log1p(value) - mean) / sd
        flags.append(int(abs(z) > OUTLIER_SIGMA))
    return flags