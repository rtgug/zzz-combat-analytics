"""评估指标（03 §7）：回归四项 + 选盘三项。"""

from __future__ import annotations

import numpy as np


def regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """MAE / RMSE / R² / MAPE。"""
    y_true = np.asarray(y_true, dtype=np.float64)
    y_pred = np.asarray(y_pred, dtype=np.float64)
    residual = y_pred - y_true
    mae = float(np.mean(np.abs(residual)))
    rmse = float(np.sqrt(np.mean(residual**2)))
    variance = float(np.sum((y_true - y_true.mean()) ** 2))
    r2 = 1.0 - float(np.sum(residual**2)) / variance if variance > 0.0 else 0.0
    denominator = np.where(np.abs(y_true) > 1e-12, np.abs(y_true), np.nan)
    mape = float(np.nanmean(np.abs(residual) / denominator) * 100.0)
    return {"mae": mae, "rmse": rmse, "r2": r2, "mape": mape}


def _rank(values: np.ndarray) -> np.ndarray:
    """平均秩（处理并列），用于组内 Spearman。"""
    order = np.argsort(values, kind="mergesort")
    ranks = np.empty(len(values), dtype=np.float64)
    sorted_values = values[order]
    index = 0
    while index < len(values):
        end = index
        while end + 1 < len(values) and sorted_values[end + 1] == sorted_values[index]:
            end += 1
        ranks[order[index : end + 1]] = (index + end) / 2.0 + 1.0
        index = end + 1
    return ranks


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 2:
        return float("nan")
    ra, rb = _rank(a), _rank(b)
    if ra.std() < 1e-12 or rb.std() < 1e-12:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def selection_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    groups: tuple[str, ...],
    *,
    tie_ratio: float = 0.01,
) -> dict[str, float]:
    """组内三选一的 top-1、regret、Spearman 与平局率。"""
    y_true = np.asarray(y_true, dtype=np.float64)
    y_pred = np.asarray(y_pred, dtype=np.float64)
    buckets: dict[str, list[int]] = {}
    for index, group in enumerate(groups):
        buckets.setdefault(group, []).append(index)

    hits = 0
    ties = 0
    regrets: list[float] = []
    rhos: list[float] = []
    for indices in buckets.values():
        actual = y_true[indices]
        predicted = y_pred[indices]
        best_index = int(np.argmax(actual))
        chosen = int(np.argmax(predicted))
        if chosen == best_index:
            hits += 1
        else:
            gap = (actual[best_index] - actual[chosen]) / actual[best_index]
            regrets.append(float(gap))
            predicted_gap = abs(predicted[chosen] - predicted[best_index])
            if predicted_gap / actual[best_index] <= tie_ratio:
                ties += 1
        rho = _spearman(actual, predicted)
        if not np.isnan(rho):
            rhos.append(rho)

    total = len(buckets)
    return {
        "groups": float(total),
        "top1_acc": hits / total if total else 0.0,
        "regret_mean": float(np.mean(regrets)) if regrets else 0.0,
        "regret_p95": float(np.percentile(regrets, 95)) if regrets else 0.0,
        "tie_rate": ties / total if total else 0.0,
        "spearman": float(np.mean(rhos)) if rhos else float("nan"),
    }
