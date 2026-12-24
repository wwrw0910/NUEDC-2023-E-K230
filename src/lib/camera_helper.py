# -*- coding: utf-8 -*-
"""
CanMV-K230 摄像头与显示管道封装模块

说明：
1. 严格遵循 CanMV K230 媒体启动顺序：
   Sensor 配置 -> Display.init() -> MediaManager.init() -> sensor.run()
2. 支持三种显示模式（在 config.py 中切换）：
   - "VIRT_IDE"     : 开发期连接电脑 CanMV IDE 看实时画面
   - "VIRT_OFFLINE" : 无屏幕脱机运行（不向 IDE 推流，省 CPU/内存）
   - "ST7701"       : 外接 MIPI LCD 物理显示屏运行
"""

import os
from media.sensor import Sensor, CAM_CHN_ID_0
from media.display import Display
from media.media import MediaManager


def _configure_manual_exposure(sensor, exposure_us):
    """兼容不同版本 CanMV K230 固件的手动低曝光设置。"""
    if exposure_us is None:
        return
    try:
        if hasattr(sensor, "set_auto_gain"):
            sensor.set_auto_gain(False)
        if hasattr(sensor, "set_auto_whitebal"):
            sensor.set_auto_whitebal(False)
        if hasattr(sensor, "set_auto_exposure"):
            try:
                # 写法 A: OpenMV / 部分 K230 固件支持直接在 set_auto_exposure 传曝光时间
                sensor.set_auto_exposure(False, exposure_us=exposure_us)
                return
            except TypeError:
                sensor.set_auto_exposure(False)
        if hasattr(sensor, "set_exposure"):
            sensor.set_exposure(exposure_us)
    except Exception as e:
        print("[Camera] 提示：当前固件不支持脚本设置手动曝光，将使用默认ISP参数:", e)


class CameraSession:
    """统一管理 K230 摄像头与显示生命周期的上下文类。"""

    def __init__(self, width=320, height=240, fps=30, sensor_id=2, display_mode="VIRT_IDE", exposure_us=1800):
        self.width = width
        self.height = height
        self.fps = fps
        self.display_mode = display_mode
        self.sensor = None

        if sensor_id is None:
            self.sensor = Sensor()
        else:
            self.sensor = Sensor(id=sensor_id, width=width, height=height, fps=fps)

        self.sensor.reset()
        self.sensor.set_framesize(width=width, height=height, chn=CAM_CHN_ID_0)
        self.sensor.set_pixformat(Sensor.RGB565, chn=CAM_CHN_ID_0)

        # 配置显示通道
        if display_mode == "VIRT_IDE":
            Display.init(Display.VIRT, width=width, height=height, to_ide=True)
        elif display_mode == "VIRT_OFFLINE":
            Display.init(Display.VIRT, width=width, height=height, to_ide=False)
        elif display_mode == "ST7701":
            Display.init(Display.ST7701, width=width, height=height, to_ide=False)
        else:
            raise ValueError("未知 DISPLAY_MODE: {}".format(display_mode))

        # MediaManager 必须在 sensor.run() 之前初始化
        MediaManager.init()
        self.sensor.run()

        # 启动后压低曝光以防激光光斑过曝泛白
        _configure_manual_exposure(self.sensor, exposure_us)

    def snapshot(self):
        """采集一帧 RGB565 图像。"""
        if hasattr(os, "exitpoint"):
            os.exitpoint()
        return self.sensor.snapshot(chn=CAM_CHN_ID_0)

    def show(self, img):
        """在非脱机静默模式下刷新图像输出。"""
        if self.display_mode != "VIRT_OFFLINE":
            Display.show_image(img)

    def close(self):
        """安全释放摄像头、显示与媒体内存资源。"""
        try:
            if self.sensor is not None:
                self.sensor.stop()
        except Exception:
            pass
        try:
            Display.deinit()
        except Exception:
            pass
        try:
            MediaManager.deinit()
        except Exception:
            pass
