"""Session share / report export helpers for team use."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from smith_math import MatchStep, RfMetrics, format_lc, metrics_from_z


SESSION_VERSION = 1


@dataclass
class SessionData:
    title: str
    author: str
    notes: str
    z0: float
    freq_mhz: float
    load_r: float
    load_x: float
    show_admittance: bool
    show_vswr: bool
    steps: List[Dict[str, Any]]
    created_at: str

    @staticmethod
    def now_iso() -> str:
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def match_steps_to_json(steps: Sequence[MatchStep]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for step in steps:
        out.append(
            {
                "kind": step.kind,
                "value": step.value,
                "dx_or_db": step.dx_or_db,
                "zn_after_real": step.zn_after.real,
                "zn_after_imag": step.zn_after.imag,
                "description": step.description,
            }
        )
    return out


def match_steps_from_json(raw: Sequence[Dict[str, Any]]) -> List[MatchStep]:
    steps: List[MatchStep] = []
    for item in raw:
        steps.append(
            MatchStep(
                kind=str(item["kind"]),
                value=float(item["value"]),
                dx_or_db=float(item["dx_or_db"]),
                zn_after=complex(float(item["zn_after_real"]), float(item["zn_after_imag"])),
                description=str(item.get("description", "")),
            )
        )
    return steps


def build_session(
    *,
    title: str,
    author: str,
    notes: str,
    z0: float,
    freq_mhz: float,
    load_r: float,
    load_x: float,
    show_admittance: bool,
    show_vswr: bool,
    steps: Sequence[MatchStep],
) -> Dict[str, Any]:
    payload = SessionData(
        title=title.strip() or "未命名匹配方案",
        author=author.strip() or "anonymous",
        notes=notes.strip(),
        z0=float(z0),
        freq_mhz=float(freq_mhz),
        load_r=float(load_r),
        load_x=float(load_x),
        show_admittance=bool(show_admittance),
        show_vswr=bool(show_vswr),
        steps=match_steps_to_json(steps),
        created_at=SessionData.now_iso(),
    )
    return {"version": SESSION_VERSION, "app": "smith-chart-tool", **asdict(payload)}


def save_session(path: str | Path, session: Dict[str, Any]) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(session, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def load_session(path: str | Path) -> Dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("会话文件格式无效")
    if int(data.get("version", 0)) > SESSION_VERSION:
        raise ValueError(f"会话版本过新（{data.get('version')}），请升级工具后再打开")
    for key in ("z0", "freq_mhz", "load_r", "load_x", "steps"):
        if key not in data:
            raise ValueError(f"会话缺少字段：{key}")
    return data


def clipboard_summary(
    *,
    title: str,
    z0: float,
    freq_mhz: float,
    load_r: float,
    load_x: float,
    steps: Sequence[MatchStep],
    metrics: Optional[RfMetrics] = None,
) -> str:
    z_load = complex(load_r, load_x)
    m = metrics or metrics_from_z(z_load, z0)
    lines = [
        f"【{title or '史密斯匹配方案'}】",
        f"Z0={z0:g} Ω，f={freq_mhz:g} MHz",
        f"ZL={load_r:g}{load_x:+g}j Ω",
        f"|Γ|={m.gamma_mag:.4f}，VSWR={m.vswr:.3f}，RL={m.return_loss_db:.2f} dB",
    ]
    if steps:
        lines.append("匹配网络（从负载侧依次施加 / 圆图操作顺序）：")
        for i, step in enumerate(steps, start=1):
            lines.append(f"  {i}. {step.description}")
    else:
        lines.append("匹配网络：尚未添加元件")
    return "\n".join(lines)


def markdown_report(
    *,
    title: str,
    author: str,
    notes: str,
    z0: float,
    freq_mhz: float,
    load_r: float,
    load_x: float,
    steps: Sequence[MatchStep],
    metrics_load: RfMetrics,
    metrics_matched: Optional[RfMetrics] = None,
    sweep_summary: str = "",
    chart_image: str = "smith_chart.png",
    schematic_image: str = "schematic.png",
    sweep_image: str = "",
) -> str:
    lines = [
        f"# {title or '史密斯圆图匹配报告'}",
        "",
        f"- 作者：{author or '—'}",
        f"- 时间：{SessionData.now_iso()}",
        f"- Z0：`{z0:g} Ω`",
        f"- 设计频率：`{freq_mhz:g} MHz`",
        f"- 负载：`{load_r:g}{load_x:+g}j Ω`",
        "",
        "## 负载指标",
        "",
        f"| 量 | 值 |",
        f"|---|---|",
        f"| Γ | {metrics_load.gamma.real:.4f}{metrics_load.gamma.imag:+.4f}j |",
        f"| \\|Γ\\| | {metrics_load.gamma_mag:.4f} |",
        f"| VSWR | {metrics_load.vswr:.3f} |",
        f"| 回波损耗 | {metrics_load.return_loss_db:.2f} dB |",
        "",
    ]
    if metrics_matched is not None:
        lines.extend(
            [
                "## 匹配后（设计频点）",
                "",
                f"| 量 | 值 |",
                f"|---|---|",
                f"| Zin | {metrics_matched.z.real:.3f}{metrics_matched.z.imag:+.3f}j Ω |",
                f"| \\|Γ\\| | {metrics_matched.gamma_mag:.4f} |",
                f"| VSWR | {metrics_matched.vswr:.3f} |",
                f"| 回波损耗 | {metrics_matched.return_loss_db:.2f} dB |",
                "",
            ]
        )
    lines.extend(["## 匹配网络", ""])
    if steps:
        for i, step in enumerate(steps, start=1):
            placement, kind = step.kind.split("_", 1)
            where = "串联" if placement == "series" else "并联"
            lines.append(f"{i}. {where} {kind} = `{format_lc(kind, step.value)}`（{step.description}）")
    else:
        lines.append("_无匹配元件_")
    lines.extend(["", "## 备注", "", notes or "_无_", "", "## 附图", "", f"![Smith Chart]({chart_image})", "", f"![Schematic]({schematic_image})", ""])
    if sweep_image:
        lines.extend([f"![S11 Sweep]({sweep_image})", ""])
    if sweep_summary:
        lines.extend(["## 带宽摘要", "", sweep_summary, ""])
    lines.extend(
        [
            "---",
            "",
            "_由 smith-chart-tool 生成，可把本目录连同 `.smith.json` 一并发给同事复现。_",
            "",
        ]
    )
    return "\n".join(lines)
