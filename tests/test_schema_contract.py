"""数据契约的硬约束测试（对应 specs/01-etl-schema.md）。"""

from __future__ import annotations

import pytest

pytest.importorskip("pydantic")

from pydantic import ValidationError  # noqa: E402

from src.schema import (  # noqa: E402
    AgentProfile,
    DiscSlot,
    Element,
    Loadout,
    SlotMain,
    Specialty,
    SplitSpec,
    TeamComp,
)


def _agent(**overrides: object) -> AgentProfile:
    data: dict[str, object] = {
        "agent_id": "miyabi",
        "name_zh": "星见雅",
        "element": Element.ICE,
        "specialty": Specialty.ANOMALY,
        "base_hp": 7000.0,
        "base_atk": 800.0,
        "base_def": 600.0,
        "impact": 93.0,
        "anomaly_mastery": 100.0,
        "anomaly_proficiency": 100.0,
    }
    data.update(overrides)
    return AgentProfile(**data)  # type: ignore[arg-type]


def _disc(slot: int) -> DiscSlot:
    return DiscSlot(slot=slot, set_id="woodpecker", main_stat=SlotMain.ATK_PCT, main_value=0.30)


def test_extra_field_rejected() -> None:
    """extra='forbid'：多余字段必须报错，而不是被静默吞掉。"""
    with pytest.raises(ValidationError):
        _agent(unknown_field=1)


def test_model_is_frozen() -> None:
    agent = _agent()
    with pytest.raises(ValidationError):
        agent.base_atk = 1.0  # type: ignore[misc]


def test_percent_out_of_range() -> None:
    with pytest.raises(ValidationError):
        _agent(polarity_fraction=1.5)


def test_loadout_requires_six_discs() -> None:
    with pytest.raises(ValidationError):
        Loadout(agent_id="miyabi", discs=tuple(_disc(i) for i in range(1, 6)))


def test_loadout_rejects_duplicate_slots() -> None:
    discs = (_disc(1), _disc(1), _disc(3), _disc(4), _disc(5), _disc(6))
    with pytest.raises(ValidationError):
        Loadout(agent_id="miyabi", discs=discs)


def test_loadout_ok() -> None:
    loadout = Loadout(agent_id="miyabi", discs=tuple(_disc(i) for i in range(1, 7)))
    assert loadout.slot5.slot == 5


def test_team_carry_must_be_member() -> None:
    with pytest.raises(ValidationError):
        TeamComp(team_id="t_miyabi", members=("a", "b", "c"), carry_id="d", rotation_id="r1")


def test_split_ratios_must_sum_to_one() -> None:
    with pytest.raises(ValidationError):
        SplitSpec(train=0.70, val=0.20, test=0.20)