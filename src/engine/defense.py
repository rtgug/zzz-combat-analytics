"""Z4：防御与抗性乘区。"""

from __future__ import annotations


def effective_def(enemy_def: float, def_red: float, pen_ratio: float, pen_flat: float) -> float:
    """``EffDEF = max(0, enemy_def × (1 − def_red) × (1 − pen_ratio) − pen_flat)``。

    减防与穿透率是乘算的独立因子，不是相加。
    """
    return max(0.0, enemy_def * (1.0 - def_red) * (1.0 - pen_ratio) - pen_flat)


def def_mult(level_coefficient: float, eff_def: float) -> float:
    """``DefMult = LevelCoef / (LevelCoef + EffDEF)``，结果恒在 (0, 1]。"""
    if level_coefficient <= 0.0:
        raise ValueError("level_coefficient 必须为正")
    return level_coefficient / (level_coefficient + eff_def)


def res_mult(res: float, res_ignore: float = 0.0) -> float:
    """``ResMult = 1 − (res − res_ignore)``；弱点记负（−0.20 → 1.20）。"""
    return 1.0 - (res - res_ignore)