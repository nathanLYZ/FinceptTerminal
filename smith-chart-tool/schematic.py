"""Simple RF matching-network schematic drawing helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from matplotlib.axes import Axes
from matplotlib.patches import Arc, Circle, FancyBboxPatch

from smith_math import MatchStep, format_lc


@dataclass(frozen=True)
class SchematicElement:
    """One lumped element in source → load order."""

    placement: str  # "series" | "shunt"
    kind: str  # "L" | "C" | "R" | "Z"
    label: str
    highlight: bool = False


def steps_to_elements(
    steps: Sequence[MatchStep],
    highlight_index: Optional[int] = None,
    *,
    source_to_load: bool = True,
) -> List[SchematicElement]:
    """
    Convert match steps to schematic elements.

    Match steps are stored in Smith-chart application order (from the load).
    When source_to_load=True (default), reverse them for a source→load drawing.
    """
    ordered = list(reversed(steps)) if source_to_load else list(steps)
    # Map highlight from application-order index into drawing order
    highlight_draw = None
    if highlight_index is not None and steps:
        app_index = highlight_index if highlight_index >= 0 else len(steps) + highlight_index
        if source_to_load:
            highlight_draw = len(steps) - 1 - app_index
        else:
            highlight_draw = app_index

    elements: List[SchematicElement] = []
    for i, step in enumerate(ordered):
        placement, kind = step.kind.split("_", 1)
        value_kind = "L" if kind == "L" else "C"
        label = format_lc(value_kind, step.value)
        elements.append(
            SchematicElement(
                placement=placement,
                kind=value_kind,
                label=label,
                highlight=highlight_draw is not None and i == highlight_draw,
            )
        )
    return elements


def _wire(ax: Axes, x0: float, y0: float, x1: float, y1: float, color: str = "#1f3b57") -> None:
    ax.plot([x0, x1], [y0, y1], color=color, lw=1.8, solid_capstyle="round")


def _draw_source(ax: Axes, x: float, y: float) -> float:
    ax.add_patch(Circle((x, y), 0.28, fill=False, ec="#0b3d5c", lw=1.6))
    ax.plot([x - 0.12, x + 0.12], [y + 0.08, y + 0.08], color="#0b3d5c", lw=1.5)
    ax.plot([x - 0.08, x + 0.08], [y - 0.08, y - 0.08], color="#0b3d5c", lw=1.5)
    ax.text(x, y + 0.55, "源 Z0", ha="center", va="bottom", fontsize=9, color="#0b3d5c")
    _wire(ax, x, y - 0.28, x, y - 1.15)
    _wire(ax, x, y - 1.15, x + 0.55, y - 1.15)
    _wire(ax, x + 0.28, y, x + 0.55, y)
    return x + 0.55


def _draw_load(ax: Axes, x: float, y: float, load_label: str) -> None:
    _wire(ax, x, y, x + 0.35, y)
    ax.add_patch(FancyBboxPatch((x + 0.35, y - 0.35), 0.9, 0.7, boxstyle="round,pad=0.05", fill=False, ec="#b45309", lw=1.6))
    ax.text(x + 0.8, y, "ZL", ha="center", va="center", fontsize=10, color="#9a3412", fontweight="bold")
    ax.text(x + 0.8, y - 0.55, load_label, ha="center", va="top", fontsize=8, color="#9a3412")
    _wire(ax, x + 0.8, y - 0.35, x + 0.8, y - 1.15)
    _wire(ax, x, y - 1.15, x + 0.8, y - 1.15)


def _draw_series_l(ax: Axes, x: float, y: float, label: str, color: str) -> float:
    _wire(ax, x, y, x + 0.08, y)
    cx = x + 0.2
    for _ in range(4):
        ax.add_patch(Arc((cx, y), 0.24, 0.42, theta1=0, theta2=180, ec=color, lw=1.8))
        cx += 0.22
    end = cx - 0.1
    _wire(ax, end, y, end + 0.12, y)
    ax.text((x + end) / 2, y + 0.42, f"L\n{label}", ha="center", va="bottom", fontsize=8, color=color)
    return end + 0.12


def _draw_series_c(ax: Axes, x: float, y: float, label: str, color: str) -> float:
    _wire(ax, x, y, x + 0.25, y)
    ax.plot([x + 0.25, x + 0.25], [y - 0.28, y + 0.28], color=color, lw=2.2)
    ax.plot([x + 0.38, x + 0.38], [y - 0.28, y + 0.28], color=color, lw=2.2)
    _wire(ax, x + 0.38, y, x + 0.65, y)
    ax.text(x + 0.315, y + 0.42, f"C\n{label}", ha="center", va="bottom", fontsize=8, color=color)
    return x + 0.65


def _draw_shunt_l(ax: Axes, x: float, y: float, label: str, color: str) -> float:
    # tee point
    _wire(ax, x, y, x + 0.45, y)
    mid = x + 0.22
    _wire(ax, mid, y, mid, y - 0.25)
    cy = y - 0.4
    for _ in range(3):
        ax.add_patch(Arc((mid, cy), 0.34, 0.22, theta1=90, theta2=270, ec=color, lw=1.8))
        cy -= 0.18
    _wire(ax, mid, cy + 0.05, mid, y - 1.15)
    ax.text(mid + 0.28, y - 0.7, f"L\n{label}", ha="left", va="center", fontsize=8, color=color)
    return x + 0.45


def _draw_shunt_c(ax: Axes, x: float, y: float, label: str, color: str) -> float:
    _wire(ax, x, y, x + 0.45, y)
    mid = x + 0.22
    _wire(ax, mid, y, mid, y - 0.35)
    ax.plot([mid - 0.22, mid + 0.22], [y - 0.35, y - 0.35], color=color, lw=2.2)
    ax.plot([mid - 0.22, mid + 0.22], [y - 0.48, y - 0.48], color=color, lw=2.2)
    _wire(ax, mid, y - 0.48, mid, y - 1.15)
    ax.text(mid + 0.28, y - 0.55, f"C\n{label}", ha="left", va="center", fontsize=8, color=color)
    return x + 0.45


def draw_matching_schematic(
    ax: Axes,
    *,
    elements: Sequence[SchematicElement],
    load_label: str = "负载",
    title: str = "匹配网络电路图",
    note: str = "",
) -> None:
    """Draw source — matching network — load on a matplotlib Axes."""
    ax.clear()
    ax.set_xlim(-0.2, 6.8)
    ax.set_ylim(-1.55, 1.35)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_facecolor("#fbfcfe")
    ax.set_title(title, fontsize=12, color="#0b3d5c", pad=8)

    # ground rail hint
    ax.plot([-0.05, 6.5], [-1.15, -1.15], color="#94a3b8", lw=1.0, ls=":")

    x = _draw_source(ax, 0.35, 0.0)
    if not elements:
        ax.text(2.8, 0.15, "（尚未添加匹配元件）", ha="center", fontsize=10, color="#64748b")
        _wire(ax, x, 0.0, x + 1.2, 0.0)
        x = x + 1.2
    else:
        for el in elements:
            color = "#dc2626" if el.highlight else "#0f766e"
            if el.placement == "series" and el.kind == "L":
                x = _draw_series_l(ax, x, 0.0, el.label, color)
            elif el.placement == "series" and el.kind == "C":
                x = _draw_series_c(ax, x, 0.0, el.label, color)
            elif el.placement == "shunt" and el.kind == "L":
                x = _draw_shunt_l(ax, x, 0.0, el.label, color)
            elif el.placement == "shunt" and el.kind == "C":
                x = _draw_shunt_c(ax, x, 0.0, el.label, color)
            else:
                _wire(ax, x, 0.0, x + 0.4, 0.0)
                x += 0.4

    _draw_load(ax, x, 0.0, load_label)
    if note:
        ax.text(3.2, -1.45, note, ha="center", va="top", fontsize=8.5, color="#334155")


def demo_topologies() -> List[Tuple[str, List[SchematicElement], str]]:
    """Static example schematics for the learning tab."""
    return [
        (
            "串联电抗：只改 X，沿等 r 圆走",
            [SchematicElement("series", "L", "示例 L", True)],
            "串联 L/C → 阻抗虚部变化，实部不变。",
        ),
        (
            "并联电纳：只改 B，沿等 g 圆走",
            [SchematicElement("shunt", "C", "示例 C", True)],
            "并联 L/C → 导纳虚部变化，电导不变。",
        ),
        (
            "L 节：串联 → 并联",
            [
                SchematicElement("series", "C", "Cs", True),
                SchematicElement("shunt", "C", "Cp"),
            ],
            "先串联把点移到 g=1 圆，再并联消掉剩余电纳。",
        ),
        (
            "L 节：并联 → 串联",
            [
                SchematicElement("shunt", "L", "Lp", True),
                SchematicElement("series", "L", "Ls"),
            ],
            "先并联把点移到 r=1 圆，再串联消掉剩余电抗。",
        ),
    ]
