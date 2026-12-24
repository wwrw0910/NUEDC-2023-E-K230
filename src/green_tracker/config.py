# -*- coding: utf-8 -*-
"""
绿光自动追踪系统配置文件（2023 电赛 E 题发挥部分 1~2）
"""

# ================= 1. 硬件引脚与串口配置 =================
UART_X_NUM = 2
UART_X_TX_PIN = 11
UART_X_RX_PIN = 12
MOTOR_X_ADDR = 1

UART_Y_NUM = 1
UART_Y_TX_PIN = 3
UART_Y_RX_PIN = 4
MOTOR_Y_ADDR = 2

UART_BAUDRATE = 115200

# 按键、LED 与有源蜂鸣器
PIN_KEY_START = 21   # 启动追踪 / 暂停恢复按键（低电平有效，接 GND）
PIN_KEY_PAUSE = 22   # 紧急制动暂停按键（低电平有效，接 GND）
PIN_LED = 52         # 锁定声光提示 LED
PIN_BUZZER = 42      # 有源蜂鸣器模块信号脚（3.3V 高电平触发）
BUZZER_ACTIVE_HIGH = True

# ================= 2. 电机与云台机械参数 =================
MICROSTEP = 16       # 若电机设为 32 细分请同步改为 32
GEAR_RATIO = 1.0
DIR_X_INVERT = False # 若发现追红点时 X 轴反向跑飞，改为 True
DIR_Y_INVERT = False # 若发现追红点时 Y 轴反向跑飞，改为 True

MAX_YAW_DEG = 35.0   # 绿光允许偏置在红光两侧，横向视野偏转角放宽到 35 度
MAX_PITCH_DEG = 25.0

TRACK_SPEED_RPM = 150 # 追求 2 秒内快速追上红光，转速设高一些
TRACK_ACC = 0         # 闭环追踪时加速度设 0，减少驱动器内部梯形滤波滞后

# ================= 3. 随动摄像头与光斑 LAB 阈值 =================
CAM_WIDTH = 320
CAM_HEIGHT = 240
CAM_FPS = 30
SENSOR_ID = 2
CAM_EXPOSURE_US = 1800  # 必须压低曝光，防止白屏和激光斑过曝泛白！
DISPLAY_MODE = "VIRT_IDE"  # 调试用 "VIRT_IDE"，脱机验收改 "VIRT_OFFLINE"

# 请通过 test3_camera_laser_blob.py 实测并填入以下阈值
RED_THRESHOLD = [(30, 100, 20, 127, -20, 80)]
GREEN_THRESHOLD = [(30, 100, -128, -18, -20, 80)]
BLOB_MIN_PIXELS = 3
MAX_JUMP_PX = 90        # 单帧允许的最大跳变像素，超出视为反光噪点
MAX_LOST_FRAMES = 5     # 红光被黑胶带轻微吸收时短暂保持跟踪的帧数上限

# 绿光光斑在随动摄像头画面中的参考位置（若与红光完全重叠合并导致绿斑暂时消失，自动以此兜底）
GREEN_REF_PX = (160, 120)

# ================= 4. 二维视觉 PID 调参参数 =================
# 物理含义：像素误差 * K => 本帧叠加到目标角度的增量（度）
KP_X = 0.055
KI_X = 0.002
KD_X = 0.015

KP_Y = 0.055
KI_Y = 0.002
KD_Y = 0.015

DEADBAND_PX = 2.5       # 像素偏差 <= 2.5px 视为已对准，消除微小抖动
INTEGRAL_LIMIT = 40.0   # 积分限幅（防超调）
STEP_OUT_LIMIT_DEG = 4.0  # 单帧最大允许调整角度（度），防视觉延迟导致的剧烈过冲

# ================= 5. 锁定声光报警判定条件 =================
LOCK_DIST_PX = 12.0     # 两光斑中心距小于此像素值视为进入 3cm 范围内（按实际视角可微调）
LOCK_FRAMES_REQUIRED = 6  # 连续满足多少帧后触发连续声光报警
