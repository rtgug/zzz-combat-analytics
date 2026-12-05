"""数据契约层：所有跨模块交互只接受这里的模型实例，禁止裸 dict。"""

from __future__ import annotations

from .agent import AgentProfile, CoreStats
from .dataset import DatasetMeta, SplitSpec
from .enemy import BangbooUnit, EnemyEnv, StageEnv, WeatherBuff
from .enums import (
    AnomalyBar,
    DecibelSync,
    Element,
    ParamStatus,
    SkillTag,
    SlotMain,
    Specialty,
    SubStat,
)
from .gear import DiscSetProfile, DiscSlot, Loadout, WEngineProfile
from .sample import (
    Perturbation,
    Provenance,
    SampleFeatures,
    SampleLabels,
    SampleRow,
    Scenario,
)
from .team import ActionSpec, RotationDef, TeamComp

__all__ = [
    "ActionSpec",
    "AgentProfile",
    "AnomalyBar",
    "BangbooUnit",
    "CoreStats",
    "DatasetMeta",
    "DecibelSync",
    "DiscSetProfile",
    "DiscSlot",
    "Element",
    "EnemyEnv",
    "Loadout",
    "ParamStatus",
    "Perturbation",
    "Provenance",
    "RotationDef",
    "SampleFeatures",
    "SampleLabels",
    "SampleRow",
    "Scenario",
    "SkillTag",
    "SlotMain",
    "Specialty",
    "SplitSpec",
    "StageEnv",
    "SubStat",
    "TeamComp",
    "WEngineProfile",
    "WeatherBuff",
]