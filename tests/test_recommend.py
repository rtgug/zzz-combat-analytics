"""C6 CLI 选盘工具的测试（BACKLOG C6 的验收：1% 阈值、八队各跑一次、--help 可读）。"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.analysis.recommend import (
    TIE_THRESHOLD,
    format_recommendation,
    main,
    recommend,
    summarise_options,
)
from src.etl import load_team_recipes
from src.schema import SlotMain

ARTIFACT = "outputs/models/m1_bpnn.pt"
has_artifact = pytest.mark.skipif(
    not Path(ARTIFACT).exists(), reason="模型未训练"
)


def test_summarise_options_orders_and_flags_tie() -> None:
    """1% 阈值内的两盘判等价，但推荐仍取预测最高者。"""
    rows = (
        (SlotMain.ELEM, 100.0, 99.0),
        (SlotMain.PEN, 100.5, 101.0),
        (SlotMain.ATK_PCT, 90.0, 89.0),
    )
    options, recommended, tied = summarise_options(rows)
    assert [option.disc5 for option in options] == [
        SlotMain.PEN,
        SlotMain.ELEM,
        SlotMain.ATK_PCT,
    ]
    assert recommended is SlotMain.PEN
    assert options[0].gap_vs_best == pytest.approx(0.0)
    assert options[1].gap_vs_best == pytest.approx((100.5 - 100.0) / 100.5)
    assert options[1].gap_vs_best < TIE_THRESHOLD
    assert tied == (SlotMain.PEN, SlotMain.ELEM)


def test_summarise_options_without_tie() -> None:
    rows = ((SlotMain.ELEM, 120.0, 0.0), (SlotMain.PEN, 100.0, 0.0))
    _options, recommended, tied = summarise_options(rows)
    assert recommended is SlotMain.ELEM
    assert tied == (SlotMain.ELEM,)


def test_summarise_options_rejects_bad_input() -> None:
    with pytest.raises(ValueError, match="没有任何"):
        summarise_options(())
    with pytest.raises(ValueError, match="非正"):
        summarise_options(((SlotMain.ELEM, 0.0, 0.0),))


def test_unknown_team_raises() -> None:
    with pytest.raises(KeyError, match="未知队伍"):
        recommend("t_nope", 1000.0)


@has_artifact
def test_recommend_returns_three_options() -> None:
    result = recommend("t_miyabi", 1200.0)
    assert len(result.options) == 3
    assert {option.disc5 for option in result.options} == {
        SlotMain.ELEM,
        SlotMain.PEN,
        SlotMain.ATK_PCT,
    }
    assert result.recommended in {option.disc5 for option in result.options}
    assert result.bangboo_id == "b_butler"
    assert 0.0 <= result.options[0].gap_vs_best <= result.options[-1].gap_vs_best
    text = format_recommendation(result)
    assert "推荐" in text and "属伤盘" in text


@has_artifact
def test_recommend_covers_every_team() -> None:
    """验收条款：对八队各跑一次，结果都非空。"""
    teams = [recipe.team.team_id for recipe in load_team_recipes()]
    assert len(teams) == 8
    for team_id in teams:
        result = recommend(team_id, 952.8)
        assert len(result.options) == 3, team_id
        assert result.options[0].predicted_dps > 0.0, team_id


def test_cli_lists_teams(capsys) -> None:
    assert main(["--list-teams"]) == 0
    out = capsys.readouterr().out
    for team_id in ("t_miyabi", "t_evelyn", "t_clara"):
        assert team_id in out


def test_cli_help_exits_zero() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["--help"])
    assert excinfo.value.code == 0


def test_cli_requires_team() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main([])
    assert excinfo.value.code == 2
