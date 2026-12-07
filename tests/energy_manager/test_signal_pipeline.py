"""信号处理管道独立复算（冻结设计 §8.3.1/§8.9）。

锚定：α=Δt/(τ+Δt) 一阶滤波、重复时标幂等且冲突拒绝、
失效采样不得推进状态、算子组合顺序确定、状态实例隔离。
"""

from __future__ import annotations

import math

import pytest

from energy_manager.domain.services.filters import (
    FrequencyDerivative,
    SignalError,
    within_deadband,
)
from energy_manager.domain.services.signal_processing.pipeline import (
    DeadbandOperator,
    LowPassOperator,
    RateLimitOperator,
    SaturationOperator,
    SignalPipeline,
    SignalValue,
)

pytestmark = [pytest.mark.module, pytest.mark.functional]

TOL = 1e-9


def _sample(value: float, t: float, unit: str = "kW") -> SignalValue:
    return SignalValue(value, t, unit)


# ---------------------------------------------------------------------------
# LowPassOperator：公式、首采样、重复/回退时标、时间常数
# ---------------------------------------------------------------------------


def test_lowpass_matches_first_order_formula() -> None:
    """独立复算：α=Δt/(τ+Δt)（设计 §8.3.1(2)）。"""
    op = LowPassOperator(time_constant_s=10.0)
    first = op.apply(_sample(100.0, 0.0))
    assert first.value == pytest.approx(100.0, abs=TOL)  # 首样本初始化
    second = op.apply(_sample(110.0, 1.0))
    # α = 1/11 → 1/11*110 + 10/11*100 = 100.9090...
    assert second.value == pytest.approx(110.0 / 11.0 + 1000.0 / 11.0, abs=TOL)
    third = op.apply(_sample(110.0, 3.0))  # 不均匀间隔 Δt=2
    # α = 2/12 = 1/6 → 1/6*110 + 5/6*second
    expected = (1.0 / 6.0) * 110.0 + (5.0 / 6.0) * second.value
    assert third.value == pytest.approx(expected, abs=TOL)


def test_lowpass_duplicate_timestamp_is_idempotent_and_conflict_rejected() -> None:
    """重复采样不得重复推进状态；同刻冲突值拒绝（本轮修复缺陷守护）。"""
    op = LowPassOperator(time_constant_s=10.0)
    op.apply(_sample(100.0, 0.0))
    advanced = op.apply(_sample(110.0, 1.0))
    repeat = op.apply(_sample(110.0, 1.0))  # 相同源时标重复采样
    assert repeat.value == pytest.approx(advanced.value, abs=TOL)
    assert op.apply(_sample(110.0, 1.0)).value == pytest.approx(advanced.value, abs=TOL)
    with pytest.raises(SignalError, match="conflicting"):
        op.apply(_sample(999.0, 1.0))  # 同刻值变化必须拒绝，不得重复滤波


def test_lowpass_rejects_backward_time_and_unit_change() -> None:
    op = LowPassOperator(time_constant_s=5.0)
    op.apply(_sample(1.0, 10.0))
    with pytest.raises(SignalError):
        op.apply(_sample(2.0, 9.0))  # 时标倒退
    with pytest.raises(SignalError):
        op.apply(_sample(2.0, 11.0, unit="kvar"))  # 单位变化


def test_lowpass_zero_time_constant_is_passthrough_and_invalid_rejected() -> None:
    op = LowPassOperator(time_constant_s=0.0)
    assert op.apply(_sample(7.0, 1.0)).value == pytest.approx(7.0, abs=TOL)
    assert op.apply(_sample(8.0, 2.0)).value == pytest.approx(8.0, abs=TOL)  # 零 τ 不滤波
    with pytest.raises(SignalError):
        LowPassOperator(time_constant_s=-1.0)
    with pytest.raises(SignalError):
        LowPassOperator(time_constant_s=math.nan)


def test_lowpass_reset_reinitializes_state() -> None:
    op = LowPassOperator(time_constant_s=10.0)
    op.apply(_sample(100.0, 0.0))
    op.apply(_sample(110.0, 1.0))
    op.reset()
    first = op.apply(_sample(50.0, 100.0))
    assert first.value == pytest.approx(50.0, abs=TOL)  # 重置后重新初始化


def test_invalid_samples_never_advance_state() -> None:
    """NaN/Inf 失效采样不得当作新的有效测量（§8.9.4）。"""
    op = LowPassOperator(time_constant_s=10.0)
    op.apply(_sample(100.0, 0.0))
    with pytest.raises(SignalError):
        op.apply(_sample(math.nan, 1.0))
    with pytest.raises(SignalError):
        op.apply(_sample(math.inf, 2.0))
    # 状态未被污染：下一样本仍基于 0.0 时刻的 100
    result = op.apply(_sample(110.0, 1.0))
    assert result.value == pytest.approx(110.0 / 11.0 + 1000.0 / 11.0, abs=TOL)


# ---------------------------------------------------------------------------
# 其余算子
# ---------------------------------------------------------------------------


def test_saturation_clamps_and_validates_bounds() -> None:
    op = SaturationOperator(lower=0.0, upper=50.0)
    assert op.apply(_sample(-10.0, 1.0)).value == 0.0
    assert op.apply(_sample(60.0, 2.0)).value == 50.0
    assert op.apply(_sample(25.0, 3.0)).value == 25.0
    with pytest.raises(SignalError):
        SaturationOperator(lower=5.0, upper=1.0)
    with pytest.raises(SignalError):
        SaturationOperator(lower=math.nan, upper=1.0)


def test_rate_limit_clamps_per_elapsed_and_rejects_time_travel() -> None:
    op = RateLimitOperator(max_rate_per_s=2.0)
    assert op.apply(_sample(10.0, 0.0)).value == 10.0
    clamped = op.apply(_sample(20.0, 1.0))  # 只允许 +2
    assert clamped.value == pytest.approx(12.0, abs=TOL)
    down = op.apply(_sample(0.0, 3.0))  # 2s 允许 −4
    assert down.value == pytest.approx(8.0, abs=TOL)
    dup = op.apply(_sample(0.0, 3.0))  # 重复时标幂等
    assert dup.value == pytest.approx(down.value, abs=TOL)
    with pytest.raises(SignalError):
        op.apply(_sample(100.0, 2.5))  # 时标倒退
    with pytest.raises(SignalError):
        RateLimitOperator(max_rate_per_s=0.0)
    with pytest.raises(SignalError):
        RateLimitOperator(max_rate_per_s=math.inf)


def test_deadband_acts_on_error_against_feedback() -> None:
    op = DeadbandOperator(feedback=42.0, threshold=1.0)
    assert op.apply(_sample(42.5, 1.0)).value == 42.0  # 误差≤死区 → 输出反馈
    assert op.apply(_sample(45.0, 2.0)).value == 45.0  # 超死区 → 透传
    with pytest.raises(SignalError):
        DeadbandOperator(feedback=0.0, threshold=-0.1)
    assert within_deadband(42.5, 42.0, 1.0) is True
    assert within_deadband(50.0, 42.0, 1.0) is False


# ---------------------------------------------------------------------------
# Pipeline 组合、顺序与契约
# ---------------------------------------------------------------------------


def test_pipeline_order_determines_result() -> None:
    """顺序不同结果不同；目标管道规范顺序为 死区→平滑→饱和（§8.9.3）。"""
    saturate_first = SignalPipeline(
        (SaturationOperator(lower=0.0, upper=10.0), LowPassOperator(time_constant_s=1.0))
    )
    lowpass_first = SignalPipeline(
        (LowPassOperator(time_constant_s=1.0), SaturationOperator(lower=0.0, upper=10.0))
    )
    saturate_first.apply(_sample(0.0, 0.0))
    lowpass_first.apply(_sample(0.0, 0.0))
    out1 = saturate_first.apply(_sample(100.0, 1.0))
    out2 = lowpass_first.apply(_sample(100.0, 1.0))
    # τ=1、Δt=1 → α=1/2；先饱和：滤波只看到 10 → 5；先滤波：50 后截幅 → 10
    assert out1.value == pytest.approx(5.0, abs=TOL)
    assert out2.value == pytest.approx(10.0, abs=TOL)
    assert out1.value != out2.value


def test_pipeline_rejects_invalid_input_and_operator_contract_violation() -> None:
    pipeline = SignalPipeline((LowPassOperator(time_constant_s=1.0),))
    with pytest.raises(SignalError):
        pipeline.apply(_sample(math.nan, 1.0))
    with pytest.raises(SignalError):
        pipeline.apply(_sample(1.0, math.inf))
    with pytest.raises(SignalError):
        pipeline.apply(_sample(1.0, 1.0, unit=""))  # 空单位拒绝

    class _UnitChanging:
        def apply(self, sample: SignalValue) -> SignalValue:
            return SignalValue(sample.value, sample.source_timestamp, "m/s")

        def reset(self) -> None:
            return None

    with pytest.raises(SignalError, match="contract"):
        SignalPipeline((_UnitChanging(),)).apply(_sample(1.0, 1.0))  # 算子改单位违约


def test_pipeline_reset_resets_all_operators() -> None:
    pipeline = SignalPipeline(
        (LowPassOperator(time_constant_s=10.0), RateLimitOperator(max_rate_per_s=5.0))
    )
    pipeline.apply(_sample(100.0, 0.0))
    pipeline.apply(_sample(110.0, 1.0))
    pipeline.reset()
    out = pipeline.apply(_sample(3.0, 50.0))
    assert out.value == pytest.approx(3.0, abs=TOL)  # 全链状态已清


def test_operator_state_is_isolated_per_instance() -> None:
    """状态按模式/通道/设备隔离：不同实例不共享历史（§8.9.2）。"""
    device_a = LowPassOperator(time_constant_s=10.0)
    device_b = LowPassOperator(time_constant_s=10.0)
    device_a.apply(_sample(100.0, 0.0))
    device_a.apply(_sample(110.0, 1.0))
    first_b = device_b.apply(_sample(0.0, 1.0))
    assert first_b.value == pytest.approx(0.0, abs=TOL)  # B 无 A 的历史


# ---------------------------------------------------------------------------
# RoCoF：仅由新鲜频率样本推进（§8.3.1(1)）
# ---------------------------------------------------------------------------


def test_frequency_derivative_uses_source_timestamps_only() -> None:
    derivative = FrequencyDerivative(time_constant_s=0.0)
    assert derivative.update(50.0, 0.0) is None  # 首样本不产生导数
    first = derivative.update(50.2, 1.0)
    assert first.value == pytest.approx(0.2, abs=TOL)  # (50.2-50)/1
    # 重复时标不得再次求导
    with pytest.raises(SignalError):
        derivative.update(50.2, 1.0)
    with pytest.raises(SignalError):
        derivative.update(50.3, 0.5)  # 时标倒退
