# -*- coding: utf-8 -*-
"""
张大头 Emm42_V5.0 闭环步进电机串口驱动与二维云台运动学模块（CanMV-K230）

协议前提（请在电机背面小屏幕确认）：
1. Protocol = Custom（自定义协议）
2. Checksum = 0x6B（固定校验字节）
3. Baudrate = 115200
4. MStep    = 16（默认 3200 脉冲/圈，若修改细分请同步修改 config.py 中的 MICROSTEP）
"""

import math
import time


def clamp(val, lo, hi):
    """将数值限制在 [lo, hi] 区间内。"""
    if val < lo:
        return lo
    if val > hi:
        return hi
    return val


class EmmV5Motor:
    """单台张大头 Emm_V5.0 闭环步进电机串口控制类。"""

    def __init__(self, uart, addr=1, microstep=16, gear_ratio=1.0, invert=False, checksum=0x6B):
        self.uart = uart
        self.addr = addr & 0xFF
        self.microstep = microstep
        self.gear_ratio = gear_ratio
        self.invert = invert
        self.checksum = checksum & 0xFF
        # 1.8度两相步进电机每圈 200 个整步
        self.pulses_per_rev = 200.0 * float(microstep) * float(gear_ratio)

    def _drain_rx(self):
        """清空串口接收缓冲区中残留的旧应答字节，防止堆积。"""
        while self.uart.any():
            self.uart.read()

    def _send(self, frame, drain_before=True):
        """发送字节帧。"""
        if drain_before:
            self._drain_rx()
        self.uart.write(bytes(frame))

    def enable(self, state=True):
        """
        使能/失能电机（0xF3）。
        state=True  -> 锁轴（上电默认一般已锁轴）
        state=False -> 松轴（可用手转动电机轴）
        """
        en_byte = 0x01 if state else 0x00
        frame = [self.addr, 0xF3, 0xAB, en_byte, 0x00, self.checksum]
        self._send(frame)

    def zero_position(self):
        """将当前机械位置清零，设置为绝对坐标原点 (0x0A)。"""
        frame = [self.addr, 0x0A, 0x6D, self.checksum]
        self._send(frame)

    def stop_now(self):
        """立即停止/紧急刹车 (0xFE)，用于赛题暂停键急停。"""
        frame = [self.addr, 0xFE, 0x98, 0x00, self.checksum]
        self._send(frame)

    def angle_to_pulses(self, angle_deg):
        """将角度（度）换算为驱动器脉冲数（非负整数）。"""
        return int(round(abs(angle_deg) / 360.0 * self.pulses_per_rev))

    def move_to_angle(self, angle_deg, speed_rpm=120, acc=20, absolute=True, sync=False):
        """
        控制电机转动到指定角度 (0xFD 位置模式，13 字节帧)。

        参数:
            angle_deg : 目标角度（单位：度，正负号代表两个方向）
            speed_rpm : 最大运行转速（RPM）
            acc       : 加速度档位（0~255，0 表示不用梯形曲线立即响应）
            absolute  : True=绝对位置模式（以 zero_position 原点为基准），False=相对位置模式
            sync      : False=收到立即执行，True=缓存等待 0xFF 多机同步指令
        """
        # 结合 invert 开关计算方向字节：0x00 正向 (CW)，0x01 反向 (CCW)
        is_negative = angle_deg < 0
        if self.invert:
            is_negative = not is_negative
        dir_byte = 0x01 if is_negative else 0x00

        pulses = self.angle_to_pulses(angle_deg)
        speed = int(clamp(speed_rpm, 1, 3000))
        acc_byte = int(clamp(acc, 0, 255)) & 0xFF
        mode_byte = 0x01 if absolute else 0x00
        sync_byte = 0x01 if sync else 0x00

        frame = [
            self.addr,
            0xFD,
            dir_byte,
            (speed >> 8) & 0xFF,
            speed & 0xFF,
            acc_byte,
            (pulses >> 24) & 0xFF,
            (pulses >> 16) & 0xFF,
            (pulses >> 8) & 0xFF,
            pulses & 0xFF,
            mode_byte,
            sync_byte,
            self.checksum,
        ]
        self._send(frame)

    def set_speed(self, speed_rpm, acc=10, sync=False):
        """
        速度模式控制 (0xF6，8 字节帧)。
        speed_rpm 可正可负，0 表示平滑减速停止。
        """
        is_negative = speed_rpm < 0
        if self.invert:
            is_negative = not is_negative
        dir_byte = 0x01 if is_negative else 0x00

        speed = int(clamp(abs(speed_rpm), 0, 3000))
        acc_byte = int(clamp(acc, 0, 255)) & 0xFF
        sync_byte = 0x01 if sync else 0x00

        frame = [
            self.addr,
            0xF6,
            dir_byte,
            (speed >> 8) & 0xFF,
            speed & 0xFF,
            acc_byte,
            sync_byte,
            self.checksum,
        ]
        self._send(frame)

    def read_position_deg(self, timeout_ms=30):
        """
        查询电机当前实时角度 (0x36)。
        返回: 浮点数角度（单位：度），读取超时返回 None。
        """
        frame = [self.addr, 0x36, self.checksum]
        self._send(frame, drain_before=True)

        deadline = time.ticks_add(time.ticks_ms(), timeout_ms)
        buf = bytearray()
        while time.ticks_diff(deadline, time.ticks_ms()) > 0:
            if self.uart.any():
                chunk = self.uart.read()
                if chunk:
                    buf.extend(chunk)
                    if len(buf) >= 8:
                        break
            time.sleep_ms(1)

        if len(buf) < 8 or buf[0] != self.addr or buf[1] != 0x36:
            return None

        sign = -1.0 if buf[2] == 0x01 else 1.0
        raw_pos = (buf[3] << 24) | (buf[4] << 16) | (buf[5] << 8) | buf[6]
        # Emm_V5 0x36 返回值中 65536 对应一圈 360 度
        deg = sign * (raw_pos * 360.0 / 65536.0)
        return -deg if self.invert else deg


class Gimbal2D:
    """两自由度云台控制封装（带软件安全限位与空间几何逆解）。"""

    def __init__(self, motor_x, motor_y, max_yaw_deg=28.0, max_pitch_deg=25.0):
        self.motor_x = motor_x
        self.motor_y = motor_y
        self.max_yaw_deg = float(max_yaw_deg)
        self.max_pitch_deg = float(max_pitch_deg)
        self.cur_yaw = 0.0
        self.cur_pitch = 0.0

    def enable_all(self, state=True):
        """同时使能或释放 X/Y 两轴电机。"""
        self.motor_x.enable(state)
        self.motor_y.enable(state)

    def zero_all(self):
        """将当前指向设为云台零点 (0°, 0°)。"""
        self.motor_x.zero_position()
        self.motor_y.zero_position()
        self.cur_yaw = 0.0
        self.cur_pitch = 0.0

    def stop_all(self):
        """两轴同时急停制动。"""
        self.motor_x.stop_now()
        self.motor_y.stop_now()

    def move_to(self, yaw_deg, pitch_deg, speed_rpm=120, acc=20):
        """移动云台到指定绝对角度（自动执行安全限位）。"""
        safe_yaw = clamp(yaw_deg, -self.max_yaw_deg, self.max_yaw_deg)
        safe_pitch = clamp(pitch_deg, -self.max_pitch_deg, self.max_pitch_deg)
        self.motor_x.move_to_angle(safe_yaw, speed_rpm=speed_rpm, acc=acc, absolute=True)
        self.motor_y.move_to_angle(safe_pitch, speed_rpm=speed_rpm, acc=acc, absolute=True)
        self.cur_yaw = safe_yaw
        self.cur_pitch = safe_pitch

    def screen_xy_to_angles(self, x_m, y_m, dist_m=1.0, offset_yaw=0.0, offset_pitch=0.0):
        """
        三维三角函数云台逆运动学：
        将屏幕物理坐标 (x_m, y_m) [单位：米，以屏幕中心原点为 (0,0)，右正上正]
        换算为云台偏航角 yaw_deg 和俯仰角 pitch_deg（单位：度）。
        """
        yaw_rad = math.atan2(x_m, dist_m)
        horiz_dist = math.sqrt(x_m * x_m + dist_m * dist_m)
        pitch_rad = math.atan2(y_m, horiz_dist)
        return (
            math.degrees(yaw_rad) + offset_yaw,
            math.degrees(pitch_rad) + offset_pitch,
        )

    def move_to_screen_xy(self, x_m, y_m, dist_m=1.0, offset_yaw=0.0, offset_pitch=0.0, speed_rpm=120, acc=20):
        """直接将激光打向屏幕指定物理坐标 (x_m, y_m)。"""
        yaw_deg, pitch_deg = self.screen_xy_to_angles(x_m, y_m, dist_m, offset_yaw, offset_pitch)
        self.move_to(yaw_deg, pitch_deg, speed_rpm=speed_rpm, acc=acc)
