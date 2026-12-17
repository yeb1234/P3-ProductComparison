"""查询规划：按品类生成"找分"的检索式，并把预算压在权威站点上。

一个产品最多 3 条查询；优先打 Geekbench Browser / 3DMark / TechPowerUp，
避免一开始就掉进内容农场。
"""
from __future__ import annotations

from agent.types import ResolvedProduct

DOMAINS = ["geekbench.com", "benchmarks.ul.com", "techpowerup.com",
           "notebookcheck.net", "cpu-monkey.com", "tomshardware.com"]


def queries_for(product: ResolvedProduct, scenes: list[str]) -> list[str]:
    name = product.display_name
    if product.kind == "gpu":
        scene_hint = " ".join(scenes[:3]) if scenes else "Steel Nomad Time Spy"
        base = f"{name} desktop" if product.variant == "desktop" else name
        return [
            f"{base} 3DMark {scene_hint} score",
            f"{base} specifications TDP VRAM memory bandwidth",
        ]
    if product.kind == "soc":
        return [
            f"{name} Geekbench 6 single core multi core score",
            f"{name} Geekbench 6 跑分 单核 多核",
            f"{name} specifications process node",
        ]
    return [
        f"{name} Geekbench 6 single core multi core score",
        f"{name} specs cores threads TDP process node",
    ]


def queries_for_gaps(product: ResolvedProduct, fields: list[str],
                     scenes: list[str] | None = None, limit: int = 3) -> list[str]:
    """按缺口字段生成有限查询；只补缺，不重搜已有完整项。"""
    name = product.display_name
    scene_hint = " ".join((scenes or ["time_spy", "steel_nomad"])[:2])
    queries: list[str] = []
    if any(f.startswith("bench.gb6.") for f in fields):
        queries.append(f"{name} Geekbench 6 single core multi core score")
    if any(f.startswith("bench.3dmark.") for f in fields):
        queries.append(f"{name} 3DMark {scene_hint} score")
    if any(f.startswith("spec.") for f in fields):
        queries.append(f"{name} specifications cores threads TDP process node VRAM")
    if product.kind == "gpu" and not queries:
        queries.append(f"{name} 3DMark Time Spy score specifications")
    return queries[:max(1, limit)]



def include_domains(scene: bool) -> list[str]:
    return DOMAINS
