"""敌人、邦布与天气模型（对应 01 §4.4）。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .enums import Element


def _zero_res() -> dict[Element, float]:
    return {el: 0.0 for el in Element}


class EnemyEnv(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    enemy_id: str = Field(min_length=1)
    level: int = Field(default=70, ge=1, le=99)
    #: 60 级后不再随等级增长
    enemy_def: float = Field(gt=0.0)
    res: dict[Element, float] = Field(default_factory=_zero_res)
    daze_threshold: float = Field(default=4200.0, ge=1500.0)
    stun_duration_sec: float = Field(default=12.0, gt=0.0)
    stun_dmg_multiplier: float = Field(default=1.5, ge=1.0)
    anomaly_gauge_base: float = Field(default=1000.0, gt=0.0)
    anom_threshold_scale: float = Field(default=1.0, ge=0.5)
    #: 每次异常后积蓄条膨胀率（02 §6.1）；0 = 不膨胀
    buildup_resist_growth: float = Field(default=0.0, ge=0.0)
    weather_id: str = ""
    bangboo_id: str = ""

    @model_validator(mode="after")
    def _check_res(self) -> EnemyEnv:
        for el, value in self.res.items():
            if not -1.0 <= value <= 1.0:
                raise ValueError(f"抗性 {el.value}={value} 超出 [-1, 1]")
        return self


class BangbooUnit(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    bangboo_id: str = Field(min_length=1)
    name_zh: str = ""
    element: Element = Element.PHYSICAL
    daze_bonus: float = Field(default=0.0, ge=0.0)
    elem_buildup: dict[Element, float] = Field(default_factory=dict)
    chain_mv: float = Field(default=0.0, ge=0.0)
    team_atk_flat: float = Field(default=0.0, ge=0.0)
    team_ap: float = Field(default=0.0, ge=0.0)
    er_flat: float = Field(default=0.0, ge=0.0)


class WeatherBuff(BaseModel):
    """天气/舞台：每个字段对应一个具名括号，禁止整体乘系数。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    weather_id: str = Field(min_length=1)
    name_zh: str = ""
    dmg_bonus: float = 0.0
    atk_pct: float = 0.0
    def_pct: float = 0.0
    crit_rate: float = 0.0
    crit_dmg: float = 0.0
    def_shred: float = 0.0
    res_shred: float = 0.0
    dmg_anom: float = 0.0
    dmg_disorder: float = 0.0
    ap: float = 0.0
    sheer_dmg: float = 0.0
    lac_dmg: float = 0.0
    sharp_dmg: float = 0.0
    stun_dmg_bonus: float = 0.0


class StageEnv(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    weather: WeatherBuff | None = None
    bangboo: BangbooUnit | None = None