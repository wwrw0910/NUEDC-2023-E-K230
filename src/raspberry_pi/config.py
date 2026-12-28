# -*- coding: utf-8 -*-
"""
树莓派（Raspberry Pi 3B+ / 4B / 5）单板毕设方案配置文件
支持树莓派官方 CSI 排线摄像头（Picamera2）与免驱 USB 摄像头；
支持无硬件仿真 / PCA9685 I2C 舵机驱动板 / 串口联动 STM32 下位机。
"""

# ================= 1. 摄像头配置 =================
# CAMERA_TYPE 可选:
#   "picam2" : 树莓派官方 CSI 排线摄像头（OV5647 / IMX219 / IMX708）
#   "usb"    : 普通免驱 USB 摄像头
#   "oakd"   : Luxonis OAK-D / OAK-D Pro W 双目深度相机（通过 depthai 读取中间 RGB 镜头）
CAMERA_TYPE = "oakd"
USB_CAM_INDEX = 0

FRAME_WIDTH = 640
FRAME_HEIGHT = 480
FRAME_FPS = 30

# 画面翻转与曝光控制（设 MANUAL_EXPOSURE_US = None 则使用自动曝光）
PI_HFLIP = False
PI_VFLIP = False
MANUAL_EXPOSURE_US = 8000     # 单位：微秒（调低曝光防激光过曝，例如 3000 ~ 15000）
MANUAL_GAIN = 1.5
OAKD_ISO = 400
USB_EXPOSURE = -7

# 无显示器脱机自启动时设为 False（避免 cv2.imshow 无桌面报错）
SHOW_GUI = True

# ================= 2. 云台执行器模式选择 =================
# ACTUATOR_TYPE 可选:
#   "mock"       : 纯软件仿真（先不接云台调通视觉识别）
#   "pca9685"    : 树莓派 I2C (Pin 3/5) 直控 PCA9685 舵机驱动板（无需 STM32，推荐！）
#   "serial_mcu" : 树莓派串口连接实验室现成 STM32 下位机
ACTUATOR_TYPE = "mock"
SIMULATE_MOCK_LASERS = True   # mock 模式下在画面中投影虚拟红绿激光斑，无云台也能看完整跟踪动画

# --- PCA9685 通道与舵机零位配置（当前默认适配 WHEELTEC S20F 270° 数字舵机） ---
PCA_CH_RED_YAW = 0
PCA_CH_RED_PITCH = 1
PCA_CH_GREEN_YAW = 2
PCA_CH_GREEN_PITCH = 3

# 270° 舵机量程设为 270.0（中位 135.0°）；若换成普通 180° 舵机则改为 180.0（中位 90.0°）
SERVO_RANGE_DEG = 270.0
SERVO_ZERO_DEG = {
    "red_yaw": 135.0,
    "red_pitch": 135.0,
    "green_yaw": 135.0,
    "green_pitch": 135.0,
}
SERVO_DIR = {
    "red_yaw": 1.0,
    "red_pitch": 1.0,
    "green_yaw": 1.0,
    "green_pitch": 1.0,
}
SERVO_MIN_PULSE_US = 500
SERVO_MAX_PULSE_US = 2500

# --- 串口连接 STM32 配置 ---
# 用 USB转TTL 模块接 "/dev/ttyUSB0"；用树莓派 40Pin Pin8/Pin10 硬串口填 "/dev/serial0"
SERIAL_PORT = "/dev/serial0"
SERIAL_BAUD = 115200

# ================= 3. 树莓派 GPIO 配置（注意：gpiozero 使用 BCM 编号！） =================
USE_PHYSICAL_GPIO = False
BCM_KEY_START = 17         # 物理引脚 Pin 11（另一端接 Pin 9 GND）
BCM_KEY_PAUSE = 27         # 物理引脚 Pin 13（另一端接 Pin 14 GND）
BCM_LED = 22               # 物理引脚 Pin 15（正极串 330Ω 电阻接 Pin 15，负极接 GND）
BCM_BUZZER = 23            # 物理引脚 Pin 16（有源蜂鸣器 I/O）

# ================= 4. 场地几何与四点标定参数 =================
SCREEN_DIST_M = 1.00
SQUARE_HALF_M = 0.25
MAX_YAW_DEG = 32.0
MAX_PITCH_DEG = 25.0

CAL_SCREEN_PIXELS = [
    (120, 40),
    (520, 40),
    (520, 440),
    (120, 440),
]

# ================= 5. LAB 视觉阈值（由 tune_and_calibrate.py 保存） =================
THRESHOLD_FILE = "thresholds.json"

DEFAULT_THRESHOLDS = {
    "red_lower": [60, 145, 130],
    "red_upper": [255, 255, 255],
    "green_lower": [60, 0, 110],
    "green_upper": [255, 110, 255],
    "bright_lower": [210, 0, 0],
    "bright_upper": [255, 255, 255],
}

MIN_A4_AREA_PX = 2500
MAX_A4_AREA_PX = 180000
INTERP_STEPS_PER_EDGE = 60
INTERP_INTERVAL_S = 0.08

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

LOCK_DIST_PX = 16.0
LOCK_FRAMES_REQUIRED = 6
MAX_LOST_FRAMES = 5
