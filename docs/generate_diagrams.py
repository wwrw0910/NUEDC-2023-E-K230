# -*- coding: utf-8 -*-
"""
生成 2023 电赛 E 题（CanMV-K230 方案）高清矢量图 (SVG) 并借助本机 Chrome 无头渲染为高清 PNG。

运行命令：
    python docs/generate_diagrams.py
输出目录：
    docs/images/*.svg 与 docs/images/*.png
"""

from pathlib import Path
import html
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "docs" / "images"

CHROME_PATHS = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]

FONT_FAMILY = "'Microsoft YaHei', 'SimHei', 'PingFang SC', 'Noto Sans CJK SC', sans-serif"
MONO_FAMILY = "'Consolas', 'Courier New', monospace"


class SvgCanvas:
    """轻量级纯 Python SVG 绘图器，支持圆角卡片、网格、箭头连线与中文标注。"""

    def __init__(self, width, height, bg="#ffffff"):
        self.w = width
        self.h = height
        self.bg = bg
        self.defs = []
        self.elems = []
        self._init_markers()

    def _init_markers(self):
        colors = {
            "gray": "#475569",
            "red": "#dc2626",
            "blue": "#2563eb",
            "green": "#16a34a",
            "orange": "#ea580c",
            "purple": "#7c3aed",
            "dark": "#0f172a",
        }
        for name, c in colors.items():
            self.defs.append(
                f'<marker id="arrow-{name}" viewBox="0 0 10 10" refX="8.5" refY="5" '
                f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                f'<path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{c}"/></marker>'
            )

    def rect(self, x, y, w, h, fill="#ffffff", stroke="#334155", sw=2, rx=10, dash=None):
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        self.elems.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{dash_attr}/>'
        )

    def circle(self, cx, cy, r, fill="#2563eb", stroke="#ffffff", sw=2):
        self.elems.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
        )

    def line(self, x1, y1, x2, y2, stroke="#334155", sw=2.2, dash=None, arrow=None, arrow_start=None):
        attrs = [f'stroke="{stroke}"', f'stroke-width="{sw}"', 'stroke-linecap="round"']
        if dash:
            attrs.append(f'stroke-dasharray="{dash}"')
        if arrow:
            attrs.append(f'marker-end="url(#arrow-{arrow})"')
        if arrow_start:
            attrs.append(f'marker-start="url(#arrow-{arrow_start})"')
        self.elems.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" {" ".join(attrs)}/>')

    def polyline(self, pts, stroke="#334155", sw=2.2, fill="none", dash=None, arrow=None):
        pstr = " ".join(f"{x},{y}" for x, y in pts)
        attrs = [f'fill="{fill}"', f'stroke="{stroke}"', f'stroke-width="{sw}"',
                 'stroke-linejoin="round"', 'stroke-linecap="round"']
        if dash:
            attrs.append(f'stroke-dasharray="{dash}"')
        if arrow:
            attrs.append(f'marker-end="url(#arrow-{arrow})"')
        self.elems.append(f'<polyline points="{pstr}" {" ".join(attrs)}/>')

    def polygon(self, pts, fill="none", stroke="#334155", sw=2, dash=None):
        pstr = " ".join(f"{x},{y}" for x, y in pts)
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        self.elems.append(
            f'<polygon points="{pstr}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{dash_attr}/>'
        )

    def path(self, d, fill="none", stroke="#334155", sw=2, dash=None, arrow=None):
        attrs = [f'd="{d}"', f'fill="{fill}"', f'stroke="{stroke}"', f'stroke-width="{sw}"', 'stroke-linecap="round"']
        if dash:
            attrs.append(f'stroke-dasharray="{dash}"')
        if arrow:
            attrs.append(f'marker-end="url(#arrow-{arrow})"')
        self.elems.append(f'<path {" ".join(attrs)}/>')

    def text(self, x, y, s, size=14, fill="#0f172a", anchor="middle", bold=False, mono=False, line_gap=1.35):
        weight = "700" if bold else "400"
        ff = MONO_FAMILY if mono else FONT_FAMILY
        lines = str(s).split("\n")
        if len(lines) == 1:
            esc = html.escape(lines[0])
            self.elems.append(
                f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                f'font-family="{ff}" fill="{fill}" text-anchor="{anchor}" '
                f'dominant-baseline="middle">{esc}</text>'
            )
            return
        step = size * line_gap
        start_y = y - step * (len(lines) - 1) / 2.0
        for idx, line in enumerate(lines):
            esc = html.escape(line)
            ly = start_y + idx * step
            self.elems.append(
                f'<text x="{x}" y="{ly}" font-size="{size}" font-weight="{weight}" '
                f'font-family="{ff}" fill="{fill}" text-anchor="{anchor}" '
                f'dominant-baseline="middle">{esc}</text>'
            )

    def badge(self, x, y, w, h, label, bg="#eff6ff", stroke="#3b82f6", fg="#1e3a8a", size=12, mono=False):
        self.rect(x, y, w, h, fill=bg, stroke=stroke, sw=1.5, rx=6)
        self.text(x + w / 2, y + h / 2, label, size=size, fill=fg, bold=True, mono=mono, line_gap=1.15)

    def render(self):
        defs_str = "\n  ".join(self.defs)
        body_str = "\n  ".join(self.elems)
        return (
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}">\n'
            f'  <defs>\n  {defs_str}\n  </defs>\n'
            f'  <rect x="0" y="0" width="{self.w}" height="{self.h}" fill="{self.bg}"/>\n'
            f'  {body_str}\n'
            f'</svg>\n'
        )


def draw_01_wiring_overview():
    """图 1：保姆级硬件接线全景与强弱电隔离图"""
    c = SvgCanvas(1280, 820, bg="#f8fafc")
    c.text(640, 32, "2023 电赛 E 题（CanMV-K230 方案）保姆级接线全景与电源隔离图", size=22, bold=True)
    c.text(640, 58, "红光系统与绿光系统各自按此图独立接线（唯一区别：有源蜂鸣器仅绿光系统需要连接），严禁两系统间连线通信", size=13, fill="#475569")

    # 1. 顶部电源区
    c.rect(410, 82, 460, 70, fill="#fef2f2", stroke="#dc2626", sw=2.2, rx=10)
    c.text(640, 106, "12V 锂电池（3S） / 12V 5A 稳压电源", size=16, fill="#991b1b", bold=True)
    c.text(640, 132, "主动力供电：正极 (+) 红线 | 负极 (-) 黑线（全系统共地基准）", size=12, fill="#7f1d1d")

    # 12V (+) 红总线 与 (-) 黑总线
    c.line(520, 152, 520, 178, stroke="#dc2626", sw=3.2)
    c.line(210, 178, 1030, 178, stroke="#dc2626", sw=3.2)
    c.text(640, 168, "12V+ 主供电母线（粗红线）", size=11, fill="#dc2626", bold=True)

    c.line(760, 152, 760, 196, stroke="#1e293b", sw=3.2)
    c.line(250, 196, 1070, 196, stroke="#1e293b", sw=3.2)
    c.text(640, 209, "GND 主地线母线（粗黑线，所有设备必须共地）", size=11, fill="#0f172a", bold=True)

    # 2. 第二排三个设备：电机X、电机Y、DC-DC 降压
    # 电机 X
    c.rect(70, 230, 310, 130, fill="#eff6ff", stroke="#2563eb", sw=2, rx=10)
    c.text(225, 254, "X 轴电机：张大头 Emm42_V5.0", size=15, fill="#1e3a8a", bold=True)
    c.text(225, 276, "左右偏航 Yaw | 地址 Addr=1 | 115200 bps", size=12, fill="#1e40af")
    c.badge(90, 296, 56, 26, "V+ 12V", bg="#fee2e2", stroke="#dc2626", fg="#991b1b", size=11)
    c.badge(154, 296, 56, 26, "V- GND", bg="#e2e8f0", stroke="#334155", fg="#0f172a", size=11)
    c.badge(90, 328, 70, 24, "TX", bg="#dbeafe", stroke="#2563eb", fg="#1d4ed8", size=11, mono=True)
    c.badge(170, 328, 70, 24, "RX", bg="#ffedd5", stroke="#ea580c", fg="#9a3412", size=11, mono=True)
    c.badge(250, 328, 70, 24, "GND", bg="#e2e8f0", stroke="#334155", fg="#0f172a", size=11, mono=True)
    # 电源线接入
    c.line(210, 178, 210, 230, stroke="#dc2626", sw=2.5, arrow="red")
    c.line(250, 196, 250, 230, stroke="#1e293b", sw=2.5, arrow="dark")

    # 电机 Y
    c.rect(455, 230, 310, 130, fill="#eff6ff", stroke="#2563eb", sw=2, rx=10)
    c.text(610, 254, "Y 轴电机：张大头 Emm42_V5.0", size=15, fill="#1e3a8a", bold=True)
    c.text(610, 276, "上下俯仰 Pitch | 地址 Addr=2 | 115200 bps", size=12, fill="#1e40af")
    c.badge(475, 296, 56, 26, "V+ 12V", bg="#fee2e2", stroke="#dc2626", fg="#991b1b", size=11)
    c.badge(539, 296, 56, 26, "V- GND", bg="#e2e8f0", stroke="#334155", fg="#0f172a", size=11)
    c.badge(475, 328, 70, 24, "TX", bg="#dbeafe", stroke="#2563eb", fg="#1d4ed8", size=11, mono=True)
    c.badge(555, 328, 70, 24, "RX", bg="#ffedd5", stroke="#ea580c", fg="#9a3412", size=11, mono=True)
    c.badge(635, 328, 70, 24, "GND", bg="#e2e8f0", stroke="#334155", fg="#0f172a", size=11, mono=True)
    c.line(595, 178, 595, 230, stroke="#dc2626", sw=2.5, arrow="red")
    c.line(635, 196, 635, 230, stroke="#1e293b", sw=2.5, arrow="dark")

    # DC-DC 降压模块
    c.rect(860, 230, 350, 130, fill="#fff7ed", stroke="#ea580c", sw=2, rx=10)
    c.text(1035, 254, "DC-DC 降压模块 (12V → 5V 3A)", size=15, fill="#9a3412", bold=True)
    c.text(1035, 276, "⚠ 先空载调好并实测输出 5.0V，再插 K230！", size=12, fill="#c2410c", bold=True)
    c.badge(885, 296, 75, 26, "IN+ 12V", bg="#fee2e2", stroke="#dc2626", fg="#991b1b", size=11)
    c.badge(970, 296, 75, 26, "IN- GND", bg="#e2e8f0", stroke="#334155", fg="#0f172a", size=11)
    c.badge(1065, 296, 65, 26, "5V OUT", bg="#fef3c7", stroke="#d97706", fg="#92400e", size=11)
    c.badge(1140, 296, 55, 26, "GND", bg="#e2e8f0", stroke="#334155", fg="#0f172a", size=11)
    c.line(1030, 178, 1030, 230, stroke="#dc2626", sw=2.5, arrow="red")
    c.line(1070, 196, 1070, 230, stroke="#1e293b", sw=2.5, arrow="dark")

    # 3. 激光模组（从 DC-DC 5V 直供）
    c.rect(980, 410, 240, 95, fill="#f0fdf4", stroke="#16a34a", sw=2, rx=10)
    c.text(1100, 434, "5mW 激光模组（红/绿）", size=14, fill="#166534", bold=True)
    c.text(1100, 458, "经独立拨动开关直接接 5V/GND", size=12, fill="#15803d")
    c.text(1100, 482, "切勿直接用 GPIO 口供电！", size=11, fill="#dc2626", bold=True)
    c.polyline([(1098, 360), (1098, 410)], stroke="#ea580c", sw=2.5, arrow="orange")
    c.polyline([(1168, 360), (1168, 410)], stroke="#1e293b", sw=2.2, arrow="dark")

    # 4. 中央主控：CanMV-K230 开发板
    c.rect(70, 440, 860, 175, fill="#ffffff", stroke="#0f172a", sw=2.6, rx=12)
    c.rect(70, 440, 860, 38, fill="#0f172a", stroke="#0f172a", sw=1, rx=10)
    c.text(500, 459, "CanMV-K230 主控开发板（所有 IO 均为 3.3V 电平；串口必须 TX ↔ RX 交叉连接）", size=14, fill="#ffffff", bold=True)

    # K230 顶部引脚槽（接电机X、电机Y、5V电源）
    c.badge(90, 488, 72, 30, "GPIO12\nRX2", bg="#dbeafe", stroke="#2563eb", fg="#1e3a8a", size=10, mono=True)
    c.badge(170, 488, 72, 30, "GPIO11\nTX2", bg="#ffedd5", stroke="#ea580c", fg="#9a3412", size=10, mono=True)
    c.badge(250, 488, 65, 30, "GND", bg="#e2e8f0", stroke="#334155", fg="#0f172a", size=11, mono=True)

    c.badge(475, 488, 72, 30, "GPIO4\nRX1", bg="#dbeafe", stroke="#2563eb", fg="#1e3a8a", size=10, mono=True)
    c.badge(555, 488, 72, 30, "GPIO3\nTX1", bg="#ffedd5", stroke="#ea580c", fg="#9a3412", size=10, mono=True)
    c.badge(635, 488, 65, 30, "GND", bg="#e2e8f0", stroke="#334155", fg="#0f172a", size=11, mono=True)

    c.badge(760, 488, 75, 30, "5V 输入", bg="#fef3c7", stroke="#d97706", fg="#92400e", size=11)
    c.badge(845, 488, 65, 30, "GND", bg="#e2e8f0", stroke="#334155", fg="#0f172a", size=11, mono=True)

    # 串口交叉连线：电机 X <-> K230 UART2
    c.line(125, 360, 125, 488, stroke="#2563eb", sw=2.4, arrow="blue")
    c.text(98, 405, "TX→RX", size=10, fill="#2563eb", bold=True)
    c.line(205, 488, 205, 360, stroke="#ea580c", sw=2.4, arrow="orange")
    c.text(233, 405, "TX→RX", size=10, fill="#ea580c", bold=True)
    c.line(285, 360, 285, 488, stroke="#334155", sw=2.2)

    # 串口交叉连线：电机 Y <-> K230 UART1
    c.line(510, 360, 510, 488, stroke="#2563eb", sw=2.4, arrow="blue")
    c.text(483, 405, "TX→RX", size=10, fill="#2563eb", bold=True)
    c.line(590, 488, 590, 360, stroke="#ea580c", sw=2.4, arrow="orange")
    c.text(618, 405, "TX→RX", size=10, fill="#ea580c", bold=True)
    c.line(670, 360, 670, 488, stroke="#334155", sw=2.2)

    # DC-DC 5V -> K230 5V/GND
    c.polyline([(1085, 360), (1085, 385), (797, 385), (797, 488)], stroke="#d97706", sw=2.6, arrow="orange")
    c.polyline([(1155, 360), (1155, 397), (877, 397), (877, 488)], stroke="#1e293b", sw=2.4, arrow="dark")

    # K230 内部标签
    c.text(500, 540, "CSI 摄像头接口：红光固定在底座看全屏 | 绿光通过延长 FPC 排线绑在云台随动", size=13, fill="#334155", bold=True)

    # K230 底部引脚槽（按键/LED/蜂鸣器）
    c.badge(110, 572, 130, 30, "GPIO21 (内部上拉)", bg="#f3e8ff", stroke="#7c3aed", fg="#5b21b6", size=11, mono=True)
    c.badge(310, 572, 130, 30, "GPIO22 (内部上拉)", bg="#f3e8ff", stroke="#7c3aed", fg="#5b21b6", size=11, mono=True)
    c.badge(510, 572, 130, 30, "GPIO52 (数字输出)", bg="#dcfce7", stroke="#16a34a", fg="#166534", size=11, mono=True)
    c.badge(710, 572, 170, 30, "GPIO42 + 3.3V (仅绿光)", bg="#fef9c3", stroke="#ca8a04", fg="#854d0e", size=11, mono=True)

    # 5. 底部外设卡片
    periphs = [
        (75, "KEY_START 启动/恢复键", "一端接 GPIO21，另一端接 GND\n空闲短按开始执行当前模式", "#f3e8ff", "#7c3aed", 175),
        (280, "KEY_PAUSE 切模式/急停", "一端接 GPIO22，另一端接 GND\n空闲切换模式 | 运行中立刻急停", "#fee2e2", "#dc2626", 375),
        (485, "LED 状态指示灯", "正极串联 330Ω 电阻接 GPIO52\n负极接 GND（01Studio 板载已有）", "#dcfce7", "#16a34a", 575),
        (690, "3.3V 有源蜂鸣器模块", "VCC→3.3V | GND→GND | IO→GPIO42\n绿光 2 秒锁定红光后连续鸣响", "#fef9c3", "#ca8a04", 795),
    ]
    for px, title, desc, bg, st, arrow_x in periphs:
        c.line(arrow_x, 602, arrow_x, 665, stroke="#475569", sw=2.2, arrow="gray")
        c.rect(px, 665, 198, 95, fill=bg, stroke=st, sw=1.8, rx=8)
        c.text(px + 99, 687, title, size=12, fill="#0f172a", bold=True)
        lines = desc.split("\n")
        c.text(px + 99, 713, lines[0], size=10, fill="#334155")
        c.text(px + 99, 736, lines[1], size=10, fill="#334155")

    # 图例说明
    c.rect(70, 776, 1150, 32, fill="#f1f5f9", stroke="#cbd5e1", sw=1, rx=6)
    c.text(645, 792, "图例：红线=12V电源  橙线=5V/TX发送  蓝线=RX接收  黑线=GND共地  |  立创庐山派若改用40Pin其它串口脚，只需同步修改 config.py 中引脚编号", size=11.5, fill="#334155")
    return c


def draw_02_gimbal_assembly():
    """图 2：红光（固定摄像头）vs 绿光（随动摄像头）云台结构对比图"""
    c = SvgCanvas(1200, 620, bg="#f8fafc")
    c.text(600, 32, "红光目标云台 vs 绿光追踪云台：机械结构与摄像头安装方式对比", size=21, bold=True)
    c.text(600, 58, "核心差异：红光摄像头「底座固定不动」看全局白屏；绿光摄像头「绑在 Y 轴随动」同轴看红绿光斑", size=13, fill="#475569")

    # 左侧：红光系统
    c.rect(40, 84, 540, 505, fill="#ffffff", stroke="#dc2626", sw=2.2, rx=12)
    c.rect(40, 84, 540, 40, fill="#fef2f2", stroke="#dc2626", sw=2, rx=10)
    c.text(310, 104, "A. 红光目标系统（底座固定摄像头方案）", size=16, fill="#991b1b", bold=True)

    # 底座
    c.rect(80, 490, 460, 42, fill="#cbd5e1", stroke="#334155", sw=2, rx=6)
    c.text(310, 511, "重型金属底座 / 2020 铝型材（稳固防急停晃动）", size=13, fill="#0f172a", bold=True)
    # 固定摄像头支架（左侧不动）
    c.rect(115, 360, 12, 130, fill="#94a3b8", stroke="#334155", sw=1.5, rx=2)
    c.rect(80, 295, 95, 65, fill="#e0f2fe", stroke="#0284c7", sw=2, rx=8)
    c.text(127, 318, "红光 K230", size=12, fill="#0369a1", bold=True)
    c.text(127, 340, "固定摄像头", size=12, fill="#0369a1", bold=True)
    c.line(175, 327, 255, 305, stroke="#0284c7", sw=2, dash="5,4", arrow="blue")
    c.line(175, 327, 255, 350, stroke="#0284c7", sw=2, dash="5,4", arrow="blue")
    c.text(220, 286, "固定全局视野", size=11, fill="#0284c7", bold=True)
    c.text(220, 370, "覆盖 0.6×0.6m", size=11, fill="#0284c7")

    # X 轴电机 + L支架 + Y 轴电机 + 红激光
    c.rect(340, 405, 130, 85, fill="#eff6ff", stroke="#2563eb", sw=2, rx=6)
    c.text(405, 438, "X轴 Emm42_V5", size=13, fill="#1e3a8a", bold=True)
    c.text(405, 462, "水平偏航 Yaw (左右)", size=11, fill="#1e40af")
    # 轴与 L 支架
    c.rect(395, 365, 20, 40, fill="#64748b", stroke="#334155", sw=1.5, rx=2)
    c.polyline([(405, 365), (405, 330), (340, 330)], stroke="#334155", sw=6)
    # Y 轴电机
    c.rect(340, 245, 130, 85, fill="#eff6ff", stroke="#2563eb", sw=2, rx=6)
    c.text(405, 278, "Y轴 Emm42_V5", size=13, fill="#1e3a8a", bold=True)
    c.text(405, 302, "垂直俯仰 Pitch (上下)", size=11, fill="#1e40af")
    # 红激光笔
    c.rect(355, 165, 100, 46, fill="#fee2e2", stroke="#dc2626", sw=2, rx=6)
    c.text(405, 188, "650nm 红激光", size=12, fill="#991b1b", bold=True)
    c.line(405, 211, 405, 245, stroke="#475569", sw=4)
    c.line(455, 188, 555, 188, stroke="#dc2626", sw=3, dash="6,3", arrow="red")
    c.text(515, 170, "射向1m白屏", size=11, fill="#dc2626", bold=True)
    c.text(310, 560, "优点：识别旋转 A4 矩形时画面完全静止，无透视畸变抖动", size=12, fill="#475569", bold=True)

    # 右侧：绿光系统
    c.rect(620, 84, 540, 505, fill="#ffffff", stroke="#16a34a", sw=2.2, rx=12)
    c.rect(620, 84, 540, 40, fill="#f0fdf4", stroke="#16a34a", sw=2, rx=10)
    c.text(890, 104, "B. 绿光自动追踪系统（云台随动摄像头方案）", size=16, fill="#166534", bold=True)

    c.rect(660, 490, 460, 42, fill="#cbd5e1", stroke="#334155", sw=2, rx=6)
    c.text(890, 511, "独立底座（放置于两侧 0.4m~1.0m 线段任意处）", size=13, fill="#0f172a", bold=True)

    # 底座上的 K230 + 蜂鸣器 + 按键
    c.rect(675, 420, 130, 62, fill="#e0f2fe", stroke="#0284c7", sw=2, rx=8)
    c.text(740, 442, "绿光 K230 主板", size=12, fill="#0369a1", bold=True)
    c.text(740, 463, "+ 按键 + 蜂鸣器", size=11, fill="#0369a1")

    # X 轴 -> Y 轴 -> 随动激光+摄像头一体
    c.rect(910, 405, 130, 85, fill="#eff6ff", stroke="#2563eb", sw=2, rx=6)
    c.text(975, 438, "X轴 Emm42_V5", size=13, fill="#1e3a8a", bold=True)
    c.text(975, 462, "水平偏航 Yaw (左右)", size=11, fill="#1e40af")
    c.rect(965, 365, 20, 40, fill="#64748b", stroke="#334155", sw=1.5, rx=2)
    c.rect(910, 275, 130, 85, fill="#eff6ff", stroke="#2563eb", sw=2, rx=6)
    c.text(975, 308, "Y轴 Emm42_V5", size=13, fill="#1e3a8a", bold=True)
    c.text(975, 332, "垂直俯仰 Pitch (上下)", size=11, fill="#1e40af")

    # 刚性一体化随动摆臂
    c.rect(890, 145, 170, 96, fill="#dcfce7", stroke="#15803d", sw=2.2, rx=8)
    c.text(975, 166, "随动摆臂（刚性固连）", size=12, fill="#14532d", bold=True)
    c.badge(905, 180, 140, 24, "摄像头（紧贴激光）", bg="#e0f2fe", stroke="#0284c7", fg="#0369a1", size=11)
    c.badge(905, 210, 140, 24, "532nm 绿激光模组", bg="#bbf7d0", stroke="#16a34a", fg="#14532d", size=11)
    c.line(975, 241, 975, 275, stroke="#475569", sw=4)

    # 延长柔性排线（加余量防扯断）
    c.path("M 740 420 C 740 240, 820 200, 890 192", stroke="#ea580c", sw=2.5, dash="5,3", arrow="orange")
    c.text(705, 295, "柔性 FPC 排线\n(留足余量防拉扯)", size=11, fill="#c2410c", bold=True)

    c.line(1060, 222, 1145, 222, stroke="#16a34a", sw=3, dash="6,3", arrow="green")
    c.line(1060, 192, 1145, 192, stroke="#0284c7", sw=2, dash="5,4", arrow="blue")
    c.text(890, 560, "优点：无论绿光云台摆在左右哪一侧，都能直接看清并咬住红斑", size=12, fill="#475569", bold=True)
    return c


def draw_03_field_layout():
    """图 3：1 米标准测试场地平面布置与尺寸图"""
    c = SvgCanvas(1100, 660, bg="#f8fafc")
    c.text(550, 32, "2023 电赛 E 题：1 米标准测试场地尺寸与放置线段示意图", size=21, bold=True)
    c.text(550, 58, "所有单位与边界均严格遵循赛题要求，复现时用卷尺在桌面贴美纹纸定位即可", size=13, fill="#475569")

    # 白色屏幕 (有效区域 > 0.6m x 0.6m)
    c.rect(250, 85, 600, 295, fill="#ffffff", stroke="#334155", sw=2.5, rx=6)
    c.text(550, 105, "白色哑光屏幕（有效面积 > 0.6 m × 0.6 m，屏幕上不得有任何电子元件）", size=13, fill="#0f172a", bold=True)

    # 0.5m x 0.5m 铅笔正方形
    c.rect(405, 128, 290, 232, fill="#f8fafc", stroke="#64748b", sw=1.8, rx=0, dash="4,3")
    c.text(550, 143, "0.50 m × 0.50 m 铅笔正方形（线宽 ≤ 1 mm）", size=12, fill="#475569", bold=True)

    # 屏幕原点 (0,0)
    c.line(518, 244, 542, 244, stroke="#475569", sw=2)
    c.line(530, 232, 530, 256, stroke="#475569", sw=2)
    c.text(508, 274, "中心原点 (0, 0)", size=11, fill="#334155", bold=True)

    # 旋转的 A4 靶纸 (1.8cm 黑胶带) — 放在右侧区域避免遮挡原点文字
    a4_pts = [(615, 162), (719, 194), (685, 304), (581, 272)]
    c.polygon(a4_pts, fill="#ffffff", stroke="#0f172a", sw=7)
    c.text(650, 233, "A4 靶纸\n(1.8cm黑胶带)", size=10.5, fill="#0f172a", bold=True)

    # 红绿光斑示例
    c.circle(631, 174, 7, fill="#ef4444", stroke="#991b1b", sw=1.5)
    c.circle(616, 184, 7, fill="#22c55e", stroke="#166534", sw=1.5)
    c.text(496, 178, "红/绿光斑 ≤1cm", size=11, fill="#dc2626", bold=True)
    c.line(546, 178, 605, 182, stroke="#dc2626", sw=1.4, arrow="red")

    # 垂直距离 L = 1.00 m
    c.line(550, 382, 550, 515, stroke="#2563eb", sw=2.5, arrow="blue", arrow_start="blue")
    c.badge(475, 434, 150, 28, "垂直距离 L = 1.00 m", bg="#eff6ff", stroke="#2563eb", fg="#1e3a8a", size=12)

    # 红光云台（正前方中心）
    c.rect(495, 520, 110, 56, fill="#fee2e2", stroke="#dc2626", sw=2.2, rx=8)
    c.text(550, 540, "红光云台", size=14, fill="#991b1b", bold=True)
    c.text(550, 560, "正对原点", size=11, fill="#7f1d1d")

    # 左右放置线段 (与屏幕平行，距红光 0.4m ~ 1.0m)
    # 左侧线段
    c.line(90, 548, 375, 548, stroke="#16a34a", sw=6)
    c.line(90, 535, 90, 561, stroke="#16a34a", sw=2.5)
    c.line(375, 535, 375, 561, stroke="#16a34a", sw=2.5)
    c.text(232, 525, "左侧绿光放置线段（距红光 >0.4m 且 <1.0m）", size=12, fill="#166534", bold=True)
    c.rect(185, 568, 96, 44, fill="#dcfce7", stroke="#16a34a", sw=2, rx=8)
    c.text(233, 590, "绿光云台(可选)", size=11, fill="#14532d", bold=True)

    # 右侧线段
    c.line(725, 548, 1010, 548, stroke="#16a34a", sw=6)
    c.line(725, 535, 725, 561, stroke="#16a34a", sw=2.5)
    c.line(1010, 535, 1010, 561, stroke="#16a34a", sw=2.5)
    c.text(868, 525, "右侧绿光放置线段（距红光 >0.4m 且 <1.0m）", size=12, fill="#166534", bold=True)
    c.rect(820, 568, 96, 44, fill="#dcfce7", stroke="#16a34a", sw=2, rx=8)
    c.text(868, 590, "绿光云台(可选)", size=11, fill="#14532d", bold=True)

    # 间距标注 0.4m
    c.line(375, 590, 495, 590, stroke="#64748b", sw=1.8, dash="4,3", arrow="gray", arrow_start="gray")
    c.text(435, 608, "> 0.4 m", size=11, fill="#475569", bold=True)
    c.line(605, 590, 725, 590, stroke="#64748b", sw=1.8, dash="4,3", arrow="gray", arrow_start="gray")
    c.text(665, 608, "> 0.4 m", size=11, fill="#475569", bold=True)

    # 激光束示意（从右侧绿光与中间红光分别打向右上靶纸，避开中心原点文字）
    c.line(868, 568, 623, 191, stroke="#16a34a", sw=2, dash="5,4", arrow="green")
    c.line(550, 520, 631, 182, stroke="#dc2626", sw=2, dash="5,4", arrow="red")
    return c


def draw_04_polar_and_homography():
    """图 4：极角顺时针角点排序与四点单应性映射图解"""
    c = SvgCanvas(1160, 520, bg="#f8fafc")
    c.text(580, 30, "视觉关键算法：A4 角点「极角顺时针排序」与「四点单应性透视映射 H」", size=20, bold=True)

    # 左图：极角排序
    c.rect(40, 62, 500, 420, fill="#ffffff", stroke="#334155", sw=2, rx=10)
    c.text(290, 88, "1. 极角排序（解决旋转后角点乱跳导致走对角线）", size=14, fill="#0f172a", bold=True)
    # 图像坐标轴 (+x右, +y下)
    c.line(85, 120, 210, 120, stroke="#475569", sw=2, arrow="gray")
    c.text(225, 120, "+u (右)", size=12, fill="#475569", anchor="start")
    c.line(85, 120, 85, 220, stroke="#475569", sw=2, arrow="gray")
    c.text(85, 236, "+v (下)", size=12, fill="#475569")

    # 旋转矩形
    pts = [(195, 185), (385, 225), (345, 385), (155, 345)]
    c.polygon(pts, fill="#f1f5f9", stroke="#0f172a", sw=4)
    # 中心
    xc, yc = 270, 285
    c.circle(xc, yc, 5, fill="#2563eb", stroke="#ffffff", sw=1.5)
    c.badge(xc - 46, yc + 16, 92, 22, "中心 (xc, yc)", bg="#ffffff", stroke="#93c5fd", fg="#1d4ed8", size=11)
    # 射线与顺时针箭头
    labels = ["P0(左上): θ≈-135°", "P1(右上): θ≈-45°", "P2(右下): θ≈+45°", "P3(左下): θ≈+135°"]
    offsets = [(-15, -20), (15, -18), (15, 20), (-15, 22)]
    for i, ((px, py), lbl, (ox, oy)) in enumerate(zip(pts, labels, offsets)):
        c.line(xc, yc, px, py, stroke="#94a3b8", sw=1.5, dash="4,3")
        c.circle(px, py, 7, fill="#16a34a", stroke="#ffffff", sw=1.5)
        c.text(px + ox, py + oy, lbl, size=11, fill="#0f172a", bold=True)
        nx, ny = pts[(i + 1) % 4]
        mx, my = (px + nx) / 2, (py + ny) / 2
        c.line(px, py, px + (nx - px) * 0.65, py + (ny - py) * 0.65, stroke="#dc2626", sw=2.5, arrow="red")
    c.text(290, 452, "按 θ = atan2(v - yc, u - xc) 升序排列 => 严格顺时针", size=12.5, fill="#dc2626", bold=True)

    # 中间映射箭头
    c.line(550, 270, 625, 270, stroke="#2563eb", sw=3.5, arrow="blue")
    c.badge(546, 224, 84, 30, "单应矩阵 H", bg="#eff6ff", stroke="#2563eb", fg="#1e3a8a", size=12)

    # 右图：物理屏幕坐标系
    c.rect(635, 62, 485, 420, fill="#ffffff", stroke="#334155", sw=2, rx=10)
    c.text(877, 88, "2. 映射到屏幕物理坐标系 (单位：米)", size=14, fill="#0f172a", bold=True)
    # 0.5m 基准标定框（透视校正后变为规则正方形）
    c.rect(725, 138, 305, 260, fill="#f8fafc", stroke="#64748b", sw=2, dash="5,4")
    c.line(877, 118, 877, 420, stroke="#94a3b8", sw=1.5, arrow_start="gray")
    c.line(695, 268, 1065, 268, stroke="#94a3b8", sw=1.5, arrow="gray")
    c.text(892, 122, "+Y (上)", size=11, fill="#475569", anchor="start")
    c.text(1055, 254, "+X (右)", size=11, fill="#475569")

    # 标定四角
    sq = [
        (725, 138, "(-0.25, +0.25)"),
        (1030, 138, "(+0.25, +0.25)"),
        (1030, 398, "(+0.25, -0.25)"),
        (725, 398, "(-0.25, -0.25)"),
    ]
    for sx, sy, st in sq:
        c.circle(sx, sy, 5, fill="#2563eb", stroke="#ffffff", sw=1.5)
        c.text(sx, sy - 14 if sy < 268 else sy + 16, st, size=10.5, fill="#1e40af", bold=True, mono=True)

    # 映射后的规则 A4 矩形（带插补点）
    a4_phys = [(815, 195), (955, 225), (930, 342), (790, 312)]
    c.polygon(a4_phys, fill="#dcfce7", stroke="#16a34a", sw=2.5)
    for (ax, ay), idx in zip(a4_phys, range(4)):
        c.circle(ax, ay, 5, fill="#dc2626", stroke="#ffffff", sw=1.5)
    c.badge(810, 245, 130, 44, "真实物理 A4 轨迹\n(直线插补 60 点/边)", bg="#dcfce7", stroke="#16a34a", fg="#14532d", size=11)
    c.text(877, 452, "自动消除相机偏心与倾斜导致的梯形畸变", size=12.5, fill="#16a34a", bold=True)
    return c


def draw_05_gimbal_geometry():
    """图 5：三维云台逆运动学三角函数几何图"""
    c = SvgCanvas(980, 500, bg="#f8fafc")
    c.text(490, 30, "二维云台三维空间几何逆解（屏幕坐标 (X, Y) → 电机偏航角 α / 俯仰角 β）", size=19, bold=True)

    # 白色屏幕斜视图
    scr = [(580, 90), (880, 125), (880, 415), (580, 380)]
    c.polygon(scr, fill="#ffffff", stroke="#334155", sw=2.5)
    c.text(730, 125, "1m 外白色屏幕平面", size=13, fill="#334155", bold=True)

    # 云台原点 O
    ox, oy = 160, 310
    # 屏幕原点 S (0, 0)
    sx, sy = 700, 275
    # 水平投影点 P (X, 0)
    px, py = 795, 322
    # 最终目标点 T (X, Y)
    tx, ty = 795, 188

    # 三角边连线
    c.line(ox, oy, sx, sy, stroke="#334155", sw=2.5)
    c.text(535, 272, "垂直距离 L = 1.00 m", size=13, fill="#0f172a", bold=True)

    c.line(sx, sy, px, py, stroke="#2563eb", sw=2.5)
    c.text(764, 294, "X", size=13, fill="#2563eb", bold=True)

    c.line(ox, oy, px, py, stroke="#2563eb", sw=2.2, dash="5,4")
    c.text(470, 338, "水平斜距 √(X² + L²)", size=12.5, fill="#1d4ed8", bold=True)

    c.line(px, py, tx, ty, stroke="#16a34a", sw=2.5)
    c.text(814, 255, "Y", size=13, fill="#16a34a", bold=True)

    c.line(ox, oy, tx, ty, stroke="#dc2626", sw=2.8, arrow="red")
    c.text(455, 222, "实际激光束", size=12.5, fill="#dc2626", bold=True)

    # 关键点标注
    c.circle(ox, oy, 7, fill="#0f172a", stroke="#ffffff", sw=2)
    c.text(138, 338, "云台中心 O", size=13, fill="#0f172a", bold=True)
    c.circle(sx, sy, 5, fill="#475569", stroke="#ffffff", sw=1.5)
    c.text(668, 260, "原点 (0,0)", size=11.5, fill="#475569", bold=True)
    c.circle(px, py, 5, fill="#2563eb", stroke="#ffffff", sw=1.5)
    c.text(835, 326, "(X, 0)", size=11.5, fill="#2563eb", bold=True)
    c.circle(tx, ty, 7, fill="#dc2626", stroke="#ffffff", sw=2)
    c.text(832, 176, "目标点 (X, Y)", size=12, fill="#dc2626", bold=True)

    # 角度弧线与公式框
    c.path("M 295 301 A 135 135 0 0 1 295 313", stroke="#2563eb", sw=2.5)
    c.text(314, 313, "α", size=14, fill="#2563eb", bold=True)
    c.path("M 275 312 A 115 115 0 0 0 272 288", stroke="#dc2626", sw=2.5)
    c.text(290, 282, "β", size=14, fill="#dc2626", bold=True)

    c.rect(50, 390, 480, 88, fill="#ffffff", stroke="#cbd5e1", sw=1.8, rx=8)
    c.text(290, 414, "偏航角 (Yaw)：  α = atan2( X , L )", size=14, fill="#1e3a8a", bold=True, mono=True)
    c.text(290, 442, "俯仰角 (Pitch)：β = atan2( Y , sqrt(X² + L²) )", size=14, fill="#991b1b", bold=True, mono=True)
    c.text(290, 464, "脉冲换算：Pulses = round( θ / 360° × 200 × 细分倍数 )", size=12, fill="#475569")
    return c


def draw_06_debug_roadmap():
    """图 6：零基础 6 步通关调试路线图"""
    c = SvgCanvas(1220, 440, bg="#f8fafc")
    c.text(610, 32, "零基础 0→1 通关调试路线图（切勿跳过测试直接烧整机代码！）", size=20, bold=True)

    steps = [
        ("Stage 1", "单外设测试", "test1_key_led_buzzer.py\n验证按键 / LED / 蜂鸣器", "#f3e8ff", "#7c3aed"),
        ("Stage 2", "电机串口测试", "test2_emm_v5_motor.py\n验证转向与 ±5° 精准定位", "#dbeafe", "#2563eb"),
        ("Stage 3", "激光低曝光阈值", "test3_camera_laser_blob.py\n调低曝光拾取红/绿 LAB 阈值", "#fef3c7", "#d97706"),
        ("Stage 4", "A4 极角排序", "test4_camera_a4_rect.py\n验证任意旋转下 0-1-2-3 顺时针", "#ffedd5", "#ea580c"),
        ("Stage 5", "红光标定联调", "test5 + src/red_target\n填四点像素，测基础 1~4 项", "#fee2e2", "#dc2626"),
        ("Stage 6", "绿光 PID 与脱机", "src/green_tracker + export_sd\n调 P/D/死区，拷 TF 卡脱机验收", "#dcfce7", "#16a34a"),
    ]

    for i, (tag, title, body, bg, st) in enumerate(steps):
        col = i % 3
        row = i // 3
        x = 55 + col * 395
        y = 75 + row * 180
        c.rect(x, y, 335, 130, fill="#ffffff", stroke=st, sw=2.2, rx=10)
        c.rect(x, y, 335, 34, fill=bg, stroke=st, sw=1.5, rx=8)
        c.text(x + 167, y + 17, f"{tag} · {title}", size=14, fill="#0f172a", bold=True)
        b1, b2 = body.split("\n")
        c.text(x + 167, y + 66, b1, size=12.5, fill=st, bold=True, mono=True)
        c.text(x + 167, y + 98, b2, size=12, fill="#334155")

        if col < 2:
            c.line(x + 335, y + 65, x + 395, y + 65, stroke="#475569", sw=2.5, arrow="gray")
        elif row == 0:
            # 折返箭头：Stage 3 -> Stage 4
            c.polyline([(x + 167, y + 130), (x + 167, y + 155), (222, y + 155), (222, y + 180)], stroke="#475569", sw=2.5, arrow="gray")

    return c


def draw_07_jetson_nano_wiring():
    """图 7：Jetson Nano B01 单板方案实物级接口与两种云台驱动接法图"""
    c = SvgCanvas(1280, 790, bg="#f8fafc")
    c.text(640, 32, "NVIDIA Jetson Nano B01 单板毕设方案：接线全景与双模式适配图", size=22, bold=True)
    c.text(640, 58, "⚠ 核心防烧板红线：DC 圆口仅限 5V⎓4A 供电（严禁插 12V！）；40Pin 全部为 3.3V 电平；舵机动力必须单独供电", size=13, fill="#dc2626", bold=True)

    # 1. 顶部：供电与摄像头
    c.rect(70, 88, 360, 110, fill="#fef2f2", stroke="#dc2626", sw=2.2, rx=10)
    c.text(250, 114, "5V⎓4A DC 稳压电源适配器", size=15, fill="#991b1b", bold=True)
    c.text(250, 140, "接入左下角 J25 圆口（需确认 J48 跳线帽已插上）", size=12, fill="#7f1d1d")
    c.text(250, 168, "禁止用普通 5V2A 手机头或插错 12V 电源！", size=12, fill="#dc2626", bold=True)

    c.rect(470, 88, 340, 110, fill="#e0f2fe", stroke="#0284c7", sw=2.2, rx=10)
    c.text(640, 114, "全局摄像头（二选一，正对 1m 白屏）", size=15, fill="#0369a1", bold=True)
    c.text(640, 142, "推荐：USB 免驱摄像头（直接插底部 USB 3.0 口）", size=12, fill="#0c4a6e")
    c.text(640, 168, "或：IMX219 CSI 排线摄像头（接左侧 CSI0 口）", size=12, fill="#0c4a6e")

    c.rect(850, 88, 360, 110, fill="#f0fdf4", stroke="#16a34a", sw=2.2, rx=10)
    c.text(1030, 114, "外部 5V/12V 云台独立动力电源", size=15, fill="#166534", bold=True)
    c.text(1030, 142, "专供 4 个舵机/电机与激光模组（与 Jetson 共地）", size=12, fill="#14532d")
    c.text(1030, 168, "切勿从 Jetson 40Pin 5V 脚直接拉大电流给舵机！", size=12, fill="#dc2626", bold=True)

    # 2. 中央 Jetson Nano 主板框
    c.rect(70, 240, 1140, 175, fill="#ffffff", stroke="#0f172a", sw=2.6, rx=12)
    c.rect(70, 240, 1140, 38, fill="#0f172a", stroke="#0f172a", sw=1, rx=10)
    c.text(640, 259, "NVIDIA Jetson Nano B01 开发板（Ubuntu + Python3 + OpenCV，单视觉主机处理全屏）", size=14, fill="#ffffff", bold=True)

    c.badge(95, 290, 230, 34, "J25 DC 5V4A 口 + J48跳线帽", bg="#fee2e2", stroke="#dc2626", fg="#991b1b", size=11)
    c.badge(490, 290, 300, 34, "USB 3.0 口 / 左侧 CSI0 排线口", bg="#dbeafe", stroke="#2563eb", fg="#1e3a8a", size=11)
    c.badge(860, 290, 320, 34, "USB口 (接USB转TTL) / Pin 8,10 (/dev/ttyTHS1)", bg="#ffedd5", stroke="#ea580c", fg="#9a3412", size=11)

    c.line(210, 198, 210, 290, stroke="#dc2626", sw=2.6, arrow="red")
    c.line(640, 198, 640, 290, stroke="#2563eb", sw=2.6, arrow="blue")

    c.text(640, 344, "J41 40Pin 排针（全部为 3.3V 电平；物理排针号 BOARD 编号如下）", size=12.5, fill="#334155", bold=True)
    c.badge(95, 368, 255, 34, "Pin1(3.3V) Pin3(SDA) Pin5(SCL) Pin6(GND)", bg="#dcfce7", stroke="#16a34a", fg="#166534", size=10.5, mono=True)
    c.badge(370, 368, 215, 34, "Pin11(启动) / Pin13(急停) + GND", bg="#f3e8ff", stroke="#7c3aed", fg="#5b21b6", size=10.5, mono=True)
    c.badge(605, 368, 200, 34, "Pin15(LED) / Pin16(蜂鸣器)", bg="#fef9c3", stroke="#ca8a04", fg="#854d0e", size=10.5, mono=True)
    c.badge(825, 368, 245, 34, "Pin6/9/14 (GND 共地汇流点)", bg="#e2e8f0", stroke="#334155", fg="#0f172a", size=10.5, mono=True)

    # 3. 底部两大可选执行器分支 + 外设
    # 分支 A：PCA9685 控普通舵机（无 STM32）
    c.rect(70, 480, 380, 245, fill="#f0fdf4", stroke="#16a34a", sw=2.2, rx=10)
    c.text(260, 506, "方案 A（最省事，无需 STM32）：PCA9685 驱动板", size=13.5, fill="#166534", bold=True)
    c.text(260, 530, "config.py 设 ACTUATOR_TYPE = \"pca9685\"", size=11.5, fill="#15803d", mono=True, bold=True)
    c.badge(95, 550, 330, 34, "I2C 接线：3.3V→VCC | SDA→Pin3 | SCL→Pin5 | GND→Pin6", bg="#ffffff", stroke="#16a34a", fg="#0f172a", size=10.5)
    c.badge(95, 594, 330, 32, "绿色 V+ 端子接独立 5V 舵机电源（非 Jetson 供电）", bg="#fee2e2", stroke="#dc2626", fg="#991b1b", size=10.5)
    c.text(260, 650, "CH0: 红光Yaw | CH1: 红光Pitch\nCH2: 绿光Yaw | CH3: 绿光Pitch", size=11.5, fill="#1e293b", bold=True)
    c.text(260, 700, "直接驱动实验室现有 4 个普通 3 线 PWM 舵机", size=11, fill="#475569")
    c.line(225, 402, 225, 480, stroke="#16a34a", sw=2.6, arrow="green")

    # 中间：按键 & 声光外设
    c.rect(475, 480, 320, 245, fill="#ffffff", stroke="#7c3aed", sw=2, rx=10)
    c.text(635, 506, "实体按键与锁定声光报警（可选）", size=13.5, fill="#5b21b6", bold=True)
    c.text(635, 530, "未接实体按键时，直接用键盘 1/2/3/g/空格 调试", size=11, fill="#475569")
    c.badge(495, 554, 280, 42, "KEY_START → Pin11 + GND\nKEY_PAUSE → Pin13 + GND", bg="#f3e8ff", stroke="#7c3aed", fg="#5b21b6", size=11)
    c.badge(495, 608, 280, 42, "LED 指示灯 → Pin15 (串330Ω) + GND\n3.3V 有源蜂鸣器 → Pin16 + 3.3V + GND", bg="#fef9c3", stroke="#ca8a04", fg="#854d0e", size=11)
    c.text(635, 684, "config.py 设 USE_PHYSICAL_GPIO = True 开启", size=11, fill="#334155", mono=True, bold=True)
    c.line(480, 402, 530, 480, stroke="#7c3aed", sw=2.2, arrow="purple")
    c.line(705, 402, 705, 480, stroke="#ca8a04", sw=2.2, arrow="orange")

    # 分支 B：串口连接实验室现有 STM32
    c.rect(820, 480, 390, 245, fill="#fff7ed", stroke="#ea580c", sw=2.2, rx=10)
    c.text(1015, 506, "方案 B（已有现成 STM32 控云台）：串口联动", size=13.5, fill="#9a3412", bold=True)
    c.text(1015, 530, "config.py 设 ACTUATOR_TYPE = \"serial_mcu\"", size=11.5, fill="#c2410c", mono=True, bold=True)
    c.badge(845, 550, 340, 36, "USB转TTL模块 (打到3.3V档) → TX↔RX 交叉接 STM32", bg="#ffffff", stroke="#ea580c", fg="#0f172a", size=10.5)
    c.badge(845, 596, 340, 32, "或 Pin8(TX)→STM32_RX | Pin10(RX)→STM32_TX | 共地", bg="#ffedd5", stroke="#ea580c", fg="#9a3412", size=10.5)
    c.text(1015, 654, "串口协议帧 (115200 bps)：\n#A,<ry*100>,<rp*100>,<gy*100>,<gp*100>,<pause>!", size=11, fill="#1e293b", bold=True, mono=True)
    c.text(1015, 700, "适合实验室原本就用 STM32 控 PWM 舵机/步进电机", size=11, fill="#475569")
    c.line(1135, 324, 1135, 480, stroke="#ea580c", sw=2.6, arrow="orange")

    # 独立电源绕行底部空白通道连线到方案 A（避免横穿中间卡片）
    c.polyline([(1210, 143), (1250, 143), (1250, 736), (260, 736), (260, 725)], stroke="#dc2626", sw=2.2, dash="5,4", arrow="red")
    c.text(1248, 430, "独立\n5V", size=10.5, fill="#dc2626", bold=True)

    c.rect(70, 750, 1140, 32, fill="#f1f5f9", stroke="#cbd5e1", sw=1, rx=6)
    c.text(640, 766, "提示：5V 激光模组（红/绿）直接接独立 5V 电源和开关；无论用方案 A 还是方案 B，所有 GND（电源/Jetson/驱动板/STM32）必须连成共地！", size=11.5, fill="#334155")
    return c


def draw_08_raspberry_pi_wiring():
    """图 8：树莓派 5 + OAK-D Pro W + PCA9685 + WHEELTEC S20F(270°) 最终接线全景图"""
    c = SvgCanvas(1300, 830, bg="#f8fafc")
    c.text(650, 30, "树莓派 5 + OAK-D Pro W + PCA9685 + S20F(270°) 最终接线全景图", size=21, bold=True)
    c.text(650, 56, "⚠ 安全红线：40Pin 均为 3.3V；PCA9685 左端 VCC 接 Pin1(3.3V)，OE/V+ 悬空！4 个 270° 大舵机务必独立 5V 5A 供电并与树莓派共地！", size=12.5, fill="#dc2626", bold=True)

    # 1. 顶部：供电、OAK-D Pro W、独立 5V 5A 电源
    c.rect(60, 84, 355, 112, fill="#fef2f2", stroke="#dc2626", sw=2.2, rx=10)
    c.text(237, 108, "① 树莓派 Type-C 供电电源", size=14.5, fill="#991b1b", bold=True)
    c.text(237, 134, "Pi 5 需 5V⎓5A（Pi 4B 需 5V⎓3A）", size=12, fill="#7f1d1d")
    c.text(237, 160, "仅给主板与 OAK-D 供电，不带舵机动力", size=11.5, fill="#dc2626", bold=True)

    c.rect(445, 84, 390, 112, fill="#e0f2fe", stroke="#0284c7", sw=2.2, rx=10)
    c.text(640, 108, "② Luxonis OAK-D Pro W 全局相机", size=14.5, fill="#0369a1", bold=True)
    c.text(640, 134, "USB-C 锁紧线 → 插树莓派【蓝色 USB 3.0 口】", size=12, fill="#0c4a6e", bold=True)
    c.text(640, 160, "depthai 取中间彩摄 CAM_A（兼容 Picamera2/USB）", size=11.5, fill="#0c4a6e")

    c.rect(865, 84, 355, 112, fill="#f0fdf4", stroke="#16a34a", sw=2.2, rx=10)
    c.text(1042, 108, "③ 独立 5V⎓5A 舵机动力电源", size=14.5, fill="#166534", bold=True)
    c.text(1042, 134, "配 DC5.5*2.1 转螺丝端子母头（红+/黑-）", size=12, fill="#14532d")
    c.text(1042, 160, "严禁接入 12V！严禁从树莓派 5V 排针带 S20F！", size=11.5, fill="#dc2626", bold=True)

    # 2. 中央树莓派主板
    c.rect(60, 232, 1160, 168, fill="#ffffff", stroke="#be123c", sw=2.6, rx=12)
    c.rect(60, 232, 1160, 36, fill="#be123c", stroke="#be123c", sw=1, rx=10)
    c.text(640, 250, "树莓派 Raspberry Pi 5 主控板（~/venv_23e：OpenCV 4.10 + depthai 3.x + ServoKit + gpiozero）", size=13.5, fill="#ffffff", bold=True)

    c.badge(90, 282, 240, 32, "USB-C 5V 主板供电口", bg="#fee2e2", stroke="#dc2626", fg="#991b1b", size=11)
    c.badge(475, 282, 330, 32, "蓝色 USB 3.0 接口（接 OAK-D Pro W）", bg="#dbeafe", stroke="#2563eb", fg="#1e3a8a", size=11)
    c.badge(865, 282, 325, 32, "串口备用：Pin8(TX) / Pin10(RX) / ttyUSB0", bg="#ffedd5", stroke="#ea580c", fg="#9a3412", size=11)

    c.line(210, 196, 210, 282, stroke="#dc2626", sw=2.5, arrow="red")
    c.line(640, 196, 640, 282, stroke="#2563eb", sw=2.5, arrow="blue")

    c.text(640, 332, "40Pin GPIO 排针（3.3V 逻辑电平；gpiozero 代码按 BCM 编号，括号外为物理引脚号）", size=12, fill="#334155", bold=True)
    c.badge(85, 354, 345, 34, "I2C: Pin1(3.3V) Pin3(SDA) Pin5(SCL) Pin6(GND)", bg="#dcfce7", stroke="#16a34a", fg="#166534", size=10.5, mono=True)
    c.badge(445, 354, 245, 34, "按键: Pin11(BCM17) Pin13(BCM27)", bg="#f3e8ff", stroke="#7c3aed", fg="#5b21b6", size=10.5, mono=True)
    c.badge(705, 354, 265, 34, "报警: Pin15(BCM22) Pin16(BCM23)", bg="#fef9c3", stroke="#ca8a04", fg="#854d0e", size=10.5, mono=True)
    c.badge(985, 354, 205, 34, "Pin6/9/14/20 (GND 共地)", bg="#e2e8f0", stroke="#334155", fg="#0f172a", size=10.5, mono=True)

    # 3. 底部左侧：PCA9685 (HW-170) + 4个 WHEELTEC S20F 270°
    c.rect(60, 446, 595, 326, fill="#f0fdf4", stroke="#16a34a", sw=2.2, rx=10)
    c.text(357, 472, "方案 A（主力推荐）：PCA9685 (HW-170) + WHEELTEC S20F (270°)", size=14, fill="#166534", bold=True)
    c.text(357, 496, "config.py: ACTUATOR_TYPE=\"pca9685\" | SERVO_RANGE_DEG=270.0 | SERVO_ZERO_DEG=135.0", size=10.5, fill="#15803d", mono=True, bold=True)

    c.badge(80, 514, 555, 42, "左端 6 针仅插 4 根：Pin1(3.3V)→VCC | Pin3→SDA | Pin5→SCL | Pin6→GND\n（OE 与 V+ 排针悬空不插！绿色螺丝端子拧入独立 5V 5A 电源 +/-）", bg="#ffffff", stroke="#16a34a", fg="#0f172a", size=10.5)

    c.badge(80, 566, 268, 86, "CH0：红光云台 Yaw（底座）\n线序：棕=GND / 红=V+ / 黄=PWM\n\nCH1：红光云台 Pitch（上支架）\n线序：黑=GND / 红=V+ / 白=PWM", bg="#fef2f2", stroke="#dc2626", fg="#7f1d1d", size=10.5)
    c.badge(367, 566, 268, 86, "CH2：绿光云台 Yaw（第2套）\n线序：棕=GND / 红=V+ / 黄=PWM\n\nCH3：绿光云台 Pitch（第2套）\n线序：黑=GND / 红=V+ / 白=PWM", bg="#dcfce7", stroke="#15803d", fg="#14532d", size=10.5)

    c.badge(80, 664, 555, 46, "⚠ 单云台先调试：先只插 CH0/CH1 设好中位(135° / 1500μs)再拧紧 U 型金属支架\n三色针对应：最上黄针=PWM信号 | 中红针=5V正极 | 最下黑针=GND负极", bg="#fffbeb", stroke="#d97706", fg="#92400e", size=10.5)
    c.text(357, 742, "上机前先运行：sudo i2cdetect -y 1（应看到 40 地址，无 40 则查 SDA/SCL/VCC）", size=11, fill="#1e293b", bold=True)
    c.line(245, 388, 245, 446, stroke="#16a34a", sw=2.6, arrow="green")

    # 4. 底部右上：红绿激光笔接线与绝缘要点
    c.rect(675, 446, 545, 162, fill="#fff7ed", stroke="#ea580c", sw=2.2, rx=10)
    c.text(947, 470, "红光 / 绿光激光头独立供电与安装", size=13.5, fill="#9a3412", bold=True)
    c.badge(695, 490, 505, 48, "🔴 红光：650nm <5mW 可调焦玻璃镜 (5V 版)\n接独立 5V 电源（红正黑负），拧固前在 1m 处调焦把光斑缩到 ≤1cm", bg="#fef2f2", stroke="#dc2626", fg="#7f1d1d", size=10.5)
    c.badge(695, 546, 505, 50, "🟢 绿光：532nm 5mW 点状 (3V 版 + 2节5号电池盒带开关)\n禁止接 5V！尾部裸露小板+按钮用黑胶带压紧常亮并全包绝缘防碰金属架短路", bg="#f0fdf4", stroke="#16a34a", fg="#14532d", size=10.5)

    # 5. 底部右下：实体按键/报警 & STM32 备用
    c.rect(675, 622, 545, 150, fill="#ffffff", stroke="#7c3aed", sw=2, rx=10)
    c.text(947, 644, "可选外设：声光报警 / 实体按键 / STM32 串口备用", size=13, fill="#5b21b6", bold=True)
    c.badge(695, 664, 248, 52, "按键(可选)：Pin11/13 + GND\n有源蜂鸣器：Pin16 + 3.3V/GND\nLED(串330Ω)：Pin15 + GND", bg="#f3e8ff", stroke="#7c3aed", fg="#5b21b6", size=10)
    c.badge(955, 664, 245, 52, "方案B(STM32下位机备用)：\nPin8(TX)→RX / Pin10(RX)→TX\nACTUATOR_TYPE=\"serial_mcu\"", bg="#fff7ed", stroke="#ea580c", fg="#9a3412", size=10)
    c.text(947, 742, "平时用电脑键鼠控制可先留 USE_PHYSICAL_GPIO = False，接了蜂鸣器再改 True", size=10.5, fill="#475569")

    c.line(565, 388, 720, 622, stroke="#7c3aed", sw=2, arrow="purple")
    # 串口备用从右侧走外廊进入右下角 STM32 模块（不遮挡其他模块）
    c.polyline([(1190, 298), (1234, 298), (1234, 690), (1220, 690)], stroke="#ea580c", sw=2, dash="4,4", arrow="orange")

    # 独立 5V 5A 走最右侧红色母线，分别接入红光激光头(y=514)与底部 PCA9685 绿色端子
    c.polyline([(1220, 140), (1254, 140), (1254, 784), (357, 784), (357, 772)], stroke="#dc2626", sw=2.2, dash="6,4", arrow="red")
    c.polyline([(1254, 514), (1220, 514)], stroke="#dc2626", sw=2.2, dash="6,4", arrow="red")
    c.text(1276, 410, "独立\n5V\n5A", size=10.5, fill="#dc2626", bold=True)

    c.rect(60, 792, 1160, 30, fill="#e2e8f0", stroke="#94a3b8", sw=1, rx=6)
    c.text(640, 807, "共地必查：树莓派 Pin6(GND) — PCA9685(GND) — 独立 5V 5A 电源负极(-) 必须全部连通！", size=11.5, fill="#0f172a", bold=True)
    return c


def find_browser():
    for p in CHROME_PATHS:
        if p.exists():
            return p
    return None


def render_png_with_browser(browser_exe, svg_path, png_path, width, height):
    """用 Chrome/Edge 无头模式将 SVG 精确渲染为无白边高清 PNG。"""
    svg_uri = svg_path.resolve().as_uri()
    html_content = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<style>html,body{margin:0;padding:0;overflow:hidden;background:transparent;}"
        "img{display:block;width:100vw;height:100vh;}</style></head>"
        f"<body><img src='{svg_uri}'/></body></html>"
    )
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(html_content)
        tmp_html = Path(tf.name)

    try:
        cmd = [
            str(browser_exe),
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--force-device-scale-factor=2",
            f"--window-size={width},{height}",
            f"--screenshot={png_path}",
            tmp_html.resolve().as_uri(),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        tmp_html.unlink(missing_ok=True)


def main():
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    browser = find_browser()

    diagrams = [
        ("01_wiring_overview", draw_01_wiring_overview()),
        ("02_gimbal_assembly", draw_02_gimbal_assembly()),
        ("03_field_layout", draw_03_field_layout()),
        ("04_polar_and_homography", draw_04_polar_and_homography()),
        ("05_gimbal_geometry", draw_05_gimbal_geometry()),
        ("06_debug_roadmap", draw_06_debug_roadmap()),
        ("07_jetson_nano_wiring", draw_07_jetson_nano_wiring()),
        ("08_raspberry_pi_wiring", draw_08_raspberry_pi_wiring()),
    ]

    for name, canvas in diagrams:
        svg_path = IMG_DIR / f"{name}.svg"
        png_path = IMG_DIR / f"{name}.png"
        svg_path.write_text(canvas.render(), encoding="utf-8")
        print(f"[SVG OK] {svg_path}")
        if browser:
            render_png_with_browser(browser, svg_path, png_path, canvas.w, canvas.h)
            print(f"[PNG OK] {png_path}")


if __name__ == "__main__":
    main()
