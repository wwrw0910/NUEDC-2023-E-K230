# -*- coding: utf-8 -*-
"""
Jetson Nano 交互式阈值与四点标定入口
"""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cv_common"))

import config as cfg
from camera_nano import open_camera
from runner_cv import run_tuner_app


if __name__ == "__main__":
    cap = open_camera(
        cfg.CAMERA_TYPE, cfg.FRAME_WIDTH, cfg.FRAME_HEIGHT, cfg.FRAME_FPS,
        cfg.USB_CAM_INDEX, cfg.CSI_SENSOR_ID, cfg.CSI_FLIP_METHOD, cfg.USB_EXPOSURE,
    )
    run_tuner_app(cfg, cap, HERE)
