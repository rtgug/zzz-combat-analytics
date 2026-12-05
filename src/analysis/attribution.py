"""E5 机制归因：置换重要性（03 §9）。

在测试集上逐列打乱特征，看 MAE 涨多少；打乱用的是固定种子，结果可复算。
"""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel, ConfigDict

from src.models.artifacts import ModelArtifact, predict_samples
from src.models.data import apply_standardization, build_design
from src.schema import TabularSample


class FeatureImportance(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    feature: str
    delta_mae: float
    delta_mae_std: float


def permutation_importance(
    artifact: ModelArtifact,
    samples: tuple[TabularSample, ...],
    *,
    repeats: int = 5,
    seed: int = 20261205,
) -> tuple[FeatureImportance, ...]:
    """逐列打乱并记录 MAE 增量；重复 ``repeats`` 次取均值与标准差。"""
    design = build_design(samples, artifact.vocabulary)
    X = apply_standardization(design.X, artifact.mean, artifact.std)
    y_true = design.y
    from src.models.bpnn import predict_bpnn

    base = predict_bpnn(artifact.trained, X)
    base_mae = float(np.mean(np.abs(base - y_true)))
    rng = np.random.default_rng(seed)

    results: list[FeatureImportance] = []
    for column, name in enumerate(design.feature_names):
        deltas: list[float] = []
        for _ in range(repeats):
            shuffled = X.copy()
            rng.shuffle(shuffled[:, column])
            prediction = predict_bpnn(artifact.trained, shuffled)
            deltas.append(float(np.mean(np.abs(prediction - y_true))) - base_mae)
        results.append(
            FeatureImportance(
                feature=name,
                delta_mae=float(np.mean(deltas)),
                delta_mae_std=float(np.std(deltas)),
            )
        )
    return tuple(sorted(results, key=lambda item: item.delta_mae, reverse=True))


def plot_importance(importances: tuple[FeatureImportance, ...], *, top: int = 12):
    """F6：置换重要性的水平条形图。"""
    import matplotlib.pyplot as plt

    from .figures import save_figure, setup_style

    font = setup_style()
    picked = importances[:top][::-1]
    figure, axis = plt.subplots(figsize=(7.2, 0.36 * len(picked) + 1.6))
    values = [item.delta_mae for item in picked]
    errors = [item.delta_mae_std for item in picked]
    axis.barh([item.feature for item in picked], values, xerr=errors, color="#00798c", alpha=0.85)
    axis.set_xlabel("打乱该特征后的 MAE 增量（DPS）")
    axis.set_title("F6 置换重要性（Top %d，测试集）" % len(picked))
    figure.tight_layout()
    caption = (
        "F6 置换重要性：在测试集上逐列打乱特征并重算 MAE，增量越大说明该特征越关键；"
        "误差棒为 5 次重复的标准差。数据来源：outputs/metrics/e5_importance.json。"
    )
    return save_figure(figure, "F6_permutation", caption, font=font)

#: 特征分组（03 §3.2 的四组输入特征）：分组置换等价于 group-SHAP 的粗略近似
FEATURE_GROUPS: dict[str, tuple[str, ...]] = {
    "面板": (
        "atk_panel",
        "atk_pct",
        "crit_rate",
        "crit_dmg",
        "pen_ratio",
        "pen_flat",
        "hp_panel",
        "anomaly_mastery",
        "anomaly_proficiency",
        "impact",
        "energy_regen",
        "sheer_force",
    ),
    "轴": (
        "field_time_share_carry",
        "dead_time_sec",
        "buff_uptime_mean",
        "disorder_freq_per_cycle",
        "ult_count",
    ),
    "环境": (
        "enemy_def",
        "res_physical",
        "res_fire",
        "res_ice",
        "res_ether",
        "res_lumiflux",
        "daze_threshold",
        "stun_duration_sec",
    ),
    # 空元组 = 按前缀动态匹配：team_* / element_* / bangboo_* 三个 one-hot 都属于「队伍组」
    "队伍": (),
}


class GroupImportance(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    group: str
    n_features: int
    delta_mae: float
    delta_mae_std: float


def grouped_permutation_importance(
    artifact: ModelArtifact,
    samples: tuple[TabularSample, ...],
    *,
    repeats: int = 5,
    seed: int = 20261205,
) -> tuple[GroupImportance, ...]:
    """按四组特征**整组**打乱：一次性置换组内所有列，保留组内相关性。

    这是 group-SHAP 的粗略近似：比起逐列置换，它回答的是「拿掉整组信息会掉多少」，
    不会被同组内高度相关的列互相稀释。用固定种子，可复算。
    """
    from src.models.bpnn import predict_bpnn

    design = build_design(samples, artifact.vocabulary)
    X = apply_standardization(design.X, artifact.mean, artifact.std)
    y_true = design.y
    names = list(design.feature_names)
    base = predict_bpnn(artifact.trained, X)
    base_mae = float(np.mean(np.abs(base - y_true)))
    rng = np.random.default_rng(seed)

    results: list[GroupImportance] = []
    for group, columns in FEATURE_GROUPS.items():
        if group == "队伍":
            indices = [
                index
                for index, name in enumerate(names)
                if name.startswith(("team_", "element_", "bangboo_"))
            ]
        else:
            indices = [index for index, name in enumerate(names) if name in columns]
        if not indices:
            continue
        deltas: list[float] = []
        for _ in range(repeats):
            shuffled = X.copy()
            order = rng.permutation(shuffled.shape[0])
            shuffled[:, indices] = shuffled[order][:, indices]
            prediction = predict_bpnn(artifact.trained, shuffled)
            deltas.append(float(np.mean(np.abs(prediction - y_true))) - base_mae)
        results.append(
            GroupImportance(
                group=group,
                n_features=len(indices),
                delta_mae=float(np.mean(deltas)),
                delta_mae_std=float(np.std(deltas)),
            )
        )
    return tuple(sorted(results, key=lambda item: item.delta_mae, reverse=True))


def plot_group_importance(
    importances: tuple[GroupImportance, ...], *, name: str = "F7_group_permutation"
):
    """F7：四组特征的整组置换重要性（替代 SHAP beeswarm 的免依赖方案）。"""
    import matplotlib.pyplot as plt

    from .figures import save_figure, setup_style

    font = setup_style()
    picked = list(importances)[::-1]
    figure, axis = plt.subplots(figsize=(7.4, 0.7 * len(picked) + 1.8))
    values = [item.delta_mae for item in picked]
    errors = [item.delta_mae_std for item in picked]
    labels = [f"{item.group}（{item.n_features} 维）" for item in picked]
    axis.barh(labels, values, xerr=errors, color="#00798c", alpha=0.85)
    axis.set_xlabel("整组打乱后的 MAE 增量（DPS）")
    axis.set_title("F7 分组置换重要性（面板 / 队伍 / 轴 / 环境）")
    figure.tight_layout()
    caption = (
        "F7 分组置换重要性：按 03 §3.2 的四组输入特征整组打乱（组内相关性保留）；"
        "「队伍」组含 team_/element_/bangboo_ 三类 one-hot（邦布属于队伍配置档），"
        "看哪一组信息最不可替代；做法与 group-SHAP 近似，免去 shap/numba 依赖。"
        "数据来源：outputs/metrics/e5_group_importance.json。"
    )
    return save_figure(figure, name, caption, font=font)
