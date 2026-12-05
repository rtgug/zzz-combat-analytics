"""代理人模型（对应 01 §4.1）。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from .enums import Element, Specialty


class CoreStats(BaseModel):
    """核心被动提供的属性。核心白字吃 ATK%，固定攻击不吃。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    base_atk_bonus: float = Field(default=0.0, ge=0.0)
    flat_atk: float = Field(default=0.0, ge=0.0)
    crit_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    crit_dmg: float = Field(default=0.0, ge=0.0)
    hp_pct: float = Field(default=0.0, ge=0.0)


class AgentProfile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    agent_id: str = Field(min_length=1)
    name_zh: str = Field(min_length=1)
    name_en: str | None = None
    element: Element
    specialty: Specialty
    faction: str = ""

    level: int = Field(default=60, ge=1, le=60)
    base_hp: float = Field(gt=0.0)
    base_atk: float = Field(gt=0.0)
    base_def: float = Field(gt=0.0)
    impact: float = Field(gt=0.0)
    energy_regen: float = Field(default=1.2, ge=0.0)
    anomaly_mastery: float = Field(ge=0.0)
    anomaly_proficiency: float = Field(ge=0.0)

    core_rank: int = Field(default=6, ge=0, le=6)
    core_stats: CoreStats = Field(default_factory=CoreStats)

    #: 命破专属：HP → 贯穿力转化率
    sheer_force_hp_conv: float = Field(default=0.0, ge=0.0, le=1.0)
    #: 锋御专属：基础撕裂伤
    lac_dmg_base: float = Field(default=0.0, ge=0.0)
    #: 极性紊乱比例（南宫羽 0.25，其余默认 0.15）
    polarity_fraction: float = Field(default=0.15, ge=0.0, le=1.0)

    @property
    def is_rupture(self) -> bool:
        return self.specialty is Specialty.RUPTURE

    @property
    def is_armorer(self) -> bool:
        return self.specialty is Specialty.ARMORER