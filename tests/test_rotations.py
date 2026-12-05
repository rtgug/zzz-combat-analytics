"""排轴数据与端到端冒烟（01 §4.3、03 §2）。

这一层把 `data/rotations/*.yaml` 一路跑到样本：排轴合法不等于能跑，
所以每个队伍都要真的过一遍面板 → 状态机 → 三行样本，并检查失衡/异常是否按设计发生。
"""

from __future__ import annotations

import pytest

from _kit import TEAMS, make_team, team_agents, team_loadouts

from src.etl import ROTATIONS_DIR, load_rotation, load_rotation_for_team, load_rotations
from src.schema import EnemyEnv
from src.sim import BaseRecipe, build_actors, build_sample_rows, run_rotation

pytestmark = pytest.mark.skipif(not ROTATIONS_DIR.exists(), reason="rotations 尚未生成")

#: 八队的排轴文件名（与 rotation_id 一致）
EXPECTED_ROTATIONS = {
    "t_miyabi": "r_miyabi",
    "t_yixuan": "r_yixuan",
    "t_ye": "r_ye",
    "t_remielle": "r_remielle",
    "t_wanchang": "r_wanchang",
    "t_yixuan_fufu": "r_yixuan_fufu",
    "t_evelyn": "r_evelyn",
    "t_clara": "r_clara",
}

ENEMY = EnemyEnv(enemy_id="boss_953", enemy_def=952.8, daze_threshold=4200.0)


def _actors(team_id: str):
    rotation_id = EXPECTED_ROTATIONS[team_id]
    return build_actors(
        team_members=TEAMS[team_id],
        agents=team_agents(team_id),
        loadouts=team_loadouts(team_id),
    ), make_team(team_id, rotation_id)


def test_five_rotations_cover_five_teams() -> None:
    rotations = load_rotations()
    assert len(rotations) == 8
    assert {rotation.rotation_id for rotation in rotations} == set(EXPECTED_ROTATIONS.values())
    assert {rotation.team_id for rotation in rotations} == set(EXPECTED_ROTATIONS)
    for rotation in rotations:
        assert len(rotation.actions) >= 10
        assert 15.0 <= rotation.duration_sec <= 25.0


@pytest.mark.parametrize("team_id", sorted(EXPECTED_ROTATIONS))
def test_rotation_only_uses_team_members(team_id: str) -> None:
    rotation = load_rotation_for_team(team_id)
    members = set(rotation.actions and [action.actor for action in rotation.actions])
    assert members == set(TEAMS[team_id])
    carry = TEAMS[team_id][0]
    assert sum(1 for action in rotation.actions if action.actor == carry) >= 3


@pytest.mark.parametrize("team_id", sorted(EXPECTED_ROTATIONS))
def test_rotation_runs_end_to_end(team_id: str) -> None:
    actors, team = _actors(team_id)
    rotation = load_rotation_for_team(team_id)
    result = run_rotation(team=team, actors=actors, enemy=ENEMY, rotation=rotation)
    assert result.cycle_sec == pytest.approx(rotation.duration_sec)
    assert result.total_dmg > 0.0
    assert result.total_dmg == pytest.approx(
        result.direct_dmg + result.anomaly_dmg + result.disorder_dmg, rel=1e-12
    )
    assert all(value >= 0.0 for value in result.energy_end)


@pytest.mark.parametrize("team_id", sorted(EXPECTED_ROTATIONS))
def test_first_stun_matches_design(team_id: str) -> None:
    """四队一轮内触发失衡；三异常队没有击破位，记 None（03 §3.1 的掩码来源）。"""
    actors, team = _actors(team_id)
    rotation = load_rotation_for_team(team_id)
    result = run_rotation(team=team, actors=actors, enemy=ENEMY, rotation=rotation)
    if team_id == "t_remielle":
        assert result.first_stun_sec is None
    else:
        assert result.first_stun_sec is not None
        assert result.first_stun_sec <= rotation.duration_sec


def test_anomaly_teams_trigger_anomalies_and_disorder() -> None:
    actors, team = _actors("t_miyabi")
    rotation = load_rotation_for_team("t_miyabi")
    result = run_rotation(team=team, actors=actors, enemy=ENEMY, rotation=rotation)
    assert result.anomaly_count >= 2
    assert result.disorder_count >= 1


@pytest.mark.parametrize("team_id", sorted(EXPECTED_ROTATIONS))
def test_rotation_is_deterministic(team_id: str) -> None:
    actors, team = _actors(team_id)
    rotation = load_rotation_for_team(team_id)
    first = run_rotation(team=team, actors=actors, enemy=ENEMY, rotation=rotation)
    second = run_rotation(team=team, actors=actors, enemy=ENEMY, rotation=rotation)
    assert first == second


@pytest.mark.parametrize("team_id", sorted(EXPECTED_ROTATIONS))
def test_team_produces_three_rows(team_id: str) -> None:
    actors, team = _actors(team_id)
    recipe = BaseRecipe(
        team=team,
        agents=team_agents(team_id),
        loadouts=team_loadouts(team_id),
        enemy=ENEMY,
        rotation=load_rotation_for_team(team_id),
    )
    rows = build_sample_rows(recipe)
    assert len(rows) == 3
    assert len({row.sample_id for row in rows}) == 3
    assert len({row.base_recipe_id for row in rows}) == 1
    best = max(rows, key=lambda row: row.labels.cycle_dps)
    for row in rows:
        assert row.labels.best_slot5 is best.scenario.disc5_choice
        assert row.labels.direct_share + row.labels.anomaly_share == pytest.approx(1.0, abs=1e-9)
        assert row.labels.cycle_dps > 0.0


def test_loader_rejects_id_mismatch(tmp_path) -> None:
    """文件名与 rotation_id 必须一致，避免复制粘贴后忘改 id。"""
    source = (ROTATIONS_DIR / "r_miyabi.yaml").read_text(encoding="utf-8")
    tampered = tmp_path / "r_wrong.yaml"
    tampered.write_text(source, encoding="utf-8")
    with pytest.raises(ValueError, match="与文件名不一致"):
        load_rotation(tampered)


def test_loader_rejects_unknown_team() -> None:
    with pytest.raises(KeyError, match="没有队伍"):
        load_rotation_for_team("t_nope")