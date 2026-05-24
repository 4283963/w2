"""API 接口层 —— 只负责路由和参数校验，不包含计算逻辑"""

from flask import Blueprint, request, jsonify
from app.core import (
    determine_shift_action,
    calc_all_gear_rpms,
    find_optimal_gear,
    calc_expected_rpm,
    calc_fuel_savings,
)

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/shift/check", methods=["POST"])
def check_shift():
    """
    接收车速和发动机转速数据，返回换挡建议 + 油耗对比。

    请求体 JSON:
        {
            "speed_kmh": float,     # 当前车速 (km/h)
            "engine_rpm": float,    # 当前发动机转速 (rpm)
        }

    响应 JSON:
        {
            "need_shift": bool,
            "action": "upshift" | "downshift" | "hold",
            "current_gear": int,
            "recommended_gear": int,
            "actual_rpm": float,
            "expected_rpm_in_gear": float,
            "economic_range": [min, max],
            "state": "driving" | "neutral" | "reverse" | "stationary",
            "fuel_comparison": {           # 仅在 driving + need_shift 时返回
                "current_fuel_rate": float,      # 不听从建议的瞬时油耗 (L/h)
                "recommended_fuel_rate": float,  # 听从建议后的瞬时油耗 (L/h)
                "savings_l_per_h": float,        # 每小时节油升数
                "savings_pct": float,            # 节油百分比 (%)
                "is_economical": bool,           # 听从建议后是否进入经济区间
            },
        }
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "请求体必须为 JSON"}), 400

    speed_kmh = data.get("speed_kmh")
    engine_rpm = data.get("engine_rpm")

    if speed_kmh is None or engine_rpm is None:
        return jsonify({"error": "缺少必需字段: speed_kmh, engine_rpm"}), 400

    try:
        speed_kmh = float(speed_kmh)
        engine_rpm = float(engine_rpm)
    except (TypeError, ValueError):
        return jsonify({"error": "speed_kmh 和 engine_rpm 必须为数字"}), 400

    if engine_rpm < 0:
        return jsonify({"error": "发动机转速不能为负数"}), 400

    result = determine_shift_action(speed_kmh, engine_rpm)

    # 垂直接入油耗对比：仅在正常行驶 + 需要换挡时计算
    if result["state"] == "driving" and result["need_shift"]:
        recommended_rpm = calc_expected_rpm(speed_kmh, result["recommended_gear"])
        fuel = calc_fuel_savings(engine_rpm, recommended_rpm)
        result["fuel_comparison"] = fuel
    else:
        result["fuel_comparison"] = None

    return jsonify(result)


@api_bp.route("/shift/gears", methods=["GET"])
def list_gear_rpms():
    """
    查看当前车速下各挡位的理论转速和对应瞬时油耗，用于调试。

    查询参数:
        speed_kmh: float  (必填)
    """
    from app.core import calc_instant_fuel_rate

    speed_str = request.args.get("speed_kmh")
    if speed_str is None:
        return jsonify({"error": "缺少查询参数: speed_kmh"}), 400

    try:
        speed_kmh = float(speed_str)
    except (TypeError, ValueError):
        return jsonify({"error": "speed_kmh 必须为数字"}), 400

    gear_rpms = calc_all_gear_rpms(speed_kmh)
    optimal = find_optimal_gear(speed_kmh)

    gear_details = {}
    for gear, rpm in gear_rpms.items():
        gear_details[str(gear)] = {
            "rpm": rpm,
            "fuel_rate_l_per_h": calc_instant_fuel_rate(rpm),
        }

    return jsonify({
        "speed_kmh": speed_kmh,
        "gears": gear_details,
        "recommended_gear": optimal,
    })
