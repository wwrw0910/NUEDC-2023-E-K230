# -*- coding: utf-8 -*-
"""
Jetson Nano B01 单板方案主程序入口
"""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cv_common"))

import config as cfg
from camera_nano import open_camera
from gpio_nano import NanoAlertIO
from runner_cv import run_tracking_app


if __name__ == "__main__":
    cap = open_camera(
        cfg.CAMERA_TYPE, cfg.FRAME_WIDTH, cfg.FRAME_HEIGHT, cfg.FRAME_FPS,
        cfg.USB_CAM_INDEX, cfg.CSI_SENSOR_ID, cfg.CSI_FLIP_METHOD, cfg.USB_EXPOSURE,
    )
    alert_io = NanoAlertIO(cfg)
    run_tracking_app(cfg, cap, alert_io, HERE, board_label="Jetson Nano")
