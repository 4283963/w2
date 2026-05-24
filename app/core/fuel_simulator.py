"""瞬间油耗模拟器 —— 基于发动机转速的瞬时油耗估算模型

模型说明：
  瞬时油耗 (L/h) = idle_rate + k × (rpm_norm)² × efficiency_factor

  - idle_rate: 怠速油耗基准
  - rpm_norm: (rpm - idle_rpm) / 1000，归一化转速增量
  - k: 二次项系数，控制油耗随转速上升的陡峭程度
  - efficiency_factor: 经济区间内效率奖励，降低油耗

  节油百分比 = (不听从建议的油耗 - 听从建议的油耗) / 不听从建议的油耗 × 100%
"""

import math
from app.config import (
    ENGINE_DISPLACEMENT_L,
    IDLE_FUEL_RATE,
    FUEL_QUADRATIC_COEFF,
    ECONOMY_BONUS,
    IDLE_RPM,
    ECONOMIC_RPM_MIN,
    ECONOMIC_RPM_MAX,
)


def _displacement_factor() -> float:
    """排量修正系数：以 1.6L 为基准，线性缩放"""
    return ENGINE_DISPLACEMENT_L / 1.6


def calc_instant_fuel_rate(rpm: float) -> float:
    """
    计算给定转速下的瞬时油耗 (L/h)。

    模型：
        rpm_norm      = max(0, rpm - IDLE_RPM) / 1000
        base_rate     = IDLE_FUEL_RATE + FUEL_QUADRATIC_COEFF × rpm_norm²
        economy_bonus = ECONOMY_BONUS  如果 rpm 在经济区间内
        rate          = base_rate × displacement × (1 - economy_bonus)
    """
    rpm_norm = max(0.0, rpm - IDLE_RPM) / 1000.0
    base_rate = IDLE_FUEL_RATE + FUEL_QUADRATIC_COEFF * (rpm_norm ** 2)
    disp_factor = _displacement_factor()

    if ECONOMIC_RPM_MIN <= rpm <= ECONOMIC_RPM_MAX:
        economy_bonus = ECONOMY_BONUS
    else:
        economy_bonus = 0.0

    rate = base_rate * disp_factor * (1.0 - economy_bonus)
    return round(rate, 3)


def calc_fuel_savings(
    current_rpm: float,
    recommended_rpm: float,
) -> dict:
    """
    对比听从换挡建议与不听从建议的油耗差异。

    参数：
        current_rpm:     当前实际转速（不听从建议时保持的转速）
        recommended_rpm: 换挡后的预期转速（听从建议后的转速）

    返回：
        {
            "current_fuel_rate": float,     # 不听从建议的瞬时油耗 (L/h)
            "recommended_fuel_rate": float,  # 听从建议后的瞬时油耗 (L/h)
            "savings_l_per_h": float,        # 每小时节油升数
            "savings_pct": float,            # 节油百分比 (%)
            "is_economical": bool,           # 听从建议后是否进入经济区间
        }
    """
    current_rate = calc_instant_fuel_rate(current_rpm)
    recommended_rate = calc_instant_fuel_rate(recommended_rpm)

    savings_lph = round(current_rate - recommended_rate, 3)

    if current_rate > 0:
        savings_pct = round((savings_lph / current_rate) * 100.0, 1)
    else:
        savings_pct = 0.0

    is_economical = ECONOMIC_RPM_MIN <= recommended_rpm <= ECONOMIC_RPM_MAX

    return {
        "current_fuel_rate": current_rate,
        "recommended_fuel_rate": recommended_rate,
        "savings_l_per_h": savings_lph,
        "savings_pct": savings_pct,
        "is_economical": is_economical,
    }
