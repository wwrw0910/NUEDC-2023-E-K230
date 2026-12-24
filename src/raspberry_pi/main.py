# -*- coding: utf-8 -*-
"""
树莓派单板方案主程序入口
"""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cv_common"))

import config as cfg
from camera_pi import open_pi_camera
from gpio_pi import PiAlertIO
from runner_cv import run_tracking_app


if __name__ == "__main__":
    cap = open_pi_camera(cfg)
    alert_io = PiAlertIO(cfg)
    run_tracking_app(cfg, cap, alert_io, HERE, board_label="Raspberry Pi")
