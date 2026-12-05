"""`python -m src.models.train`：划分 + M0/M1 训练与评估（03 §4、§5、§7）。

产物：

- `outputs/splits.json`：划分（行数与组数，含 seed，供复核）；
- `outputs/metrics/metrics.json`：回归四项 + 选盘三项，M1 按多种子给均值±标准差。
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from src.etl import load_samples
from src.schema import SplitSpec

from .artifacts import ModelArtifact, save_artifact
from .bpnn import BPNNConfig, predict_bpnn, train_bpnn
from .data import apply_standardization, build_design, grouped_split, standardize
from .linear import fit_ridge, predict_ridge
from .metrics import regression_metrics, selection_metrics

OUTPUT_DIR = Path("outputs")
SEEDS: tuple[int, ...] = (1, 2, 3, 4, 5)


def evaluate(y_true: np.ndarray, y_pred: np.ndarray, groups: tuple[str, ...]) -> dict:
    return {
        "regression": regression_metrics(y_true, y_pred),
        "selection": selection_metrics(y_true, y_pred, groups),
    }


def _stack(runs: list[dict]) -> dict:
    """把多个种子的指标合成均值±标准差。"""
    summary: dict = {}
    for head in ("regression", "selection"):
        keys = runs[0][head].keys()
        summary[head] = {
            key: {
                "mean": float(np.mean([run[head][key] for run in runs])),
                "std": float(np.std([run[head][key] for run in runs])),
            }
            for key in keys
        }
    summary["seeds"] = [run["seed"] for run in runs]
    summary["epochs"] = [run["epochs"] for run in runs]
    return summary


def main() -> int:
    samples = load_samples()
    design = build_design(samples)
    spec = SplitSpec(seed=20261205)
    split = grouped_split(design.split_groups, spec)

    X, y = design.X, design.y
    mean, std, _ = standardize(X[list(split.train)])
    X_train = apply_standardization(X[list(split.train)], mean, std)
    X_val = apply_standardization(X[list(split.val)], mean, std)
    X_test = apply_standardization(X[list(split.test)], mean, std)
    y_train, y_val, y_test = y[list(split.train)], y[list(split.val)], y[list(split.test)]
    test_groups = tuple(design.selection_groups[index] for index in split.test)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "metrics").mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "splits.json").write_text(
        json.dumps(
            {
                "seed": split.seed,
                "group_key": split.group_key,
                "rows": {
                    "train": len(split.train),
                    "val": len(split.val),
                    "test": len(split.test),
                },
                "groups": {
                    "train": len({design.split_groups[i] for i in split.train}),
                    "val": len({design.split_groups[i] for i in split.val}),
                    "test": len({design.split_groups[i] for i in split.test}),
                },
                "test_sample_ids": [design.sample_ids[i] for i in split.test],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    ridge = fit_ridge(X_train, y_train)
    ridge_metrics = evaluate(y_test, predict_ridge(ridge, X_test), test_groups)

    runs: list[dict] = []
    #: 选中权重按**验证集**损失挑；它的测试集指标必须单列，
    #: 否则下游（E7/E8）拿它跟 5 种子均值比就永远对不上（两者不是同一个量）
    best: tuple[float, object, int, dict] | None = None
    for seed in SEEDS:
        config = BPNNConfig(seed=seed)
        trained = train_bpnn(X_train, y_train, X_val, y_val, config)
        prediction = predict_bpnn(trained, X_test)
        metrics = evaluate(y_test, prediction, test_groups)
        if best is None or trained.best_val_mse < best[0]:
            best = (trained.best_val_mse, trained, seed, metrics)
        runs.append(
            {
                "seed": seed,
                "epochs": trained.epochs_run,
                "regression": metrics["regression"],
                "selection": metrics["selection"],
            }
        )

    artifact = ModelArtifact(
        trained=best[1],  # type: ignore[index]
        mean=mean,
        std=std,
        vocabulary=design.vocabulary,
        feature_names=design.feature_names,
    )
    saved = save_artifact(OUTPUT_DIR / "models" / "m1_bpnn.pt", artifact)

    payload = {
        "rows": {"train": len(split.train), "val": len(split.val), "test": len(split.test)},
        "features": list(design.feature_names),
        "artifact": str(saved),
        "M0_ridge": ridge_metrics,
        "M1_bpnn": _stack(runs),
        #: 落盘产物（验证集最优种子）的测试集指标：E7/E8 与它逐位对拍
        "M1_artifact": {
            "seed": best[2],
            "regression": best[3]["regression"],
            "selection": best[3]["selection"],
        },
    }
    (OUTPUT_DIR / "metrics" / "metrics.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    ridge_reg = ridge_metrics["regression"]
    bpnn_reg = payload["M1_bpnn"]["regression"]
    print(
        f"rows train/val/test = {len(split.train)}/{len(split.val)}/{len(split.test)} | "
        f"features = {len(design.feature_names)}"
    )
    print(f"M0 ridge : R2={ridge_reg['r2']:.4f} MAE={ridge_reg['mae']:.1f} "
          f"top1={ridge_metrics['selection']['top1_acc']:.3f}")
    print(
        f"M1 bpnn  : R2={bpnn_reg['r2']['mean']:.4f}±{bpnn_reg['r2']['std']:.4f} "
        f"MAE={bpnn_reg['mae']['mean']:.1f} "
        f"top1={payload['M1_bpnn']['selection']['top1_acc']['mean']:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())