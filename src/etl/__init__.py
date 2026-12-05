"""ETL 层：把 `_refs` 的静态参数与 `data/params` 的取值记录读成契约模型。

依赖单向：`schema ← etl ← sim ← models ← analysis`；本层只允许 import `src.schema`。
"""

from __future__ import annotations

from .anomaly import ANOMALY_YAML, load_anomaly_params
from .scenarios import (
    SCENARIOS_DIR,
    load_environment_grid,
    load_loadouts,
    load_perturbations,
    load_team_recipes,
    load_teams,
)
from .rotations import (
    ROTATIONS_DIR,
    load_rotation,
    load_rotation_for_team,
    load_rotations,
)
from .dataset import SAMPLES_CSV, load_samples
from .params import (
    AGENT_COLUMNS,
    AGENTS_CSV,
    DATA_DIR,
    PARAMS_DIR,
    load_agent_records,
    load_agents,
)

__all__ = [
    "AGENT_COLUMNS",
    "AGENTS_CSV",
    "DATA_DIR",
    "ANOMALY_YAML",
    "PARAMS_DIR",
    "SAMPLES_CSV",
    "ROTATIONS_DIR",
    "SCENARIOS_DIR",
    "load_agent_records",
    "load_environment_grid",
    "load_loadouts",
    "load_agents",
    "load_anomaly_params",
    "load_rotation",
    "load_rotation_for_team",
    "load_perturbations",
    "load_samples",
    "load_rotations",
    "load_team_recipes",
    "load_teams",
]