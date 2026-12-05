"""Z6：属性异常——积蓄与单次结算。"""

from __future__ import annotations

from .constants import (
    ANOMALY_MASTERY_PIVOT,
    BUILDUP_BONUS_EXP,
    BUILDUP_MASTERY_EXP,
    CRIT_RATE_CAP,
)


def buildup_factor(
    mastery: float,
    threshold_scale: float = 1.0,
    bonus: float = 0.0,
    *,
    mastery_exp: float = BUILDUP_MASTERY_EXP,
    bonus_exp: float = BUILDUP_BONUS_EXP,
) -> float:
    """积蓄倍率：``(AM / (130 × scale))^α × (1 + bonus)^β``。

    两个指数都小于 1，因此再堆积蓄加成的边际收益递减。
    ``130`` 是归一化参考值，不是游戏内常数；α/β 默认取参考实现拟合值，
    E13 会把它们扫成变量（03 §8.1），所以做成参数而不是硬编码。
    """
    scale = max(0.5, threshold_scale)
    mastery_term = (mastery / (ANOMALY_MASTERY_PIVOT * scale)) ** mastery_exp
    bonus_term = (1.0 + max(0.0, bonus)) ** bonus_exp
    return mastery_term * bonus_term


def buildup_threshold(base_gauge: float, growth: float, triggers: int) -> float:
    """``阈值 = 基础积蓄 × (1 + growth)^已触发次数``。"""
    return base_gauge * (1.0 + growth) ** triggers


def anomaly_crit_mult(
    anomaly_crit_rate: float, anomaly_crit_dmg: float, cap: float = CRIT_RATE_CAP
) -> float:
    """异常双暴乘区；无异常暴击来源时恒为 1。"""
    return 1.0 + min(max(anomaly_crit_rate, 0.0), cap) * anomaly_crit_dmg


def anomaly_per_proc(
    atk: float,
    mv: float,
    ap: float,
    level_mult: float,
    dmg_bonus: float = 0.0,
    anomaly_buff: float = 0.0,
    refringe: float = 1.0,
    def_m: float = 1.0,
    res_m: float = 1.0,
    dmg_taken: float = 0.0,
    stun: float = 1.0,
    anomaly_crit: float = 1.0,
) -> float:
    """单次异常伤害。

    ``ATK × MV × (AP/100) × 等级系数 × (1+DMG%) × (1+异常加成) × Refringe
    × Def × Res × (1+DMG_taken) × Stun × AnomalyCrit``

    精通按 AP/100 线性进入，**不是** 1 + AP/100。
    """
    return (
        atk
        * mv
        * (ap / 100.0)
        * level_mult
        * (1.0 + dmg_bonus)
        * (1.0 + anomaly_buff)
        * refringe
        * def_m
        * res_m
        * (1.0 + dmg_taken)
        * stun
        * anomaly_crit
    )


def abloom_mult(base_mv: float, mv_per_10_ap: float, ap: float) -> float:
    """异放倍率：``基础倍率 × (mv_per_10_ap / 100) × (AP / 10)``。"""
    return base_mv * (mv_per_10_ap / 100.0) * (ap / 10.0)