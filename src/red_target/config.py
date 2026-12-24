# -*- coding: utf-8 -*-
"""
红光目标控制系统配置文件（修改硬件引脚、标定参数、显示模式只需改本文件）
"""

# ================= 1. 硬件引脚与串口配置 =================
# X 轴（左右偏航 Yaw）连接 UART2；Y 轴（上下俯仰 Pitch）连接 UART1
UART_X_NUM = 2
UART_X_TX_PIN = 11
UART_X_RX_PIN = 12
MOTOR_X_ADDR = 1

UART_Y_NUM = 1
UART_Y_TX_PIN = 3
UART_Y_RX_PIN = 4
MOTOR_Y_ADDR = 2

UART_BAUDRATE = 115200

# 按键与指示灯 GPIO（物理引脚请结合开发板丝印/引脚查询工具核对）
PIN_KEY_START = 21   # 启动 / 恢复运行按键（低电平有效，接 GND）
PIN_KEY_PAUSE = 22   # 空闲时短按切换模式；运动中短按立即急停制动
PIN_LED = 52         # 状态指示灯（01Studio 板载蓝灯为 GPIO52）

# ================= 2. 电机与云台机械参数 =================
MICROSTEP = 16       # Emm_V5 屏幕菜单 MStep 参数（默认 16 => 3200 脉冲/圈）
GEAR_RATIO = 1.0     # 直连云台填 1.0；若加同步带减速箱请填实际减速比
DIR_X_INVERT = False # 若 test2 发现正角度向左转，改为 True
DIR_Y_INVERT = False # 若 test2 发现正角度向下转，改为 True

MAX_YAW_DEG = 28.0   # 水平软件限位（度）
MAX_PITCH_DEG = 25.0 # 垂直软件限位（度）

GIMBAL_SPEED_RPM = 100  # 插补运行时电机速度上限
GIMBAL_ACC = 20         # 电机加减速档位（0~255）

# ================= 3. 场地几何与四点标定参数 =================
SCREEN_DIST_M = 1.00    # 红光云台旋转中心到白屏的垂直距离（米）
SQUARE_HALF_M = 0.25    # 0.5m 正方形的半边长（米）
ORIGIN_OFFSET_YAW = 0.0 # 若上电零点未完全居中，可在此微调静态偏置（度）
ORIGIN_OFFSET_PITCH = 0.0

# 屏幕 0.5m 正方形四个角点（左上->右上->右下->左下）在摄像头画面中的像素坐标
# 请用 test5_calibrate_4points.py 结合 CanMV IDE 鼠标悬停读数后填入此处！
CAL_SCREEN_PIXELS = [
    (60, 20),    # 左上 TL 对应物理 (-0.25, +0.25) m
    (260, 20),   # 右上 TR 对应物理 (+0.25, +0.25) m
    (260, 220),  # 右下 BR 对应物理 (+0.25, -0.25) m
    (60, 220),   # 左下 BL 对应物理 (-0.25, -0.25) m
]

# ================= 4. 视觉与插补参数 =================
CAM_WIDTH = 320
CAM_HEIGHT = 240
CAM_FPS = 30
SENSOR_ID = 2           # 部分开发板如报错可改为 None 或 0
# 识别 A4 黑胶带矩形需要正常画面亮度，此处设 None 使用自动曝光（若环境过亮可手动设如 8000）
CAM_EXPOSURE_US = None

# 显示模式：调试时用 "VIRT_IDE"；脱机比赛验收用 "VIRT_OFFLINE"；接原厂屏幕用 "ST7701"
DISPLAY_MODE = "VIRT_IDE"

RECT_THRESHOLD = 15000     # 矩形边缘强度阈值
MIN_RECT_AREA = 1500       # A4 矩形最小像素面积
MAX_RECT_AREA = 45000      # A4 矩形最大像素面积（避免误框整块白屏）
A4_DETECT_MAX_FRAMES = 30  # 启动 A4 识别时最多等待的帧数

INTERP_STEPS_PER_EDGE = 60 # 每条边等分插补点数（4条边共 240 点）
INTERP_STEP_MS = 80        # 插补点发送周期（240 * 80ms = 19.2 秒，稳稳小于 30 秒要求）
DEFAULT_ARMED_MODE = 1     # 上电默认待命模式：1=复位原点，2=0.5m正方形，3=A4靶纸
