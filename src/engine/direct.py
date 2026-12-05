"""Z1 / Z5：直伤、攻击面板与失衡。"""

from __future__ import annotations


def atk_panel(
    base_atk: float,
    core_base_atk: float = 0.0,
    atk_pct: float = 0.0,
    flat_atk: float = 0.0,
) -> float:
    """``atk_panel = (base_atk + 核心白字) × (1 + atk_pct) + flat_atk``。

    核心白字吃 ATK%，固定攻击不吃，两者不可混用。
    """
    return (base_atk + core_base_atk) * (1.0 + atk_pct) + flat_atk


def stun_mult(stunned: bool, stun_dmg_multiplier: float, stun_bonus: float = 0.0) -> float:
    """失衡易伤：未失衡为 1；失衡期为 ``基础易伤 + Σ加性易伤``。"""
    if not stunned:
        return 1.0
    return stun_dmg_multiplier + stun_bonus


def direct_dmg(
    atk: float,
    mv: float,
    crit: float,
    dmg_bonus: float = 0.0,
    def_m: float = 1.0,
    res_m: float = 1.0,
    dmg_taken: float = 0.0,
    stun: float = 1.0,
) -> float:
    """``DMG = ATK × MV × CritMult × (1+ΣDMG%) × Def × Res × (1+ΣDMG_taken) × Stun``。"""
    return atk * mv * crit * (1.0 + dmg_bonus) * def_m * res_m * (1.0 + dmg_taken) * stun


def daze_hits(daze_threshold: float, impact: float, daze_mult: float = 1.0) -> float:
    """打满失衡条所需的等效命中次数（浮点，未取整）。"""
    if impact <= 0.0 or daze_mult <= 0.0:
        raise ValueError("impact 与 daze_mult 必须为正")
    return daze_threshold / (impact * daze_mult)