"""E3 多头消融（M1 vs M2）+ F3 训练曲线 + F4 预测对比（03 §5、§8）。

M2 = 共享主干 + 三个输出头（DPS / 首次失衡 / 直伤占比），损失加权 (1.0, 0.3, 0.5)；
M1 = 同结构但只回归 DPS。两者用同一划分、同一标准化、同一种子序列。
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from pydantic import BaseModel, ConfigDict

from src.etl import load_samples
from src.models.bpnn import BPNNConfig, predict_bpnn, train_bpnn
from src.models.data import apply_standardization, build_design, grouped_split, standardize
from src.models.metrics import regression_metrics, selection_metrics
from src.models.multitask import MultiTaskConfig, predict_multitask, train_multitask
from src.schema import SplitSpec


class AblationRun(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    model: str
    seed: int
    r2: float
    mae: float
    top1_acc: float
    share_mae: float | None = None
    stun_mae: float | None = None
    epochs: int = 0


@dataclass(frozen=True)
class AblationResult:
    m1: tuple[AblationRun, ...]
    m2: tuple[AblationRun, ...]
    m1_curve: tuple[tuple[float, ...], tuple[float, ...]]
    m2_curve: tuple[tuple[float, ...], tuple[float, ...]]
    y_true: np.ndarray
    y_m1: np.ndarray
    y_m2: np.ndarray
    y_share: np.ndarray
    y_share_m2: np.ndarray


def _targets(samples) -> tuple[np.ndarray, np.ndarray]:
    dps = np.array([sample.labels.cycle_dps for sample in samples], dtype=np.float64)
    stun = np.array(
        [sample.labels.first_stun_sec if sample.labels.first_stun_sec is not None else 0.0
         for sample in samples],
        dtype=np.float64,
    )
    share = np.array([sample.labels.direct_share for sample in samples], dtype=np.float64)
    mask = np.array([sample.labels.first_stun_sec is not None for sample in samples])
    return np.stack([dps, stun, share], axis=1), mask


def run_ablation(*, seeds: tuple[int, ...] = (1, 2, 3, 4, 5)) -> AblationResult:
    samples = load_samples()
    design = build_design(samples)
    split = grouped_split(design.split_groups, SplitSpec(seed=20261205))
    X, y = design.X, design.y
    targets, mask = _targets(samples)
    mean, std, _ = standardize(X[list(split.train)])
    X_train = apply_standardization(X[list(split.train)], mean, std)
    X_val = apply_standardization(X[list(split.val)], mean, std)
    X_test = apply_standardization(X[list(split.test)], mean, std)
    y_train, y_val, y_test = y[list(split.train)], y[list(split.val)], y[list(split.test)]
    test_index = list(split.test)
    test_groups = tuple(design.selection_groups[index] for index in test_index)

    runs_m1: list[AblationRun] = []
    runs_m2: list[AblationRun] = []
    curve_m1 = ((), ())
    curve_m2 = ((), ())
    prediction_m1 = np.zeros_like(y_test)
    prediction_m2 = np.zeros_like(y_test)
    share_m2 = np.zeros_like(y_test)

    for seed in seeds:
        m1 = train_bpnn(
            X_train, y_train, X_val, y_val, BPNNConfig(seed=seed)
        )
        pred_m1 = predict_bpnn(m1, X_test)
        metrics = regression_metrics(y_test, pred_m1)
        selection = selection_metrics(y_test, pred_m1, test_groups)
        runs_m1.append(
            AblationRun(
                model="M1 单头",
                seed=seed,
                r2=metrics["r2"],
                mae=metrics["mae"],
                top1_acc=selection["top1_acc"],
                epochs=m1.epochs_run,
            )
        )

        m2 = train_multitask(
            X_train, targets[list(split.train)], mask[list(split.train)],
            X_val, targets[list(split.val)], mask[list(split.val)],
            MultiTaskConfig(seed=seed),
        )
        pred_m2, _stun_m2, pred_share = predict_multitask(m2, X_test)
        metrics = regression_metrics(y_test, pred_m2)
        selection = selection_metrics(y_test, pred_m2, test_groups)
        test_mask = mask[test_index]
        stun_error = float(np.mean(np.abs(_stun_m2 - targets[test_index][:, 1])[test_mask]))
        share_error = float(np.mean(np.abs(pred_share - targets[test_index][:, 2])))
        runs_m2.append(
            AblationRun(
                model="M2 多头",
                seed=seed,
                r2=metrics["r2"],
                mae=metrics["mae"],
                top1_acc=selection["top1_acc"],
                share_mae=share_error,
                stun_mae=stun_error,
                epochs=m2.epochs_run,
            )
        )

        if seed == seeds[0]:
            curve_m1 = (m1.train_history, m1.history)
            curve_m2 = (m2.train_history, m2.val_history)
            prediction_m1 = pred_m1
            prediction_m2 = pred_m2
            share_m2 = pred_share

    return AblationResult(
        m1=tuple(runs_m1),
        m2=tuple(runs_m2),
        m1_curve=curve_m1,
        m2_curve=curve_m2,
        y_true=y_test,
        y_m1=prediction_m1,
        y_m2=prediction_m2,
        y_share=targets[test_index][:, 2],
        y_share_m2=share_m2,
    )


def plot_training_curves(result: AblationResult, *, name: str = "F3_training_curves"):
    """F3：M1 / M2 的训练与验证损失曲线（第一个种子）。"""
    import matplotlib.pyplot as plt

    from .figures import save_figure, setup_style

    font = setup_style()
    figure, axes = plt.subplots(1, 2, figsize=(11.2, 4.2))
    panels = [("M1 单头", result.m1_curve), ("M2 多头", result.m2_curve)]
    for axis, (title, (train, val)) in zip(axes, panels):
        axis.plot(range(1, len(train) + 1), train, label="训练损失", color="#00798c")
        axis.plot(range(1, len(val) + 1), val, label="验证损失", color="#d1495b")
        axis.set_yscale("log")
        axis.set_xlabel("epoch")
        axis.set_ylabel("标准化 MSE")
        axis.set_title(title)
        axis.legend()
    figure.suptitle("F3 训练/验证损失（种子 1）")
    figure.tight_layout()
    caption = (
        "F3 训练曲线：左 M1 单头、右 M2 多头；纵轴为标准化 MSE（对数刻度），用于观察收敛与过拟合窗口。"
        "数据来源：outputs/metrics/e3_ablation.json 的曲线序列。"
    )
    return save_figure(figure, name, caption, font=font)


def plot_predictions(result: AblationResult, *, name: str = "F4_pred_vs_true"):
    """F4：DPS 头预测 vs 真值（M1 / M2 两个面板）与直伤占比头误差。"""
    import matplotlib.pyplot as plt

    from .figures import save_figure, setup_style

    font = setup_style()
    figure, axes = plt.subplots(1, 3, figsize=(14.4, 4.4))
    for axis, title, predicted in (
        (axes[0], "M1 单头", result.y_m1),
        (axes[1], "M2 多头", result.y_m2),
    ):
        axis.scatter(result.y_true, predicted, s=10, alpha=0.55, color="#00798c")
        low = float(min(result.y_true.min(), predicted.min()))
        high = float(max(result.y_true.max(), predicted.max()))
        axis.plot([low, high], [low, high], color="#333333", linewidth=1.0, linestyle="--")
        axis.set_xlabel("真值 DPS")
        axis.set_ylabel("预测 DPS")
        axis.set_title(title)
    axes[2].scatter(result.y_share, result.y_share_m2, s=10, alpha=0.55, color="#d1495b")
    axes[2].set_xlabel("真值直伤占比")
    axes[2].set_ylabel("预测直伤占比")
    axes[2].set_title("M2 直伤占比头")
    figure.suptitle("F4 预测 vs 真值（测试集）")
    figure.tight_layout()
    caption = (
        "F4 预测对比：左 M1、中 M2 的 DPS 头，右为 M2 的直伤占比头；虚线为 y=x。"
        "数据来源：outputs/metrics/e3_ablation.json 的测试集预测。"
    )
    return save_figure(figure, name, caption, font=font)