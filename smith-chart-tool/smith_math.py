"""Smith chart and RF impedance-matching math helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence, Tuple

import numpy as np

ComplexLike = complex | float


@dataclass(frozen=True)
class RfMetrics:
    """Derived RF quantities for a load on a given Z0."""

    z: complex
    z0: float
    zn: complex
    gamma: complex
    gamma_mag: float
    gamma_angle_deg: float
    vswr: float
    return_loss_db: float
    mismatch_loss_db: float
    q: float


def normalize_z(z: ComplexLike, z0: float) -> complex:
    if z0 <= 0:
        raise ValueError("Z0 must be positive")
    return complex(z) / z0


def denormalize_z(zn: ComplexLike, z0: float) -> complex:
    return complex(zn) * z0


def z_to_gamma(z: ComplexLike, z0: float = 1.0) -> complex:
    zn = normalize_z(z, z0) if z0 != 1.0 else complex(z)
    denom = zn + 1.0
    if abs(denom) < 1e-15:
        return complex(1.0, 0.0)
    return (zn - 1.0) / denom


def gamma_to_z(gamma: ComplexLike, z0: float = 1.0) -> complex:
    g = complex(gamma)
    denom = 1.0 - g
    if abs(denom) < 1e-15:
        return complex(1e12, 0.0)
    zn = (1.0 + g) / denom
    return denormalize_z(zn, z0) if z0 != 1.0 else zn


def y_from_z(z: ComplexLike) -> complex:
    zc = complex(z)
    if abs(zc) < 1e-15:
        return complex(1e12, 0.0)
    return 1.0 / zc


def metrics_from_z(z: ComplexLike, z0: float = 50.0) -> RfMetrics:
    zn = normalize_z(z, z0)
    gamma = z_to_gamma(zn, 1.0)
    mag = float(abs(gamma))
    mag = min(mag, 0.999999)
    angle = float(np.degrees(np.angle(gamma)))
    vswr = (1.0 + mag) / (1.0 - mag)
    rl = float("inf") if mag < 1e-15 else -20.0 * np.log10(mag)
    ml = -10.0 * np.log10(max(1e-15, 1.0 - mag * mag))
    q = abs(zn.imag) / max(zn.real, 1e-15)
    return RfMetrics(
        z=complex(z),
        z0=float(z0),
        zn=zn,
        gamma=gamma,
        gamma_mag=mag,
        gamma_angle_deg=angle,
        vswr=float(vswr),
        return_loss_db=float(rl),
        mismatch_loss_db=float(ml),
        q=float(q),
    )


def resistance_circle(r: float, n: int = 256) -> Tuple[np.ndarray, np.ndarray]:
    """Constant-resistance circle in Gamma plane."""
    r = max(r, 0.0)
    center = r / (r + 1.0)
    radius = 1.0 / (r + 1.0)
    t = np.linspace(0.0, 2.0 * np.pi, n)
    return center + radius * np.cos(t), radius * np.sin(t)


def reactance_arc(x: float, n: int = 256) -> Tuple[np.ndarray, np.ndarray]:
    """Constant-reactance arc inside the unit circle."""
    if abs(x) < 1e-12:
        # Horizontal diameter (x = 0)
        g = np.linspace(-1.0, 1.0, n)
        return g, np.zeros_like(g)

    center_y = 1.0 / x
    radius = abs(1.0 / x)
    # Parametrize the full circle, keep only points inside |Γ| <= 1
    t = np.linspace(0.0, 2.0 * np.pi, n * 4)
    gx = 1.0 + radius * np.cos(t)
    gy = center_y + radius * np.sin(t)
    mask = gx * gx + gy * gy <= 1.0 + 1e-9
    return gx[mask], gy[mask]


def conductance_circle(g: float, n: int = 256) -> Tuple[np.ndarray, np.ndarray]:
    """Constant-conductance circle (admittance chart family)."""
    g = max(g, 0.0)
    center = -g / (g + 1.0)
    radius = 1.0 / (g + 1.0)
    t = np.linspace(0.0, 2.0 * np.pi, n)
    return center + radius * np.cos(t), radius * np.sin(t)


def susceptance_arc(b: float, n: int = 256) -> Tuple[np.ndarray, np.ndarray]:
    if abs(b) < 1e-12:
        g = np.linspace(-1.0, 1.0, n)
        return g, np.zeros_like(g)
    center_y = -1.0 / b
    radius = abs(1.0 / b)
    t = np.linspace(0.0, 2.0 * np.pi, n * 4)
    gx = -1.0 + radius * np.cos(t)
    gy = center_y + radius * np.sin(t)
    mask = gx * gx + gy * gy <= 1.0 + 1e-9
    return gx[mask], gy[mask]


def series_reactance_path(zn: complex, dx: float, steps: int = 80) -> List[complex]:
    """Move along constant-r circle by adding series j*dx (normalized)."""
    xs = np.linspace(0.0, dx, steps)
    return [complex(zn.real, zn.imag + x) for x in xs]


def shunt_susceptance_path(zn: complex, db: float, steps: int = 80) -> List[complex]:
    """Move along constant-g circle by adding shunt j*db (normalized admittance)."""
    yn = y_from_z(zn)
    bs = np.linspace(0.0, db, steps)
    path: List[complex] = []
    for b in bs:
        y = complex(yn.real, yn.imag + b)
        path.append(1.0 / y if abs(y) > 1e-15 else complex(1e12, 0.0))
    return path


def gamma_path_from_zn(path_zn: Sequence[complex]) -> np.ndarray:
    return np.array([z_to_gamma(z, 1.0) for z in path_zn], dtype=complex)


def lc_from_normalized_reactance(x: float, freq_hz: float, z0: float) -> Tuple[str, float]:
    """Map normalized series reactance to L (H) or C (F)."""
    w = 2.0 * np.pi * freq_hz
    x_ohm = x * z0
    if abs(x_ohm) < 1e-18:
        return ("open", 0.0)
    if x_ohm > 0:
        return ("L", x_ohm / w)
    return ("C", -1.0 / (w * x_ohm))


def lc_from_normalized_susceptance(b: float, freq_hz: float, z0: float) -> Tuple[str, float]:
    """Map normalized shunt susceptance to L (H) or C (F)."""
    w = 2.0 * np.pi * freq_hz
    y0 = 1.0 / z0
    b_siemens = b * y0
    if abs(b_siemens) < 1e-18:
        return ("open", 0.0)
    if b_siemens > 0:
        # Capacitive susceptance
        return ("C", b_siemens / w)
    # Inductive susceptance (negative)
    return ("L", -1.0 / (w * b_siemens))


@dataclass
class MatchStep:
    kind: str  # series_L, series_C, shunt_L, shunt_C
    value: float  # Henry or Farad
    dx_or_db: float  # normalized X or B applied
    zn_after: complex
    description: str


@dataclass
class LSectionSolution:
    topology: str
    steps: List[MatchStep]
    zn_final: complex
    note: str


def format_lc(kind: str, value: float) -> str:
    if kind == "L":
        if value >= 1e-6:
            return f"{value * 1e6:.3f} µH"
        return f"{value * 1e9:.3f} nH"
    if kind == "C":
        if value >= 1e-9:
            return f"{value * 1e9:.3f} nF"
        return f"{value * 1e12:.3f} pF"
    return "—"


# Backward-compatible alias
_fmt_lc = format_lc


def design_l_section(z_load: ComplexLike, z0: float, freq_hz: float) -> List[LSectionSolution]:
    """
    Design up to two real L-section matches (series-shunt / shunt-series).

    Educational implementation for |ZL| cases commonly used in textbooks.
    """
    zn = normalize_z(z_load, z0)
    r, x = zn.real, zn.imag
    solutions: List[LSectionSolution] = []

    # Topology A: series then shunt (to match to 1+j0)
    # After series j xs, z1 = r + j(x+xs). Then shunt brings admittance to 1.
    # Solve for xs such that Re(1/z1) = 1, then bs = -Im(1/z1)
    #  r / (r^2 + (x+xs)^2) = 1  =>  r = r^2 + (x+xs)^2  => (x+xs)^2 = r - r^2
    disc = r - r * r
    if r > 0 and disc >= -1e-12:
        disc = max(disc, 0.0)
        for sign in (+1.0, -1.0):
            xs = -x + sign * np.sqrt(disc)
            z1 = complex(r, x + xs)
            y1 = y_from_z(z1)
            bs = -y1.imag
            steps: List[MatchStep] = []
            # series element
            sk, sv = lc_from_normalized_reactance(xs, freq_hz, z0)
            if sk in ("L", "C") and abs(xs) > 1e-10:
                steps.append(
                    MatchStep(
                        kind=f"series_{sk}",
                        value=sv,
                        dx_or_db=xs,
                        zn_after=z1,
                        description=f"串联 {_fmt_lc(sk, sv)}（Δx={xs:+.3f}）",
                    )
                )
            # shunt element
            bk, bv = lc_from_normalized_susceptance(bs, freq_hz, z0)
            z2 = 1.0 / complex(y1.real, y1.imag + bs)
            if bk in ("L", "C") and abs(bs) > 1e-10:
                steps.append(
                    MatchStep(
                        kind=f"shunt_{bk}",
                        value=bv,
                        dx_or_db=bs,
                        zn_after=z2,
                        description=f"并联 {_fmt_lc(bk, bv)}（Δb={bs:+.3f}）",
                    )
                )
            if steps:
                solutions.append(
                    LSectionSolution(
                        topology="串联 → 并联 (L 节)",
                        steps=steps,
                        zn_final=z2,
                        note="先沿等 r 圆移动，再沿等 g 圆移到圆心。",
                    )
                )

    # Topology B: shunt then series
    yn = y_from_z(zn)
    g, b = yn.real, yn.imag
    disc_y = g - g * g
    if g > 0 and disc_y >= -1e-12:
        disc_y = max(disc_y, 0.0)
        for sign in (+1.0, -1.0):
            bs = -b + sign * np.sqrt(disc_y)
            y1 = complex(g, b + bs)
            z1 = 1.0 / y1
            xs = -z1.imag
            z2 = complex(z1.real, z1.imag + xs)
            steps = []
            bk, bv = lc_from_normalized_susceptance(bs, freq_hz, z0)
            if bk in ("L", "C") and abs(bs) > 1e-10:
                steps.append(
                    MatchStep(
                        kind=f"shunt_{bk}",
                        value=bv,
                        dx_or_db=bs,
                        zn_after=z1,
                        description=f"并联 {_fmt_lc(bk, bv)}（Δb={bs:+.3f}）",
                    )
                )
            sk, sv = lc_from_normalized_reactance(xs, freq_hz, z0)
            if sk in ("L", "C") and abs(xs) > 1e-10:
                steps.append(
                    MatchStep(
                        kind=f"series_{sk}",
                        value=sv,
                        dx_or_db=xs,
                        zn_after=z2,
                        description=f"串联 {_fmt_lc(sk, sv)}（Δx={xs:+.3f}）",
                    )
                )
            if steps:
                solutions.append(
                    LSectionSolution(
                        topology="并联 → 串联 (L 节)",
                        steps=steps,
                        zn_final=z2,
                        note="先沿等 g 圆移动，再沿等 r 圆移到圆心。",
                    )
                )

    # Deduplicate near-identical solutions
    unique: List[LSectionSolution] = []
    for sol in solutions:
        key = (
            sol.topology,
            tuple((s.kind, round(s.value, 15), round(s.dx_or_db, 6)) for s in sol.steps),
        )
        if all(
            (
                u.topology,
                tuple((s.kind, round(s.value, 15), round(s.dx_or_db, 6)) for s in u.steps),
            )
            != key
            for u in unique
        ):
            unique.append(sol)
    return unique


def vswr_circle_gamma(vswr: float, n: int = 256) -> Tuple[np.ndarray, np.ndarray]:
    if vswr < 1.0:
        vswr = 1.0
    mag = (vswr - 1.0) / (vswr + 1.0)
    t = np.linspace(0.0, 2.0 * np.pi, n)
    return mag * np.cos(t), mag * np.sin(t)


DEFAULT_R_CIRCLES: Tuple[float, ...] = (0.0, 0.2, 0.5, 1.0, 2.0, 5.0)
DEFAULT_X_ARCS: Tuple[float, ...] = (0.2, 0.5, 1.0, 2.0, 5.0)
