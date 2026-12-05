"""场景、特征、标签与样本行（对应 01 §4.5 / §4.6）。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .enemy import EnemyEnv, StageEnv
from .enums import Element, SlotMain
from .team import TeamComp


class Perturbation(BaseModel):
    """实战扰动：必须进入仿真，影响特征与标签双方（01 §7）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    #: 扰动档位标识，进 sample_id 与样本表（同一底稿的多个扰动靠它区分）
    perturbation_id: str = Field(default="p0", min_length=1)
    #: 人读标签（只用于报告与日志）
    label: str = ""
    dodge_count: int = Field(default=0, ge=0)
    hit_taken: int = Field(default=0, ge=0)
    buff_uptime: dict[str, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_uptime(self) -> Perturbation:
        for key, value in self.buff_uptime.items():
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"覆盖率 {key}={value} 超出 [0, 1]")
        return self


class Scenario(BaseModel):
    """一个底稿：队伍 + 环境 + 指定的 5 号盘 + 扰动。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    scenario_id: str = Field(min_length=1)
    team: TeamComp
    enemy: EnemyEnv
    stage: StageEnv = Field(default_factory=StageEnv)
    disc5_choice: SlotMain
    seed: int = Field(default=20261205, ge=0)
    perturbation: Perturbation = Field(default_factory=Perturbation)


class SampleFeatures(BaseModel):
    """输入白名单（01 §6）。标签类字段不得出现在这里。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    atk_panel: float = Field(ge=0.0)
    atk_pct: float = Field(ge=0.0)
    crit_rate: float = Field(ge=0.0)
    crit_dmg: float = Field(ge=0.0)
    pen_ratio: float = Field(ge=0.0, le=1.0)
    pen_flat: float = Field(ge=0.0)
    dmg_bonus: float = Field(ge=0.0)
    hp_panel: float = Field(ge=0.0)
    anomaly_mastery: float = Field(ge=0.0)
    anomaly_proficiency: float = Field(ge=0.0)
    impact: float = Field(ge=0.0)
    energy_regen: float = Field(ge=0.0)
    sheer_force: float = Field(default=0.0, ge=0.0)

    # --- 轴组（01 §6）：随排轴与扰动变化，标签类量不得混进来 ---
    #: 主 C 的站场时间占比 = 主 C 动作时长 ÷ cycle_sec
    field_time_share_carry: float = Field(default=0.0, ge=0.0, le=1.0)
    #: 轴损秒数（受击/闪避导致的空转）
    dead_time_sec: float = Field(default=0.0, ge=0.0)
    #: 队伍增益的平均覆盖率（扰动档位决定）
    buff_uptime_mean: float = Field(default=1.0, ge=0.0, le=1.0)
    #: 一轮内紊乱触发次数
    disorder_freq_per_cycle: float = Field(default=0.0, ge=0.0)
    #: 一轮内终结技次数
    ult_count: int = Field(default=0, ge=0)

    effective_element: Element
    enemy_def: float = Field(gt=0.0)
    res: dict[Element, float] = Field(default_factory=dict)
    daze_threshold: float = Field(gt=0.0)
    stun_duration_sec: float = Field(gt=0.0)
    weather_id: str = ""
    bangboo_id: str = ""


class SampleLabels(BaseModel):
    """三头标签 + 选盘结论。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    cycle_dps: float = Field(gt=0.0)
    cycle_sec: float = Field(gt=0.0)
    #: 未触发失衡时为 None，不得用比例估算回退
    first_stun_sec: float | None = Field(default=None, ge=0.0)
    direct_share: float = Field(ge=0.0, le=1.0)
    anomaly_share: float = Field(ge=0.0, le=1.0)
    best_slot5: SlotMain
    dps_gap_vs_best: float = Field(default=0.0, ge=0.0)


class Provenance(BaseModel):
    """每行必带，用于复算。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_commit: str = ""
    sim_version: str = "0.1.0"
    seed: int = 0
    schema_version: int = 1
    generator: str = "sim"


class SampleRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    sample_id: str = Field(min_length=1)
    base_recipe_id: str = Field(min_length=1)
    scenario: Scenario
    features: SampleFeatures
    labels: SampleLabels
    provenance: Provenance = Field(default_factory=Provenance)