"""E2 / E4 模型对照（F10）：线性基线 vs BPNN 变体。

E2 = M0 vs M1；E4 = 层数（1/2/3 层）与优化器（Adam vs SGD）对照——对应 03 §5、§8。
"""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel, ConfigDict

from src.etl import load_samples
from src.models.bpnn import BPNNConfig, predict_bpnn, train_bpnn
from src.models.data import apply_standardization, build_design, grouped_split, standardize
from src.models.linear import fit_ridge, predict_ridge
from src.models.metrics import regression_metrics, selection_metrics
from src.schema import SplitSpec


class Variant(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    kind: str
    hidden: tuple[int, ...] = (64, 32)
    optimizer: str = "adam"


class VariantResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    r2_mean: float
    r2_std: float
    mae_mean: float
    mae_std: float
    top1_mean: float
    top1_std: float
    regret_mean: float
    regret_std: float


#: 03 §5 的对照集合：M0（基线）→ M1（2 层）→ M5a/M5b（1/3 层）→ M6（SGD）
VARIANTS: tuple[Variant, ...] = (
    Variant(name="M0 Ridge", kind="ridge"),
    Variant(name="M1 64-32 Adam", kind="bpnn", hidden=(64, 32), optimizer="adam"),
    Variant(name="M5a 1层 64", kind="bpnn", hidden=(64,), optimizer="adam"),
    Variant(name="M5b 3层 64-32-16", kind="bpnn", hidden=(64, 32, 16), optimizer="adam"),
    Variant(name="M6 64-32 SGD", kind="bpnn", hidden=(64, 32), optimizer="sgd"),
)


def run_comparison(
    *,
    samples=None,
    seeds: tuple[int, ...] = (1, 2, 3, 4, 5),
    split_seed: int = 20261205,
) -> tuple[VariantResult, ...]:
    """同一划分、同一标准化下对比 5 个变体；BPNN 按种子给均值±标准差。"""
    data = samples if samples is not None else load_samples()
    design = build_design(data)
    split = grouped_split(design.split_groups, SplitSpec(seed=split_seed))
    X, y = design.X, design.y
    mean, std, _ = standardize(X[list(split.train)])
    X_train = apply_standardization(X[list(split.train)], mean, std)
    X_val = apply_standardization(X[list(split.val)], mean, std)
    X_test = apply_standardization(X[list(split.test)], mean, std)
    y_train, y_val, y_test = y[list(split.train)], y[list(split.val)], y[list(split.test)]
    test_groups = tuple(design.selection_groups[index] for index in split.test)

    results: list[VariantResult] = []
    for variant in VARIANTS:
        r2: list[float] = []
        mae: list[float] = []
        top1: list[float] = []
        regret: list[float] = []
        if variant.kind == "ridge":
            model = fit_ridge(X_train, y_train)
            prediction = predict_ridge(model, X_test)
            regression = regression_metrics(y_test, prediction)
            selection = selection_metrics(y_test, prediction, test_groups)
            r2.append(regression["r2"])
            mae.append(regression["mae"])
            top1.append(selection["top1_acc"])
            regret.append(selection["regret_mean"])
        else:
            for seed in seeds:
                config = BPNNConfig(
                    hidden=variant.hidden,
                    optimizer=variant.optimizer,
                    seed=seed,
                )
                trained = train_bpnn(X_train, y_train, X_val, y_val, config)
                prediction = predict_bpnn(trained, X_test)
                regression = regression_metrics(y_test, prediction)
                selection = selection_metrics(y_test, prediction, test_groups)
                r2.append(regression["r2"])
                mae.append(regression["mae"])
                top1.append(selection["top1_acc"])
                regret.append(selection["regret_mean"])
        results.append(
            VariantResult(
                name=variant.name,
                r2_mean=float(np.mean(r2)),
                r2_std=float(np.std(r2)),
                mae_mean=float(np.mean(mae)),
                mae_std=float(np.std(mae)),
                top1_mean=float(np.mean(top1)),
                top1_std=float(np.std(top1)),
                regret_mean=float(np.mean(regret)),
                regret_std=float(np.std(regret)),
            )
        )
    return tuple(results)


def plot_comparison(results: tuple[VariantResult, ...], *, name: str = "F10_model_comparison"):
    """F10：分组柱状 + 95% 置信区间（R² 与选盘 top-1）。"""
    import matplotlib.pyplot as plt

    from .figures import save_figure, setup_style

    font = setup_style()
    labels = [item.name for item in results]
    positions = np.arange(len(results))
    figure, axes = plt.subplots(1, 2, figsize=(12.4, 4.6))
    panels = [
        ("R²", [item.r2_mean for item in results], [item.r2_std for item in results], "#00798c"),
        ("选盘 top-1", [item.top1_mean for item in results],
         [item.top1_std for item in results], "#d1495b"),
    ]
    for axis, (title, values, errors, color) in zip(axes, panels):
        interval = [1.96 * error / np.sqrt(5) for error in errors]
        axis.bar(positions, values, yerr=interval, capsize=4, color=color, alpha=0.85)
        axis.set_xticks(positions)
        axis.set_xticklabels(labels, rotation=20, ha="right", fontsize=9)
        axis.set_title(title)
        axis.set_ylim(0.0, 1.05)
    figure.suptitle("F10 模型对照（5 种子，误差棒为 95% CI）")
    figure.tight_layout()
    caption = (
        "F10 模型对照：M0 线性基线、M1 两层 BPNN、M5a/M5b 一层/三层、M6 SGD。"
        "左图 R²，右图选盘 top-1；误差棒为 5 个种子均值的 95% 置信区间。"
        "数据来源：outputs/metrics/e2e4_comparison.json。"
    )
    return save_figure(figure, name, caption, font=font)