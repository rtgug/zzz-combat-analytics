"""场景目录：队伍、基础配装、采样网格（01 §4.3、§7、§8）。"""

from __future__ import annotations

import pytest

from _kit import TEAMS

from src.etl import (
    SCENARIOS_DIR,
    load_environment_grid,
    load_loadouts,
    load_team_recipes,
    load_teams,
)
from src.sim.dataset import environment_cells

pytestmark = pytest.mark.skipif(not SCENARIOS_DIR.exists(), reason="scenarios 尚未生成")


def test_fourteen_loadouts_with_six_discs() -> None:
    loadouts = load_loadouts()
    assert len(loadouts) == 14
    assert len({loadout.agent_id for loadout in loadouts}) == 14
    for loadout in loadouts:
        assert len(loadout.discs) == 6
        assert {disc.slot for disc in loadout.discs} == set(range(1, 7))
        assert loadout.slot5.main_stat.value == "elem"  # 占位，采样时被三选一替换


def test_five_teams_match_spec() -> None:
    teams = load_teams()
    assert {team.team_id for team in teams} == set(TEAMS)
    for team in teams:
        assert team.members == TEAMS[team.team_id]
        assert team.carry_id == team.members[0]


def test_recipes_carry_buff_and_rotation() -> None:
    recipes = load_team_recipes()
    assert len(recipes) == 5
    for recipe in recipes:
        assert recipe.rotation.team_id == recipe.team.team_id
        assert tuple(agent.agent_id for agent in recipe.agents) == recipe.team.members
        assert recipe.buff.dmg_bonus > 0.0 and recipe.buff.atk_pct > 0.0
        assert recipe.buff.source, "增益基线必须写明校准依据"


def test_environment_grid_shape() -> None:
    grid = load_environment_grid()
    assert len(grid.enemy_def_levels) == 7
    assert grid.enemy_def_levels[0] == pytest.approx(600.0)
    assert 952.8 in grid.enemy_def_levels
    assert {profile.profile_id for profile in grid.res_profiles} == {"weak", "neutral", "resisted"}
    assert len(grid.weathers) == 2
    assert len(grid.bangboos) == 2
    cells = environment_cells(grid)
    assert len(cells) == 7 * 3 * 2 * 2
    assert len({enemy.enemy_id for enemy, _ in cells}) == len(cells)


def test_grid_rejects_duplicate_ids() -> None:
    from src.schema import EnvironmentGrid

    grid = load_environment_grid()
    with pytest.raises(ValueError, match="重复"):
        EnvironmentGrid(
            schema_version=grid.schema_version,
            updated_on=grid.updated_on,
            enemy_def_levels=(953.0, 953.0),
            res_profiles=grid.res_profiles,
            weathers=grid.weathers,
            bangboos=grid.bangboos,
        )


def test_teams_loader_rejects_unknown_field(tmp_path) -> None:
    """teams.yaml 的字段必须显式登记；拼错字段名应当报错而不是被忽略。"""
    text = (SCENARIOS_DIR / "teams.yaml").read_text(encoding="utf-8")
    broken = tmp_path / "teams.yaml"
    tampered = text.replace("    carry_id: miyabi", "    carry_id: miyabi\n    carri_id: miyabi")
    broken.write_text(tampered, encoding="utf-8")
    from src.etl import load_teams as loader

    with pytest.raises(ValueError, match="未登记字段"):
        loader(broken)