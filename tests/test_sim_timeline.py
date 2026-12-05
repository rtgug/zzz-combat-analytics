"""时间轴状态机测试（02 §2、§5–§8、§10）。

冒烟轴：星见雅强E（2.5s）→ 南宫羽普攻（1.5s）→ 柚叶普攻（1.0s），敌防 952.8、韧性 4200。
第二段打满失衡，第三段吃到失衡易伤；第一段的冰积蓄进霜灼条，第二段的以太积蓄会被顶替成紊乱。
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
    smoke_team,
)

from src.engine import (
    anomaly_per_proc,
    crit_mult,
    def_mult,
    direct_dmg,
    disorder_mult,
    effective_def,
)
from src.engine.constants import ANOMALY_LEVEL_MULT_LV60, LEVEL_COEFF_LV60
from src.schema import ActionSpec, EnemyEnv, RotationDef, SkillTag
from src.sim import build_actors, run_rotation


def _actors():
    return build_actors(
        team_members=smoke_team().members,
        agents=smoke_agents(),
        loadouts=smoke_loadouts(),
    )


def test_single_action_matches_engine_formula() -> None:
    """只有一段直伤时，总伤必须逐括号等于引擎手算值。"""
    actors = _actors()
    rotation = RotationDef(
        rotation_id="r_single",
        team_id="t_miyabi",
        actions=(ActionSpec(
            actor="miyabi",
            move_id="ex",
            tag=SkillTag.EX_SPECIAL,
            duration_sec=2.0,
            mv=5.0,
        ),),
    )
    result = run_rotation(
        team=smoke_team("r_single"), actors=actors, enemy=SMOKE_ENEMY, rotation=rotation
    )
    panel = actors[0].panel
    expected = direct_dmg(
        atk=panel.atk_panel,
        mv=5.0,
        crit=crit_mult(panel.crit_rate, panel.crit_dmg),
        dmg_bonus=panel.dmg_bonus,
        def_m=def_mult(LEVEL_COEFF_LV60, effective_def(SMOKE_ENEMY.enemy_def, 0.0, 0.0, 0.0)),
        res_m=1.0,
        dmg_taken=0.0,
        stun=1.0,
    )
    assert result.total_dmg == pytest.approx(expected, rel=1e-12)
    assert result.cycle_sec == pytest.approx(2.0)
    assert result.first_stun_sec is None
    assert result.anomaly_count == 0
    assert result.disorder_count == 0


def test_cycle_sec_and_component_sum() -> None:
    result = run_rotation(
        team=smoke_team(), actors=_actors(), enemy=SMOKE_ENEMY, rotation=smoke_rotation()
    )
    total = sum(action.duration_sec for action in smoke_rotation().actions)
    assert result.cycle_sec == pytest.approx(total)
    assert result.total_dmg == pytest.approx(
        result.direct_dmg + result.anomaly_dmg + result.disorder_dmg, rel=1e-12
    )
    assert result.total_dmg == pytest.approx(sum(item.total_dmg for item in result.actions))


def test_stun_triggers_at_threshold_and_boosts_followups() -> None:
    """韧性 4200：86×25 + 120×40 = 6950，在第二段（t=2.5）触发。"""
    actors = _actors()
    stunned_run = run_rotation(
        team=smoke_team(), actors=actors, enemy=SMOKE_ENEMY, rotation=smoke_rotation()
    )
    calm_run = run_rotation(
        team=smoke_team(), actors=actors, enemy=SMOKE_ENEMY, rotation=smoke_rotation(daze=0.0)
    )
    assert stunned_run.first_stun_sec == pytest.approx(2.5)
    assert stunned_run.stun_count == 1
    assert stunned_run.actions[1].stunned is False  # 触发失衡的那一段本身不算失衡伤害
    assert stunned_run.actions[2].stunned is True
    assert calm_run.first_stun_sec is None
    assert stunned_run.actions[2].direct_dmg == pytest.approx(
        calm_run.actions[2].direct_dmg * SMOKE_ENEMY.stun_dmg_multiplier, rel=1e-12
    )


def test_anomaly_and_disorder_settle_once_each() -> None:
    """霜灼条与以太条各触发一次；后者顶替前者时结算一次紊乱。"""
    result = run_rotation(
        team=smoke_team(), actors=_actors(), enemy=SMOKE_ENEMY, rotation=smoke_rotation()
    )
    assert result.anomaly_count == 2
    assert result.disorder_count == 1
    assert result.anomaly_dmg > 0.0
    assert result.disorder_dmg > 0.0


def test_disorder_damage_uses_displaced_bar_and_trigger_panel() -> None:
    """紊乱按被替换的霜灼条结算（rem=7.5s），面板取触发者南宫羽（02 §7.1）。"""
    actors = _actors()
    result = run_rotation(
        team=smoke_team(), actors=actors, enemy=SMOKE_ENEMY, rotation=smoke_rotation()
    )
    mv = disorder_mult("frost", 7.5)
    assert mv == pytest.approx(4.5 + 7 * 0.075)
    nangong = actors[1].panel
    expected = anomaly_per_proc(
        atk=nangong.atk_panel,
        mv=mv,
        ap=nangong.anomaly_proficiency,
        level_mult=ANOMALY_LEVEL_MULT_LV60,
        dmg_bonus=nangong.dmg_bonus,
        def_m=def_mult(LEVEL_COEFF_LV60, effective_def(SMOKE_ENEMY.enemy_def, 0.0, 0.0, 0.0)),
        res_m=1.0,
        stun=1.0,
    )
    assert result.disorder_dmg == pytest.approx(expected, rel=1e-12)


def test_repeat_runs_are_bit_identical() -> None:
    """无随机数：两次运行必须完全一致（02 §10 确定性要求）。"""
    first = run_rotation(
        team=smoke_team(), actors=_actors(), enemy=SMOKE_ENEMY, rotation=smoke_rotation()
    )
    second = run_rotation(
        team=smoke_team(), actors=_actors(), enemy=SMOKE_ENEMY, rotation=smoke_rotation()
    )
    assert first == second


def test_energy_shortage_rejects_action() -> None:
    """能量不足的动作必须报错，不能静默跑下去（02 §8）。"""
    rotation = RotationDef(
        rotation_id="r_bad",
        team_id="t_miyabi",
        actions=(ActionSpec(
            actor="miyabi",
            move_id="ex",
            tag=SkillTag.EX_SPECIAL,
            duration_sec=1.0,
            mv=1.0,
            energy_cost=100.0,
        ),),
    )
    with pytest.raises(ValueError, match="能量"):
        run_rotation(
            team=smoke_team("r_bad"), actors=_actors(), enemy=SMOKE_ENEMY, rotation=rotation
        )


def test_buildup_growth_raises_second_threshold() -> None:
    """同一条异常第二次触发时阈值按 (1+growth)^次数 膨胀（02 §6.1）。"""
    twin = RotationDef(
        rotation_id="r_twin",
        team_id="t_miyabi",
        actions=(
            ActionSpec(
                actor="miyabi", move_id="ex1", tag=SkillTag.EX_SPECIAL,
                duration_sec=2.0, mv=1.0, buildup=1200.0,
            ),
            ActionSpec(
                actor="miyabi", move_id="ex2", tag=SkillTag.EX_SPECIAL,
                duration_sec=2.0, mv=1.0, buildup=1200.0,
            ),
        ),
    )
    steady = EnemyEnv(enemy_id="boss_flat", enemy_def=952.8, daze_threshold=4200.0)
    greedy = EnemyEnv(
        enemy_id="boss_growth",
        enemy_def=952.8,
        daze_threshold=4200.0,
        buildup_resist_growth=1.0,
    )
    flat_run = run_rotation(
        team=smoke_team("r_twin"), actors=_actors(), enemy=steady, rotation=twin
    )
    growth_run = run_rotation(
        team=smoke_team("r_twin"), actors=_actors(), enemy=greedy, rotation=twin
    )
    assert flat_run.anomaly_count == 2
    assert growth_run.anomaly_count == 1  # 阈值翻倍后，第二次积蓄不足以再触发


def test_agent_must_belong_to_team() -> None:
    """角色与队伍成员不匹配时必须报错，而不是按位置硬算。"""
    foreign = (agent_of("miyabi"), agent_of("yixuan"), agent_of("yuzuha"))
    loadouts = (make_loadout("miyabi"), make_loadout("yixuan"), make_loadout("yuzuha"))
    actors = build_actors(
        team_members=("miyabi", "yixuan", "yuzuha"),
        agents=foreign,
        loadouts=loadouts,
    )
    with pytest.raises(ValueError, match="队伍成员"):
        run_rotation(
            team=smoke_team(), actors=actors, enemy=SMOKE_ENEMY, rotation=smoke_rotation()
        )


def test_smoke_row_reference_values() -> None:
    """冒烟基准值（PROGRESS 2026-12-05 记录）：改夹具必须同步这两处。"""
    result = run_rotation(
        team=smoke_team(), actors=_actors(), enemy=SMOKE_ENEMY, rotation=smoke_rotation()
    )
    assert result.total_dmg == pytest.approx(117408.8255, abs=1e-3)
    assert result.direct_dmg == pytest.approx(18684.2627, abs=1e-3)
    assert result.anomaly_dmg == pytest.approx(90634.3514, abs=1e-3)
    assert result.disorder_dmg == pytest.approx(8090.2114, abs=1e-3)
