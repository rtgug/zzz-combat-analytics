"""建模层测试：特征矩阵、标准化、M0/M1 与指标（03 §3、§5、§7）。"""

from __future__ import annotations

import numpy as np
import pytest

from src.etl import load_samples
from src.models.bpnn import BPNNConfig, predict_bpnn, train_bpnn
from src.models.data import FEATURE_NUMERIC, build_design, standardize
from src.models.linear import fit_ridge, predict_ridge
from src.models.metrics import regression_metrics, selection_metrics


def test_design_matrix_shape_and_names() -> None:
    design = build_design(load_samples())
    assert design.X.dtype == np.float64
    assert design.y.dtype == np.float64
    assert design.X.shape[0] == design.y.shape[0] == len(load_samples())
    assert design.X.shape[1] == len(design.feature_names)
    for name in FEATURE_NUMERIC:
        assert name in design.feature_names
    assert any(name.startswith("team_") for name in design.feature_names)
    assert any(name.startswith("element_") for name in design.feature_names)


def test_design_excludes_label_columns() -> None:
    """标签与审计列一律不得出现在特征矩阵（01 §6 的硬禁入）。"""
    design = build_design(load_samples())
    for forbidden in ("cycle_dps", "cycle_sec", "total_dmg", "direct_share", "best_slot5"):
        assert forbidden not in design.feature_names


def test_standardize_uses_train_only() -> None:
    design = build_design(load_samples())
    train = design.X[:100]
    mean, std, normalized = standardize(train)
    assert mean.shape == (design.X.shape[1],)
    assert normalized.mean(axis=0) == pytest.approx(np.zeros(design.X.shape[1]), abs=1e-9)
    assert (std > 0.0).all()


def test_ridge_recovers_linear_target() -> None:
    rng = np.random.default_rng(0)
    X = rng.normal(size=(200, 4))
    true_w = np.array([1.5, -2.0, 0.0, 3.0])
    y = X @ true_w + 5.0
    model = fit_ridge(X, y, alpha=1e-9)
    assert predict_ridge(model, X) == pytest.approx(y, abs=1e-6)


def test_bpnn_trains_and_improves() -> None:
    rng = np.random.default_rng(1)
    X = rng.normal(size=(256, 5))
    y = X[:, 0] * 3.0 + X[:, 1] ** 2 * 2.0 + 10.0
    config = BPNNConfig(max_epochs=60, patience=20, seed=3, batch=32)
    trained = train_bpnn(X[:200], y[:200], X[200:], y[200:], config)
    assert trained.epochs_run >= 1
    assert len(trained.history) >= 1
    prediction = predict_bpnn(trained, X[200:])
    assert prediction.shape == (56,)
    baseline = np.full(56, y[:200].mean())
    assert np.mean((prediction - y[200:]) ** 2) < np.mean((baseline - y[200:]) ** 2)


def test_regression_metrics_on_perfect_predictions() -> None:
    y = np.array([1.0, 2.0, 3.0, 4.0])
    metrics = regression_metrics(y, y)
    assert metrics["mae"] == pytest.approx(0.0)
    assert metrics["rmse"] == pytest.approx(0.0)
    assert metrics["r2"] == pytest.approx(1.0)
    assert metrics["mape"] == pytest.approx(0.0)


def test_selection_metrics_reward_correct_ranking() -> None:
    y_true = np.array([100.0, 90.0, 80.0, 50.0, 40.0, 30.0])
    groups = ("g1", "g1", "g1", "g2", "g2", "g2")
    perfect = selection_metrics(y_true, y_true, groups)
    assert perfect["top1_acc"] == pytest.approx(1.0)
    assert perfect["regret_mean"] == pytest.approx(0.0)
    assert perfect["spearman"] == pytest.approx(1.0)
    reversed_pred = np.array([80.0, 90.0, 100.0, 30.0, 40.0, 50.0])
    bad = selection_metrics(y_true, reversed_pred, groups)
    assert bad["top1_acc"] == pytest.approx(0.0)
    assert bad["spearman"] == pytest.approx(-1.0)
    assert bad["regret_mean"] > 0.0