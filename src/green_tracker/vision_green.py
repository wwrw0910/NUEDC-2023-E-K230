# -*- coding: utf-8 -*-
"""
绿光追踪系统随动视觉模块：
负责在低曝光 RGB565 图像中同时提取红色目标光斑与绿色指示光斑中心坐标，
并处理“光斑完全重叠合并”及“黑胶带短暂吸光”边界情况。
"""

import math


def _find_best_blob(img, threshold, min_pixels, prev_pos=None, max_jump_px=90):
    """查找面积最大且未发生不合理跳变的色块，返回 (cx, cy, pixels) 或 None。"""
    blobs = img.find_blobs(threshold, pixels_threshold=min_pixels, area_threshold=min_pixels, merge=True)
    if not blobs:
        return None

    # 优先选最大面积色块；若存在跳变过滤则尽量选靠近上一帧的候选
    if prev_pos is not None:
        near_blobs = [
            b for b in blobs
            if math.sqrt((b.cx() - prev_pos[0]) ** 2 + (b.cy() - prev_pos[1]) ** 2) <= max_jump_px
        ]
        if near_blobs:
            best = max(near_blobs, key=lambda b: b.pixels())
            return (best.cx(), best.cy(), best.pixels())

    best = max(blobs, key=lambda b: b.pixels())
    return (best.cx(), best.cy(), best.pixels())


class GreenTrackerVision:
    """红绿双光斑鲁棒跟踪器。"""

    def __init__(
        self,
        red_threshold,
        green_threshold,
        min_pixels=3,
        max_jump_px=90,
        max_lost_frames=5,
        green_ref_px=(160, 120),
    ):
        self.red_threshold = red_threshold
        self.green_threshold = green_threshold
        self.min_pixels = min_pixels
        self.max_jump_px = max_jump_px
        self.max_lost_frames = max_lost_frames

        self.last_red = None
        self.last_green = green_ref_px
        self.red_lost_count = 0

    def reset(self):
        """重置历史跟踪状态。"""
        self.last_red = None
        self.red_lost_count = 0

    def detect(self, img):
        """
        检测当前帧红绿光斑位置。
        返回: (red_xy, green_xy, red_is_fresh)
        - 当绿光与红光完全重叠合并导致绿斑未单独检出时，沿用随动摄像头的最近参考 green_xy。
        - 当红光过黑胶带短暂丢失（<= max_lost_frames 帧）时，短暂保持 last_red 防止云台甩飞。
        """
        r_res = _find_best_blob(
            img, self.red_threshold, self.min_pixels, self.last_red, self.max_jump_px
        )
        g_res = _find_best_blob(
            img, self.green_threshold, self.min_pixels, self.last_green, self.max_jump_px
        )

        if g_res is not None:
            self.last_green = (g_res[0], g_res[1])
            img.draw_cross(g_res[0], g_res[1], color=(0, 255, 0), size=8, thickness=2)

        red_is_fresh = False
        if r_res is not None:
            self.last_red = (r_res[0], r_res[1])
            self.red_lost_count = 0
            red_is_fresh = True
            img.draw_cross(r_res[0], r_res[1], color=(255, 0, 0), size=8, thickness=2)
        else:
            self.red_lost_count += 1
            if self.red_lost_count > self.max_lost_frames:
                self.last_red = None

        return self.last_red, self.last_green, red_is_fresh
