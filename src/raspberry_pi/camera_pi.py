# -*- coding: utf-8 -*-
"""
树莓派摄像头统一接口封装：
1. Picamera2（官方 CSI 排线摄像头，支持直接输出 BGR888 与手动曝光）
2. USB 免驱摄像头（cv2.VideoCapture）
"""

import cv2


class _PiCam2Capture:
    """将 Picamera2 包装为与 cv2.VideoCapture 相同的 read() / release() 接口。"""

    def __init__(self, width=640, height=480, hflip=False, vflip=False, exposure_us=None, gain=1.5):
        import libcamera
        from picamera2 import Picamera2

        self.picam2 = Picamera2()
        video_cfg = self.picam2.create_video_configuration(
            main={"size": (width, height), "format": "BGR888"}
        )
        if hflip or vflip:
            video_cfg["transform"] = libcamera.Transform(hflip=int(hflip), vflip=int(vflip))
        self.picam2.configure(video_cfg)

        if exposure_us is not None:
            self.picam2.set_controls({
                "AeEnable": False,
                "ExposureTime": int(exposure_us),
                "AnalogueGain": float(gain),
            })

        self.picam2.start()

    def read(self):
        frame = self.picam2.capture_array("main")
        return (frame is not None), frame

    def release(self):
        try:
            self.picam2.stop()
            self.picam2.close()
        except Exception:
            pass


def open_pi_camera(cfg):
    """按 config.py 配置打开树莓派 Picamera2 或 USB 摄像头。"""
    if cfg.CAMERA_TYPE == "picam2":
        return _PiCam2Capture(
            width=cfg.FRAME_WIDTH,
            height=cfg.FRAME_HEIGHT,
            hflip=cfg.PI_HFLIP,
            vflip=cfg.PI_VFLIP,
            exposure_us=cfg.MANUAL_EXPOSURE_US,
            gain=cfg.MANUAL_GAIN,
        )
    if cfg.CAMERA_TYPE == "usb":
        cap = cv2.VideoCapture(cfg.USB_CAM_INDEX)
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, cfg.FRAME_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg.FRAME_HEIGHT)
        cap.set(cv2.CAP_PROP_FPS, cfg.FRAME_FPS)
        if cfg.USB_EXPOSURE is not None:
            cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)
            cap.set(cv2.CAP_PROP_EXPOSURE, cfg.USB_EXPOSURE)
        if not cap.isOpened():
            raise RuntimeError("无法打开树莓派 USB 摄像头，请检查接口")
        return cap
    raise ValueError(f"不支持的 CAMERA_TYPE: {cfg.CAMERA_TYPE}")
