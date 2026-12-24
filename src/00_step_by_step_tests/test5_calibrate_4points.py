# -*- coding: utf-8 -*-
"""
【分步测试 5】红光系统四点标定与物理坐标检验辅助脚本
用途：
1. 先把红光手调/通电对准屏幕 0.5m 正方形中心原点 (0,0)，按顺序运行本脚本：
   脚本会依次把红光打到 0.5m 正方形的 4 个理论顶点：
   左上(-0.25, +0.25) -> 右上(+0.25, +0.25) -> 右下(+0.25, -0.25) -> 左下(-0.25, -0.25)
2. 请观察红光是否正好落在你用铅笔画的 4 个角上：
   - 如果整体偏大/偏小，说明云台距屏幕不是精确 1.00m，微调 SCREEN_DIST_M；
   - 如果整体向左/上偏，微调 ORIGIN_OFFSET_YAW / ORIGIN_OFFSET_PITCH。
3. 同时打开 CanMV IDE 图像预览，顺便记下屏幕 0.5m 正方形 4 个角点在画面中的像素坐标，
   填入 src/red_target/config.py 的 CAL_SCREEN_PIXELS！
"""

import math
import os
import time
from machine import FPIOA, UART
from media.sensor import Sensor, CAM_CHN_ID_0
from media.display import Display
from media.media import MediaManager

# ================= 配置参数（可先复制 test2 测好的方向） =================
UART_X_TX, UART_X_RX, ADDR_X = 11, 12, 1
UART_Y_TX, UART_Y_RX, ADDR_Y = 3, 4, 2
MICROSTEP = 16
DIR_X_INVERT = False
DIR_Y_INVERT = False

SCREEN_DIST_M = 1.00
SQUARE_HALF_M = 0.25
ORIGIN_OFFSET_YAW = 0.0
ORIGIN_OFFSET_PITCH = 0.0

WIDTH, HEIGHT = 320, 240
SENSOR_ID = 2
# ======================================================================


def send_emm_zero(uart, addr):
    uart.write(bytes([addr, 0x0A, 0x6D, 0x6B]))


def send_emm_pos(uart, addr, angle_deg, invert=False, speed_rpm=80, acc=20):
    neg = angle_deg < 0
    if invert:
        neg = not neg
    direction = 0x01 if neg else 0x00
    pulses = int(round(abs(angle_deg) / 360.0 * (200.0 * MICROSTEP)))
    frame = [
        addr, 0xFD, direction,
        (speed_rpm >> 8) & 0xFF, speed_rpm & 0xFF, acc & 0xFF,
        (pulses >> 24) & 0xFF, (pulses >> 16) & 0xFF,
        (pulses >> 8) & 0xFF, pulses & 0xFF,
        0x01, 0x00, 0x6B,
    ]
    while uart.any():
        uart.read()
    uart.write(bytes(frame))


def move_to_xy(uart_x, uart_y, x_m, y_m):
    yaw = math.degrees(math.atan2(x_m, SCREEN_DIST_M)) + ORIGIN_OFFSET_YAW
    pitch = math.degrees(math.atan2(y_m, math.sqrt(x_m * x_m + SCREEN_DIST_M * SCREEN_DIST_M))) + ORIGIN_OFFSET_PITCH
    send_emm_pos(uart_x, ADDR_X, yaw, invert=DIR_X_INVERT)
    send_emm_pos(uart_y, ADDR_Y, pitch, invert=DIR_Y_INVERT)
    print("打点物理坐标 ({:+.2f}, {:+.2f}) m -> 角度 ({:+.2f}°, {:+.2f}°)".format(x_m, y_m, yaw, pitch))


fpioa = FPIOA()
fpioa.set_function(UART_X_TX, FPIOA.UART2_TXD)
fpioa.set_function(UART_X_RX, FPIOA.UART2_RXD)
fpioa.set_function(UART_Y_TX, FPIOA.UART1_TXD)
fpioa.set_function(UART_Y_RX, FPIOA.UART1_RXD)
uart_x = UART(UART.UART2, baudrate=115200)
uart_y = UART(UART.UART1, baudrate=115200)

send_emm_zero(uart_x, ADDR_X)
send_emm_zero(uart_y, ADDR_Y)

sensor = Sensor(id=SENSOR_ID, width=WIDTH, height=HEIGHT, fps=30)
sensor.reset()
sensor.set_framesize(width=WIDTH, height=HEIGHT, chn=CAM_CHN_ID_0)
sensor.set_pixformat(Sensor.RGB565, chn=CAM_CHN_ID_0)
Display.init(Display.VIRT, width=WIDTH, height=HEIGHT, to_ide=True)
MediaManager.init()
sensor.run()

corners_m = [
    ("原点 Center", 0.0, 0.0),
    ("左上 TL", -SQUARE_HALF_M, +SQUARE_HALF_M),
    ("右上 TR", +SQUARE_HALF_M, +SQUARE_HALF_M),
    ("右下 BR", +SQUARE_HALF_M, -SQUARE_HALF_M),
    ("左下 BL", -SQUARE_HALF_M, -SQUARE_HALF_M),
]

try:
    idx = 0
    last_switch = time.ticks_ms()
    name, tx, ty = corners_m[idx]
    move_to_xy(uart_x, uart_y, tx, ty)

    while True:
        if hasattr(os, "exitpoint"):
            os.exitpoint()
        img = sensor.snapshot(chn=CAM_CHN_ID_0)
        # 在屏幕中心画个十字参照线，方便观察摄像头对准情况
        img.draw_cross(WIDTH // 2, HEIGHT // 2, color=(0, 255, 255), size=8)
        Display.show_image(img)

        # 每 4 秒自动切换到下一个标定角点，方便用尺子核对并记录 IDE 中的像素坐标
        if time.ticks_diff(time.ticks_ms(), last_switch) >= 4000:
            idx = (idx + 1) % len(corners_m)
            name, tx, ty = corners_m[idx]
            print("--- 切换到:", name)
            move_to_xy(uart_x, uart_y, tx, ty)
            last_switch = time.ticks_ms()

except KeyboardInterrupt:
    print("标定脚本停止")
finally:
    sensor.stop()
    Display.deinit()
    MediaManager.deinit()
