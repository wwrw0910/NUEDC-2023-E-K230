# -*- coding: utf-8 -*-
"""
红光目标系统视觉与几何标定模块：
1. A4 黑胶带矩形角点检测 + 极角顺时针排序
2. 纯 Python 8x8 高斯消元求解四点单应性矩阵 H（免 numpy 依赖）
3. 像素坐标 (u, v) -> 屏幕物理坐标 (X, Y) [米]
4. 多边形物理直线插补路径生成
"""

import math


def sort_corners_clockwise(corners):
    """
    将 4 个角点按围绕中心的极角升序排列。
    在图像坐标系（+x 向右，+y 向下）中，结果严格为：左上 -> 右上 -> 右下 -> 左下（顺时针）。
    """
    xc = sum(p[0] for p in corners) / 4.0
    yc = sum(p[1] for p in corners) / 4.0
    return sorted(corners, key=lambda p: math.atan2(p[1] - yc, p[0] - xc))


def polygon_area(pts):
    """使用鞋带公式计算四边形像素面积。"""
    s = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return abs(s) * 0.5


def _solve_linear_system(A, b):
    """纯 Python 高斯消元法（带列主元选取）求解 Ax = b。"""
    n = len(b)
    M = [list(A[i]) + [float(b[i])] for i in range(n)]

    for col in range(n):
        # 选当前列绝对值最大的行作主元，提高数值稳定性
        pivot = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[pivot][col]) < 1e-12:
            raise ValueError("标定四点共线或退化，无法求解单应性矩阵")
        M[col], M[pivot] = M[pivot], M[col]

        div = M[col][col]
        for j in range(col, n + 1):
            M[col][j] /= div

        for r in range(n):
            if r != col and abs(M[r][col]) > 1e-12:
                factor = M[r][col]
                for j in range(col, n + 1):
                    M[r][j] -= factor * M[col][j]

    return [M[i][n] for i in range(n)]


def compute_homography(src_pts, dst_pts):
    """
    计算 4 对对应点 src_pts[(u,v)] -> dst_pts[(X,Y)] 的单应性矩阵参数 [h0..h7]（h8=1）。
    """
    A = []
    b = []
    for (u, v), (X, Y) in zip(src_pts, dst_pts):
        u, v, X, Y = float(u), float(v), float(X), float(Y)
        A.append([u, v, 1.0, 0.0, 0.0, 0.0, -u * X, -v * X])
        b.append(X)
        A.append([0.0, 0.0, 0.0, u, v, 1.0, -u * Y, -v * Y])
        b.append(Y)
    return _solve_linear_system(A, b)


def apply_homography(H, u, v):
    """使用单应性矩阵 H 将像素坐标 (u, v) 映射为物理坐标 (X, Y)（单位：米）。"""
    h0, h1, h2, h3, h4, h5, h6, h7 = H
    u, v = float(u), float(v)
    denom = h6 * u + h7 * v + 1.0
    if abs(denom) < 1e-9:
        denom = 1e-9
    X = (h0 * u + h1 * v + h2) / denom
    Y = (h3 * u + h4 * v + h5) / denom
    return (X, Y)


def detect_a4_corners_px(img, rect_threshold=15000, min_area=1500, max_area=45000):
    """
    在图像中查找最像 A4 靶纸的矩形，并返回顺时针排序后的 4 个像素角点；未找到返回 None。
    """
    rects = img.find_rects(threshold=rect_threshold)
    best_pts = None
    best_area = 0.0

    for r in rects:
        pts = sort_corners_clockwise(r.corners())
        area = polygon_area(pts)
        if area < min_area or area > max_area:
            continue

        # A4 标准长宽比 297/210 ≈ 1.414，放宽范围以兼容相机倾斜造成的透视缩放
        edge0 = math.sqrt((pts[1][0] - pts[0][0]) ** 2 + (pts[1][1] - pts[0][1]) ** 2)
        edge1 = math.sqrt((pts[2][0] - pts[1][0]) ** 2 + (pts[2][1] - pts[1][1]) ** 2)
        short_e = min(edge0, edge1)
        if short_e < 10.0:
            continue
        ratio = max(edge0, edge1) / short_e
        if 1.1 <= ratio <= 1.9 and area > best_area:
            best_pts = pts
            best_area = area

    return best_pts


def interpolate_polygon(vertices_xy, steps_per_edge=60):
    """
    对闭合四边形物理顶点列表按每条边等距直线插补，返回完整顺时针路径点列表 [(X, Y), ...]。
    """
    waypoints = []
    n = len(vertices_xy)
    for i in range(n):
        x1, y1 = vertices_xy[i]
        x2, y2 = vertices_xy[(i + 1) % n]
        for s in range(steps_per_edge):
            t = float(s) / float(steps_per_edge)
            waypoints.append(((1.0 - t) * x1 + t * x2, (1.0 - t) * y1 + t * y2))
    # 闭合回到第一个角点
    waypoints.append(vertices_xy[0])
    return waypoints
