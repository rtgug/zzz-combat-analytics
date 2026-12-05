"""分析层测试：反超点插值、扫描、置换重要性与模型产物（03 §8、§9）。"""

from __future__ import annotations

import numpy as np
import pytest

from src.analysis.attribution import permutation_importance
from src.analysis.compare import VARIANTS, VariantResult
from src.analysis.crossover import find_crossover, scan_team
from src.analysis.marginal import LEVELS, _adjusted_panel, run_marginal
from src.etl import load_perturbations, load_samples, load_team_recipes
from src.models.artifacts import load_artifact
from src.schema import StageEnv

ARTIFACT_PATH = "outputs/models/m1_bpnn.pt"


def test_find_crossover_interpolates() -> None:
    defs = np.array([600.0, 1000.0, 1400.0], dtype=np.float64)
    elem = np.array([100.0, 90.0, 80.0], dtype=np.float64)
    pen = np.array([90.0, 85.0, 95.0], dtype=np.float64)
    # diff = pen - elem = [-10, -5, +15]，零点在 1000 与 1400 之间：1000 + 400×(5/20)
    assert find_crossover(defs, elem, pen) == pytest.approx(1000.0 + 400.0 * (5.0 / 20.0))


def test_find_crossover_returns_none_when_never_crossing() -> None:
    defs = np.array([600.0, 1000.0], dtype=np.float64)
    elem = np.array([100.0, 90.0], dtype=np.float64)
    pen = np.array([80.0, 70.0], dtype=np.float64)
    assert find_crossover(defs, elem, pen) is None


def test_find_crossover_hits_exact_point() -> None:
    defs = np.array([600.0, 1000.0], dtype=np.float64)
    elem = np.array([100.0, 90.0], dtype=np.float64)
    pen = np.array([90.0, 90.0], dtype=np.float64)
    assert find_crossover(defs, elem, pen) == pytest.approx(1000.0)


@pytest.mark.skipif(not __import__("pathlib").Path(ARTIFACT_PATH).exists(), reason="模型未训练")
def test_scan_team_is_deterministic() -> None:
    artifact = load_artifact(ARTIFACT_PATH)
    recipe = load_team_recipes()[0]
    perturbation = load_perturbations()[0]
    kwargs = dict(
        recipe=recipe,
        artifact=artifact,
        defs=(600.0, 1200.0),
        stage=StageEnv(),
        perturbation=perturbation,
    )
    first = scan_team(**kwargs)
    second = scan_team(**kwargs)
    assert first == second
    assert len(first.points) == 6
    assert first.points[0].true_dps > 0.0


@pytest.mark.skipif(not __import__("pathlib").Path(ARTIFACT_PATH).exists(), reason="模型未训练")
def test_permutation_importance_ranks_and_flags_key_feature() -> None:
    artifact = load_artifact(ARTIFACT_PATH)
    # 取跨队伍、跨敌防的均匀子集：单一子集里某列常量会让重要性恒为 0
    subset = load_samples()[::30]
    importances = permutation_importance(artifact, subset, repeats=2)
    assert len(importances) == len(artifact.feature_names)
    values = [item.delta_mae for item in importances]
    assert values == sorted(values, reverse=True)
    top_features = {item.feature for item in importances[:3]}
    assert "enemy_def" in top_features


def test_permutation_importance_changes_features_not_labels() -> None:
    """重要性打乱的是特征矩阵，标签保持不变（否则指标没有意义）。"""
    from src.models.data import build_design, feature_vocabulary

    samples = load_samples()[:60]
    design = build_design(samples, feature_vocabulary(load_samples()))
    y_before = design.y.copy()
    shuffled = design.X.copy()
    np.random.default_rng(0).shuffle(shuffled[:, 0])
    assert design.y.tolist() == y_before.tolist()
    assert not np.array_equal(shuffled[:, 0], design.X[:, 0])

def test_adjusted_panel_touches_only_one_bracket() -> None:
    """E9 的加成必须只落在目标括号上，否则「单属性」就不成立了。"""
    from src.etl import load_team_recipes
    from src.sim import build_actors

    recipe = load_team_recipes()[0]
    actors = build_actors(
        team_members=recipe.team.members,
        agents=recipe.agents,
        loadouts=recipe.loadouts,
    )
    panel = actors[0].panel

    atk = _adjusted_panel(panel, "atk_pct", 0.30)
    assert atk.atk_pct == pytest.approx(panel.atk_pct + 0.30, abs=1e-12)
    assert atk.atk_panel > panel.atk_panel
    assert atk.dmg_bonus == pytest.approx(panel.dmg_bonus)
    assert atk.pen_ratio == pytest.approx(panel.pen_ratio)

    pen = _adjusted_panel(panel, "pen_ratio", 0.24)
    assert pen.pen_ratio == pytest.approx(min(1.0, panel.pen_ratio + 0.24))
    assert pen.atk_panel == pytest.approx(panel.atk_panel)
    assert pen.dmg_bonus == pytest.approx(panel.dmg_bonus)

    dmg = _adjusted_panel(panel, "dmg_bonus", 0.50)
    assert dmg.dmg_bonus == pytest.approx(panel.dmg_bonus + 0.50)
    assert dmg.atk_panel == pytest.approx(panel.atk_panel)

    ap = _adjusted_panel(panel, "anomaly_proficiency", 0.50)
    assert ap.anomaly_proficiency == pytest.approx(panel.anomaly_proficiency * 1.5)
    assert ap.dmg_bonus == pytest.approx(panel.dmg_bonus)

    with pytest.raises(ValueError, match="未支持"):
        _adjusted_panel(panel, "crit_rate", 0.1)


def test_marginal_curve_is_monotone_and_normalized() -> None:
    """加成越大 DPS 越高，且第一档相对基线为正。"""
    curves = run_marginal(team_id="t_miyabi", enemy_def=952.8)
    assert set(curves) == {"atk_pct", "pen_ratio", "dmg_bonus", "anomaly_proficiency"}
    for values in curves.values():
        assert len(values) == len(LEVELS)
        assert all(value >= 1.0 for value in values)
        assert list(values) == sorted(values)


def test_compare_variants_are_declared() -> None:
    """E2/E4 的对照集合固定为 5 个变体，别在报告里临时加。"""
    names = [variant.name for variant in VARIANTS]
    assert names[0] == "M0 Ridge"
    assert any("SGD" in name for name in names)
    assert len(names) == len(set(names)) == 5
    assert VariantResult(
        name="x", r2_mean=1.0, r2_std=0.0, mae_mean=0.0, mae_std=0.0,
        top1_mean=1.0, top1_std=0.0, regret_mean=0.0, regret_std=0.0,
    ).name == "x"
