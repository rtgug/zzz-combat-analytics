"""全局常量与异常条规格 —— 对应 specs/02-combat-engine.md §11。

约定：百分比一律存小数（30% 写作 0.30）；时间单位秒。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

# --- 基础乘区常量 ---------------------------------------------------------
LEVEL_COEFF_LV60: Final = 794.0
BASE_CRIT_RATE: Final = 0.05
BASE_CRIT_DMG: Final = 0.50
CRIT_RATE_CAP: Final = 1.0
CRIT_RATE_CAP_ARMORER: Final = 2.0

# --- 异常 / 紊乱 ----------------------------------------------------------
ANOMALY_LEVEL_MULT_LV60: Final = 2.0  # status: provisional
DISORDER_BASE_MV: Final = 4.50
DISORDER_ICD_SEC: Final = 3.0
POLARITY_AP_COEFF_BASE: Final = 0.05
POLARITY_AP_COEFF_PER_LEVEL: Final = 0.0225

# --- 锋御 ----------------------------------------------------------------
ARMORER_FLAT_DEF: Final = 250.0

# --- 积蓄条 --------------------------------------------------------------
ANOMALY_GAUGE_PHYSICAL: Final = 1200.0
ANOMALY_GAUGE_DEFAULT: Final = 1000.0


@dataclass(frozen=True, slots=True)
class AnomalyBarSpec:
    """单条属性异常的规格（总量、跳伤、紊乱结算步长、基础积蓄）。"""

    code: str
    zh_name: str
    kind: str  # "instant" | "dot"
    base_mv: float
    tick_interval_sec: float
    tick_mv: float
    disorder_step_sec: float
    disorder_tick_mv: float
    base_duration_sec: float
    base_gauge: float


ANOMALY_BARS: Final[dict[str, AnomalyBarSpec]] = {
    "physical": AnomalyBarSpec(
        "physical", "强击", "instant", 7.13, 0.0, 0.0, 1.0, 0.075, 10.0, ANOMALY_GAUGE_PHYSICAL
    ),
    "fire": AnomalyBarSpec("fire", "灼烧", "dot", 10.00, 0.5, 0.50, 0.5, 0.50, 10.0, ANOMALY_GAUGE_DEFAULT),
    "ice": AnomalyBarSpec("ice", "碎冰", "instant", 5.00, 0.0, 0.0, 1.0, 0.075, 10.0, ANOMALY_GAUGE_DEFAULT),
    "frost": AnomalyBarSpec(
        "frost", "霜灼·破", "instant", 15.00, 0.0, 0.0, 1.0, 0.075, 10.0, ANOMALY_GAUGE_DEFAULT
    ),
    "electric": AnomalyBarSpec(
        "electric", "感电", "dot", 12.50, 1.0, 1.25, 1.0, 1.25, 10.0, ANOMALY_GAUGE_DEFAULT
    ),
    "ether": AnomalyBarSpec("ether", "侵蚀", "dot", 12.50, 0.5, 0.625, 0.5, 0.625, 10.0, ANOMALY_GAUGE_DEFAULT),
    "wind": AnomalyBarSpec("wind", "风化", "dot", 11.50, 0.5, 0.575, 0.5, 0.575, 10.0, ANOMALY_GAUGE_DEFAULT),
    "lumiflux": AnomalyBarSpec(
        "lumiflux", "流明·耀化", "dot", 13.50, 1.0, 1.35, 1.0, 1.35, 10.0, ANOMALY_GAUGE_DEFAULT
    ),
}

#: 积蓄幂律模型的归一化常数（不是游戏内常数）
ANOMALY_MASTERY_PIVOT: Final = 130.0
BUILDUP_MASTERY_EXP: Final = 0.55
BUILDUP_BONUS_EXP: Final = 0.45