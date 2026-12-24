# -*- coding: utf-8 -*-
"""
Jetson Nano 40Pin 实体按键、LED 与有源蜂鸣器封装（BOARD 物理引脚编号）
"""


class NanoAlertIO:
    """管理 Jetson 实体按键、指示灯与有源蜂鸣器（未接 GPIO 时静默退化）。"""

    def __init__(self, cfg):
        self.enabled = bool(cfg.USE_PHYSICAL_GPIO)
        self.cfg = cfg
        self._gpio = None
        self._prev_start = 1
        self._prev_pause = 1

        if self.enabled:
            import Jetson.GPIO as GPIO

            self._gpio = GPIO
            GPIO.setmode(GPIO.BOARD)
            GPIO.setup(cfg.PIN_KEY_START, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.setup(cfg.PIN_KEY_PAUSE, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.setup(cfg.PIN_LED, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(cfg.PIN_BUZZER, GPIO.OUT, initial=GPIO.LOW)

    def poll_buttons(self):
        """返回 (start_pressed, pause_pressed) 下降沿事件。"""
        if not self.enabled:
            return False, False
        s_now = self._gpio.input(self.cfg.PIN_KEY_START)
        p_now = self._gpio.input(self.cfg.PIN_KEY_PAUSE)
        s_edge = (self._prev_start == 1 and s_now == 0)
        p_edge = (self._prev_pause == 1 and p_now == 0)
        self._prev_start = s_now
        self._prev_pause = p_now
        return s_edge, p_edge

    def set_alert(self, active):
        """设置声光锁定报警状态。"""
        if self.enabled:
            lvl = self._gpio.HIGH if active else self._gpio.LOW
            self._gpio.output(self.cfg.PIN_LED, lvl)
            self._gpio.output(self.cfg.PIN_BUZZER, lvl)

    def close(self):
        if self.enabled and self._gpio is not None:
            self.set_alert(False)
            self._gpio.cleanup()
