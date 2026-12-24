# -*- coding: utf-8 -*-
"""
【分步测试 3】K230 摄像头低曝光设置与红/绿激光光斑 LAB 阈值拾取
操作步骤：
1. 运行本脚本，在 CanMV IDE 右侧画面观察是否套住红/绿光斑；
2. 若框不住或误识别背景：点击 IDE 菜单 [工具 -> 机器视觉 -> 阈值编辑器 -> 帧缓冲区]，
   拉动滑块让只有激光斑呈现纯白色，记下 6 个 LAB 数值并填回下方和 config.py。
"""

import os
import time
from media.sensor import Sensor, CAM_CHN_ID_0
from media.display import Display
from media.media import MediaManager

# ================= 调试参数 =================
WIDTH, HEIGHT = 320, 240
SENSOR_ID = 2         # 若报错可改为 None 或 0
EXPOSURE_US = 1800    # 低曝光值，背景越暗激光越纯（可试 800 ~ 5000）

# 示例 LAB 阈值：(L_min, L_max, A_min, A_max, B_min, B_max)
RED_THRESHOLD = [(30, 100, 20, 127, -20, 80)]
GREEN_THRESHOLD = [(30, 100, -128, -18, -20, 80)]
# ============================================

sensor = Sensor(id=SENSOR_ID, width=WIDTH, height=HEIGHT, fps=30)
sensor.reset()
sensor.set_framesize(width=WIDTH, height=HEIGHT, chn=CAM_CHN_ID_0)
sensor.set_pixformat(Sensor.RGB565, chn=CAM_CHN_ID_0)

Display.init(Display.VIRT, width=WIDTH, height=HEIGHT, to_ide=True)
MediaManager.init()
sensor.run()

# 尝试压低曝光与锁定增益/白平衡
try:
    if hasattr(sensor, "set_auto_gain"):
        sensor.set_auto_gain(False)
    if hasattr(sensor, "set_auto_whitebal"):
        sensor.set_auto_whitebal(False)
    if hasattr(sensor, "set_auto_exposure"):
        try:
            sensor.set_auto_exposure(False, exposure_us=EXPOSURE_US)
        except TypeError:
            sensor.set_auto_exposure(False)
            if hasattr(sensor, "set_exposure"):
                sensor.set_exposure(EXPOSURE_US)
except Exception as e:
    print("曝光配置提示:", e)

print("=== Test 3 开始：请用激光照射 1 米外的白屏 ===")

try:
    while True:
        if hasattr(os, "exitpoint"):
            os.exitpoint()
        img = sensor.snapshot(chn=CAM_CHN_ID_0)

        red_blobs = img.find_blobs(RED_THRESHOLD, pixels_threshold=3, area_threshold=3, merge=True)
        green_blobs = img.find_blobs(GREEN_THRESHOLD, pixels_threshold=3, area_threshold=3, merge=True)

        msg = []
        if red_blobs:
            rb = max(red_blobs, key=lambda b: b.pixels())
            img.draw_cross(rb.cx(), rb.cy(), color=(255, 0, 0), size=10, thickness=2)
            img.draw_rectangle(rb.rect(), color=(255, 0, 0), thickness=1)
            msg.append("R=({},{},px={})".format(rb.cx(), rb.cy(), rb.pixels()))

        if green_blobs:
            gb = max(green_blobs, key=lambda b: b.pixels())
            img.draw_cross(gb.cx(), gb.cy(), color=(0, 255, 0), size=10, thickness=2)
            img.draw_rectangle(gb.rect(), color=(0, 255, 0), thickness=1)
            msg.append("G=({},{},px={})".format(gb.cx(), gb.cy(), gb.pixels()))

        if msg:
            print(" | ".join(msg))
        Display.show_image(img)

except KeyboardInterrupt:
    print("测试停止")
finally:
    sensor.stop()
    Display.deinit()
    MediaManager.deinit()
