"""Guided lessons explaining Smith Chart and impedance matching."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class LessonDemo:
    """Optional demo state applied when the learner clicks「演示本课」."""

    r_ohm: float
    x_ohm: float
    z0: float = 50.0
    freq_mhz: float = 100.0
    show_admittance: bool = False
    show_vswr: bool = True
    auto_match: bool = False
    apply_series_dx: Optional[float] = None
    apply_shunt_db: Optional[float] = None
    schematic_note: str = ""


@dataclass
class Lesson:
    id: str
    title: str
    summary: str
    body: str
    demo: Optional[LessonDemo] = None
    quiz: List[tuple[str, str]] = field(default_factory=list)  # (question, answer)


LESSONS: List[Lesson] = [
    Lesson(
        id="why_match",
        title="第 1 课 · 为什么要阻抗匹配？",
        summary="最大功率传输、减小反射与驻波。",
        body="""【目标】
射频源（功放、信号源）通常设计在某个特性阻抗 Z0（常见 50Ω）。若负载 ZL ≠ Z0，一部分能量被反射回来。

【关键量】
• 反射系数 Γ = (ZL − Z0) / (ZL + Z0)
• |Γ| = 0 → 无反射，完全匹配
• 电压驻波比 VSWR = (1+|Γ|) / (1−|Γ|)
• 回波损耗 RL = −20·log10(|Γ|)（越大越好）

【直观理解】
失配时：
1. 传到负载的净功率变少（失配损耗）
2. 传输线上形成驻波，可能损坏功放或造成频响畸变
3. 天线/滤波器等系统性能变差

【本工具怎么用】
左侧改 R、X，观察 |Γ|、VSWR、回波损耗如何变化。已匹配示例是 50+j0。
""",
        demo=LessonDemo(r_ohm=25, x_ohm=40, schematic_note="失配负载：能量会部分反射回源端。"),
        quiz=[
            ("完全匹配时 Γ 等于多少？", "0（圆心）"),
            ("VSWR 最小值是多少？", "1"),
        ],
    ),
    Lesson(
        id="smith_map",
        title="第 2 课 · 史密斯圆图是什么？",
        summary="把阻抗平面映射到单位圆内的 Γ 平面。",
        body="""【核心思想】
史密斯圆图 = 反射系数 Γ 的极坐标图，同时标注了对应的归一化阻抗 z = Z/Z0。

【坐标】
• 横轴实部 Γr，纵轴虚部 Γi
• 圆内每一点 ↔ 一个无源阻抗（Re(Z)≥0）
• 圆心：Γ=0，z=1+j0（匹配点）
• 最左：短路 z=0；最右：开路 z→∞
• 上半平面：感性（+jX）；下半平面：容性（−jX）

【两组曲线】
• 等电阻圆（r 圆）：r = Re(z) 固定
• 等电抗弧（x 弧）：x = Im(z) 固定
打开「导纳族」还可看到等电导圆 g、等电纳弧 b。

【公式】
z = (1+Γ)/(1−Γ)，  Γ = (z−1)/(z+1)

【练习】
点击圆图任意位置，看左侧 R/X 与 Γ 的对应关系。
""",
        demo=LessonDemo(r_ohm=50, x_ohm=0, show_vswr=False, schematic_note="匹配点：源直接接 Z0 负载。"),
        quiz=[
            ("上半平面对应什么电抗？", "感性（+jX）"),
            ("短路在圆图的哪一侧？", "最左侧"),
        ],
    ),
    Lesson(
        id="series_move",
        title="第 3 课 · 串联 L/C：沿等电阻圆移动",
        summary="串联只改变电抗 X，电阻 R 不变。",
        body="""【电路】
源 —— 串联 L 或 C —— 负载

【阻抗变化】
串联后：Z' = ZL + jX_series
归一化：z' = r + j(x + Δx)
所以实部 r 不变 → 轨迹必须落在同一个等电阻圆上。

【方向口诀】
• 串联电感（+jX）：在 r 圆上向“更感性”方向走（通常逆时针感）
• 串联电容（−jX）：向“更容性”方向走

【为什么重要】
匹配时经常先用串联元件，把工作点挪到某个“方便的”圆上（例如 g=1 圆），再交给并联元件收尾。

【演示】
本课演示会从 25+j40 出发，串联一段 −jX（电容效果），观察绿色轨迹贴着 r 圆滑动。
""",
        demo=LessonDemo(
            r_ohm=25,
            x_ohm=40,
            apply_series_dx=-0.5,
            schematic_note="串联元件：轨迹沿等 r 圆。",
        ),
        quiz=[
            ("串联元件改变哪个量？", "电抗 X（电阻 R 不变）"),
            ("串联轨迹沿着什么曲线？", "等电阻圆（r 圆）"),
        ],
    ),
    Lesson(
        id="shunt_move",
        title="第 4 课 · 并联 L/C：沿等电导圆移动",
        summary="并联只改变电纳 B，电导 G 不变。",
        body="""【电路】
源 ——（到负载的线上并联 L 或 C）—— 负载

【导纳视角】
并联后：Y' = YL + jB_shunt
归一化：y' = g + j(b + Δb)
所以电导 g 不变 → 轨迹落在同一个等电导圆上。

【与串联的对比】
• 串联看阻抗 z，走 r 圆
• 并联看导纳 y，走 g 圆
史密斯图同时画了这两组圆，所以一张图就能做两种运算。

【方向口诀】
• 并联电容：+jB（容性电纳）
• 并联电感：−jB（感性电纳）

【演示】
先放一个低阻负载，再并联一段电纳，打开导纳族便于观察 g 圆。
""",
        demo=LessonDemo(
            r_ohm=10,
            x_ohm=0,
            show_admittance=True,
            apply_shunt_db=0.6,
            schematic_note="并联元件：轨迹沿等 g 圆。",
        ),
        quiz=[
            ("并联元件沿着什么曲线移动？", "等电导圆（g 圆）"),
            ("分析并联网络时更方便用什么？", "导纳 Y = 1/Z"),
        ],
    ),
    Lesson(
        id="l_section",
        title="第 5 课 · L 节匹配：两步走到圆心",
        summary="用两个集总元件完成单频匹配。",
        body="""【L 节是什么】
最简单的匹配网络之一：一个串联元件 + 一个并联元件，形状像字母 L。

【两种拓扑】
1) 串联 → 并联
   先沿 r 圆走到 g=1 圆，再沿 g=1 圆走进圆心。
2) 并联 → 串联
   先沿 g 圆走到 r=1 圆，再沿 r=1 圆走进圆心。

【解题步骤（教科书流程）】
1. 归一化 zL = ZL/Z0
2. 判断点落在哪一区，选择可行拓扑
3. 计算所需 Δx、Δb
4. 用工作频率把归一化电抗/电纳换成真实 L、C
5. 在史密斯图上校验终点是否接近圆心

【注意】
• L 节是窄带（单频）匹配
• 有的负载需要先预处理，或改用 π / T 网络
• 元件 Q、寄生参数在实际电路中不可忽略

【演示】
一键自动 L 节：圆图显示绿色路径，电路图页显示对应 L/C 原理图。
""",
        demo=LessonDemo(
            r_ohm=25,
            x_ohm=40,
            auto_match=True,
            schematic_note="L 节：两步匹配到 Z0。",
        ),
        quiz=[
            ("L 节通常需要几个集总元件？", "两个（一串一并）"),
            ("匹配成功时工作点应靠近哪里？", "史密斯图圆心（Γ=0）"),
        ],
    ),
    Lesson(
        id="practice",
        title="第 6 课 · 动手练习路线",
        summary="按步骤自己走完一次匹配。",
        body="""【推荐练习】
1. 加载示例「25+j40」
2. 先不要看自动答案，尝试用串联 ±jX、并联 ±jB 把红点挪向圆心
3. 打开「导纳族」辅助判断是否靠近 g=1
4. 最后点「自动 L 节匹配」对照标准路径与电路图
5. 换「100−j30」「10+j0」再练一次，比较拓扑差异

【观察清单】
□ 串联时 r 是否基本不变
□ 并联时轨迹是否贴着某条 g 圆
□ 电路图中元件顺序是否与操作顺序一致
□ 匹配后 VSWR 是否接近 1，回波损耗是否很大

【进阶思考】
若频率改变，同一组 L/C 还匹配吗？为什么说 L 节是窄带方案？
""",
        demo=LessonDemo(r_ohm=25, x_ohm=40, schematic_note="自己动手：先手动，再对照自动方案。"),
        quiz=[
            ("频率变化后原 L/C 还保证匹配吗？", "一般不保证（窄带）"),
            ("电路图页可以用来核对什么？", "元件类型、串并联顺序与数值"),
        ],
    ),
]


def lesson_by_id(lesson_id: str) -> Optional[Lesson]:
    for lesson in LESSONS:
        if lesson.id == lesson_id:
            return lesson
    return None
