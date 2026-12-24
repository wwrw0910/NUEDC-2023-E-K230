# -*- coding: utf-8 -*-
"""
树莓派环境自检脚本：一键检查 Python 库、摄像头、I2C 与串口设备节点是否就绪。
运行方式：
    python3 check_env.py
"""

from pathlib import Path
import importlib
import sys


def check_module(mod_name, desc, required=True):
    try:
        mod = importlib.import_module(mod_name)
        ver = getattr(mod, "__version__", "")
        print(f"[OK]   {mod_name:28s} {ver:10s} ({desc})")
        return True
    except Exception as e:
        tag = "[FAIL]" if required else "[WARN]"
        print(f"{tag} {mod_name:28s} 未就绪 -> {e} ({desc})")
        return not required


def check_device(path_str, desc):
    p = Path(path_str)
    if p.exists():
        print(f"[OK]   {path_str:28s} 存在 ({desc})")
        return True
    print(f"[WARN] {path_str:28s} 未找到 ({desc})")
    return False


def main():
    print("=== 树莓派 23E 环境自检 ===")
    print(f"Python: {sys.version.split()[0]} ({sys.executable})\n")

    all_ok = True
    all_ok &= check_module("cv2", "OpenCV 视觉核心", required=True)
    all_ok &= check_module("numpy", "NumPy 矩阵运算", required=True)
    all_ok &= check_module("serial", "pyserial 串口通信", required=False)
    all_ok &= check_module("picamera2", "官方 CSI 摄像头驱动", required=False)
    all_ok &= check_module("depthai", "OAK-D / OAK-D Pro W 摄像头驱动", required=False)
    all_ok &= check_module("gpiozero", "40Pin 按键/LED/蜂鸣器", required=False)
    check_module("adafruit_servokit", "PCA9685 舵机扩展板（仅方案A需要）", required=False)

    print("\n--- 硬件设备节点检查 ---")
    check_device("/dev/i2c-1", "I2C 总线（PCA9685 所需）")
    check_device("/dev/serial0", "40Pin 硬件串口（Pin8/Pin10 连 STM32）")
    check_device("/dev/ttyUSB0", "USB 转 TTL 串口（插了模块才会出现）")
    check_device("/dev/video0", "USB 免驱摄像头（插了摄像头才会出现）")

    print("\n--- 自检结论 ---")
    if all_ok:
        print("核心依赖就绪！下一步请运行: python3 tune_and_calibrate.py")
    else:
        print("核心依赖缺失！请先执行 ./setup_pi.sh 并重启树莓派 (sudo reboot)。")


if __name__ == "__main__":
    main()
