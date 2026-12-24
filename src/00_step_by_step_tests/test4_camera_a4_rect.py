# -*- coding: utf-8 -*-
"""
【分步测试 4】A4 黑胶带矩形检测与「极角顺时针角点排序」验证
说明：识别 A4 靶纸矩形时，必须把摄像头放在正常亮度（非极低激光曝光）下！
验收标准：无论 A4 纸正放还是任意旋转，屏幕上角点编号 0->1->2->3 必须严格顺时针！
"""

import math
import os
from media.sensor import Sensor, CAM_CHN_ID_0
from media.display import Display
from media.media import MediaManager

# ================= 调试参数 =================
WIDTH, HEIGHT = 320, 240
SENSOR_ID = 2
RECT_THRESHOLD = 15000     # 边缘强度阈值：认不出就调小(如 8000)，误识别杂框就调大(如 25000)
MIN_RECT_AREA = 1500       # 过滤太小的噪点框（像素面积）
MAX_RECT_AREA = 45000      # 过滤整块白屏外框
# ============================================


def sort_corners_clockwise(corners):
    """按极角升序排列 4 个角点 -> 图像坐标系中严格为 左上->右上->右下->左下（顺时针）。"""
    xc = sum(p[0] for p in corners) / 4.0
    yc = sum(p[1] for p in corners) / 4.0
    return sorted(corners, key=lambda p: math.atan2(p[1] - yc, p[0] - xc))


def poly_area(pts):
    """鞋带公式计算四边形像素面积。"""
    s = 0.0
    for i in range(4):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % 4]
        s += x1 * y2 - x2 * y1
    return abs(s) * 0.5


sensor = Sensor(id=SENSOR_ID, width=WIDTH, height=HEIGHT, fps=30)
sensor.reset()
sensor.set_framesize(width=WIDTH, height=HEIGHT, chn=CAM_CHN_ID_0)
sensor.set_pixformat(Sensor.RGB565, chn=CAM_CHN_ID_0)

Display.init(Display.VIRT, width=WIDTH, height=HEIGHT, to_ide=True)
MediaManager.init()
sensor.run()

print("=== Test 4 开始：请将贴有 1.8cm 黑胶带的 A4 靶纸贴在白屏上并尝试旋转角度 ===")

try:
    while True:
        if hasattr(os, "exitpoint"):
            os.exitpoint()
        img = sensor.snapshot(chn=CAM_CHN_ID_0)

        rects = img.find_rects(threshold=RECT_THRESHOLD)
        best = None
        best_area = 0.0

        for r in rects:
            pts = sort_corners_clockwise(r.corners())
            area = poly_area(pts)
            if area < MIN_RECT_AREA or area > MAX_RECT_AREA:
                continue
            # 检查 A4 长宽比（标准 297/210 ≈ 1.414，放宽到 1.1 ~ 1.9 容忍透视倾角）
            d0 = math.sqrt((pts[1][0] - pts[0][0]) ** 2 + (pts[1][1] - pts[0][1]) ** 2)
            d1 = math.sqrt((pts[2][0] - pts[1][0]) ** 2 + (pts[2][1] - pts[1][1]) ** 2)
            ratio = max(d0, d1) / max(min(d0, d1), 1.0)
            if 1.1 <= ratio <= 1.9 and area > best_area:
                best = pts
                best_area = area

        if best is not None:
            for i in range(4):
                p1 = best[i]
                p2 = best[(i + 1) % 4]
                img.draw_line(p1[0], p1[1], p2[0], p2[1], color=(255, 0, 0), thickness=2)
                img.draw_circle(p1[0], p1[1], 4, color=(0, 255, 0), fill=True)
                img.draw_string_advanced(p1[0] + 4, max(0, p1[1] - 6), 16, str(i), color=(0, 255, 255))
            print("A4 顺时针角点:", best, "Area=", int(best_area))

        Display.show_image(img)

except KeyboardInterrupt:
    print("测试停止")
finally:
    sensor.stop()
    Display.deinit()
    MediaManager.deinit()
