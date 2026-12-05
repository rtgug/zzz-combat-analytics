"""异常条参数读取入口（对应 specs/01-etl-schema.md §4.6.2）。

与 `src/etl/params.py` 一样，这里是 anomaly.yaml 的**唯一**读取口：
YAML 读入后立刻 `model_validate()`，结构错误（缺条、跳伤对不上总倍率）在边界就报错。
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from src.schema import AnomalyParams

from .params import PARAMS_DIR

ANOMALY_YAML = PARAMS_DIR / "anomaly.yaml"


def load_anomaly_params(path: Path | str | None = None) -> AnomalyParams:
    """读 anomaly.yaml 并校验成契约模型。

    Args:
        path: 省略时读仓库内 data/params/anomaly.yaml。

    Raises:
        ValueError: 根节点不是映射、字段越界、异常条缺失或跳伤与总倍率不一致。
    """
    yaml_path = ANOMALY_YAML if path is None else Path(path)
    with yaml_path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    if not isinstance(raw, dict):
        raise ValueError(f"{yaml_path.name} 的根节点必须是映射，实际是 {type(raw).__name__}")
    try:
        return AnomalyParams.model_validate(raw)
    except ValidationError as exc:
        raise ValueError(f"{yaml_path.name} 参数非法：{exc}") from exc
