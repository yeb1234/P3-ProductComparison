"""电子产品 profile：CPU / GPU / 手机 SoC，主线是 Geekbench 6 + 3DMark 同场景。"""
from __future__ import annotations

from agent.domains.base import Dimension, DomainProfile, FieldSpec

SCENES = {
    "steel_nomad": "Steel Nomad",
    "steel_nomad_light": "Steel Nomad Light",
    "speed_way": "Speed Way",
    "time_spy": "Time Spy",
    "port_royal": "Port Royal",
    "wild_life": "Wild Life",
    "solar_bay": "Solar Bay",
    "fire_strike": "Fire Strike",
}

# 3DMark 一个场景下有三类分，能差 10% 以上，不能混着比。
METRICS = {"overall": "综合分", "graphics": "图形分", "cpu": "处理器分"}

FIELDS = {
    "bench.gb6.single": FieldSpec("bench.gb6.single", "Geekbench 6 单核", "分", 300, 6000),
    "bench.gb6.multi": FieldSpec("bench.gb6.multi", "Geekbench 6 多核", "分", 800, 40000),
    "bench.antutu.v11": FieldSpec("bench.antutu.v11", "安兔兔 v11", "分", 100000, 5000000),
    "bench.antutu.v10": FieldSpec("bench.antutu.v10", "安兔兔 v10", "分", 50000, 4000000),
    "spec.cores": FieldSpec("spec.cores", "核心数", "核", 1, 128),
    "spec.threads": FieldSpec("spec.threads", "线程数", "线程", 2, 256),
    "spec.tdp_w": FieldSpec("spec.tdp_w", "功耗", "W", 3, 700, direction="lower"),
    "spec.node_nm": FieldSpec("spec.node_nm", "制程", "nm", 2, 28, direction="lower"),
    "spec.vram_gb": FieldSpec("spec.vram_gb", "显存", "GB", 2, 48),
}

DIMENSIONS = {
    "cpu": [
        Dimension("性能", (("bench.gb6.single", 0.4), ("bench.gb6.multi", 0.6)),
                  note="GB6 单核 40% + 多核 60%"),
        Dimension("能效", (("spec.node_nm", 0.5), ("spec.tdp_w", 0.5)),
                  note="制程越小、功耗越低越好；缺项按剩余权重重算"),
        Dimension("每瓦性能", ratio=("bench.gb6.multi", "spec.tdp_w"),
                  note="多核分 / 功耗"),
    ],
    "soc": [
        Dimension("性能", (("bench.gb6.single", 0.45), ("bench.gb6.multi", 0.55)),
                  note="GB6 单核 45% + 多核 55%"),
        Dimension("能效", (("spec.node_nm", 0.6), ("spec.tdp_w", 0.4))),
        Dimension("每瓦性能", ratio=("bench.gb6.multi", "spec.tdp_w")),
    ],
    "gpu": [
        Dimension("性能", (("bench.3dmark.*", 1.0),),
                  note="3DMark 同场景、同口径（综合/图形/处理器分由调用方选）；无公共场景则不做横向比"),
        Dimension("每瓦性能", ratio=("bench.3dmark.*", "spec.tdp_w")),
    ],
    # CPU 与手机 SoC 跨平台时只允许 Geekbench 6：同一 workload，官方声明可跨平台。
    # 3DMark、安兔兔的分数在 PC / 移动间不是同一基准，不参与。
    "cross": [
        Dimension("性能（跨平台·GB6）", (("bench.gb6.single", 0.5), ("bench.gb6.multi", 0.5)),
                  note="仅 Geekbench 6 单核/多核；跨平台结果仅供参考"),
    ],
}

PROFILE = DomainProfile(
    key="electronics",
    label="数码产品（CPU / GPU / 手机 SoC）",
    kinds={"cpu": "桌面 / 移动 CPU", "gpu": "独立显卡", "soc": "手机 SoC"},
    fields=FIELDS,
    dimensions=DIMENSIONS,
    wildcards={"bench.3dmark.": FieldSpec("bench.3dmark.*", "3DMark", "分", 300, 60000)},
    scene_param="bench.3dmark.",
)
