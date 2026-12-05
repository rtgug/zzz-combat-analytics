"""E7 选盘决策与 E8 环境敏感性的单元测试（03 §8、§10）。"""

from __future__ import annotations

import numpy as np
import pytest

from src.analysis.environment import _summarise, run_environment
from src.analysis.selection import OUTPUT_DIR, run_selection
from src.etl import load_samples
from src.models.artifacts import load_artifact

ARTIFACT = "outputs/models/m1_bpnn.pt"
METRICS = "outputs/metrics/metrics.json"
has_artifact = pytest.mark.skipif(
    not __import__("pathlib").Path(ARTIFACT).exists(), reason="模型未训练"
)
#: 该用例要对比训练时落盘的 metrics.json；单独跑 pytest（未训练）时应跳过而不是报错
has_metrics = pytest.mark.skipif(
    not __import__("pathlib").Path(METRICS).exists(), reason="未生成 metrics.json"
)


@has_artifact
@has_metrics
def test_selection_matches_train_metrics() -> None:
    """E7 独立实现的结果必须与训练时 metrics.json 的 top-1 对得上。"""
    import json

    artifact = load_artifact(ARTIFACT)
    report = run_selection(artifact)
    metrics = json.loads((OUTPUT_DIR / "metrics" / "metrics.json").read_text(encoding="utf-8"))
    expected = metrics["M1_bpnn"]["selection"]["top1_acc"]["mean"]
    assert report.top1_acc == pytest.approx(expected, abs=1e-9)
    assert report.groups == int(metrics["M1_bpnn"]["selection"]["groups"]["mean"])


@has_artifact
def test_selection_confusion_sums_to_groups() -> None:
    report = run_selection(load_artifact(ARTIFACT))
    total = sum(sum(row.values()) for row in report.confusion.values())
    assert total == report.groups
    assert 0.0 <= report.top1_acc <= 1.0
    assert report.regret_mean >= 0.0


def test_summarise_shares_sum_to_one() -> None:
    samples = load_samples()
    subset = tuple(sample for sample in samples if sample.perturbation_id == "p0")
    effect = _summarise(subset, "p0", "p0")
    assert effect.groups > 0
    assert effect.elem_share + effect.pen_share + effect.atk_share == pytest.approx(1.0)
    assert effect.mean_dps > 0.0


def test_environment_reports_all_four_axes() -> None:
    report = run_environment()
    assert len(report.perturbation) == 3
    assert len(report.weather) == 2
    assert len(report.bangboo) == 2
    assert len(report.buildup) == 2
    # 扰动越重，平均 DPS 越低
    means = [item.mean_dps for item in report.perturbation]
    assert means[0] > means[1] > means[2]
    # 线性近似与幂律必须给出不同的 DPS（否则这个开关没生效）
    power, linear = report.buildup
    assert power.mean_dps != pytest.approx(linear.mean_dps, rel=1e-6)