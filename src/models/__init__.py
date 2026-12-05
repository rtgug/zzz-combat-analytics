"""建模层：特征矩阵、划分、M0/M1 与评估（依赖单向：schema ← etl ← sim ← models）。"""

from __future__ import annotations

from .data import Design, build_design, grouped_split
from .metrics import regression_metrics, selection_metrics

__all__ = [
    "Design",
    "build_design",
    "grouped_split",
    "regression_metrics",
    "selection_metrics",
]
