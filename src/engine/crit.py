"""Z1 的暴击乘区：期望暴击，带 100% 截断。"""

from __future__ import annotations

from .constants import CRIT_RATE_CAP


def crit_mult(crit_rate: float, crit_dmg: float, cap: float = CRIT_RATE_CAP) -> float:
    """``CritMult = 1 + min(max(CR, 0), cap) × CD``。

    超出上限的暴击率不产生收益；负暴击率也不能把伤害压到非暴击以下。
    """
    rate = min(max(crit_rate, 0.0), cap)
    return 1.0 + rate * crit_dmg