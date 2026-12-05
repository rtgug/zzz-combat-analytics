"""sim 面板装配测试：面板加总口径必须与 02 §3.1 / §4 一致。

这些断言用 agents.csv 的真实面板 + 一套固定配装手算核对；
红了说明「加总到哪个括号」错了，而不是数值来源错了。
"""

from __future__ import annotations

import pytest

from _kit import agent_of, make_loadout

from src.etl import AGENTS_CSV
from src.schema import Element, SlotMain
from src.sim import build_actors, build_panel

pytestmark = pytest.mark.skipif(not AGENTS_CSV.exists(), reason="agents.csv 尚未生成")

def test_panel_matches_hand_computation() -> None:
    """星见雅 + 属伤盘：ATK = 880×1.54+316，CR = 0.05+0.24，CD = 0.50+0.48+0.48。"""
    panel = build_panel(agent_of("miyabi"), make_loadout("miyabi"))
    assert panel.atk_pct == pytest.approx(0.30 + 0.24)
    assert panel.flat_atk == pytest.approx(316.0)
    assert panel.atk_panel == pytest.approx(1671.2)
    assert panel.crit_rate == pytest.approx(0.29)
    assert panel.crit_dmg == pytest.approx(1.46)
    assert panel.dmg_bonus == pytest.approx(0.30)
    assert panel.pen_ratio == pytest.approx(0.0)
    assert panel.hp_panel == pytest.approx(7673.0 + 2200.0)
    assert panel.def_panel == pytest.approx(606.0 + 184.0 + 250.0)
    assert panel.anomaly_mastery == pytest.approx(116.0)
    assert panel.anomaly_proficiency == pytest.approx(238.0)
    assert panel.impact == pytest.approx(86.0)
    assert panel.energy_regen == pytest.approx(1.2)
    assert panel.sheer_force == pytest.approx(0.0)


def test_slot5_moves_different_brackets() -> None:
    """属伤盘进 DMG% 括号、穿透盘进防御区、攻击盘进 ATK%——三者不可互换。"""
    elem = build_panel(agent_of("miyabi"), make_loadout("miyabi", SlotMain.ELEM, 0.30))
    pen = build_panel(agent_of("miyabi"), make_loadout("miyabi", SlotMain.PEN, 0.24))
    atk = build_panel(agent_of("miyabi"), make_loadout("miyabi", SlotMain.ATK_PCT, 0.30))

    assert elem.dmg_bonus == pytest.approx(0.30)
    assert elem.pen_ratio == pytest.approx(0.0)
    assert pen.dmg_bonus == pytest.approx(0.0)
    assert pen.pen_ratio == pytest.approx(0.24)
    assert elem.atk_panel == pytest.approx(pen.atk_panel)
    assert atk.atk_panel == pytest.approx(880.0 * (1.0 + 0.54 + 0.30) + 316.0)
    assert atk.dmg_bonus == pytest.approx(0.0)


def test_rupture_panel_carries_sheer_force() -> None:
    """命破的贯穿力 = 0.30 × ATK + 0.10 × HP（02 §3.2）。"""
    panel = build_panel(agent_of("yixuan"), make_loadout("yixuan"))
    expected = 0.30 * panel.atk_panel + 0.10 * panel.hp_panel
    assert panel.sheer_force == pytest.approx(expected)
    assert expected > 0.0


def test_lumiflux_inherits_next_member_element() -> None:
    """蕾米埃尔（流明）按队伍顺序继承下一位的属性（01 §5.1）。"""
    ids = ("remielle", "promia", "fione")
    agents = tuple(agent_of(agent_id) for agent_id in ids)
    loadouts = tuple(make_loadout(agent_id) for agent_id in ids)
    actors = build_actors(
        team_members=ids,
        agents=agents,  # type: ignore[arg-type]
        loadouts=loadouts,  # type: ignore[arg-type]
    )
    assert actors[0].panel.element is Element.LUMIFLUX
    assert actors[0].effective_element is Element.ICE
    assert actors[1].effective_element is Element.ICE


def test_actor_order_must_follow_team() -> None:
    ids = ("miyabi", "nangong", "yuzuha")
    agents = tuple(agent_of(agent_id) for agent_id in ids)
    loadouts = tuple(make_loadout(agent_id) for agent_id in ids)
    with pytest.raises(ValueError, match="第 0 位应为"):
        build_actors(
            team_members=("nangong", "miyabi", "yuzuha"),
            agents=agents,  # type: ignore[arg-type]
            loadouts=loadouts,  # type: ignore[arg-type]
        )