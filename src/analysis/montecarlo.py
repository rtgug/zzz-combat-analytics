"""E11 蒙特卡洛（F12）：每底稿抽 500 个扰动样本，看 DPS 的分布与风险。

扰动抽样口径（在 01 §7 的三档之间做插值）：

- `hit_taken ~ Poisson(0.8)`、`dodge_count ~ Poisson(1.5)`；
- `buff_uptime ~ Beta(6, 2)` 截断到 [0.60, 1.00]，即大多数时候覆盖率在 0.65–0.95；
- 轴损与覆盖率通道与 E8 完全一致（受击 0.35 s / 闪避 0.25 s；覆盖率缩放增益基线）。
"""

from __future__ import annotations

import numpy as np
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from src.etl import load_team_recipes
from src.schema import EnemyEnv, Perturbation, StageEnv, TeamRecipe
from src.sim import BaseRecipe, build_sample_rows


class MonteCarloStats(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    team_id: str
    disc5_choice: str
    n: int
    mean_dps: float
    p10: float
    p50: float
    p90: float
    cv: float
    downside: float


def sample_perturbations(n: int, *, seed: int) -> tuple[Perturbation, ...]:
    """按固定种子抽样；档位 id 写成 mc000…mc499，进 sample_id 保证可复算。"""
    rng = np.random.default_rng(seed)
    hits = rng.poisson(0.8, size=n)
    dodges = rng.poisson(1.5, size=n)
    uptime = np.clip(rng.beta(6.0, 2.0, size=n) * 0.4 + 0.6, 0.60, 1.00)
    return tuple(
        Perturbation(
            perturbation_id=f"mc{index:03d}",
            dodge_count=int(dodges[index]),
            hit_taken=int(hits[index]),
            buff_uptime={"team_buff": float(uptime[index])},
        )
        for index in range(n)
    )


@dataclass(frozen=True)
class MonteCarloResult:
    """统计量 + 原始样本（画提琴图要用原始分布）。"""

    stats: tuple[MonteCarloStats, ...]
    values: dict[tuple[str, str], tuple[float, ...]]


def run_montecarlo(
    *,
    teams: tuple[str, ...] = ("t_miyabi", "t_yixuan", "t_ye", "t_remielle", "t_wanchang"),
    defs: tuple[float, ...] = (952.8, 1588.0),
    n: int = 500,
    seed: int = 20261205,
) -> MonteCarloResult:
    """每支队伍、每个敌防档跑 n 个扰动；统计按「队 × 5 号盘」汇总（跨敌防池化）。"""
    recipes = tuple(item for item in load_team_recipes() if item.team.team_id in teams)
    perturbations = sample_perturbations(n, seed=seed)
    buckets: dict[tuple[str, str], list[float]] = {}
    for recipe in recipes:
        for level in defs:
            enemy = EnemyEnv(enemy_id=f"mc_{recipe.team.team_id}_{level:.0f}", enemy_def=level)
            base = BaseRecipe(
                team=recipe.team,
                agents=recipe.agents,
                loadouts=recipe.loadouts,
                enemy=enemy,
                rotation=recipe.rotation,
                stage=StageEnv(),
                buff=recipe.buff,
            )
            rows = build_sample_rows(base, perturbations)
            for row in rows:
                key = (recipe.team.team_id, row.scenario.disc5_choice.value)
                buckets.setdefault(key, []).append(row.labels.cycle_dps)

    stats: list[MonteCarloStats] = []
    for (team_id, disc), values in buckets.items():
        array = np.asarray(values, dtype=np.float64)
        p10, p50, p90 = np.percentile(array, [10, 50, 90])
        stats.append(
            MonteCarloStats(
                team_id=team_id,
                disc5_choice=disc,
                n=len(array),
                mean_dps=float(array.mean()),
                p10=float(p10),
                p50=float(p50),
                p90=float(p90),
                cv=float(array.std() / array.mean()),
                downside=float(p50 - p10),
            )
        )
    ordered = tuple(sorted(stats, key=lambda item: (item.team_id, item.disc5_choice)))
    raw = {key: tuple(values) for key, values in buckets.items()}
    return MonteCarloResult(stats=ordered, values=raw)

def plot_montecarlo(result: MonteCarloResult, *, name: str = "F12_montecarlo"):
    """F12：每队三盘的分布（提琴）+ P10/P50/P90 须线。"""
    import matplotlib.pyplot as plt

    from .figures import save_figure, setup_style

    font = setup_style()
    teams = sorted({item.team_id for item in result.stats})
    discs = ["elem", "pen", "atk_pct"]
    colors = {"elem": "#d1495b", "pen": "#00798c", "atk_pct": "#edae49"}

    figure, axis = plt.subplots(figsize=(11.0, 4.8))
    positions = []
    labels = []
    for team_index, team_id in enumerate(teams):
        for disc_index, disc in enumerate(discs):
            key = (team_id, disc)
            values = result.values.get(key)
            if not values:
                continue
            position = team_index * 4 + disc_index
            positions.append(position)
            labels.append(disc)
            parts = axis.violinplot(
                [values], positions=[position], widths=0.8, showextrema=False
            )
            for body in parts["bodies"]:
                body.set_facecolor(colors[disc])
                body.set_alpha(0.4)
            stats = next(item for item in result.stats if (item.team_id, item.disc5_choice) == key)
            axis.vlines(position, stats.p10, stats.p90, color="#333333", linewidth=1.4)
            axis.plot(position, stats.p50, marker="o", color="#333333", markersize=4)
    axis.set_xticks([index * 4 + 1 for index in range(len(teams))])
    axis.set_xticklabels(teams)
    axis.set_ylabel("单轮循环 DPS")
    axis.set_title("F12 蒙特卡洛分布（每底稿 500 次扰动，须线为 P10–P90，圆点 P50）")
    legend = [
        plt.Line2D([], [], color=colors[disc], linewidth=6, alpha=0.5, label=label)
        for disc, label in zip(discs, ["属伤盘", "穿透盘", "攻击盘"])
    ]
    axis.legend(handles=legend, loc="upper right")
    figure.tight_layout()
    caption = (
        "F12 蒙特卡洛：每支队伍在敌防 952.8 / 1588 下各抽 500 个扰动（受击/闪避轴损 + 覆盖率抖动），"
        "比较三盘的均值、波动与下行风险。数据来源：outputs/metrics/e11_montecarlo.json。"
    )
    return save_figure(figure, name, caption, font=font)
