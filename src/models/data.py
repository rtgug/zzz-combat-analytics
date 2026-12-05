"""特征矩阵与分组划分（03 §3.3、§4）。

两套分组键必须分清：

- **划分**按 `base_recipe_id`：同一底稿的 3 种盘 × 3 个扰动必须同组，否则测试集泄漏；
- **选盘评估**按 `base_recipe_id|perturbation_id`：同一扰动档位内的 3 种盘互相竞争。
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.schema import DatasetSplit, SplitSpec, TabularSample

#: 数值特征白名单（01 §6；标签类量一律不进）
FEATURE_NUMERIC: tuple[str, ...] = (
    "atk_panel",
    "atk_pct",
    "crit_rate",
    "crit_dmg",
    "pen_ratio",
    "pen_flat",
    "dmg_bonus",
    "hp_panel",
    "anomaly_mastery",
    "anomaly_proficiency",
    "impact",
    "energy_regen",
    "sheer_force",
    "field_time_share_carry",
    "dead_time_sec",
    "buff_uptime_mean",
    "disorder_freq_per_cycle",
    "ult_count",
    "enemy_def",
    "daze_threshold",
    "stun_duration_sec",
)

#: 本实验覆盖的属性：新增的克拉蕾/丽娜（电）与洛克茜（风）让七种属性全部进矩阵
RES_ELEMENTS: tuple[str, ...] = (
    "physical",
    "fire",
    "ice",
    "electric",
    "ether",
    "wind",
    "lumiflux",
)

#: 量纲差异大的两个特征取 log1p（03 §3.2）
LOG1P_FEATURES: tuple[str, ...] = ("atk_panel", "enemy_def")


@dataclass(frozen=True)
class Vocabulary:
    """类别特征词表。必须由训练集定死，预测时复用，否则 one-hot 列会错位。

    `bangboos` 是队伍配置档的邦布（02 §9.1）：邦布的连携/积蓄/能量三个通道不进面板特征，
    只靠这几列 one-hot 才能把「同一面板、不同邦布」的两条样本分开。
    """

    teams: tuple[str, ...]
    elements: tuple[str, ...]
    bangboos: tuple[str, ...]


@dataclass(frozen=True)
class Design:
    """可直接喂给模型的矩阵。只在本层内部流转，不跨越契约边界。"""

    X: np.ndarray
    y: np.ndarray
    feature_names: tuple[str, ...]
    split_groups: tuple[str, ...]
    selection_groups: tuple[str, ...]
    sample_ids: tuple[str, ...]
    vocabulary: Vocabulary


def feature_vocabulary(samples: tuple[TabularSample, ...]) -> Vocabulary:
    return Vocabulary(
        teams=tuple(sorted({sample.team_id for sample in samples})),
        elements=tuple(sorted({sample.features.effective_element.value for sample in samples})),
        bangboos=tuple(sorted({sample.features.bangboo_id for sample in samples})),
    )


def build_design(
    samples: tuple[TabularSample, ...],
    vocabulary: Vocabulary | None = None,
) -> Design:
    """把样本行摊成 float64 矩阵；类别变量 one-hot，比率保持原值。"""
    vocab = vocabulary if vocabulary is not None else feature_vocabulary(samples)
    teams = vocab.teams
    elements = vocab.elements
    bangboos = vocab.bangboos
    names = [
        *FEATURE_NUMERIC,
        *(f"res_{element}" for element in RES_ELEMENTS),
        *(f"team_{team}" for team in teams),
        *(f"element_{element}" for element in elements),
        *(f"bangboo_{bangboo or 'none'}" for bangboo in bangboos),
    ]
    rows: list[list[float]] = []
    targets: list[float] = []
    for sample in samples:
        features = sample.features
        row: list[float] = []
        for name in FEATURE_NUMERIC:
            value = float(getattr(features, name))
            row.append(float(np.log1p(value)) if name in LOG1P_FEATURES else value)
        res_by_value = {item.value: value for item, value in features.res.items()}
        for element_name in RES_ELEMENTS:
            row.append(float(res_by_value.get(element_name, 0.0)))
        row.extend(1.0 if sample.team_id == team else 0.0 for team in teams)
        row.extend(
            1.0 if sample.features.effective_element.value == element else 0.0
            for element in elements
        )
        row.extend(
            1.0 if sample.features.bangboo_id == bangboo else 0.0 for bangboo in bangboos
        )
        rows.append(row)
        targets.append(float(sample.labels.cycle_dps))
    return Design(
        X=np.asarray(rows, dtype=np.float64),
        y=np.asarray(targets, dtype=np.float64),
        feature_names=tuple(names),
        split_groups=tuple(sample.base_recipe_id for sample in samples),
        selection_groups=tuple(sample.group_key for sample in samples),
        sample_ids=tuple(sample.sample_id for sample in samples),
        vocabulary=vocab,
    )


def grouped_split(groups: tuple[str, ...], spec: SplitSpec) -> DatasetSplit:
    """按分组键打乱后切 70/15/15；同一组的所有行必然落在同一段。"""
    unique = sorted(set(groups))
    if len(unique) < 3:
        raise ValueError(f"分组数太少（{len(unique)}），无法切出 70/15/15")
    rng = np.random.default_rng(spec.seed)
    order = rng.permutation(len(unique))
    shuffled = [unique[index] for index in order]
    total = len(shuffled)
    train_end = max(1, int(round(total * spec.train)))
    val_end = min(total - 1, train_end + max(1, int(round(total * spec.val))))
    assignment = {
        group: "train" for group in shuffled[:train_end]
    } | {
        group: "val" for group in shuffled[train_end:val_end]
    } | {
        group: "test" for group in shuffled[val_end:]
    }
    parts: dict[str, list[int]] = {"train": [], "val": [], "test": []}
    for index, group in enumerate(groups):
        parts[assignment[group]].append(index)
    return DatasetSplit(
        group_key="base_recipe_id",
        seed=spec.seed,
        train=tuple(parts["train"]),
        val=tuple(parts["val"]),
        test=tuple(parts["test"]),
    )


def standardize(
    X_train: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """只用训练折拟合均值/方差，再分别作用到三段（禁止全量拟合）。"""
    mean = X_train.mean(axis=0)
    std = X_train.std(axis=0)
    std[std < 1e-12] = 1.0
    return mean, std, (X_train - mean) / std


def apply_standardization(X: np.ndarray, mean: np.ndarray, std: np.ndarray) -> np.ndarray:
    return (X - mean) / std