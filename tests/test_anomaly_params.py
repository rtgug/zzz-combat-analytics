"""anomaly.yaml 的结构约束、数值对齐与「参数 ↔ 引擎常量」防漂移测试。

参考值取自 specs/02 §6.2（总倍率/跳伤/基础积蓄）与 §7.1（紊乱步长/每跳倍率），
并额外与 src/engine/constants.ANOMALY_BARS 对照：两边任何一处改动都会让这里变红。
"""

from __future__ import annotations

import math
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest
import yaml

from src.engine import disorder_mult, polarity_mult
from src.engine.constants import (
    ANOMALY_BARS,
    ANOMALY_LEVEL_MULT_LV60,
    ANOMALY_MASTERY_PIVOT,
    BUILDUP_BONUS_EXP,
    BUILDUP_MASTERY_EXP,
    CRIT_RATE_CAP,
    DISORDER_BASE_MV,
    DISORDER_ICD_SEC,
    POLARITY_AP_COEFF_BASE,
    POLARITY_AP_COEFF_PER_LEVEL,
)
from src.etl.anomaly import ANOMALY_YAML, load_anomaly_params
from src.schema import AnomalyBar, AnomalyParams, ParamStatus

pytestmark = pytest.mark.skipif(not ANOMALY_YAML.exists(), reason="anomaly.yaml 尚未生成")


class RefBar(NamedTuple):
    """02 §6.2 / §7.1 的异常条参考规格。"""

    kind: str
    base_mv: float
    base_gauge: float
    tick_interval: float
    tick_mv: float
    disorder_step: float
    disorder_tick_mv: float


REFERENCE_BARS: dict[AnomalyBar, RefBar] = {
    AnomalyBar.PHYSICAL: RefBar("instant", 7.13, 1200.0, 0.0, 0.0, 1.0, 0.075),
    AnomalyBar.FIRE: RefBar("dot", 10.00, 1000.0, 0.5, 0.50, 0.5, 0.50),
    AnomalyBar.ICE: RefBar("instant", 5.00, 1000.0, 0.0, 0.0, 1.0, 0.075),
    AnomalyBar.FROST: RefBar("instant", 15.00, 1000.0, 0.0, 0.0, 1.0, 0.075),
    AnomalyBar.ELECTRIC: RefBar("dot", 12.50, 1000.0, 1.0, 1.25, 1.0, 1.25),
    AnomalyBar.ETHER: RefBar("dot", 12.50, 1000.0, 0.5, 0.625, 0.5, 0.625),
    AnomalyBar.WIND: RefBar("dot", 11.50, 1000.0, 0.5, 0.575, 0.5, 0.575),
    AnomalyBar.LUMIFLUX: RefBar("dot", 13.50, 1000.0, 1.0, 1.35, 1.0, 1.35),
}

#: 02 §11 里只要参考实现支撑、进 E13 的参数（status=provisional）
PROVISIONAL_KEYS = {
    "anomaly_level_mult_lv60",
    "polarity_ap_coeff_base",
    "polarity_ap_coeff_per_level",
    "polarity_fraction_default",
}


def _params() -> AnomalyParams:
    return load_anomaly_params()


def _tamper(tmp_path: Path, mutate: Callable[[dict], None]) -> Path:
    """复制一份 anomaly.yaml 并改坏它，用于验证读取入口的拒绝行为。"""
    raw = yaml.safe_load(ANOMALY_YAML.read_text(encoding="utf-8"))
    mutate(raw)
    target = tmp_path / "anomaly.yaml"
    target.write_text(yaml.safe_dump(raw, allow_unicode=True), encoding="utf-8")
    return target


def test_eight_bars_cover_the_enum() -> None:
    params = _params()
    assert len(params.bars) == 8
    assert {item.bar for item in params.bars} == set(AnomalyBar)


@pytest.mark.parametrize("bar", sorted(REFERENCE_BARS, key=lambda item: item.value))
def test_bar_specs_match_spec_table(bar: AnomalyBar) -> None:
    """逐字段对齐 02 §6.2 / §7.1 的表。"""
    spec = _params().bar(bar)
    ref = REFERENCE_BARS[bar]
    assert spec.kind == ref.kind
    assert spec.base_mv == pytest.approx(ref.base_mv, abs=1e-12)
    assert spec.base_gauge == pytest.approx(ref.base_gauge, abs=1e-12)
    assert spec.base_duration_sec == pytest.approx(10.0, abs=1e-12)
    assert spec.tick_interval_sec == pytest.approx(ref.tick_interval, abs=1e-12)
    assert spec.tick_mv == pytest.approx(ref.tick_mv, abs=1e-12)
    assert spec.disorder_step_sec == pytest.approx(ref.disorder_step, abs=1e-12)
    assert spec.disorder_tick_mv == pytest.approx(ref.disorder_tick_mv, abs=1e-12)


def test_dot_bars_satisfy_tick_product() -> None:
    """持续异常：每跳倍率 × 跳数 = 总倍率（模型已校验，这里固定实际取值）。"""
    for spec in _params().bars:
        if spec.kind == "instant":
            assert spec.tick_count == 0
            continue
        assert spec.tick_count * spec.tick_mv == pytest.approx(spec.base_mv, abs=1e-9)


def test_yaml_matches_engine_constants() -> None:
    """防漂移：参数表与 src/engine/constants 必须是同一组数。"""
    params = _params()
    assert set(ANOMALY_BARS) == {bar.value for bar in AnomalyBar}
    for code, spec in ANOMALY_BARS.items():
        param = params.bar(AnomalyBar(code))
        assert param.zh_name == spec.zh_name, code
        assert param.kind == spec.kind, code
        assert param.base_mv == pytest.approx(spec.base_mv, abs=1e-12), code
        assert param.base_gauge == pytest.approx(spec.base_gauge, abs=1e-12), code
        assert param.base_duration_sec == pytest.approx(spec.base_duration_sec, abs=1e-12), code
        assert param.tick_interval_sec == pytest.approx(spec.tick_interval_sec, abs=1e-12), code
        assert param.tick_mv == pytest.approx(spec.tick_mv, abs=1e-12), code
        assert param.disorder_step_sec == pytest.approx(spec.disorder_step_sec, abs=1e-12), code
        assert param.disorder_tick_mv == pytest.approx(spec.disorder_tick_mv, abs=1e-12), code

    assert params.value("anomaly_level_mult_lv60") == pytest.approx(ANOMALY_LEVEL_MULT_LV60)
    assert params.value("buildup_mastery_pivot") == pytest.approx(ANOMALY_MASTERY_PIVOT)
    assert params.value("buildup_mastery_exponent") == pytest.approx(BUILDUP_MASTERY_EXP)
    assert params.value("buildup_bonus_exponent") == pytest.approx(BUILDUP_BONUS_EXP)
    assert params.value("disorder_base_mv") == pytest.approx(DISORDER_BASE_MV)
    assert params.value("disorder_icd_sec") == pytest.approx(DISORDER_ICD_SEC)
    assert params.value("polarity_ap_coeff_base") == pytest.approx(POLARITY_AP_COEFF_BASE)
    assert params.value("polarity_ap_coeff_per_level") == pytest.approx(POLARITY_AP_COEFF_PER_LEVEL)
    assert params.value("anomaly_crit_rate_cap") == pytest.approx(CRIT_RATE_CAP)


def test_engine_formulas_reproduce_g7_and_g15_from_params() -> None:
    """参数表驱动的紊乱/极性紊乱必须复现 G7（10.5）与 G15（1.9526）。"""
    params = _params()
    fire = params.bar(AnomalyBar.FIRE)
    remaining_sec = 6.0
    ticks = math.floor(remaining_sec / fire.disorder_step_sec)
    expected_disorder = params.value("disorder_base_mv") + ticks * fire.disorder_tick_mv
    assert expected_disorder == pytest.approx(10.5, abs=1e-12)
    assert disorder_mult("fire", remaining_sec) == pytest.approx(expected_disorder, abs=1e-12)

    fraction = params.value("polarity_fraction_default")
    ap_coeff = params.value("polarity_ap_coeff_base")
    ap_coeff += params.value("polarity_ap_coeff_per_level") * 12
    expected_polarity = fraction * expected_disorder + ap_coeff * 118.0 / 100.0
    assert expected_polarity == pytest.approx(1.9526, abs=1e-12)
    assert polarity_mult(fraction, "fire", remaining_sec, 118.0, 12) == pytest.approx(
        expected_polarity, abs=1e-12
    )


def test_every_record_is_traceable() -> None:
    """01 §4.6：每条记录都要有来源、核对日期与状态。"""
    params = _params()
    for record in (*params.bars, *params.global_params):
        assert record.source, record
        assert record.source_ref, record
        assert record.verified_on.year == 2026, record
        assert record.status in {ParamStatus.VERIFIED_BY_REF, ParamStatus.PROVISIONAL}
    provisional = {
        item.key for item in params.global_params if item.status is ParamStatus.PROVISIONAL
    }
    assert provisional == PROVISIONAL_KEYS


def test_loader_rejects_missing_bar(tmp_path: Path) -> None:
    """少一条异常条必须报错，而不是让仿真悄悄少结算一条属性。"""

    def mutate(raw: dict) -> None:
        raw["bars"] = [item for item in raw["bars"] if item["bar"] != "frost"]

    with pytest.raises(ValueError, match="缺少异常条"):
        load_anomaly_params(_tamper(tmp_path, mutate))


def test_loader_rejects_tick_mismatch(tmp_path: Path) -> None:
    """每跳倍率与总倍率对不上时，边界就要拦住。"""

    def mutate(raw: dict) -> None:
        for item in raw["bars"]:
            if item["bar"] == "fire":
                item["tick_mv"] = 0.51

    with pytest.raises(ValueError, match="跳伤对不上总倍率"):
        load_anomaly_params(_tamper(tmp_path, mutate))


def test_loader_rejects_tick_on_instant_bar(tmp_path: Path) -> None:
    """单次异常带跳伤说明表型和数值至少错了一个。"""

    def mutate(raw: dict) -> None:
        for item in raw["bars"]:
            if item["bar"] == "ice":
                item["tick_mv"] = 0.1

    with pytest.raises(ValueError, match="单次异常"):
        load_anomaly_params(_tamper(tmp_path, mutate))


def test_loader_rejects_extra_field(tmp_path: Path) -> None:
    """未登记的字段必须报错（extra=forbid），防止悄悄写错列名。"""

    def mutate(raw: dict) -> None:
        raw["bars"][0]["damage_bonus"] = 0.5

    with pytest.raises(ValueError, match="参数非法"):
        load_anomaly_params(_tamper(tmp_path, mutate))


def test_loader_rejects_non_mapping_root(tmp_path: Path) -> None:
    target = tmp_path / "anomaly.yaml"
    target.write_text("- 1\n- 2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="根节点必须是映射"):
        load_anomaly_params(target)
