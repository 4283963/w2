"""车辆换挡提醒服务配置"""

# 轮胎参数
TIRE_DIAMETER_MM = 650

# 主减速比
FINAL_DRIVE = 4.1

# 各挡位传动比 (1挡 ~ 5挡)
GEAR_RATIOS = {
    1: 3.5,
    2: 2.1,
    3: 1.4,
    4: 1.0,
    5: 0.8,
}

# 经济转速区间 (rpm)
ECONOMIC_RPM_MIN = 1800
ECONOMIC_RPM_MAX = 2800

# 挡位数量
MAX_GEAR = max(GEAR_RATIOS.keys())
MIN_GEAR = min(GEAR_RATIOS.keys())

# ===================== 油耗模拟器参数 =====================

# 发动机排量 (L)
ENGINE_DISPLACEMENT_L = 1.6

# 怠速瞬时油耗 (L/h) —— 800 rpm 时的基准
IDLE_FUEL_RATE = 0.8

# 二次项系数 —— 控制油耗随转速上升的陡峭程度
FUEL_QUADRATIC_COEFF = 0.35

# 经济转速区间内的效率奖励系数 (0~1)
# 经济区间内油耗 = 计算值 × (1 - ECONOMY_BONUS)
ECONOMY_BONUS = 0.12

# 怠速转速 (rpm) —— 用于归一化
IDLE_RPM = 800.0
