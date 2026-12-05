"""E13 参数敏感性（F15）：6 个未标定参数 × 5 档，看结论会不会翻。

每个参数重跑同一批底稿（5 队 × 3 盘 × 3 敌防，p1 中度扰动、无天气、队伍取专属邦布档），
并按 03 §8.1 的四个输出量化：ΔDPS、排序相关、选盘翻转率、反超点位移。
"""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel, ConfigDict

from src.etl import load_perturbations, load_team_recipes
from src.schema import DEFAULT_SIM_PARAMS, EnemyEnv, Perturbation, SimParams, StageEnv, TeamRecipe
from src.sim import BaseRecipe, build_sample_rows

#: 03 §8.1 的 6 个参数与扫描区间（中间那档就是基线）
PARAM_LEVELS: dict[str, tuple[float, ...]] = {
    "anomaly_level_mult": (1.90, 1.95, 2.00, 2.05, 2.10),
    "buildup_mastery_exp": (0.45, 0.50, 0.55, 0.60, 0.65),
    "buildup_bonus_exp": (0.35, 0.40, 0.45, 0.50, 0.55),
    "disorder_icd_sec": (2.50, 2.75, 3.00, 3.25, 3.50),
    "daze_threshold": (3800.0, 4000.0, 4200.0, 4400.0, 4600.0),
    "armorer_lac_base": (1.45, 1.475, 1.50, 1.525, 1.55),
}

#: E13 子集的敌防档位（03 §8.1：600 / 953 / 1588）
SUBSET_DEFS: tuple[float, ...] = (600.0, 952.8, 1588.0)
#: 求反超点用的细扫（t_miyabi，中立场景）
SCAN_DEFS: tuple[float, ...] = tuple(float(level) for level in range(800, 2001, 100))


class ParamSensitivity(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    param: str
    level: float
    delta_dps_mean: float
    rank_corr: float
    flip_rate: float
    delta_crossover: float | None


def run_sensitivity(
    *,
    levels: dict[str, tuple[float, ...]] | None = None,
    teams: tuple[str, ...] = ("t_miyabi", "t_yixuan", "t_ye", "t_remielle", "t_wanchang"),
) -> tuple[ParamSensitivity, ...]:
    """逐参数、逐档重跑；基线 = 默认参数（中间档）。"""
    recipes = tuple(
        item for item in load_team_recipes() if item.team.team_id in teams
    )
    perturbation = next(item for item in load_perturbations() if item.perturbation_id == "p1")
    stage = StageEnv()
    grid = levels if levels is not None else PARAM_LEVELS

    baseline_dps, groups = _evaluate(
        recipes, DEFAULT_SIM_PARAMS, 4200.0, perturbation, stage
    )
    baseline_cross = _crossover(
        next(item for item in recipes if item.team.team_id == "t_miyabi"),
        DEFAULT_SIM_PARAMS,
        4200.0,
        perturbation,
        stage,
    )

    results: list[ParamSensitivity] = []
    for param, values in grid.items():
        for level in values:
            params, daze_threshold = _apply(DEFAULT_SIM_PARAMS, param, level)
            dps, _ = _evaluate(recipes, params, daze_threshold, perturbation, stage)
            crossover = _crossover(
                next(item for item in recipes if item.team.team_id == "t_miyabi"),
                params,
                daze_threshold,
                perturbation,
                stage,
            )
            results.append(
                ParamSensitivity(
                    param=param,
                    level=level,
                    delta_dps_mean=float(
                        np.mean([(new - old) / old for new, old in zip(dps, baseline_dps)])
                    ),
                    rank_corr=_spearman(np.array(baseline_dps), np.array(dps)),
                    flip_rate=_flip_rate(groups, baseline_dps, dps),
                    delta_crossover=(
                        None
                        if baseline_cross is None or crossover is None
                        else crossover - baseline_cross
                    ),
                )
            )
    return tuple(results)


def _apply(params: SimParams, param: str, level: float) -> tuple[SimParams, float]:
    """把某一档写回参数；daze_threshold 属于敌人字段，单独返回。"""
    daze_threshold = 4200.0
    if param == "daze_threshold":
        daze_threshold = level
        return params, daze_threshold
    return params.model_copy(update={param: level}), daze_threshold


def _evaluate(
    recipes: tuple[TeamRecipe, ...],
    params: SimParams,
    daze_threshold: float,
    perturbation: Perturbation,
    stage: StageEnv,
) -> tuple[tuple[float, ...], tuple[str, ...]]:
    dps: list[float] = []
    groups: list[str] = []
    for recipe in recipes:
        for level in SUBSET_DEFS:
            enemy = EnemyEnv(
                enemy_id=f"e13_{recipe.team.team_id}_{level:.0f}",
                enemy_def=level,
                daze_threshold=daze_threshold,
            )
            base = BaseRecipe(
                team=recipe.team,
                agents=recipe.agents,
                loadouts=recipe.loadouts,
                enemy=enemy,
                rotation=recipe.rotation,
                stage=stage,
                buff=recipe.buff,
            )
            rows = build_sample_rows(base, (perturbation,), params)
            for row in rows:
                dps.append(row.labels.cycle_dps)
                groups.append(f"{recipe.team.team_id}|{level:.1f}")
    return tuple(dps), tuple(groups)


def _crossover(
    recipe: TeamRecipe,
    params: SimParams,
    daze_threshold: float,
    perturbation: Perturbation,
    stage: StageEnv,
) -> float | None:
    from .crossover import find_crossover

    curves: dict[str, list[float]] = {"elem": [], "pen": []}
    for level in SCAN_DEFS:
        enemy = EnemyEnv(
            enemy_id=f"e13scan_{level:.0f}",
            enemy_def=level,
            daze_threshold=daze_threshold,
        )
        base = BaseRecipe(
            team=recipe.team,
            agents=recipe.agents,
            loadouts=recipe.loadouts,
            enemy=enemy,
            rotation=recipe.rotation,
            stage=stage,
            buff=recipe.buff,
        )
        rows = build_sample_rows(base, (perturbation,), params)
        for row in rows:
            key = row.scenario.disc5_choice.value
            if key in curves:
                curves[key].append(row.labels.cycle_dps)
    return find_crossover(
        np.array(SCAN_DEFS, dtype=np.float64),
        np.array(curves["elem"], dtype=np.float64),
        np.array(curves["pen"], dtype=np.float64),
    )


def _flip_rate(
    groups: tuple[str, ...], baseline: tuple[float, ...], candidate: tuple[float, ...]
) -> float:
    buckets: dict[str, list[int]] = {}
    for index, group in enumerate(groups):
        buckets.setdefault(group, []).append(index)
    flips = 0
    for indices in buckets.values():
        old_best = max(indices, key=lambda index: baseline[index])
        new_best = max(indices, key=lambda index: candidate[index])
        flips += int(old_best != new_best)
    return flips / len(buckets) if buckets else 0.0


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    from src.models.metrics import _spearman as spearman

    return spearman(a, b)

def summarize(results: tuple[ParamSensitivity, ...]) -> tuple[dict[str, float | str], ...]:
    """每个参数取「最坏档」的影响幅度，用于 F15 与验收判据。"""
    buckets: dict[str, list[ParamSensitivity]] = {}
    for item in results:
        buckets.setdefault(item.param, []).append(item)
    summary = []
    for param, items in buckets.items():
        deltas = [abs(item.delta_dps_mean) for item in items]
        flips = [item.flip_rate for item in items]
        crossovers = [
            abs(item.delta_crossover) for item in items if item.delta_crossover is not None
        ]
        summary.append(
            {
                "param": param,
                "max_abs_delta_dps": float(max(deltas)),
                "max_flip_rate": float(max(flips)),
                # 反超点位移会出现 1e-12 的浮点噪声，按 0 处理
                "max_abs_delta_crossover": (0.0 if not crossovers or max(crossovers) < 1e-6
                                            else float(max(crossovers))),
                #: 该参数在本数据集里是否真的进了计算路径（否则「稳健」是空话）
                "exercised": bool(max(deltas) > 1e-9),
                # 03 §8.1 的判据：翻转率 > 10% 或 反超点位移 > 150 就进「结论不确定来源」
                "flagged": bool(
                    max(flips) > 0.10
                    or (max(crossovers) if crossovers else 0.0) > 150.0
                ),
            }
        )
    return tuple(sorted(summary, key=lambda item: item["max_abs_delta_crossover"], reverse=True))


def plot_sensitivity(
    results: tuple[ParamSensitivity, ...],
    *,
    name: str = "F15_sensitivity",
):
    """F15：龙卷风图——6 参数 × 3 指标，按影响幅度排序。"""
    import matplotlib.pyplot as plt

    from .figures import save_figure, setup_style

    font = setup_style()
    summary = summarize(results)
    labels = [item["param"] for item in summary][::-1]
    panels = [
        (
            "ΔDPS 最大偏移（%）",
            [item["max_abs_delta_dps"] * 100.0 for item in summary][::-1],
            "#00798c",
        ),
        ("选盘翻转率（%）", [item["max_flip_rate"] * 100.0 for item in summary][::-1], "#d1495b"),
        ("反超点最大位移（防御）", [item["max_abs_delta_crossover"] for item in summary][::-1],
         "#edae49"),
    ]
    figure, axes = plt.subplots(1, 3, figsize=(14.0, 4.4))
    for axis, (title, values, color) in zip(axes, panels):
        cleaned = [0.0 if abs(value) < 1e-6 else value for value in values]
        axis.barh(labels, cleaned, color=color, alpha=0.85)
        axis.set_title(title)
        axis.set_xlim(0.0, max(1.0, max(cleaned) * 1.15))
        for index, value in enumerate(cleaned):
            axis.text(value + 0.01 * max(1.0, max(cleaned)), index, f"{value:.2f}",
                      va="center", fontsize=8)
    axes[0].axvline(0.0, color="#333333", linewidth=0.8)
    figure.suptitle("F15 参数敏感性：6 个未标定参数的影响幅度")
    figure.tight_layout()
    caption = (
        "F15 参数敏感性：对 03 §8.1 的 6 个参数逐档重跑 45 个底稿（5 队 × 3 盘 × 3 敌防，p1 扰动），"
        "统计最坏档的 DPS 偏移、选盘翻转率与属伤↔穿透反超点位移；判据为翻转率 > 10% 或位移 > 150 防御。"
        "数据来源：outputs/metrics/e13_sensitivity.json。"
    )
    return save_figure(figure, name, caption, font=font)