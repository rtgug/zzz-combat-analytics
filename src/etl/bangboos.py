"""邦布参数表读取入口（对应 specs/01 §4.6.3、2026-12-05 的 B4 重构）。

邦布是**队伍配置**的一部分（02 §9.1）：八条通道的数值全部落在 `data/params/bangboos.yaml`。
本模块只做「YAML → 契约模型」的边界校验，不做任何数值换算（百分比已按 01 §5 存成小数）。
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from src.schema import BangbooCatalog, BangbooParamRecord, BangbooUnit, SourcedRecord

from .params import DATA_DIR

BANGBOOS_YAML = DATA_DIR / "params" / "bangboos.yaml"

#: 一只邦布在 YAML 里允许出现的键：八个通道 + 评级/阵营/备注 + 溯源四件套
_UNIT_FIELDS = frozenset(BangbooUnit.model_fields)
_PROVENANCE_FIELDS = frozenset(SourcedRecord.model_fields)
_RECORD_FIELDS = frozenset({"rank", "camp", "note"})


def load_bangboo_catalog(path: Path | str | None = None) -> BangbooCatalog:
    """读 `bangboos.yaml` 并逐条校验；未登记字段直接报错（禁止静默忽略拼写错误）。"""
    yaml_path = BANGBOOS_YAML if path is None else Path(path)
    with yaml_path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    if not isinstance(raw, dict):
        raise ValueError(f"{yaml_path.name} 的根节点必须是映射，实际是 {type(raw).__name__}")
    items = raw.get("bangboos")
    if not isinstance(items, list) or not items:
        raise ValueError(f"{yaml_path.name} 缺少非空的 bangboos 列表")
    allowed = _UNIT_FIELDS | _PROVENANCE_FIELDS | _RECORD_FIELDS
    records: list[BangbooParamRecord] = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError(f"{yaml_path.name} 的 bangboos 项必须是映射")
        unknown = set(item) - allowed
        if unknown:
            raise ValueError(f"{yaml_path.name} 出现未登记字段：{sorted(unknown)}")
        try:
            unit = BangbooUnit.model_validate(
                {key: value for key, value in item.items() if key in _UNIT_FIELDS}
            )
            provenance = SourcedRecord.model_validate(
                {key: value for key, value in item.items() if key in _PROVENANCE_FIELDS}
            )
            records.append(
                BangbooParamRecord(
                    unit=unit,
                    rank=str(item.get("rank", "")),
                    camp=str(item.get("camp", "")),
                    provenance=provenance,
                    note=str(item.get("note", "")),
                )
            )
        except (ValidationError, ValueError) as exc:
            raise ValueError(
                f"{yaml_path.name} 的邦布 {item.get('bangboo_id', '?')} 非法：{exc}"
            ) from exc
    try:
        return BangbooCatalog(
            schema_version=int(raw["schema_version"]),
            updated_on=raw["updated_on"],
            bangboos=tuple(records),
        )
    except (KeyError, ValidationError, ValueError, TypeError) as exc:
        raise ValueError(f"{yaml_path.name} 邦布参数表非法：{exc}") from exc


def load_bangboos(path: Path | str | None = None) -> tuple[BangbooParamRecord, ...]:
    """全部邦布取值记录（含溯源）。"""
    return load_bangboo_catalog(path).bangboos


def load_bangboo_map(path: Path | str | None = None) -> dict[str, BangbooUnit]:
    """`bangboo_id → BangbooUnit`，供 `teams.yaml` 解析队伍配置档。"""
    return {record.bangboo_id: record.unit for record in load_bangboos(path)}
