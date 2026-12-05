"""Z3：锋御（二次撕裂）。

基础区是**局内防御**，不吃暴伤；超过 100% 的暴击率（上限 200%）转为二次撕裂乘方。
"""

from __future__ import annotations

from .constants import ARMORER_FLAT_DEF, CRIT_RATE_CAP_ARMORER


def combat_def(
    base_def: float,
    def_pct: float = 0.0,
    core_coef: float = 1.0,
    flat_def: float = 0.0,
) -> float:
    """``combat_def = base_def × (1 + def_pct) + 250 × 核心系数 + flat_def``。"""
    return base_def * (1.0 + def_pct) + ARMORER_FLAT_DEF * core_coef + flat_def


def armorer_mult(crit_rate: float, lac_dmg: float, cap: float = CRIT_RATE_CAP_ARMORER) -> float:
    """二次撕裂期望乘区。

    ``cs1 = min(1, CR); cs2 = clamp(CR − 1, 0, 1)``
    ``RendMult = (1−cs1) + cs1(1−cs2)(1+L) + cs1·cs2·(1+L)²``

    边界：CR=0 → 1；CR=100% → 1+L；CR=200% → (1+L)²。
    """
    cr = min(max(crit_rate, 0.0), cap)
    cs1 = min(1.0, cr)
    # cs2 = clamp(CR − 1, 0, 1)：CR < 100% 时必须是 0，否则第三项会变成负贡献
    cs2 = min(1.0, max(0.0, cr - 1.0))
    one_plus_l = 1.0 + lac_dmg
    return (1.0 - cs1) + cs1 * (1.0 - cs2) * one_plus_l + cs1 * cs2 * one_plus_l * one_plus_l


def armorer_dmg(
    combat_def_value: float,
    rend_mult: float,
    dmg_bonus: float = 0.0,
    sharp: float = 0.0,
    def_m: float = 1.0,
    res_m: float = 1.0,
    dmg_taken: float = 0.0,
    stun: float = 1.0,
) -> float:
    """``DMG = combat_def × RendMult × (1+ΣDMG%) × (1+Σ锐利) × 其余括号``。

    锐利是独立乘区，不与 DMG% 相加。
    """
    return (
        combat_def_value
        * rend_mult
        * (1.0 + dmg_bonus)
        * (1.0 + sharp)
        * def_m
        * res_m
        * (1.0 + dmg_taken)
        * stun
    )