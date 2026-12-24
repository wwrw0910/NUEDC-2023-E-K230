# -*- coding: utf-8 -*-
"""
树莓派 40Pin 实体按键、LED 与有源蜂鸣器封装（基于 gpiozero，兼容 Pi 3B+/4B/5）
"""


class PiAlertIO:
    """管理树莓派实体按键（BCM 编号，默认内部上拉）、LED 与蜂鸣器。"""

    def __init__(self, cfg):
        self.enabled = bool(cfg.USE_PHYSICAL_GPIO)
        self._btn_start = None
        self._btn_pause = None
        self._led = None
        self._buzzer = None
        self._prev_start = False
        self._prev_pause = False

        if self.enabled:
            from gpiozero import Button, Buzzer, LED

            self._btn_start = Button(cfg.BCM_KEY_START, pull_up=True, bounce_time=0.03)
            self._btn_pause = Button(cfg.BCM_KEY_PAUSE, pull_up=True, bounce_time=0.03)
            self._led = LED(cfg.BCM_LED)
            self._buzzer = Buzzer(cfg.BCM_BUZZER)

    def poll_buttons(self):
        """返回 (start_pressed, pause_pressed) 按下沿触发信号。"""
        if not self.enabled:
            return False, False
        s_now = self._btn_start.is_pressed
        p_now = self._btn_pause.is_pressed
        s_edge = (not self._prev_start) and s_now
        p_edge = (not self._prev_pause) and p_now
        self._prev_start = s_now
        self._prev_pause = p_now
        return s_edge, p_edge

    def set_alert(self, active):
        """控制声光锁定提示开启或关闭。"""
        if not self.enabled:
            return
        if active:
            self._led.on()
            self._buzzer.on()
        else:
            self._led.off()
            self._buzzer.off()

    def close(self):
        if self.enabled:
            self.set_alert(False)
            for dev in (self._btn_start, self._btn_pause, self._led, self._buzzer):
                if dev is not None:
                    dev.close()
