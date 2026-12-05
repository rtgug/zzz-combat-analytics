"""E8 环境敏感性（F5 分面）：天气、队伍配置档（邦布）、扰动与积蓄模型的对照（03 §8）。

前三条直接用数据集里的分组统计（同一格内换环境 / 换队伍配置后最优盘的分布会不会变），
积蓄模型（幂律 vs 线性近似）需要重跑仿真——它是 02 §6.1 明确要求量化的对照。

**邦布不再是环境轴**（02 §9.1）：数据里同一支队伍有两个配置档，差值就是邦布对本队的贡献，
覆盖八个通道（02 §9.2），不是只有精通与失衡两项。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict

from src.etl import load_samples, load_team_recipes
from src.models.artifacts import ModelArtifact, predict_samples
from src.schema import (
    DEFAULT_SIM_PARAMS,
    EnemyEnv,
    Perturbation,
    SimParams,
    StageEnv,
    TabularSample,
)
from src.sim import BaseRecipe, build_sample_rows, to_tabular

OUTPUT_DIR = Path("outputs")
DISCS = ("elem", "pen", "atk_pct")


class EnvEffect(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    label: str
    groups: int
    mean_dps: float
    elem_share: float
    pen_share: float
    atk_share: float


class BangbooGain(BaseModel):
    """一队的「带专属邦布 / 不带」配对对比（同一环境、同一盘、同一扰动）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    team_id: str
    bangboo_id: str
    dps_without: float
    dps_with: float
    #: （带 − 不带）/ 不带
    gain_pct: float


class EnvironmentReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    perturbation: tuple[EnvEffect, ...]
    weather: tuple[EnvEffect, ...]
    #: 两个配置档的汇总（不带 / 带专属邦布）
    bangboo: tuple[EnvEffect, ...]
    #: 逐队配对增益（03 §8 的新「邦布」一行）
    bangboo_by_team: tuple[BangbooGain, ...]
    buildup: tuple[EnvEffect, ...]


def _summarise(samples: tuple[TabularSample, ...], key, label: str) -> EnvEffect:
    """一组样本的均值 DPS 与「最优盘」的分布。"""
    groups: dict[str, list[TabularSample]] = {}
    for sample in samples:
        groups.setdefault(sample.group_key, []).append(sample)
    shares = {disc: 0 for disc in DISCS}
    dps: list[float] = []
    for rows in groups.values():
        best = max(rows, key=lambda item: item.labels.cycle_dps)
        shares[best.disc5_choice.value] += 1
        dps.extend(row.labels.cycle_dps for row in rows)
    total = len(groups) or 1
    return EnvEffect(
        label=label,
        groups=len(groups),
        mean_dps=float(np.mean(dps)) if dps else 0.0,
        elem_share=shares["elem"] / total,
        pen_share=shares["pen"] / total,
        atk_share=shares["atk_pct"] / total,
    )


def _bangboo_pair_key(sample: TabularSample) -> tuple:
    """配对键：除「配置档」以外的一切（同一环境、同一盘、同一扰动）。

    `base_recipe_id` 含 `team_config_id`（带/不带邦布不同组），所以不能用它配对。
    """
    return (
        sample.team_id,
        sample.perturbation_id,
        sample.disc5_choice.value,
        round(sample.features.enemy_def, 6),
        tuple(sorted((element.value, value) for element, value in sample.features.res.items())),
        sample.features.weather_id,
    )


def bangboo_gains(samples: tuple[TabularSample, ...]) -> tuple[BangbooGain, ...]:
    """逐队配对比较「不带邦布」与「带专属邦布」的 DPS（02 §9.1 的消融口径）。"""
    with_bangboo = {_bangboo_pair_key(sample): sample for sample in samples if sample.features.bangboo_id}
    without = {_bangboo_pair_key(sample): sample for sample in samples if not sample.features.bangboo_id}
    paired = [
        (key, without[key], with_bangboo[key])
        for key in without
        if key in with_bangboo
    ]
    if not paired:
        raise ValueError("数据集里没有成对的『带 / 不带邦布』样本，先重跑 python -m src.sim")
    by_team: dict[str, list[tuple[float, float, str]]] = {}
    for _key, without_sample, with_sample in paired:
        by_team.setdefault(without_sample.team_id, []).append(
            (
                without_sample.labels.cycle_dps,
                with_sample.labels.cycle_dps,
                with_sample.features.bangboo_id,
            )
        )
    gains: list[BangbooGain] = []
    for team_id in sorted(by_team):
        rows = by_team[team_id]
        base = float(np.mean([row[0] for row in rows]))
        top = float(np.mean([row[1] for row in rows]))
        gains.append(
            BangbooGain(
                team_id=team_id,
                bangboo_id=rows[0][2],
                dps_without=base,
                dps_with=top,
                gain_pct=(top - base) / base if base else 0.0,
            )
        )
    return tuple(gains)


def _buildup_effect(model: str, label: str) -> EnvEffect:
    """重跑 5 队 × 3 敌防 × 3 盘，比较幂律与线性积蓄。"""
    params = DEFAULT_SIM_PARAMS.model_copy(update={"buildup_model": model})
    perturbation = Perturbation(perturbation_id="p1", dodge_count=2, hit_taken=1,
                                buff_uptime={"team_buff": 0.9})
    stage = StageEnv()
    groups = 0
    dps: list[float] = []
    shares = {disc: 0 for disc in DISCS}
    for recipe in load_team_recipes():
        for level in (600.0, 952.8, 1588.0):
            enemy = EnemyEnv(
                enemy_id=f"e8_{recipe.team.team_id}_{level:.0f}", enemy_def=level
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
            best = max(rows, key=lambda row: row.labels.cycle_dps)
            shares[best.scenario.disc5_choice.value] += 1
            dps.extend(row.labels.cycle_dps for row in rows)
            groups += 1
    return EnvEffect(
        label=label,
        groups=groups,
        mean_dps=float(np.mean(dps)) if dps else 0.0,
        elem_share=shares["elem"] / groups,
        pen_share=shares["pen"] / groups,
        atk_share=shares["atk_pct"] / groups,
    )


def run_environment() -> EnvironmentReport:
    samples = load_samples()
    perturbations = tuple(
        _summarise(
            tuple(sample for sample in samples if sample.perturbation_id == key),
            key,
            f"扰动 {key}",
        )
        for key in ("p0", "p1", "p2")
    )
    weathers = tuple(
        _summarise(
            tuple(sample for sample in samples if sample.features.weather_id == key),
            key,
            "无天气" if key == "none" else "式舆剧变",
        )
        for key in ("none", "shiyu_33_3")
    )
    # 邦布是队伍配置档（02 §9.1）：同一支队伍的两档对比，而不是环境轴上的两个取值
    bangboos = (
        _summarise(
            tuple(sample for sample in samples if not sample.features.bangboo_id),
            "none",
            "不带邦布",
        ),
        _summarise(
            tuple(sample for sample in samples if sample.features.bangboo_id),
            "dedicated",
            "带专属邦布",
        ),
    )
    buildup = (
        _buildup_effect("power", "幂律（默认）"),
        _buildup_effect("linear", "线性近似 AM/115"),
    )
    return EnvironmentReport(
        perturbation=perturbations,
        weather=weathers,
        bangboo=bangboos,
        bangboo_by_team=bangboo_gains(samples),
        buildup=buildup,
    )


def plot_residual_facets(artifact: ModelArtifact, *, name: str = "F5_residuals"):
    """F5：残差 vs 敌防，按扰动档位分面（三档各一子图）。"""
    import json

    import matplotlib.pyplot as plt

    from .figures import save_figure, setup_style

    font = setup_style()
    samples = load_samples()
    splits = json.loads((OUTPUT_DIR / "splits.json").read_text(encoding="utf-8"))
    test_ids = set(splits["test_sample_ids"])
    rows = [sample for sample in samples if sample.sample_id in test_ids]
    predictions = predict_samples(artifact, tuple(rows))

    figure, axes = plt.subplots(1, 3, figsize=(13.6, 4.2), sharey=True)
    for axis, key in zip(axes, ("p0", "p1", "p2")):
        subset = [
            (row, predicted)
            for row, predicted in zip(rows, predictions)
            if row.perturbation_id == key
        ]
        x = np.array([row.features.enemy_def for row, _ in subset])
        residual = np.array([(predicted - row.labels.cycle_dps) / row.labels.cycle_dps
                             for row, predicted in subset])
        axis.scatter(x, residual * 100.0, s=10, alpha=0.5, color="#00798c")
        axis.axhline(0.0, color="#333333", linewidth=1.0)
        axis.set_title(f"扰动 {key}")
        axis.set_xlabel("敌方防御")
    axes[0].set_ylabel("相对残差（%）")
    figure.suptitle("F5 残差 vs 敌防（按扰动档位分面，测试集）")
    figure.tight_layout()
    caption = (
        "F5 残差分析：纵轴为（预测 − 真值）/ 真值的百分比，横轴为敌防；三档扰动分别成图。"
        "数据来源：outputs/metrics/e8_environment.json 与测试集预测。"
    )
    return save_figure(figure, name, caption, font=font)
