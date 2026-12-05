"""排轴读取入口（对应 specs/01-etl-schema.md §4.3）。

排轴是**数据**，不是代码：`data/rotations/*.yaml` 手工维护，这里只负责读入与校验。
动作序列一经冻结，采样期间不得变动（01 §4.3），所以这里不做补全、不做默认值填充。
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from src.schema import RotationDef

from .params import DATA_DIR

ROTATIONS_DIR = DATA_DIR / "rotations"


def load_rotation(path: Path | str) -> RotationDef:
    """读一个排轴文件并校验成契约模型。"""
    rotation_path = Path(path)
    with rotation_path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    if not isinstance(raw, dict):
        raise ValueError(f"{rotation_path.name} 的根节点必须是映射，实际是 {type(raw).__name__}")
    try:
        rotation = RotationDef.model_validate(raw)
    except ValidationError as exc:
        raise ValueError(f"{rotation_path.name} 排轴非法：{exc}") from exc
    if rotation.rotation_id != rotation_path.stem:
        raise ValueError(
            f"{rotation_path.name} 的 rotation_id={rotation.rotation_id} 与文件名不一致"
        )
    return rotation


def load_rotations(directory: Path | str | None = None) -> tuple[RotationDef, ...]:
    """读 directory 下全部排轴，按文件名排序以保证确定性。"""
    root = ROTATIONS_DIR if directory is None else Path(directory)
    paths = sorted(root.glob("*.yaml"))
    if not paths:
        raise ValueError(f"{root} 下没有任何排轴文件")
    rotations = tuple(load_rotation(path) for path in paths)
    team_ids = [rotation.team_id for rotation in rotations]
    if len(set(team_ids)) != len(team_ids):
        raise ValueError(f"{root} 下有重复 team_id：{team_ids}")
    return rotations


def load_rotation_for_team(team_id: str, directory: Path | str | None = None) -> RotationDef:
    """按 team_id 取排轴；找不到时报错，不做静默回退。"""
    for rotation in load_rotations(directory):
        if rotation.team_id == team_id:
            return rotation
    raise KeyError(f"没有队伍 {team_id} 的排轴")
