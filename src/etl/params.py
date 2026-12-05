"""参数表读取入口（对应 specs/01-etl-schema.md §4.6 / §8）。

本模块是整个项目读参数表的**唯一入口**：CSV 在 ETL 边界处校验并转成契约模型，
业务层只接收 AgentProfile / AgentParamRecord，不再接触裸字典或裸 DataFrame。

校验是严格的：列名顺序、枚举取值、百分比范围、主键唯一都在这里拒绝，
宁可报错也不做「猜测式」容错——参数表错了，后面所有仿真都白跑。
"""

from __future__ import annotations

import csv
from collections import Counter
from collections.abc import Mapping
from datetime import date
from pathlib import Path

from src.schema import (
    AgentParamRecord,
    AgentProfile,
    CoreStats,
    Element,
    ParamProvenance,
    ParamStatus,
    Specialty,
)

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
PARAMS_DIR = DATA_DIR / "params"
AGENTS_CSV = PARAMS_DIR / "agents.csv"

#: agents.csv 的列字典（顺序即契约；加列必须同步 specs/01 §4.6 与测试）
AGENT_COLUMNS: tuple[str, ...] = (
    "agent_id",
    "name_zh",
    "name_en",
    "element",
    "specialty",
    "faction",
    "level",
    "base_hp",
    "base_atk",
    "base_def",
    "impact",
    "energy_regen",
    "anomaly_mastery",
    "anomaly_proficiency",
    "core_rank",
    "core_base_atk_bonus",
    "core_flat_atk",
    "core_crit_rate",
    "core_crit_dmg",
    "core_hp_pct",
    "sheer_force_hp_conv",
    "lac_dmg_base",
    "polarity_fraction",
    "panel_basis",
    "status",
    "source",
    "source_record_id",
    "upstream_key",
    "source_ref",
    "verified_on",
    "note",
)


def load_agent_records(path: Path | str | None = None) -> tuple[AgentParamRecord, ...]:
    """读 agents.csv，逐行校验成契约模型。

    Args:
        path: 省略时读仓库内 data/params/agents.csv。

    Raises:
        ValueError: 列不匹配、枚举非法、数值越界、agent_id 重复、文件为空。
    """
    csv_path = AGENTS_CSV if path is None else Path(path)
    with csv_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        header = tuple(name.strip() for name in (reader.fieldnames or ()))
        if header != AGENT_COLUMNS:
            missing = [name for name in AGENT_COLUMNS if name not in header]
            unknown = [name for name in header if name not in AGENT_COLUMNS]
            raise ValueError(
                f"{csv_path.name} 的列与契约不一致：缺失 {missing}，多余 {unknown}"
                "（列顺序被改动同样算不一致）"
            )
        records = tuple(
            _record_from_row(row, csv_path.name, line_no)
            for line_no, row in enumerate(reader, start=2)
        )

    if not records:
        raise ValueError(f"{csv_path} 没有任何数据行")
    id_counts = Counter(record.agent_id for record in records)
    duplicated = sorted(agent_id for agent_id, count in id_counts.items() if count > 1)
    if duplicated:
        raise ValueError(f"{csv_path.name} 的 agent_id 重复：{duplicated}")
    return records


def load_agents(path: Path | str | None = None) -> tuple[AgentProfile, ...]:
    """业务层入口：只返回面板模型，来源信息留在参数表里。"""
    return tuple(record.profile for record in load_agent_records(path))


def _record_from_row(row: Mapping[str, str], csv_name: str, line_no: int) -> AgentParamRecord:
    """把一行 CSV 转成契约模型——这是允许出现裸 dict 的唯一一处边界。"""
    try:
        profile = AgentProfile(
            agent_id=row["agent_id"].strip(),
            name_zh=row["name_zh"].strip(),
            name_en=row["name_en"].strip() or None,
            element=Element(row["element"].strip()),
            specialty=Specialty(row["specialty"].strip()),
            faction=row["faction"].strip(),
            level=int(row["level"]),
            base_hp=float(row["base_hp"]),
            base_atk=float(row["base_atk"]),
            base_def=float(row["base_def"]),
            impact=float(row["impact"]),
            energy_regen=float(row["energy_regen"]),
            anomaly_mastery=float(row["anomaly_mastery"]),
            anomaly_proficiency=float(row["anomaly_proficiency"]),
            core_rank=int(row["core_rank"]),
            core_stats=CoreStats(
                base_atk_bonus=float(row["core_base_atk_bonus"]),
                flat_atk=float(row["core_flat_atk"]),
                crit_rate=float(row["core_crit_rate"]),
                crit_dmg=float(row["core_crit_dmg"]),
                hp_pct=float(row["core_hp_pct"]),
            ),
            sheer_force_hp_conv=float(row["sheer_force_hp_conv"]),
            lac_dmg_base=float(row["lac_dmg_base"]),
            polarity_fraction=float(row["polarity_fraction"]),
        )
        provenance = ParamProvenance(
            source=row["source"].strip(),
            source_record_id=row["source_record_id"].strip(),
            source_ref=row["source_ref"].strip(),
            verified_on=date.fromisoformat(row["verified_on"].strip()),
            status=ParamStatus(row["status"].strip()),
            panel_basis=row["panel_basis"].strip(),
        )
        if provenance.is_merged_panel and profile.core_stats.base_atk_bonus != 0.0:
            raise ValueError(
                "panel_basis=merged 的行核心白字已含在 base_atk 里，"
                "core_base_atk_bonus 必须为 0，否则面板 ATK 会被重复计入"
            )
        return AgentParamRecord(
            profile=profile,
            provenance=provenance,
            upstream_key=row["upstream_key"].strip(),
            note=row["note"].strip(),
        )
    except ValueError as exc:  # 含 pydantic.ValidationError（它是 ValueError 的子类）
        raise ValueError(f"{csv_name}:{line_no} 参数行非法：{exc}") from exc
