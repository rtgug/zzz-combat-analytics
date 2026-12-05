"""队伍与排轴模型（对应 01 §4.3）。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .agent import AgentProfile
from .enemy import BangbooUnit
from .enums import DecibelSync, SkillTag
from .gear import Loadout


class TeamComp(BaseModel):
    """成员**有序**：位置决定切换与流明属性的继承对象。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    team_id: str = Field(min_length=1)
    members: tuple[str, str, str]
    carry_id: str = Field(min_length=1)
    rotation_id: str = Field(min_length=1)
    extra_ability: dict[str, bool] = Field(default_factory=dict)
    decibel_sync: DecibelSync = DecibelSync.ALIGNED
    #: 邦布是**队伍配置**的一部分（02 §9.1）；None = 不带邦布（消融档，样本表落空串）
    bangboo: BangbooUnit | None = None

    @property
    def team_config_id(self) -> str:
        """队伍配置档标识：`t_miyabi#b_sharkboo` / `t_miyabi#none`。

        进 `sample_id` 与 `base_recipe_id`，这样「带邦布 / 不带」是两组不同的底稿；
        `team_id` 本身仍是 5 个值，模型的队伍 one-hot 不受影响。
        """
        suffix = self.bangboo.bangboo_id if self.bangboo is not None else "none"
        return f"{self.team_id}#{suffix}"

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

class TeamBuff(BaseModel):
    """队伍增益基线：队友/套装/音擎里**尚未逐角色建模**的那部分增益。

    只放两个已经确认会影响 5 号盘排序的括号：增伤与攻击%。数值是**校准值**
    （02 §13 要求复现「953 属伤领先、1200 穿透反超」的排序），不是实测值；
    等队友系统落地后，这里的值应被逐角色的真实增益替换。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    dmg_bonus: float = Field(default=0.0, ge=0.0)
    atk_pct: float = Field(default=0.0, ge=0.0)
    #: 校准依据（写进 manifest 与报告）
    source: str = ""


class TeamRecipe(BaseModel):
    """一支队伍的静态底稿：队伍（含邦布）+ 三名角色 + 三套配装 + 排轴。

    环境（敌防/抗性/天气）不在这里，由采样网格逐格给出，
    这样同一份底稿可以被扫过整个环境矩阵，而底稿本身保持不变。
    邦布在 `team.bangboo` 里：每队两个配置档 = 两份 TeamRecipe（02 §9.1）。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    team: TeamComp
    agents: tuple[AgentProfile, AgentProfile, AgentProfile]
    loadouts: tuple[Loadout, Loadout, Loadout]
    rotation: RotationDef
    buff: TeamBuff = Field(default_factory=TeamBuff)

    @model_validator(mode="after")
    def _check_consistency(self) -> TeamRecipe:
        agent_ids = tuple(agent.agent_id for agent in self.agents)
        if agent_ids != self.team.members:
            raise ValueError(f"角色顺序 {agent_ids} 与队伍成员 {self.team.members} 不一致")
        loadout_ids = tuple(loadout.agent_id for loadout in self.loadouts)
        if loadout_ids != agent_ids:
            raise ValueError(f"配装顺序 {loadout_ids} 与角色顺序 {agent_ids} 不一致")
        if self.rotation.team_id != self.team.team_id:
            raise ValueError(
                f"排轴属于 {self.rotation.team_id}，与队伍 {self.team.team_id} 不符"
            )
        return self