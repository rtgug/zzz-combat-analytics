"""黄金测试 G1–G15 —— 逐条对应 specs/02-combat-engine.md §12。

这些数值是手算可复现的；任何一条变红都说明引擎与规格脱节。
"""

from __future__ import annotations

import pytest

from src.engine import (
    anomaly_per_proc,
    armorer_mult,
    crit_mult,
    daze_hits,
    def_mult,
    disorder_mult,
    effective_def,
    polarity_mult,
    res_mult,
    sheer_force,
)
from src.engine.constants import ANOMALY_LEVEL_MULT_LV60, LEVEL_COEFF_LV60

# G1 的固定输入：60 级首领基准防御、20% 减防、24% 穿透
ENEMY_DEF = 952.8
DEF_RED = 0.20
PEN_RATIO = 0.24


def test_g1_def_zone() -> None:
    """G1：EffDEF 与 DefMult 的基准值。"""
    eff = effective_def(ENEMY_DEF, DEF_RED, PEN_RATIO, 0.0)
    assert eff == pytest.approx(579.3024, abs=1e-9)
    assert def_mult(LEVEL_COEFF_LV60, eff) == pytest.approx(0.5781683626271971, abs=1e-12)


def test_g2_def_truncation() -> None:
    """G2：固定穿透足够大时有效防御截断为 0，乘区回到 1。"""
    eff = effective_def(ENEMY_DEF, DEF_RED, PEN_RATIO, 600.0)
    assert eff == 0.0
    assert def_mult(LEVEL_COEFF_LV60, eff) == 1.0


def test_g3_crit_exact() -> None:
    """G3：满暴击时的期望暴击乘区 = 1 + CD。"""
    assert crit_mult(1.00, 0.96) == pytest.approx(1.96, abs=1e-12)


def test_g4_crit_overflow() -> None:
    """G4：暴击率超过 100% 不产生额外收益。"""
    assert crit_mult(1.10, 0.96) == pytest.approx(crit_mult(1.00, 0.96), abs=1e-12)


def test_g5_res_shred() -> None:
    """G5：减抗 15% 作用于 20% 抗性目标。"""
    assert res_mult(0.20, 0.15) == pytest.approx(0.95, abs=1e-12)


def test_g6_weakness() -> None:
    """G6：弱点记负，−20% 抗性 → 1.20 倍。"""
    assert res_mult(-0.20) == pytest.approx(1.20, abs=1e-12)


def test_g7_disorder_fire_partial() -> None:
    """G7：火异常剩 6 秒被覆盖 → 4.5 + 12 跳 × 0.5 = 10.5。"""
    assert disorder_mult("fire", 6.0) == pytest.approx(10.5, abs=1e-12)


def test_g8_disorder_window_closed() -> None:
    """G8：剩余秒数为 0 时只剩基数 4.5。"""
    assert disorder_mult("fire", 0.0) == pytest.approx(4.5, abs=1e-12)


def test_g9_anomaly_single_proc() -> None:
    """G9：物理强击单次 = 7.13 × ATK × (AP/100) × 等级系数，再乘 G1 的防御区。"""
    raw = anomaly_per_proc(
        atk=3000.0,
        mv=7.13,
        ap=118.0,
        level_mult=ANOMALY_LEVEL_MULT_LV60,
    )
    assert raw == pytest.approx(50480.4, abs=1e-6)

    defm = def_mult(LEVEL_COEFF_LV60, effective_def(ENEMY_DEF, DEF_RED, PEN_RATIO, 0.0))
    assert raw * defm == pytest.approx(29186.170212766, abs=0.01)


def test_g10_sheer_force_ignores_def() -> None:
    """G10：命破贯穿力与“跳过防御”的语义。"""
    assert sheer_force(3000.0, hp_panel=8000.0, hp_conv=0.10) == pytest.approx(1700.0, abs=1e-12)


def test_g11_daze_hits() -> None:
    """G11：击破 4200 韧性所需等效命中次数。"""
    assert daze_hits(4200.0, 93.0, 1.5) == pytest.approx(30.1075268817204, rel=1e-12)


def test_g12_armorer_at_100pct() -> None:
    """G12：锋御 CR=100% → 1 + L。"""
    assert armorer_mult(1.00, 1.5) == pytest.approx(2.5, abs=1e-12)


def test_g12b_armorer_below_one_hundred_cr() -> None:
    """G12b：CR<100% 时 cs2 必须截断为 0，RendMult = (1−CR) + CR×(1+L)。"""
    assert armorer_mult(0.50, 1.5) == pytest.approx(0.5 + 0.5 * 2.5, abs=1e-12)
    assert armorer_mult(0.818, 1.5) == pytest.approx(0.182 + 0.818 * 2.5, abs=1e-12)


def test_g12c_armorer_zero_cr() -> None:
    """G12c：CR=0 → RendMult 必须恰好为 1（不加成）。"""
    assert armorer_mult(0.0, 1.5) == pytest.approx(1.0, abs=1e-12)


def test_g13_armorer_midpoint() -> None:
    """G13：锋御 CR=150% → 0 + 0.5×2.5 + 0.5×6.25。"""
    assert armorer_mult(1.50, 1.5) == pytest.approx(4.375, abs=1e-12)


def test_g14_armorer_at_200pct() -> None:
    """G14：锋御 CR=200% → (1 + L)²，且超出上限不再增益。"""
    assert armorer_mult(2.00, 1.5) == pytest.approx(6.25, abs=1e-12)
    assert armorer_mult(2.40, 1.5) == pytest.approx(6.25, abs=1e-12)


def test_g15_polarity_disorder() -> None:
    """G15：极性紊乱 = 0.15 × 10.5 + 0.32 × 1.18。"""
    assert polarity_mult(0.15, "fire", 6.0, ap=118.0, skill_level=12) == pytest.approx(
        1.9526, abs=1e-9
    )