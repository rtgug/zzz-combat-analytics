"""样本表读取入口（对应 specs/01 §8）。

`data/processed/samples.csv` 是采样产物；建模层不直接读 CSV，
而是经由这里还原成 `TabularSample`（特征/标签各自的契约模型），白名单与泄漏防线自动生效。
"""

from __future__ import annotations

import csv
from pathlib import Path

from pydantic import ValidationError

from src.schema import Element, SlotMain, TabularSample

from .params import DATA_DIR

SAMPLES_CSV = DATA_DIR / "processed" / "samples.csv"

#: 样本表必须有的列（表结构在 src/sim/dataset.py 的 DATASET_COLUMNS 定义）
REQUIRED_COLUMNS: tuple[str, ...] = (
    "sample_id",
    "base_recipe_id",
    "team_id",
    "carry_id",
    "rotation_id",
    "disc5_choice",
    "perturbation_id",
)

_FEATURE_FLOATS: tuple[str, ...] = (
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
    "enemy_def",
    "daze_threshold",
    "stun_duration_sec",
)


def load_samples(path: Path | str | None = None) -> tuple[TabularSample, ...]:
    """读样本表并逐行校验成契约模型。"""
    csv_path = SAMPLES_CSV if path is None else Path(path)
    with csv_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        header = tuple(reader.fieldnames or ())
        missing = [column for column in REQUIRED_COLUMNS if column not in header]
        if missing:
            raise ValueError(f"{csv_path.name} 缺列：{missing}")
        try:
            samples = tuple(_sample_from_row(row, csv_path.name) for row in reader)
        except KeyError as exc:
            raise ValueError(f"{csv_path.name} 缺列：{exc}") from exc
    if not samples:
        raise ValueError(f"{csv_path} 没有任何数据行")
    ids = [sample.sample_id for sample in samples]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{csv_path.name} 的 sample_id 有重复")
    return samples


def _sample_from_row(row: dict[str, str], csv_name: str) -> TabularSample:
    """一行 CSV → 契约模型；这是样本表唯一允许出现裸 dict 的边界。"""
    try:
        features: dict = {name: float(row[name]) for name in _FEATURE_FLOATS}
        features["ult_count"] = int(row["ult_count"])
        features["res"] = {
            element: float(row[f"res_{element.value}"])
            for element in Element
            if f"res_{element.value}" in row
        }
        features["effective_element"] = Element(row["effective_element"])
        features["weather_id"] = row["weather_id"]
        features["bangboo_id"] = row["bangboo_id"]

        first_stun = row["first_stun_sec"].strip()
        labels = {
            "cycle_dps": float(row["cycle_dps"]),
            "cycle_sec": float(row["cycle_sec"]),
            "first_stun_sec": None if first_stun == "" else float(first_stun),
            "direct_share": float(row["direct_share"]),
            "anomaly_share": float(row["anomaly_share"]),
            "best_slot5": SlotMain(row["best_slot5"]),
            "dps_gap_vs_best": float(row["dps_gap_vs_best"]),
        }

        return TabularSample(
            sample_id=row["sample_id"],
            base_recipe_id=row["base_recipe_id"],
            team_id=row["team_id"],
            carry_id=row["carry_id"],
            rotation_id=row["rotation_id"],
            disc5_choice=SlotMain(row["disc5_choice"]),
            perturbation_id=row["perturbation_id"],
            features=features,
            labels=labels,
            source_commit=row["source_commit"],
            sim_version=row["sim_version"],
            seed=int(row["seed"]),
            schema_version=int(row["schema_version"]),
            generator=row["generator"],
        )
    except (ValidationError, ValueError) as exc:
        raise ValueError(f"{csv_name} 样本行非法：{exc}") from exc
