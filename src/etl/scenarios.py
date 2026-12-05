"""场景目录读取入口（对应 specs/01 §4.3、§7、§8）。

`data/scenarios/` 是人可读、可 diff 的原始场景定义：队伍、基础配装、采样网格。
本模块把它们读成契约模型，再拼成 `TeamRecipe`；环境网格由 `sim` 层逐格展开。
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from src.schema import (
    EnvironmentGrid,
    Loadout,
    Perturbation,
    RotationDef,
    TeamBuff,
    TeamComp,
    TeamRecipe,
)

from .params import DATA_DIR, load_agents
from .rotations import load_rotations

SCENARIOS_DIR = DATA_DIR / "scenarios"


def _load_mapping(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    if not isinstance(raw, dict):
        raise ValueError(f"{path.name} 的根节点必须是映射，实际是 {type(raw).__name__}")
    return raw


def load_loadouts(path: Path | str | None = None) -> tuple[Loadout, ...]:
    """读 `loadouts.yaml`：一支队伍里每名角色一套基础配装。"""
    loadout_path = SCENARIOS_DIR / "loadouts.yaml" if path is None else Path(path)
    raw = _load_mapping(loadout_path)
    items = raw.get("loadouts")
    if not isinstance(items, list) or not items:
        raise ValueError(f"{loadout_path.name} 缺少非空的 loadouts 列表")
    try:
        loadouts = tuple(Loadout.model_validate(item) for item in items)
    except ValidationError as exc:
        raise ValueError(f"{loadout_path.name} 配装非法：{exc}") from exc
    ids = [loadout.agent_id for loadout in loadouts]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{loadout_path.name} 有重复的 agent_id：{ids}")
    return loadouts


def load_environment_grid(path: Path | str | None = None) -> EnvironmentGrid:
    """读 `environments.yaml`：敌防档位 × 抗性剖面 × 天气 × 邦布。"""
    grid_path = SCENARIOS_DIR / "environments.yaml" if path is None else Path(path)
    raw = _load_mapping(grid_path)
    try:
        return EnvironmentGrid.model_validate(raw)
    except ValidationError as exc:
        raise ValueError(f"{grid_path.name} 采样网格非法：{exc}") from exc


def load_teams(path: Path | str | None = None) -> tuple[TeamComp, ...]:
    teams_path = SCENARIOS_DIR / "teams.yaml" if path is None else Path(path)
    raw = _load_mapping(teams_path)
    items = raw.get("teams")
    if not isinstance(items, list) or not items:
        raise ValueError(f"{teams_path.name} 缺少非空的 teams 列表")
    allowed = set(TeamComp.model_fields) | {"buff"}
    payloads = []
    for item in items:
        unknown = set(item) - allowed
        if unknown:
            raise ValueError(f"{teams_path.name} 出现未登记字段：{sorted(unknown)}")
        payloads.append({key: value for key, value in item.items() if key != "buff"})
    try:
        teams = tuple(TeamComp.model_validate(payload) for payload in payloads)
    except ValidationError as exc:
        raise ValueError(f"{teams_path.name} 队伍非法：{exc}") from exc
    team_ids = [team.team_id for team in teams]
    if len(set(team_ids)) != len(team_ids):
        raise ValueError(f"{teams_path.name} 有重复的 team_id：{team_ids}")
    return teams


def load_team_recipes(
    scenarios_dir: Path | str | None = None,
) -> tuple[TeamRecipe, ...]:
    """把队伍 + 角色 + 配装 + 排轴拼成 `TeamRecipe`，供采样网格逐格展开。"""
    root = SCENARIOS_DIR if scenarios_dir is None else Path(scenarios_dir)
    agents = {agent.agent_id: agent for agent in load_agents()}
    loadouts = {loadout.agent_id: loadout for loadout in load_loadouts(root / "loadouts.yaml")}
    rotations: dict[str, RotationDef] = {
        rotation.rotation_id: rotation for rotation in load_rotations()
    }
    recipes: list[TeamRecipe] = []
    raw_teams = _load_mapping(root / "teams.yaml")["teams"]
    buffs = {item["team_id"]: item.get("buff", {}) for item in raw_teams}
    for team in load_teams(root / "teams.yaml"):
        members = team.members
        missing = [agent_id for agent_id in members if agent_id not in agents]
        if missing:
            raise KeyError(f"{team.team_id} 的角色不在 agents.csv：{missing}")
        missing_loadout = [agent_id for agent_id in members if agent_id not in loadouts]
        if missing_loadout:
            raise KeyError(f"{team.team_id} 的角色没有配装：{missing_loadout}")
        if team.rotation_id not in rotations:
            raise KeyError(f"{team.team_id} 的排轴 {team.rotation_id} 不存在")
        recipes.append(
            TeamRecipe(
                team=team,
                agents=(agents[members[0]], agents[members[1]], agents[members[2]]),
                loadouts=(
                    loadouts[members[0]],
                    loadouts[members[1]],
                    loadouts[members[2]],
                ),
                rotation=rotations[team.rotation_id],
                buff=TeamBuff.model_validate(buffs.get(team.team_id, {})),
            )
        )
    return tuple(recipes)

def load_perturbations(path: Path | str | None = None) -> tuple[Perturbation, ...]:
    """读 ``perturbations.yaml``：受击/闪避轴损与 Buff 覆盖率的档位。"""
    perturbation_path = (
        SCENARIOS_DIR / "perturbations.yaml" if path is None else Path(path)
    )
    raw = _load_mapping(perturbation_path)
    items = raw.get("perturbations")
    if not isinstance(items, list) or not items:
        raise ValueError(f"{perturbation_path.name} 缺少非空的 perturbations 列表")
    try:
        perturbations = tuple(Perturbation.model_validate(item) for item in items)
    except ValidationError as exc:
        raise ValueError(f"{perturbation_path.name} 扰动非法：{exc}") from exc
    ids = [item.perturbation_id for item in perturbations]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{perturbation_path.name} 有重复的 perturbation_id：{ids}")
    return perturbations
