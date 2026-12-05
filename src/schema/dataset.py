"""数据集元信息与划分规格（对应 01 §8）。"""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, model_validator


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