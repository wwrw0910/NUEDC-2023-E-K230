# -*- coding: utf-8 -*-
"""
【分步测试 1】按键、LED 指示灯与有源蜂鸣器接线验证
使用方式：在 CanMV IDE 中打开本文件并直接点击运行（无需拷贝其他文件）。
"""

import os
import time
from machine import FPIOA, Pin

# ================= 请按实际接线修改下方 GPIO 编号 =================
PIN_KEY_START = 21   # 模式/启动按键（另一端接 GND）
PIN_KEY_PAUSE = 22   # 紧急暂停按键（另一端接 GND）
PIN_LED = 52         # 指示灯（01Studio 板载蓝灯为 GPIO52）
PIN_BUZZER = 42      # 有源蜂鸣器信号脚（仅绿光板需要，红光板可忽略）
USE_BUZZER = True    # 测试红光板时可改为 False
# ===============================================================

fpioa = FPIOA()
fpioa.set_function(PIN_KEY_START, getattr(FPIOA, "GPIO{}".format(PIN_KEY_START)))
fpioa.set_function(PIN_KEY_PAUSE, getattr(FPIOA, "GPIO{}".format(PIN_KEY_PAUSE)))
fpioa.set_function(PIN_LED, getattr(FPIOA, "GPIO{}".format(PIN_LED)))

key_start = Pin(PIN_KEY_START, Pin.IN, Pin.PULL_UP)
key_pause = Pin(PIN_KEY_PAUSE, Pin.IN, Pin.PULL_UP)
led = Pin(PIN_LED, Pin.OUT)
led.value(0)

buzzer = None
if USE_BUZZER:
    fpioa.set_function(PIN_BUZZER, getattr(FPIOA, "GPIO{}".format(PIN_BUZZER)))
    buzzer = Pin(PIN_BUZZER, Pin.OUT)
    buzzer.value(0)

print("=== Test 1 开始：请按下 KEY_START 或 KEY_PAUSE 观察终端和声光反馈 ===")
led_state = 0

try:
    while True:
        if hasattr(os, "exitpoint"):
            os.exitpoint()

        # 检测启动键（按下为低电平 0）
        if key_start.value() == 0:
            time.sleep_ms(20)  # 软件消抖
            if key_start.value() == 0:
                led_state = 1 - led_state
                led.value(led_state)
                print("[PASS] KEY_START 按下！当前 LED =", led_state)
                while key_start.value() == 0:
                    time.sleep_ms(10)

        # 检测暂停键（按下为低电平 0）
        if key_pause.value() == 0:
            time.sleep_ms(20)
            if key_pause.value() == 0:
                print("[PASS] KEY_PAUSE 按下！")
                if buzzer is not None:
                    buzzer.value(1)
                    time.sleep_ms(150)
                    buzzer.value(0)
                while key_pause.value() == 0:
                    time.sleep_ms(10)

        time.sleep_ms(10)

except KeyboardInterrupt:
    print("测试结束")
finally:
    led.value(0)
    if buzzer is not None:
        buzzer.value(0)
