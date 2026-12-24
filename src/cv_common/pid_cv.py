# -*- coding: utf-8 -*-
"""
离散二维视觉伺服 PID 控制器（Jetson Nano 与 树莓派共用）
"""

from vision_cv import clamp


class PIDController:
    """位置式离散 PID 控制器（带死区、积分限幅与单步角度增量限幅）。"""

    def __init__(self, kp, ki, kd, deadband=0.0, integral_limit=40.0, out_limit=3.5):
        self.kp = float(kp)
        self.ki = float(ki)
        self.kd = float(kd)
        self.deadband = float(deadband)
        self.integral_limit = float(integral_limit)
        self.out_limit = float(out_limit)
        self.integral = 0.0
        self.prev_error = 0.0
        self.has_prev = False

    def reset(self):
        self.integral = 0.0
        self.prev_error = 0.0
        self.has_prev = False

    def update(self, error):
        err = float(error)
        if abs(err) <= self.deadband:
            self.prev_error = err
            self.has_prev = True
            return 0.0

        self.integral = clamp(self.integral + err, -self.integral_limit, self.integral_limit)
        derivative = (err - self.prev_error) if self.has_prev else 0.0
        self.has_prev = True
        self.prev_error = err

        output = self.kp * err + self.ki * self.integral + self.kd * derivative
        return clamp(output, -self.out_limit, self.out_limit)
