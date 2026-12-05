"""E10 词条寻优（F13）：24 条副词条在 CR / CD / ATK% 上的离散分配。

每档词条：CR +0.024、CD +0.048、ATK% +0.030（参考仓 `DISC_SUB_META` 的每 roll 值）。
枚举 c + d + a = 24 的全部可行解（325 组），对每组重跑仿真，并在同一组样本上让 M1 预测，
比较「仿真最优」与「代理模型最优」。
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict

from src.etl import load_team_recipes
from src.models.artifacts import ModelArtifact, predict_samples
from src.schema import (
    DiscSlot,
    EnemyEnv,
    Loadout,
    Perturbation,
    StageEnv,
    SubStat,
    TeamRecipe,
)
from src.sim import BaseRecipe, build_sample_rows, to_tabular

#: 每档词条的面板增量（03 §3.2 的离散预算）+ 总预算
ROLL_VALUE: dict[SubStat, float] = {
    SubStat.CR: 0.024,
    SubStat.CD: 0.048,
    SubStat.ATK_PCT: 0.030,
}
BUDGET = 24


class Allocation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    cr: int
    cd: int
    atk_pct: int

    @property
    def total(self) -> int:
        return self.cr + self.cd + self.atk_pct


class AllocationResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    cr: int
    cd: int
    atk_pct: int
    true_dps: float
    predicted_dps: float


def feasible_allocations(budget: int = BUDGET) -> tuple[Allocation, ...]:
    """c + d + a = budget 的全部解，按 (cr, cd) 升序，保证顺序稳定。"""
    combos = [
        Allocation(cr=cr, cd=cd, atk_pct=budget - cr - cd)
        for cr in range(budget + 1)
        for cd in range(budget + 1 - cr)
    ]
    return tuple(combos)


def _with_allocation(loadout: Loadout, allocation: Allocation) -> Loadout:
    """副属性预算整体重排：清空全部副词条，再一次性放到 1 号盘上。"""
    subs = {
        stat: count * value
        for stat, value in ROLL_VALUE.items()
        for count in (getattr(allocation, _stat_attr(stat)),)
        if count > 0
    }
    discs = tuple(
        DiscSlot(
            slot=disc.slot,
            set_id=disc.set_id,
            main_stat=disc.main_stat,
            main_value=disc.main_value,
            subs=subs if disc.slot == 1 else {},
        )
        for disc in loadout.discs
    )
    return Loadout(
        agent_id=loadout.agent_id,
        engine=loadout.engine,
        discs=discs,
        disc_auto=loadout.disc_auto,
        sub_auto=loadout.sub_auto,
        sub_alloc_mode="custom",
    )


def _stat_attr(stat: SubStat) -> str:
    return {SubStat.CR: "cr", SubStat.CD: "cd", SubStat.ATK_PCT: "atk_pct"}[stat]


def scan_allocations(
    *,
    recipe: TeamRecipe,
    artifact: ModelArtifact,
    enemy_def: float = 952.8,
    budget: int = BUDGET,
) -> tuple[AllocationResult, ...]:
    """对每组分配重跑仿真并让 M1 预测；DPS 取三盘里最优的那一盘。"""
    carry = recipe.team.carry_id
    perturbation = Perturbation()
    stage = StageEnv()
    enemy = EnemyEnv(enemy_id=f"e10_{recipe.team.team_id}", enemy_def=enemy_def)
    results: list[AllocationResult] = []
    for allocation in feasible_allocations(budget):
        loadouts = tuple(
            _with_allocation(loadout, allocation) if loadout.agent_id == carry else loadout
            for loadout in recipe.loadouts
        )
        base = BaseRecipe(
            team=recipe.team,
            agents=recipe.agents,
            loadouts=loadouts,
            enemy=enemy,
            rotation=recipe.rotation,
            stage=stage,
            buff=recipe.buff,
        )
        rows = build_sample_rows(base, (perturbation,))
        samples = tuple(to_tabular(row) for row in rows)
        predictions = predict_samples(artifact, samples)
        results.append(
            AllocationResult(
                cr=allocation.cr,
                cd=allocation.cd,
                atk_pct=allocation.atk_pct,
                true_dps=max(sample.labels.cycle_dps for sample in samples),
                predicted_dps=float(max(predictions)),
            )
        )
    return tuple(results)


def plot_allocation(
    results: tuple[AllocationResult, ...],
    *,
    team_id: str,
    name: str = "F13_substats",
):
    """F13：CR×CD 网格热力图 + 最优点标记（ATK% 由预算推出）。"""
    import matplotlib.pyplot as plt
    import numpy as np

    from .figures import save_figure, setup_style

    font = setup_style()
    budget = max(item.cr + item.cd + item.atk_pct for item in results)
    grid = np.full((budget + 1, budget + 1), np.nan)
    for item in results:
        grid[item.cr, item.cd] = item.true_dps
    best = max(results, key=lambda item: item.true_dps)
    surrogate = max(results, key=lambda item: item.predicted_dps)

    figure, axis = plt.subplots(figsize=(7.4, 6.0))
    image = axis.imshow(grid.T, origin="lower", cmap="viridis", aspect="auto")
    axis.scatter([best.cr], [best.cd], marker="*", s=220, color="#ffffff", edgecolor="#000000",
                 label="仿真最优")
    axis.scatter([surrogate.cr], [surrogate.cd], marker="X", s=90, color="#d1495b",
                 label="代理模型最优")
    axis.set_xlabel("CR 词条数")
    axis.set_ylabel("CD 词条数")
    axis.set_title(f"F13 词条寻优：{team_id}（预算 {budget} 条，ATK% = 剩余）")
    figure.colorbar(image, ax=axis, shrink=0.85, label="单轮 DPS")
    axis.legend(loc="upper right", fontsize=8)
    figure.tight_layout()
    caption = (
        f"F13 词条寻优：{team_id} 在敌防 952.8 下枚举 {len(results)} 组 CR/CD/ATK% 分配，"
        "颜色为仿真 DPS，星号为仿真最优、叉号为 M1 代理模型最优；不可行组合留白。"
        "数据来源：outputs/metrics/e10_substats.json。"
    )
    return save_figure(figure, name, caption, font=font)

def summarize_allocations(results: tuple[AllocationResult, ...]) -> dict[str, float | str]:
    """E10 的三项输出：仿真最优、代理最优、相对差与「近最优区命中」。"""
    best = max(results, key=lambda item: item.true_dps)
    surrogate = max(results, key=lambda item: item.predicted_dps)
    ranked = sorted(results, key=lambda item: item.true_dps, reverse=True)
    top_slice = ranked[: max(1, len(ranked) // 10)]
    return {
        "best_true": f"CR{best.cr}/CD{best.cd}/ATK{best.atk_pct}",
        "best_true_dps": best.true_dps,
        "best_model": f"CR{surrogate.cr}/CD{surrogate.cd}/ATK{surrogate.atk_pct}",
        "best_model_dps": surrogate.true_dps,
        "regret_vs_best": (best.true_dps - surrogate.true_dps) / best.true_dps,
        "top10pct_hit": any(
            (item.cr, item.cd, item.atk_pct) == (surrogate.cr, surrogate.cd, surrogate.atk_pct)
            for item in top_slice
        ),
    }
