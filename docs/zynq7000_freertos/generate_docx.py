#!/usr/bin/env python3
"""Generate Zynq-7000 FreeRTOS dual-core design Word document with figures."""

from __future__ import annotations

import os
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Circle
from matplotlib.path import Path as MplPath
import matplotlib.patheffects as pe
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn, nsmap
from docx.oxml import OxmlElement
from docx.shared import Cm, Pt, RGBColor, Inches, Emu

ROOT = Path(__file__).resolve().parent
FIG = ROOT / "figures"
OUT = ROOT / "Zynq7000_FreeRTOS_Dual_Core_Design.docx"
ARTIFACT = Path("/opt/cursor/artifacts/Zynq7000_FreeRTOS_Dual_Core_Design.docx")

FONT = "WenQuanYi Micro Hei"
FONT_PATH = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"

# Professional engineering palette (cool slate / teal — not purple/cream defaults)
C = {
    "bg": "#F7F9FC",
    "ink": "#1B2430",
    "muted": "#5B6B7C",
    "line": "#C5CED8",
    "cpu0": "#1F6F8B",
    "cpu0_bg": "#E6F3F7",
    "cpu1": "#2E7D4F",
    "cpu1_bg": "#E8F5EE",
    "ipc": "#C47A16",
    "ipc_bg": "#FFF4E5",
    "hw": "#3D4F5F",
    "hw_bg": "#EEF2F5",
    "accent": "#0B6E99",
    "danger": "#B42318",
    "ok": "#1B7F4A",
    "box": "#FFFFFF",
    "title": "#0F1C2E",
}


def setup_mpl():
    plt.rcParams.update(
        {
            "font.family": FONT,
            "font.size": 10,
            "axes.unicode_minus": False,
            "figure.facecolor": C["bg"],
            "savefig.facecolor": C["bg"],
            "savefig.dpi": 200,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.25,
        }
    )
    from matplotlib import font_manager

    font_manager.fontManager.addfont(FONT_PATH)


def rounded(ax, xy, w, h, facecolor, edgecolor, lw=1.4, radius=0.03, z=2):
    box = FancyBboxPatch(
        xy,
        w,
        h,
        boxstyle=f"round,pad=0.012,rounding_size={radius}",
        linewidth=lw,
        edgecolor=edgecolor,
        facecolor=facecolor,
        zorder=z,
    )
    ax.add_patch(box)
    return box


def text(ax, x, y, s, size=10, color=None, weight="normal", ha="center", va="center", z=5):
    ax.text(
        x,
        y,
        s,
        fontsize=size,
        color=color or C["ink"],
        fontweight=weight,
        ha=ha,
        va=va,
        zorder=z,
        fontfamily=FONT,
    )


def arrow(ax, p0, p1, color=None, lw=1.6, style="-|>", rad=0.0):
    arr = FancyArrowPatch(
        p0,
        p1,
        arrowstyle=style,
        mutation_scale=12,
        linewidth=lw,
        color=color or C["muted"],
        connectionstyle=f"arc3,rad={rad}",
        zorder=4,
    )
    ax.add_patch(arr)


def save_fig(fig, name: str) -> Path:
    FIG.mkdir(parents=True, exist_ok=True)
    path = FIG / name
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


# ───────────────────────── figures ─────────────────────────


def fig_architecture() -> Path:
    fig, ax = plt.subplots(figsize=(11.2, 7.2))
    ax.set_xlim(0, 11.2)
    ax.set_ylim(0, 7.2)
    ax.axis("off")
    text(ax, 5.6, 6.95, "图 1  系统逻辑架构（AMP 推荐方案）", size=14, weight="bold", color=C["title"])

    # Application layer
    rounded(ax, (0.4, 5.55), 10.4, 1.15, C["box"], C["line"], lw=1.2)
    text(ax, 5.6, 6.4, "应用任务层", size=11, weight="bold", color=C["accent"])
    rounded(ax, (0.7, 5.7), 4.5, 0.7, C["cpu0_bg"], C["cpu0"])
    text(ax, 2.95, 6.05, "管理域任务 @ CPU0\nBoot / Net / Logger / IPC-Rx0", size=9, color=C["cpu0"])
    rounded(ax, (6.0, 5.7), 4.5, 0.7, C["cpu1_bg"], C["cpu1"])
    text(ax, 8.25, 6.05, "实时域任务 @ CPU1\nCtrlLoop / AdcProc / WD / IPC-Rx1", size=9, color=C["cpu1"])

    # RTOS layer
    rounded(ax, (0.7, 3.85), 4.5, 1.35, C["cpu0_bg"], C["cpu0"], lw=1.8)
    text(ax, 2.95, 4.9, "FreeRTOS Image A  ·  CPU0", size=11, weight="bold", color=C["cpu0"])
    text(ax, 2.95, 4.4, "独立调度器  ·  独立堆  ·  私有 Tick\n任务仅在本镜像创建（亲和=本核）", size=9, color=C["ink"])

    rounded(ax, (6.0, 3.85), 4.5, 1.35, C["cpu1_bg"], C["cpu1"], lw=1.8)
    text(ax, 8.25, 4.9, "FreeRTOS Image B  ·  CPU1", size=11, weight="bold", color=C["cpu1"])
    text(ax, 8.25, 4.4, "独立调度器  ·  独立堆  ·  私有 Tick\n任务仅在本镜像创建（亲和=本核）", size=9, color=C["ink"])

    # arrows down
    arrow(ax, (2.95, 5.55), (2.95, 5.22), C["cpu0"])
    arrow(ax, (8.25, 5.55), (8.25, 5.22), C["cpu1"])

    # IPC
    rounded(ax, (1.6, 2.35), 8.0, 1.15, C["ipc_bg"], C["ipc"], lw=1.8)
    text(ax, 5.6, 3.15, "核间粘合层  SharedIPC", size=11, weight="bold", color=C["ipc"])
    text(
        ax,
        5.6,
        2.65,
        "双向单写单读环形队列  +  SGI 门铃  +  Heartbeat / Version\n（OCM 或 Non-cacheable DDR）",
        size=9,
    )
    arrow(ax, (2.95, 3.85), (3.6, 3.5), C["ipc"], rad=0.15)
    arrow(ax, (8.25, 3.85), (7.6, 3.5), C["ipc"], rad=-0.15)

    # Hardware
    rounded(ax, (0.4, 0.35), 10.4, 1.6, C["hw_bg"], C["hw"], lw=1.4)
    text(ax, 5.6, 1.65, "Zynq-7000 PS / PL 硬件", size=11, weight="bold", color=C["hw"])
    for i, (label, x) in enumerate(
        [("GIC 中断路由", 1.7), ("SCU / Cache", 4.1), ("DDR / OCM", 6.5), ("PL AXI · IRQ_F2P", 9.1)]
    ):
        rounded(ax, (x - 1.0, 0.55), 2.0, 0.75, C["box"], C["hw"])
        text(ax, x, 0.92, label, size=9, color=C["hw"])
    arrow(ax, (5.6, 2.35), (5.6, 1.98), C["hw"])

    return save_fig(fig, "fig01_architecture.png")


def fig_amp_vs_smp() -> Path:
    fig, ax = plt.subplots(figsize=(11.2, 5.8))
    ax.set_xlim(0, 11.2)
    ax.set_ylim(0, 5.8)
    ax.axis("off")
    text(ax, 5.6, 5.5, "图 2  AMP 与 SMP 对比（量产推荐 AMP）", size=14, weight="bold", color=C["title"])

    # AMP panel
    rounded(ax, (0.35, 0.4), 5.15, 4.75, C["box"], C["cpu0"], lw=1.6)
    rounded(ax, (0.35, 4.55), 5.15, 0.6, C["cpu0"], C["cpu0"])
    text(ax, 2.92, 4.85, "AMP（推荐基线）", size=12, weight="bold", color="white")

    rounded(ax, (0.6, 3.15), 2.2, 1.2, C["cpu0_bg"], C["cpu0"])
    text(ax, 1.7, 3.75, "CPU0", size=10, weight="bold", color=C["cpu0"])
    text(ax, 1.7, 3.4, "FreeRTOS A\n任务集 A", size=8)
    rounded(ax, (3.05, 3.15), 2.2, 1.2, C["cpu1_bg"], C["cpu1"])
    text(ax, 4.15, 3.75, "CPU1", size=10, weight="bold", color=C["cpu1"])
    text(ax, 4.15, 3.4, "FreeRTOS B\n任务集 B", size=8)
    rounded(ax, (1.35, 2.25), 2.8, 0.65, C["ipc_bg"], C["ipc"])
    text(ax, 2.75, 2.57, "显式 IPC / OpenAMP", size=9, color=C["ipc"])

    for y, s in [
        (1.85, "✓ 故障隔离强，认证友好"),
        (1.45, "✓ Zynq 生态成熟度高"),
        (1.05, "✓ 亲和语义清晰（归属镜像）"),
        (0.65, "• 双份内核与堆开销"),
    ]:
        text(ax, 0.7, y, s, size=9, ha="left")

    # SMP panel
    rounded(ax, (5.7, 0.4), 5.15, 4.75, C["box"], C["muted"], lw=1.6)
    rounded(ax, (5.7, 4.55), 5.15, 0.6, C["hw"], C["hw"])
    text(ax, 8.27, 4.85, "SMP（可选演进）", size=12, weight="bold", color="white")

    rounded(ax, (6.1, 2.9), 4.35, 1.45, C["hw_bg"], C["hw"])
    text(ax, 8.27, 4.05, "单一 FreeRTOS SMP 内核", size=10, weight="bold", color=C["hw"])
    text(ax, 8.27, 3.55, "TaskX affinity=CPU0    TaskY affinity=CPU1\nvTaskCoreAffinitySet()", size=8)

    for y, s in [
        (2.45, "✓ 统一任务模型，资源更省"),
        (2.05, "✓ 便于负载均衡实验"),
        (1.65, "• 需成熟 SMP 端口与充分验证"),
        (1.25, "• 共享内核，故障隔离弱"),
        (0.85, "• 驱动须全面 SMP 安全"),
    ]:
        text(ax, 6.05, y, s, size=9, ha="left")

    return save_fig(fig, "fig02_amp_vs_smp.png")


def fig_task_affinity() -> Path:
    fig, ax = plt.subplots(figsize=(11.2, 6.4))
    ax.set_xlim(0, 11.2)
    ax.set_ylim(0, 6.4)
    ax.axis("off")
    text(ax, 5.6, 6.1, "图 3  任务到核分配（亲和映射）", size=14, weight="bold", color=C["title"])

    # CPU columns
    rounded(ax, (0.4, 0.5), 5.0, 5.2, C["cpu0_bg"], C["cpu0"], lw=1.6)
    text(ax, 2.9, 5.4, "CPU0  ·  管理 / 通信域", size=12, weight="bold", color=C["cpu0"])

    rounded(ax, (5.8, 0.5), 5.0, 5.2, C["cpu1_bg"], C["cpu1"], lw=1.6)
    text(ax, 8.3, 5.4, "CPU1  ·  硬实时控制域", size=12, weight="bold", color=C["cpu1"])

    cpu0_tasks = [
        ("tBootMgr", "P4", "等心跳 / 放行业务"),
        ("tIpcRx0", "P5", "收 CPU1 消息"),
        ("tNetSvc", "P3", "网络 / 通信服务"),
        ("tLogger", "P2", "日志落盘 / 串口"),
    ]
    cpu1_tasks = [
        ("tWatchdogPet", "P7", "周期喂狗"),
        ("tCtrlLoop", "P6", "1 ms 控制闭环"),
        ("tIpcRx1", "P5", "收 CPU0 消息"),
        ("tAdcProc", "P5", "采样处理（IRQ）"),
    ]

    def draw_tasks(tasks, x0, edge, fill):
        y = 4.7
        for name, prio, desc in tasks:
            rounded(ax, (x0, y - 0.55), 4.4, 0.85, C["box"], edge, lw=1.3)
            rounded(ax, (x0 + 0.15, y - 0.35), 0.85, 0.45, edge, edge)
            text(ax, x0 + 0.575, y - 0.12, prio, size=9, weight="bold", color="white")
            text(ax, x0 + 1.2, y - 0.05, name, size=10, weight="bold", ha="left", color=edge)
            text(ax, x0 + 1.2, y - 0.35, desc, size=8, ha="left", color=C["muted"])
            y -= 1.0

    draw_tasks(cpu0_tasks, 0.7, C["cpu0"], C["cpu0_bg"])
    draw_tasks(cpu1_tasks, 6.1, C["cpu1"], C["cpu1_bg"])

    return save_fig(fig, "fig03_task_affinity.png")


def fig_memory_map() -> Path:
    fig, ax = plt.subplots(figsize=(10.5, 7.0))
    ax.set_xlim(0, 10.5)
    ax.set_ylim(0, 7.0)
    ax.axis("off")
    text(ax, 5.25, 6.7, "图 4  推荐内存布局（示例，需按板卡裁剪）", size=14, weight="bold", color=C["title"])

    # Address axis bar
    regions = [
        (0.5, 0.7, "Boot / 保留", C["hw_bg"], C["hw"], "0x0000_0000"),
        (1.3, 1.8, "CPU0 代码·数据·堆·栈\n64 MB · Cacheable", C["cpu0_bg"], C["cpu0"], "0x0010_0000"),
        (3.2, 1.8, "CPU1 代码·数据·堆·栈\n64 MB · Cacheable", C["cpu1_bg"], C["cpu1"], "0x0410_0000"),
        (5.1, 1.1, "Shared IPC\nNon-cache / OCM", C["ipc_bg"], C["ipc"], "0x0800_0000\n或 OCM"),
        (6.3, 0.5, "其它应用 / 预留", C["box"], C["line"], "……"),
    ]

    # vertical memory stick
    x, w = 1.2, 2.6
    y = 0.6
    for h, label, fill, edge, addr in [
        (0.7, "其它 / 预留", C["box"], C["line"], "高地址"),
        (1.15, "Shared IPC（推荐 DDR）\nNon-cacheable\nOCM 须避开 Boot 保留区", C["ipc_bg"], C["ipc"], "IPC 基址"),
        (1.7, "CPU1 Image\n代码 / 数据 / 堆 / 栈\n例 64 MB Cacheable", C["cpu1_bg"], C["cpu1"], "0x0410_0000"),
        (1.7, "CPU0 Image\n代码 / 数据 / 堆 / 栈\n例 64 MB Cacheable", C["cpu0_bg"], C["cpu0"], "0x0010_0000"),
        (0.7, "Boot / FSBL 保留", C["hw_bg"], C["hw"], "0x0000_0000"),
    ]:
        rounded(ax, (x, y), w, h - 0.06, fill, edge, lw=1.5, radius=0.02)
        text(ax, x + w / 2, y + (h - 0.06) / 2, label, size=9)
        text(ax, x + w + 0.15, y + (h - 0.06) / 2, addr, size=9, ha="left", color=C["muted"])
        y += h

    # Callouts
    rounded(ax, (5.5, 4.6), 4.5, 1.5, C["box"], C["cpu0"])
    text(ax, 7.75, 5.7, "隔离规则", size=11, weight="bold", color=C["cpu0"])
    text(ax, 7.75, 5.15, "双镜像链接区间必须互不重叠\nCI 检查 map 文件地址不相交", size=9)

    rounded(ax, (5.5, 2.7), 4.5, 1.6, C["box"], C["ipc"])
    text(ax, 7.75, 3.9, "IPC Cache 策略", size=11, weight="bold", color=C["ipc"])
    text(ax, 7.75, 3.25, "默认：DDR Non-cacheable IPC\nOCM 可用但须避开\n0xFFFFFE00–0xFFFFFFF0", size=9)

    rounded(ax, (5.5, 0.7), 4.5, 1.6, C["box"], C["cpu1"])
    text(ax, 7.75, 1.9, "SharedIPC 内部", size=11, weight="bold", color=C["cpu1"])
    text(ax, 7.75, 1.25, "Magic / Version / Heartbeat\n双向 RingCtrl + 数据槽位池\n状态位图 / 错误码", size=9)

    return save_fig(fig, "fig04_memory_map.png")


def fig_boot_flow() -> Path:
    """Boot swimlanes aligned with UG585 + doc §6 (scheduler before heartbeat wait)."""
    fig, ax = plt.subplots(figsize=(11.6, 8.0))
    ax.set_xlim(0, 11.6)
    ax.set_ylim(0, 8.0)
    ax.axis("off")
    text(ax, 5.8, 7.7, "图 5  双核启动与握手流程（对照 UG585）", size=14, weight="bold", color=C["title"])

    # Lane backgrounds
    rounded(ax, (0.2, 0.25), 2.45, 7.1, "#F0F3F6", C["line"], lw=1.0, radius=0.02, z=0)
    rounded(ax, (2.85, 0.25), 4.0, 7.1, C["cpu0_bg"], "#B7D7E2", lw=1.0, radius=0.02, z=0)
    rounded(ax, (7.1, 0.25), 4.2, 7.1, C["cpu1_bg"], "#B9DCC8", lw=1.0, radius=0.02, z=0)

    text(ax, 1.4, 7.1, "公共启动", size=11, weight="bold", color=C["hw"])
    text(ax, 4.85, 7.1, "CPU0 泳道", size=11, weight="bold", color=C["cpu0"])
    text(ax, 9.2, 7.1, "CPU1 泳道", size=11, weight="bold", color=C["cpu1"])

    # Common
    common = [
        (6.45, "Power On"),
        (5.7, "BootROM"),
        (4.95, "FSBL：初始化 DDR\n并加载双核镜像"),
    ]
    for i, (y, label) in enumerate(common):
        rounded(ax, (0.4, y - 0.3), 2.05, 0.6, C["hw_bg"], C["hw"])
        text(ax, 1.4, y, label, size=8.5)
        if i:
            arrow(ax, (1.4, common[i - 1][0] - 0.3), (1.4, y + 0.3), C["hw"])

    # CPU1 early WFE (official)
    rounded(ax, (7.35, 5.35), 3.7, 1.35, "#E8EEE8", C["muted"], lw=1.2)
    text(ax, 9.2, 6.35, "BootROM 后保持 WFE", size=9, weight="bold", color=C["muted"])
    text(ax, 9.2, 5.8, "在 0xFFFFFE00 一带等待事件\n（尚未跑应用镜像）", size=8, color=C["muted"])
    arrow(ax, (2.45, 5.7), (7.35, 6.0), C["muted"], lw=1.2, rad=-0.05)
    text(ax, 4.7, 6.35, "CPU1→WFE", size=8, color=C["muted"])

    # Branch FSBL → CPU0 app
    arrow(ax, (2.45, 4.95), (3.1, 6.45), C["cpu0"], lw=1.6, rad=-0.08)

    cpu0 = [
        (6.45, "跳入 Image A（main）\n调度器尚未启动"),
        (5.7, "初始化 UART / GIC / Timer"),
        (4.95, "初始化 SharedIPC\n写 Magic / Version"),
        (4.15, "① 先写 0xFFFFFFF0\n再 DSB + SEV 唤醒 CPU1"),
        (3.35, "创建本核任务\n（含 tBootMgr / IPC）"),
        (2.55, "vTaskStartScheduler()"),
        (1.55, "tBootMgr：等 heartbeat\n再使能跨核业务"),
    ]
    for i, (y, label) in enumerate(cpu0):
        rounded(ax, (3.1, y - 0.32), 3.5, 0.64, C["box"], C["cpu0"], lw=1.4)
        text(ax, 4.85, y, label, size=8)
        if i:
            arrow(ax, (4.85, cpu0[i - 1][0] - 0.32), (4.85, y + 0.32), C["cpu0"])

    cpu1 = [
        (4.15, "被 SEV 唤醒，读 0xFFFFFFF0\n跳转到约定入口"),
        (3.35, "本核 MMU / Cache / GIC"),
        (2.55, "见 Magic 后写\nheartbeat_cpu1"),
        (1.55, "创建本核任务\nvTaskStartScheduler()"),
    ]
    for i, (y, label) in enumerate(cpu1):
        rounded(ax, (7.35, y - 0.32), 3.7, 0.64, C["box"], C["cpu1"], lw=1.4)
        text(ax, 9.2, y, label, size=8)
        if i:
            arrow(ax, (9.2, cpu1[i - 1][0] - 0.32), (9.2, y + 0.32), C["cpu1"])

    # ① wake
    arrow(ax, (6.6, 4.15), (7.35, 4.15), C["ipc"], lw=2.2)
    text(ax, 7.0, 4.45, "① 唤醒", size=9, color=C["ipc"], weight="bold")

    # magic visibility before wake (prerequisite, not full handshake)
    arrow(ax, (6.6, 4.95), (7.35, 5.5), C["muted"], lw=1.2, style="->", rad=0.1)
    text(ax, 7.05, 5.35, "Magic 已可见", size=7.5, color=C["muted"])

    # ② handshake after both can observe shared fields
    arrow(ax, (7.35, 2.55), (6.6, 1.55), C["ipc"], lw=1.8, rad=0.15)
    text(ax, 6.7, 2.15, "② 握手", size=9, color=C["ipc"], weight="bold")

    rounded(ax, (0.4, 0.45), 2.05, 1.4, C["ipc_bg"], C["ipc"])
    text(
        ax,
        1.4,
        1.15,
        "UG585 硬性顺序：\n1) 写 0xFFFFFFF0\n2) 再执行 SEV\n≠ 软件中断(SGI)",
        size=7.5,
        color=C["ipc"],
    )

    return save_fig(fig, "fig05_boot_flow.png")


def fig_ipc() -> Path:
    fig, ax = plt.subplots(figsize=(11.2, 6.2))
    ax.set_xlim(0, 11.2)
    ax.set_ylim(0, 6.2)
    ax.axis("off")
    text(ax, 5.6, 5.9, "图 6  核间 IPC：共享内存环形队列 + SGI 门铃", size=14, weight="bold", color=C["title"])

    # CPU0
    rounded(ax, (0.35, 1.8), 3.0, 3.5, C["cpu0_bg"], C["cpu0"], lw=1.6)
    text(ax, 1.85, 5.0, "CPU0", size=12, weight="bold", color=C["cpu0"])
    rounded(ax, (0.6, 3.9), 2.5, 0.7, C["box"], C["cpu0"])
    text(ax, 1.85, 4.25, "业务任务 / 发送", size=9)
    rounded(ax, (0.6, 2.9), 2.5, 0.7, C["box"], C["cpu0"])
    text(ax, 1.85, 3.25, "tIpcRx0 接收任务", size=9)
    rounded(ax, (0.6, 2.05), 2.5, 0.6, C["box"], C["muted"])
    text(ax, 1.85, 2.35, "SGI ISR → Notify", size=8.5, color=C["muted"])

    # Shared
    rounded(ax, (3.7, 1.5), 3.8, 4.0, C["ipc_bg"], C["ipc"], lw=1.8)
    text(ax, 5.6, 5.15, "SharedIPC", size=12, weight="bold", color=C["ipc"])
    rounded(ax, (4.0, 4.1), 3.2, 0.7, C["box"], C["ipc"])
    text(ax, 5.6, 4.45, "Magic · Version · Heartbeat", size=8.5)
    rounded(ax, (4.0, 3.15), 3.2, 0.75, C["box"], C["cpu0"])
    text(ax, 5.6, 3.52, "Ring  CPU0 → CPU1\n单写单读", size=8.5)
    rounded(ax, (4.0, 2.2), 3.2, 0.75, C["box"], C["cpu1"])
    text(ax, 5.6, 2.57, "Ring  CPU1 → CPU0\n单写单读", size=8.5)

    # CPU1
    rounded(ax, (7.85, 1.8), 3.0, 3.5, C["cpu1_bg"], C["cpu1"], lw=1.6)
    text(ax, 9.35, 5.0, "CPU1", size=12, weight="bold", color=C["cpu1"])
    rounded(ax, (8.1, 3.9), 2.5, 0.7, C["box"], C["cpu1"])
    text(ax, 9.35, 4.25, "业务任务 / 发送", size=9)
    rounded(ax, (8.1, 2.9), 2.5, 0.7, C["box"], C["cpu1"])
    text(ax, 9.35, 3.25, "tIpcRx1 接收任务", size=9)
    rounded(ax, (8.1, 2.05), 2.5, 0.6, C["box"], C["muted"])
    text(ax, 9.35, 2.35, "SGI ISR → Notify", size=8.5, color=C["muted"])

    # data arrows
    arrow(ax, (3.35, 4.2), (4.0, 3.5), C["cpu0"], lw=1.8)
    arrow(ax, (7.2, 3.5), (7.85, 3.2), C["cpu0"], lw=1.8)
    arrow(ax, (7.85, 4.2), (7.2, 2.55), C["cpu1"], lw=1.8)
    arrow(ax, (4.0, 2.55), (3.35, 3.2), C["cpu1"], lw=1.8)

    # doorbell labels
    text(ax, 5.6, 1.15, "发送：写槽 → 更新 write_idx → DSB → 发 SGI 门铃到对端", size=9, color=C["ipc"])
    text(ax, 5.6, 0.7, "禁止跨核直接操作对方 FreeRTOS Queue / Semaphore / TaskHandle", size=9, color=C["danger"])

    return save_fig(fig, "fig06_ipc.png")


def fig_interrupt() -> Path:
    fig, ax = plt.subplots(figsize=(11.2, 6.0))
    ax.set_xlim(0, 11.2)
    ax.set_ylim(0, 6.0)
    ax.axis("off")
    text(ax, 5.6, 5.7, "图 7  GIC 中断按核路由", size=14, weight="bold", color=C["title"])

    # Sources
    sources = [
        (1.3, 4.6, "以太网", C["cpu0"]),
        (1.3, 3.6, "UART0", C["cpu0"]),
        (1.3, 2.6, "PL IRQ 采样", C["cpu1"]),
        (1.3, 1.6, "SGI#15 门铃", C["ipc"]),
    ]
    text(ax, 1.3, 5.2, "中断源", size=11, weight="bold", color=C["hw"])
    for x, y, label, edge in sources:
        rounded(ax, (x - 0.95, y - 0.3), 1.9, 0.6, C["box"], edge)
        text(ax, x, y, label, size=9)

    # GIC
    rounded(ax, (3.8, 1.3), 2.6, 3.8, C["hw_bg"], C["hw"], lw=1.6)
    text(ax, 5.1, 4.8, "GIC", size=12, weight="bold", color=C["hw"])
    text(ax, 5.1, 4.35, "CPU Target Mask", size=9, color=C["muted"])
    for y, mask, note, col in [
        (3.7, "0x01", "仅 CPU0", C["cpu0"]),
        (2.9, "0x02", "仅 CPU1", C["cpu1"]),
        (2.1, "对端核", "SGI 定向", C["ipc"]),
        (1.5, "禁止 0x03", "实时外设勿双核", C["danger"]),
    ]:
        rounded(ax, (4.05, y - 0.25), 2.1, 0.5, C["box"], col)
        text(ax, 5.1, y, f"{mask}  {note}", size=8.5, color=col)

    # CPUs
    rounded(ax, (7.4, 3.5), 3.3, 1.6, C["cpu0_bg"], C["cpu0"], lw=1.6)
    text(ax, 9.05, 4.7, "CPU0 ISR / 任务", size=11, weight="bold", color=C["cpu0"])
    text(ax, 9.05, 4.15, "Net / UART / IPC-Rx0\nISR 只做最小工作，投递同核任务", size=8.5)

    rounded(ax, (7.4, 1.3), 3.3, 1.6, C["cpu1_bg"], C["cpu1"], lw=1.6)
    text(ax, 9.05, 2.5, "CPU1 ISR / 任务", size=11, weight="bold", color=C["cpu1"])
    text(ax, 9.05, 1.95, "采样完成 / 控制 / IPC-Rx1\nIRQ 与处理任务必须同核", size=8.5)

    arrow(ax, (2.25, 4.6), (3.8, 4.0), C["cpu0"])
    arrow(ax, (2.25, 3.6), (3.8, 3.6), C["cpu0"])
    arrow(ax, (2.25, 2.6), (3.8, 2.6), C["cpu1"])
    arrow(ax, (2.25, 1.6), (3.8, 2.0), C["ipc"])
    arrow(ax, (6.4, 3.8), (7.4, 4.3), C["cpu0"])
    arrow(ax, (6.4, 2.3), (7.4, 2.1), C["cpu1"])

    return save_fig(fig, "fig07_interrupt.png")


def fig_milestones() -> Path:
    fig, ax = plt.subplots(figsize=(11.2, 3.8))
    ax.set_xlim(0, 11.2)
    ax.set_ylim(0, 3.8)
    ax.axis("off")
    text(ax, 5.6, 3.5, "图 8  实现里程碑", size=14, weight="bold", color=C["title"])

    items = [
        ("M1", "双镜像\nblink+UART", C["hw"]),
        ("M2", "IPC+SGI\n心跳互通", C["ipc"]),
        ("M3", "任务表\n按核创建", C["cpu0"]),
        ("M4", "IRQ 绑核\n抖动测量", C["cpu1"]),
        ("M5", "健康监控\n看门狗", C["ok"]),
        ("M6", "可选\nSMP 原型", C["muted"]),
    ]
    ax.plot([0.9, 10.3], [1.7, 1.7], color=C["line"], lw=3, zorder=1)
    for i, (m, desc, col) in enumerate(items):
        x = 1.2 + i * 1.8
        circ = Circle((x, 1.7), 0.22, facecolor=col, edgecolor=col, zorder=3)
        ax.add_patch(circ)
        text(ax, x, 1.7, m, size=8, weight="bold", color="white", z=4)
        rounded(ax, (x - 0.7, 2.15), 1.4, 0.95, C["box"], col)
        text(ax, x, 2.62, desc, size=8)
        if i < len(items) - 1:
            arrow(ax, (x + 0.28, 1.7), (x + 1.52, 1.7), col, lw=1.2, style="-")

    return save_fig(fig, "fig08_milestones.png")


# ───────────────────────── Word helpers ─────────────────────────


def set_run_font(run, name="微软雅黑", size=11, bold=False, color=None):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = name
    r = run._element
    rPr = r.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    rFonts.set(qn("w:eastAsia"), name)
    if color:
        run.font.color.rgb = RGBColor(*color)


def add_heading(doc, text_s, level=1):
    h = doc.add_heading(text_s, level=level)
    for run in h.runs:
        set_run_font(run, size={1: 18, 2: 14, 3: 12}.get(level, 11), bold=True, color=(15, 28, 46))
    return h


def add_para(doc, text_s, size=11, bold=False, space_after=8, color=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.25
    run = p.add_run(text_s)
    set_run_font(run, size=size, bold=bold, color=color)
    return p


def add_bullets(doc, items, size=11):
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        p.clear()
        run = p.add_run(it)
        set_run_font(run, size=size)
        p.paragraph_format.space_after = Pt(3)


def shade_cell(cell, hex_color: str):
    tc = cell._tePr if False else cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hex_color)
    shd.set(qn("w:val"), "clear")
    tcPr.append(shd)


def set_cell_text(cell, text_s, bold=False, size=10, center=False):
    cell.text = ""
    p = cell.paragraphs[0]
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text_s)
    set_run_font(run, size=size, bold=bold)


def add_table(doc, headers, rows, col_widths=None):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        set_cell_text(table.rows[0].cells[i], h, bold=True, size=10, center=True)
        shade_cell(table.rows[0].cells[i], "1F6F8B")
        for run in table.rows[0].cells[i].paragraphs[0].runs:
            run.font.color.rgb = RGBColor(255, 255, 255)
            set_run_font(run, size=10, bold=True, color=(255, 255, 255))
    for r_i, row in enumerate(rows):
        for c_i, val in enumerate(row):
            set_cell_text(table.rows[r_i + 1].cells[c_i], str(val), size=9)
            if r_i % 2 == 1:
                shade_cell(table.rows[r_i + 1].cells[c_i], "F2F6F9")
    if col_widths:
        for row in table.rows:
            for idx, w in enumerate(col_widths):
                row.cells[idx].width = Cm(w)
    doc.add_paragraph()
    return table


def add_picture(doc, path: Path, width_cm=16.2, caption: str | None = None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.add_picture(str(path), width=Cm(width_cm))
    if caption:
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = cap.add_run(caption)
        set_run_font(r, size=9, color=(91, 107, 124))
        cap.paragraph_format.space_after = Pt(12)


def add_code(doc, code: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(10)
    # light gray background via shading on paragraph
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), "F4F7FA")
    shd.set(qn("w:val"), "clear")
    p._p.get_or_add_pPr().append(shd)
    run = p.add_run(code)
    set_run_font(run, name="Consolas", size=8.5, color=(27, 36, 48))
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    rFonts.set(qn("w:ascii"), "Consolas")
    rFonts.set(qn("w:hAnsi"), "Consolas")
    rFonts.set(qn("w:eastAsia"), FONT)


def set_page(doc):
    for section in doc.sections:
        section.top_margin = Cm(2.2)
        section.bottom_margin = Cm(2.2)
        section.left_margin = Cm(2.2)
        section.right_margin = Cm(2.2)
        footer = section.footer
        footer.is_linked_to_previous = False
        p = footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run("Zynq-7000 双核 FreeRTOS 任务亲和详细设计  ·  v1.6")
        set_run_font(run, size=8, color=(120, 130, 140))


def build_docx(figures: dict[str, Path]) -> Path:
    doc = Document()
    set_page(doc)

    # Cover
    for _ in range(2):
        doc.add_paragraph()
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run("Zynq-7000 双核 FreeRTOS\n任务亲和详细设计文档")
    set_run_font(r, size=26, bold=True, color=(15, 28, 46))

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = sub.add_run("AMP 量产基线  ·  SMP 统一任务模型 / 负载均衡试验")
    set_run_font(r, size=12, color=(31, 111, 139))

    meta = [
        ("文档版本", "1.6（SMP 统一任务模型 / 负载均衡试验指南）"),
        ("目标平台", "Xilinx/AMD Zynq-7000（双核 Cortex-A9）"),
        ("RTOS", "FreeRTOS（Kernel + 可选 SMP / OpenAMP）"),
        ("文档类型", "详细设计（HLD + LLD）"),
        ("状态", "设计基线；硬件事实已抽查；板级参数 TBD"),
        ("日期", "2026-12-07（Asia/Shanghai）"),
    ]
    doc.add_paragraph()
    add_table(doc, ["项目", "内容"], meta, col_widths=[4, 12])

    note = doc.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = note.add_run("量产：AMP 基线  ·  试验：SMP 统一任务模型 + 负载均衡（第 9 章）")
    set_run_font(r, size=11, bold=True, color=(196, 122, 22))

    doc.add_page_break()

    # TOC-like overview
    add_heading(doc, "目录摘要", 1)
    add_bullets(
        doc,
        [
            "1 文档目的与范围",
            "2 需求与约束",
            "3 总体架构选型（AMP / SMP）",
            "4 系统架构与任务亲和",
            "5 内存与链接设计",
            "6 启动与核拉起",
            "7 中断与核绑定",
            "8 软件模块与 IPC",
            "9 SMP 实现指南（统一任务模型 · 负载均衡）",
            "10 配置、测试、风险与验收",
        ],
    )

    # 1
    add_heading(doc, "1 文档目的与范围", 1)
    add_heading(doc, "1.1 目的", 2)
    add_para(
        doc,
        "在 Zynq-7000 的双核 ARM Cortex-A9（CPU0 / CPU1）上运行 FreeRTOS，并将不同实时任务明确绑定到指定核执行，保证任务隔离与可预测性、核间通信可控、Cache/内存一致性正确、中断按核路由，并可调试、可测试、可量产落地。",
    )
    add_heading(doc, "1.2 范围", 2)
    add_para(doc, "包含：", bold=True, space_after=4)
    add_bullets(
        doc,
        [
            "AMP / SMP 架构选型与推荐方案",
            "启动链路、内存布局、GIC 中断分配",
            "任务到核的分配策略与 API 设计",
            "核间 IPC（共享内存 + SGI / OpenAMP）",
            "Cache 一致性与临界区规则、测试与风险",
        ],
    )
    add_para(doc, "不包含：PL 侧 HDL 详设、具体业务算法、完整 BSP 移植手册。", space_after=10)

    add_heading(doc, "1.3 术语", 2)
    add_table(
        doc,
        ["术语", "含义"],
        [
            ["PS", "Processing System（双 Cortex-A9 + 外设）"],
            ["PL", "Programmable Logic（FPGA 逻辑）"],
            ["AMP", "Asymmetric Multi-Processing，每核独立 OS/镜像"],
            ["SMP", "Symmetric Multi-Processing，单内核跨多核调度"],
            ["Affinity", "任务绑定到指定 CPU 集合"],
            ["SCU", "Snoop Control Unit，A9 硬件一致性单元"],
            ["GIC", "Generic Interrupt Controller"],
            ["OpenAMP", "开源 AMP 框架（RPMsg / remoteproc 风格）"],
            ["OCM", "On-Chip Memory（256 KB）"],
            ["FSBL", "First Stage Boot Loader"],
        ],
        col_widths=[3.5, 12.5],
    )

    # 2
    add_heading(doc, "2 需求与约束", 1)
    add_heading(doc, "2.1 功能需求", 2)
    add_table(
        doc,
        ["ID", "需求", "优先级"],
        [
            ["FR-01", "支持双核同时运行 FreeRTOS 任务", "必须"],
            ["FR-02", "可将指定任务固定到 CPU0 或 CPU1", "必须"],
            ["FR-03", "核间可传递消息/共享缓冲区，有通知机制", "必须"],
            ["FR-04", "外设中断可绑定到指定核处理", "必须"],
            ["FR-05", "启动后 CPU1 可被 CPU0 可控地拉起", "必须"],
            ["FR-06", "提供核亲和配置表（编译期或运行期）", "应当"],
            ["FR-07", "关键任务可用周期统计 / 运行核号查询", "应当"],
        ],
        col_widths=[2.2, 11.5, 2.3],
    )
    add_heading(doc, "2.2 非功能需求", 2)
    add_table(
        doc,
        ["ID", "需求", "目标"],
        [
            ["NFR-01", "硬实时任务抖动", "绑定核后周期抖动可控（板级标定）"],
            ["NFR-02", "核间通知延迟", "典型 < 数十 µs（共享内存 + SGI）"],
            ["NFR-03", "内存隔离", "AMP：镜像与堆互不覆盖；共享区显式声明"],
            ["NFR-04", "安全启动可选", "FSBL 验签后加载（若产品要求）"],
        ],
        col_widths=[2.2, 4.5, 9.3],
    )
    add_heading(doc, "2.3 硬件约束", 2)
    add_bullets(
        doc,
        [
            "Zynq-7000 PS：2× Cortex-A9（频率视器件）",
            "每核私有 L1；共享 L2（可选）、SCU、DDR、OCM",
            "中断：SPI / PPI / SGI；CPU target mask 决定路由核",
            "CPU1 由 CPU0 通过 0xFFFFFFF0 + SEV 唤醒（Xilinx 约定）",
        ],
    )

    # 3
    add_heading(doc, "3 总体架构选型", 1)
    add_para(
        doc,
        "本设计默认采用 AMP 作为主方案：CPU0/CPU1 各运行独立 FreeRTOS 镜像，任务通过“只在目标核镜像中创建”实现核亲和；核间以共享内存 + SGI 门铃通信。SMP 作为可选演进路径。",
    )
    add_picture(doc, figures["amp_smp"], caption="图 2  AMP 与 SMP 对比")
    add_table(
        doc,
        ["维度", "AMP（推荐）", "SMP（备选）"],
        [
            ["内核", "每核独立 FreeRTOS", "单一 SMP 内核"],
            ["亲和实现", "任务只在本镜像创建", "vTaskCoreAffinitySet"],
            ["故障隔离", "强", "弱（共享内核）"],
            ["Zynq 成熟度", "高", "需充分验证"],
            ["IPC", "必须显式设计", "队列需 SMP 安全"],
        ],
        col_widths=[3.5, 6.5, 6.0],
    )

    # 4
    add_heading(doc, "4 系统架构与任务亲和", 1)
    add_heading(doc, "4.1 逻辑视图", 2)
    add_picture(doc, figures["arch"], caption="图 1  系统逻辑架构（AMP）")
    add_heading(doc, "4.2 分配原则", 2)
    add_table(
        doc,
        ["任务类型", "建议核", "原因"],
        [
            ["系统管理、日志、网络、文件系统", "CPU0", "靠近启动核与复杂外设驱动"],
            ["高速采样、电机/闭环、确定性周期任务", "CPU1", "减少与管理任务抢占冲突"],
            ["PL DMA 完成回调密集任务", "与 DMA IRQ 同核", "降低跨核中断迁移成本"],
            ["低频监控", "优先 CPU0", "不占用控制核预算"],
        ],
        col_widths=[6.5, 3.5, 6.0],
    )
    add_para(doc, "硬规则：", bold=True, space_after=4)
    add_bullets(
        doc,
        [
            "同一共享资源的主要访问者尽量同核；跨核访问必须走 IPC 或受管共享区",
            "硬实时任务禁止与同核上不可界阻塞 I/O 混跑（或严格限时）",
            "ISR 只做最小工作，重活投递到同核任务",
        ],
    )
    add_heading(doc, "4.3 示例任务亲和表", 2)
    add_picture(doc, figures["tasks"], caption="图 3  任务到核分配")
    add_table(
        doc,
        ["任务名", "核", "优先级", "周期", "说明"],
        [
            ["tBootMgr", "CPU0", "4", "—", "等心跳、放行跨核业务"],
            ["tNetSvc", "CPU0", "3", "事件", "lwIP / 通信"],
            ["tLogger", "CPU0", "2", "100 ms", "日志"],
            ["tIpcRx0", "CPU0", "5", "事件", "收 CPU1 消息"],
            ["tCtrlLoop", "CPU1", "6", "1 ms", "控制闭环"],
            ["tAdcProc", "CPU1", "5", "事件", "采样处理"],
            ["tIpcRx1", "CPU1", "5", "事件", "收 CPU0 消息"],
            ["tWatchdogPet", "CPU1", "7", "10 ms", "喂狗"],
        ],
        col_widths=[3.5, 2.2, 2.2, 2.5, 5.6],
    )

    # 5
    add_heading(doc, "5 内存与链接设计", 1)
    add_picture(doc, figures["mem"], caption="图 4  推荐内存布局")
    add_para(
        doc,
        "重要：文中内存基址与大小仅为 TBD/板级配置模板。IPC 默认推荐 DDR Non-cacheable；"
        "若用 OCM 高段 0xFFFF0000，必须避开 Boot 保留区 0xFFFFFE00–0xFFFFFFF0。"
        "非 TBD：CPU1 唤醒须先写 0xFFFFFFF0 再 SEV（UG585）。Tick 优先每核私有定时器（PPI ID 29）。",
    )
    add_heading(doc, "5.1 共享内存布局要点", 2)
    add_bullets(
        doc,
        [
            "Magic / Version / Heartbeat",
            "CPU0→CPU1 与 CPU1→CPU0 两套 RingCtrl + 数据槽位池",
            "状态位图 / 错误码",
            "每方向单写单读，避免复杂原子操作",
        ],
    )

    # 6
    add_heading(doc, "6 启动与核拉起流程", 1)
    add_picture(doc, figures["boot"], caption="图 5  双核启动与握手流程（对照 UG585）")
    add_para(
        doc,
        "UG585 硬性顺序：BootROM 后 CPU1 处于 WFE；CPU0 必须先写 0xFFFFFFF0，再执行 SEV（事件唤醒，不是 SGI）。"
        "入口地址须 32-bit（4 字节）对齐的 ARM-32 代码，不是 32 字节对齐。"
        "SharedIPC Magic 须在唤醒前写好。vTaskStartScheduler 之后由 tBootMgr 等 heartbeat，再使能跨核业务。",
    )
    add_para(doc, "CPU0 侧唤醒伪代码：", bold=True, space_after=4)
    add_code(
        doc,
        "#define CPU1_START_ADDR   0xFFFFFFF0U\n"
        "#define CPU1_ENTRY        0x04100000U  /* TBD：与链接脚本一致 */\n\n"
        "void Boot_StartCpu1(void) {\n"
        "    Xil_Out32(CPU1_START_ADDR, CPU1_ENTRY); /* 必须先写入口 */\n"
        "    dsb();\n"
        "    sev(); /* 再发事件；勿与 SGI 混淆 */\n"
        "}",
    )
    add_para(
        doc,
        "握手：① 唤醒 = 0xFFFFFFF0 + SEV；② 握手 = Magic/Heartbeat。若 CPU1 已不在 WFE，需按 AR#53828 复位再拉起。",
    )
    add_para(
        doc,
        "修订记录补充：v1.3 修正启动图与 §6，去掉“SEV=软件中断”及“调度前阻塞等心跳”的不一致。",
        size=9,
        color=(91, 107, 124),
    )

    # 7
    add_heading(doc, "7 中断与核绑定", 1)
    add_picture(doc, figures["irq"], caption="图 7  GIC 中断按核路由")
    add_table(
        doc,
        ["中断源", "Target", "处理核"],
        [
            ["私有定时器 / TTC（节拍）", "各核 PPI", "本核 SysTick"],
            ["以太网", "CPU0", "CPU0"],
            ["UART0 控制台", "CPU0", "CPU0"],
            ["PL IRQ_F2P 采样完成", "CPU1", "CPU1"],
            ["SGI 15（IPC 门铃）", "对端核", "对端 tIpcRx*"],
        ],
        col_widths=[5.5, 4.5, 6.0],
    )
    add_para(doc, "AMP 下每核使用各自私有定时器产生 tick；两镜像 configTICK_RATE_HZ 建议一致（如 1000）。")

    # 8
    add_heading(doc, "8 软件模块与 IPC", 1)
    add_heading(doc, "8.1 模块分解", 2)
    add_table(
        doc,
        ["模块", "位置", "职责"],
        [
            ["boot_cpu0 / boot_cpu1", "各镜像", "启动、握手、拉核"],
            ["board_init", "各镜像", "时钟、UART、Cache、MMU"],
            ["gic_route", "各镜像", "中断优先级与 CPU target"],
            ["ipc_shm", "双核共用头文件", "环形队列、协议、门铃"],
            ["task_table", "各镜像", "本核任务创建表"],
            ["affinity_cfg", "配置头", "逻辑任务→核映射"],
            ["health", "双核", "心跳、越界、死锁探针"],
        ],
        col_widths=[4.5, 4.0, 7.5],
    )
    add_heading(doc, "8.2 任务创建（AMP 亲和）", 2)
    add_para(doc, "AMP 下亲和通过只在目标核镜像创建该任务实现：")
    add_code(
        doc,
        "#if defined(BUILD_FOR_CPU0)\n"
        "#  define THIS_CORE CORE_CPU0\n"
        "#elif defined(BUILD_FOR_CPU1)\n"
        "#  define THIS_CORE CORE_CPU1\n"
        "#endif\n\n"
        "static inline BaseType_t Task_CreateIfLocal(const TaskDesc *d) {\n"
        "    if (d->core != THIS_CORE) return pdPASS;\n"
        "    return xTaskCreate(d->entry, d->name, d->stack_words, NULL, d->prio, NULL);\n"
        "}",
    )
    add_heading(doc, "8.3 IPC 设计", 2)
    add_picture(doc, figures["ipc"], caption="图 6  核间 IPC")
    add_para(doc, "发送：取空槽 → memcpy → 更新 write_idx → DSB → SGI。接收：通知唤醒 → 读槽 → 本地处理 → 推进 read_idx。")
    add_para(doc, "同步规则：", bold=True, space_after=4)
    add_bullets(
        doc,
        [
            "禁止跨核直接操作对端 FreeRTOS 对象",
            "共享区业务字段遵循单写者原则",
            "跨核数据使用 volatile + 内存屏障（dmb/dsb）",
        ],
    )

    # 9
    add_heading(doc, "9 SMP 实现指南（统一任务模型 · 负载均衡试验）", 1)
    add_para(
        doc,
        "定位：AMP 保量产；SMP 做统一任务模型与负载均衡试验。官方 Zynq/CA9 port 多为单核，需 SMP Kernel + 改造 port（IPI/自旋锁/双核启动/每核 tick）。",
    )
    add_heading(doc, "9.1 关键配置", 2)
    add_code(
        doc,
        "#define configNUMBER_OF_CORES             2\n"
        "#define configUSE_CORE_AFFINITY           1\n"
        "#define configRUN_MULTIPLE_PRIORITIES     1  /* 看并行加速；要严优先级语义改 0 */\n"
        "#define configUSE_TASK_PREEMPTION_DISABLE 1\n",
    )
    add_heading(doc, "9.2 统一任务模型", 2)
    add_para(doc, "单 ELF；全部任务在 CPU0 上 xTaskCreate；用 affinity 表达放置，不再按镜像过滤创建。")
    add_code(
        doc,
        "xTaskCreate(CtrlLoopTask, \"ctrl\", 512, NULL, 6, &hCtrl);\n"
        "xTaskCreate(WorkerTask,   \"wa\",   512, NULL, 4, &hWa);\n"
        "vTaskCoreAffinitySet(hCtrl, (1u << 1));                 /* 硬实时钉 CPU1 */\n"
        "vTaskCoreAffinitySet(hWa,   (1u << 0) | (1u << 1));     /* 工人可漂移 */\n",
    )
    add_heading(doc, "9.3 负载均衡试验矩阵", 2)
    add_table(
        doc,
        ["实验", "策略", "观察"],
        [
            ["LB-0", "全部钉核（对照）", "基线抖动/吞吐"],
            ["LB-1", "硬实时钉核；工人 0x3 可漂", "加速比、迁移开销"],
            ["LB-2", "业务尽量漂移", "最激进均衡"],
            ["LB-3", "同 LB-1 且 RUN_MULTIPLE_PRIORITIES=0", "优先级语义影响"],
        ],
        col_widths=[2.5, 7.5, 6.0],
    )
    add_para(
        doc,
        "纪律：先 LB-0 再 LB-1；硬实时禁止无 affinity 乱漂；每次只改一个变量；采集每核占用、运行核直方图、GPIO 抖动、跨核 Queue 时延。",
    )
    add_heading(doc, "9.4 Port / 启动要点", 2)
    add_bullets(
        doc,
        [
            "开 SCU；DDR Normal Shareable；一份堆；每核私有 tick（推荐 PPI ID 29）",
            "写 0xFFFFFFF0 + SEV 拉 CPU1 进同一镜像 secondary 入口",
            "必须有 Yield IPI、双核临界区自旋锁、portGET_CORE_ID",
            "驱动默认钉核；确认线程安全前禁止双核并发进同一驱动",
            "二次拉起参考 AR#53828",
        ],
    )

    # 10
    add_heading(doc, "10 配置、测试、风险与验收", 1)
    add_heading(doc, "10.1 FreeRTOS 配置要点", 2)
    add_bullets(
        doc,
        [
            "configTICK_RATE_HZ = 1000（建议双镜像一致）",
            "configCHECK_FOR_STACK_OVERFLOW = 2",
            "configUSE_MALLOC_FAILED_HOOK = 1",
            "断言宏打印核号后停机",
            "两镜像可使用不同 configTOTAL_HEAP_SIZE",
        ],
    )
    add_heading(doc, "10.2 实现里程碑", 2)
    add_picture(doc, figures["ms"], caption="图 8  实现里程碑")
    add_heading(doc, "10.3 风险与对策", 2)
    add_table(
        doc,
        ["风险", "影响", "对策"],
        [
            ["共享区 Cache 一致性错误", "偶发数据错乱", "默认 Non-cache IPC；评审共享指针"],
            ["CPU1 未正确唤醒", "系统半残", "启动超时告警；打印入口地址"],
            ["中断误绑双核", "双处理/丢中断", "启动 dump GIC target 表"],
            ["跨核碰 FreeRTOS 对象", "HardFault/死锁", "规范 + Review 清单"],
            ["链接脚本重叠", "静默踩内存", "CI 检查 map 区间"],
            ["SMP 端口不成熟", "难查竞态", "量产优先 AMP"],
        ],
        col_widths=[4.5, 4.0, 7.5],
    )
    add_heading(doc, "10.4 验收标准", 2)
    add_bullets(
        doc,
        [
            "上电后双核进入调度，串口可见分核日志",
            "任务列表与亲和表一致",
            "核间消息往返成功，长时间无协议魔数破坏",
            "指定外设中断仅在目标核响应",
            "CPU0 人为负载冲击下，CPU1 周期抖动仍满足指标",
        ],
    )

    add_heading(doc, "附录 C  评审检查清单", 1)
    add_bullets(
        doc,
        [
            "双镜像链接区间无重叠",
            "IPC 区 MMU 属性已确认",
            "每核 tick 源独立且频率正确",
            "所有 SPI 的 CPU target 已表固化",
            "无跨核 FreeRTOS API 对象共享",
            "CPU1 启动地址与入口一致",
            "栈溢出钩子与 malloc 失败钩子已启用",
            "双核心跳与超时复位策略已定义",
            "内存表示例已替换为板级最终地址",
            "附录 D 未核对/待板级项已关闭或有豁免",
        ],
    )

    add_heading(doc, "附录 D  准确性说明与参考文献", 1)
    add_heading(doc, "D.1 文档定位", 2)
    add_para(
        doc,
        "本文为设计基线：初版未对每句做官方签核；v1.2 起对关键硬件/启动事实对照 AMD/Xilinx 与 FreeRTOS 公开资料抽查。"
        "任务划分、示例地址、延迟指标等仍为工程模板/TBD。",
    )
    add_table(
        doc,
        ["标签", "含义"],
        [
            ["已核对", "与权威资料一致，可作为设计前提"],
            ["工程建议", "常见做法或本文推荐，非唯一标准"],
            ["TBD / 板级", "示例或目标值，须按板卡与实测改写"],
            ["待端口确认", "依赖具体 FreeRTOS/BSP，不能默认开箱即用"],
        ],
        col_widths=[3.5, 12.5],
    )

    add_heading(doc, "D.2 已核对项", 2)
    add_table(
        doc,
        ["主题", "结论", "依据"],
        [
            ["私有 L1 / 共享 L2(PL310≈512KB) / SCU", "正确", "UG585"],
            ["CPU1：写 0xFFFFFFF0 后 SEV；保留 0xFFFFFE00–0xFFFFFFF0", "正确", "UG585 Starting Code on CPU 1"],
            ["GIC 可按 CPU target 路由到 CPU0/CPU1/双核", "正确", "UG585 ICDIPTR"],
            ["AMP 双镜像为官方推荐路径之一", "正确（示例多为 bare-metal）", "XAPP1079 / XAPP1078"],
            ["FreeRTOS SMP 亲和 API 存在", "API 真实", "FreeRTOS SMP.md / Kernel"],
        ],
        col_widths=[6.5, 5.0, 4.5],
    )

    add_heading(doc, "D.3 工程建议 / TBD / 待确认（摘要）", 2)
    add_bullets(
        doc,
        [
            "工程建议：量产优先 AMP；IPC 默认 Non-cacheable+SGI；管理@CPU0、硬实时@CPU1",
            "TBD：DDR/IPC 基址与大小、任务表、SGI 号、tick/堆、延迟“数十 µs”须实测",
            "待确认：Zynq-7000 上 FreeRTOS SMP 端口成熟度；双 FreeRTOS AMP 需自研/OpenAMP；CPU1 再拉起参考 AR#53828",
        ],
    )

    add_heading(doc, "D.4 参考文献", 2)
    add_table(
        doc,
        ["编号", "文献", "用途"],
        [
            ["[1]", "UG585 Zynq-7000 SoC TRM", "Cache/SCU/L2/GIC/启动"],
            ["[2]", "UG585 Starting Code on CPU 1", "0xFFFFFFF0 + SEV"],
            ["[3]", "XAPP1079 Simple AMP bare-metal", "双核 AMP 实践"],
            ["[4]", "XAPP1078 Linux + bare-metal AMP", "异构 AMP / FSBL"],
            ["[5]", "Xilinx AR#53828", "CPU1 复位再拉起"],
            ["[6]", "FreeRTOS SMP.md", "亲和 API 与配置"],
            ["[7]", "FreeRTOS-Kernel FreeRTOSConfig 模板", "SMP 宏"],
            ["[8]", "OpenAMP / libmetal", "可选 RPMsg"],
            ["[9]", "Arm Cortex-A9 MPCore / GIC", "一致性与 SGI 背景"],
            ["[10]", "板级 FSBL / lscript / Vivado / BSP", "最终地址权威来源"],
        ],
        col_widths=[1.8, 7.2, 7.0],
    )
    add_para(
        doc,
        "UG585：https://docs.amd.com/r/en-US/ug585-zynq-7000-SoC-TRM ；"
        "Starting Code on CPU 1：https://docs.amd.com/r/en-US/ug585-zynq-7000-SoC-TRM/Starting-Code-on-CPU-1",
        size=9,
        color=(91, 107, 124),
    )
    add_para(
        doc,
        "争议时以 UG585 与板级链接/FSBL 为准，不以本文示例地址为准。",
        bold=True,
    )

    add_para(
        doc,
        "修订记录：v1.0–v1.5 见 Markdown；v1.6 扩展 SMP 为统一任务模型/负载均衡试验指南（配置、启动、LB 矩阵、port 清单）。",
        size=9,
        color=(91, 107, 124),
    )

    FIG.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    doc.save(ARTIFACT)
    return OUT


def main():
    setup_mpl()
    figures = {
        "arch": fig_architecture(),
        "amp_smp": fig_amp_vs_smp(),
        "tasks": fig_task_affinity(),
        "mem": fig_memory_map(),
        "boot": fig_boot_flow(),
        "ipc": fig_ipc(),
        "irq": fig_interrupt(),
        "ms": fig_milestones(),
    }
    out = build_docx(figures)
    print(f"Wrote {out}")
    print(f"Artifact {ARTIFACT}")
    for k, p in figures.items():
        print(f"  {k}: {p}")


if __name__ == "__main__":
    main()
