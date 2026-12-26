# -*- coding: utf-8 -*-
"""
OpenCV + NumPy 通用视觉与几何解算模块（Jetson Nano 与 树莓派共用）

核心特性：
1. A4 黑胶带识别：同时提取内外双矩形并取角点中值（落在胶带中心线），单矩形自动兜底；
2. 极角顺时针排序 + 四点单应性矩阵 H：像素 (u, v) -> 屏幕物理坐标 (X, Y) [米]；
3. 三维云台三角函数逆解 + 物理直线插补；
4. 高亮光斑 + LAB 颜色双掩码激光中心提取（含黑胶带短时遮挡保持）。
"""

import math
import numpy as np


def clamp(val, lo, hi):
    """数值限幅。"""
    return max(lo, min(hi, val))


def sort_corners_clockwise(corners):
    """按围绕几何中心的极角升序排列 4 个角点 -> 图像坐标系中严格顺时针 (TL->TR->BR->BL)。"""
    pts = [(float(p[0]), float(p[1])) for p in corners]
    xc = sum(p[0] for p in pts) / 4.0
    yc = sum(p[1] for p in pts) / 4.0
    return sorted(pts, key=lambda p: math.atan2(p[1] - yc, p[0] - xc))


def polygon_area(pts):
    """鞋带公式计算四边形像素面积。"""
    s = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return abs(s) * 0.5


def compute_homography(src_pts, dst_pts):
    """求解 4 对二维点 src_pts[(u,v)] -> dst_pts[(X,Y)] 的 3x3 单应性矩阵 H。"""
    A = []
    b = []
    for (u, v), (X, Y) in zip(src_pts, dst_pts):
        u, v, X, Y = float(u), float(v), float(X), float(Y)
        A.append([u, v, 1.0, 0.0, 0.0, 0.0, -u * X, -v * X])
        b.append(X)
        A.append([0.0, 0.0, 0.0, u, v, 1.0, -u * Y, -v * Y])
        b.append(Y)

    h = np.linalg.solve(np.array(A, dtype=np.float64), np.array(b, dtype=np.float64))
    return np.array([
        [h[0], h[1], h[2]],
        [h[3], h[4], h[5]],
        [h[6], h[7], 1.0],
    ], dtype=np.float64)


def apply_homography(H, u, v):
    """利用单应性矩阵 H 将像素点 (u, v) 映射到物理坐标 (X, Y) [米]。"""
    vec = H @ np.array([float(u), float(v), 1.0], dtype=np.float64)
    denom = vec[2] if abs(vec[2]) > 1e-9 else 1e-9
    return (float(vec[0] / denom), float(vec[1] / denom))


def screen_xy_to_angles(x_m, y_m, dist_m=1.0):
    """三维云台逆运动学：屏幕物理坐标 (x_m, y_m) -> (yaw_deg, pitch_deg)。"""
    yaw = math.degrees(math.atan2(x_m, dist_m))
    horiz = math.sqrt(x_m * x_m + dist_m * dist_m)
    pitch = math.degrees(math.atan2(y_m, horiz))
    return yaw, pitch


def angles_to_screen_xy(yaw_deg, pitch_deg, dist_m=1.0):
    """三维云台正运动学：(yaw_deg, pitch_deg) -> 屏幕物理坐标 (x_m, y_m) [米]。"""
    d = float(dist_m)
    x_m = d * math.tan(math.radians(float(yaw_deg)))
    horiz = math.sqrt(x_m * x_m + d * d)
    y_m = horiz * math.tan(math.radians(float(pitch_deg)))
    return x_m, y_m


def interpolate_polygon(vertices_xy, steps_per_edge=60):
    """在闭合多边形顶点间做物理直角坐标系直线插补。"""
    waypoints = []
    n = len(vertices_xy)
    for i in range(n):
        x1, y1 = vertices_xy[i]
        x2, y2 = vertices_xy[(i + 1) % n]
        for s in range(steps_per_edge):
            t = float(s) / float(steps_per_edge)
            waypoints.append(((1.0 - t) * x1 + t * x2, (1.0 - t) * y1 + t * y2))
    waypoints.append(vertices_xy[0])
    return waypoints


def _is_a4_quad(pts, min_area, max_area):
    """过滤面积与长宽比符合透视下 A4 靶纸特征的四边形。"""
    area = polygon_area(pts)
    if area < min_area or area > max_area:
        return False, area
    e0 = math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])
    e1 = math.hypot(pts[2][0] - pts[1][0], pts[2][1] - pts[1][1])
    short_e = min(e0, e1)
    if short_e < 12.0:
        return False, area
    ratio = max(e0, e1) / short_e
    return (1.1 <= ratio <= 1.9), area


def merge_dual_a4_rectangles(quad_list):
    """
    若检测到黑胶带的内外双矩形（中心相近且面积比在 0.45~0.92 之间），
    将对应顺时针角点取平均，得到黑胶带正中线；否则返回面积最大的单矩形。
    """
    if not quad_list:
        return None
    quad_list = sorted(quad_list, key=lambda x: x[1], reverse=True)
    outer_pts, outer_area = quad_list[0]
    ocx = sum(p[0] for p in outer_pts) / 4.0
    ocy = sum(p[1] for p in outer_pts) / 4.0

    for inner_pts, inner_area in quad_list[1:]:
        icx = sum(p[0] for p in inner_pts) / 4.0
        icy = sum(p[1] for p in inner_pts) / 4.0
        area_ratio = inner_area / max(outer_area, 1.0)
        center_dist = math.hypot(icx - ocx, icy - ocy)
        if 0.45 <= area_ratio <= 0.92 and center_dist <= 25.0:
            return [
                ((outer_pts[i][0] + inner_pts[i][0]) * 0.5, (outer_pts[i][1] + inner_pts[i][1]) * 0.5)
                for i in range(4)
            ]
    return outer_pts


def detect_a4_corners_cv(frame_bgr, min_area=2500, max_area=180000):
    """使用 OpenCV 提取 A4 黑胶带矩形并输出顺时针中线角点（无则返回 None）。"""
    import cv2

    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 1.0)
    edges = cv2.Canny(blur, 50, 150)
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

    candidates = []
    for cnt in contours:
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.03 * peri, True)
        if len(approx) != 4 or not cv2.isContourConvex(approx):
            continue
        pts = sort_corners_clockwise(approx.reshape(-1, 2))
        ok, area = _is_a4_quad(pts, min_area, max_area)
        if ok:
            candidates.append((pts, area))

    return merge_dual_a4_rectangles(candidates)


def _find_best_contour_center(mask, min_area=4.0):
    """返回二值掩码中最大连通域的质心 (cx, cy)，无则返回 None。"""
    import cv2

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best_cnt = None
    best_area = min_area
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area >= best_area:
            best_area = area
            best_cnt = cnt
    if best_cnt is None:
        return None
    M = cv2.moments(best_cnt)
    if M["m00"] > 1e-6:
        return (M["m10"] / M["m00"], M["m01"] / M["m00"])
    (x, y), _ = cv2.minEnclosingCircle(best_cnt)
    return (float(x), float(y))


def _match_with_bright_centers(color_pt, bright_centers, max_dist=30.0):
    """若颜色质心附近存在高亮度光斑核心，则用更精确的高亮核心替代，抑制光晕偏移。"""
    if color_pt is None:
        return None
    if not bright_centers:
        return color_pt
    nearest = min(bright_centers, key=lambda p: math.hypot(p[0] - color_pt[0], p[1] - color_pt[1]))
    if math.hypot(nearest[0] - color_pt[0], nearest[1] - color_pt[1]) <= max_dist:
        return nearest
    return color_pt


class LaserTrackerCV:
    """在全局帧中同时稳定提取红、绿激光光斑中心（含跳变过滤与黑胶带遮挡保持）。"""

    def __init__(self, thresholds, max_jump_px=120.0, max_lost_frames=5):
        self.set_thresholds(thresholds)
        self.max_jump_px = max_jump_px
        self.max_lost_frames = max_lost_frames
        self.last_red = None
        self.last_green = None
        self.red_lost = 0

    def set_thresholds(self, th):
        self.red_lo = np.array(th["red_lower"], dtype=np.uint8)
        self.red_hi = np.array(th["red_upper"], dtype=np.uint8)
        self.green_lo = np.array(th["green_lower"], dtype=np.uint8)
        self.green_hi = np.array(th["green_upper"], dtype=np.uint8)
        self.bright_lo = np.array(th["bright_lower"], dtype=np.uint8)
        self.bright_hi = np.array(th["bright_upper"], dtype=np.uint8)

    def reset(self):
        self.last_red = None
        self.last_green = None
        self.red_lost = 0

    def detect(self, frame_bgr):
        import cv2

        lab = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2LAB)
        mask_bright = cv2.inRange(lab, self.bright_lo, self.bright_hi)
        mask_red = cv2.inRange(lab, self.red_lo, self.red_hi)
        mask_green = cv2.inRange(lab, self.green_lo, self.green_hi)

        bright_cnts, _ = cv2.findContours(mask_bright, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        bright_centers = []
        for cnt in bright_cnts:
            if cv2.contourArea(cnt) >= 3.0:
                (x, y), _ = cv2.minEnclosingCircle(cnt)
                bright_centers.append((float(x), float(y)))

        raw_red = _match_with_bright_centers(_find_best_contour_center(mask_red), bright_centers)
        raw_green = _match_with_bright_centers(_find_best_contour_center(mask_green), bright_centers)

        if raw_green is not None:
            self.last_green = raw_green

        red_fresh = False
        if raw_red is not None:
            if self.last_red is None or math.hypot(raw_red[0] - self.last_red[0], raw_red[1] - self.last_red[1]) <= self.max_jump_px or self.red_lost > 0:
                self.last_red = raw_red
                self.red_lost = 0
                red_fresh = True
        else:
            self.red_lost += 1
            if self.red_lost > self.max_lost_frames:
                self.last_red = None

        return self.last_red, self.last_green, red_fresh
