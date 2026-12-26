# -*- coding: utf-8 -*-
"""
Linux 边缘视觉主机通用主程序与交互标定运行器（Jetson Nano 与 树莓派共用）
"""

import csv
import json
import math
from pathlib import Path
import time
import cv2
import numpy as np

from actuator_cv import create_actuator
from pid_cv import PIDController
from vision_cv import (
    LaserTrackerCV,
    angles_to_screen_xy,
    apply_homography,
    clamp,
    compute_homography,
    detect_a4_corners_cv,
    interpolate_polygon,
    screen_xy_to_angles,
)


def _draw_simulated_lasers(frame_bgr, actuator, h_inv, dist_m):
    """在 mock 无硬件仿真模式下，将虚拟红/绿激光光斑投影到真实摄像头画面中。"""
    sim = frame_bgr.copy()
    fh, fw = sim.shape[:2]

    def _to_pixel(angles):
        xm, ym = angles_to_screen_xy(angles[0], angles[1], dist_m)
        u, v = apply_homography(h_inv, xm, ym)
        return (int(clamp(round(u), 0, fw - 1)), int(clamp(round(v), 0, fh - 1)))

    ru, rv = _to_pixel(actuator.red_angles)
    gu, gv = _to_pixel(actuator.green_angles)

    # 红光斑画外圈（半径 9），绿光斑画内圈（半径 5），重合时红圈不被遮盖，便于双掩码同时识别
    cv2.circle(sim, (ru, rv), 9, (0, 0, 255), -1)
    cv2.circle(sim, (ru, rv), 2, (240, 240, 255), -1)
    cv2.circle(sim, (gu, gv), 5, (0, 255, 0), -1)
    cv2.circle(sim, (gu, gv), 2, (240, 255, 240), -1)
    return sim


def _create_trackbar_window(name, lo, hi):
    cv2.namedWindow(name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(name, 420, 260)
    for idx, label in enumerate(("L_min", "A_min", "B_min")):
        cv2.createTrackbar(label, name, lo[idx], 255, lambda _: None)
    for idx, label in enumerate(("L_max", "A_max", "B_max")):
        cv2.createTrackbar(label, name, hi[idx], 255, lambda _: None)


def _read_trackbar_window(name):
    lo = [cv2.getTrackbarPos(k, name) for k in ("L_min", "A_min", "B_min")]
    hi = [cv2.getTrackbarPos(k, name) for k in ("L_max", "A_max", "B_max")]
    return lo, hi


def run_tuner_app(cfg, cap, work_dir):
    """运行交互式 LAB 阈值调试与屏幕四点鼠标标定。"""
    th_path = Path(work_dir) / cfg.THRESHOLD_FILE
    th = dict(cfg.DEFAULT_THRESHOLDS)
    if th_path.exists():
        th.update(json.loads(th_path.read_text(encoding="utf-8")))

    clicked_pts = []

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and len(clicked_pts) < 4:
            clicked_pts.append((int(x), int(y)))
            print(f"已选角点 {len(clicked_pts)}/4: ({x}, {y})")
            if len(clicked_pts) == 4:
                print("\n请将以下四点像素复制到 config.py 的 CAL_SCREEN_PIXELS：")
                print("CAL_SCREEN_PIXELS =", clicked_pts)

    cv2.namedWindow("Main View (Click 4 corners)", cv2.WINDOW_NORMAL)
    cv2.setMouseCallback("Main View (Click 4 corners)", on_mouse)

    _create_trackbar_window("Red Mask", th["red_lower"], th["red_upper"])
    _create_trackbar_window("Green Mask", th["green_lower"], th["green_upper"])
    _create_trackbar_window("Bright Mask", th["bright_lower"], th["bright_upper"])

    print("提示：拖动滑动条让白屏变黑、只有激光点变白；按 's' 保存阈值，'c' 重选4点，'q' 退出。")

    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                continue

            lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
            r_lo, r_hi = _read_trackbar_window("Red Mask")
            g_lo, g_hi = _read_trackbar_window("Green Mask")
            b_lo, b_hi = _read_trackbar_window("Bright Mask")

            m_red = cv2.inRange(lab, np.array(r_lo, np.uint8), np.array(r_hi, np.uint8))
            m_green = cv2.inRange(lab, np.array(g_lo, np.uint8), np.array(g_hi, np.uint8))
            m_bright = cv2.inRange(lab, np.array(b_lo, np.uint8), np.array(b_hi, np.uint8))

            vis = frame.copy()
            for i, p in enumerate(clicked_pts):
                cv2.circle(vis, p, 5, (0, 255, 255), -1)
                cv2.putText(vis, str(i), (p[0] + 6, p[1] - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

            cv2.imshow("Main View (Click 4 corners)", vis)
            cv2.imshow("Red Mask", m_red)
            cv2.imshow("Green Mask", m_green)
            cv2.imshow("Bright Mask", m_bright)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("c"):
                clicked_pts.clear()
                print("已清空标定点，请重新依次点选左上->右上->右下->左下")
            if key == ord("s"):
                new_th = {
                    "red_lower": r_lo, "red_upper": r_hi,
                    "green_lower": g_lo, "green_upper": g_hi,
                    "bright_lower": b_lo, "bright_upper": b_hi,
                }
                th_path.write_text(json.dumps(new_th, indent=2), encoding="utf-8")
                print(f"[SAVED] 已保存阈值到 {th_path}")
    finally:
        cap.release()
        cv2.destroyAllWindows()


def run_tracking_app(cfg, cap, alert_io, work_dir, board_label="Linux CV"):
    """运行 2023 电赛 E 题全套状态机主循环，退出时自动导出毕设日志 CSV。"""
    th_path = Path(work_dir) / cfg.THRESHOLD_FILE
    th = dict(cfg.DEFAULT_THRESHOLDS)
    if th_path.exists():
        th.update(json.loads(th_path.read_text(encoding="utf-8")))

    actuator = create_actuator(cfg)
    tracker = LaserTrackerCV(th, max_lost_frames=cfg.MAX_LOST_FRAMES)
    pid_x = PIDController(cfg.PID_KP_X, cfg.PID_KI_X, cfg.PID_KD_X, cfg.DEADBAND_PX, cfg.INTEGRAL_LIMIT, cfg.STEP_OUT_LIMIT_DEG)
    pid_y = PIDController(cfg.PID_KP_Y, cfg.PID_KI_Y, cfg.PID_KD_Y, cfg.DEADBAND_PX, cfg.INTEGRAL_LIMIT, cfg.STEP_OUT_LIMIT_DEG)

    h = cfg.SQUARE_HALF_M
    homography = compute_homography(
        cfg.CAL_SCREEN_PIXELS,
        [(-h, h), (h, h), (h, -h), (-h, -h)],
    )
    h_inv = np.linalg.inv(homography)
    sim_enabled = (cfg.ACTUATOR_TYPE == "mock") and getattr(cfg, "SIMULATE_MOCK_LASERS", True)

    waypoints = []
    wp_idx = 0
    last_wp_t = time.monotonic()
    green_tracking = False
    paused = False
    lock_streak = 0
    armed_mode = 1
    log_rows = []
    t_start = time.monotonic()
    win_name = f"{board_label} 23E"

    if sim_enabled and cfg.SHOW_GUI:
        dragging_red = [False]

        def _on_sim_mouse(event, x, y, flags, param):
            if event == cv2.EVENT_LBUTTONDOWN:
                dragging_red[0] = True
            elif event == cv2.EVENT_LBUTTONUP:
                dragging_red[0] = False
            if dragging_red[0] and event in (cv2.EVENT_LBUTTONDOWN, cv2.EVENT_MOUSEMOVE):
                waypoints.clear()
                xm, ym = apply_homography(homography, x, y)
                yaw, pitch = screen_xy_to_angles(xm, ym, cfg.SCREEN_DIST_M)
                actuator.set_red(yaw, pitch)

        cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
        cv2.setMouseCallback(win_name, _on_sim_mouse)

    print(f"=== {board_label} 23E 系统启动 ===")
    print("键盘控制: [1]=原点复位 | [2]=0.5m框 | [3]=A4靶纸 | [g]=启停绿光追踪 | [空格]=急停 | [q]=退出")
    if sim_enabled:
        print("[SIM] 无云台虚拟激光仿真已开启：可先按 2/3 让红点巡线、按 g 追红点，或鼠标左键拖动画面移动虚拟红点！")

    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                continue

            now = time.monotonic()
            s_edge, p_edge = alert_io.poll_buttons()

            key = (cv2.waitKey(1) & 0xFF) if cfg.SHOW_GUI else -1
            if key == ord("q"):
                break

            if key == ord(" ") or p_edge:
                paused = not paused
                actuator.pause_all(paused)
                if paused:
                    alert_io.set_alert(False)
                    print("[SYS] 已触发暂停急停！")
                else:
                    print("[SYS] 恢复运行")

            trigger_mode = None
            if s_edge:
                trigger_mode = armed_mode
                armed_mode = (armed_mode % 3) + 1
                if trigger_mode == 3:
                    green_tracking = True
            elif key == ord("1"):
                trigger_mode = 1
            elif key == ord("2"):
                trigger_mode = 2
            elif key == ord("3"):
                trigger_mode = 3
            elif key == ord("g"):
                green_tracking = not green_tracking
                pid_x.reset()
                pid_y.reset()
                lock_streak = 0
                alert_io.set_alert(False)
                print(f"[Green] 自动追踪状态 -> {'开启' if green_tracking else '关闭'}")

            if trigger_mode == 1:
                waypoints = [(0.0, 0.0)]
                wp_idx = 0
                last_wp_t = 0.0
                print("[Red] 执行模式 1：原点复位")
            elif trigger_mode == 2:
                waypoints = interpolate_polygon([(-h, h), (h, h), (h, -h), (-h, -h)], cfg.INTERP_STEPS_PER_EDGE)
                wp_idx = 0
                last_wp_t = 0.0
                print("[Red] 执行模式 2：0.5m 正方形顺时针巡线")
            elif trigger_mode == 3:
                a4_px = detect_a4_corners_cv(frame, cfg.MIN_A4_AREA_PX, cfg.MAX_A4_AREA_PX)
                if a4_px is not None:
                    a4_m = [apply_homography(homography, u, v) for (u, v) in a4_px]
                    waypoints = interpolate_polygon(a4_m, cfg.INTERP_STEPS_PER_EDGE)
                    wp_idx = 0
                    last_wp_t = 0.0
                    print("[Red] 识别到 A4 靶纸，物理角点(m):", [(round(x, 3), round(y, 3)) for x, y in a4_m])
                else:
                    print("[Red] 未识别到 A4 靶纸，请调整光照或面积阈值")

            if not paused and wp_idx < len(waypoints):
                if (now - last_wp_t) >= cfg.INTERP_INTERVAL_S:
                    last_wp_t = now
                    tx, ty = waypoints[wp_idx]
                    yaw, pitch = screen_xy_to_angles(tx, ty, cfg.SCREEN_DIST_M)
                    actuator.set_red(yaw, pitch)
                    wp_idx += 1

            proc_frame = _draw_simulated_lasers(frame, actuator, h_inv, cfg.SCREEN_DIST_M) if sim_enabled else frame
            red_xy, green_xy, red_fresh = tracker.detect(proc_frame)
            dist_px = None
            if green_tracking and not paused and red_xy is not None and green_xy is not None:
                rx, ry = red_xy
                gx, gy = green_xy
                ex = rx - gx
                ey = gy - ry
                dist_px = math.hypot(ex, ey)

                dyaw = pid_x.update(ex)
                dpitch = pid_y.update(ey)
                new_yaw = clamp(actuator.green_angles[0] + dyaw, -cfg.MAX_YAW_DEG, cfg.MAX_YAW_DEG)
                new_pitch = clamp(actuator.green_angles[1] + dpitch, -cfg.MAX_PITCH_DEG, cfg.MAX_PITCH_DEG)
                actuator.set_green(new_yaw, new_pitch)

                if red_fresh and dist_px <= cfg.LOCK_DIST_PX:
                    lock_streak += 1
                elif (not red_fresh) and (lock_streak >= cfg.LOCK_FRAMES_REQUIRED) and (dist_px <= cfg.LOCK_DIST_PX):
                    pass
                else:
                    lock_streak = 0

                alert_io.set_alert(lock_streak >= cfg.LOCK_FRAMES_REQUIRED)
                log_rows.append((round(now - t_start, 3), round(rx, 1), round(ry, 1), round(gx, 1), round(gy, 1), round(dist_px, 2)))
            else:
                lock_streak = 0
                alert_io.set_alert(False)

            if cfg.SHOW_GUI:
                vis = proc_frame.copy()
                for i in range(4):
                    c1 = (int(cfg.CAL_SCREEN_PIXELS[i][0]), int(cfg.CAL_SCREEN_PIXELS[i][1]))
                    c2 = (int(cfg.CAL_SCREEN_PIXELS[(i + 1) % 4][0]), int(cfg.CAL_SCREEN_PIXELS[(i + 1) % 4][1]))
                    cv2.line(vis, c1, c2, (160, 160, 160), 1)
                preview_a4 = detect_a4_corners_cv(frame, cfg.MIN_A4_AREA_PX, cfg.MAX_A4_AREA_PX)
                if preview_a4 is not None:
                    for i in range(4):
                        p1 = (int(preview_a4[i][0]), int(preview_a4[i][1]))
                        p2 = (int(preview_a4[(i + 1) % 4][0]), int(preview_a4[(i + 1) % 4][1]))
                        cv2.line(vis, p1, p2, (255, 200, 0), 2)
                        cv2.putText(vis, str(i), p1, cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)
                if red_xy is not None:
                    cv2.drawMarker(vis, (int(red_xy[0]), int(red_xy[1])), (0, 0, 255), cv2.MARKER_CROSS, 18, 2)
                if green_xy is not None:
                    cv2.drawMarker(vis, (int(green_xy[0]), int(green_xy[1])), (0, 255, 0), cv2.MARKER_CROSS, 18, 2)
                locked = lock_streak >= cfg.LOCK_FRAMES_REQUIRED
                sim_tag = " [SIM]" if sim_enabled else ""
                lock_tag = " | LOCKED!" if locked else ""
                status = (
                    f"Pause={paused} | Track={green_tracking} | ErrPx={dist_px:.1f}{lock_tag}{sim_tag}"
                    if dist_px is not None
                    else f"Pause={paused} | Track={green_tracking}{sim_tag}"
                )
                cv2.putText(vis, status, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                cv2.imshow(win_name, vis)

    except KeyboardInterrupt:
        print("用户中断退出")
    finally:
        cap.release()
        if cfg.SHOW_GUI:
            cv2.destroyAllWindows()
        actuator.close()
        alert_io.close()

        if log_rows:
            csv_path = Path(work_dir) / "tracking_log.csv"
            with csv_path.open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["time_s", "red_x", "red_y", "green_x", "green_y", "dist_px"])
                w.writerows(log_rows)
            print(f"[LOG] 已导出 {len(log_rows)} 条毕设实验曲线数据到 {csv_path}")
