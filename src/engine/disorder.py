"""Z7 / Z9：紊乱、涡流与极性紊乱。"""

from __future__ import annotations

import math

from .constants import (
    ANOMALY_BARS,
    DISORDER_BASE_MV,
    POLARITY_AP_COEFF_BASE,
    POLARITY_AP_COEFF_PER_LEVEL,
)


def remaining_ticks(bar: str, remaining_sec: float) -> int:
    """``floor(clamp(rem, 0, baseDur) / step)`` —— 还剩几跳。"""
    spec = ANOMALY_BARS[bar]
    rem = max(0.0, min(remaining_sec, spec.base_duration_sec))
    return int(math.floor(rem / spec.disorder_step_sec + 1e-6))


def disorder_mult(bar: str, remaining_sec: float, extra_mult: float = 0.0) -> float:
    """``4.50 + floor(rem/step) × tickMv + Σ紊乱倍率加成``。

    这是“提前结算剩余跳数 + 附加倍率”的取整实现；连续近似式仅在取整处不同。
    """
    spec = ANOMALY_BARS[bar]
    return DISORDER_BASE_MV + extra_mult + remaining_ticks(bar, remaining_sec) * spec.disorder_tick_mv


def polarity_mult(
    fraction: float,
    bar: str,
    remaining_sec: float,
    ap: float,
    skill_level: int,
    extra_mult: float = 0.0,
) -> float:
    """极性紊乱：不消耗目标异常条，按剩余跳数结算缩小版紊乱，另加精通项。

    ``fraction × 紊乱倍率 + (0.05 + 0.0225 × 技能等级) × AP / 100``
    """
    base = disorder_mult(bar, remaining_sec, extra_mult)
    ap_term = (POLARITY_AP_COEFF_BASE + POLARITY_AP_COEFF_PER_LEVEL * skill_level) * (ap / 100.0)
    return fraction * base + ap_term