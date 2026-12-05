"""数据契约层：所有跨模块交互只接受这里的模型实例，禁止裸 dict。"""

from __future__ import annotations

from .agent import AgentProfile, CoreStats
from .anomaly import AnomalyBarParam, AnomalyGlobalParam, AnomalyParams
from .dataset import DatasetMeta, DatasetSplit, SplitSpec, TabularSample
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
from .params import (
    DEFAULT_SIM_PARAMS,
    AgentParamRecord,
    BangbooCatalog,
    BangbooParamRecord,
    EnvironmentGrid,
    SimParams,
    PanelBasis,
    ParamProvenance,
    ResProfile,
    SourcedRecord,
)
from .sample import (
    Perturbation,
    Provenance,
    SampleFeatures,
    SampleLabels,
    SampleRow,
    Scenario,
)
from .team import ActionSpec, RotationDef, TeamBuff, TeamComp, TeamRecipe

__all__ = [
    "ActionSpec",
    "AgentParamRecord",
    "AgentProfile",
    "AnomalyBar",
    "AnomalyBarParam",
    "AnomalyGlobalParam",
    "AnomalyParams",
    "BangbooCatalog",
    "BangbooParamRecord",
    "BangbooUnit",
    "CoreStats",
    "DatasetMeta",
    "DatasetSplit",
    "DEFAULT_SIM_PARAMS",
    "DecibelSync",
    "DiscSetProfile",
    "DiscSlot",
    "EnvironmentGrid",
    "Element",
    "EnemyEnv",
    "Loadout",
    "PanelBasis",
    "ParamProvenance",
    "ParamStatus",
    "Perturbation",
    "Provenance",
    "ResProfile",
    "RotationDef",
    "SampleFeatures",
    "SampleLabels",
    "SampleRow",
    "Scenario",
    "SkillTag",
    "SimParams",
    "SlotMain",
    "SourcedRecord",
    "Specialty",
    "SplitSpec",
    "StageEnv",
    "SubStat",
    "TabularSample",
    "TeamBuff",
    "TeamComp",
    "TeamRecipe",
    "WEngineProfile",
    "WeatherBuff",
]