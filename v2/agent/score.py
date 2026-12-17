"""评分：按 profile 维度做集合内归一（本组最佳=100）。

硬规则：
- 3DMark 只允许同场景比较。没有公共场景时该维度不出分，并在 notes 写明原因；
- 缺项按剩余权重重算，不把缺失当 0 分；
- 输出 breakdown，前端能看到每一分是怎么来的。
"""
from __future__ import annotations

from agent.domains.base import DomainProfile
from agent.domains.electronics import SCENES, METRICS as METRIC_LABELS

SCENE_ORDER = ["steel_nomad", "speed_way", "time_spy", "port_royal",
               "wild_life", "solar_bay", "fire_strike", "steel_nomad_light"]


def _resolve_field(field: str, scene: str | None, metric: str = "overall") -> str:
    if field.endswith("*") and scene:
        if field.startswith("bench.3dmark."):
            return f"bench.3dmark.{scene}.{metric}"
        return field.replace("*", scene)
    return field


def _has_metric(facts: dict[str, float], scene: str, metric: str) -> bool:
    if f"bench.3dmark.{scene}.{metric}" in facts:
        return True
    # 旧数据没有 metric 后缀，按综合分处理
    return metric == "overall" and f"bench.3dmark.{scene}" in facts


def _norm_higher(value: float, best: float) -> float:
    return round(min(100.0, value / best * 100), 1) if best else 0.0


def _norm_lower(value: float, best: float) -> float:
    return round(min(100.0, best / value * 100), 1) if value else 0.0


def pick_scene(facts: dict[str, dict[str, float]], products: list[str],
               requested: str | None = None, metric: str | None = None
               ) -> tuple[str | None, str | None, list[str]]:
    """返回 (场景, 口径, notes)。metric=None 表示自动：综合分 → 图形分 → 处理器分。"""
    tried = [metric] if metric else ["overall", "graphics", "cpu"]
    for met in tried:
        scenes = {s for s in SCENE_ORDER
                  for p in products if _has_metric(facts.get(p, {}), s, met)}
        if not scenes:
            continue
        if requested:
            if all(_has_metric(facts.get(p, {}), requested, met) for p in products):
                note = [] if met == metric else [f"综合分缺失，自动改用{METRIC_LABELS[met]}"]
                return requested, met, note
            continue
        common = {s for s in scenes
                  if all(_has_metric(facts.get(p, {}), s, met) for p in products)}
        ordered = [s for s in SCENE_ORDER if s in common]
        if ordered:
            note = [] if met == metric else [f"综合分缺失，自动改用{METRIC_LABELS[met]}"]
            return ordered[0], met, note
    if requested:
        return None, None, [f"请求场景 {requested} 在所选口径下并非所有产品都有分，按不可比处理"]
    return None, None, ["没有公共 3DMark 场景（不同场景分数不可直接比较），GPU 性能维度不出分"]


def score_products(facts: dict[str, dict[str, float]], profile: DomainProfile,
                   kind: str, scene: str | None = None,
                   metric: str | None = None) -> dict:
    products = list(facts.keys())
    dimensions = profile.dimensions.get(kind, [])
    if kind == "gpu":
        scene_used, metric_used, notes = pick_scene(facts, products, scene, metric)
    else:
        scene_used, metric_used, notes = None, None, []

    out_dims: list[dict] = []
    for dim in dimensions:
        values: dict[str, float | None] = {}
        breakdown: dict[str, dict] = {}
        basis: dict[str, dict] = {}
        unit = "指数（本组最佳=100）"

        if dim.ratio:
            raw: dict[str, float] = {}
            num_field = _resolve_field(dim.ratio[0], scene_used, metric_used or "overall")
            den_field = dim.ratio[1]
            for pid in products:
                pfacts = facts.get(pid, {})
                num, den = pfacts.get(num_field), pfacts.get(den_field)
                if num and den:
                    raw[pid] = num / den
                    breakdown[pid] = {"ratio": {"numerator": num, "denominator": den,
                                                "value": round(num / den, 2)}}
                else:
                    values[pid] = None
                    basis[pid] = {"missing": [f"{num_field}/{den_field}"]}
            best = max(raw.values()) if raw else 0
            for pid, value in raw.items():
                values[pid] = round(value / best * 100, 1) if best else None
            unit = "相对比值（本组最高=100）"
        else:
            for pid in products:
                parts: list[tuple[str, float, float]] = []
                missing: list[str] = []
                for field, weight in dim.terms:
                    field = _resolve_field(field, scene_used, metric_used or "overall")
                    value = facts.get(pid, {}).get(field)
                    if value is None:
                        missing.append(field)
                        continue
                    spec = profile.spec_for(field)
                    direction = spec.direction if spec else "higher"
                    peers = [facts[p][field] for p in products if facts[p].get(field) is not None]
                    if not peers:
                        missing.append(field)
                        continue
                    if direction == "lower":
                        parts.append((field, _norm_lower(value, min(peers)), weight))
                    else:
                        parts.append((field, _norm_higher(value, max(peers)), weight))

                if not parts:
                    values[pid] = None
                    if missing:
                        basis[pid] = {"missing": missing}
                    continue
                total_w = sum(w for _, _, w in parts)
                values[pid] = round(sum(n * w for _, n, w in parts) / total_w, 1) if total_w else None
                breakdown[pid] = {f: {"norm": n, "weight": w} for f, n, w in parts}
                if missing:
                    basis[pid] = {"missing": missing, "renormalized": True}

        scored = {p: v for p, v in values.items() if v is not None}
        winner = max(scored, key=scored.get) if scored else None
        out_dims.append({
            "dimension": dim.name,
            "note": dim.note,
            "unit": unit,
            "values": values,
            "winner": winner,
            "breakdown": breakdown,
            "basis": basis,
        })

    return {"kind": kind, "scene": scene_used, "metric": metric_used,
            "metric_label": METRIC_LABELS.get(metric_used or "", ""),
            "scene_label": SCENES.get(scene_used or "", ""),
            "dimensions": out_dims, "notes": notes}
