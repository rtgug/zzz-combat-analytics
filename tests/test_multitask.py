"""M2 多头与 E3 消融的单元测试（03 §5、§8）。"""

from __future__ import annotations

import numpy as np
import pytest

from src.analysis.ablation import _targets
from src.etl import load_samples
from src.models.multitask import MultiTaskConfig, predict_multitask, train_multitask


def test_targets_shapes_and_mask() -> None:
    samples = load_samples()
    targets, mask = _targets(samples)
    assert targets.shape == (len(samples), 3)
    assert mask.dtype == bool and mask.sum() > 0 and mask.sum() < len(samples)
    # 未触发失衡的行 target 填 0，mask 为 False
    assert np.all(targets[~mask, 1] == 0.0)


def test_multitask_trains_three_heads() -> None:
    rng = np.random.default_rng(0)
    X = rng.normal(size=(180, 5))
    dps = X[:, 0] * 10.0 + 100.0
    stun = X[:, 1] * 2.0 + 8.0
    share = np.clip(0.5 + 0.05 * X[:, 2], 0.1, 0.9)
    targets = np.stack([dps, stun, share], axis=1)
    mask = rng.random(180) > 0.2
    targets[~mask, 1] = 0.0
    config = MultiTaskConfig(max_epochs=40, patience=15, seed=2, batch=32)
    trained = train_multitask(
        X[:140], targets[:140], mask[:140], X[140:], targets[140:], mask[140:], config
    )
    assert trained.epochs_run >= 1
    assert len(trained.stats) == 3
    assert 0.0 < trained.stun_rate <= 1.0
    pred_dps, pred_stun, pred_share = predict_multitask(trained, X[140:])
    assert pred_dps.shape == pred_stun.shape == pred_share.shape == (40,)
    assert np.mean(np.abs(pred_dps - dps[140:])) < np.std(dps[140:])


def test_multitask_masks_all_missing_stun() -> None:
    """失衡头全缺时不能除零；训练仍应跑通。"""
    rng = np.random.default_rng(1)
    X = rng.normal(size=(80, 4))
    targets = np.stack([X[:, 0] * 5.0 + 50.0, np.zeros(80), np.full(80, 0.5)], axis=1)
    mask = np.zeros(80, dtype=bool)
    config = MultiTaskConfig(max_epochs=5, patience=3, seed=0, batch=16)
    trained = train_multitask(
        X[:60], targets[:60], mask[:60], X[60:], targets[60:], mask[60:], config
    )
    assert trained.stun_rate == pytest.approx(0.0)
    _dps, _stun, share = predict_multitask(trained, X[60:])
    assert np.all(np.isfinite(share))