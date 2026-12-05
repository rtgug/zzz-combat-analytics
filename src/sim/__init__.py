"""采样层：面板装配 → 时间轴状态机 → 样本行。

依赖单向：本层只 import `src.schema` 与 `src.engine`；不读文件（参数由调用方注入）。
"""

from __future__ import annotations

from .panel import Actor, Panel, build_actors, build_panel
from .sample import (
    DISC5_CHOICES,
    DISC5_MAIN_VALUE,
    BaseRecipe,
    build_sample_rows,
    loadout_id,
    make_sample_id,
    to_tabular,
    with_slot5,
)
from .timeline import ActionOutcome, RunResult, anomaly_bar_for, run_rotation

__all__ = [
    "DISC5_CHOICES",
    "DISC5_MAIN_VALUE",
    "ActionOutcome",
    "Actor",
    "BaseRecipe",
    "Panel",
    "RunResult",
    "anomaly_bar_for",
    "build_actors",
    "build_panel",
    "build_sample_rows",
    "loadout_id",
    "make_sample_id",
    "run_rotation",
    "to_tabular",
    "with_slot5",
]