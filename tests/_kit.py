"""测试夹具（文件名不以 test_ 开头，不会被 pytest 收集）。

固定配装 + 冒烟队伍 + 冒烟排轴，供 test_sim_* 共用，避免同一套数值抄三份。
"""

from __future__ import annotations

from functools import lru_cache

from src.etl import load_agents
from src.schema import (
    ActionSpec,
    AgentProfile,
    DiscSlot,
    EnemyEnv,
    Loadout,
    RotationDef,
    SkillTag,
    SlotMain,
    StageEnv,
    SubStat,
    TeamComp,
)

#: 固定配装（smoke 用）：4 号 CD 0.48、6 号 ATK% 0.30、1–3 号固定值；
#: 副词条按三仓核查 §5.1 的锁定词条折算（CR 0.24 / CD 0.48 / ATK% 0.24 的 1/6）。
SUB_ROLL = {SubStat.CR: 0.04, SubStat.CD: 0.08, SubStat.ATK_PCT: 0.04}

SMOKE_MEMBERS = ("miyabi", "nangong", "yuzuha")
SMOKE_ENEMY = EnemyEnv(enemy_id="boss_953", enemy_def=952.8, daze_threshold=4200.0)


def make_discs(slot5: SlotMain = SlotMain.ELEM, slot5_value: float = 0.30) -> tuple[DiscSlot, ...]:
    mains: dict[int, tuple[SlotMain, float]] = {
        1: (SlotMain.HP_FLAT, 2200.0),
        2: (SlotMain.ATK_FLAT, 316.0),
        3: (SlotMain.DEF_FLAT, 184.0),
        4: (SlotMain.CD, 0.48),
        5: (slot5, slot5_value),
        6: (SlotMain.ATK_PCT, 0.30),
    }
    return tuple(
        DiscSlot(slot=slot, set_id="smoke", main_stat=main, main_value=value, subs=SUB_ROLL)
        for slot, (main, value) in mains.items()
    )


def make_loadout(
    agent_id: str, slot5: SlotMain = SlotMain.ELEM, slot5_value: float = 0.30
) -> Loadout:
    return Loadout(agent_id=agent_id, discs=make_discs(slot5, slot5_value))


@lru_cache(maxsize=1)
def agent_catalog() -> tuple[AgentProfile, ...]:
    return load_agents()


def agent_of(agent_id: str) -> AgentProfile:
    return {agent.agent_id: agent for agent in agent_catalog()}[agent_id]


def smoke_agents() -> tuple[AgentProfile, AgentProfile, AgentProfile]:
    return (agent_of("miyabi"), agent_of("nangong"), agent_of("yuzuha"))


def smoke_loadouts() -> tuple[Loadout, Loadout, Loadout]:
    return tuple(make_loadout(agent_id) for agent_id in SMOKE_MEMBERS)  # type: ignore[return-value]


def smoke_team(rotation_id: str = "r_smoke") -> TeamComp:
    return TeamComp(
        team_id="t_miyabi",
        members=SMOKE_MEMBERS,
        carry_id="miyabi",
        rotation_id=rotation_id,
    )


def smoke_rotation(daze: float | None = None) -> RotationDef:
    """三段冒烟轴：星见雅强E → 南宫羽普攻 → 柚叶普攻。

    ``daze`` 传 None 用「第二段打满失衡」的默认值，传 0 得到不会失衡的对照轴。
    """
    ex_daze = 25.0 if daze is None else daze
    second_daze = 40.0 if daze is None else daze
    third_daze = 20.0 if daze is None else daze
    return RotationDef(
        rotation_id="r_smoke",
        team_id="t_miyabi",
        actions=(
            ActionSpec(
                actor="miyabi",
                move_id="ex",
                tag=SkillTag.EX_SPECIAL,
                duration_sec=2.5,
                mv=8.0,
                daze=ex_daze,
                buildup=1200.0,
            ),
            ActionSpec(
                actor="nangong",
                move_id="basic1",
                tag=SkillTag.BASIC,
                duration_sec=1.5,
                mv=3.0,
                daze=second_daze,
                buildup=1200.0,
            ),
            ActionSpec(
                actor="yuzuha",
                move_id="basic1",
                tag=SkillTag.BASIC,
                duration_sec=1.0,
                mv=2.0,
                daze=third_daze,
                buildup=400.0,
            ),
        ),
    )


def smoke_stage() -> StageEnv:
    return StageEnv()

#: 03 §2 的八支实验队伍（成员顺序固定；琉音、橘福福分别在两队复用）
TEAMS: dict[str, tuple[str, str, str]] = {
    "t_miyabi": ("miyabi", "nangong", "yuzuha"),
    "t_yixuan": ("yixuan", "dialyn", "lucia"),
    "t_ye": ("ye_shunguang", "dialyn", "chinatsu"),
    "t_remielle": ("remielle", "promia", "fione"),
    "t_wanchang": ("wanchang", "robin", "norma"),
    "t_yixuan_fufu": ("yixuan", "fufu", "dapan"),
    "t_evelyn": ("evelyn", "fufu", "astra"),
    "t_clara": ("clara", "roxy", "rina"),
}


def team_agents(team_id: str) -> tuple[AgentProfile, AgentProfile, AgentProfile]:
    ids = TEAMS[team_id]
    return (agent_of(ids[0]), agent_of(ids[1]), agent_of(ids[2]))


def team_loadouts(team_id: str) -> tuple[Loadout, Loadout, Loadout]:
    ids = TEAMS[team_id]
    return tuple(make_loadout(agent_id) for agent_id in ids)  # type: ignore[return-value]


def make_team(team_id: str, rotation_id: str) -> TeamComp:
    return TeamComp(
        team_id=team_id,
        members=TEAMS[team_id],
        carry_id=TEAMS[team_id][0],
        rotation_id=rotation_id,
    )
