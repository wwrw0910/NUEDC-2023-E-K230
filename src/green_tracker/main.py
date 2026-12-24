# -*- coding: utf-8 -*-
"""
绿光自动追踪系统主程序（2023 电赛 E 题发挥部分 1~2）

按键与状态说明：
- STATE_IDLE    ：上电待命。短按 KEY_START 一键启动自动追踪。
- STATE_TRACKING：实时视觉伺服追踪红光斑。两光斑像素距离连续满足锁定阈值时，
                  点亮 LED + 响起有源蜂鸣器连续声光提示。
- STATE_PAUSED  ：短按 KEY_PAUSE 立即发送 0xFE 制动急停并关闭蜂鸣器，供裁判测量距离。
                  暂停时短按 KEY_START 恢复追踪，再按 KEY_PAUSE 退回 IDLE。
"""

import math
import time
import config as cfg
from board_io import DebouncedButton, OutputPin, init_uart
from camera_helper import CameraSession
from emm_v5 import EmmV5Motor, Gimbal2D, clamp
from pid import PIDController
from vision_green import GreenTrackerVision

STATE_IDLE = 0
STATE_TRACKING = 1
STATE_PAUSED = 2


def main():
    # 1. 初始化串口与云台
    uart_x = init_uart(cfg.UART_X_NUM, cfg.UART_X_TX_PIN, cfg.UART_X_RX_PIN, cfg.UART_BAUDRATE)
    uart_y = init_uart(cfg.UART_Y_NUM, cfg.UART_Y_TX_PIN, cfg.UART_Y_RX_PIN, cfg.UART_BAUDRATE)
    motor_x = EmmV5Motor(uart_x, cfg.MOTOR_X_ADDR, cfg.MICROSTEP, cfg.GEAR_RATIO, cfg.DIR_X_INVERT)
    motor_y = EmmV5Motor(uart_y, cfg.MOTOR_Y_ADDR, cfg.MICROSTEP, cfg.GEAR_RATIO, cfg.DIR_Y_INVERT)
    gimbal = Gimbal2D(motor_x, motor_y, cfg.MAX_YAW_DEG, cfg.MAX_PITCH_DEG)

    # 2. 初始化按键、LED 与有源蜂鸣器
    key_start = DebouncedButton(cfg.PIN_KEY_START)
    key_pause = DebouncedButton(cfg.PIN_KEY_PAUSE)
    led = OutputPin(cfg.PIN_LED, active_high=True)
    buzzer = OutputPin(cfg.PIN_BUZZER, active_high=cfg.BUZZER_ACTIVE_HIGH)

    # 3. 初始化随动低曝光摄像头
    cam = CameraSession(
        width=cfg.CAM_WIDTH,
        height=cfg.CAM_HEIGHT,
        fps=cfg.CAM_FPS,
        sensor_id=cfg.SENSOR_ID,
        display_mode=cfg.DISPLAY_MODE,
        exposure_us=cfg.CAM_EXPOSURE_US,
    )

    # 4. 初始化视觉跟踪器与二维 PID
    vision = GreenTrackerVision(
        red_threshold=cfg.RED_THRESHOLD,
        green_threshold=cfg.GREEN_THRESHOLD,
        min_pixels=cfg.BLOB_MIN_PIXELS,
        max_jump_px=cfg.MAX_JUMP_PX,
        max_lost_frames=cfg.MAX_LOST_FRAMES,
        green_ref_px=cfg.GREEN_REF_PX,
    )
    pid_x = PIDController(cfg.KP_X, cfg.KI_X, cfg.KD_X, cfg.DEADBAND_PX, cfg.INTEGRAL_LIMIT, cfg.STEP_OUT_LIMIT_DEG)
    pid_y = PIDController(cfg.KP_Y, cfg.KI_Y, cfg.KD_Y, cfg.DEADBAND_PX, cfg.INTEGRAL_LIMIT, cfg.STEP_OUT_LIMIT_DEG)

    # 5. 上电锁轴并设当前位置为零点
    gimbal.enable_all(True)
    time.sleep_ms(100)
    gimbal.zero_all()

    state = STATE_IDLE
    target_yaw = 0.0
    target_pitch = 0.0
    lock_streak = 0

    print("=== 绿光自动追踪系统就绪 | 按下 KEY_START 启动追踪 ===")

    try:
        while True:
            img = cam.snapshot()
            red_xy, green_xy, red_fresh = vision.detect(img)

            if state == STATE_IDLE:
                led.off()
                buzzer.off()
                if key_start.pressed_edge():
                    print("[Green] 一键启动自动追踪！")
                    pid_x.reset()
                    pid_y.reset()
                    vision.reset()
                    lock_streak = 0
                    state = STATE_TRACKING

            elif state == STATE_TRACKING:
                if key_pause.pressed_edge():
                    gimbal.stop_all()
                    buzzer.off()
                    led.off()
                    state = STATE_PAUSED
                    print("[Green] 已触发紧急暂停制动！")
                elif red_xy is not None and green_xy is not None:
                    rx, ry = red_xy
                    gx, gy = green_xy
                    # 图像 x 向右、y 向下；云台 yaw 向右为正、pitch 向上为正
                    ex = rx - gx
                    ey = gy - ry
                    dist_px = math.sqrt(ex * ex + ey * ey)

                    # 仅在有效观测（含短时遮挡保持）下更新角度增量
                    dyaw = pid_x.update(ex)
                    dpitch = pid_y.update(ey)
                    target_yaw = clamp(target_yaw + dyaw, -cfg.MAX_YAW_DEG, cfg.MAX_YAW_DEG)
                    target_pitch = clamp(target_pitch + dpitch, -cfg.MAX_PITCH_DEG, cfg.MAX_PITCH_DEG)

                    if dyaw != 0.0 or dpitch != 0.0:
                        gimbal.move_to(
                            target_yaw, target_pitch,
                            speed_rpm=cfg.TRACK_SPEED_RPM, acc=cfg.TRACK_ACC,
                        )

                    # 连续声光锁定判定（允许锁定后因红绿完全重合导致的 <=MAX_LOST_FRAMES 帧短时颜色混叠）
                    if red_fresh and dist_px <= cfg.LOCK_DIST_PX:
                        lock_streak += 1
                    elif (not red_fresh) and (lock_streak >= cfg.LOCK_FRAMES_REQUIRED) and (dist_px <= cfg.LOCK_DIST_PX):
                        pass
                    else:
                        lock_streak = 0

                    is_locked = lock_streak >= cfg.LOCK_FRAMES_REQUIRED
                    led.set(is_locked)
                    buzzer.set(is_locked)
                else:
                    # 彻底丢失目标时保持当前位置等待，不盲目乱转
                    lock_streak = 0
                    led.off()
                    buzzer.off()

            elif state == STATE_PAUSED:
                buzzer.off()
                if key_start.pressed_edge():
                    print("[Green] 恢复追踪")
                    pid_x.reset()
                    pid_y.reset()
                    state = STATE_TRACKING
                elif key_pause.pressed_edge():
                    print("[Green] 退出追踪返回待命")
                    state = STATE_IDLE

            cam.show(img)

    except KeyboardInterrupt:
        print("[Green] 用户中断退出")
    finally:
        gimbal.stop_all()
        buzzer.off()
        led.off()
        cam.close()


if __name__ == "__main__":
    main()
