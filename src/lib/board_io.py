# -*- coding: utf-8 -*-
"""
CanMV-K230 板级外设统一驱动模块（FPIOA、UART、消抖按键、LED、有源蜂鸣器）
同时适配 01Studio CanMV K230 与 立创·庐山派 K230-CanMV。
"""

import time
from machine import FPIOA, Pin, UART


# 串口编号到 FPIOA 功能枚举与 UART ID 的统一映射表（消除重复分支）
_UART_TABLE = {
    1: (UART.UART1, FPIOA.UART1_TXD, FPIOA.UART1_RXD),
    2: (UART.UART2, FPIOA.UART2_TXD, FPIOA.UART2_RXD),
    3: (UART.UART3, FPIOA.UART3_TXD, FPIOA.UART3_RXD),
    4: (UART.UART4, FPIOA.UART4_TXD, FPIOA.UART4_RXD),
}


def init_uart(uart_num, tx_pin, rx_pin, baudrate=115200):
    """
    通过 FPIOA 绑定指定 GPIO 为串口并初始化 UART 对象。
    注意：UART0 被系统控制台占用，uart_num 请使用 1/2/3/4。
    """
    if uart_num not in _UART_TABLE:
        raise ValueError("不支持的串口编号: {}，请使用 1~4".format(uart_num))

    uart_id, tx_func, rx_func = _UART_TABLE[uart_num]
    fpioa = FPIOA()
    fpioa.set_function(tx_pin, tx_func)
    fpioa.set_function(rx_pin, rx_func)

    return UART(
        uart_id,
        baudrate=baudrate,
        bits=UART.EIGHTBITS,
        parity=UART.PARITY_NONE,
        stop=UART.STOPBITS_ONE,
    )


def _bind_gpio(gpio_num):
    """通过 FPIOA 将物理引脚号映射为普通 GPIO 功能。"""
    fpioa = FPIOA()
    func_name = "GPIO{}".format(gpio_num)
    if not hasattr(FPIOA, func_name):
        raise ValueError("FPIOA 中找不到功能名: {}".format(func_name))
    fpioa.set_function(gpio_num, getattr(FPIOA, func_name))


class DebouncedButton:
    """
    非阻塞消抖按键（默认内部上拉：按键接在 GPIO 与 GND 之间，按下读 0）。
    在 30Hz 视觉控制循环中调用 pressed_edge() 不会阻塞主循环。
    """

    def __init__(self, gpio_num, active_low=True, debounce_ms=30):
        _bind_gpio(gpio_num)
        pull = Pin.PULL_UP if active_low else Pin.PULL_DOWN
        self.pin = Pin(gpio_num, Pin.IN, pull)
        self.active_val = 0 if active_low else 1
        self.debounce_ms = debounce_ms
        self._last_raw = self.pin.value()
        self._stable_state = self._last_raw
        self._last_change_ms = time.ticks_ms()

    def pressed_edge(self):
        """
        检测一次有效的“按下”沿触发事件。
        仅在确认按下瞬间返回 True 一次，松手或长按不重复触发。
        """
        now = time.ticks_ms()
        raw = self.pin.value()
        if raw != self._last_raw:
            self._last_raw = raw
            self._last_change_ms = now

        if time.ticks_diff(now, self._last_change_ms) >= self.debounce_ms:
            if raw != self._stable_state:
                self._stable_state = raw
                if raw == self.active_val:
                    return True
        return False

    def is_pressed(self):
        """查询当前是否处于按下状态。"""
        return self._stable_state == self.active_val


class OutputPin:
    """通用数字输出引脚封装（用于 LED 指示灯、有源蜂鸣器）。"""

    def __init__(self, gpio_num, active_high=True):
        _bind_gpio(gpio_num)
        self.pin = Pin(gpio_num, Pin.OUT)
        self.active_high = active_high
        self._state = False
        self.off()

    def set(self, enabled):
        """设置开关状态：True=开启，False=关闭。"""
        self._state = bool(enabled)
        level = 1 if (self._state == self.active_high) else 0
        self.pin.value(level)

    def on(self):
        self.set(True)

    def off(self):
        self.set(False)

    def toggle(self):
        self.set(not self._state)
