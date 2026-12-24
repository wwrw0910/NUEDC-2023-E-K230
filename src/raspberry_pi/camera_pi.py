# -*- coding: utf-8 -*-
"""
树莓派摄像头统一接口封装：
1. Picamera2（官方 CSI 排线摄像头，支持直接输出 BGR888 与手动曝光）
2. USB 免驱摄像头（cv2.VideoCapture）
3. Luxonis OAK-D / OAK-D Pro W（通过 depthai SDK 读取中间 RGB 镜头，兼容 v2 与 v3）
"""

import cv2


class _OakDCapture:
    """将 Luxonis OAK-D 中间彩色镜头包装为 read() / release() 接口。"""

    def __init__(self, width=640, height=480, fps=30, hflip=False, vflip=False, exposure_us=None, iso=400):
        import depthai as dai

        self._hflip = hflip
        self._vflip = vflip
        self._dai = dai
        self._pipeline = dai.Pipeline()
        self._device = None

        major = int(str(getattr(dai, "__version__", "2")).split(".")[0])
        is_v3 = major >= 3 and not hasattr(dai.node, "XLinkOut")

        if is_v3:
            cam = self._pipeline.create(dai.node.Camera).build(dai.CameraBoardSocket.CAM_A)
            if exposure_us is not None:
                cam.initialControl.setManualExposure(int(exposure_us), int(iso))
            out = cam.requestOutput((int(width), int(height)), fps=float(fps))
            self._queue = out.createOutputQueue(maxSize=4, blocking=False)
            self._pipeline.start()
        else:
            sock = getattr(dai.CameraBoardSocket, "CAM_A", dai.CameraBoardSocket.RGB)
            res_candidates = (
                dai.ColorCameraProperties.SensorResolution.THE_1080_P,
                dai.ColorCameraProperties.SensorResolution.THE_800_P,
            )
            last_err = None
            for res in res_candidates:
                pipeline = dai.Pipeline()
                cam = pipeline.create(dai.node.ColorCamera)
                cam.setBoardSocket(sock)
                cam.setResolution(res)
                cam.setPreviewSize(int(width), int(height))
                cam.setPreviewKeepAspectRatio(False)
                cam.setFps(float(fps))
                cam.setColorOrder(dai.ColorCameraProperties.ColorOrder.BGR)
                cam.setInterleaved(True)
                if exposure_us is not None:
                    cam.initialControl.setManualExposure(int(exposure_us), int(iso))
                xout = pipeline.create(dai.node.XLinkOut)
                xout.setStreamName("rgb")
                cam.preview.link(xout.input)
                try:
                    self._device = dai.Device(pipeline)
                    self._pipeline = pipeline
                    self._queue = self._device.getOutputQueue(name="rgb", maxSize=4, blocking=False)
                    break
                except Exception as exc:
                    last_err = exc
                    self._device = None
            if self._device is None:
                raise RuntimeError(f"无法启动 OAK-D 相机: {last_err}")

    def read(self):
        pkt = self._queue.get()
        if pkt is None:
            return False, None
        frame = pkt.getCvFrame()
        if frame is not None and (self._hflip or self._vflip):
            flip_code = -1 if (self._hflip and self._vflip) else (1 if self._hflip else 0)
            frame = cv2.flip(frame, flip_code)
        return (frame is not None), frame

    def release(self):
        try:
            if self._device is not None:
                self._device.close()
            elif hasattr(self._pipeline, "stop"):
                self._pipeline.stop()
        except Exception:
            pass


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
    if cfg.CAMERA_TYPE == "oakd":
        return _OakDCapture(
            width=cfg.FRAME_WIDTH,
            height=cfg.FRAME_HEIGHT,
            fps=cfg.FRAME_FPS,
            hflip=cfg.PI_HFLIP,
            vflip=cfg.PI_VFLIP,
            exposure_us=cfg.MANUAL_EXPOSURE_US,
            iso=getattr(cfg, "OAKD_ISO", 400),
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
