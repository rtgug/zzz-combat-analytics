"""E10 词条寻优与 E11 蒙特卡洛的单元测试（03 §8）。"""

from __future__ import annotations

import pytest

from src.analysis.montecarlo import run_montecarlo, sample_perturbations
from src.analysis.substats import (
    BUDGET,
    ROLL_VALUE,
    Allocation,
    _with_allocation,
    feasible_allocations,
)
from src.etl import load_team_recipes
from src.schema import SubStat


def test_feasible_allocations_cover_budget() -> None:
    combos = feasible_allocations(BUDGET)
    assert len(combos) == (BUDGET + 1) * (BUDGET + 2) // 2
    assert all(item.total == BUDGET for item in combos)
    assert len({(item.cr, item.cd, item.atk_pct) for item in combos}) == len(combos)


def test_with_allocation_replaces_all_sub_stats() -> None:
    recipe = load_team_recipes()[0]
    loadout = recipe.loadouts[0]
    allocation = Allocation(cr=6, cd=10, atk_pct=8)
    swapped = _with_allocation(loadout, allocation)
    first = next(disc for disc in swapped.discs if disc.slot == 1)
    assert first.subs[SubStat.CR] == pytest.approx(6 * ROLL_VALUE[SubStat.CR])
    assert first.subs[SubStat.CD] == pytest.approx(10 * ROLL_VALUE[SubStat.CD])
    assert first.subs[SubStat.ATK_PCT] == pytest.approx(8 * ROLL_VALUE[SubStat.ATK_PCT])
    for disc in swapped.discs:
        if disc.slot != 1:
            assert disc.subs == {}
    # 主词条不能被改动
    for before, after in zip(loadout.discs, swapped.discs):
        assert before.main_stat is after.main_stat
        assert before.main_value == pytest.approx(after.main_value)


def test_sample_perturbations_is_deterministic() -> None:
    first = sample_perturbations(50, seed=7)
    second = sample_perturbations(50, seed=7)
    assert first == second
    assert [item.perturbation_id for item in first][:2] == ["mc000", "mc001"]
    for item in first:
        assert 0.60 <= item.buff_uptime["team_buff"] <= 1.00
        assert item.hit_taken >= 0 and item.dodge_count >= 0


def test_montecarlo_stats_are_ordered_and_finite() -> None:
    result = run_montecarlo(teams=("t_miyabi", "t_wanchang"), defs=(952.8,), n=12)
    assert len(result.stats) == 6  # 2 队 × 3 盘
    for item in result.stats:
        assert item.n == 12
        assert 0.0 < item.p10 <= item.p50 <= item.p90
        assert item.cv >= 0.0
        assert item.downside == pytest.approx(item.p50 - item.p10)
    keys = [(item.team_id, item.disc5_choice) for item in result.stats]
    assert keys == sorted(keys)