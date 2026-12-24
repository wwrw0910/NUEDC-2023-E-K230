# 06 NVIDIA Jetson Nano B01 单板毕设方案（适配实验室现成硬件）

> **适用场景**：实验室已提供 **1 块 NVIDIA Jetson Nano B01 开发板**，配合实验室现成的双云台（PWM 舵机或 STM32 控云台）与 USB/CSI 摄像头完成 2023 年全国电赛 E 题毕设复现。  
> **与原双 K230 方案关系**：核心数学模型（极角排序、单应性标定、三维逆解、直线插补、PID 防抖）**完全一致**，仅将边缘视觉从 K230 切换为 Jetson Nano（Ubuntu + OpenCV + NumPy），且额外吸收了“A4 黑胶带内外双框取中值”与“亮斑+颜色双掩码”抗反光技巧。

---

## 一、 接线全景与双模式适配图

![Jetson Nano B01 单板方案接线全景图](images/07_jetson_nano_wiring.png)

> **🔴 通电前必查安全红线（烧板高发区！）**：
> 1. **DC 圆口（J25）只能接 `5V⎓4A` 电源，绝对不能插 `12V`！** 并确认左下角 `J48` 跳线帽已插上（插上才能走 DC 圆口供电）。
> 2. **40Pin 排针（J41）全部为 `3.3V` 电平**：禁止直连 5V 串口或直接由 Jetson 5V 引脚拉大电流带 4 个舵机。
> 3. **必须共地**：独立云台电源负极、驱动板/STM32 的 `GND`、Jetson `Pin 6/9/14` 必须连在一起。

---

## 二、 两种现成实验室云台接法（二选一，改一行配置即可）

### 方案 A：实验室只有「4 个普通 3 线 PWM 舵机」且不想写 STM32（最推荐）
只需配一块十几元的 **PCA9685（16 路 I2C PWM 舵机驱动板）**：
1. 接 4 根杜邦线到 Jetson J41：`3.3V (Pin 1) -> VCC`、`SDA (Pin 3) -> SDA`、`SCL (Pin 5) -> SCL`、`GND (Pin 6) -> GND`。
2. 4 个云台舵机插到 PCA9685 的 `CH0~CH3`，独立 5V 电源接到 PCA9685 的绿色接线端子（`V+ / GND`）。
3. 打开 [config.py](file:///e:/codes/23E/src/jetson_nano/config.py)，修改：
   ```python
   ACTUATOR_TYPE = "pca9685"
   ```

### 方案 B：实验室已经有一套「STM32 控制的双云台（如 PWM 舵机或步进电机）」
1. 用 **USB 转 TTL 模块（务必打到 3.3V 档！）** 插在 Jetson USB 口，另一端 `TX/RX/GND` 交叉接 STM32 串口（或直连 Jetson `Pin 8(TX)/Pin 10(RX)/Pin 6(GND)` 即 `/dev/ttyTHS1`）。
2. 打开 [config.py](file:///e:/codes/23E/src/jetson_nano/config.py)，修改：
   ```python
   ACTUATOR_TYPE = "serial_mcu"
   SERIAL_PORT = "/dev/ttyUSB0"   # 若用 40Pin Pin8/10 改为 "/dev/ttyTHS1"
   ```
3. STM32 侧只需按 `115200 bps` 解析 Jetson 每帧发来的 ASCII 指令（单位：`0.01°` 整数）：
   ```text
   #A,<red_yaw*100>,<red_pitch*100>,<green_yaw*100>,<green_pitch*100>,<paused_0_or_1>!\n
   ```

---

## 三、 Jetson Nano 环境安装命令（一次搞定）

开机连上网后，在 Jetson Nano 终端执行以下命令（按你选的方案安装对应库）：

```bash
# 1. 基础环境与 OpenCV / pyserial（Ubuntu 18.04 JetPack 自带 Python3 与 OpenCV）
sudo apt-get update
sudo apt-get install -y python3-pip python3-serial i2c-tools

# 2. 如果用方案 A（PCA9685 舵机板），安装 Adafruit ServoKit 并放行 I2C 权限：
sudo pip3 install adafruit-circuitpython-servokit
sudo usermod -aG i2c $USER

# 3. 如果接了实体按键与蜂鸣器，确认 GPIO 与串口权限：
sudo usermod -aG dialout $USER
sudo groupadd -f -r gpio
sudo usermod -aG gpio $USER

# 4. 若改用 40Pin 硬串口 /dev/ttyTHS1，关闭占用的 nvgetty 服务：
sudo systemctl stop nvgetty
sudo systemctl disable nvgetty
sudo reboot
```

*(注：若使用的是 **IMX219 CSI 排线摄像头**，在 [config.py](file:///e:/codes/23E/src/jetson_nano/config.py) 设 `CAMERA_TYPE = "csi"`；若遇摄像头未打开，可先运行 `sudo systemctl restart nvargus-daemon`；接 **免驱 USB 摄像头** 则保持默认的 `CAMERA_TYPE = "usb"` 即可。)*

---

## 四、 从零调试步骤（`src/jetson_nano/`）

1. **检查硬件（无云台也能先跑视觉）**：
   先保持 `ACTUATOR_TYPE = "mock"`，把 USB/CSI 摄像头正对 1 m 外的白屏，运行阈值与四点标定工具：
   ```bash
   cd ~/23E/src/jetson_nano
   python3 tune_and_calibrate.py
   ```
   - 拖动滑块调出红光斑、绿光斑和高亮核心掩码，按 **`s`** 自动保存到 `thresholds.json`（以后开机自动读取，不用每次重拉！）；
   - 用鼠标左键依次点击屏幕 `0.5 m` 正方形的 **左上 → 右上 → 右下 → 左下** 四角，把终端打印的 `CAL_SCREEN_PIXELS` 填回 [config.py](file:///e:/codes/23E/src/jetson_nano/config.py)。

2. **切换真实云台并标定中位角**：
   - 将 `ACTUATOR_TYPE` 改为 `"pca9685"` 或 `"serial_mcu"`；
   - 运行主程序 [main.py](file:///e:/codes/23E/src/jetson_nano/main.py)：
     ```bash
     python3 main.py
     ```
   - 键盘按键快捷测试：
     * 按 **`1`**：红光回原点（若未打中铅笔原点，微调 `SERVO_ZERO_DEG`）
     * 按 **`2`**：红光沿 0.5 m 正方形顺时针走一周（若左右/上下反了，把 `SERVO_DIR` 对应项改 `-1.0`）
     * 按 **`3`**：自动识别正放或任意角度旋转的 A4 靶纸（**内外双框取中线 + 极角排序**）并顺时针巡线
     * 按 **`g`**：开关绿光自动追踪红光（2 秒锁定声光提示）
     * 按 **`空格`**：全系统立即急停制动，方便测距
     * 按 **`q`**：退出并自动导出毕设实验曲线数据 `tracking_log.csv`

---

## 五、 关于毕设答辩中“单板 vs 双独立系统”的说明

2023 年电赛正式测评规定红、绿两套系统不得通信；在本科毕业设计场景中，如果实验室只提供 1 块 Jetson Nano：
* **功能层面**：使用本方案（1 块 Jetson Nano 全局视觉 + 双云台），可以完整演示赛题全部基本要求（1~4）与发挥部分（1~2）指标；
* **论文写法**：建议在论文“系统方案对比与选型”章节如实说明——*受实验室单视觉主机条件限制，本文原型采用单边缘视觉节点全局感知方案验证双轴追踪与标定算法；若需满足竞赛物理隔离规范，只需将追踪端视觉与 PID 节点独立部署到第二块边缘板（即本仓库 `src/green_tracker/` 架构）即可实现完全解耦*。这会让你的毕业论文显得非常严谨且有工程深度。
