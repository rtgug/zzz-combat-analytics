"""`python -m src.sim`：生成采样数据集（03 §13 的一键链路第二段）。"""

from __future__ import annotations

from pathlib import Path

from src.etl import DATA_DIR, load_environment_grid, load_perturbations, load_team_recipes

from .dataset import digest_param_tables, generate_dataset

#: 参与哈希的参数/排轴/场景文件
_DIGEST_DIRS = ("params", "rotations", "scenarios")


def main() -> int:
    DATA = DATA_DIR
    recipes = load_team_recipes()
    grid = load_environment_grid()
    perturbations = load_perturbations()
    paths = tuple(
        path
        for folder in _DIGEST_DIRS
        for path in sorted((DATA / folder).glob("*"))
        if path.is_file()
    )
    summary = generate_dataset(
        recipes=recipes,
        grid=grid,
        perturbations=perturbations,
        out_dir=DATA / "processed",
        param_digest=digest_param_tables(paths),
    )
    print(f"rows={summary.rows} groups={summary.groups} csv={summary.samples_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())