"""样本生成测试：三行一组、标签来自组内比较、只换 5 号盘（01 §4.5、§7、§9）。"""

from __future__ import annotations

import pytest

from _kit import (
    SMOKE_ENEMY,
    make_loadout,
    smoke_agents,
    smoke_loadouts,
    smoke_rotation,
    smoke_stage,
    smoke_team,
)

from src.schema import SampleFeatures, SlotMain
from src.sim import (
    DISC5_CHOICES,
    BaseRecipe,
    build_sample_rows,
    loadout_id,
    make_sample_id,
    with_slot5,
)

#: 01 §6 的硬禁入列（标签与审计量）
FORBIDDEN_FEATURES = {
    "total_dmg",
    "cycle_sec",
    "direct_share",
    "anomaly_share",
    "first_stun_sec",
    "best_slot5",
    "dps_gap_vs_best",
}


def _recipe() -> BaseRecipe:
    return BaseRecipe(
        team=smoke_team(),
        agents=smoke_agents(),
        loadouts=smoke_loadouts(),
        enemy=SMOKE_ENEMY,
        rotation=smoke_rotation(),
        stage=smoke_stage(),
    )


def test_bangboo_comes_from_team_config() -> None:
    """邦布来自队伍配置，不是环境：换邦布 → 特征变、底稿指纹变（02 §9.1）。"""
    from src.schema import BangbooUnit

    plain = build_sample_rows(_recipe())
    assert {row.features.bangboo_id for row in plain} == {""}

    recipe = _recipe()
    boosted = build_sample_rows(
        recipe.model_copy(
            update={
                "team": recipe.team.model_copy(
                    update={"bangboo": BangbooUnit(bangboo_id="b_test", team_dmg=0.05)}
                )
            }
        )
    )
    assert {row.features.bangboo_id for row in boosted} == {"b_test"}
    assert boosted[0].features.dmg_bonus == pytest.approx(
        plain[0].features.dmg_bonus + 0.05
    )
    assert boosted[0].base_recipe_id != plain[0].base_recipe_id


def test_three_rows_share_one_base_recipe() -> None:
    rows = build_sample_rows(_recipe())
    assert len(rows) == 3
    assert tuple(row.scenario.disc5_choice for row in rows) == DISC5_CHOICES
    assert len({row.base_recipe_id for row in rows}) == 1
    assert len({row.sample_id for row in rows}) == 3


def test_labels_come_from_group_comparison() -> None:
    rows = build_sample_rows(_recipe())
    best = max(rows, key=lambda row: row.labels.cycle_dps)
    assert best.labels.dps_gap_vs_best == pytest.approx(0.0, abs=1e-12)
    for row in rows:
        assert row.labels.best_slot5 is best.scenario.disc5_choice
        expected = (best.labels.cycle_dps - row.labels.cycle_dps) / best.labels.cycle_dps
        assert row.labels.dps_gap_vs_best == pytest.approx(expected, abs=1e-12)
        assert 0.0 <= row.labels.direct_share <= 1.0
        assert 0.0 <= row.labels.anomaly_share <= 1.0
        assert row.labels.direct_share + row.labels.anomaly_share == pytest.approx(1.0, abs=1e-9)


def test_only_slot5_differs_across_rows() -> None:
    rows = build_sample_rows(_recipe())
    for row in rows[1:]:
        assert row.scenario.team == rows[0].scenario.team
        assert row.scenario.enemy == rows[0].scenario.enemy
        assert row.scenario.stage == rows[0].scenario.stage
        assert row.scenario.seed == rows[0].scenario.seed
        assert row.scenario.perturbation == rows[0].scenario.perturbation
    elem, pen, atk = rows
    assert elem.features.dmg_bonus == pytest.approx(0.30)
    assert pen.features.dmg_bonus == pytest.approx(0.0)
    assert pen.features.pen_ratio == pytest.approx(0.24)
    assert elem.features.pen_ratio == pytest.approx(0.0)
    assert atk.features.atk_panel > elem.features.atk_panel
    assert atk.features.atk_panel > pen.features.atk_panel


def test_features_are_whitelist_only() -> None:
    fields = set(SampleFeatures.model_fields)
    assert not (fields & FORBIDDEN_FEATURES)
    row = build_sample_rows(_recipe())[0]
    assert set(row.features.model_dump()) == fields
    for forbidden in FORBIDDEN_FEATURES:
        assert not hasattr(row.features, forbidden)


def test_repeat_builds_are_identical() -> None:
    first = build_sample_rows(_recipe())
    second = build_sample_rows(_recipe())
    assert [row.sample_id for row in first] == [row.sample_id for row in second]
    assert [row.labels.cycle_dps for row in first] == [row.labels.cycle_dps for row in second]


def test_provenance_is_complete() -> None:
    row = build_sample_rows(_recipe())[0]
    assert row.provenance.generator == "sim"
    assert row.provenance.seed == 20261205
    assert row.provenance.source_commit
    assert row.provenance.sim_version
    assert row.provenance.schema_version >= 1
    assert row.labels.first_stun_sec is not None


def test_with_slot5_only_touches_slot5() -> None:
    loadout = make_loadout("miyabi")
    swapped = with_slot5(loadout, SlotMain.PEN, 0.24)
    assert swapped.slot5.main_stat is SlotMain.PEN
    assert swapped.slot5.main_value == pytest.approx(0.24)
    for before, after in zip(loadout.discs, swapped.discs):
        if before.slot == 5:
            continue
        assert before == after
    assert loadout_id(loadout) != loadout_id(swapped)


def test_sample_id_keyed_by_five_fields() -> None:
    """主键含队伍配置档（队伍 + 邦布）、配装、环境、5 号盘、扰动（01 §7、02 §9.1）。"""
    loadout = make_loadout("miyabi")
    base = make_sample_id(
        team_config_id="t_miyabi#b_sharkboo",
        loadout=loadout,
        enemy_id="boss_953",
        disc5_choice=SlotMain.ELEM,
    )
    same = make_sample_id(
        team_config_id="t_miyabi#b_sharkboo",
        loadout=make_loadout("miyabi"),
        enemy_id="boss_953",
        disc5_choice=SlotMain.ELEM,
    )
    assert base == same
    assert base != make_sample_id(
        team_config_id="t_miyabi#b_sharkboo",
        loadout=loadout,
        enemy_id="boss_953",
        disc5_choice=SlotMain.PEN,
    )
    assert base != make_sample_id(
        team_config_id="t_yixuan#b_belion",
        loadout=loadout,
        enemy_id="boss_953",
        disc5_choice=SlotMain.ELEM,
    )
    # 带邦布 / 不带邦布的配装完全相同，只有配置档不同——不能撞主键
    assert base != make_sample_id(
        team_config_id="t_miyabi#none",
        loadout=loadout,
        enemy_id="boss_953",
        disc5_choice=SlotMain.ELEM,
    )


def test_recipe_rejects_mismatched_member_order() -> None:
    reordered = (smoke_agents()[1], smoke_agents()[0], smoke_agents()[2])
    with pytest.raises(ValueError, match="角色顺序"):
        BaseRecipe(
            team=smoke_team(),
            agents=reordered,
            loadouts=smoke_loadouts(),
            enemy=SMOKE_ENEMY,
            rotation=smoke_rotation(),
        )