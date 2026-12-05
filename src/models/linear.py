"""M0：Ridge 线性基线（闭式解，numpy 实现，避免新增依赖）。"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class RidgeModel:
    """只在标准化后的特征上拟合；截距项不参与正则。"""

    weights: np.ndarray
    bias: float


def fit_ridge(X: np.ndarray, y: np.ndarray, alpha: float = 1e-3) -> RidgeModel:
    """解 (XcᵀXc + αI) w = Xcᵀyc；截距不参与正则，所以先把 X/y 中心化。"""
    if X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0]:
        raise ValueError(f"形状不匹配：X={X.shape} y={y.shape}")
    x_mean = X.mean(axis=0)
    y_mean = float(y.mean())
    x_centered = X - x_mean
    y_centered = y - y_mean
    n_features = X.shape[1]
    gram = x_centered.T @ x_centered + alpha * np.eye(n_features)
    weights = np.linalg.solve(gram, x_centered.T @ y_centered)
    intercept = float(y_mean - x_mean @ weights)
    return RidgeModel(weights=weights, bias=intercept)


def predict_ridge(model: RidgeModel, X: np.ndarray) -> np.ndarray:
    return X @ model.weights + model.bias
