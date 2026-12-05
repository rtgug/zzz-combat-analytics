"""敌人、邦布与天气模型（对应 01 §4.4）。

邦布（`BangbooUnit`）属于**队伍配置**（`TeamComp.bangboo`，02 §9.1），不属于环境；
本模块只定义它的数值结构，落点（哪个括号、哪个时刻）由 02 §9 与 `sim` 层决定。
"""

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

    @model_validator(mode="after")
    def _check_res(self) -> EnemyEnv:
        for el, value in self.res.items():
            if not -1.0 <= value <= 1.0:
                raise ValueError(f"抗性 {el.value}={value} 超出 [-1, 1]")
        return self


class BangbooUnit(BaseModel):
    """一只邦布的八个通道（02 §9.2）：字段只承载数值，不描述落点。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    bangboo_id: str = Field(min_length=1)
    name_zh: str = ""
    element: Element = Element.PHYSICAL
    #: 失衡速率：加性进 `Daze_hit = Impact × DazeMult × (1 + Σ Daze_bonus)`（02 §5）
    daze_bonus: float = Field(default=0.0, ge=0.0)
    #: 增伤：加性进 `DMG%` 括号，不另开乘区
    team_dmg: float = Field(default=0.0, ge=0.0)
    #: 贯穿协同：加性进命破角色的 `sheer_force`
    team_sheer: float = Field(default=0.0, ge=0.0)
    #: {属性: 条阈值比例}；循环开始时按条阈值捐赠（02 §9.4）
    elem_buildup: dict[Element, float] = Field(default_factory=dict)
    #: 每循环一次的独立伤害倍率，存小数（上游 510% → 5.10，01 §5.5）
    chain_mv: float = Field(default=0.0, ge=0.0)
    #: 固定攻击：加性进 `flat_atk`，不吃 ATK%
    team_atk_flat: float = Field(default=0.0, ge=0.0)
    #: 属性精通：加性进 `anomaly_proficiency`
    team_ap: float = Field(default=0.0, ge=0.0)
    #: 循环开始时每名角色 +er_flat 能量
    er_flat: float = Field(default=0.0, ge=0.0)

    @model_validator(mode="after")
    def _check_buildup(self) -> BangbooUnit:
        for element, ratio in self.elem_buildup.items():
            if not 0.0 <= ratio <= 1.0:
                raise ValueError(
                    f"{self.bangboo_id} 的 {element.value} 积蓄比例 {ratio} 超出 [0, 1]"
                )
        return self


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
    """场地：只承载天气/舞台。**邦布不在这里**——它是队伍配置（02 §9.1）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    weather: WeatherBuff | None = None
