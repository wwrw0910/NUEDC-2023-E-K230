# -*- coding: utf-8 -*-
"""
【分步测试 2】张大头 Emm42_V5.0 串口直连与云台 X/Y 轴转向测试
使用前必查：
1. 电机屏幕菜单：Protocol=Custom, Checksum=0x6B, Baudrate=115200, MStep=16
2. 接线：X轴电机接 UART2(TX=11, RX=12)，Y轴电机接 UART1(TX=3, RX=4)，共地！
3. 先断开激光笔电源或确保电机轴有足够转动空间（本脚本只转 ±5 度，很安全）。
"""

import time
from machine import FPIOA, UART

# ================= 接线配置（与你实际接线一致） =================
UART_X_TX, UART_X_RX = 11, 12   # UART2 -> X轴电机 (Motor X)
UART_Y_TX, UART_Y_RX = 3, 4     # UART1 -> Y轴电机 (Motor Y)
ADDR_X = 1                      # X轴电机地址（若菜单没改，默认就是 1）
ADDR_Y = 2                      # Y轴电机地址（若没改成 2，请先临时改为 1 测试）
MICROSTEP = 16                  # 电机细分设置（默认 16 => 3200 脉冲/圈）
# ===============================================================


def send_emm_zero(uart, addr):
    """将当前位置设为零点 (0x0A)。"""
    uart.write(bytes([addr, 0x0A, 0x6D, 0x6B]))


def send_emm_pos(uart, addr, angle_deg, speed_rpm=60, acc=20):
    """发送绝对位置控制指令 (0xFD, 13字节)。"""
    direction = 0x01 if angle_deg < 0 else 0x00
    pulses = int(round(abs(angle_deg) / 360.0 * (200.0 * MICROSTEP)))
    frame = [
        addr, 0xFD, direction,
        (speed_rpm >> 8) & 0xFF, speed_rpm & 0xFF,
        acc & 0xFF,
        (pulses >> 24) & 0xFF, (pulses >> 16) & 0xFF,
        (pulses >> 8) & 0xFF, pulses & 0xFF,
        0x01,  # 绝对位置模式
        0x00,  # 立即执行
        0x6B,  # 固定校验字
    ]
    while uart.any():
        uart.read()
    uart.write(bytes(frame))
    time.sleep_ms(30)
    resp = uart.read()
    print("电机 addr={} 应答:".format(addr), resp)


fpioa = FPIOA()
fpioa.set_function(UART_X_TX, FPIOA.UART2_TXD)
fpioa.set_function(UART_X_RX, FPIOA.UART2_RXD)
fpioa.set_function(UART_Y_TX, FPIOA.UART1_TXD)
fpioa.set_function(UART_Y_RX, FPIOA.UART1_RXD)

uart_x = UART(UART.UART2, baudrate=115200, bits=UART.EIGHTBITS, parity=UART.PARITY_NONE, stop=UART.STOPBITS_ONE)
uart_y = UART(UART.UART1, baudrate=115200, bits=UART.EIGHTBITS, parity=UART.PARITY_NONE, stop=UART.STOPBITS_ONE)

print("=== Test 2 开始：先将当前位置设为 0° 原点 ===")
send_emm_zero(uart_x, ADDR_X)
send_emm_zero(uart_y, ADDR_Y)
time.sleep_ms(300)

print("1. 测试 X 轴（期望：正角度向右，负角度向左；若相反请在 config.py 设 DIR_X_INVERT=True）")
send_emm_pos(uart_x, ADDR_X, +5.0)
time.sleep_ms(1000)
send_emm_pos(uart_x, ADDR_X, -5.0)
time.sleep_ms(1000)
send_emm_pos(uart_x, ADDR_X, 0.0)
time.sleep_ms(800)

print("2. 测试 Y 轴（期望：正角度向上，负角度向下；若相反请在 config.py 设 DIR_Y_INVERT=True）")
send_emm_pos(uart_y, ADDR_Y, +5.0)
time.sleep_ms(1000)
send_emm_pos(uart_y, ADDR_Y, -5.0)
time.sleep_ms(1000)
send_emm_pos(uart_y, ADDR_Y, 0.0)
print("=== Test 2 结束 ===")
