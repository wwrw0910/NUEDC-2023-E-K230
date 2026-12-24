# -*- coding: utf-8 -*-
"""
树莓派交互式 LAB 阈值调试与屏幕四点标定入口
"""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cv_common"))

import config as cfg
from camera_pi import open_pi_camera
from runner_cv import run_tuner_app


if __name__ == "__main__":
    cap = open_pi_camera(cfg)
    run_tuner_app(cfg, cap, HERE)
