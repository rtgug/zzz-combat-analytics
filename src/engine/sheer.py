"""Z2：命破（贯穿）。完全不参与防御乘区。"""

from __future__ import annotations

SHEER_ATK_RATE = 0.30


def sheer_force(
    atk_panel_value: float,
    hp_panel: float = 0.0,
    hp_conv: float = 0.0,
    flat_sheer: float = 0.0,
) -> float:
    """``SF = 0.30 × atk_panel + hp_conv × hp_panel + Σ固定贯穿力``。"""
    return SHEER_ATK_RATE * atk_panel_value + hp_conv * hp_panel + flat_sheer


def sheer_dmg(
    sf: float,
    mv: float,
    crit: float,
    dmg_bonus: float = 0.0,
    res_m: float = 1.0,
    dmg_taken: float = 0.0,
    stun: float = 1.0,
) -> float:
    """命破伤害：注意**没有 def_m 参数**，防御与穿透对命破无收益。"""
    return sf * mv * crit * (1.0 + dmg_bonus) * res_m * (1.0 + dmg_taken) * stun