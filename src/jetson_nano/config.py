# -*- coding: utf-8 -*-
"""
Jetson Nano B01 单板方案总配置文件
只需修改本文件即可切换：摄像头类型、云台执行器类型、PWM角度标定、LAB阈值与PID参数。
"""

# ================= 1. 摄像头配置 =================
# CAMERA_TYPE 可选:
#   "usb" : 免驱 USB 摄像头（强烈推荐新手，即插即用）
#   "csi" : IMX219 等 MIPI CSI 排线摄像头（通过 nvarguscamerasrc 硬件管线接入）
CAMERA_TYPE = "usb"
USB_CAM_INDEX = 0
CSI_SENSOR_ID = 0
CSI_FLIP_METHOD = 0     # 若画面倒置可试 2 (旋转180度)

FRAME_WIDTH = 640
FRAME_HEIGHT = 480
FRAME_FPS = 30
USB_EXPOSURE = -7       # 部分 USB 摄像头支持设置手动低曝光；若不支持会自动忽略

# 无显示器脱机运行时设为 False（会关闭 cv2.imshow 桌面窗口，防止无桌面报错）
SHOW_GUI = True

# ================= 2. 云台执行器模式选择 =================
# ACTUATOR_TYPE 可选:
#   "mock"       : 纯软件仿真（无硬件云台时用于验证视觉与 PID 算法）
#   "pca9685"    : Jetson I2C 直连 PCA9685 16路舵机板驱动 4 个普通 PWM 舵机（推荐！）
#   "serial_mcu" : Jetson 串口连接实验室现成 STM32 下位机（由 STM32 控舵机/步进）
ACTUATOR_TYPE = "mock"

# --- 当 ACTUATOR_TYPE == "pca9685" 时的舵机通道与零位脉宽配置 ---
PCA_CH_RED_YAW = 0
PCA_CH_RED_PITCH = 1
PCA_CH_GREEN_YAW = 2
PCA_CH_GREEN_PITCH = 3

# 舵机中位角度（对应激光正对屏幕中心原点时的舵机角度）及方向系数 (+1 / -1)
SERVO_ZERO_DEG = {
    "red_yaw": 90.0,
    "red_pitch": 90.0,
    "green_yaw": 90.0,
    "green_pitch": 90.0,
}
SERVO_DIR = {
    "red_yaw": 1.0,
    "red_pitch": 1.0,
    "green_yaw": 1.0,
    "green_pitch": 1.0,
}
SERVO_MIN_PULSE_US = 500
SERVO_MAX_PULSE_US = 2500

# --- 当 ACTUATOR_TYPE == "serial_mcu" 时的串口配置 ---
# USB转TTL一般为 "/dev/ttyUSB0"；40Pin Pin8/Pin10 硬串口为 "/dev/ttyTHS1"
SERIAL_PORT = "/dev/ttyUSB0"
SERIAL_BAUD = 115200

# ================= 3. Jetson 40Pin GPIO 配置（BOARD 物理排针编号） =================
USE_PHYSICAL_GPIO = False  # 接上实体按键/蜂鸣器后改为 True；未接硬件时用键盘控制
PIN_KEY_START = 11         # 启动 / 恢复键（一端接 Pin 11，另一端接 Pin 9 GND）
PIN_KEY_PAUSE = 13         # 切模式 / 急停键（一端接 Pin 13，另一端接 Pin 14 GND）
PIN_LED = 15               # 锁定指示灯 LED
PIN_BUZZER = 16            # 3.3V 有源蜂鸣器（2秒锁定后连续鸣响）

# ================= 4. 场地几何与四点标定参数 =================
SCREEN_DIST_M = 1.00
SQUARE_HALF_M = 0.25
MAX_YAW_DEG = 32.0
MAX_PITCH_DEG = 25.0

# 屏幕 0.5m 正方形四个角点（左上->右上->右下->左下）在 640x480 画面中的像素坐标
# 运行 tune_and_calibrate.py 用鼠标依次点屏幕 4 角即可自动保存！
CAL_SCREEN_PIXELS = [
    (120, 40),
    (520, 40),
    (520, 440),
    (120, 440),
]

# ================= 5. LAB 视觉阈值（可用 tune_and_calibrate.py 自动保存覆盖） =================
# OpenCV LAB 范围均为 0~255 (其中 A=128、B=128 为中性灰)
THRESHOLD_FILE = "thresholds.json"

DEFAULT_THRESHOLDS = {
    "red_lower": [60, 145, 130],
    "red_upper": [255, 255, 255],
    "green_lower": [60, 0, 110],
    "green_upper": [255, 110, 255],
    "bright_lower": [210, 0, 0],
    "bright_upper": [255, 255, 255],
}

# A4 轮廓过滤与插补参数
MIN_A4_AREA_PX = 2500
MAX_A4_AREA_PX = 180000
INTERP_STEPS_PER_EDGE = 60
INTERP_INTERVAL_S = 0.08  # 240 步 * 0.08s = 19.2 秒（小于 30 秒限制）

# ================= 6. 绿光视觉伺服 PID 参数 =================
PID_KP_X = 0.045
PID_KI_X = 0.002
PID_KD_X = 0.015

PID_KP_Y = 0.045
PID_KI_Y = 0.002
PID_KD_Y = 0.015

DEADBAND_PX = 3.0
INTEGRAL_LIMIT = 40.0
STEP_OUT_LIMIT_DEG = 3.5

LOCK_DIST_PX = 16.0       # 640x480 下约对应 3cm 阈值，请按实际视野标定微调
LOCK_FRAMES_REQUIRED = 6
MAX_LOST_FRAMES = 5
