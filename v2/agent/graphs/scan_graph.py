"""扫描全流程 LangGraph：resolve → cache → fact_fill → scan → persist。

原先散落在 scan_service.scan 里的顺序调用全部收敛成一张可观测的图：
  resolve（实体归一 / 品类对齐 / 生成缓存键）
    → cache（Redis L2 + PG comparisons 命中检查）
      ├─ hit → END（直接返回缓存）
      └─ miss → fact_fill（事实补足子图）→ scan（打分 / 裁决流水线）
              → persist（写 PG / 向量 / Redis 缓存 / 最近运行）→ END

Graph 本身不碰数据库连接：缓存、已有事实、持久化都通过调用方注入的回调完成，
这样单测里可以完全不连 PG / Redis 跑通整张图。
"""
from __future__ import annotations

import logging
import time
from typing import Any, Awaitable, Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from agent.graphs.fact_fill import run_fact_fill
from agent.pipeline import collect_evidence, run_scan
from agent.resolve import resolve
from agent.types import Fact, ResolvedProduct

logger = logging.getLogger(__name__)


class ScanGraphState(TypedDict, total=False):
    names: list[str]
    kind: str | None
    scene: str | None
    metric: str | None
    refresh: bool
    products: list[ResolvedProduct]
    ids: list[str]
    resolved_kind: str
    cache_key: str
    cached: dict | None
    existing: dict[str, list[Fact]]
    graph_result: dict
    result: dict
    stage_ms: dict[str, float]


def _mark(state: ScanGraphState, name: str, started: float) -> dict[str, float]:
    ms = dict(state.get("stage_ms") or {})
    ms[name] = round((time.perf_counter() - started) * 1000, 1)
    return ms


def resolve_scan_targets(
    names: list[str], kind: str | None = None, *, max_products: int = 8,
) -> tuple[list[ResolvedProduct], list[str], str]:
    """解析并校验一次扫描的目标产品；图节点和缓存快速路径共用同一套规则。"""
    if len(names) < 2:
        raise ValueError("至少两个产品才能对比")
    if len(names) > max_products:
        raise ValueError(f"一次最多对比 {max_products} 个产品")
    products = [resolve(name, kind=kind) for name in names]
    kinds = {p.kind for p in products}
    if len(kinds) > 1 and "gpu" in kinds:
        raise ValueError("不能跨品类对比：" + "、".join(sorted(kinds))
                         + "；CPU / SoC 之间可跨平台比 Geekbench 6，显卡只能与显卡比")
    resolved_kind = "cross" if len(kinds) > 1 else kinds.pop()
    ids = [p.id for p in products]
    return products, ids, resolved_kind


def build_scan_graph(
    *,
    provider,
    llm,
    settings,
    make_cache_key: Callable[[str, list[str], str | None, str | None], str],
    cache_lookup: Callable[[str], Awaitable[dict | None]] | None = None,
    existing_loader: Callable[[list[str]], Awaitable[dict[str, list[Fact]]]] | None = None,
    persist: Callable[[dict], Awaitable[None]] | None = None,
):
    """构建扫描图。provider / llm / settings 由调用方传入，图内不读全局配置。"""

    async def resolve_node(state: ScanGraphState) -> dict:
        started = time.perf_counter()
        names = state.get("names") or []
        products, ids, resolved_kind = resolve_scan_targets(
            names, state.get("kind"), max_products=settings.SEARCH_MAX_PRODUCTS,
        )
        key = make_cache_key(resolved_kind, ids, state.get("scene"), state.get("metric"))
        return {
            "products": products,
            "ids": ids,
            "resolved_kind": resolved_kind,
            "cache_key": key,
            "stage_ms": _mark(state, "resolve", started),
        }

    async def cache_node(state: ScanGraphState) -> dict:
        started = time.perf_counter()
        cached = None
        if not state.get("refresh") and cache_lookup is not None:
            cached = await cache_lookup(state["cache_key"])
        return {"cached": cached, "stage_ms": _mark(state, "cache", started)}

    def route_after_cache(state: ScanGraphState) -> str:
        return "hit" if state.get("cached") else "miss"

    async def fact_fill_node(state: ScanGraphState) -> dict:
        started = time.perf_counter()
        names = state["names"]
        resolved_kind = state["resolved_kind"]
        refresh = bool(state.get("refresh"))
        existing: dict[str, list[Fact]] = {}
        if existing_loader is not None:
            try:
                existing = await existing_loader(state["ids"]) or {}
            except Exception as exc:  # noqa: BLE001
                logger.exception("[scan_graph] existing facts loader failed")
                existing = {}
        graph_result: dict = {}
        try:
            graph_result = await run_fact_fill(
                names, kind=resolved_kind,
                existing={} if refresh else existing,
                provider=provider,
                scenes=[state["scene"]] if state.get("scene") else ["time_spy", "steel_nomad"],
            )
            merged_existing = graph_result.get("found") or existing
        except Exception as exc:  # noqa: BLE001
            logger.exception("[scan_graph] fact fill graph failed, fallback to scan pipeline")
            graph_result = {"errors": {"_graph": f"{type(exc).__name__}: {str(exc)[:160]}"}}
            merged_existing = existing
        return {
            "existing": merged_existing,
            "graph_result": graph_result,
            "stage_ms": _mark(state, "fact_fill", started),
        }

    async def scan_node(state: ScanGraphState) -> dict:
        started = time.perf_counter()
        result = await run_scan(
            state["names"], kind=state["resolved_kind"], scene=state.get("scene"),
            metric=state.get("metric"), existing=state.get("existing") or {},
            refresh=False, provider=provider, llm=llm, settings=settings,
            max_products=settings.SEARCH_MAX_PRODUCTS,
        )
        graph_result = state.get("graph_result") or {}
        ff_trace = graph_result.get("trace") or {}
        result["trace"]["fact_fill"] = {
            "coverage": graph_result.get("coverage", {}),
            "missing_after": graph_result.get("missing_after", {}),
            "errors": graph_result.get("errors", {}),
            "search_calls": ff_trace.get("search_calls", 0),
            "latency_ms": ff_trace.get("latency_ms", 0),
        }
        result["trace"]["graph"] = "scan_graph"
        result["trace"]["graph_nodes"] = ["resolve", "cache", "fact_fill", "scan", "persist"]
        result["trace"]["llm_model"] = settings.LLM_MODEL if (llm and llm.available) else None
        result["trace"]["search_calls"] = int(result["trace"].get("search_calls") or 0) + int(
            ff_trace.get("search_calls") or 0)
        result["cache_key"] = state["cache_key"]

        # fact_fill 子图检索到的原文同样要落 evidence 表，否则只有事实没有出处快照
        extra = collect_evidence(graph_result.get("sources") or {})
        if extra:
            evidence = result.setdefault("evidence", [])
            seen = {row.get("content_hash") for row in evidence}
            for row in extra:
                if row.get("content_hash") and row["content_hash"] not in seen:
                    evidence.append(row)
                    seen.add(row["content_hash"])
        return {"result": result, "stage_ms": _mark(state, "scan", started)}

    async def persist_node(state: ScanGraphState) -> dict:
        started = time.perf_counter()
        if persist is not None and state.get("result"):
            await persist(state["result"])
        return {"stage_ms": _mark(state, "persist", started)}

    builder = StateGraph(ScanGraphState)
    builder.add_node("resolve", resolve_node)
    builder.add_node("cache", cache_node)
    builder.add_node("fact_fill", fact_fill_node)
    builder.add_node("scan", scan_node)
    builder.add_node("persist", persist_node)
    builder.add_edge(START, "resolve")
    builder.add_edge("resolve", "cache")
    builder.add_conditional_edges("cache", route_after_cache, {"hit": END, "miss": "fact_fill"})
    builder.add_edge("fact_fill", "scan")
    builder.add_edge("scan", "persist")
    builder.add_edge("persist", END)
    return builder.compile()


async def run_scan_graph(
    names: list[str],
    *,
    kind: str | None = None,
    scene: str | None = None,
    metric: str | None = None,
    refresh: bool = False,
    provider=None,
    llm=None,
    settings=None,
    make_cache_key: Callable[[str, list[str], str | None, str | None], str],
    cache_lookup: Callable[[str], Awaitable[dict | None]] | None = None,
    existing_loader: Callable[[list[str]], Awaitable[dict[str, list[Fact]]]] | None = None,
    persist: Callable[[dict], Awaitable[None]] | None = None,
) -> dict[str, Any]:
    """执行完整扫描图，返回最终 state（命中缓存时在 state['cached']，否则在 state['result']）。"""
    if settings is None:
        from app.config import settings as _settings
        settings = _settings()
    graph = build_scan_graph(
        provider=provider, llm=llm, settings=settings,
        make_cache_key=make_cache_key, cache_lookup=cache_lookup,
        existing_loader=existing_loader, persist=persist,
    )
    started = time.perf_counter()
    final = await graph.ainvoke({
        "names": names, "kind": kind, "scene": scene, "metric": metric,
        "refresh": refresh,
    })
    final["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 1)
    return final