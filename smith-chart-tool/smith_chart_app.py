#!/usr/bin/env python3
"""Interactive Smith Chart learning tool for RF impedance matching."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import List

import matplotlib

matplotlib.use("TkAgg")
from matplotlib import font_manager, rcParams
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from matplotlib.patches import Circle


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

from smith_math import (
    DEFAULT_R_CIRCLES,
    DEFAULT_X_ARCS,
    LSectionSolution,
    conductance_circle,
    design_l_section,
    gamma_path_from_zn,
    gamma_to_z,
    metrics_from_z,
    reactance_arc,
    resistance_circle,
    series_reactance_path,
    shunt_susceptance_path,
    susceptance_arc,
    vswr_circle_gamma,
    z_to_gamma,
)

HELP_TEXT = """史密斯圆图 · 射频阻抗匹配学习要点

1. 归一化阻抗 z = Z / Z0 = r + jx
2. 反射系数 Γ = (z − 1) / (z + 1)，图上一点对应一个 Γ
3. 等电阻圆（r 圆）：串联电抗沿该圆移动
4. 等电导圆（g 圆）：并联电纳沿该圆移动
5. 圆心 Γ=0 → 完全匹配（Z = Z0）
6. |Γ| 越大，驻波比 VSWR 越高，回波损耗越小

操作提示
• 左侧输入负载 R、X、Z0、频率，点「更新阻抗点」
• 也可直接在圆图上点击，快速放置负载点
• 「匹配元件」可逐步串联/并联 L 或 C，观察轨迹
• 「自动 L 节匹配」给出教科书式两元件匹配方案
"""


class SmithChartApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("史密斯圆图 · 射频阻抗匹配学习工具")
        self.geometry("1280x820")
        self.minsize(1100, 700)

        self.z0 = tk.DoubleVar(value=50.0)
        self.r_ohm = tk.DoubleVar(value=25.0)
        self.x_ohm = tk.DoubleVar(value=40.0)
        self.freq_mhz = tk.DoubleVar(value=100.0)
        self.show_admittance = tk.BooleanVar(value=False)
        self.show_vswr = tk.BooleanVar(value=True)

        self.series_x = tk.DoubleVar(value=0.5)
        self.shunt_b = tk.DoubleVar(value=0.5)

        self.current_zn = complex(0.5, 0.8)
        self.path_segments: List[np.ndarray] = []
        self.match_solutions: List[LSectionSolution] = []

        self._build_style()
        self._build_layout()
        self._draw_chart_base()
        self.update_from_inputs(reset_path=True)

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
        self._build_chart(right)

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

        ttk.Button(parent, text="自动 L 节匹配", command=self.auto_match).pack(fill=tk.X, pady=(4, 8))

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
            height=14,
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

    def _build_chart(self, parent: ttk.Frame) -> None:
        self.fig = Figure(figsize=(7.2, 7.2), dpi=100, facecolor="#f4f7fb")
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=parent)
        self.canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")
        toolbar_frame = ttk.Frame(parent)
        toolbar_frame.grid(row=1, column=0, sticky="ew")
        NavigationToolbar2Tk(self.canvas, toolbar_frame)
        self.canvas.mpl_connect("button_press_event", self.on_chart_click)

        self.solution_var = tk.StringVar(value="匹配方案将显示在这里。")
        ttk.Label(parent, textvariable=self.solution_var, wraplength=760, justify=tk.LEFT).grid(
            row=2, column=0, sticky="ew", pady=(6, 0)
        )

    def _draw_chart_base(self) -> None:
        ax = self.ax
        ax.clear()
        ax.set_aspect("equal")
        ax.set_xlim(-1.15, 1.15)
        ax.set_ylim(-1.15, 1.15)
        ax.set_facecolor("#fbfcfe")
        ax.set_title("Smith Chart", fontsize=13, color="#0b3d5c", pad=10)
        ax.axis("off")

        # Outer unit circle
        ax.add_patch(Circle((0, 0), 1.0, fill=False, ec="#1f3b57", lw=1.6))
        ax.axhline(0, color="#7a8ea3", lw=0.8)
        ax.axvline(0, color="#c5d0db", lw=0.5, ls=":")

        # Resistance circles
        for r in DEFAULT_R_CIRCLES:
            gx, gy = resistance_circle(r)
            ax.plot(gx, gy, color="#4d6b88", lw=0.9 if r != 1 else 1.4, alpha=0.85)
            if r > 0:
                ax.text(r / (r + 1) - 1 / (r + 1) + 0.02, 0.03, f"r={r:g}", fontsize=7, color="#35506b")

        # Reactance arcs
        for x in DEFAULT_X_ARCS:
            for sign in (+1.0, -1.0):
                gx, gy = reactance_arc(sign * x)
                if len(gx) == 0:
                    continue
                ax.plot(gx, gy, color="#6d8aa6", lw=0.8, alpha=0.75)
            # labels near rim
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
            self.ax.plot(vx, vy, color="#d97706", lw=1.0, alpha=0.7, label=f"VSWR={m.vswr:.2f}")

        # Path history
        for seg in self.path_segments:
            self.ax.plot(seg.real, seg.imag, color="#059669", lw=2.0, alpha=0.85)

        self.ax.plot(g.real, g.imag, "o", color="#dc2626", ms=9, zorder=5, label="负载 Γ")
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
            self.path_segments.clear()
            self.solution_var.set("匹配方案将显示在这里。")
        self.redraw()

    def reset_path(self) -> None:
        self.path_segments.clear()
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

    def apply_series(self, dx: float) -> None:
        path = series_reactance_path(self.current_zn, dx)
        gammas = gamma_path_from_zn(path)
        self.path_segments.append(gammas)
        self.current_zn = path[-1]
        z = self.current_zn * float(self.z0.get())
        self.r_ohm.set(round(z.real, 4))
        self.x_ohm.set(round(z.imag, 4))
        self.solution_var.set(
            f"串联电抗：归一化 Δx = {dx:+.3f}。沿等电阻圆移动（r 不变）。"
        )
        self.redraw()

    def apply_shunt(self, db: float) -> None:
        path = shunt_susceptance_path(self.current_zn, db)
        gammas = gamma_path_from_zn(path)
        self.path_segments.append(gammas)
        self.current_zn = path[-1]
        z = self.current_zn * float(self.z0.get())
        self.r_ohm.set(round(z.real, 4))
        self.x_ohm.set(round(z.imag, 4))
        self.solution_var.set(
            f"并联电纳：归一化 Δb = {db:+.3f}。沿等电导圆移动（g 不变）。"
        )
        self.redraw()

    def auto_match(self) -> None:
        try:
            z0 = float(self.z0.get())
            freq = float(self.freq_mhz.get()) * 1e6
            z = complex(float(self.r_ohm.get()), float(self.x_ohm.get()))
            if freq <= 0:
                raise ValueError("频率必须大于 0")
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("输入错误", str(exc))
            return

        # Reset to the entered load before applying solution path
        self.current_zn = z / z0
        self.path_segments.clear()
        sols = design_l_section(z, z0, freq)
        if not sols:
            self.solution_var.set(
                "当前负载没有简单实数 L 节解（常见原因：归一化 r>1 且选用了仅适用于部分区域的拓扑）。"
                "可先用串联/并联元件把点移到 r≤1 或 g≤1 区域再匹配。"
            )
            self.redraw()
            return

        # Apply the first solution visually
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

        # Also list alternate solutions briefly
        if len(sols) > 1:
            lines.append("其他方案：")
            for i, alt in enumerate(sols[1:], start=2):
                desc = "，".join(s.description for s in alt.steps)
                lines.append(f"  {i}. {alt.topology}：{desc}")

        self.current_zn = zn
        z_final = zn * z0
        self.r_ohm.set(round(z_final.real, 4))
        self.x_ohm.set(round(z_final.imag, 4))
        self.solution_var.set("\n".join(lines))
        self.redraw()


def main() -> None:
    app = SmithChartApp()
    app.mainloop()


if __name__ == "__main__":
    main()
