"""E7 选盘决策（F9）：混淆矩阵、分队伍/分敌防的 top-1 与后悔（03 §10）。

对测试集每个底稿组（同队、同环境、同扰动下的三种 5 号盘）比较「模型推荐」与「真值最优」，
并把「预测差距 < 1% 判等价」的平局单独统计，避免把极小的数值差算成决策错误。
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict

from src.etl import load_samples
from src.models.artifacts import ModelArtifact, predict_samples
from src.schema import SlotMain

OUTPUT_DIR = Path("outputs")
DISPLAY = {SlotMain.ELEM: "属伤", SlotMain.PEN: "穿透", SlotMain.ATK_PCT: "攻击"}


class SelectionReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    groups: int
    top1_acc: float
    regret_mean: float
    regret_p95: float
    tie_rate: float
    #: 真值最优 → 模型推荐 的计数
    confusion: dict[str, dict[str, int]]
    per_team: dict[str, float]
    per_def_bucket: dict[str, float]


def _bucket(enemy_def: float) -> str:
    if enemy_def <= 953.0:
        return "低防（≤953）"
    if enemy_def <= 1588.0:
        return "中防（1200–1588）"
    return "高防（≥2000）"


def run_selection(artifact: ModelArtifact) -> SelectionReport:
    """读测试集、预测、按组比较；不做任何重采样。"""
    samples = load_samples()
    splits = json.loads((OUTPUT_DIR / "splits.json").read_text(encoding="utf-8"))
    test_ids = set(splits["test_sample_ids"])
    rows = [sample for sample in samples if sample.sample_id in test_ids]
    if not rows:
        raise ValueError("测试集为空，先跑 python -m src.models.train")
    predictions = predict_samples(artifact, tuple(rows))

    buckets: dict[str, list[int]] = {}
    for index, sample in enumerate(rows):
        buckets.setdefault(sample.group_key, []).append(index)

    confusion = {
        DISPLAY[choice]: {other: 0 for other in DISPLAY.values()} for choice in DISPLAY
    }
    per_team: dict[str, list[int]] = {}
    per_bucket: dict[str, list[int]] = {}
    regrets: list[float] = []
    ties = 0
    hits = 0

    for indices in buckets.values():
        true_dps = np.array([rows[index].labels.cycle_dps for index in indices])
        predicted = np.array([predictions[index] for index in indices])
        best_local = int(np.argmax(true_dps))
        chosen_local = int(np.argmax(predicted))
        best = rows[indices[best_local]]
        chosen = rows[indices[chosen_local]]
        confusion[DISPLAY[best.disc5_choice]][DISPLAY[chosen.disc5_choice]] += 1

        hit = chosen.disc5_choice is best.disc5_choice
        hits += int(hit)
        per_team.setdefault(best.team_id, []).append(int(hit))
        per_bucket.setdefault(_bucket(best.features.enemy_def), []).append(int(hit))
        if not hit:
            regrets.append(
                (best.labels.cycle_dps - chosen.labels.cycle_dps) / best.labels.cycle_dps
            )
            gap = abs(predicted[chosen_local] - predicted[best_local])
            if gap / best.labels.cycle_dps <= 0.01:
                ties += 1

    total = len(buckets)
    return SelectionReport(
        groups=total,
        top1_acc=hits / total,
        regret_mean=float(np.mean(regrets)) if regrets else 0.0,
        regret_p95=float(np.percentile(regrets, 95)) if regrets else 0.0,
        tie_rate=ties / total,
        confusion=confusion,
        per_team={team: float(np.mean(values)) for team, values in per_team.items()},
        per_def_bucket={key: float(np.mean(values)) for key, values in per_bucket.items()},
    )


def plot_confusion(report: SelectionReport, *, name: str = "F9_selection"):
    """F9：真值最优 × 模型推荐的 3×3 计数热力图。"""
    import matplotlib.pyplot as plt

    from .figures import save_figure, setup_style

    font = setup_style()
    labels = [DISPLAY[choice] for choice in (SlotMain.ELEM, SlotMain.PEN, SlotMain.ATK_PCT)]
    matrix = np.array([[report.confusion[row][column] for column in labels] for row in labels])

    figure, axis = plt.subplots(figsize=(5.6, 4.8))
    image = axis.imshow(matrix, cmap="Blues")
    for row in range(len(labels)):
        for column in range(len(labels)):
            axis.text(column, row, str(matrix[row, column]), ha="center", va="center",
                      color="#333333", fontsize=12)
    axis.set_xticks(range(len(labels)))
    axis.set_yticks(range(len(labels)))
    axis.set_xticklabels(labels)
    axis.set_yticklabels(labels)
    axis.set_xlabel("模型推荐")
    axis.set_ylabel("真值最优")
    axis.set_title(f"F9 选盘混淆矩阵（top-1 {report.top1_acc:.3f}，n={report.groups}）")
    figure.colorbar(image, ax=axis, shrink=0.85, label="底稿组数")
    figure.tight_layout()
    caption = (
        "F9 选盘混淆矩阵：测试集每个底稿组取三种 5 号盘中真值 DPS 最高者为「真值最优」、"
        "模型预测最高者为「模型推荐」；对角线为命中。数据来源：outputs/metrics/e7_selection.json。"
    )
    return save_figure(figure, name, caption, font=font)
