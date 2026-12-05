"""枚举与取值域 —— 对应 specs/01-etl-schema.md §4。"""

from __future__ import annotations

from enum import Enum


class Element(str, Enum):
    PHYSICAL = "physical"
    FIRE = "fire"
    ICE = "ice"
    ELECTRIC = "electric"
    ETHER = "ether"
    WIND = "wind"
    LUMIFLUX = "lumiflux"


class Specialty(str, Enum):
    ATTACK = "attack"
    ANOMALY = "anomaly"
    RUPTURE = "rupture"
    ARMORER = "armorer"
    STUN = "stun"
    SUPPORT = "support"
    DEFENSE = "defense"


class SkillTag(str, Enum):
    BASIC = "basic"
    DASH = "dash"
    DODGE_COUNTER = "dodge_counter"
    SPECIAL = "special"
    EX_SPECIAL = "ex_special"
    CHAIN = "chain"
    ULTIMATE = "ultimate"
    QUICK_ASSIST = "quick_assist"
    DEFENSIVE_ASSIST = "defensive_assist"
    ASSIST_FOLLOWUP = "assist_followup"
    AFTERSHOCK = "aftershock"


class SlotMain(str, Enum):
    HP_FLAT = "hp_flat"
    ATK_FLAT = "atk_flat"
    DEF_FLAT = "def_flat"
    CR = "cr"
    CD = "cd"
    AP = "ap"
    ATK_PCT = "atk_pct"
    HP_PCT = "hp_pct"
    DEF_PCT = "def_pct"
    ELEM = "elem"
    PEN = "pen"
    AM = "am"
    IMP = "imp"
    ER = "er"


class SubStat(str, Enum):
    CR = "cr"
    CD = "cd"
    ATK_PCT = "atk_pct"
    ATK_FLAT = "atk_flat"
    HP_PCT = "hp_pct"
    HP_FLAT = "hp_flat"
    DEF_PCT = "def_pct"
    DEF_FLAT = "def_flat"
    AP = "ap"
    PEN = "pen"


class AnomalyBar(str, Enum):
    PHYSICAL = "physical"
    FIRE = "fire"
    ICE = "ice"
    FROST = "frost"
    ELECTRIC = "electric"
    ETHER = "ether"
    WIND = "wind"
    LUMIFLUX = "lumiflux"


class DecibelSync(str, Enum):
    ALIGNED = "aligned"
    DOUBLE_ULT = "double_ult"
    SEQUENTIAL = "sequential"


class ParamStatus(str, Enum):
    VERIFIED = "verified"
    VERIFIED_BY_REF = "verified_by_ref"
    PROVISIONAL = "provisional"
    UNVERIFIED = "unverified"