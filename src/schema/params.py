"""参数表溯源契约（对应 specs/01-etl-schema.md §4.6）。

`data/params/*` 的每一行/每一条都是一条「取值记录」：数值 + 单位 + 来源 + 状态。
数值本身由各自的物理模型承载（`AgentProfile`、`AnomalyBarParam`…），
本模块只补**来源**这一层，避免把溯源信息塞进物理模型。
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .agent import AgentProfile
from .enemy import BangbooUnit, WeatherBuff
from .enums import Element, ParamStatus

#: base_atk 口径。
#: - `explicit`：纯白字与核心白字分列（base_atk + core_stats.base_atk_bonus）
#: - `merged`：上游只给出合并面板，核心白字已含在 base_atk 里，core_stats.base_atk_bonus 必为 0
PanelBasis = Literal["explicit", "merged"]


class SourcedRecord(BaseModel):
    """取值记录的来源四件套：缺任何一项都视为不可复算。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: str = Field(min_length=1)
    source_ref: str = Field(min_length=1)
    verified_on: date
    status: ParamStatus


class ParamProvenance(SourcedRecord):
    """代理人参数行额外的口径信息：上游行 id 与白字口径。"""

    source_record_id: str = Field(min_length=1)
    panel_basis: PanelBasis

    @property
    def is_merged_panel(self) -> bool:
        return self.panel_basis == "merged"


class AgentParamRecord(BaseModel):
    """代理人参数行 = 面板模型 + 溯源。

    字段顺序刻意固定为「先模型、后溯源」，避免调用方把来源字段顺手塞进 `AgentProfile`。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    profile: AgentProfile
    provenance: ParamProvenance
    #: 上游（ZZZ_DMG_OPT）的键；只在有该仓数据的行上填写，用于公式对拍
    upstream_key: str = ""
    #: 机制备注：只写「这一行的数值为什么长这样」，不写结论
    note: str = ""

    @property
    def agent_id(self) -> str:
        return self.profile.agent_id


class BangbooParamRecord(BaseModel):
    """一只邦布 = 战斗数值（`BangbooUnit`）+ 溯源 + 评级/阵营（只用于报告与图表）。

    字段顺序同 `AgentParamRecord`：先模型、后溯源，避免调用方把来源字段塞进物理模型。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    unit: BangbooUnit
    #: 评级（S / A）与阵营，仅记录用，不参与结算
    rank: str = ""
    camp: str = ""
    provenance: SourcedRecord
    note: str = ""

    @property
    def bangboo_id(self) -> str:
        return self.unit.bangboo_id


class BangbooCatalog(BaseModel):
    """`data/params/bangboos.yaml` 的根节点（01 §4.6.3）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: int = Field(ge=1)
    updated_on: date
    bangboos: tuple[BangbooParamRecord, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_unique(self) -> BangbooCatalog:
        ids = [item.bangboo_id for item in self.bangboos]
        if len(set(ids)) != len(ids):
            raise ValueError(f"邦布 id 重复：{ids}")
        return self


class ResProfile(BaseModel):
    """一种抗性剖面：弱点记负、抗性记正（02 §4）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    profile_id: str = Field(min_length=1)
    label: str = ""
    res: dict[Element, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_res(self) -> ResProfile:
        for element, value in self.res.items():
            if not -1.0 <= value <= 1.0:
                raise ValueError(f"抗性 {element.value}={value} 超出 [-1, 1]")
        return self


class EnvironmentGrid(BaseModel):
    """采样网格：敌防档位 × 抗性剖面 × 天气（01 §7）。

    邦布**不在**环境里（02 §9.1）：它是队伍配置档（`teams.yaml` 的 `bangboo` / `bangboo_alt`），
    所以 7 × 3 × 2 = 42 格（B4 重构前是 84 格）。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: int = Field(ge=1)
    updated_on: date
    enemy_def_levels: tuple[float, ...] = Field(min_length=1)
    daze_threshold: float = Field(default=4200.0, gt=0.0)
    stun_duration_sec: float = Field(default=12.0, gt=0.0)
    res_profiles: tuple[ResProfile, ...] = Field(min_length=1)
    weathers: tuple[WeatherBuff, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_unique(self) -> EnvironmentGrid:
        if any(level <= 0.0 for level in self.enemy_def_levels):
            raise ValueError("敌防档位必须为正")
        if len(set(self.enemy_def_levels)) != len(self.enemy_def_levels):
            raise ValueError("敌防档位重复")
        for name, ids in (
            ("抗性剖面", [item.profile_id for item in self.res_profiles]),
            ("天气", [item.weather_id for item in self.weathers]),
        ):
            if len(set(ids)) != len(ids):
                raise ValueError(f"{name} id 重复：{ids}")
        return self

class SimParams(BaseModel):
    """引擎的可注入参数（03 §8.1 的 E13 扫描集）。

    默认值必须与 ``data/params/anomaly.yaml`` 和 ``src/engine/constants.py`` 一致；
    它们只是「把常量搬到可配置位置」，不代表引入新的物理假设。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    anomaly_level_mult: float = Field(default=2.0, gt=0.0)
    buildup_mastery_exp: float = Field(default=0.55, gt=0.0)
    buildup_bonus_exp: float = Field(default=0.45, gt=0.0)
    disorder_icd_sec: float = Field(default=3.0, ge=0.0)
    #: 积蓄模型：power = (AM/130)^0.55 幂律；linear = AM/115 旧估算路径（02 §6.1 的对照）
    buildup_model: Literal["power", "linear"] = "power"
    #: 锋御基础撕裂伤覆盖值；None = 用角色面板自带的 lac_dmg_base
    armorer_lac_base: float | None = Field(default=None, ge=0.0)


#: 与参数表一致的默认参数
DEFAULT_SIM_PARAMS = SimParams()