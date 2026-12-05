"""`python -m src.analysis`：E6 反超点扫描（03 §8），落 JSON 与 F8。

固定环境：中立抗性、无天气、**每队专属邦布**（02 §9.1）、p0 扰动；敌防 600→3000，步长 100。
"""

from __future__ import annotations

import json
from pathlib import Path

from src.etl import load_environment_grid, load_perturbations, load_samples, load_team_recipes
from src.models.artifacts import load_artifact
from src.schema import StageEnv

from .ablation import plot_predictions, plot_training_curves, run_ablation
from .attribution import (
    grouped_permutation_importance,
    permutation_importance,
    plot_group_importance,
    plot_importance,
)
from .compare import plot_comparison, run_comparison
from .crossover import plot_scan, scan_team
from .environment import plot_residual_facets, run_environment
from .selection import plot_confusion, run_selection
from .marginal import LEVELS, run_marginal, plot_marginal
from .montecarlo import plot_montecarlo, run_montecarlo
from .substats import plot_allocation, scan_allocations, summarize_allocations
from .profile import plot_correlation, plot_team_distribution
from .sensitivity import plot_sensitivity, run_sensitivity, summarize
from .figures import OUTPUT_DIR
from .figures_extra import run_all as run_extra_figures

#: E6 的扫描区间（03 §8：敌防 600→3000，步长 100）
SCAN_DEFS: tuple[float, ...] = tuple(float(level) for level in range(600, 3001, 100))


def main() -> int:
    artifact = load_artifact(OUTPUT_DIR / "models" / "m1_bpnn.pt")
    metrics_dir = OUTPUT_DIR / "metrics"
    metrics_dir.mkdir(parents=True, exist_ok=True)

    # --- 补充图（F16、F17、F19）：流水线示意、环境主效应、划分检查 ---
    run_extra_figures()
    print("补图 -> F16_pipeline, F17_environment_heatmap, F19_split_distribution, F18, F20")

    # --- E1 数据画像（F1、F2） ---
    plot_team_distribution()
    plot_correlation()
    print("E1 -> F1_team_dps, F2_feature_correlation")

    # --- E2 / E4 模型对照（F10） ---
    comparison = run_comparison()
    (metrics_dir / "e2e4_comparison.json").write_text(
        json.dumps([item.model_dump() for item in comparison], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    for item in comparison:
        print(
            f"  {item.name:18s} R2={item.r2_mean:.4f}±{item.r2_std:.4f} "
            f"MAE={item.mae_mean:8.1f} top1={item.top1_mean:.3f}"
        )
    plot_comparison(comparison)
    print("E2/E4 -> F10_model_comparison")

    # --- E3 多头消融（F3、F4） ---
    ablation = run_ablation()
    (metrics_dir / "e3_ablation.json").write_text(
        json.dumps(
            {
                "m1": [item.model_dump() for item in ablation.m1],
                "m2": [item.model_dump() for item in ablation.m2],
                "curves": {
                    "m1_train": list(ablation.m1_curve[0]),
                    "m1_val": list(ablation.m1_curve[1]),
                    "m2_train": list(ablation.m2_curve[0]),
                    "m2_val": list(ablation.m2_curve[1]),
                },
                "predictions": {
                    "y_true": [round(float(value), 4) for value in ablation.y_true],
                    "y_m1": [round(float(value), 4) for value in ablation.y_m1],
                    "y_m2": [round(float(value), 4) for value in ablation.y_m2],
                    "y_share": [round(float(value), 6) for value in ablation.y_share],
                    "y_share_m2": [round(float(value), 6) for value in ablation.y_share_m2],
                },
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    plot_training_curves(ablation)
    plot_predictions(ablation)
    for item in (ablation.m1[0], ablation.m2[0]):
        print(
            f"  {item.model} R2={item.r2:.4f} MAE={item.mae:7.1f} top1={item.top1_acc:.3f}"
        )
    print("E3 -> F3_training_curves, F4_pred_vs_true")

    # --- E11 蒙特卡洛（F12） ---
    montecarlo = run_montecarlo(n=500)
    (metrics_dir / "e11_montecarlo.json").write_text(
        json.dumps(
            [item.model_dump() for item in montecarlo.stats],
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    plot_montecarlo(montecarlo)
    print("E11 -> F12_montecarlo")
    for item in montecarlo.stats:
        if item.disc5_choice == "elem":
            print(
                f"  {item.team_id:12s} P50={item.p50:8.0f} P10={item.p10:8.0f} "
                f"CV={item.cv:.4f} 下行={item.downside:6.0f}"
            )

    # --- E10 词条寻优（F13） ---
    allocation_summary = {}
    recipes = {item.team.team_id: item for item in load_team_recipes()}
    for team_id in ("t_miyabi", "t_ye"):
        results = scan_allocations(recipe=recipes[team_id], artifact=artifact)
        allocation_summary[team_id] = {
            "summary": summarize_allocations(results),
            "results": [item.model_dump() for item in results],
        }
        plot_allocation(results, team_id=team_id, name=f"F13_substats_{team_id}")
    (metrics_dir / "e10_substats.json").write_text(
        json.dumps(allocation_summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print("E10 -> F13_substats")
    for team_id, payload in allocation_summary.items():
        summary = payload["summary"]
        print(
            f"  {team_id:12s} 仿真最优 {summary['best_true']} "
            f"代理最优 {summary['best_model']} "
            f"regret={summary['regret_vs_best'] * 100:.1f}% "
            f"top10%={summary['top10pct_hit']}"
        )

    # --- E7 选盘决策（F9） ---
    selection = run_selection(artifact)
    (metrics_dir / "e7_selection.json").write_text(
        selection.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    plot_confusion(selection)
    print(
        f"E7 -> F9_selection | top1={selection.top1_acc:.3f} "
        f"regret={selection.regret_mean * 100:.2f}% tie={selection.tie_rate:.3f}"
    )

    # --- E8 环境敏感性（F5） ---
    environment = run_environment()
    (metrics_dir / "e8_environment.json").write_text(
        environment.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    plot_residual_facets(artifact)
    print("E8 -> F5_residuals")
    for item in environment.perturbation + environment.weather + environment.buildup:
        print(
            f"  {item.label:16s} mean={item.mean_dps:8.0f} "
            f"elem={item.elem_share:.3f} pen={item.pen_share:.3f}"
        )
    for gain in environment.bangboo_by_team:
        print(
            f"  邦布 {gain.team_id:12s} {gain.bangboo_id:14s} "
            f"{gain.dps_without:8.0f} → {gain.dps_with:8.0f}（{gain.gain_pct * 100:+.2f}%）"
        )

    # --- E9 边际收益（F11） ---
    curves = run_marginal()
    (metrics_dir / "e9_marginal.json").write_text(
        json.dumps(
            {"levels": list(marginal_levels()), "curves": {k: list(v) for k, v in curves.items()}},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    plot_marginal(curves, team_id="t_miyabi", enemy_def=952.8)
    print("E9 -> F11_marginal")
    grid = load_environment_grid()
    p0 = next(item for item in load_perturbations() if item.perturbation_id == "p0")
    neutral = next(item for item in grid.res_profiles if item.profile_id == "neutral")
    weather = next(item for item in grid.weathers if item.weather_id == "none")
    stage = StageEnv(weather=weather)

    scans = tuple(
        scan_team(
            recipe=recipe,
            artifact=artifact,
            defs=SCAN_DEFS,
            stage=stage,
            perturbation=p0,
            res=dict(neutral.res),
        )
        for recipe in load_team_recipes()
    )

    payload = {
        "defs": list(SCAN_DEFS),
        "environment": {
            "res_profile": "neutral",
            "weather": "none",
            "team_config": "dedicated（每队专属邦布）",
        },
        "teams": [
            {
                "team_id": scan.team_id,
                "true_crossover_def": scan.true_crossover_def,
                "predicted_crossover_def": scan.predicted_crossover_def,
                "delta_crossover": scan.delta_crossover,
                "best_agreement": _best_agreement(scan),
                "points": [point.model_dump(mode="json") for point in scan.points],
            }
            for scan in scans
        ],
    }
    (metrics_dir / "e6_crossover.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    png, _pdf = plot_scan(scans)

    # --- E13 参数敏感性（F15） ---
    sensitivity = run_sensitivity()
    (metrics_dir / "e13_sensitivity.json").write_text(
        json.dumps(
            {
                "results": [item.model_dump() for item in sensitivity],
                "summary": list(summarize(sensitivity)),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    plot_sensitivity(sensitivity)
    print("E13 -> F15_sensitivity")
    for item in summarize(sensitivity):
        print(
            f"  {item['param']:22s} dDPS={item['max_abs_delta_dps'] * 100:6.2f}% "
            f"flip={item['max_flip_rate'] * 100:5.1f}% "
            f"dCross={item['max_abs_delta_crossover']:7.1f} "
            f"exercised={item['exercised']} flagged={item['flagged']}"
        )

    samples = load_samples()
    splits = json.loads((OUTPUT_DIR / "splits.json").read_text(encoding="utf-8"))
    test_ids = set(splits["test_sample_ids"])
    test_samples = tuple(sample for sample in samples if sample.sample_id in test_ids)
    importances = permutation_importance(artifact, test_samples)
    payload_importance = json.dumps(
        [item.model_dump() for item in importances], ensure_ascii=False, indent=2
    )
    (metrics_dir / "e5_importance.json").write_text(
        payload_importance + "\n", encoding="utf-8"
    )
    png_importance, _ = plot_importance(importances)

    grouped = grouped_permutation_importance(artifact, test_samples)
    (metrics_dir / "e5_group_importance.json").write_text(
        json.dumps([item.model_dump() for item in grouped], ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    png_group, _ = plot_group_importance(grouped)
    print("E5 -> F7_group_permutation")
    for item in grouped:
        print(f"  {item.group:4s} {item.n_features:2d} 维  ΔMAE={item.delta_mae:7.0f}")

    for scan in scans:
        true_cross = scan.true_crossover_def
        text = "未反超" if true_cross is None else f"{true_cross:.0f}"
        predicted = scan.predicted_crossover_def
        predicted_text = "未反超" if predicted is None else f"{predicted:.0f}"
        print(f"{scan.team_id:12s} 真值反超点={text:>6s} 预测={predicted_text:>6s} "
              f"一致率={_best_agreement(scan):.3f}")
    print(f"figure -> {png}")
    print(f"figure -> {png_importance}")
    top = ", ".join(f"{item.feature}({item.delta_mae:.0f})" for item in importances[:5])
    print("top features:", top)
    return 0


def marginal_levels() -> tuple[float, ...]:
    return LEVELS


def _best_agreement(scan) -> float:
    """预测选中的盘与真值最优盘一致的敌防档位比例。"""
    levels = sorted({point.enemy_def for point in scan.points})
    hits = 0
    for level in levels:
        rows = [point for point in scan.points if point.enemy_def == level]
        true_best = max(rows, key=lambda item: item.true_dps).disc5_choice
        predicted_best = max(rows, key=lambda item: item.predicted_dps).disc5_choice
        hits += int(true_best is predicted_best)
    return hits / len(levels)


if __name__ == "__main__":
    raise SystemExit(main())