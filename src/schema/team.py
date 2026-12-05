"""队伍与排轴模型（对应 01 §4.3）。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .enums import DecibelSync, SkillTag


class TeamComp(BaseModel):
    """成员**有序**：位置决定切换与流明属性的继承对象。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    team_id: str = Field(min_length=1)
    members: tuple[str, str, str]
    carry_id: str = Field(min_length=1)
    rotation_id: str = Field(min_length=1)
    extra_ability: dict[str, bool] = Field(default_factory=dict)
    decibel_sync: DecibelSync = DecibelSync.ALIGNED

    @model_validator(mode="after")
    def _check_carry(self) -> TeamComp:
        if self.carry_id not in self.members:
            raise ValueError(f"carry_id={self.carry_id} 不在成员 {self.members} 中")
        if len(set(self.members)) != 3:
            raise ValueError("三名成员必须互不相同")
        return self


class ActionSpec(BaseModel):
    """排轴中的一个动作。字段一经冻结，采样期间不得变动。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    actor: str = Field(min_length=1)
    move_id: str = Field(min_length=1)
    tag: SkillTag
    duration_sec: float = Field(gt=0.0)
    mv: float = Field(ge=0.0)
    daze: float = Field(default=0.0, ge=0.0)
    buildup: float = Field(default=0.0, ge=0.0)
    energy_gain: float = Field(default=0.0)
    energy_cost: float = Field(default=0.0, ge=0.0)
    decibel_gain: float = Field(default=0.0, ge=0.0)
    field_time_sec: float = Field(default=0.0, ge=0.0)
    assist_points_delta: float = 0.0


class RotationDef(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rotation_id: str = Field(min_length=1)
    team_id: str = Field(min_length=1)
    actions: tuple[ActionSpec, ...] = Field(min_length=1)

    @property
    def duration_sec(self) -> float:
        return sum(a.duration_sec for a in self.actions)