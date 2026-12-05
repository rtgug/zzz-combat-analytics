"""E9 边际收益扫描（F11）：单属性逐档加成，看稀释顺序。

对主 C 面板施加 4 类加成（攻击%、穿透率、增伤、精通），各 +5%…+100%，
其余条件保持不变，画 DPS 相对基线的增益曲线。
"""

from __future__ import annotations

import numpy as np

from src.etl import load_samples, load_team_recipes
from src.models.artifacts import load_artifact  # noqa: F401  (保持分析层依赖显式)
from src.schema import EnemyEnv, Perturbation, StageEnv, TeamRecipe
from src.sim import build_actors, run_rotation

from .figures import OUTPUT_DIR

#: 03 §8-E9 的四条属性增益线
STATS: tuple[str, ...] = ("atk_pct", "pen_ratio", "dmg_bonus", "anomaly_proficiency")
LABELS = {
    "atk_pct": "攻击%",
    "pen_ratio": "穿透率",
    "dmg_bonus": "增伤",
    "anomaly_proficiency": "异常精通",
}
COLORS = {
    "atk_pct": "#edae49",
    "pen_ratio": "#00798c",
    "dmg_bonus": "#d1495b",
    "anomaly_proficiency": "#7b2d8b",
}
#: 加成幅度（比例）：+5% → +100%
LEVELS: tuple[float, ...] = (0.05, 0.10, 0.20, 0.35, 0.50, 0.75, 1.00)


def _adjusted_panel(panel, stat: str, delta: float):
    """在面板上只施加一类加成，其他括号不动。"""
    if stat == "atk_pct":
        base_atk = (panel.atk_panel - panel.flat_atk) / (1.0 + panel.atk_pct)
        return panel.model_copy(
            update={
                "atk_panel": panel.atk_panel + base_atk * delta,
                "atk_pct": panel.atk_pct + delta,
            }
        )
    if stat == "pen_ratio":
        return panel.model_copy(update={"pen_ratio": min(1.0, panel.pen_ratio + delta)})
    if stat == "dmg_bonus":
        return panel.model_copy(update={"dmg_bonus": panel.dmg_bonus + delta})
    if stat == "anomaly_proficiency":
        return panel.model_copy(
            update={"anomaly_proficiency": panel.anomaly_proficiency * (1.0 + delta)}
        )
    raise ValueError(f"未支持的加成类型 {stat}")


def marginal_curve(
    *,
    recipe: TeamRecipe,
    stat: str,
    levels: tuple[float, ...] = LEVELS,
    enemy: EnemyEnv,
    stage: StageEnv,
    perturbation: Perturbation,
) -> tuple[float, ...]:
    """返回每一档加成后的 DPS 相对基线的倍数。"""
    actors = build_actors(
        team_members=recipe.team.members,
        agents=recipe.agents,
        loadouts=recipe.loadouts,
        stage=stage,
        buff=recipe.buff,
    )
    carry = recipe.team.members.index(recipe.team.carry_id)

    def dps_with(delta: float) -> float:
        panel = _adjusted_panel(actors[carry].panel, stat, delta)
        modified = tuple(
            actor.model_copy(update={"panel": panel}) if actor.index == carry else actor
            for actor in actors
        )
        result = run_rotation(
            team=recipe.team,
            actors=modified,
            enemy=enemy,
            rotation=recipe.rotation,
            stage=stage,
            perturbation=perturbation,
        )
        return result.total_dmg / result.cycle_sec

    baseline = dps_with(0.0)
    return tuple(dps_with(delta) / baseline for delta in levels)


def plot_marginal(
    curves: dict[str, tuple[float, ...]],
    *,
    name: str = "F11_marginal",
    team_id: str,
    enemy_def: float,
):
    """F11：4 条属性增益线 × 增益幅度，横轴取对数。"""
    import matplotlib.pyplot as plt

    from .figures import save_figure, setup_style

    font = setup_style()
    figure, axis = plt.subplots(figsize=(7.6, 4.8))
    for stat, values in curves.items():
        gains = [(value - 1.0) * 100.0 for value in values]
        axis.plot(
            [level * 100.0 for level in LEVELS],
            gains,
            marker="o",
            color=COLORS[stat],
            label=LABELS[stat],
        )
    axis.set_xscale("log")
    axis.set_xlabel("单属性加成幅度（%，对数轴）")
    axis.set_ylabel("相对基线的 DPS 增益（%）")
    axis.set_title(f"F11 边际收益：{team_id} @ 敌防 {enemy_def:.0f}")
    axis.legend()
    figure.tight_layout()
    caption = (
        f"F11 边际收益曲线：固定队伍 {team_id}、敌防 {enemy_def:.0f}、中立场景，"
        "对主 C 面板分别施加攻击% / 穿透率 / 增伤 / 异常精通，观察 DPS 相对基线的增益。"
        "数据来源：outputs/metrics/e9_marginal.json。"
    )
    return save_figure(figure, name, caption, font=font)


def run_marginal(
    *,
    team_id: str = "t_miyabi",
    enemy_def: float = 952.8,
) -> dict[str, tuple[float, ...]]:
    """跑一支队伍的四条曲线；返回 {属性: (每档相对 DPS)}。"""
    recipe = next(item for item in load_team_recipes() if item.team.team_id == team_id)
    enemy = EnemyEnv(enemy_id=f"e9_{team_id}", enemy_def=enemy_def)
    perturbation = Perturbation()
    stage = StageEnv()
    curves = {
        stat: marginal_curve(
            recipe=recipe,
            stat=stat,
            enemy=enemy,
            stage=stage,
            perturbation=perturbation,
        )
        for stat in STATS
    }
    return curves