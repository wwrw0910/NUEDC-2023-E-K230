#!/usr/bin/env bash
# ==============================================================================
# 树莓派（Raspberry Pi OS Bookworm / Bullseye）一键环境配置脚本
# 用法：
#   chmod +x setup_pi.sh
#   ./setup_pi.sh
# ==============================================================================
set -e

echo "=== [1/4] 更新 apt 软件源并安装视觉 / GPIO / 串口基础包 ==="
sudo apt update
sudo apt install -y \
    python3-pip \
    python3-venv \
    python3-opencv \
    python3-numpy \
    python3-picamera2 \
    python3-libcamera \
    python3-gpiozero \
    python3-serial \
    i2c-tools

echo "=== [2/4] 创建继承系统包的虚拟环境 ~/venv_23e 并安装 PCA9685 / Blinka 依赖 ==="
VENV_DIR="$HOME/venv_23e"
if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv --system-site-packages "$VENV_DIR"
fi
"$VENV_DIR/bin/pip" install --upgrade pip || true
"$VENV_DIR/bin/pip" install adafruit-circuitpython-servokit "gpiod>=2.2.2,<3" || \
    echo "[WARN] servokit/gpiod 安装失败；若仅使用串口接 STM32 或 mock 模式可忽略"
"$VENV_DIR/bin/pip" install depthai || \
    echo "[WARN] depthai 安装失败；如不使用 OAK-D 系列摄像头可忽略"

echo "=== [3/4] 开启 I2C、硬件串口并写入 OAK-D USB udev 权限规则 ==="
echo 'SUBSYSTEM=="usb", ATTRS{idVendor}=="03e7", MODE="0666"' | sudo tee /etc/udev/rules.d/80-movidius.rules >/dev/null
sudo udevadm control --reload-rules && sudo udevadm trigger || true
sudo raspi-config nonint do_i2c 0
if sudo raspi-config nonint do_serial_hw 0 2>/dev/null; then
    sudo raspi-config nonint do_serial_cons 1
else
    # 兼容旧版 Bullseye 的 do_serial 接口（2 = 关闭控制台但保留硬件串口）
    sudo raspi-config nonint do_serial 2 || true
fi

echo "=== [4/4] 将当前用户加入 i2c / dialout / video / gpio 权限组 ==="
for grp in i2c dialout video gpio; do
    if getent group "$grp" >/dev/null 2>&1; then
        sudo usermod -aG "$grp" "$USER"
    fi
done

echo ""
echo "=================================================================="
echo "环境配置完成！请先重启树莓派使串口/I2C与权限组生效："
echo "    sudo reboot"
echo "重启后先激活虚拟环境，再运行自检脚本验证全部依赖："
echo "    source ~/venv_23e/bin/activate"
echo "    python3 check_env.py"
echo "=================================================================="
