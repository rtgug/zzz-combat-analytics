"""E1 数据画像（F1 队伍 DPS 分布、F2 特征相关性）。"""

from __future__ import annotations

import numpy as np

from src.etl import load_samples
from src.models.data import FEATURE_NUMERIC, RES_ELEMENTS, build_design


def plot_team_distribution(samples=None, *, name: str = "F1_team_dps", perturbation: str = "p0"):
    """F1：五队单轮 DPS 的提琴图 + 箱线图（只用 p0，避免扰动把分布拉宽）。"""
    import matplotlib.pyplot as plt

    from .figures import save_figure, setup_style

    font = setup_style()
    data = samples if samples is not None else load_samples()
    teams = sorted({sample.team_id for sample in data})
    series = []
    for team in teams:
        values = [
            sample.labels.cycle_dps
            for sample in data
            if sample.team_id == team and sample.perturbation_id == perturbation
        ]
        series.append(values)
    figure, axis = plt.subplots(figsize=(8.6, 4.8))
    parts = axis.violinplot(series, showextrema=False, widths=0.8)
    for body in parts["bodies"]:
        body.set_facecolor("#00798c")
        body.set_alpha(0.35)
    axis.boxplot(series, widths=0.18, showfliers=False)
    axis.set_xticks(range(1, len(teams) + 1))
    axis.set_xticklabels(teams)
    axis.set_ylabel("单轮循环 DPS")
    axis.set_title("F1 五队单轮 DPS 分布（p0 扰动，全环境矩阵）")
    figure.tight_layout()
    caption = (
        "F1 五队单轮 DPS 分布：每个点是同一队伍在 7 档敌防 × 3 抗性 × 2 天气 × 2 队伍配置档（邦布带/不带）× 3 盘下的结果。"
        "数据来源：data/processed/samples.csv（420 底稿 × 3 盘 × 3 扰动）。"
    )
    return save_figure(figure, name, caption, font=font)


def plot_correlation(samples=None, *, name: str = "F2_feature_correlation", top: int = 12):
    """F2：数值特征相关性的下三角热力图。"""
    import matplotlib.pyplot as plt

    from .figures import save_figure, setup_style

    font = setup_style()
    data = samples if samples is not None else load_samples()
    design = build_design(data)
    names = list(FEATURE_NUMERIC) + [f"res_{element}" for element in RES_ELEMENTS]
    candidates = [index for index, name in enumerate(design.feature_names) if name in names]
    # 常量列（例如本实验恒为 0 的电/风抗性）在相关矩阵里会算出 NaN，直接剔除
    keep = [index for index in candidates if design.X[:, index].std() > 1e-12][:top]
    matrix = np.corrcoef(design.X[:, keep], rowvar=False)
    labels = [design.feature_names[index] for index in keep]

    figure, axis = plt.subplots(figsize=(7.6, 6.4))
    image = axis.imshow(np.tril(matrix), cmap="RdBu_r", vmin=-1.0, vmax=1.0)
    axis.set_xticks(range(len(labels)))
    axis.set_yticks(range(len(labels)))
    axis.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
    axis.set_yticklabels(labels, fontsize=8)
    axis.set_title("F2 特征相关性（下三角）")
    figure.colorbar(image, ax=axis, shrink=0.8, label="Pearson r")
    figure.tight_layout()
    caption = (
        "F2 特征相关性热力图：用于说明量纲差异与共线性，为标准化与特征筛选辩护。"
        "数据来源：data/processed/samples.csv，取 12 个数值特征。"
    )
    return save_figure(figure, name, caption, font=font)
