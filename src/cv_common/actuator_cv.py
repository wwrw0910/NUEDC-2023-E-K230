# -*- coding: utf-8 -*-
"""
Linux 边缘主机（Jetson Nano / 树莓派）双云台执行器通用抽象层

支持三种模式：
1. "mock"       : 纯软件仿真（无硬件云台时验证视觉与 PID 算法）
2. "pca9685"    : 通过 I2C 直控 PCA9685 16 路舵机驱动板（无需 STM32）
3. "serial_mcu" : 通过串口向下位机 STM32 发送双云台角度帧
"""

from vision_cv import clamp


class DualGimbalActuator:
    """双云台统一执行器基类（红光目标云台 + 绿光追踪云台）。"""

    def __init__(self, max_yaw=32.0, max_pitch=25.0):
        self.max_yaw = float(max_yaw)
        self.max_pitch = float(max_pitch)
        self.red_angles = [0.0, 0.0]
        self.green_angles = [0.0, 0.0]
        self.paused = False

    def set_red(self, yaw_deg, pitch_deg):
        if self.paused:
            return
        self.red_angles[0] = clamp(float(yaw_deg), -self.max_yaw, self.max_yaw)
        self.red_angles[1] = clamp(float(pitch_deg), -self.max_pitch, self.max_pitch)
        self._apply()

    def set_green(self, yaw_deg, pitch_deg):
        if self.paused:
            return
        self.green_angles[0] = clamp(float(yaw_deg), -self.max_yaw, self.max_yaw)
        self.green_angles[1] = clamp(float(pitch_deg), -self.max_pitch, self.max_pitch)
        self._apply()

    def pause_all(self, paused=True):
        self.paused = bool(paused)
        self._apply()

    def _apply(self):
        raise NotImplementedError

    def close(self):
        pass


class MockActuator(DualGimbalActuator):
    """纯软件仿真执行器。"""

    def _apply(self):
        pass


class PCA9685Actuator(DualGimbalActuator):
    """使用 Adafruit ServoKit 通过 I2C 控制 PCA9685 上的 4 路 PWM 舵机（支持 180°/270°）。"""

    def __init__(self, cfg):
        super().__init__(cfg.MAX_YAW_DEG, cfg.MAX_PITCH_DEG)
        from adafruit_servokit import ServoKit

        self.kit = ServoKit(channels=16)
        self.cfg = cfg
        self.actuation_range = float(getattr(cfg, "SERVO_RANGE_DEG", 180.0))
        self.channels = {
            "red_yaw": cfg.PCA_CH_RED_YAW,
            "red_pitch": cfg.PCA_CH_RED_PITCH,
            "green_yaw": cfg.PCA_CH_GREEN_YAW,
            "green_pitch": cfg.PCA_CH_GREEN_PITCH,
        }
        for ch in self.channels.values():
            self.kit.servo[ch].set_pulse_width_range(
                cfg.SERVO_MIN_PULSE_US, cfg.SERVO_MAX_PULSE_US
            )
            self.kit.servo[ch].actuation_range = self.actuation_range
        self._apply()

    def _write_axis(self, name, rel_deg):
        abs_deg = self.cfg.SERVO_ZERO_DEG[name] + self.cfg.SERVO_DIR[name] * rel_deg
        self.kit.servo[self.channels[name]].angle = clamp(abs_deg, 0.0, self.actuation_range)

    def _apply(self):
        self._write_axis("red_yaw", self.red_angles[0])
        self._write_axis("red_pitch", self.red_angles[1])
        self._write_axis("green_yaw", self.green_angles[0])
        self._write_axis("green_pitch", self.green_angles[1])


class SerialMCUActuator(DualGimbalActuator):
    """
    通过串口向实验室现成 STM32 下位机发送双云台目标角度（单位：0.01 度整数）。
    帧格式：#A,<ryaw*100>,<rpitch*100>,<gyaw*100>,<gpitch*100>,<paused>!\n
    """

    def __init__(self, port="/dev/ttyUSB0", baud=115200, max_yaw=32.0, max_pitch=25.0):
        super().__init__(max_yaw, max_pitch)
        import serial

        self.ser = serial.Serial(port, baud, timeout=0)

    def format_frame(self):
        ry = int(round(self.red_angles[0] * 100))
        rp = int(round(self.red_angles[1] * 100))
        gy = int(round(self.green_angles[0] * 100))
        gp = int(round(self.green_angles[1] * 100))
        p_flag = 1 if self.paused else 0
        return f"#A,{ry},{rp},{gy},{gp},{p_flag}!\n"

    def _apply(self):
        self.ser.write(self.format_frame().encode("ascii"))

    def close(self):
        try:
            self.ser.close()
        except Exception:
            pass


def create_actuator(cfg):
    """工厂函数：按配置创建对应执行器。"""
    t = cfg.ACTUATOR_TYPE
    if t == "mock":
        return MockActuator(cfg.MAX_YAW_DEG, cfg.MAX_PITCH_DEG)
    if t == "pca9685":
        return PCA9685Actuator(cfg)
    if t == "serial_mcu":
        return SerialMCUActuator(cfg.SERIAL_PORT, cfg.SERIAL_BAUD, cfg.MAX_YAW_DEG, cfg.MAX_PITCH_DEG)
    raise ValueError(f"未知 ACTUATOR_TYPE: {t}")
