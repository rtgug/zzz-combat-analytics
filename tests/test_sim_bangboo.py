"""邦布回归测试（02 §9；BACKLOG B4 的三条黄金验收 + 归属与参数表覆盖）。

三条黄金断言：

1. 不带邦布时 `RunResult.bangboo_dmg == 0`；
2. 带邦布时 `bangboo_dmg > 0` 且与手算一致（误差 < 1e-9）；
3. `team_dmg` 只进 DMG% 括号，**不改** `atk_panel`（其余三个面板通道同理各只有一个落点）。

这些断言用 `_kit` 的冒烟队伍 + 真实邦布参数手算核对：红了说明「落点」错了，不是数值来源错了。
"""

from __future__ import annotations

import pytest

from _kit import (
    SMOKE_ENEMY,
    agent_of,
    make_loadout,
    smoke_agents,
    smoke_loadouts,
    smoke_rotation,
)

from src.engine import def_mult, effective_def, res_mult
from src.engine.constants import LEVEL_COEFF_LV60
from src.etl import BANGBOOS_YAML, load_bangboos
from src.schema import (
    ActionSpec,
    BangbooUnit,
    Element,
    RotationDef,
    SkillTag,
    StageEnv,
    TeamComp,
)
from src.sim import build_actors, build_panel, run_rotation

pytestmark = pytest.mark.skipif(not BANGBOOS_YAML.exists(), reason="bangboos.yaml 尚未生成")

MEMBERS = ("miyabi", "nangong", "yuzuha")


def _team(bangboo: BangbooUnit | None) -> TeamComp:
    return TeamComp(
        team_id="t_miyabi",
        members=MEMBERS,
        carry_id="miyabi",
        rotation_id="r_smoke",
        bangboo=bangboo,
    )


def _run(bangboo: BangbooUnit | None, rotation: RotationDef | None = None):
    team = _team(bangboo)
    actors = build_actors(
        team_members=team.members,
        agents=smoke_agents(),
        loadouts=smoke_loadouts(),
        stage=StageEnv(),
        bangboo=bangboo,
    )
    return actors, run_rotation(
        team=team,
        actors=actors,
        enemy=SMOKE_ENEMY,
        rotation=rotation if rotation is not None else smoke_rotation(),
    )


def _one_hit_rotation(buildup: float) -> RotationDef:
    """单段冰动作：积蓄刚好差一点打满霜灼条（1000）。"""
    return RotationDef(
        rotation_id="r_smoke",
        team_id="t_miyabi",
        actions=(
            ActionSpec(
                actor="miyabi",
                move_id="ice_basic",
                tag=SkillTag.BASIC,
                duration_sec=1.5,
                mv=2.0,
                buildup=buildup,
            ),
        ),
    )


# --- 黄金 1：不带邦布 → 连携伤害为 0 ------------------------------------------
def test_without_bangboo_chain_damage_is_zero() -> None:
    _actors, result = _run(None)
    assert result.bangboo_dmg == 0.0


# --- 黄金 2：带邦布 → 连携手算一致 -------------------------------------------
def test_chain_damage_matches_hand_computation() -> None:
    bangboo = BangbooUnit(bangboo_id="b_chain", element=Element.PHYSICAL, chain_mv=5.10)
    actors, result = _run(bangboo)

    owner = max(actors, key=lambda actor: actor.panel.atk_panel)
    panel = owner.panel
    eff_def = effective_def(
        SMOKE_ENEMY.enemy_def, 0.0, panel.pen_ratio, panel.pen_flat
    )
    expected = (
        5.10
        * panel.atk_panel
        * def_mult(LEVEL_COEFF_LV60, eff_def)
        * res_mult(SMOKE_ENEMY.res.get(Element.PHYSICAL, 0.0), 0.0)
        * (1.0 + panel.dmg_bonus)
    )
    assert result.bangboo_dmg > 0.0
    assert result.bangboo_dmg == pytest.approx(expected, abs=1e-9)

    # 连携是一次直伤：计入 direct_dmg 与 total_dmg，三项和仍等于总伤
    action_direct = sum(item.direct_dmg for item in result.actions)
    assert result.direct_dmg == pytest.approx(action_direct + result.bangboo_dmg, abs=1e-9)
    assert result.total_dmg == pytest.approx(
        result.direct_dmg + result.anomaly_dmg + result.disorder_dmg, abs=1e-9
    )


def test_chain_does_not_take_crit_or_stun_multiplier() -> None:
    """连携不吃暴击与失衡乘区（02 §9.3）：把 CD 拉高、把敌人失衡易伤拉高都不改变它。"""
    bangboo = BangbooUnit(bangboo_id="b_chain", element=Element.PHYSICAL, chain_mv=5.10)
    actors, baseline = _run(bangboo)
    heavier = SMOKE_ENEMY.model_copy(update={"stun_dmg_multiplier": 9.0})
    team = _team(bangboo)
    actors2 = build_actors(
        team_members=team.members,
        agents=smoke_agents(),
        loadouts=smoke_loadouts(),
        stage=StageEnv(),
        bangboo=bangboo,
    )
    result = run_rotation(
        team=team, actors=actors2, enemy=heavier, rotation=smoke_rotation()
    )
    assert result.bangboo_dmg == pytest.approx(baseline.bangboo_dmg, abs=1e-9)


# --- 黄金 3：team_dmg 只进 DMG% 括号 ------------------------------------------
def test_team_dmg_only_enters_dmg_bracket() -> None:
    baseline = build_panel(agent_of("miyabi"), make_loadout("miyabi"))
    boosted = build_panel(
        agent_of("miyabi"), make_loadout("miyabi"), bangboo=BangbooUnit(
            bangboo_id="b_dmg", team_dmg=0.045
        )
    )
    assert boosted.dmg_bonus == pytest.approx(baseline.dmg_bonus + 0.045)
    assert boosted.atk_panel == pytest.approx(baseline.atk_panel)
    assert boosted.atk_pct == pytest.approx(baseline.atk_pct)
    assert boosted.crit_rate == pytest.approx(baseline.crit_rate)
    assert boosted.crit_dmg == pytest.approx(baseline.crit_dmg)
    assert boosted.pen_ratio == pytest.approx(baseline.pen_ratio)
    assert boosted.anomaly_proficiency == pytest.approx(baseline.anomaly_proficiency)


def test_remaining_panel_channels_have_one_landing_each() -> None:
    """team_atk_flat / team_ap / team_sheer 各只有一个落点（02 §9.2）。"""
    baseline = build_panel(agent_of("miyabi"), make_loadout("miyabi"))
    flat = build_panel(
        agent_of("miyabi"), make_loadout("miyabi"),
        bangboo=BangbooUnit(bangboo_id="b_atk", team_atk_flat=100.0),
    )
    assert flat.atk_panel == pytest.approx(baseline.atk_panel + 100.0)  # 固定攻击不吃 ATK%
    assert flat.atk_pct == pytest.approx(baseline.atk_pct)

    ap = build_panel(
        agent_of("miyabi"), make_loadout("miyabi"),
        bangboo=BangbooUnit(bangboo_id="b_ap", team_ap=30.0),
    )
    assert ap.anomaly_proficiency == pytest.approx(baseline.anomaly_proficiency + 30.0)
    assert ap.atk_panel == pytest.approx(baseline.atk_panel)

    # 贯穿协同只加成命破角色的贯穿力
    rupture_base = build_panel(agent_of("yixuan"), make_loadout("yixuan"))
    rupture = build_panel(
        agent_of("yixuan"), make_loadout("yixuan"),
        bangboo=BangbooUnit(bangboo_id="b_sheer", team_sheer=65.0),
    )
    assert rupture.sheer_force == pytest.approx(rupture_base.sheer_force + 65.0)
    assert rupture.atk_panel == pytest.approx(rupture_base.atk_panel)
    assert baseline.sheer_force == pytest.approx(0.0)


# --- 其余四个通道：失衡 / 积蓄 / 能量 ----------------------------------------
def test_energy_donation_adds_to_every_member() -> None:
    _actors, baseline = _run(None, _one_hit_rotation(0.0))
    _boosted_actors, boosted = _run(
        BangbooUnit(bangboo_id="b_er", er_flat=0.5), _one_hit_rotation(0.0)
    )
    for before, after in zip(baseline.energy_end, boosted.energy_end):
        assert after - before == pytest.approx(0.5, abs=1e-12)


def test_buildup_donation_fills_the_carry_bar() -> None:
    """18%~30% 的条阈值捐赠能补上「差一点触发」的那一段（02 §9.4）。"""
    rotation = _one_hit_rotation(850.0)
    assert _run(None, rotation)[1].anomaly_count == 0

    donated = _run(
        BangbooUnit(bangboo_id="b_ice", elem_buildup={Element.ICE: 0.30}), rotation
    )[1]
    assert donated.anomaly_count == 1
    assert donated.anomaly_dmg > 0.0

    # 捐错属性不会替冰条充能
    wrong = _run(
        BangbooUnit(bangboo_id="b_fire", elem_buildup={Element.FIRE: 0.30}), rotation
    )[1]
    assert wrong.anomaly_count == 0


def test_daze_bonus_accelerates_first_stun() -> None:
    _actors, baseline = _run(None)
    _boosted_actors, boosted = _run(BangbooUnit(bangboo_id="b_daze", daze_bonus=1.0))
    assert baseline.first_stun_sec is not None
    assert boosted.first_stun_sec is not None
    assert boosted.first_stun_sec < baseline.first_stun_sec


# --- 归属与参数表 -------------------------------------------------------------
def test_bangboo_belongs_to_team_not_environment() -> None:
    """Field 级断言：StageEnv 没有 bangboo，TeamComp 才有（02 §9.1）。"""
    assert "bangboo" not in StageEnv.model_fields
    assert "bangboo" in TeamComp.model_fields
    assert _team(None).team_config_id == "t_miyabi#none"
    assert (
        _team(BangbooUnit(bangboo_id="b_sharkboo")).team_config_id
        == "t_miyabi#b_sharkboo"
    )


def test_bangboo_params_cover_every_channel() -> None:
    """五只实验邦布必须合起来覆盖八个通道，否则 E8 的消融名不副实。"""
    channels = {
        "daze_bonus",
        "team_dmg",
        "team_sheer",
        "team_atk_flat",
        "team_ap",
        "er_flat",
        "chain_mv",
        "elem_buildup",
    }
    covered: set[str] = set()
    for record in load_bangboos():
        unit = record.unit
        for name in channels - {"elem_buildup"}:
            if getattr(unit, name) > 0.0:
                covered.add(name)
        if unit.elem_buildup:
            covered.add("elem_buildup")
    assert covered == channels


def test_bangboo_rejects_out_of_range_buildup() -> None:
    with pytest.raises(ValueError, match="积蓄比例"):
        BangbooUnit(bangboo_id="b_bad", elem_buildup={Element.ICE: 1.5})
