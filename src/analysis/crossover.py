"""E6 反超点扫描（03 §8、§11 的 F8）：敌防 600→3000，步长 100。

同一支队伍、同一环境，只换 5 号盘；先用仿真器算真值，再用 M1 预测，
把两条曲线画在一起，标出各自的反超点（属伤 ↔ 穿透）。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict

from src.models.artifacts import ModelArtifact, predict_samples
from src.schema import (
    Element,
    EnemyEnv,
    Perturbation,
    SlotMain,
    StageEnv,
    TeamRecipe,
)
from src.sim import BaseRecipe, build_sample_rows, to_tabular

DISPLAY = {
    SlotMain.ELEM: "属伤盘",
    SlotMain.PEN: "穿透盘",
    SlotMain.ATK_PCT: "攻击盘",
}
COLORS = {SlotMain.ELEM: "#d1495b", SlotMain.PEN: "#00798c", SlotMain.ATK_PCT: "#edae49"}


class ScanPoint(BaseModel):
    """单个 (敌防, 5 号盘) 的仿真真值与模型预测。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    enemy_def: float
    disc5_choice: SlotMain
    true_dps: float
    predicted_dps: float


class CrossoverScan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    team_id: str
    points: tuple[ScanPoint, ...]
    true_crossover_def: float | None
    predicted_crossover_def: float | None

    @property
    def delta_crossover(self) -> float | None:
        if self.true_crossover_def is None or self.predicted_crossover_def is None:
            return None
        return self.predicted_crossover_def - self.true_crossover_def


def scan_team(
    *,
    recipe: TeamRecipe,
    artifact: ModelArtifact,
    defs: tuple[float, ...],
    stage: StageEnv,
    perturbation: Perturbation,
    res: dict[Element, float] | None = None,
    daze_threshold: float = 4200.0,
) -> CrossoverScan:
    """扫完一档敌防就落三个点（三种 5 号盘），真值与预测都记下来。"""
    points: list[ScanPoint] = []
    for level in defs:
        enemy = EnemyEnv(
            enemy_id=f"e6_{recipe.team.team_id}_{level:.0f}",
            enemy_def=level,
            res=dict(res or {}),
            daze_threshold=daze_threshold,
            weather_id=(stage.weather.weather_id if stage.weather is not None else ""),
            bangboo_id=(stage.bangboo.bangboo_id if stage.bangboo is not None else ""),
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
        samples = tuple(to_tabular(row) for row in build_sample_rows(base, (perturbation,)))
        predictions = predict_samples(artifact, samples)
        for sample, predicted in zip(samples, predictions):
            points.append(
                ScanPoint(
                    enemy_def=level,
                    disc5_choice=sample.disc5_choice,
                    true_dps=sample.labels.cycle_dps,
                    predicted_dps=float(predicted),
                )
            )
    ordered = tuple(sorted(points, key=lambda item: (item.enemy_def, item.disc5_choice.value)))
    true_curves = _curves(ordered, "true_dps")
    predicted_curves = _curves(ordered, "predicted_dps")
    return CrossoverScan(
        team_id=recipe.team.team_id,
        points=ordered,
        true_crossover_def=find_crossover(true_curves[0], true_curves[1], true_curves[2]),
        predicted_crossover_def=find_crossover(
            predicted_curves[0], predicted_curves[1], predicted_curves[2]
        ),
    )


def _curves(points: tuple[ScanPoint, ...], field: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    defs = np.array(sorted({point.enemy_def for point in points}), dtype=np.float64)
    by_choice: dict[SlotMain, list[float]] = {choice: [] for choice in DISPLAY}
    for point in points:
        by_choice[point.disc5_choice].append(float(getattr(point, field)))
    return (
        defs,
        np.array(by_choice[SlotMain.ELEM]),
        np.array(by_choice[SlotMain.PEN]),
    )


def find_crossover(
    defs: np.ndarray, elem_dps: np.ndarray, pen_dps: np.ndarray
) -> float | None:
    """属伤盘与穿透盘的 DPS 交点（线性插值）；全程不分胜负时返回 None。"""
    diff = pen_dps - elem_dps
    for index in range(len(diff) - 1):
        if diff[index] == 0.0:
            return float(defs[index])
        if diff[index] < 0.0 <= diff[index + 1]:
            span = diff[index + 1] - diff[index]
            ratio = -diff[index] / span
            return float(defs[index] + ratio * (defs[index + 1] - defs[index]))
    return None


def plot_scan(scans: tuple[CrossoverScan, ...], *, name: str = "F8_crossover"):
    """F8：三盘折线 × 敌防，真值实线、预测虚线，标出反超点。"""
    import matplotlib.pyplot as plt

    from .figures import save_figure, setup_style

    font = setup_style()
    columns = 3
    rows = (len(scans) + columns - 1) // columns
    figure, axes = plt.subplots(rows, columns, figsize=(5.4 * columns, 3.8 * rows), squeeze=False)
    for axis, scan in zip(axes.flat, scans):
        defs = np.array(sorted({point.enemy_def for point in scan.points}), dtype=np.float64)
        true_curves = _curves(scan.points, "true_dps")
        predicted_curves = _curves(scan.points, "predicted_dps")
        for choice, color in COLORS.items():
            true_values = _values(scan.points, choice, "true_dps")
            predicted_values = _values(scan.points, choice, "predicted_dps")
            axis.plot(defs, true_values, color=color, linewidth=2.0, label=f"{DISPLAY[choice]}·仿真")
            axis.plot(
                defs,
                predicted_values,
                color=color,
                linewidth=1.4,
                linestyle="--",
                label=f"{DISPLAY[choice]}·BPNN",
            )
        if scan.true_crossover_def is not None:
            axis.axvline(
                scan.true_crossover_def, color="#333333", linestyle=":", linewidth=1.2, alpha=0.8
            )
        if scan.predicted_crossover_def is not None:
            axis.axvline(
                scan.predicted_crossover_def,
                color="#888888",
                linestyle=":",
                linewidth=1.2,
                alpha=0.8,
            )
        axis.set_title(f"{scan.team_id}（真值交点 {scan.true_crossover_def:.0f} 防）"
                       if scan.true_crossover_def
                       else f"{scan.team_id}（未出现反超）")
        axis.set_xlabel("敌方防御")
        axis.set_ylabel("单轮循环 DPS")
    for axis in axes.flat[len(scans) :]:
        axis.axis("off")
    handles, labels = axes.flat[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", ncol=6, fontsize=9, frameon=False)
    figure.tight_layout(rect=(0, 0.04, 1, 1))
    caption = (
        "F8 反超点曲线：五队在中立抗性、无天气/无邦布、p0 扰动下扫描敌防 600–3000（步长 100）。"
        "实线为自研仿真器真值，虚线为 M1 BPNN 预测，竖虚线标出属伤盘与穿透盘的交点。"
        "数据来源：outputs/metrics/e6_crossover.json；模型：outputs/models/m1_bpnn.pt。"
    )
    png, pdf = save_figure(figure, name, caption, font=font)
    return png, pdf


def _values(points: tuple[ScanPoint, ...], choice: SlotMain, field: str) -> np.ndarray:
    ordered = [point for point in points if point.disc5_choice is choice]
    ordered.sort(key=lambda item: item.enemy_def)
    return np.array([float(getattr(point, field)) for point in ordered], dtype=np.float64)
