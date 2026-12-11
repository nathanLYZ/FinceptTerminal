"""Smith chart and RF impedance-matching math helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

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


def element_immittance(kind: str, value: float, freq_hz: float) -> complex:
    """
    Return series impedance or shunt admittance contribution at freq_hz.

    kind: series_L / series_C / shunt_L / shunt_C
    value: Henry or Farad
    """
    w = 2.0 * np.pi * float(freq_hz)
    if w <= 0:
        raise ValueError("frequency must be positive")
    if kind == "series_L":
        return complex(0.0, w * value)
    if kind == "series_C":
        return complex(0.0, -1.0 / (w * value))
    if kind == "shunt_L":
        return complex(0.0, -1.0 / (w * value))  # admittance
    if kind == "shunt_C":
        return complex(0.0, w * value)  # admittance
    raise ValueError(f"unknown element kind: {kind}")


def zin_after_matching(
    z_load: ComplexLike,
    steps: Sequence[MatchStep],
    freq_hz: float,
) -> complex:
    """
    Input impedance looking into the matching network from the source.

    `steps` are in Smith-chart application order starting from the load
    (first step is nearest the load).
    """
    z = complex(z_load)
    for step in steps:
        if step.kind.startswith("series_"):
            z = z + element_immittance(step.kind, step.value, freq_hz)
        elif step.kind.startswith("shunt_"):
            y = y_from_z(z) + element_immittance(step.kind, step.value, freq_hz)
            z = 1.0 / y if abs(y) > 1e-18 else complex(1e12, 0.0)
        else:
            raise ValueError(f"unknown step kind: {step.kind}")
    return z


@dataclass(frozen=True)
class SweepResult:
    freq_hz: np.ndarray
    s11_db: np.ndarray
    vswr: np.ndarray
    gamma_mag: np.ndarray
    zin: np.ndarray
    f_center_hz: float
    bw_rl10_hz: Optional[float]
    bw_rl15_hz: Optional[float]
    bw_vswr2_hz: Optional[float]


def _contiguous_bandwidth(freq_hz: np.ndarray, mask: np.ndarray, f_center: float) -> Optional[float]:
    if mask.size == 0 or not np.any(mask):
        return None
    # Find run that contains center frequency if possible
    idx = np.where(mask)[0]
    # split into contiguous segments
    segments: List[Tuple[int, int]] = []
    start = idx[0]
    prev = idx[0]
    for i in idx[1:]:
        if i == prev + 1:
            prev = i
            continue
        segments.append((start, prev))
        start = i
        prev = i
    segments.append((start, prev))

    chosen = None
    for a, b in segments:
        if freq_hz[a] <= f_center <= freq_hz[b]:
            chosen = (a, b)
            break
    if chosen is None:
        # pick segment nearest center
        chosen = min(segments, key=lambda ab: abs(0.5 * (freq_hz[ab[0]] + freq_hz[ab[1]]) - f_center))
    a, b = chosen
    return float(freq_hz[b] - freq_hz[a])


def sweep_matching_network(
    z_load: ComplexLike,
    steps: Sequence[MatchStep],
    z0: float,
    f_center_hz: float,
    span_ratio: float = 0.5,
    n_points: int = 401,
) -> SweepResult:
    """
    Sweep S11 of a fixed L/C matching network around f_center.

    Assumes ZL is frequency-independent (educational / first-order estimate).
    span_ratio=0.5 means sweep ±50% around center.
    """
    if not steps:
        raise ValueError("no matching steps to sweep")
    if f_center_hz <= 0:
        raise ValueError("center frequency must be positive")
    f_min = f_center_hz * (1.0 - span_ratio)
    f_max = f_center_hz * (1.0 + span_ratio)
    f_min = max(f_min, f_center_hz * 0.05)
    freqs = np.linspace(f_min, f_max, n_points)
    zin = np.empty(n_points, dtype=complex)
    gamma_mag = np.empty(n_points)
    s11_db = np.empty(n_points)
    vswr = np.empty(n_points)
    for i, f in enumerate(freqs):
        z_in = zin_after_matching(z_load, steps, float(f))
        zin[i] = z_in
        m = metrics_from_z(z_in, z0)
        gamma_mag[i] = m.gamma_mag
        # S11_dB = 20log10(|Γ|) = -ReturnLoss_dB
        s11_db[i] = 20.0 * np.log10(max(m.gamma_mag, 1e-15))
        vswr[i] = m.vswr
    bw10 = _contiguous_bandwidth(freqs, s11_db <= -10.0, f_center_hz)
    bw15 = _contiguous_bandwidth(freqs, s11_db <= -15.0, f_center_hz)
    bw_v2 = _contiguous_bandwidth(freqs, vswr <= 2.0, f_center_hz)
    return SweepResult(
        freq_hz=freqs,
        s11_db=s11_db,
        vswr=vswr,
        gamma_mag=gamma_mag,
        zin=zin,
        f_center_hz=float(f_center_hz),
        bw_rl10_hz=bw10,
        bw_rl15_hz=bw15,
        bw_vswr2_hz=bw_v2,
    )


def format_bandwidth_summary(sweep: SweepResult) -> str:
    def mhz(x: Optional[float]) -> str:
        if x is None:
            return "—"
        return f"{x / 1e6:.3f} MHz"

    return (
        f"中心频率 {sweep.f_center_hz/1e6:.3f} MHz\n"
        f"S11≤−10 dB 带宽：{mhz(sweep.bw_rl10_hz)}\n"
        f"S11≤−15 dB 带宽：{mhz(sweep.bw_rl15_hz)}\n"
        f"VSWR≤2 带宽：{mhz(sweep.bw_vswr2_hz)}\n"
        "说明：默认假设 ZL 不随频率变化，适合课堂/初估；真实天线等负载需导入 Z(f)。"
    )


DEFAULT_R_CIRCLES: Tuple[float, ...] = (0.0, 0.2, 0.5, 1.0, 2.0, 5.0)
DEFAULT_X_ARCS: Tuple[float, ...] = (0.2, 0.5, 1.0, 2.0, 5.0)
