"""划分测试：按底稿分组、比例、确定性与防泄漏（01 §8、03 §4）。"""

from __future__ import annotations

import pytest

from src.etl import load_samples
from src.models.data import build_design, grouped_split
from src.schema import SplitSpec


def test_split_groups_are_disjoint() -> None:
    """同一底稿的 3 盘 × 3 扰动必须同组，三段之间不能有共享分组。"""
    samples = load_samples()
    design = build_design(samples)
    split = grouped_split(design.split_groups, SplitSpec(seed=20261205))

    train_groups = {design.split_groups[i] for i in split.train}
    val_groups = {design.split_groups[i] for i in split.val}
    test_groups = {design.split_groups[i] for i in split.test}
    assert not (train_groups & val_groups)
    assert not (train_groups & test_groups)
    assert not (val_groups & test_groups)


def test_split_covers_every_row_once() -> None:
    samples = load_samples()
    design = build_design(samples)
    split = grouped_split(design.split_groups, SplitSpec(seed=20261205))
    index = (*split.train, *split.val, *split.test)
    assert sorted(index) == list(range(len(samples)))


def test_split_ratios_are_close() -> None:
    samples = load_samples()
    design = build_design(samples)
    split = grouped_split(design.split_groups, SplitSpec(seed=20261205))
    total = len(samples)
    assert len(split.train) / total == pytest.approx(0.70, abs=0.02)
    assert len(split.val) / total == pytest.approx(0.15, abs=0.02)
    assert len(split.test) / total == pytest.approx(0.15, abs=0.02)


def test_split_is_deterministic_per_seed() -> None:
    samples = load_samples()
    design = build_design(samples)
    first = grouped_split(design.split_groups, SplitSpec(seed=20261205))
    second = grouped_split(design.split_groups, SplitSpec(seed=20261205))
    assert first == second
    other = grouped_split(design.split_groups, SplitSpec(seed=7))
    assert other.test != first.test