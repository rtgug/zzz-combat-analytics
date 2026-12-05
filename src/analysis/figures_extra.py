"""补充图表（报告用）：流水线示意、环境矩阵、划分分布、三盘胜出结构、残差对比。

这五张图不改变任何结论，只是把「数据怎么来的」「环境主效应」「划分是否合理」
「反超在什么条件下发生」「模型误差长什么样」用图讲清楚，供报告第 3、4 部分引用。
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from src.etl import load_samples
from src.models.artifacts import load_artifact, predict_samples
from src.models.data import build_design, grouped_split, standardize, apply_standardization
from src.models.linear import fit_ridge, predict_ridge
from src.schema import SplitSpec

from .figures import OUTPUT_DIR, save_figure, setup_style

SPLITS = OUTPUT_DIR / "splits.json"


def _p0(samples):
    return tuple(item for item in samples if item.perturbation_id == "p0")


def plot_pipeline(*, name: str = "F16_pipeline"):
    """F16：数据与模型流水线示意（无数据依赖，用来交代方法链路）。"""
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

    font = setup_style()
    rows = [
        ["静态参数\ndata/params\n14 人面板 + 8 异常条 + 5 邦布", "场景网格\ndata/scenarios\n10 配置 × 7×3×2 = 420 底稿",
         "排轴\ndata/rotations\n5 队 × 12 动作", "乘区引擎\nsrc/engine\nZ1–Z9 纯函数",
         "时间轴仿真\nsrc/sim\n失衡 / 异常 / 紊乱"],
        ["样本表\n3 780 行 × 53 列", "特征矩阵\n41 维（21 数值 + 16 one-hot + 4 分组）",
         "模型\nM0 Ridge / M1 BPNN / M2 多头", "实验\nE1–E11、E13\nF1–F20 图表", "报告\n24 页 .docx"],
    ]
    figure, axis = plt.subplots(figsize=(12.6, 5.0))
    axis.set_xlim(0, 10)
    axis.set_ylim(0, 4.2)
    axis.axis("off")
    positions = [(index * 2.0 + 0.15, 2.5) for index in range(5)]
    positions += [(index * 2.0 + 0.15, 0.7) for index in range(5)]
    flat = [text for row in rows for text in row]
    colors = ["#00798c"] * 5 + ["#d1495b"] * 5
    for (x, y), text, color in zip(positions, flat, colors):
        box = FancyBboxPatch(
            (x, y), 1.7, 1.1, boxstyle="round,pad=0.04,rounding_size=0.12",
            linewidth=1.2, edgecolor=color, facecolor=color + "22",
        )
        axis.add_patch(box)
        axis.text(x + 0.85, y + 0.55, text, ha="center", va="center", fontsize=7.6, wrap=True)
    for index in range(4):
        axis.add_patch(FancyArrowPatch(
            (positions[index][0] + 1.72, positions[index][1] + 0.55),
            (positions[index + 1][0] - 0.02, positions[index + 1][1] + 0.55),
            arrowstyle="-|>", mutation_scale=12, color="#333333", linewidth=1.0,
        ))
    for index in range(4):
        axis.add_patch(FancyArrowPatch(
            (positions[5 + index][0] + 1.72, positions[5 + index][1] + 0.55),
            (positions[6 + index][0] - 0.02, positions[6 + index][1] + 0.55),
            arrowstyle="-|>", mutation_scale=12, color="#333333", linewidth=1.0,
        ))
    # 上下两行之间用「下折 → 左回 → 下折」的折线连接，避免斜线穿过方框
    start_x = positions[4][0] + 0.85
    end_x = positions[5][0] + 0.85
    mid_y = 2.15
    axis.plot([start_x, start_x], [positions[4][1] - 0.02, mid_y], color="#333333", linewidth=1.1)
    axis.plot([start_x, end_x], [mid_y, mid_y], color="#333333", linewidth=1.1)
    axis.add_patch(FancyArrowPatch(
        (end_x, mid_y),
        (end_x, positions[5][1] + 1.14),
        arrowstyle="-|>", mutation_scale=14, color="#333333", linewidth=1.2,
    ))
    axis.set_title("F16 数据与模型流水线（蓝：数据与仿真；红：建模与产出）")
    figure.tight_layout()
    caption_text = (
        "F16 流水线示意：静态参数与场景网格经乘区引擎与时间轴仿真生成样本表，"
        "再进特征矩阵与模型，最后汇成实验图表与报告。图中路径均为仓库内相对路径。"
    )
    return save_figure(figure, name, caption_text, font=font)


def plot_environment_heatmap(*, name: str = "F17_environment_heatmap"):
    """F17：队伍 × 敌防档 的均值 DPS 热力图（p0、全抗性/天气/邦布聚合）。"""
    import matplotlib.pyplot as plt

    font = setup_style()
    samples = _p0(load_samples())
    teams = sorted({item.team_id for item in samples})
    levels = sorted({item.features.enemy_def for item in samples})
    grid = np.zeros((len(teams), len(levels)))
    for row, team in enumerate(teams):
        for column, level in enumerate(levels):
            values = [
                item.labels.cycle_dps
                for item in samples
                if item.team_id == team and item.features.enemy_def == level
            ]
            grid[row, column] = float(np.mean(values))
    figure, axis = plt.subplots(figsize=(9.0, 4.0))
    image = axis.imshow(grid, aspect="auto", cmap="viridis")
    axis.set_xticks(range(len(levels)))
    axis.set_xticklabels([f"{level:.0f}" for level in levels])
    axis.set_yticks(range(len(teams)))
    axis.set_yticklabels(teams)
    axis.set_xlabel("敌方防御")
    axis.set_ylabel("队伍")
    for row in range(len(teams)):
        for column in range(len(levels)):
            axis.text(
                column, row, f"{grid[row, column] / 1000:.1f}k",
                ha="center", va="center", fontsize=7,
                color="#ffffff" if grid[row, column] < grid.max() * 0.75 else "#111111",
            )
    axis.set_title("F17 队伍 × 敌防的均值 DPS（p0，单位千）")
    figure.colorbar(image, ax=axis, label="DPS")
    figure.tight_layout()
    caption_text = (
        "F17 环境主效应：同一队伍内，敌防从 600 到 3000 使 DPS 下降约 60%，"
        "而队伍间的量级差更大——这说明环境变量必须进特征，且按底稿分组划分不能按行随机切。"
    )
    return save_figure(figure, name, caption_text, font=font)


def plot_split_distribution(*, name: str = "F19_split_distribution"):
    """F19：训练/验证/测试三段的 DPS 分布，验证分组划分没有把分布切歪。"""
    import matplotlib.pyplot as plt

    font = setup_style()
    samples = load_samples()
    design = build_design(samples)
    # splits.json 只落 test 的 id；三段用同一种子重算，保证与训练时逐位一致
    seed = json.loads(SPLITS.read_text(encoding="utf-8"))["seed"]
    split = grouped_split(design.split_groups, SplitSpec(seed=seed))
    buckets = {
        "训练集": {samples[index].sample_id for index in split.train},
        "验证集": {samples[index].sample_id for index in split.val},
        "测试集": {samples[index].sample_id for index in split.test},
    }
    figure, axis = plt.subplots(figsize=(7.2, 4.2))
    series = []
    labels = []
    for label, ids in buckets.items():
        values = [item.labels.cycle_dps for item in samples if item.sample_id in ids]
        series.append(values)
        labels.append(f"{label}\n(n={len(values)})")
    parts = axis.violinplot(series, showextrema=False, widths=0.8)
    for body in parts["bodies"]:
        body.set_facecolor("#00798c")
        body.set_alpha(0.35)
    axis.boxplot(series, widths=0.16, showfliers=False)
    axis.set_xticks(range(1, len(labels) + 1))
    axis.set_xticklabels(labels)
    axis.set_ylabel("单轮循环 DPS")
    axis.set_title("F19 三段划分的 DPS 分布（按底稿分组，70/15/15）")
    figure.tight_layout()
    caption_text = (
        "F19 划分检查：三段的分位数与中位数基本重合，说明「按底稿分组 + 固定种子」没有把分布切歪；"
        "若三段明显错位，应先怀疑泄漏或分组键写错。数据来源：outputs/splits.json。"
    )
    return save_figure(figure, name, caption_text, font=font)

def _bucket(level: float) -> str:
    if level <= 953.0:
        return "低防（≤953）"
    if level < 2000.0:
        return "中防（1200–1588）"
    return "高防（≥2000）"


def plot_best_disc_share(*, name: str = "F18_best_disc_share"):
    """F18：按敌防档 × 扰动档统计「哪张盘最优」的占比（堆叠柱）。"""
    import matplotlib.pyplot as plt

    font = setup_style()
    samples = load_samples()
    groups: dict[str, list] = {}
    for item in samples:
        groups.setdefault(item.group_key, []).append(item)

    buckets = ["低防（≤953）", "中防（1200–1588）", "高防（≥2000）"]
    perturbations = ["p0", "p1", "p2"]
    discs = ["elem", "pen", "atk_pct"]
    counts = {(bucket, pert, disc): 0 for bucket in buckets for pert in perturbations for disc in discs}
    for rows in groups.values():
        perturbation = rows[0].perturbation_id
        bucket = _bucket(rows[0].features.enemy_def)
        best = max(rows, key=lambda item: item.labels.cycle_dps)
        counts[(bucket, perturbation, best.disc5_choice.value)] += 1

    figure, axis = plt.subplots(figsize=(9.6, 4.4))
    positions = []
    labels = []
    group_centers = []
    index = 0
    for bucket in buckets:
        group_centers.append(index + 1)
        for perturbation in perturbations:
            positions.append(index)
            labels.append(perturbation)
            index += 1
        index += 1
    colors = {"elem": "#d1495b", "pen": "#00798c", "atk_pct": "#edae49"}
    names = {"elem": "属伤盘", "pen": "穿透盘", "atk_pct": "攻击盘"}
    bottom = np.zeros(len(positions))
    for disc in discs:
        values = []
        for bucket in buckets:
            for perturbation in perturbations:
                total = sum(counts[(bucket, perturbation, item)] for item in discs)
                values.append(100.0 * counts[(bucket, perturbation, disc)] / total if total else 0.0)
        axis.bar(positions, values, bottom=bottom, color=colors[disc], label=names[disc], width=0.75)
        bottom += np.array(values)
    axis.set_xticks(positions)
    axis.set_xticklabels(labels, fontsize=9)
    axis.set_ylabel("最优盘占比（%）")
    axis.set_ylim(0, 110)
    for center, bucket in zip(group_centers, buckets):
        axis.text(center, 104, bucket, ha="center", va="bottom", fontsize=9)
    axis.set_title("F18 三盘胜出结构：敌防档 × 扰动档", pad=24)
    axis.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.18))
    figure.tight_layout()
    caption_text = (
        "F18 胜出结构：低防时属伤盘占优，敌防升高后穿透盘份额上升，且扰动越重（覆盖面越小）属伤盘越占优；"
        "攻击盘在所有档位都不是最优——与 E9「攻击% 边际最低」和 E10 的穷举结果互相印证。"
    )
    return save_figure(figure, name, caption_text, font=font)


def plot_residuals(*, name: str = "F20_residuals"):
    """F20：M0 与 M1 的测试集相对误差分布（同一划分、同一标准化）。"""
    import matplotlib.pyplot as plt

    font = setup_style()
    samples = load_samples()
    design = build_design(samples)
    split = grouped_split(design.split_groups, SplitSpec(seed=20261205))
    mean, std, _ = standardize(design.X[list(split.train)])
    X_train = apply_standardization(design.X[list(split.train)], mean, std)
    X_test = apply_standardization(design.X[list(split.test)], mean, std)
    y_train = design.y[list(split.train)]
    y_test = design.y[list(split.test)]

    ridge = fit_ridge(X_train, y_train)
    prediction_m0 = predict_ridge(ridge, X_test)
    artifact = load_artifact(OUTPUT_DIR / "models" / "m1_bpnn.pt")
    test_samples = tuple(samples[index] for index in split.test)
    prediction_m1 = predict_samples(artifact, test_samples)

    figure, axis = plt.subplots(figsize=(7.6, 4.2))
    for prediction, label, color in (
        (prediction_m0, "M0 Ridge", "#edae49"),
        (prediction_m1, "M1 BPNN", "#00798c"),
    ):
        relative = (prediction - y_test) / y_test * 100.0
        axis.hist(relative, bins=60, range=(-40, 40), alpha=0.55, label=f"{label}（MAE {np.mean(np.abs(relative)):.2f}%）", color=color)
    axis.set_yscale("log")
    axis.set_xlabel("相对误差（%，预测 − 真值）")
    axis.set_ylabel("样本数（对数）")
    axis.set_title("F20 测试集相对误差分布")
    axis.legend()
    figure.tight_layout()
    caption_text = (
        "F20 误差形态：M0 的误差尾部一直延伸到 ±30%，M1 集中在 ±2% 内——说明差距不在均值而在尾部；"
        "这也解释了为什么 M0 的 R² 还不算差、选盘 top-1 却只有 0.41。"
    )
    return save_figure(figure, name, caption_text, font=font)


def run_all() -> tuple[Path, ...]:
    """生成全部补充图，返回文件路径（供 CLI 与报告复用）。"""
    outputs = [
        plot_pipeline(),
        plot_environment_heatmap(),
        plot_split_distribution(),
        plot_best_disc_share(),
        plot_residuals(),
    ]
    return tuple(png for png, _pdf in outputs)