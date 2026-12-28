# 2023 年全国大学生电子设计竞赛 E 题（CanMV-K230 零基础毕设全栈方案）

> **赛题名称**：《运动目标控制与自动追踪系统》（2023 NUEDC Problem E）  
> **当前实机定型方案（第 7~8 篇文档）**：**树莓派 5（Raspberry Pi OS + `~/venv_23e`） + Luxonis OAK-D Pro W（USB 3.0） + PCA9685（HW-170） + 4× `WHEELTEC S20F (270°)` 二维舵机云台 + 650nm(5V) / 532nm(3V) 激光头**  
> **原始全栈方案（第 1~5 篇文档）**：**CanMV-K230（视觉 + 主控一体化） + 张大头 Emm42_V5.0 闭环步进电机二维云台**  
> **适用人群**：嵌入式 / 机器视觉零基础小白、本科毕业设计复现、电赛备赛学习

---

## 一、 为什么选择「K230 + 张大头闭环步进」纯 Python 方案？

相比传统“STM32 + OpenMV + 普通舵机”方案，本方案专门针对**零基础同学做毕设**做了极限降维：

1. **只需学一门语言与一个 IDE**：不再需要同时学 STM32 C 语言（Keil/CubeMX/ST-Link）和 OpenMV Python，也不用折腾双机串口通信协议。视觉识别、坐标标定、PID 算法、电机控制全部用 **MicroPython** 在 **CanMV IDE** 中完成。
2. **闭环步进电机彻底告别“舵机抖动”和“丢步”**：张大头 Emm42_V5.0 自带磁编码器 FOC 闭环，默认 16 细分下每步仅 `0.1125°`（1 米处约 `1.96 mm`），也可设为 32/64 细分达到亚毫米级；无齿轮虚位、永不丢步。
3. **接线极简且完全符合赛题硬规则**：
   - 红光系统与绿光系统 **100% 物理与通信隔离**（各自一块 K230 + 各自两台电机 + 各自独立电池，完全禁用 PC 和无线/有线互联）。
   - K230 的 `UART2` 接 X 轴电机、`UART1` 接 Y 轴电机，只需 `TX / RX / GND` 三根线直连，无总线冲突。

---

## 二、 系统整体架构图（红绿双系统完全独立）

```mermaid
flowchart TB
    subgraph SCREEN["白色测试屏幕 (>= 0.6m x 0.6m, 距红光云台 1.0m)"]
        S1["0.5m x 0.5m 铅笔正方形 + 中心原点"]
        S2["贴在任意位置/旋转角度的 A4 黑胶带靶纸"]
        S3(("红光斑 <=1cm"))
        S4(("绿光斑 <=1cm"))
    end

    subgraph RED["红光目标控制系统（固定底座视角）"]
        RC["K230 摄像头（固定于底座正对屏幕）"] --> RK["红光 CanMV-K230 主控"]
        RKEY["模式/启动/暂停按键"] --> RK
        RK -- "UART2 (GPIO11/12)" --> RMX["X轴 Emm42_V5.0"]
        RK -- "UART1 (GPIO3/4)" --> RMY["Y轴 Emm42_V5.0"]
        RK --> RLED["状态指示灯"]
        RMX & RMY --> RL["650nm 红激光笔"]
        RPWR["12V 锂电池 -> DC-DC 5V 降压"] --> RK & RMX & RMY & RL
    end

    subgraph GREEN["绿光自动追踪系统（云台随动视角，置于两侧 0.4m~1.0m 线段）"]
        GC["K230 摄像头（绑在云台上随动）"] --> GK["绿光 CanMV-K230 主控"]
        GKEY["启动/暂停按键"] --> GK
        GK -- "UART2 (GPIO11/12)" --> GMX["X轴 Emm42_V5.0"]
        GK -- "UART1 (GPIO3/4)" --> GMY["Y轴 Emm42_V5.0"]
        GK --> GBUZ["有源蜂鸣器 + 指示灯（2秒锁定声光提示）"]
        GMX & GMY --> GL["532nm 绿激光笔"]
        GPWR["12V 锂电池 -> DC-DC 5V 降压"] --> GK & GMX & GMY & GL
    end

    RL -. "投射目标" .-> S3
    GL -. "自动追踪" .-> S4
    SCREEN -. "光学成像（无任何电子通信）" .-> RC & GC
```

---

## 三、 项目目录导航

### 1. 零基础保姆级技术文档（`docs/`）
请**按顺序阅读并动手操作**：
1. [01_硬件采购清单与机械组装指南.md](file:///e:/codes/23E/docs/01_硬件采购清单与机械组装指南.md) —— 元器件型号、避坑参数、二维云台组装图、1 米标准测试场地尺寸图
2. [02_保姆级接线图与电机菜单设置.md](file:///e:/codes/23E/docs/02_保姆级接线图与电机菜单设置.md) —— 一根线一根线照着接的高清接线全景图、电源隔离图、Emm_V5.0 屏幕按键设置步骤
3. [03_视觉算法与几何控制原理详解.md](file:///e:/codes/23E/docs/03_视觉算法与几何控制原理详解.md) —— 低曝光防过曝、LAB 阈值、极角顺时针排序、四点单应性矩阵标定、三角函数逆解、直线插补与 PID 原理（可直接参考撰写毕设论文）
4. [04_从零调试步骤与毕设实验指南.md](file:///e:/codes/23E/docs/04_从零调试步骤与毕设实验指南.md) —— `test1` 到 `test5` 逐关通关教程、脱机自启动 `main.py` 部署、故障排查手册、毕设实验数据表格模板
5. [05_一个月冲刺规划与教程资料导航.md](file:///e:/codes/23E/docs/05_一个月冲刺规划与教程资料导航.md) —— **30 天零基础毕设冲刺日程表**与全套已核实官方/开源教程链接汇总
6. [06_JetsonNano单板适配方案.md](file:///e:/codes/23E/docs/06_JetsonNano单板适配方案.md) —— **实验室现成 Jetson Nano B01 单板方案**（适配 USB/CSI 摄像头、PCA9685 舵机或串口连接 STM32）
7. [07_树莓派单板适配方案.md](docs/07_树莓派单板适配方案.md) —— **实验室现成树莓派（Pi 4B/5/3B+）单板方案**（适配 Picamera2/USB/OAK-D、gpiozero 与 `/dev/serial0`）
8. [08_树莓派代码架构与保姆级实操手册.md](docs/08_树莓派代码架构与保姆级实操手册.md) —— **零基础树莓派逐文件代码拆解与每步运行指令手册**（推荐小白从这里逐条学习）
9. **高清插图与 LaTeX 论文矢量源码**：
   * 全部高清插图位于 `docs/images/`（`01_wiring_overview` ~ `06_debug_roadmap`，同时提供 `.png` 和 `.svg` 矢量图，可由 [generate_diagrams.py](file:///e:/codes/23E/docs/generate_diagrams.py) 一键重绘）
   * 毕设论文专用 **LaTeX TikZ 矢量源码**位于 [23E_diagrams.tex](file:///e:/codes/23E/docs/latex/23E_diagrams.tex)（可用 `xelatex 23E_diagrams.tex` 或 Overleaf 编译为矢量 PDF）

### 2. 分步测试与完整工程源码（`src/`）
* `src/00_step_by_step_tests/` —— **新手必跑的 5 个单模块验证脚本**
  * [test1_key_led_buzzer.py](file:///e:/codes/23E/src/00_step_by_step_tests/test1_key_led_buzzer.py) ：按键、LED 与有源蜂鸣器接线验证
  * [test2_emm_v5_motor.py](file:///e:/codes/23E/src/00_step_by_step_tests/test2_emm_v5_motor.py) ：UART 串口与 X/Y 闭环步进电机转向验证
  * [test3_camera_laser_blob.py](file:///e:/codes/23E/src/00_step_by_step_tests/test3_camera_laser_blob.py) ：摄像头低曝光与红/绿激光光斑 LAB 阈值拾取
  * [test4_camera_a4_rect.py](file:///e:/codes/23E/src/00_step_by_step_tests/test4_camera_a4_rect.py) ：A4 黑胶带矩形识别与顺时针 1-2-3-4 角点排序验证
  * [test5_calibrate_4points.py](file:///e:/codes/23E/src/00_step_by_step_tests/test5_calibrate_4points.py) ：红光系统 0.5m 正方形角点标定与物理坐标检验工具
* `src/lib/` —— **两套系统共用的底层驱动模块**
  * [emm_v5.py](file:///e:/codes/23E/src/lib/emm_v5.py) ：张大头 Emm42_V5.0 串口驱动（使能、清零、位置/速度控制、急停、空间三角逆解）
  * [board_io.py](file:///e:/codes/23E/src/lib/board_io.py) ：FPIOA、UART1~4、非阻塞消抖按键、LED 与有源蜂鸣器封装
  * [camera_helper.py](file:///e:/codes/23E/src/lib/camera_helper.py) ：CanMV-K230 摄像头、低曝光参数与虚拟/物理屏生命周期封装
* `src/red_target/` —— **红光系统业务源码**
  * [config.py](file:///e:/codes/23E/src/red_target/config.py) | [vision_red.py](file:///e:/codes/23E/src/red_target/vision_red.py) | [main.py](file:///e:/codes/23E/src/red_target/main.py)
* `src/green_tracker/` —— **绿光系统业务源码**
  * [config.py](file:///e:/codes/23E/src/green_tracker/config.py) | [pid.py](file:///e:/codes/23E/src/green_tracker/pid.py) | [vision_green.py](file:///e:/codes/23E/src/green_tracker/vision_green.py) | [main.py](file:///e:/codes/23E/src/green_tracker/main.py)
* [export_sd.py](file:///e:/codes/23E/src/export_sd.py) —— **TF 卡一键打包脚本**：运行 `python src/export_sd.py` 自动生成可直拷 TF 卡的扁平目录 `dist/red_sd/` 与 `dist/green_sd/`
* `src/cv_common/` —— **Linux 边缘主机（Jetson Nano / 树莓派）共用视觉与控制核心**
  * [vision_cv.py](file:///e:/codes/23E/src/cv_common/vision_cv.py) | [pid_cv.py](file:///e:/codes/23E/src/cv_common/pid_cv.py) | [actuator_cv.py](file:///e:/codes/23E/src/cv_common/actuator_cv.py) | [runner_cv.py](file:///e:/codes/23E/src/cv_common/runner_cv.py)
* `src/jetson_nano/` —— **实验室单板 Jetson Nano B01 适配入口**
  * [config.py](file:///e:/codes/23E/src/jetson_nano/config.py) | [camera_nano.py](file:///e:/codes/23E/src/jetson_nano/camera_nano.py) | [gpio_nano.py](file:///e:/codes/23E/src/jetson_nano/gpio_nano.py) | [tune_and_calibrate.py](file:///e:/codes/23E/src/jetson_nano/tune_and_calibrate.py) | [main.py](file:///e:/codes/23E/src/jetson_nano/main.py)
* `src/raspberry_pi/` —— **实验室单板树莓派（Picamera2 + gpiozero）适配入口**
  * [config.py](file:///e:/codes/23E/src/raspberry_pi/config.py) | [camera_pi.py](file:///e:/codes/23E/src/raspberry_pi/camera_pi.py) | [gpio_pi.py](file:///e:/codes/23E/src/raspberry_pi/gpio_pi.py) | [tune_and_calibrate.py](file:///e:/codes/23E/src/raspberry_pi/tune_and_calibrate.py) | [main.py](file:///e:/codes/23E/src/raspberry_pi/main.py)

---

## 四、 极简通关路线（建议顺序）

![零基础 0 到 1 通关调试路线图](docs/images/06_debug_roadmap.png)

```mermaid
flowchart LR
    A["1. 采购硬件与搭场地<br>(docs/01)"] --> B["2. 照图接线与设电机参数<br>(docs/02)"]
    B --> C["3. 逐个跑通 test1 ~ test5<br>(src/00_step_by_step_tests)"]
    C --> D["4. 调通红光基本要求<br>(src/red_target)"]
    D --> E["5. 调通绿光自动追踪<br>(src/green_tracker)"]
    E --> F["6. 运行 export_sd.py 脱机部署<br>(dist/red_sd & dist/green_sd)"]
```
