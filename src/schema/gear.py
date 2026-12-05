"""配装模型（对应 01 §4.2）。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .enums import SlotMain, SubStat


class WEngineProfile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    engine_id: str = Field(min_length=1)
    name_zh: str = ""
    rarity: int = Field(ge=1, le=5)
    base_atk: float = Field(ge=0.0)
    sub_stat: SubStat
    sub_value: float = Field(ge=0.0)
    refinement: int = Field(default=1, ge=0, le=5)


class DiscSetProfile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    set_id: str = Field(min_length=1)
    name_zh: str = ""
    two_pc: str = ""
    four_pc: str = ""


class DiscSlot(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    slot: int = Field(ge=1, le=6)
    set_id: str = Field(min_length=1)
    main_stat: SlotMain
    main_value: float = Field(ge=0.0)
    subs: dict[SubStat, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_subs(self) -> DiscSlot:
        for key, value in self.subs.items():
            if value < 0.0:
                raise ValueError(f"副词条 {key.value} 不能为负")
        return self


class Loadout(BaseModel):
    """一套完整配装。对照实验时只允许 `disc5_choice` 变化。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    agent_id: str = Field(min_length=1)
    engine: WEngineProfile | None = None
    discs: tuple[DiscSlot, ...]

    disc_auto: bool = False
    sub_auto: bool = False
    sub_alloc_mode: str = "custom"

    @model_validator(mode="after")
    def _check_six_slots(self) -> Loadout:
        if len(self.discs) != 6:
            raise ValueError(f"必须恰好 6 件驱动盘，当前 {len(self.discs)} 件")
        slots = {d.slot for d in self.discs}
        if slots != {1, 2, 3, 4, 5, 6}:
            raise ValueError(f"槽位必须覆盖 1–6，当前 {sorted(slots)}")
        return self

    @property
    def slot5(self) -> DiscSlot:
        return next(d for d in self.discs if d.slot == 5)