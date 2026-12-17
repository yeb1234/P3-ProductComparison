"""事实融合：同一字段多源冲突时按"来源层级 > 置信度 > 一致票数"选值，
并把分歧显式记进 conflicts，而不是悄悄取平均。
"""
from __future__ import annotations

from agent.quality import conflict_severity, parse_dt
from agent.types import Conflict, Fact


def _same(a: float, b: float, tolerance: float = 0.05) -> bool:
    if a == 0 and b == 0:
        return True
    base = max(abs(a), abs(b), 1e-9)
    return abs(a - b) / base <= tolerance


def _recency(fact: Fact) -> float:
    dt = parse_dt(getattr(fact, "retrieved_at", None))
    return dt.timestamp() if dt else 0.0


def fuse(facts: list[Fact]) -> tuple[dict[str, float], dict[str, Fact], list[Conflict]]:
    """返回 (选定值, 选定事实, 冲突列表)。"""
    by_field: dict[str, list[Fact]] = {}
    for f in facts:
        if f.value_num is None:
            continue
        by_field.setdefault(f.field, []).append(f)

    chosen_values: dict[str, float] = {}
    chosen_facts: dict[str, Fact] = {}
    conflicts: list[Conflict] = []

    for field, items in by_field.items():
        distinct = sorted({round(i.value_num or 0, 2) for i in items})
        # 先看来源层级（官方 > 专业库 > 媒体），再看票数、置信度，最后看新鲜度；
        # 不用平均值，避免把"官方 120W"和"社区 65W"糊成 92.5W。
        def rank(value: float) -> tuple:
            group = [i for i in items if _same(i.value_num or 0, value)]
            return (min(i.tier for i in group), -len(group),
                    -max(i.confidence for i in group), -max(_recency(i) for i in group))

        winner_value = sorted(distinct, key=rank)[0]
        pool = [i for i in items if _same(i.value_num or 0, winner_value)]
        pool.sort(key=lambda i: (i.tier, -i.confidence, -_recency(i), -len(i.evidence_span)))
        winner = pool[0]
        chosen_values[field] = winner.value_num or 0
        chosen_facts[field] = winner

        if len(distinct) > 1:
            spread = (max(distinct) - min(distinct)) / max(max(distinct), 1e-9)
            if spread > 0.05:
                conflicts.append(Conflict(
                    product_id=winner.product_id, field=field,
                    chosen=winner.value_num,
                    candidates=[{"value": i.value_num, "tier": i.tier,
                                 "confidence": i.confidence,
                                 "source": i.source_url, "raw": i.value_raw}
                                for i in sorted(items, key=lambda x: (x.tier, -x.confidence))][:5],
                    severity=conflict_severity(spread),
                    spread_pct=round(spread, 4),
                ))
    return chosen_values, chosen_facts, conflicts
