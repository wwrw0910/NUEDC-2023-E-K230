# -*- coding: utf-8 -*-
"""
红光目标控制系统主程序（2023 电赛 E 题基本要求 1~4）

按键交互说明（只需两个按键，完全贴合比赛测试流程）：
- 空闲状态 (IDLE)：
  * 短按 KEY_PAUSE ：循环切换待命模式（1=复位原点，2=0.5m铅笔正方形，3=A4靶纸自动识别与巡线），LED 闪烁对应次数提示
  * 短按 KEY_START ：立即执行当前待命模式（执行完毕后自动准备下一个模式，方便连贯测试）
- 运行状态 (RUNNING)：
  * 短按 KEY_PAUSE ：立即急停制动 (0xFE) 并进入 PAUSED 状态，供裁判测量光斑距离
- 暂停状态 (PAUSED)：
  * 短按 KEY_START ：从断点继续走完剩余路径
  * 短按 KEY_PAUSE ：放弃本次路径，退回 IDLE
"""

import time
import config as cfg
from board_io import DebouncedButton, OutputPin, init_uart
from camera_helper import CameraSession
from emm_v5 import EmmV5Motor, Gimbal2D
from vision_red import (
    apply_homography,
    compute_homography,
    detect_a4_corners_px,
    interpolate_polygon,
)

STATE_IDLE = 0
STATE_RUNNING = 1
STATE_PAUSED = 2

MODE_RESET = 1
MODE_SQUARE = 2
MODE_A4 = 3
MODE_NAMES = {
    MODE_RESET: "1: 原点复位",
    MODE_SQUARE: "2: 0.5m正方形",
    MODE_A4: "3: A4黑胶带靶纸",
}


def blink_led(led, times, on_ms=100, off_ms=100):
    """通过 LED 闪烁次数指示当前选中模式。"""
    for _ in range(times):
        led.on()
        time.sleep_ms(on_ms)
        led.off()
        time.sleep_ms(off_ms)


def build_square_waypoints():
    """生成 0.5m x 0.5m 正方形顺时针物理坐标路径（单位：米）。"""
    h = cfg.SQUARE_HALF_M
    square_corners = [(-h, +h), (+h, +h), (+h, -h), (-h, -h)]
    return interpolate_polygon(square_corners, steps_per_edge=cfg.INTERP_STEPS_PER_EDGE)


def detect_a4_waypoints(cam, homography):
    """采集多帧稳定识别 A4 四角点，并转换为物理插补路径。"""
    print("[Red] 正在扫描 A4 黑胶带靶纸...")
    stable_hits = []
    for _ in range(cfg.A4_DETECT_MAX_FRAMES):
        img = cam.snapshot()
        pts_px = detect_a4_corners_px(
            img,
            rect_threshold=cfg.RECT_THRESHOLD,
            min_area=cfg.MIN_RECT_AREA,
            max_area=cfg.MAX_RECT_AREA,
        )
        if pts_px is not None:
            for i in range(4):
                p1, p2 = pts_px[i], pts_px[(i + 1) % 4]
                img.draw_line(p1[0], p1[1], p2[0], p2[1], color=(255, 0, 0), thickness=2)
                img.draw_circle(p1[0], p1[1], 4, color=(0, 255, 0), fill=True)
            stable_hits.append(pts_px)
        cam.show(img)
        if len(stable_hits) >= 3:
            break

    if not stable_hits:
        print("[Red] 未识别到 A4 靶纸，请检查光照或 RECT_THRESHOLD！")
        return None

    # 取最后 3 帧平均像素角点以抑制单帧边缘抖动
    avg_px = []
    k = len(stable_hits)
    for i in range(4):
        u = sum(frame[i][0] for frame in stable_hits) / float(k)
        v = sum(frame[i][1] for frame in stable_hits) / float(k)
        avg_px.append((u, v))

    corners_m = [apply_homography(homography, u, v) for (u, v) in avg_px]
    print("[Red] A4 物理角点(m):", [(round(x, 3), round(y, 3)) for x, y in corners_m])
    return interpolate_polygon(corners_m, steps_per_edge=cfg.INTERP_STEPS_PER_EDGE)


def main():
    # 1. 初始化串口与云台
    uart_x = init_uart(cfg.UART_X_NUM, cfg.UART_X_TX_PIN, cfg.UART_X_RX_PIN, cfg.UART_BAUDRATE)
    uart_y = init_uart(cfg.UART_Y_NUM, cfg.UART_Y_TX_PIN, cfg.UART_Y_RX_PIN, cfg.UART_BAUDRATE)
    motor_x = EmmV5Motor(uart_x, cfg.MOTOR_X_ADDR, cfg.MICROSTEP, cfg.GEAR_RATIO, cfg.DIR_X_INVERT)
    motor_y = EmmV5Motor(uart_y, cfg.MOTOR_Y_ADDR, cfg.MICROSTEP, cfg.GEAR_RATIO, cfg.DIR_Y_INVERT)
    gimbal = Gimbal2D(motor_x, motor_y, cfg.MAX_YAW_DEG, cfg.MAX_PITCH_DEG)

    # 2. 初始化按键与 LED
    key_start = DebouncedButton(cfg.PIN_KEY_START)
    key_pause = DebouncedButton(cfg.PIN_KEY_PAUSE)
    led = OutputPin(cfg.PIN_LED, active_high=True)

    # 3. 初始化摄像头
    cam = CameraSession(
        width=cfg.CAM_WIDTH,
        height=cfg.CAM_HEIGHT,
        fps=cfg.CAM_FPS,
        sensor_id=cfg.SENSOR_ID,
        display_mode=cfg.DISPLAY_MODE,
        exposure_us=cfg.CAM_EXPOSURE_US,
    )

    # 4. 计算四点单应性矩阵（屏幕 0.5m 框像素坐标 -> 物理坐标米）
    h = cfg.SQUARE_HALF_M
    dst_square_m = [(-h, +h), (+h, +h), (+h, -h), (-h, -h)]
    homography = compute_homography(cfg.CAL_SCREEN_PIXELS, dst_square_m)

    # 5. 上电锁轴并将当前初始位置设为云台零点
    gimbal.enable_all(True)
    time.sleep_ms(100)
    gimbal.zero_all()
    blink_led(led, 2, 120, 100)

    state = STATE_IDLE
    armed_mode = cfg.DEFAULT_ARMED_MODE
    waypoints = []
    wp_idx = 0
    last_step_ms = time.ticks_ms()

    print("=== 红光目标系统就绪 | 当前待命模式:", MODE_NAMES[armed_mode], "===")

    try:
        while True:
            img = cam.snapshot()

            # ---------- 状态 0：待命 ----------
            if state == STATE_IDLE:
                led.off()
                # 在画面上实时预览 A4 识别效果，方便赛前对准
                preview_pts = detect_a4_corners_px(
                    img, cfg.RECT_THRESHOLD, cfg.MIN_RECT_AREA, cfg.MAX_RECT_AREA
                )
                if preview_pts is not None:
                    for i in range(4):
                        p1, p2 = preview_pts[i], preview_pts[(i + 1) % 4]
                        img.draw_line(p1[0], p1[1], p2[0], p2[1], color=(0, 255, 0), thickness=2)

                if key_pause.pressed_edge():
                    armed_mode = (armed_mode % 3) + 1
                    print("[Red] 切换待命模式 ->", MODE_NAMES[armed_mode])
                    blink_led(led, armed_mode, 120, 120)

                elif key_start.pressed_edge():
                    print("[Red] 启动执行 ->", MODE_NAMES[armed_mode])
                    if armed_mode == MODE_RESET:
                        gimbal.move_to_screen_xy(
                            0.0, 0.0, cfg.SCREEN_DIST_M,
                            cfg.ORIGIN_OFFSET_YAW, cfg.ORIGIN_OFFSET_PITCH,
                            speed_rpm=cfg.GIMBAL_SPEED_RPM, acc=cfg.GIMBAL_ACC,
                        )
                        blink_led(led, 1, 200, 50)
                        armed_mode = MODE_SQUARE
                        print("[Red] 原点复位完成，自动切换到下一待命模式:", MODE_NAMES[armed_mode])
                    elif armed_mode == MODE_SQUARE:
                        waypoints = build_square_waypoints()
                        wp_idx = 0
                        last_step_ms = time.ticks_ms()
                        state = STATE_RUNNING
                    elif armed_mode == MODE_A4:
                        waypoints = detect_a4_waypoints(cam, homography)
                        if waypoints:
                            wp_idx = 0
                            last_step_ms = time.ticks_ms()
                            state = STATE_RUNNING
                        else:
                            blink_led(led, 5, 60, 60)

            # ---------- 状态 1：执行插补轨迹 ----------
            elif state == STATE_RUNNING:
                led.on()
                if key_pause.pressed_edge():
                    gimbal.stop_all()
                    state = STATE_PAUSED
                    print("[Red] 已触发紧急暂停制动！当前点索引:", wp_idx)
                else:
                    now = time.ticks_ms()
                    if wp_idx < len(waypoints) and time.ticks_diff(now, last_step_ms) >= cfg.INTERP_STEP_MS:
                        last_step_ms = now
                        tx, ty = waypoints[wp_idx]
                        # 移动到第一个角点时速度稍稳，后续沿边线匀速推进
                        spd = 80 if wp_idx == 0 else cfg.GIMBAL_SPEED_RPM
                        gimbal.move_to_screen_xy(
                            tx, ty, cfg.SCREEN_DIST_M,
                            cfg.ORIGIN_OFFSET_YAW, cfg.ORIGIN_OFFSET_PITCH,
                            speed_rpm=spd, acc=cfg.GIMBAL_ACC,
                        )
                        wp_idx += 1
                    elif wp_idx >= len(waypoints):
                        print("[Red] 轨迹巡线完成！")
                        state = STATE_IDLE
                        if armed_mode == MODE_SQUARE:
                            armed_mode = MODE_A4
                        print("[Red] 当前待命模式:", MODE_NAMES[armed_mode])

            # ---------- 状态 2：暂停保持 ----------
            elif state == STATE_PAUSED:
                # 暂停时闪灯提示
                led.toggle()
                if key_start.pressed_edge():
                    print("[Red] 恢复继续巡线")
                    last_step_ms = time.ticks_ms()
                    state = STATE_RUNNING
                elif key_pause.pressed_edge():
                    print("[Red] 取消任务返回待命")
                    state = STATE_IDLE

            cam.show(img)
            time.sleep_ms(5)

    except KeyboardInterrupt:
        print("[Red] 用户中断退出")
    finally:
        gimbal.stop_all()
        led.off()
        cam.close()


if __name__ == "__main__":
    main()
