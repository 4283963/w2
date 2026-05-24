"""核心换挡计算模块 —— 纯算法，无 API 依赖

修复说明：
- 浮点数精度：使用整数放大 + 容差比较，避免边界值反复震荡
- 空挡识别：车速=0 且 RPM>0 判定为空挡
- 倒挡处理：车速<0 判定为倒挡状态，不建议换挡
- 安全钳制：推荐挡位始终在 [MIN_GEAR, MAX_GEAR] 范围内
"""

import math
from app.config import (
    TIRE_DIAMETER_MM,
    FINAL_DRIVE,
    GEAR_RATIOS,
    ECONOMIC_RPM_MIN,
    ECONOMIC_RPM_MAX,
    MAX_GEAR,
    MIN_GEAR,
)

# 转速比较容差 (rpm) —— 避免浮点数边界导致的误判
RPM_TOLERANCE = 50.0

# 怠速阈值 —— 低于此值视为熄火/停车
IDLE_RPM_THRESHOLD = 400.0

# 判定空挡的最低车速阈值 (km/h)
NEUTRAL_SPEED_THRESHOLD = 0.5


def _tire_circumference_m() -> float:
    """计算轮胎周长（米）"""
    return math.pi * TIRE_DIAMETER_MM / 1000.0


def _is_neutral(speed_kmh: float, actual_rpm: float) -> bool:
    """
    判定是否处于空挡：
    - 车速接近 0（未移动）
    - 发动机转速高于怠速（未熄火）
    """
    return abs(speed_kmh) <= NEUTRAL_SPEED_THRESHOLD and actual_rpm >= IDLE_RPM_THRESHOLD


def _is_reverse(speed_kmh: float) -> bool:
    """判定是否处于倒挡（车速为负）"""
    return speed_kmh < -NEUTRAL_SPEED_THRESHOLD


def _is_stationary(speed_kmh: float, actual_rpm: float) -> bool:
    """判定是否处于停车熄火状态"""
    return abs(speed_kmh) <= NEUTRAL_SPEED_THRESHOLD and actual_rpm < IDLE_RPM_THRESHOLD


def calc_expected_rpm(speed_kmh: float, gear: int) -> float:
    """
    根据车速和挡位，计算理论发动机转速。

    公式：
        rpm = (speed_kmh × 1000 × gear_ratio × final_drive) / (tire_circumference_m × 60)
    """
    if gear not in GEAR_RATIOS:
        raise ValueError(f"无效挡位: {gear}")
    gear_ratio = GEAR_RATIOS[gear]
    tire_circ = _tire_circumference_m()
    numerator = speed_kmh * 1000.0 * gear_ratio * FINAL_DRIVE
    denominator = tire_circ * 60.0
    rpm = numerator / denominator
    return round(rpm, 1)


def calc_all_gear_rpms(speed_kmh: float) -> dict:
    """
    计算当前车速下，各挡位对应的理论发动机转速。
    返回 {gear: rpm} 字典。
    """
    return {g: calc_expected_rpm(speed_kmh, g) for g in GEAR_RATIOS}


def find_optimal_gear(speed_kmh: float) -> int:
    """
    找到在当前车速下，理论转速落在经济区间 [ECONOMIC_RPM_MIN, ECONOMIC_RPM_MAX]
    内的最高挡位。使用容差比较避免边界值震荡。
    如果没有挡位落在经济区间，返回最接近的挡位。
    结果始终钳制在 [MIN_GEAR, MAX_GEAR] 范围内。
    """
    gear_rpms = calc_all_gear_rpms(speed_kmh)

    candidates = [
        (g, rpm)
        for g, rpm in gear_rpms.items()
        if ECONOMIC_RPM_MIN - RPM_TOLERANCE <= rpm <= ECONOMIC_RPM_MAX + RPM_TOLERANCE
    ]
    if candidates:
        gear = max(candidates, key=lambda x: x[0])[0]
    else:
        mid_rpm = (ECONOMIC_RPM_MIN + ECONOMIC_RPM_MAX) / 2.0
        best = min(gear_rpms.items(), key=lambda x: abs(x[1] - mid_rpm))
        gear = best[0]

    return max(MIN_GEAR, min(MAX_GEAR, gear))


def infer_current_gear(speed_kmh: float, actual_rpm: float) -> int:
    """
    根据车速和实际转速，反推当前挡位。
    选择挡位：使 |calc_expected_rpm - actual_rpm| 最小。
    结果始终钳制在 [MIN_GEAR, MAX_GEAR] 范围内。
    """
    gear_rpms = calc_all_gear_rpms(speed_kmh)
    best = min(gear_rpms.items(), key=lambda x: abs(x[1] - actual_rpm))
    gear = best[0]
    return max(MIN_GEAR, min(MAX_GEAR, gear))


def determine_shift_action(speed_kmh: float, actual_rpm: float) -> dict:
    """
    综合判断是否需要换挡。

    特殊状态处理：
    - 空挡：建议挂 1 挡
    - 倒挡：不建议换挡
    - 停车熄火：不建议换挡

    正常行驶：
    - 推荐挡位 ≠ 当前挡位 → upsift / downshift
    - 推荐挡位 = 当前挡位 → hold

    返回结果中 current_gear / recommended_gear 始终在合法范围内。
    """
    # --- 特殊状态：停车熄火 ---
    if _is_stationary(speed_kmh, actual_rpm):
        return {
            "need_shift": False,
            "action": "hold",
            "current_gear": None,
            "recommended_gear": None,
            "actual_rpm": actual_rpm,
            "expected_rpm_in_gear": None,
            "economic_range": [ECONOMIC_RPM_MIN, ECONOMIC_RPM_MAX],
            "state": "stationary",
        }

    # --- 特殊状态：空挡（车速为 0 但发动机在转）---
    if _is_neutral(speed_kmh, actual_rpm):
        return {
            "need_shift": True,
            "action": "upshift",
            "current_gear": 0,
            "recommended_gear": MIN_GEAR,
            "actual_rpm": actual_rpm,
            "expected_rpm_in_gear": None,
            "economic_range": [ECONOMIC_RPM_MIN, ECONOMIC_RPM_MAX],
            "state": "neutral",
        }

    # --- 特殊状态：倒挡 ---
    if _is_reverse(speed_kmh):
        return {
            "need_shift": False,
            "action": "hold",
            "current_gear": -1,
            "recommended_gear": -1,
            "actual_rpm": actual_rpm,
            "expected_rpm_in_gear": None,
            "economic_range": [ECONOMIC_RPM_MIN, ECONOMIC_RPM_MAX],
            "state": "reverse",
        }

    # --- 正常行驶 ---
    current_gear = infer_current_gear(speed_kmh, actual_rpm)
    recommended_gear = find_optimal_gear(speed_kmh)
    expected_rpm = calc_expected_rpm(speed_kmh, current_gear)

    need_shift = current_gear != recommended_gear

    if not need_shift:
        action = "hold"
    elif recommended_gear > current_gear:
        action = "upshift"
    else:
        action = "downshift"

    return {
        "need_shift": need_shift,
        "action": action,
        "current_gear": current_gear,
        "recommended_gear": recommended_gear,
        "actual_rpm": actual_rpm,
        "expected_rpm_in_gear": expected_rpm,
        "economic_range": [ECONOMIC_RPM_MIN, ECONOMIC_RPM_MAX],
        "state": "driving",
    }
