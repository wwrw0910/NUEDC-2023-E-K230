# -*- coding: utf-8 -*-
"""
Jetson Nano 摄像头接入封装：
1. USB 免驱摄像头（推荐，支持 MJPG 高帧率）
2. MIPI CSI 摄像头（IMX219，使用 nvarguscamerasrc GStreamer 管线）
"""

import cv2


def build_csi_gstreamer_pipeline(width=640, height=480, fps=30, sensor_id=0, flip_method=0):
    """构造 Jetson Nano CSI 摄像头的 NVIDIA 硬件加速 GStreamer 管线。"""
    return (
        f"nvarguscamerasrc sensor-id={sensor_id} ! "
        f"video/x-raw(memory:NVMM), width=(int){width}, height=(int){height}, "
        f"format=(string)NV12, framerate=(fraction){fps}/1 ! "
        f"nvvidconv flip-method={flip_method} ! "
        f"video/x-raw, width=(int){width}, height=(int){height}, format=(string)BGRx ! "
        f"videoconvert ! "
        f"video/x-raw, format=(string)BGR ! appsink drop=1"
    )


def open_camera(camera_type="usb", width=640, height=480, fps=30, usb_index=0, csi_id=0, flip_method=0, usb_exposure=None):
    """按配置打开摄像头并返回 cv2.VideoCapture 对象。"""
    if camera_type == "csi":
        pipe = build_csi_gstreamer_pipeline(width, height, fps, csi_id, flip_method)
        cap = cv2.VideoCapture(pipe, cv2.CAP_GSTREAMER)
    elif camera_type == "usb":
        cap = cv2.VideoCapture(usb_index)
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        cap.set(cv2.CAP_PROP_FPS, fps)
        if usb_exposure is not None:
            # 不同免驱摄像头对 V4L2 手动曝光参数支持不同，失败不影响主流程
            cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)
            cap.set(cv2.CAP_PROP_EXPOSURE, usb_exposure)
    else:
        raise ValueError(f"不支持的 CAMERA_TYPE: {camera_type}")

    if not cap.isOpened():
        raise RuntimeError(f"无法打开摄像头 ({camera_type})，请检查接线或设备权限")
    return cap
