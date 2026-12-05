"""场景目录读取入口（对应 specs/01 §4.3、§7、§8）。

`data/scenarios/` 是人可读、可 diff 的原始场景定义：队伍、基础配装、采样网格。
本模块把它们读成契约模型，再拼成 `TeamRecipe`；环境网格由 `sim` 层逐格展开。

两个概念不要混：

- **队伍**（`TeamComp`）：成员、主 C、排轴——5 个 `team_id`；
- **队伍配置档**（`TeamComp` + `bangboo`）：专属邦布 / 不带邦布两个档，共 10 个配置（02 §9.1）。
  配置档标识 `TeamComp.team_config_id` 进 `sample_id` 与 `base_recipe_id`。
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import ValidationError

from src.schema import (
    BangbooUnit,
    EnvironmentGrid,
    Loadout,
    Perturbation,
    RotationDef,
    TeamBuff,
    TeamComp,
    TeamRecipe,
)

from .bangboos import load_bangboo_map
from .params import DATA_DIR, load_agents
from .rotations import load_rotations

SCENARIOS_DIR = DATA_DIR / "scenarios"

#: 配置档角色：专属邦布（dedicated）/ 消融档（ablation，默认不带）
ConfigRole = Literal["dedicated", "ablation"]

#: 表示「不带邦布」的取值（`teams.yaml` 里写 none 或空串）
NO_BANGBOO = frozenset({"", "none"})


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
    """读 `environments.yaml`：敌防档位 × 抗性剖面 × 天气（**不含邦布**）。"""
    grid_path = SCENARIOS_DIR / "environments.yaml" if path is None else Path(path)
    raw = _load_mapping(grid_path)
    try:
        return EnvironmentGrid.model_validate(raw)
    except ValidationError as exc:
        raise ValueError(f"{grid_path.name} 采样网格非法：{exc}") from exc


def _load_team_entries(path: Path) -> tuple[dict, ...]:
    """读 `teams.yaml` 的原始条目，只做字段白名单与唯一性校验。"""
    raw = _load_mapping(path)
    items = raw.get("teams")
    if not isinstance(items, list) or not items:
        raise ValueError(f"{path.name} 缺少非空的 teams 列表")
    allowed = set(TeamComp.model_fields) | {"buff", "bangboo_alt"}
    for item in items:
        if not isinstance(item, dict):
            raise ValueError(f"{path.name} 的 teams 项必须是映射")
        unknown = set(item) - allowed
        if unknown:
            raise ValueError(f"{path.name} 出现未登记字段：{sorted(unknown)}")
    team_ids = [item.get("team_id") for item in items]
    if len(set(team_ids)) != len(team_ids):
        raise ValueError(f"{path.name} 有重复的 team_id：{team_ids}")
    return tuple(items)


def _resolve_bangboo(
    value: object,
    catalog: dict[str, BangbooUnit],
    *,
    team_id: str,
) -> BangbooUnit | None:
    """`bangboo_id → BangbooUnit`；`none`/空串 → None（不带邦布）。"""
    if value is None:
        return None
    key = str(value).strip()
    if key.lower() in NO_BANGBOO:
        return None
    if key not in catalog:
        raise KeyError(
            f"{team_id} 引用的邦布 {key} 不在 bangboos.yaml：{sorted(catalog)}"
        )
    return catalog[key]


def _build_team(
    item: dict,
    bangboo_id: object,
    catalog: dict[str, BangbooUnit],
    file_name: str,
) -> TeamComp:
    payload = {
        key: value
        for key, value in item.items()
        if key in TeamComp.model_fields and key != "bangboo"
    }
    payload["bangboo"] = _resolve_bangboo(
        bangboo_id, catalog, team_id=str(item.get("team_id", "?"))
    )
    try:
        return TeamComp.model_validate(payload)
    except ValidationError as exc:
        raise ValueError(f"{file_name} 队伍非法：{exc}") from exc


def _team_config_pairs(
    path: Path,
    catalog: dict[str, BangbooUnit] | None = None,
) -> tuple[tuple[TeamComp, ConfigRole], ...]:
    """把 teams.yaml 展开成 (队伍配置, 角色) 序列：每队先专属档、后消融档。"""
    bangboos = load_bangboo_map() if catalog is None else catalog
    pairs: list[tuple[TeamComp, ConfigRole]] = []
    seen: dict[str, str] = {}
    for item in _load_team_entries(path):
        dedicated = _build_team(item, item.get("bangboo"), bangboos, path.name)
        ablation = _build_team(item, item.get("bangboo_alt", "none"), bangboos, path.name)
        for comp, role in ((dedicated, "dedicated"), (ablation, "ablation")):
            if comp.team_config_id in seen:
                raise ValueError(
                    f"{path.name} 的 {comp.team_config_id} 重复出现"
                    f"（{seen[comp.team_config_id]} 与 {role}），检查 bangboo / bangboo_alt"
                )
            seen[comp.team_config_id] = role
            pairs.append((comp, role))
    return tuple(pairs)


def load_teams(path: Path | str | None = None) -> tuple[TeamComp, ...]:
    """读 `teams.yaml`：每队一条记录，带**专属邦布**（5 个配置）。"""
    teams_path = SCENARIOS_DIR / "teams.yaml" if path is None else Path(path)
    return tuple(
        comp for comp, role in _team_config_pairs(teams_path) if role == "dedicated"
    )


def load_team_configs(
    path: Path | str | None = None,
    *,
    bangboos: dict[str, BangbooUnit] | None = None,
) -> tuple[TeamComp, ...]:
    """读 `teams.yaml` 的**两个配置档**：专属邦布 + 消融档（默认不带），共 10 个。"""
    teams_path = SCENARIOS_DIR / "teams.yaml" if path is None else Path(path)
    return tuple(comp for comp, _role in _team_config_pairs(teams_path, bangboos))


def load_team_recipes(
    scenarios_dir: Path | str | None = None,
    *,
    variants: Literal["dedicated", "ablation", "all"] = "dedicated",
) -> tuple[TeamRecipe, ...]:
    """把队伍配置 + 角色 + 配装 + 排轴拼成 `TeamRecipe`，供采样网格逐格展开。

    `variants` 默认只取专属邦布档（5 份），与重构前「一队一份 recipe」的调用方式一致；
    数据集生成要传 `"all"` 拿满 10 份（5 队 × 2 档）。
    """
    root = SCENARIOS_DIR if scenarios_dir is None else Path(scenarios_dir)
    agents = {agent.agent_id: agent for agent in load_agents()}
    loadouts = {loadout.agent_id: loadout for loadout in load_loadouts(root / "loadouts.yaml")}
    rotations: dict[str, RotationDef] = {
        rotation.rotation_id: rotation for rotation in load_rotations()
    }
    if variants not in ("dedicated", "ablation", "all"):
        raise ValueError(f"未知的 variants={variants!r}，只允许 dedicated / ablation / all")
    raw_teams = _load_mapping(root / "teams.yaml")["teams"]
    buffs = {item["team_id"]: item.get("buff", {}) for item in raw_teams}
    pairs = _team_config_pairs(root / "teams.yaml")
    if variants != "all":
        pairs = tuple((comp, role) for comp, role in pairs if role == variants)
    recipes: list[TeamRecipe] = []
    for team, _role in pairs:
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
    """读 `perturbations.yaml`：受击/闪避轴损与 Buff 覆盖率的档位。"""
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
