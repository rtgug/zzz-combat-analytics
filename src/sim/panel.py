"""面板装配：AgentProfile + Loadout (+ StageEnv) → 可直接代入乘区的 Panel。

口径（01 §4.1、02 §3.1、§4）：

- 最终攻击 = (base_atk + 核心白字) × (1 + ATK%) + 固定攻击；核心白字吃 ATK%，固定攻击不吃。
- 暴击率 / 暴伤从游戏常量 0.05 / 0.50 起算，核心与驱动盘加进同一个括号。
- 5 号盘属伤进 DMG% 括号，穿透率进防御区，两者不可互换（所以 Panel 分列 dmg_bonus / pen_ratio）。
- 锋御的基础区是**局内防御**：def_panel = base_def × (1 + def_pct) + 250 × 核心系数 + 固定防御。
- 邦布是**队伍配置档**（02 §9.1），只有四个通道落在面板括号里：`team_dmg` → DMG%、`team_atk_flat` → 固定攻击、
  `team_ap` → 属性精通、`team_sheer` → 命破贯穿力；其余四个通道（失衡/连携/积蓄/能量）只在时间轴里生效。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict, Field

from src.engine import atk_panel, combat_def, sheer_force
from src.engine.constants import BASE_CRIT_DMG, BASE_CRIT_RATE
from src.schema import (
    AgentProfile,
    BangbooUnit,
    Element,
    Loadout,
    SlotMain,
    Specialty,
    StageEnv,
    SubStat,
    TeamBuff,
)

#: 核心档位对「250 × 核心系数」的缩放（参考仓 CORE_STAT_SCALE，F=6 为 1.0）
CORE_COEF_BY_RANK: dict[int, float] = {
    0: 0.0,
    1: 0.33,
    2: 0.50,
    3: 0.67,
    4: 0.83,
    5: 0.92,
    6: 1.00,
}


class Panel(BaseModel):
    """一名角色在局外/进场瞬间的完整面板。所有加成都已落到对应括号。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    agent_id: str
    element: Element
    specialty: Specialty
    base_atk: float
    atk_pct: float
    flat_atk: float
    atk_panel: float
    crit_rate: float
    crit_dmg: float
    pen_ratio: float
    pen_flat: float
    dmg_bonus: float
    hp_panel: float
    base_def: float
    def_pct: float
    flat_def: float
    def_panel: float
    anomaly_mastery: float
    anomaly_proficiency: float
    impact: float
    energy_regen: float
    sheer_force: float


class Actor(BaseModel):
    """参战角色 = 队伍位置 + 面板 + 实际结算属性（流明已按队伍顺序继承）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    index: int = Field(ge=0, le=2)
    agent: AgentProfile
    panel: Panel
    effective_element: Element


@dataclass
class _Buckets:
    """驱动盘词条与天气加成的汇总桶；只在本模块内流转。"""

    atk_pct: float = 0.0
    flat_atk: float = 0.0
    hp_pct: float = 0.0
    flat_hp: float = 0.0
    def_pct: float = 0.0
    flat_def: float = 0.0
    crit_rate: float = 0.0
    crit_dmg: float = 0.0
    ap: float = 0.0
    am_pct: float = 0.0
    impact_pct: float = 0.0
    er_pct: float = 0.0
    dmg_bonus: float = 0.0
    pen_ratio: float = 0.0
    pen_flat: float = 0.0
    items: list[str] = field(default_factory=list)


def _accumulate(bucket: _Buckets, stat: SlotMain, value: float) -> None:
    if stat is SlotMain.ATK_PCT:
        bucket.atk_pct += value
    elif stat is SlotMain.ATK_FLAT:
        bucket.flat_atk += value
    elif stat is SlotMain.HP_PCT:
        bucket.hp_pct += value
    elif stat is SlotMain.HP_FLAT:
        bucket.flat_hp += value
    elif stat is SlotMain.DEF_PCT:
        bucket.def_pct += value
    elif stat is SlotMain.DEF_FLAT:
        bucket.flat_def += value
    elif stat is SlotMain.CR:
        bucket.crit_rate += value
    elif stat is SlotMain.CD:
        bucket.crit_dmg += value
    elif stat is SlotMain.AP:
        bucket.ap += value
    elif stat is SlotMain.AM:
        bucket.am_pct += value
    elif stat is SlotMain.IMP:
        bucket.impact_pct += value
    elif stat is SlotMain.ER:
        bucket.er_pct += value
    elif stat is SlotMain.ELEM:
        bucket.dmg_bonus += value
    elif stat is SlotMain.PEN:
        bucket.pen_ratio += value
    else:  # pragma: no cover - 枚举已覆盖全部主词条
        raise ValueError(f"未处理的主词条 {stat.value}")


def _accumulate_sub(bucket: _Buckets, stat: SubStat, value: float) -> None:
    if stat is SubStat.CR:
        bucket.crit_rate += value
    elif stat is SubStat.CD:
        bucket.crit_dmg += value
    elif stat is SubStat.ATK_PCT:
        bucket.atk_pct += value
    elif stat is SubStat.ATK_FLAT:
        bucket.flat_atk += value
    elif stat is SubStat.HP_PCT:
        bucket.hp_pct += value
    elif stat is SubStat.HP_FLAT:
        bucket.flat_hp += value
    elif stat is SubStat.DEF_PCT:
        bucket.def_pct += value
    elif stat is SubStat.DEF_FLAT:
        bucket.flat_def += value
    elif stat is SubStat.AP:
        bucket.ap += value
    elif stat is SubStat.PEN:
        bucket.pen_flat += value
    else:  # pragma: no cover
        raise ValueError(f"未处理的副词条 {stat.value}")


def _collect(
    loadout: Loadout,
    stage: StageEnv | None,
    bangboo: BangbooUnit | None = None,
) -> _Buckets:
    bucket = _Buckets()
    for disc in loadout.discs:
        _accumulate(bucket, disc.main_stat, disc.main_value)
        bucket.items.append(f"disc{disc.slot}:{disc.main_stat.value}")
        for sub, value in disc.subs.items():
            _accumulate_sub(bucket, sub, value)
    if loadout.engine is not None:
        _accumulate_sub(bucket, loadout.engine.sub_stat, loadout.engine.sub_value)
    weather = stage.weather if stage is not None else None
    if weather is not None:
        bucket.atk_pct += weather.atk_pct
        bucket.def_pct += weather.def_pct
        bucket.crit_rate += weather.crit_rate
        bucket.crit_dmg += weather.crit_dmg
        bucket.ap += weather.ap
        bucket.dmg_bonus += weather.dmg_bonus
    # 邦布属于队伍配置（02 §9.1）：固定攻击不吃 ATK%、精通只进异常伤害、增伤进 DMG% 括号
    if bangboo is not None:
        bucket.flat_atk += bangboo.team_atk_flat
        bucket.ap += bangboo.team_ap
        bucket.dmg_bonus += bangboo.team_dmg
    return bucket


def build_panel(
    agent: AgentProfile,
    loadout: Loadout,
    stage: StageEnv | None = None,
    buff: TeamBuff | None = None,
    bangboo: BangbooUnit | None = None,
) -> Panel:
    """装配面板。只做「加总到括号」，不做任何伤害结算。

    ``buff`` 是**队伍增益基线**（队友/套装/音擎里尚未逐角色建模的部分），
    加进攻击% 与增伤两个括号；它的来源与校准依据写在 teams.yaml。

    `bangboo` 是队伍配置档的邦布（02 §9.1）：`team_dmg` / `team_atk_flat` / `team_ap` 落到括号，
    `team_sheer` 只加在命破角色的贯穿力上。
    """
    if loadout.agent_id != agent.agent_id:
        raise ValueError(f"配装属于 {loadout.agent_id}，与角色 {agent.agent_id} 不符")
    bucket = _collect(loadout, stage, bangboo)
    core = agent.core_stats

    atk_pct = bucket.atk_pct + (buff.atk_pct if buff is not None else 0.0)
    flat_atk = bucket.flat_atk + core.flat_atk
    atk_value = atk_panel(agent.base_atk, core.base_atk_bonus, atk_pct, flat_atk)

    hp_pct = bucket.hp_pct + core.hp_pct
    hp_panel_value = agent.base_hp * (1.0 + hp_pct) + bucket.flat_hp

    core_coef = CORE_COEF_BY_RANK[agent.core_rank]
    def_value = combat_def(agent.base_def, bucket.def_pct, core_coef, bucket.flat_def)

    crit_rate = BASE_CRIT_RATE + core.crit_rate + bucket.crit_rate
    crit_dmg = BASE_CRIT_DMG + core.crit_dmg + bucket.crit_dmg

    mastery = agent.anomaly_mastery * (1.0 + bucket.am_pct)
    proficiency = agent.anomaly_proficiency + bucket.ap

    sheer = 0.0
    if agent.is_rupture:
        sheer = sheer_force(atk_value, hp_panel_value, agent.sheer_force_hp_conv)
        # 邦布的贯穿协同是加性的（02 §9.2）；非命破角色没有贯穿力，不参与结算
        if bangboo is not None:
            sheer += bangboo.team_sheer

    return Panel(
        agent_id=agent.agent_id,
        element=agent.element,
        specialty=agent.specialty,
        base_atk=agent.base_atk,
        atk_pct=atk_pct,
        flat_atk=flat_atk,
        atk_panel=atk_value,
        crit_rate=crit_rate,
        crit_dmg=crit_dmg,
        pen_ratio=bucket.pen_ratio,
        pen_flat=bucket.pen_flat,
        dmg_bonus=bucket.dmg_bonus + (buff.dmg_bonus if buff is not None else 0.0),
        hp_panel=hp_panel_value,
        base_def=agent.base_def,
        def_pct=bucket.def_pct,
        flat_def=bucket.flat_def,
        def_panel=def_value,
        anomaly_mastery=mastery,
        anomaly_proficiency=proficiency,
        impact=agent.impact * (1.0 + bucket.impact_pct),
        energy_regen=agent.energy_regen * (1.0 + bucket.er_pct),
        sheer_force=sheer,
    )


def build_actors(
    *,
    team_members: tuple[str, str, str],
    agents: tuple[AgentProfile, AgentProfile, AgentProfile],
    loadouts: tuple[Loadout, Loadout, Loadout],
    stage: StageEnv | None = None,
    buff: TeamBuff | None = None,
    bangboo: BangbooUnit | None = None,
) -> tuple[Actor, Actor, Actor]:
    """按队伍顺序装配三名角色，并把流明属性按「下一位」解析成 effective_element。"""
    panels: list[Panel] = []
    for index, agent in enumerate(agents):
        if agent.agent_id != team_members[index]:
            raise ValueError(
                f"第 {index} 位应为 {team_members[index]}，实际拿到 {agent.agent_id}"
            )
        if loadouts[index].agent_id != agent.agent_id:
            raise ValueError(f"第 {index} 位配装属于 {loadouts[index].agent_id}")
        panels.append(build_panel(agent, loadouts[index], stage, buff, bangboo))

    actors: list[Actor] = []
    for index, agent in enumerate(agents):
        effective = panels[index].element
        if effective is Element.LUMIFLUX:
            effective = _inherit_element(panels, index)
        actors.append(
            Actor(index=index, agent=agent, panel=panels[index], effective_element=effective)
        )
    return (actors[0], actors[1], actors[2])


def _inherit_element(panels: list[Panel], index: int) -> Element:
    """流明：按队伍顺序继承下一位的属性；整队都是流明则报错（01 §5.1）。"""
    for step in range(1, len(panels) + 1):
        candidate = panels[(index + step) % len(panels)].element
        if candidate is not Element.LUMIFLUX:
            return candidate
    raise ValueError("整队都是流明属性，无法继承 effective_element")