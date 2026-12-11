#!/usr/bin/env python3
"""Interactive Smith Chart learning tool for RF impedance matching."""

from __future__ import annotations

from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import List, Optional

import matplotlib

matplotlib.use("TkAgg")
from matplotlib import font_manager, rcParams
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from matplotlib.patches import Circle

from lessons import LESSONS, LessonDemo
from schematic import demo_topologies, draw_matching_schematic, steps_to_elements
from smith_math import (
    DEFAULT_R_CIRCLES,
    DEFAULT_X_ARCS,
    LSectionSolution,
    MatchStep,
    conductance_circle,
    design_l_section,
    format_bandwidth_summary,
    gamma_path_from_zn,
    gamma_to_z,
    lc_from_normalized_reactance,
    lc_from_normalized_susceptance,
    metrics_from_z,
    reactance_arc,
    resistance_circle,
    series_reactance_path,
    shunt_susceptance_path,
    susceptance_arc,
    sweep_matching_network,
    vswr_circle_gamma,
    zin_after_matching,
    z_to_gamma,
)
from workspace import (
    build_session,
    clipboard_summary,
    load_session,
    markdown_report,
    match_steps_from_json,
    save_session,
)


def _configure_chinese_font() -> None:
    preferred = (
        "WenQuanYi Micro Hei",
        "Noto Sans CJK SC",
        "Source Han Sans SC",
        "Droid Sans Fallback",
        "SimHei",
        "Microsoft YaHei",
        "PingFang SC",
    )
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in preferred:
        if name in available:
            rcParams["font.sans-serif"] = [name, "DejaVu Sans"]
            rcParams["axes.unicode_minus"] = False
            return


_configure_chinese_font()

HELP_TEXT = """史密斯圆图 · 射频阻抗匹配学习要点

1. 归一化阻抗 z = Z / Z0 = r + jx
2. 反射系数 Γ = (z − 1) / (z + 1)，图上一点对应一个 Γ
3. 等电阻圆（r 圆）：串联电抗沿该圆移动
4. 等电导圆（g 圆）：并联电纳沿该圆移动
5. 圆心 Γ=0 → 完全匹配（Z = Z0）
6. |Γ| 越大，驻波比 VSWR 越高，回波损耗越小

建议先打开「原理课堂」按第 1–6 课学习，
再回到圆图页动手匹配，并在「匹配电路图」核对网络。
同事协作：保存 .smith.json 会话、导出报告、复制摘要、查看 S11 带宽。
"""


class SmithChartApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("史密斯圆图 · 射频阻抗匹配学习工具")
        self.geometry("1380x860")
        self.minsize(1180, 720)

        self.z0 = tk.DoubleVar(value=50.0)
        self.r_ohm = tk.DoubleVar(value=25.0)
        self.x_ohm = tk.DoubleVar(value=40.0)
        self.freq_mhz = tk.DoubleVar(value=100.0)
        self.show_admittance = tk.BooleanVar(value=False)
        self.show_vswr = tk.BooleanVar(value=True)

        self.series_x = tk.DoubleVar(value=0.5)
        self.shunt_b = tk.DoubleVar(value=0.5)
        self.session_title = tk.StringVar(value="匹配方案草稿")
        self.session_author = tk.StringVar(value="")
        self.sweep_span = tk.DoubleVar(value=0.5)

        self.current_zn = complex(0.5, 0.8)
        self.load_zn = complex(0.5, 0.8)
        self.path_segments: List[np.ndarray] = []
        self.match_steps: List[MatchStep] = []
        self.match_solutions: List[LSectionSolution] = []
        self.schematic_note = "源 — 匹配网络 — 负载。添加元件或自动匹配后这里会更新。"
        self.current_lesson_index = 0
        self.last_sweep = None
        self._notes_widget: Optional[tk.Text] = None

        self._build_style()
        self._build_layout()
        self._draw_chart_base()
        self.update_from_inputs(reset_path=True)
        self._show_lesson(0)

    def _build_style(self) -> None:
        self.configure(bg="#e8eef4")
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#e8eef4")
        style.configure("Card.TFrame", background="#f7fafc", relief="flat")
        style.configure("TLabel", background="#e8eef4", foreground="#1a2b3c", font=("Segoe UI", 10))
        style.configure("Card.TLabel", background="#f7fafc", foreground="#1a2b3c", font=("Segoe UI", 10))
        style.configure("Title.TLabel", background="#e8eef4", foreground="#0b3d5c", font=("Segoe UI", 14, "bold"))
        style.configure("Metric.TLabel", background="#f7fafc", foreground="#0b3d5c", font=("Consolas", 10))
        style.configure("TButton", font=("Segoe UI", 10))
        style.configure("TCheckbutton", background="#f7fafc", font=("Segoe UI", 10))
        style.configure("TLabelframe", background="#f7fafc")
        style.configure("TLabelframe.Label", background="#f7fafc", foreground="#0b3d5c", font=("Segoe UI", 10, "bold"))
        style.configure("TNotebook", background="#e8eef4")
        style.configure("TNotebook.Tab", font=("Segoe UI", 10, "bold"), padding=[12, 6])

    def _build_layout(self) -> None:
        root = ttk.Frame(self, padding=10)
        root.pack(fill=tk.BOTH, expand=True)

        header = ttk.Label(root, text="史密斯圆图学习工具", style="Title.TLabel")
        header.pack(anchor="w", pady=(0, 8))

        body = ttk.Frame(root)
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        left_wrap = ttk.Frame(body)
        left_wrap.grid(row=0, column=0, sticky="nsw", padx=(0, 10))
        left_canvas = tk.Canvas(left_wrap, width=340, bg="#f7fafc", highlightthickness=0)
        left_scroll = ttk.Scrollbar(left_wrap, orient=tk.VERTICAL, command=left_canvas.yview)
        left_canvas.configure(yscrollcommand=left_scroll.set)
        left_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        left_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        left = ttk.Frame(left_canvas, style="Card.TFrame", padding=12)
        left_window = left_canvas.create_window((0, 0), window=left, anchor="nw")

        def _sync_scroll(_event=None) -> None:
            left_canvas.configure(scrollregion=left_canvas.bbox("all"))
            left_canvas.itemconfigure(left_window, width=left_canvas.winfo_width())

        left.bind("<Configure>", _sync_scroll)
        left_canvas.bind("<Configure>", _sync_scroll)

        right = ttk.Frame(body)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)

        self._build_controls(left)
        self._build_right_tabs(right)

    def _build_controls(self, parent: ttk.Frame) -> None:
        ttk.Label(parent, text="负载与系统参数", style="Card.TLabel", font=("Segoe UI", 11, "bold")).pack(anchor="w")

        form = ttk.Frame(parent, style="Card.TFrame")
        form.pack(fill=tk.X, pady=(8, 4))

        self._add_entry(form, "R (Ω)", self.r_ohm, 0)
        self._add_entry(form, "X (Ω)", self.x_ohm, 1)
        self._add_entry(form, "Z0 (Ω)", self.z0, 2)
        self._add_entry(form, "频率 (MHz)", self.freq_mhz, 3)

        btns = ttk.Frame(parent, style="Card.TFrame")
        btns.pack(fill=tk.X, pady=6)
        ttk.Button(btns, text="更新阻抗点", command=lambda: self.update_from_inputs(reset_path=True)).pack(
            fill=tk.X, pady=2
        )
        ttk.Button(btns, text="重置轨迹", command=self.reset_path).pack(fill=tk.X, pady=2)

        presets = ttk.LabelFrame(parent, text="示例负载", padding=8)
        presets.pack(fill=tk.X, pady=6)
        for label, r, x in (
            ("25+j40（感性）", 25.0, 40.0),
            ("100−j30（容性）", 100.0, -30.0),
            ("10+j0（低阻）", 10.0, 0.0),
            ("50+j0（已匹配）", 50.0, 0.0),
        ):
            ttk.Button(
                presets,
                text=label,
                command=lambda rr=r, xx=x: self.load_preset(rr, xx),
            ).pack(fill=tk.X, pady=1)

        opts = ttk.LabelFrame(parent, text="显示", padding=8)
        opts.pack(fill=tk.X, pady=8)
        ttk.Checkbutton(
            opts, text="显示导纳族 (g / b)", variable=self.show_admittance, command=self.redraw
        ).pack(anchor="w")
        ttk.Checkbutton(
            opts, text="显示当前 VSWR 圆", variable=self.show_vswr, command=self.redraw
        ).pack(anchor="w")

        match = ttk.LabelFrame(parent, text="匹配元件（步进）", padding=8)
        match.pack(fill=tk.X, pady=8)
        self._add_entry(match, "串联 Δx (归一化)", self.series_x, 0)
        row = ttk.Frame(match, style="Card.TFrame")
        row.grid(row=1, column=0, columnspan=2, sticky="ew", pady=2)
        ttk.Button(row, text="串联 +jX", command=lambda: self.apply_series(+abs(self.series_x.get()))).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=1
        )
        ttk.Button(row, text="串联 −jX", command=lambda: self.apply_series(-abs(self.series_x.get()))).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=1
        )

        self._add_entry(match, "并联 Δb (归一化)", self.shunt_b, 2)
        row2 = ttk.Frame(match, style="Card.TFrame")
        row2.grid(row=3, column=0, columnspan=2, sticky="ew", pady=2)
        ttk.Button(row2, text="并联 +jB", command=lambda: self.apply_shunt(+abs(self.shunt_b.get()))).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=1
        )
        ttk.Button(row2, text="并联 −jB", command=lambda: self.apply_shunt(-abs(self.shunt_b.get()))).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=1
        )

        ttk.Button(parent, text="自动 L 节匹配", command=self.auto_match).pack(fill=tk.X, pady=(4, 4))
        ttk.Button(parent, text="打开原理课堂", command=lambda: self.notebook.select(self.lesson_tab)).pack(
            fill=tk.X, pady=(0, 4)
        )
        ttk.Button(parent, text="分析 S11 带宽", command=self.run_bandwidth_sweep).pack(fill=tk.X, pady=(0, 8))

        collab = ttk.LabelFrame(parent, text="同事协作", padding=8)
        collab.pack(fill=tk.X, pady=4)
        self._add_entry(collab, "方案标题", self.session_title, 0)
        self._add_entry(collab, "作者", self.session_author, 1)
        ttk.Label(collab, text="备注", style="Card.TLabel").grid(row=2, column=0, sticky="nw", pady=2)
        self._notes_widget = tk.Text(collab, height=3, width=18, font=("Segoe UI", 9), wrap=tk.WORD)
        self._notes_widget.grid(row=2, column=1, sticky="ew", pady=2)
        row_c = ttk.Frame(collab, style="Card.TFrame")
        row_c.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        ttk.Button(row_c, text="保存会话", command=self.save_session_dialog).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=1
        )
        ttk.Button(row_c, text="打开会话", command=self.load_session_dialog).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=1
        )
        row_c2 = ttk.Frame(collab, style="Card.TFrame")
        row_c2.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(2, 0))
        ttk.Button(row_c2, text="导出报告", command=self.export_report_dialog).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=1
        )
        ttk.Button(row_c2, text="复制摘要", command=self.copy_summary).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=1
        )

        metrics_box = ttk.LabelFrame(parent, text="计算结果", padding=8)
        metrics_box.pack(fill=tk.X, pady=4)
        self.metrics_var = tk.StringVar(value="")
        ttk.Label(metrics_box, textvariable=self.metrics_var, style="Metric.TLabel", justify=tk.LEFT).pack(
            anchor="w"
        )

        help_box = ttk.LabelFrame(parent, text="原理速记", padding=8)
        help_box.pack(fill=tk.BOTH, expand=True, pady=4)
        help = tk.Text(
            help_box,
            height=12,
            width=36,
            wrap=tk.WORD,
            font=("Segoe UI", 9),
            bg="#f0f5f9",
            fg="#1a2b3c",
            relief=tk.FLAT,
            padx=6,
            pady=6,
        )
        help.insert("1.0", HELP_TEXT)
        help.configure(state=tk.DISABLED)
        help.pack(fill=tk.BOTH, expand=True)

    def _add_entry(self, parent: ttk.Frame, label: str, var: tk.Variable, row: int) -> None:
        ttk.Label(parent, text=label, style="Card.TLabel").grid(row=row, column=0, sticky="w", pady=2, padx=(0, 8))
        entry = ttk.Entry(parent, textvariable=var, width=14)
        entry.grid(row=row, column=1, sticky="ew", pady=2)
        parent.columnconfigure(1, weight=1)

    def _build_right_tabs(self, parent: ttk.Frame) -> None:
        self.notebook = ttk.Notebook(parent)
        self.notebook.grid(row=0, column=0, sticky="nsew")

        self.chart_tab = ttk.Frame(self.notebook)
        self.circuit_tab = ttk.Frame(self.notebook)
        self.sweep_tab = ttk.Frame(self.notebook)
        self.lesson_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.chart_tab, text="史密斯圆图")
        self.notebook.add(self.circuit_tab, text="匹配电路图")
        self.notebook.add(self.sweep_tab, text="S11 带宽")
        self.notebook.add(self.lesson_tab, text="原理课堂")

        self._build_chart(self.chart_tab)
        self._build_circuit_tab(self.circuit_tab)
        self._build_sweep_tab(self.sweep_tab)
        self._build_lesson_tab(self.lesson_tab)

    def _build_chart(self, parent: ttk.Frame) -> None:
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)
        self.fig = Figure(figsize=(7.0, 6.6), dpi=100, facecolor="#f4f7fb")
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=parent)
        self.canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")
        toolbar_frame = ttk.Frame(parent)
        toolbar_frame.grid(row=1, column=0, sticky="ew")
        NavigationToolbar2Tk(self.canvas, toolbar_frame)
        self.canvas.mpl_connect("button_press_event", self.on_chart_click)

        self.solution_var = tk.StringVar(value="匹配方案将显示在这里。")
        ttk.Label(parent, textvariable=self.solution_var, wraplength=820, justify=tk.LEFT).grid(
            row=2, column=0, sticky="ew", pady=(6, 0)
        )

    def _build_circuit_tab(self, parent: ttk.Frame) -> None:
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)

        self.schematic_fig = Figure(figsize=(8.2, 4.2), dpi=100, facecolor="#f4f7fb")
        self.schematic_ax = self.schematic_fig.add_subplot(111)
        self.schematic_canvas = FigureCanvasTkAgg(self.schematic_fig, master=parent)
        self.schematic_canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew", padx=4, pady=4)

        explain = ttk.LabelFrame(parent, text="电路与圆图的对应关系", padding=10)
        explain.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 4))
        self.circuit_explain_var = tk.StringVar(
            value=(
                "串联 L/C → 沿等电阻圆移动；并联 L/C → 沿等电导圆移动。"
                "自动匹配或手动步进后，这里会显示当前网络。"
            )
        )
        ttk.Label(explain, textvariable=self.circuit_explain_var, wraplength=900, justify=tk.LEFT).pack(anchor="w")

        demos = ttk.LabelFrame(parent, text="常见拓扑示意", padding=8)
        demos.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 6))
        row = ttk.Frame(demos)
        row.pack(fill=tk.X)
        for title, elements, note in demo_topologies():
            ttk.Button(
                row,
                text=title.split("：")[0],
                command=lambda e=elements, t=title, n=note: self._show_demo_schematic(e, t, n),
            ).pack(side=tk.LEFT, padx=3, pady=2)

    def _build_sweep_tab(self, parent: ttk.Frame) -> None:
        parent.rowconfigure(1, weight=1)
        parent.columnconfigure(0, weight=1)

        controls = ttk.Frame(parent, padding=6)
        controls.grid(row=0, column=0, sticky="ew")
        ttk.Label(controls, text="扫频半宽比例（0.5 = ±50%）").pack(side=tk.LEFT)
        ttk.Entry(controls, textvariable=self.sweep_span, width=8).pack(side=tk.LEFT, padx=6)
        ttk.Button(controls, text="重新扫频", command=self.run_bandwidth_sweep).pack(side=tk.LEFT, padx=4)
        ttk.Label(
            controls,
            text="用于评估 L 节窄带程度，方便和同事讨论带宽裕量",
        ).pack(side=tk.LEFT, padx=8)

        self.sweep_fig = Figure(figsize=(8.0, 4.8), dpi=100, facecolor="#f4f7fb")
        self.sweep_ax = self.sweep_fig.add_subplot(111)
        self.sweep_canvas = FigureCanvasTkAgg(self.sweep_fig, master=parent)
        self.sweep_canvas.get_tk_widget().grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        self._draw_empty_sweep("先完成匹配网络，再点「分析 S11 带宽」。")

        self.sweep_summary_var = tk.StringVar(value="尚无扫频结果。")
        ttk.Label(parent, textvariable=self.sweep_summary_var, wraplength=900, justify=tk.LEFT).grid(
            row=2, column=0, sticky="ew", padx=8, pady=(0, 8)
        )

    def _draw_empty_sweep(self, message: str) -> None:
        self.sweep_ax.clear()
        self.sweep_ax.set_facecolor("#fbfcfe")
        self.sweep_ax.text(0.5, 0.5, message, ha="center", va="center", transform=self.sweep_ax.transAxes, color="#64748b")
        self.sweep_ax.set_xticks([])
        self.sweep_ax.set_yticks([])
        self.sweep_canvas.draw_idle()

    def _build_lesson_tab(self, parent: ttk.Frame) -> None:
        parent.columnconfigure(1, weight=1)
        parent.rowconfigure(0, weight=1)

        side = ttk.Frame(parent, style="Card.TFrame", padding=8)
        side.grid(row=0, column=0, sticky="nsw", padx=(4, 8), pady=4)
        ttk.Label(side, text="课程目录", style="Card.TLabel", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 6))

        self.lesson_list = tk.Listbox(
            side,
            height=16,
            width=28,
            font=("Segoe UI", 10),
            bg="#f8fafc",
            fg="#0f172a",
            activestyle="dotbox",
            selectbackground="#0b3d5c",
            selectforeground="#ffffff",
        )
        self.lesson_list.pack(fill=tk.BOTH, expand=True)
        for lesson in LESSONS:
            self.lesson_list.insert(tk.END, lesson.title)
        self.lesson_list.bind("<<ListboxSelect>>", self._on_lesson_select)

        nav = ttk.Frame(side, style="Card.TFrame")
        nav.pack(fill=tk.X, pady=8)
        ttk.Button(nav, text="上一课", command=self.prev_lesson).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        ttk.Button(nav, text="下一课", command=self.next_lesson).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        ttk.Button(side, text="演示本课", command=self.run_current_lesson_demo).pack(fill=tk.X, pady=2)
        ttk.Button(side, text="显示本课问答", command=self.show_lesson_quiz).pack(fill=tk.X, pady=2)

        content = ttk.Frame(parent, style="Card.TFrame", padding=10)
        content.grid(row=0, column=1, sticky="nsew", padx=(0, 4), pady=4)
        content.rowconfigure(2, weight=1)
        content.columnconfigure(0, weight=1)

        self.lesson_title_var = tk.StringVar(value="")
        self.lesson_summary_var = tk.StringVar(value="")
        ttk.Label(content, textvariable=self.lesson_title_var, style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(content, textvariable=self.lesson_summary_var, style="Card.TLabel").grid(
            row=1, column=0, sticky="w", pady=(4, 8)
        )

        self.lesson_text = tk.Text(
            content,
            wrap=tk.WORD,
            font=("Segoe UI", 11),
            bg="#f8fafc",
            fg="#1a2b3c",
            relief=tk.FLAT,
            padx=10,
            pady=10,
        )
        self.lesson_text.grid(row=2, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(content, orient=tk.VERTICAL, command=self.lesson_text.yview)
        scroll.grid(row=2, column=1, sticky="ns")
        self.lesson_text.configure(yscrollcommand=scroll.set)

        tip = ttk.Label(
            content,
            text="提示：点「演示本课」会自动设置负载、更新圆图轨迹，并切换到电路图页对照。",
            style="Card.TLabel",
        )
        tip.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))

    def _show_demo_schematic(self, elements, title: str, note: str) -> None:
        draw_matching_schematic(
            self.schematic_ax,
            elements=elements,
            load_label="示例 ZL",
            title=title,
            note=note,
        )
        self.schematic_canvas.draw_idle()
        self.circuit_explain_var.set(note)
        self.notebook.select(self.circuit_tab)

    def _draw_chart_base(self) -> None:
        ax = self.ax
        ax.clear()
        ax.set_aspect("equal")
        ax.set_xlim(-1.15, 1.15)
        ax.set_ylim(-1.15, 1.15)
        ax.set_facecolor("#fbfcfe")
        ax.set_title("Smith Chart", fontsize=13, color="#0b3d5c", pad=10)
        ax.axis("off")

        ax.add_patch(Circle((0, 0), 1.0, fill=False, ec="#1f3b57", lw=1.6))
        ax.axhline(0, color="#7a8ea3", lw=0.8)
        ax.axvline(0, color="#c5d0db", lw=0.5, ls=":")

        for r in DEFAULT_R_CIRCLES:
            gx, gy = resistance_circle(r)
            ax.plot(gx, gy, color="#4d6b88", lw=0.9 if r != 1 else 1.4, alpha=0.85)
            if r > 0:
                ax.text(r / (r + 1) - 1 / (r + 1) + 0.02, 0.03, f"r={r:g}", fontsize=7, color="#35506b")

        for x in DEFAULT_X_ARCS:
            for sign in (+1.0, -1.0):
                gx, gy = reactance_arc(sign * x)
                if len(gx) == 0:
                    continue
                ax.plot(gx, gy, color="#6d8aa6", lw=0.8, alpha=0.75)
            g = z_to_gamma(complex(1.0, x), 1.0)
            ax.text(g.real * 1.04, g.imag * 1.04, f"+j{x:g}", fontsize=7, color="#3d5b76", ha="center")
            g = z_to_gamma(complex(1.0, -x), 1.0)
            ax.text(g.real * 1.04, g.imag * 1.04, f"−j{x:g}", fontsize=7, color="#3d5b76", ha="center")

        if self.show_admittance.get():
            for gval in (0.2, 0.5, 1.0, 2.0):
                gx, gy = conductance_circle(gval)
                ax.plot(gx, gy, color="#c0564a", lw=0.7, alpha=0.55, ls="--")
            for bval in (0.5, 1.0, 2.0):
                for sign in (+1.0, -1.0):
                    gx, gy = susceptance_arc(sign * bval)
                    if len(gx):
                        ax.plot(gx, gy, color="#c0564a", lw=0.65, alpha=0.45, ls="--")

        ax.text(1.02, 0.0, "开路", fontsize=8, color="#0b3d5c", va="center")
        ax.text(-1.22, 0.0, "短路", fontsize=8, color="#0b3d5c", va="center")
        ax.text(0.02, 0.05, "匹配点", fontsize=8, color="#0b3d5c")
        ax.plot(0, 0, "o", color="#0b3d5c", ms=4)

    def redraw(self) -> None:
        self._draw_chart_base()
        z0 = float(self.z0.get())
        z = self.current_zn * z0
        m = metrics_from_z(z, z0)
        g = m.gamma

        if self.show_vswr.get() and m.gamma_mag > 1e-6:
            vx, vy = vswr_circle_gamma(m.vswr)
            self.ax.plot(vx, vy, color="#d97706", lw=1.0, alpha=0.7)

        # original load marker
        g0 = z_to_gamma(self.load_zn, 1.0)
        self.ax.plot(g0.real, g0.imag, "o", color="#64748b", ms=7, alpha=0.8)
        self.ax.annotate("ZL", xy=(g0.real, g0.imag), xytext=(-14, 8), textcoords="offset points", fontsize=8, color="#475569")

        for seg in self.path_segments:
            self.ax.plot(seg.real, seg.imag, color="#059669", lw=2.0, alpha=0.85)

        self.ax.plot(g.real, g.imag, "o", color="#dc2626", ms=9, zorder=5)
        self.ax.annotate(
            f"z={m.zn.real:.2f}{m.zn.imag:+.2f}j",
            xy=(g.real, g.imag),
            xytext=(10, 12),
            textcoords="offset points",
            fontsize=9,
            color="#7f1d1d",
            bbox=dict(boxstyle="round,pad=0.25", fc="#fff7ed", ec="#fdba74", alpha=0.95),
        )

        self.canvas.draw_idle()
        self._update_metrics(m)
        self._update_schematic()

    def _update_metrics(self, m) -> None:
        zn = m.zn
        text = (
            f"Z  = {m.z.real:.3f} {m.z.imag:+.3f} j Ω\n"
            f"z  = {zn.real:.4f} {zn.imag:+.4f} j\n"
            f"Γ  = {m.gamma.real:.4f} {m.gamma.imag:+.4f} j\n"
            f"|Γ| = {m.gamma_mag:.4f}\n"
            f"∠Γ = {m.gamma_angle_deg:.2f}°\n"
            f"VSWR = {m.vswr:.3f}\n"
            f"回波损耗 = {m.return_loss_db:.2f} dB\n"
            f"失配损耗 = {m.mismatch_loss_db:.2f} dB\n"
            f"Q ≈ {m.q:.3f}"
        )
        self.metrics_var.set(text)

    def _update_schematic(self) -> None:
        z0 = float(self.z0.get())
        z_load = self.load_zn * z0
        load_label = f"{z_load.real:.1f}{z_load.imag:+.1f}j Ω"
        elements = steps_to_elements(self.match_steps, highlight_index=len(self.match_steps) - 1 if self.match_steps else None)
        title = "当前匹配网络" if self.match_steps else "匹配网络电路图"
        draw_matching_schematic(
            self.schematic_ax,
            elements=elements,
            load_label=load_label,
            title=title,
            note=self.schematic_note,
        )
        self.schematic_canvas.draw_idle()

        if not self.match_steps:
            self.circuit_explain_var.set(
                "当前还没有匹配元件。可在左侧串联/并联步进，或点「自动 L 节匹配」。"
                "也可查看下方常见拓扑示意。"
            )
        else:
            lines = [
                "圆图操作顺序（从负载侧施加）：",
            ]
            for i, step in enumerate(self.match_steps, start=1):
                lines.append(f"{i}. {step.description}")
            lines.append("电路图按源→负载方向绘制（与上表顺序相反）。")
            lines.append(self.schematic_note)
            self.circuit_explain_var.set("\n".join(lines))

    def update_from_inputs(self, reset_path: bool = False) -> None:
        try:
            z0 = float(self.z0.get())
            r = float(self.r_ohm.get())
            x = float(self.x_ohm.get())
            if z0 <= 0:
                raise ValueError("Z0 必须大于 0")
            if r < 0:
                raise ValueError("电阻 R 不能为负")
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("输入错误", str(exc))
            return

        self.current_zn = complex(r, x) / z0
        if reset_path:
            self.load_zn = self.current_zn
            self.path_segments.clear()
            self.match_steps.clear()
            self.schematic_note = "已设置新负载。添加匹配元件后，电路图会同步更新。"
            self.solution_var.set("匹配方案将显示在这里。")
        self.redraw()

    def reset_path(self) -> None:
        self.path_segments.clear()
        self.match_steps.clear()
        self.current_zn = self.load_zn
        z = self.current_zn * float(self.z0.get())
        self.r_ohm.set(round(z.real, 4))
        self.x_ohm.set(round(z.imag, 4))
        self.schematic_note = "轨迹已清空，回到原始负载。"
        self.solution_var.set("轨迹已清空。可继续手动匹配或自动 L 节匹配。")
        self.redraw()

    def load_preset(self, r: float, x: float) -> None:
        self.r_ohm.set(r)
        self.x_ohm.set(x)
        self.update_from_inputs(reset_path=True)
        self.solution_var.set(f"已加载示例负载：{r:g}{x:+g}j Ω")

    def on_chart_click(self, event) -> None:
        if event.inaxes != self.ax or event.xdata is None or event.ydata is None:
            return
        gamma = complex(event.xdata, event.ydata)
        if abs(gamma) > 1.001:
            return
        zn = gamma_to_z(gamma, 1.0)
        z0 = float(self.z0.get())
        z = zn * z0
        self.r_ohm.set(round(z.real, 4))
        self.x_ohm.set(round(z.imag, 4))
        self.update_from_inputs(reset_path=True)

    def _append_step_from_delta(self, kind_prefix: str, delta: float, zn_after: complex) -> None:
        freq = float(self.freq_mhz.get()) * 1e6
        z0 = float(self.z0.get())
        if kind_prefix == "series":
            sk, sv = lc_from_normalized_reactance(delta, freq, z0)
            kind = f"series_{sk}"
            desc = f"串联 {_fmt_public(sk, sv)}（Δx={delta:+.3f}）"
        else:
            sk, sv = lc_from_normalized_susceptance(delta, freq, z0)
            kind = f"shunt_{sk}"
            desc = f"并联 {_fmt_public(sk, sv)}（Δb={delta:+.3f}）"
        if sk not in ("L", "C"):
            return
        self.match_steps.append(
            MatchStep(kind=kind, value=sv, dx_or_db=delta, zn_after=zn_after, description=desc)
        )

    def apply_series(self, dx: float) -> None:
        path = series_reactance_path(self.current_zn, dx)
        gammas = gamma_path_from_zn(path)
        self.path_segments.append(gammas)
        self.current_zn = path[-1]
        self._append_step_from_delta("series", dx, self.current_zn)
        z = self.current_zn * float(self.z0.get())
        self.r_ohm.set(round(z.real, 4))
        self.x_ohm.set(round(z.imag, 4))
        self.schematic_note = "串联电抗：沿等电阻圆（r 不变）移动。"
        self.solution_var.set(f"串联电抗：归一化 Δx = {dx:+.3f}。沿等电阻圆移动（r 不变）。")
        self.redraw()

    def apply_shunt(self, db: float) -> None:
        path = shunt_susceptance_path(self.current_zn, db)
        gammas = gamma_path_from_zn(path)
        self.path_segments.append(gammas)
        self.current_zn = path[-1]
        self._append_step_from_delta("shunt", db, self.current_zn)
        z = self.current_zn * float(self.z0.get())
        self.r_ohm.set(round(z.real, 4))
        self.x_ohm.set(round(z.imag, 4))
        self.schematic_note = "并联电纳：沿等电导圆（g 不变）移动。"
        self.solution_var.set(f"并联电纳：归一化 Δb = {db:+.3f}。沿等电导圆移动（g 不变）。")
        self.redraw()

    def auto_match(self) -> None:
        try:
            z0 = float(self.z0.get())
            freq = float(self.freq_mhz.get()) * 1e6
            # Use original load if we already moved; prefer current entry as design target load
            z = complex(float(self.r_ohm.get()), float(self.x_ohm.get()))
            if self.match_steps:
                z = self.load_zn * z0
            if freq <= 0:
                raise ValueError("频率必须大于 0")
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("输入错误", str(exc))
            return

        self.current_zn = z / z0
        self.load_zn = self.current_zn
        self.path_segments.clear()
        self.match_steps.clear()
        sols = design_l_section(z, z0, freq)
        self.match_solutions = sols
        if not sols:
            self.schematic_note = "当前负载没有简单实数 L 节解。"
            self.solution_var.set(
                "当前负载没有简单实数 L 节解（常见原因：归一化 r>1 且选用了仅适用于部分区域的拓扑）。"
                "可先用串联/并联元件把点移到 r≤1 或 g≤1 区域再匹配。"
            )
            self.r_ohm.set(round(z.real, 4))
            self.x_ohm.set(round(z.imag, 4))
            self.redraw()
            return

        sol = sols[0]
        zn = z / z0
        lines = [f"找到 {len(sols)} 套 L 节方案，已绘制第 1 套：{sol.topology}", sol.note]
        for step in sol.steps:
            if step.kind.startswith("series_"):
                path = series_reactance_path(zn, step.dx_or_db)
            else:
                path = shunt_susceptance_path(zn, step.dx_or_db)
            self.path_segments.append(gamma_path_from_zn(path))
            zn = step.zn_after
            lines.append("• " + step.description)
        self.match_steps = list(sol.steps)

        if len(sols) > 1:
            lines.append("其他方案：")
            for i, alt in enumerate(sols[1:], start=2):
                desc = "，".join(s.description for s in alt.steps)
                lines.append(f"  {i}. {alt.topology}：{desc}")

        self.current_zn = zn
        z_final = zn * z0
        self.r_ohm.set(round(z_final.real, 4))
        self.x_ohm.set(round(z_final.imag, 4))
        self.schematic_note = f"{sol.topology}。{sol.note}"
        self.solution_var.set("\n".join(lines))
        self.redraw()
        self.notebook.select(self.circuit_tab)

    # ---- collaboration / export / sweep ----
    def _notes_text(self) -> str:
        if self._notes_widget is None:
            return ""
        return self._notes_widget.get("1.0", tk.END).strip()

    def _set_notes_text(self, text: str) -> None:
        if self._notes_widget is None:
            return
        self._notes_widget.delete("1.0", tk.END)
        self._notes_widget.insert("1.0", text)

    def _load_complex(self) -> tuple[complex, float, float]:
        z0 = float(self.z0.get())
        z_load = self.load_zn * z0
        freq_mhz = float(self.freq_mhz.get())
        return z_load, z0, freq_mhz

    def _replay_steps_on_chart(self) -> None:
        """Rebuild path/current point from load_zn + match_steps."""
        z0 = float(self.z0.get())
        zn = self.load_zn
        self.path_segments.clear()
        for step in self.match_steps:
            if step.kind.startswith("series_"):
                path = series_reactance_path(zn, step.dx_or_db)
            else:
                path = shunt_susceptance_path(zn, step.dx_or_db)
            self.path_segments.append(gamma_path_from_zn(path))
            zn = path[-1]
        self.current_zn = zn
        z = zn * z0
        self.r_ohm.set(round(z.real, 4))
        self.x_ohm.set(round(z.imag, 4))

    def save_session_dialog(self) -> None:
        z_load, z0, freq_mhz = self._load_complex()
        path = filedialog.asksaveasfilename(
            title="保存匹配会话",
            defaultextension=".smith.json",
            filetypes=[("Smith session", "*.smith.json"), ("JSON", "*.json"), ("All", "*.*")],
            initialfile=f"{self.session_title.get() or 'match'}.smith.json",
        )
        if not path:
            return
        session = build_session(
            title=self.session_title.get(),
            author=self.session_author.get(),
            notes=self._notes_text(),
            z0=z0,
            freq_mhz=freq_mhz,
            load_r=z_load.real,
            load_x=z_load.imag,
            show_admittance=self.show_admittance.get(),
            show_vswr=self.show_vswr.get(),
            steps=self.match_steps,
        )
        save_session(path, session)
        messagebox.showinfo("已保存", f"会话已保存，可直接发给同事：\n{path}")

    def load_session_dialog(self) -> None:
        path = filedialog.askopenfilename(
            title="打开匹配会话",
            filetypes=[("Smith session", "*.smith.json"), ("JSON", "*.json"), ("All", "*.*")],
        )
        if not path:
            return
        try:
            data = load_session(path)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("打开失败", str(exc))
            return

        self.session_title.set(str(data.get("title", "匹配方案")))
        self.session_author.set(str(data.get("author", "")))
        self._set_notes_text(str(data.get("notes", "")))
        self.z0.set(float(data["z0"]))
        self.freq_mhz.set(float(data["freq_mhz"]))
        self.show_admittance.set(bool(data.get("show_admittance", False)))
        self.show_vswr.set(bool(data.get("show_vswr", True)))
        self.r_ohm.set(float(data["load_r"]))
        self.x_ohm.set(float(data["load_x"]))
        self.update_from_inputs(reset_path=True)
        self.match_steps = match_steps_from_json(data.get("steps", []))
        self._replay_steps_on_chart()
        self.schematic_note = f"已从会话加载：{Path(path).name}"
        self.solution_var.set(f"已打开会话：{Path(path).name}")
        self.redraw()
        if self.match_steps:
            self.notebook.select(self.circuit_tab)

    def copy_summary(self) -> None:
        z_load, z0, freq_mhz = self._load_complex()
        text = clipboard_summary(
            title=self.session_title.get(),
            z0=z0,
            freq_mhz=freq_mhz,
            load_r=z_load.real,
            load_x=z_load.imag,
            steps=self.match_steps,
            metrics=metrics_from_z(z_load, z0),
        )
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()
        messagebox.showinfo("已复制", "方案摘要已复制到剪贴板，可粘贴到聊天/邮件。")

    def export_report_dialog(self) -> None:
        z_load, z0, freq_mhz = self._load_complex()
        directory = filedialog.askdirectory(title="选择报告导出目录")
        if not directory:
            return
        out_dir = Path(directory)
        stem = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in (self.session_title.get() or "report"))
        chart_name = f"{stem}_smith_chart.png"
        schematic_name = f"{stem}_schematic.png"
        sweep_name = f"{stem}_s11.png"
        md_name = f"{stem}_report.md"
        json_name = f"{stem}.smith.json"

        self.fig.savefig(out_dir / chart_name, bbox_inches="tight", facecolor=self.fig.get_facecolor())
        self.schematic_fig.savefig(
            out_dir / schematic_name, bbox_inches="tight", facecolor=self.schematic_fig.get_facecolor()
        )

        sweep_summary = ""
        sweep_image = ""
        if self.match_steps:
            try:
                self.run_bandwidth_sweep(silent=True)
                self.sweep_fig.savefig(
                    out_dir / sweep_name, bbox_inches="tight", facecolor=self.sweep_fig.get_facecolor()
                )
                sweep_image = sweep_name
                if self.last_sweep is not None:
                    sweep_summary = format_bandwidth_summary(self.last_sweep)
            except Exception:  # noqa: BLE001
                sweep_image = ""

        metrics_load = metrics_from_z(z_load, z0)
        metrics_matched = None
        if self.match_steps:
            z_in = zin_after_matching(z_load, self.match_steps, freq_mhz * 1e6)
            metrics_matched = metrics_from_z(z_in, z0)

        report = markdown_report(
            title=self.session_title.get(),
            author=self.session_author.get(),
            notes=self._notes_text(),
            z0=z0,
            freq_mhz=freq_mhz,
            load_r=z_load.real,
            load_x=z_load.imag,
            steps=self.match_steps,
            metrics_load=metrics_load,
            metrics_matched=metrics_matched,
            sweep_summary=sweep_summary,
            chart_image=chart_name,
            schematic_image=schematic_name,
            sweep_image=sweep_image,
        )
        (out_dir / md_name).write_text(report, encoding="utf-8")
        session = build_session(
            title=self.session_title.get(),
            author=self.session_author.get(),
            notes=self._notes_text(),
            z0=z0,
            freq_mhz=freq_mhz,
            load_r=z_load.real,
            load_x=z_load.imag,
            show_admittance=self.show_admittance.get(),
            show_vswr=self.show_vswr.get(),
            steps=self.match_steps,
        )
        save_session(out_dir / json_name, session)
        messagebox.showinfo(
            "导出完成",
            f"已导出到：\n{out_dir}\n\n包含：\n- {md_name}\n- {json_name}\n- 圆图/电路图"
            + (f"/S11 图" if sweep_image else ""),
        )

    def run_bandwidth_sweep(self, silent: bool = False) -> None:
        if not self.match_steps:
            if not silent:
                messagebox.showwarning("无法扫频", "请先添加匹配元件或执行自动 L 节匹配。")
            return
        try:
            z_load, z0, freq_mhz = self._load_complex()
            span = float(self.sweep_span.get())
            if not (0.05 <= span <= 0.95):
                raise ValueError("扫频半宽比例建议在 0.05 ~ 0.95")
            sweep = sweep_matching_network(
                z_load,
                self.match_steps,
                z0,
                freq_mhz * 1e6,
                span_ratio=span,
            )
        except Exception as exc:  # noqa: BLE001
            if not silent:
                messagebox.showerror("扫频失败", str(exc))
            return

        self.last_sweep = sweep
        self.sweep_ax.clear()
        self.sweep_ax.set_facecolor("#fbfcfe")
        f_mhz = sweep.freq_hz / 1e6
        self.sweep_ax.plot(f_mhz, sweep.s11_db, color="#0f766e", lw=2.0, label="S11")
        self.sweep_ax.axhline(-10, color="#d97706", ls="--", lw=1.0, label="-10 dB")
        self.sweep_ax.axhline(-15, color="#dc2626", ls=":", lw=1.0, label="-15 dB")
        self.sweep_ax.axvline(sweep.f_center_hz / 1e6, color="#64748b", ls="--", lw=1.0)
        self.sweep_ax.set_xlabel("频率 (MHz)")
        self.sweep_ax.set_ylabel("S11 (dB)")
        self.sweep_ax.set_title("匹配网络 S11 扫频（ZL 视为与频率无关）")
        self.sweep_ax.grid(True, alpha=0.3)
        self.sweep_ax.legend(loc="best", fontsize=8)
        self.sweep_fig.tight_layout()
        self.sweep_canvas.draw_idle()
        summary = format_bandwidth_summary(sweep)
        self.sweep_summary_var.set(summary)
        if not silent:
            self.notebook.select(self.sweep_tab)

    # ---- lessons ----
    def _on_lesson_select(self, _event=None) -> None:
        selection = self.lesson_list.curselection()
        if not selection:
            return
        self._show_lesson(int(selection[0]))

    def _show_lesson(self, index: int) -> None:
        index = max(0, min(index, len(LESSONS) - 1))
        self.current_lesson_index = index
        lesson = LESSONS[index]
        self.lesson_list.selection_clear(0, tk.END)
        self.lesson_list.selection_set(index)
        self.lesson_list.see(index)
        self.lesson_title_var.set(lesson.title)
        self.lesson_summary_var.set(lesson.summary)
        self.lesson_text.configure(state=tk.NORMAL)
        self.lesson_text.delete("1.0", tk.END)
        self.lesson_text.insert("1.0", lesson.body)
        self.lesson_text.configure(state=tk.DISABLED)

    def prev_lesson(self) -> None:
        self._show_lesson(self.current_lesson_index - 1)

    def next_lesson(self) -> None:
        self._show_lesson(self.current_lesson_index + 1)

    def show_lesson_quiz(self) -> None:
        lesson = LESSONS[self.current_lesson_index]
        if not lesson.quiz:
            messagebox.showinfo("问答", "本课暂无问答题。")
            return
        lines = [lesson.title, ""]
        for i, (q, a) in enumerate(lesson.quiz, start=1):
            lines.append(f"Q{i}. {q}")
            lines.append(f"A{i}. {a}")
            lines.append("")
        messagebox.showinfo("本课问答", "\n".join(lines))

    def run_current_lesson_demo(self) -> None:
        lesson = LESSONS[self.current_lesson_index]
        demo = lesson.demo
        if demo is None:
            messagebox.showinfo("演示", "本课没有绑定演示。")
            return
        self._apply_lesson_demo(demo)
        self.solution_var.set(f"课堂演示：{lesson.title}")
        if demo.auto_match:
            self.notebook.select(self.circuit_tab)
        else:
            self.notebook.select(self.chart_tab)

    def _apply_lesson_demo(self, demo: LessonDemo) -> None:
        self.z0.set(demo.z0)
        self.freq_mhz.set(demo.freq_mhz)
        self.show_admittance.set(demo.show_admittance)
        self.show_vswr.set(demo.show_vswr)
        self.r_ohm.set(demo.r_ohm)
        self.x_ohm.set(demo.x_ohm)
        self.update_from_inputs(reset_path=True)
        self.schematic_note = demo.schematic_note or self.schematic_note

        if demo.auto_match:
            self.auto_match()
            return
        if demo.apply_series_dx is not None:
            self.apply_series(demo.apply_series_dx)
        if demo.apply_shunt_db is not None:
            self.apply_shunt(demo.apply_shunt_db)


def _fmt_public(kind: str, value: float) -> str:
    if kind == "L":
        if value >= 1e-6:
            return f"{value * 1e6:.3f} µH"
        return f"{value * 1e9:.3f} nH"
    if kind == "C":
        if value >= 1e-9:
            return f"{value * 1e9:.3f} nF"
        return f"{value * 1e12:.3f} pF"
    return "—"


def main() -> None:
    app = SmithChartApp()
    app.mainloop()


if __name__ == "__main__":
    main()
