"""agents.csv 的完整性、口径与数值对齐测试（对应 01 §4.6、03 §2）。

这里断言的是**参考仓 Lv.60 面板**：只要上游数值不变，重跑必须逐位一致。
任何一位对不上，先查 data/params/agents.csv 的录入，再怀疑参考仓提交号。
"""

from __future__ import annotations

import csv
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest

from src.etl.params import AGENT_COLUMNS, AGENTS_CSV, load_agent_records, load_agents
from src.schema import AgentParamRecord, Element, ParamStatus, Specialty

pytestmark = pytest.mark.skipif(not AGENTS_CSV.exists(), reason="agents.csv 尚未生成")

#: 03 §2 的五支实验队伍（成员顺序固定；琉音同时属于 t_yixuan 与 t_ye）
TEAMS: dict[str, tuple[str, str, str]] = {
    "t_miyabi": ("miyabi", "nangong", "yuzuha"),
    "t_yixuan": ("yixuan", "dialyn", "lucia"),
    "t_ye": ("ye_shunguang", "dialyn", "chinatsu"),
    "t_remielle": ("remielle", "promia", "fione"),
    "t_wanchang": ("wanchang", "robin", "norma"),
}


class RefPanel(NamedTuple):
    """zzz-dmg-calculator@ff2c063 的 Lv.60 面板（defaults.ts 中对应行）。"""

    gpl_id: str
    hp: float
    atk: float
    defence: float
    impact: float
    mastery: float
    proficiency: float
    energy_regen: float
    crit_rate: float


REFERENCE_PANEL: dict[str, RefPanel] = {
    "miyabi": RefPanel("1091", 7673, 880, 606, 86, 116, 238, 1.2, 0.05),
    "nangong": RefPanel("1511", 8373, 746, 622, 120, 126, 93, 1.2, 0.05),
    "yuzuha": RefPanel("1411", 8829, 758, 612, 86, 124, 93, 1.2, 0.05),
    "yixuan": RefPanel("1371", 8373, 872, 441, 93, 92, 90, 1.2, 0.194),
    "dialyn": RefPanel("1481", 8250, 758, 612, 110, 94, 93, 1.2, 0.194),
    "lucia": RefPanel("1451", 8477, 758, 594, 83, 96, 95, 1.56, 0.05),
    "ye_shunguang": RefPanel("1431", 7673, 938, 606, 83, 94, 93, 1.2, 0.194),
    "chinatsu": RefPanel("1491", 8477, 750, 600, 98, 96, 95, 1.2, 0.05),
    "remielle": RefPanel("1581", 7482, 823, 600, 83, 115, 170, 1.2, 0.05),
    "promia": RefPanel("1541", 7788, 872, 612, 86, 148, 114, 1.2, 0.05),
    "fione": RefPanel("1641", 7673, 872, 612, 86, 152, 118, 1.2, 0.05),
    "wanchang": RefPanel("1601", 5736, 626, 441, 93, 78, 77, 1.2, 0.338),
    "robin": RefPanel("1661", 8754, 750, 706, 90, 96, 95, 1.2, 0.05),
    "norma": RefPanel("1571", 7799, 762, 582, 106, 99, 98, 1.2, 0.194),
}

#: 游戏常量：基础暴击率（02 §11）
BASE_CRIT_RATE = 0.05


def _by_id() -> dict[str, AgentParamRecord]:
    return {record.agent_id: record for record in load_agent_records()}


def _tamper(tmp_path: Path, mutate: Callable[[list[dict[str, str]]], None]) -> Path:
    """复制一份 agents.csv 并改坏它，用于验证读取入口的拒绝行为。"""
    with AGENTS_CSV.open(encoding="utf-8", newline="") as handle:
        rows = [dict(row) for row in csv.DictReader(handle)]
    mutate(rows)
    target = tmp_path / "agents.csv"
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(AGENT_COLUMNS))
        writer.writeheader()
        writer.writerows(rows)
    return target


def test_fourteen_agents_with_unique_ids() -> None:
    """01 §4.1 + 03 §2：5 队 15 个位置、琉音复用，去重后 14 名代理人。"""
    records = load_agent_records()
    assert len(records) == 14
    assert {record.agent_id for record in records} == set(REFERENCE_PANEL)
    assert len(load_agents()) == 14


def test_five_teams_are_fully_representable() -> None:
    """03 §2：五支队伍都要能由这 14 行拼出来。"""
    ids = {record.agent_id for record in load_agent_records()}
    members = [member for team in TEAMS.values() for member in team]
    assert len(members) == 15
    assert len(set(members)) == 14
    assert set(members) <= ids
    for team_id, team in TEAMS.items():
        assert len(set(team)) == 3, f"{team_id} 有重复成员"


def test_all_seven_specialties_covered() -> None:
    """03 §2 的覆盖声明：7 种职业全部出现。"""
    assert {record.profile.specialty for record in load_agent_records()} == set(Specialty)


def test_element_coverage_matches_spec() -> None:
    """03 §2：只有 冰/以太/物理/火 + 流明，**没有**电与风。"""
    elements = {record.profile.element for record in load_agent_records()}
    assert elements == {
        Element.ICE,
        Element.ETHER,
        Element.PHYSICAL,
        Element.FIRE,
        Element.LUMIFLUX,
    }
    assert Element.ELECTRIC not in elements
    assert Element.WIND not in elements


@pytest.mark.parametrize("agent_id", sorted(REFERENCE_PANEL))
def test_panel_matches_reference(agent_id: str) -> None:
    """逐字段对齐参考仓 Lv.60 面板（误差 0，暴击率允许 1e-12 浮点余量）。"""
    record = _by_id()[agent_id]
    ref = REFERENCE_PANEL[agent_id]
    profile = record.profile
    assert record.provenance.source_record_id == ref.gpl_id
    assert profile.base_hp == ref.hp
    assert profile.base_atk + profile.core_stats.base_atk_bonus == pytest.approx(ref.atk, abs=1e-9)
    assert profile.base_def == ref.defence
    assert profile.impact == ref.impact
    assert profile.anomaly_mastery == ref.mastery
    assert profile.anomaly_proficiency == ref.proficiency
    assert profile.energy_regen == pytest.approx(ref.energy_regen, abs=1e-9)
    assert BASE_CRIT_RATE + profile.core_stats.crit_rate == pytest.approx(ref.crit_rate, abs=1e-12)


def test_panel_basis_is_self_consistent() -> None:
    """merged 行绝不能同时填核心白字，否则 atk 会被重复计入。"""
    for record in load_agent_records():
        if record.provenance.is_merged_panel:
            assert record.profile.core_stats.base_atk_bonus == 0.0, record.agent_id
            assert record.upstream_key == "", record.agent_id
        else:
            assert record.upstream_key, record.agent_id


def test_mechanics_parameters_are_recorded() -> None:
    """机制专属参数只在这几名角色上非默认值（01 §4.1 / 02 §3.2 / §3.3 / §7.5）。"""
    records = _by_id()
    assert records["yixuan"].profile.sheer_force_hp_conv == pytest.approx(0.10)
    assert records["wanchang"].profile.lac_dmg_base == pytest.approx(1.5)
    assert records["nangong"].profile.polarity_fraction == pytest.approx(0.25)
    assert records["robin"].profile.core_stats.hp_pct == pytest.approx(0.18)
    for record in records.values():
        if record.agent_id != "nangong":
            assert record.profile.polarity_fraction == pytest.approx(0.15), record.agent_id
        if record.agent_id != "wanchang":
            assert record.profile.lac_dmg_base == 0.0, record.agent_id
        if record.agent_id != "yixuan":
            assert record.profile.sheer_force_hp_conv == 0.0, record.agent_id
    assert all(record.profile.level == 60 for record in records.values())
    assert all(record.profile.core_rank == 6 for record in records.values())


def test_every_row_is_traceable() -> None:
    """01 §4.6：每行都要能追到来源、日期与状态；未标定的行必须显式标 provisional。"""
    provisional = set()
    for record in load_agent_records():
        provenance = record.provenance
        assert provenance.source
        assert provenance.source_ref
        assert provenance.source_record_id
        assert provenance.verified_on.year == 2026
        assert record.note, record.agent_id
        if provenance.status is ParamStatus.PROVISIONAL:
            provisional.add(record.agent_id)
    assert provisional == {"chinatsu", "wanchang"}


def test_csv_header_matches_column_dictionary() -> None:
    """列顺序即契约：加列必须同步 AGENT_COLUMNS、specs/01 §4.6 与本测试。"""
    with AGENTS_CSV.open(encoding="utf-8", newline="") as handle:
        header = tuple(next(csv.reader(handle)))
    assert header == AGENT_COLUMNS


def test_loader_rejects_extra_column(tmp_path: Path) -> None:
    """未知列必须报错，而不是被 Model 静默吞掉。"""
    text = AGENTS_CSV.read_text(encoding="utf-8").splitlines()
    broken = tmp_path / "agents.csv"
    broken.write_text(
        "\n".join([text[0] + ",extra"] + [f"{line},1" for line in text[1:]]) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="列与契约不一致"):
        load_agent_records(broken)


def test_loader_rejects_unknown_element(tmp_path: Path) -> None:
    """枚举越界（例如误写电/风）必须在边界处拒绝。"""

    def mutate(rows: list[dict[str, str]]) -> None:
        rows[0]["element"] = "plasma"

    with pytest.raises(ValueError, match="参数行非法"):
        load_agent_records(_tamper(tmp_path, mutate))


def test_loader_rejects_merged_row_with_core_bonus(tmp_path: Path) -> None:
    """merged 行再填核心白字 = 面板 ATK 重复计入，读取入口必须拦住。"""

    def mutate(rows: list[dict[str, str]]) -> None:
        target = next(row for row in rows if row["panel_basis"] == "merged")
        target["core_base_atk_bonus"] = "75"

    with pytest.raises(ValueError, match="重复计入"):
        load_agent_records(_tamper(tmp_path, mutate))


def test_loader_rejects_duplicate_agent_id(tmp_path: Path) -> None:
    """主键重复是采样器/录入 bug，必须报错而不是去重。"""

    def mutate(rows: list[dict[str, str]]) -> None:
        rows[1]["agent_id"] = rows[0]["agent_id"]

    with pytest.raises(ValueError, match="agent_id 重复"):
        load_agent_records(_tamper(tmp_path, mutate))
