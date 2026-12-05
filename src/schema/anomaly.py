"""异常条与异常标量参数契约（对应 specs/01 §4.6.2、02 §6–§7）。

一条记录 = 一条异常条规格或一个标量参数；数值来源与状态由 `SourcedRecord` 承载。
结构约束在这里落地（dot 类必须「每跳倍率 × 跳数 = 总倍率」），
这样 `data/params/anomaly.yaml` 写错时在 ETL 边界就报错，而不是等仿真跑出怪数。
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .enums import AnomalyBar
from .params import SourcedRecord

#: 单次结算（强击/碎冰/霜灼·破）或持续跳伤（灼烧/感电/侵蚀/风化/耀化）
BarKind = Literal["instant", "dot"]


class AnomalyBarParam(SourcedRecord):
    """一条异常条规格：总倍率、跳伤、紊乱步长与基础积蓄。"""

    bar: AnomalyBar
    zh_name: str = Field(min_length=1)
    kind: BarKind
    base_mv: float = Field(gt=0.0)
    base_gauge: float = Field(gt=0.0)
    base_duration_sec: float = Field(gt=0.0)
    tick_interval_sec: float = Field(ge=0.0)
    tick_mv: float = Field(ge=0.0)
    disorder_step_sec: float = Field(gt=0.0)
    disorder_tick_mv: float = Field(ge=0.0)
    note: str = ""

    @property
    def tick_count(self) -> int:
        """跳伤次数；单次异常为 0。"""
        if self.kind == "instant" or self.tick_interval_sec == 0.0:
            return 0
        return round(self.base_duration_sec / self.tick_interval_sec)

    @model_validator(mode="after")
    def _check_kind(self) -> AnomalyBarParam:
        if self.kind == "instant":
            if self.tick_interval_sec != 0.0 or self.tick_mv != 0.0:
                raise ValueError(f"{self.bar.value} 是单次异常，不得带跳伤")
            return self
        if self.tick_interval_sec <= 0.0 or self.tick_mv <= 0.0:
            raise ValueError(f"{self.bar.value} 是持续异常，必须给出跳伤间隔与每跳倍率")
        total = self.tick_count * self.tick_mv
        if abs(total - self.base_mv) > 1e-9:
            raise ValueError(
                f"{self.bar.value} 的跳伤对不上总倍率："
                f"{self.tick_count} 跳 × {self.tick_mv} = {total}，而 base_mv = {self.base_mv}"
            )
        return self


class AnomalyGlobalParam(SourcedRecord):
    """一条标量参数记录（异常等级系数、积蓄指数、紊乱常数…）。"""

    key: str = Field(min_length=1)
    value: float
    unit: str = Field(min_length=1)
    note: str = ""


class AnomalyParams(BaseModel):
    """anomaly.yaml 的根模型：八条异常条全覆盖 + 不重复的标量参数。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: int = Field(ge=1)
    updated_on: date
    global_params: tuple[AnomalyGlobalParam, ...]
    bars: tuple[AnomalyBarParam, ...]

    @model_validator(mode="after")
    def _check_coverage(self) -> AnomalyParams:
        bars = [item.bar for item in self.bars]
        if len(set(bars)) != len(bars):
            raise ValueError("异常条 bar 重复")
        missing = set(AnomalyBar) - set(bars)
        if missing:
            raise ValueError(f"缺少异常条：{sorted(bar.value for bar in missing)}")
        keys = [item.key for item in self.global_params]
        if len(set(keys)) != len(keys):
            raise ValueError("标量参数的 key 重复")
        return self

    def bar(self, bar: AnomalyBar) -> AnomalyBarParam:
        for item in self.bars:
            if item.bar is bar:
                return item
        raise KeyError(f"未收录异常条 {bar.value}")

    def value(self, key: str) -> float:
        for item in self.global_params:
            if item.key == key:
                return item.value
        raise KeyError(f"未收录标量参数 {key}")
