"""C6 · CLI 选盘工具：用训练好的 M1 给一支队伍在给定敌防下推荐 5 号盘。

用法（在仓库根目录）：

    python -m src.analysis.recommend --team t_miyabi --def 1200
    python -m src.analysis.recommend --team t_evelyn --def 1588 --perturbation p1 --weather shiyu_33_3
    python -m src.analysis.recommend --list-teams

它只做三件事：按队伍配置档装配**同一个底稿**的三种 5 号盘 → 用 `outputs/models/m1_bpnn.pt` 预测 DPS →
按 03 §10 的决策阈值（预测差距 < 1% 判等价）给出推荐。真值（仿真）只作参考列，方便核对模型偏差。

产物只在终端，不写文件：它是「落地演示」，不是新一轮实验。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from src.etl import load_environment_grid, load_perturbations, load_team_recipes
from src.models.artifacts import ModelArtifact, load_artifact, predict_samples
from src.schema import EnemyEnv, SlotMain, StageEnv, TeamRecipe
from src.sim import BaseRecipe, build_sample_rows, to_tabular

OUTPUT_DIR = Path("outputs")
ARTIFACT_PATH = OUTPUT_DIR / "models" / "m1_bpnn.pt"

#: 03 §10 的决策阈值：预测差距小于 1% 判为「等价」，不计入错误
TIE_THRESHOLD = 0.01

DISPLAY: dict[SlotMain, str] = {
    SlotMain.ELEM: "属伤盘",
    SlotMain.PEN: "穿透盘",
    SlotMain.ATK_PCT: "攻击盘",
}


class DiscOption(BaseModel):
    """一种 5 号盘的预测结果。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    disc5: SlotMain
    predicted_dps: float
    simulated_dps: float
    #: （最优预测 − 本盘预测）/ 最优预测
    gap_vs_best: float


class Recommendation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    team_id: str
    bangboo_id: str
    enemy_def: float
    res_profile: str
    weather_id: str
    perturbation_id: str
    options: tuple[DiscOption, ...]
    recommended: SlotMain
    #: 与推荐盘预测差距 < 1% 的盘（含推荐盘自己），按预测从高到低
    tied: tuple[SlotMain, ...]

    @property
    def is_tie(self) -> bool:
        return len(self.tied) > 1


def summarise_options(
    rows: tuple[tuple[SlotMain, float, float], ...],
) -> tuple[tuple[DiscOption, ...], SlotMain, tuple[SlotMain, ...]]:
    """`(disc, 预测, 仿真)` → 排好序的选项、推荐盘、等价盘集合。

    纯函数：不读文件、不碰模型，便于单测（03 §10 的 1% 阈值就在这里实现）。
    """
    if not rows:
        raise ValueError("没有任何 5 号盘选项，无法推荐")
    best = max(prediction for _disc, prediction, _truth in rows)
    if best <= 0.0:
        raise ValueError("预测 DPS 非正，检查模型产物")
    ordered = sorted(rows, key=lambda item: item[1], reverse=True)
    options = tuple(
        DiscOption(
            disc5=disc,
            predicted_dps=float(prediction),
            simulated_dps=float(truth),
            gap_vs_best=(best - float(prediction)) / best,
        )
        for disc, prediction, truth in ordered
    )
    tied = tuple(option.disc5 for option in options if option.gap_vs_best < TIE_THRESHOLD)
    return options, options[0].disc5, tied


def _pick_recipe(team_id: str) -> TeamRecipe:
    recipes = {recipe.team.team_id: recipe for recipe in load_team_recipes()}
    if team_id not in recipes:
        raise KeyError(f"未知队伍 {team_id!r}；可选：{sorted(recipes)}")
    return recipes[team_id]


def recommend(
    team_id: str,
    enemy_def: float,
    *,
    res_profile: str = "neutral",
    weather_id: str = "none",
    perturbation_id: str = "p0",
    artifact: ModelArtifact | None = None,
    artifact_path: Path | str = ARTIFACT_PATH,
) -> Recommendation:
    """对一支队伍的一个环境格子给出三盘预测与推荐。"""
    recipe = _pick_recipe(team_id)
    grid = load_environment_grid()
    profiles = {profile.profile_id: profile for profile in grid.res_profiles}
    if res_profile not in profiles:
        raise KeyError(f"未知抗性剖面 {res_profile!r}；可选：{sorted(profiles)}")
    weathers = {weather.weather_id: weather for weather in grid.weathers}
    if weather_id not in weathers:
        raise KeyError(f"未知天气 {weather_id!r}；可选：{sorted(weathers)}")
    perturbations = {item.perturbation_id: item for item in load_perturbations()}
    if perturbation_id not in perturbations:
        raise KeyError(f"未知扰动档 {perturbation_id!r}；可选：{sorted(perturbations)}")

    model = artifact if artifact is not None else load_artifact(artifact_path)
    weather = weathers[weather_id]
    enemy = EnemyEnv(
        enemy_id=f"cli_{team_id}_{enemy_def:.1f}_{res_profile}_{weather_id}",
        enemy_def=float(enemy_def),
        res=dict(profiles[res_profile].res),
        daze_threshold=grid.daze_threshold,
        stun_duration_sec=grid.stun_duration_sec,
        weather_id=weather_id,
    )
    base = BaseRecipe(
        team=recipe.team,
        agents=recipe.agents,
        loadouts=recipe.loadouts,
        enemy=enemy,
        rotation=recipe.rotation,
        stage=StageEnv(weather=None if weather_id == "none" else weather),
        buff=recipe.buff,
    )
    rows = build_sample_rows(base, (perturbations[perturbation_id],))
    samples = tuple(to_tabular(row) for row in rows)
    predictions = predict_samples(model, samples)
    pairs = tuple(
        (sample.disc5_choice, float(prediction), sample.labels.cycle_dps)
        for sample, prediction in zip(samples, predictions)
    )
    options, recommended, tied = summarise_options(pairs)
    return Recommendation(
        team_id=team_id,
        bangboo_id=recipe.team.bangboo.bangboo_id if recipe.team.bangboo is not None else "",
        enemy_def=float(enemy_def),
        res_profile=res_profile,
        weather_id=weather_id,
        perturbation_id=perturbation_id,
        options=options,
        recommended=recommended,
        tied=tied,
    )


def format_recommendation(result: Recommendation) -> str:
    lines = [
        f"队伍 {result.team_id}（邦布 {result.bangboo_id or '不带'}） | "
        f"敌防 {result.enemy_def:.1f} | 抗性 {result.res_profile} | "
        f"天气 {result.weather_id} | 扰动 {result.perturbation_id}",
        "",
        f"  {'5 号盘':<8}{'模型预测 DPS':>14}{'与最优差':>12}{'仿真真值':>14}",
        "  " + "-" * 48,
    ]
    for option in result.options:
        mark = "  ← 推荐" if option.disc5 is result.recommended else ""
        lines.append(
            f"  {DISPLAY[option.disc5]:<8}{option.predicted_dps:>14,.0f}"
            f"{option.gap_vs_best * 100:>11.2f}%{option.simulated_dps:>14,.0f}{mark}"
        )
    if result.is_tie:
        names = "、".join(DISPLAY[item] for item in result.tied)
        lines += ["", f"结论：{names} 的预测差距 < {TIE_THRESHOLD:.0%}，判为等价；按均值仍推荐 "
                      f"{DISPLAY[result.recommended]}。"]
    else:
        lines += ["", f"结论：推荐 {DISPLAY[result.recommended]}。"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m src.analysis.recommend",
        description="用 M1 BPNN 给一支队伍推荐 5 号盘（属伤 / 穿透 / 攻击%）。",
    )
    parser.add_argument("--team", help="队伍 id，例如 t_miyabi / t_evelyn")
    parser.add_argument("--def", dest="enemy_def", type=float, default=952.8,
                        help="敌方防御（默认 952.8 = 60 级首领基准）")
    parser.add_argument("--res", dest="res_profile", default="neutral",
                        choices=["weak", "neutral", "resisted"], help="抗性剖面")
    parser.add_argument("--weather", default="none", help="天气 id（默认 none）")
    parser.add_argument("--perturbation", default="p0", help="扰动档位（默认 p0）")
    parser.add_argument("--artifact", default=str(ARTIFACT_PATH), help="模型产物路径")
    parser.add_argument("--list-teams", action="store_true", help="只列出可用队伍，不做预测")
    args = parser.parse_args(argv)

    if args.list_teams:
        for recipe in load_team_recipes():
            bangboo = recipe.team.bangboo.bangboo_id if recipe.team.bangboo is not None else "不带"
            print(f"{recipe.team.team_id:<16s} {recipe.team.rotation_id:<16s} {bangboo}")
        return 0
    if not args.team:
        parser.error("要么给 --team，要么用 --list-teams")
    if not Path(args.artifact).exists():
        print(f"找不到模型产物：{args.artifact}；先跑 python -m src.models.train", file=sys.stderr)
        return 2
    try:
        result = recommend(
            args.team,
            args.enemy_def,
            res_profile=args.res_profile,
            weather_id=args.weather,
            perturbation_id=args.perturbation,
            artifact_path=args.artifact,
        )
    except KeyError as exc:
        print(str(exc).strip("'\""), file=sys.stderr)
        return 2
    print(format_recommendation(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
