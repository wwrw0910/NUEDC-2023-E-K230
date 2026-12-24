# -*- coding: utf-8 -*-
"""
二维视觉伺服离散 PID 控制器（带死区、积分限幅与单步输出限幅）
"""

from emm_v5 import clamp


class PIDController:
    """位置式离散 PID 控制器，用于根据像素误差计算云台单帧角度微调增量。"""

    def __init__(self, kp, ki, kd, deadband=0.0, integral_limit=40.0, out_limit=4.0):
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
        """清空历史积分与微分状态（启动追踪或暂停恢复时调用）。"""
        self.integral = 0.0
        self.prev_error = 0.0
        self.has_prev = False

    def update(self, error):
        """
        输入当前帧像素误差 error，返回本周期角度调节增量（单位：度）。
        """
        err = float(error)

        # 死区控制：进入极小误差范围后停止微调，防止云台抖动
        if abs(err) <= self.deadband:
            self.prev_error = err
            self.has_prev = True
            return 0.0

        # 积分累计与抗饱和限幅
        self.integral = clamp(
            self.integral + err,
            -self.integral_limit,
            self.integral_limit,
        )

        # 微分项（首帧不做差分突变）
        if self.has_prev:
            derivative = err - self.prev_error
        else:
            derivative = 0.0
            self.has_prev = True
        self.prev_error = err

        output = self.kp * err + self.ki * self.integral + self.kd * derivative
        return clamp(output, -self.out_limit, self.out_limit)
