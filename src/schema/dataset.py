"""数据集元信息与划分规格（对应 01 §8）。"""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .enums import SlotMain
from .sample import SampleFeatures, SampleLabels


class DatasetMeta(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    source_commit: str = ""
    sim_version: str = "0.1.0"
    seed: int = 20261205
    generator: str = "sim"
    row_count: int = Field(default=0, ge=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SplitSpec(BaseModel):
    """按底稿分组划分：同一底稿的所有变体必须同组。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    group_key: str = "base_recipe_id"
    train: float = Field(default=0.70, gt=0.0, lt=1.0)
    val: float = Field(default=0.15, gt=0.0, lt=1.0)
    test: float = Field(default=0.15, gt=0.0, lt=1.0)
    seed: int = 20261205

    @model_validator(mode="after")
    def _check_ratios(self) -> SplitSpec:
        total = self.train + self.val + self.test
        if abs(total - 1.0) > 1e-9:
            raise ValueError(f"划分比例之和必须为 1，当前 {total}")
        return self

class TabularSample(BaseModel):
    """样本表的一行：01 §8 的 52 列在加载时还原成特征/标签两个模型。

    建模层只吃这个模型，不吃 DataFrame——白名单与泄漏防线由 ``SampleFeatures`` 保证。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    sample_id: str = Field(min_length=1)
    base_recipe_id: str = Field(min_length=1)
    team_id: str = Field(min_length=1)
    carry_id: str = Field(min_length=1)
    rotation_id: str = Field(min_length=1)
    disc5_choice: SlotMain
    perturbation_id: str = Field(min_length=1)
    features: SampleFeatures
    labels: SampleLabels
    source_commit: str = ""
    sim_version: str = "0.1.0"
    seed: int = 20261205
    schema_version: int = Field(default=1, ge=1)
    generator: str = "sim"

    @property
    def group_key(self) -> str:
        """选盘比较与划分的分组键：同一底稿的 3 盘 × 3 扰动必须同组。"""
        return f"{self.base_recipe_id}|{self.perturbation_id}"

class DatasetSplit(BaseModel):
    """一次划分的结果：按底稿分组，同一底稿的 3 盘 × 3 扰动必须同组（01 §8）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    group_key: str = "base_recipe_id"
    seed: int
    train: tuple[int, ...]
    val: tuple[int, ...]
    test: tuple[int, ...]

    @model_validator(mode="after")
    def _check_partition(self) -> DatasetSplit:
        index = (*self.train, *self.val, *self.test)
        if len(set(index)) != len(index):
            raise ValueError("划分出现重复行索引")
        if not index:
            raise ValueError("划分为空")
        return self
