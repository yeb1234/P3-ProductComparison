"""搜索 + 事实补足 LangGraph。

链路：resolve（产品归一化）→ gaps（找缺失字段）→ search_fill（DeepSeek 内置搜索）
→ merge（校验、去重、覆盖率）。Agent 不碰 PG；已有事实由 backend 传入。
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
from datetime import datetime, timezone
from typing import TypedDict
from urllib.parse import urlparse

from langgraph.graph import END, START, StateGraph

from agent.domains import profile_for_kind
from agent.extract.rules import extract, tier_of
from agent.planner import queries_for_gaps
from agent.providers.deepseek_web import DeepSeekWebProvider
from agent.resolve import resolve
from agent.types import Fact, ResolvedProduct

logger = logging.getLogger(__name__)

CORE_FIELDS = {
    "cpu": ["bench.gb6.single", "bench.gb6.multi"],
    "soc": ["bench.gb6.single", "bench.gb6.multi"],
    "gpu": [],
}

GPU_SCENE_FIELDS = {
    "time_spy": ["bench.3dmark.time_spy.overall", "bench.3dmark.time_spy.graphics",
                 "bench.3dmark.time_spy.cpu"],
    "steel_nomad": ["bench.3dmark.steel_nomad.overall"],
}

AUTHORITATIVE_HOSTS = {
    "bench.gb6": {"browser.geekbench.com", "geekbench.com", "www.geekbench.com"},
    "bench.3dmark": {"www.3dmark.com", "3dmark.com", "benchmarks.ul.com"},
    "spec": {"www.intel.com", "www.amd.com", "www.nvidia.com", "www.apple.com",
             "www.qualcomm.com", "www.techpowerup.com", "www.notebookcheck.net"},
}


class FactFillState(TypedDict, total=False):
    names: list[str]
    kind: str | None
    scenes: list[str]
    products: list[ResolvedProduct]
    resolved_kind: str
    existing: dict[str, list[Fact]]
    missing: dict[str, list[str]]
    fields_by_product: dict[str, list[str]]
    found: dict[str, list[Fact]]
    sources: dict[str, list]
    queries: dict[str, list[str]]
    errors: dict[str, str]
    coverage: dict[str, float]
    missing_after: dict[str, list[str]]
    search_calls: int
    trace: dict


def _field_set(product: ResolvedProduct, scenes: list[str] | None = None) -> list[str]:
    if product.kind == "gpu":
        fields = ["spec.vram_gb", "spec.tdp_w", "spec.node_nm"]
        chosen = scenes or list(GPU_SCENE_FIELDS)
        for scene in chosen:
            fields.extend(GPU_SCENE_FIELDS.get(scene, []))
    elif product.kind == "soc":
        fields = ["bench.gb6.single", "bench.gb6.multi", "bench.antutu.v11",
                  "bench.antutu.v10", "spec.cores", "spec.threads",
                  "spec.tdp_w", "spec.node_nm"]
    else:
        fields = ["bench.gb6.single", "bench.gb6.multi", "spec.cores",
                  "spec.threads", "spec.tdp_w", "spec.node_nm"]
    return list(dict.fromkeys(fields))


def _values(facts: list[Fact]) -> dict[str, float]:
    return {f.field: f.value_num for f in facts if f.value_num is not None}


def _to_float(raw) -> float | None:
    match = re.search(r"-?\d+(?:\.\d+)?", str(raw or ""))
    try:
        return float(match.group()) if match else None
    except ValueError:
        return None


def _host(url: str) -> str:
    try:
        return urlparse(url).netloc.lower()
    except ValueError:
        return ""


def _trusted_source(field: str, url: str, source_hosts: set[str]) -> bool:
    host = _host(url)
    if not host:
        return False
    if host in source_hosts:
        return True
    for prefix, hosts in AUTHORITATIVE_HOSTS.items():
        if field.startswith(prefix):
            return host in hosts
    return False


def _valid_model_facts(rows: list[dict], product: ResolvedProduct,
                       allowed: list[str], source_urls: set[str]) -> list[Fact]:
    profile = profile_for_kind(product.kind)
    out: list[Fact] = []
    allowed_set = set(allowed)
    source_hosts = {_host(u) for u in source_urls if _host(u)}
    for row in rows:
        field = str(row.get("field") or "")
        if field not in allowed_set:
            continue
        spec = profile.spec_for(field)
        if not spec:
            continue
        value = _to_float(row.get("value"))
        if value is None:
            continue
        if (spec.lo is not None and value < spec.lo) or (spec.hi is not None and value > spec.hi):
            continue
        url = str(row.get("source_url") or "")
        # 模型必须给出可信来源：本次搜索返回过的站点，或该字段允许的官方站点。
        if not _trusted_source(field, url, source_hosts):
            continue
        tier = tier_of(url)
        out.append(Fact(
            product_id=product.id, field=field, value_num=value,
            value_raw=str(row.get("value")), unit=spec.unit, method="llm",
            confidence=0.84 if tier <= 2 else 0.72, tier=tier,
            source_url=url, evidence_span=str(row.get("evidence") or "")[:240],
            extractor="deepseek.web_search",
            retrieved_at=datetime.now(timezone.utc),
        ))
    return out


def _merge_facts(existing: list[Fact], found: list[Fact]) -> list[Fact]:
    """已有值优先；同字段的新结果只补空，避免一次搜索把已确认分数洗掉。"""
    merged = {f.field: f for f in existing if f.value_num is not None}
    for fact in found:
        if fact.value_num is None:
            continue
        if fact.field not in merged:
            merged[fact.field] = fact
    return list(merged.values())


def build_fact_fill_graph(provider: DeepSeekWebProvider):
    async def resolve_node(state: FactFillState) -> dict:
        names = state.get("names") or []
        kind = state.get("kind")
        if not names:
            raise ValueError("至少给一个产品名")
        products = [resolve(name, kind=kind) for name in names]
        kinds = {p.kind for p in products}
        if len(kinds) > 1 and "gpu" in kinds:
            raise ValueError("显卡不能与 CPU / SoC 放在同一批事实补足")
        return {"products": products,
                "resolved_kind": "cross" if len(kinds) > 1 else kinds.pop()}

    async def gap_node(state: FactFillState) -> dict:
        existing = state.get("existing") or {}
        missing: dict[str, list[str]] = {}
        fields_by_product: dict[str, list[str]] = {}
        for product in state.get("products") or []:
            fields = _field_set(product, state.get("scenes"))
            fields_by_product[product.id] = fields
            have = set(_values(existing.get(product.id, [])))
            missing[product.id] = [f for f in fields if f not in have]
        return {"missing": missing, "fields_by_product": fields_by_product,
                "existing": existing}

    async def search_fill_node(state: FactFillState) -> dict:
        products = state.get("products") or []
        missing = state.get("missing") or {}
        existing = state.get("existing") or {}
        scenes = state.get("scenes") or ["time_spy", "steel_nomad"]
        found: dict[str, list[Fact]] = {p.id: [] for p in products}
        sources: dict[str, list] = {p.id: [] for p in products}
        queries: dict[str, list[str]] = {p.id: [] for p in products}
        errors: dict[str, str] = {}
        search_calls = [0]
        sem = asyncio.Semaphore(3)

        async def fill(product: ResolvedProduct) -> None:
            gaps = missing.get(product.id, [])
            if not gaps:
                return
            async with sem:
                try:
                    search_calls[0] += 1
                    rows, outcome = await provider.extract_facts(
                        product.display_name, gaps[:12],
                        existing=_values(existing.get(product.id, [])),
                        kind=product.kind,
                        variant=product.variant,
                        scene_hint=" / ".join(scenes[:2]),
                    )
                    valid = _valid_model_facts(
                        rows, product, gaps,
                        {s.url for s in outcome.sources if s.url},
                    ) if outcome.searched else []
                    found[product.id].extend(valid)
                    sources[product.id].extend(outcome.sources)
                    queries[product.id].extend(outcome.queries)

                    # 模型没给出可用事实时，退回「搜索 + 规则抽取」，同一 provider。
                    need_fallback = not valid or (
                        product.kind in ("cpu", "soc")
                        and not all(f in _values(found[product.id]) for f in CORE_FIELDS[product.kind])
                    )
                    if need_fallback:
                        plan = queries_for_gaps(product, gaps, scenes, limit=2)
                        for query in plan:
                            search_calls[0] += 1
                            result = await provider.search(query, max_results=5)
                            sources[product.id].extend(result)
                            queries[product.id].append(query)
                        profile = profile_for_kind(product.kind)
                        rule_facts = extract(
                            sources[product.id], product.id, profile,
                            queries[product.id], model_name=product.display_name,
                            variant=product.variant,
                        )
                        found[product.id].extend(rule_facts)
                except Exception as exc:  # noqa: BLE001
                    logger.exception("[fact_fill] %s failed", product.id)
                    errors[product.id] = f"{type(exc).__name__}: {str(exc)[:160]}"

        await asyncio.gather(*(fill(p) for p in products))
        return {"found": found, "sources": sources, "queries": queries, "errors": errors,
                "search_calls": search_calls[0]}

    async def merge_node(state: FactFillState) -> dict:
        existing = state.get("existing") or {}
        found = state.get("found") or {}
        coverage: dict[str, float] = {}
        missing_after: dict[str, list[str]] = {}
        merged: dict[str, list[Fact]] = {}
        for product in state.get("products") or []:
            fields = state.get("fields_by_product", {}).get(product.id) or _field_set(product)
            all_facts = _merge_facts(existing.get(product.id, []), found.get(product.id, []))
            merged[product.id] = all_facts
            have = set(_values(all_facts))
            coverage[product.id] = round(len(have & set(fields)) / max(len(fields), 1), 3)
            missing_after[product.id] = [f for f in fields if f not in have]
        return {"found": merged, "coverage": coverage,
                "missing_after": missing_after,
                "trace": {
                    "graph": "fact_fill",
                    "checkpoint": "in_memory",
                    "search_calls": int(state.get("search_calls") or 0),
                    "at": datetime.now(timezone.utc).isoformat(),
                }}

    builder = StateGraph(FactFillState)
    builder.add_node("resolve", resolve_node)
    builder.add_node("gaps", gap_node)
    builder.add_node("search_fill", search_fill_node)
    builder.add_node("merge", merge_node)
    builder.add_edge(START, "resolve")
    builder.add_edge("resolve", "gaps")
    builder.add_edge("gaps", "search_fill")
    builder.add_edge("search_fill", "merge")
    builder.add_edge("merge", END)
    return builder.compile()


async def run_fact_fill(names: list[str], *, kind: str | None = None,
                        existing: dict[str, list[Fact]] | None = None,
                        provider: DeepSeekWebProvider,
                        scenes: list[str] | None = None) -> dict:
    """执行一次事实补足图，返回 products / found / coverage / missing_after / errors。"""
    graph = build_fact_fill_graph(provider)
    started = time.perf_counter()
    result = await graph.ainvoke({
        "names": names, "kind": kind, "existing": existing or {},
        "scenes": scenes or ["time_spy", "steel_nomad"],
    })
    trace = dict(result.get("trace") or {})
    trace["latency_ms"] = round((time.perf_counter() - started) * 1000, 1)
    result["trace"] = trace
    return result
