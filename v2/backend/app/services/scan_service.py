"""扫描服务：缓存（Redis L2 + PG）→ LangGraph 全流程 → 落库 → 向量 → trace。"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from agent.domains import profile_for_kind
from agent.embed import Embedder
from agent.graphs.fact_fill import run_fact_fill
from agent.graphs.scan_graph import resolve_scan_targets, run_scan_graph
from agent.llm import LLMClient
from agent.providers.deepseek_web import DeepSeekWebProvider, content_hash
from agent.quality import (DEFAULT_MIN_CONFIDENCE, QUALITY_VERSION,
                           parse_dt, review_product, summarize_quality,
                           thresholds_from_settings)
from agent.resolve import resolve, variant_label
from agent.types import Fact, Source
from app.cache import cache
from app.config import settings
from app.db.models import Comparison, Evidence, Product, ProductAlias, ProductFact, RunTrace
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)


def cache_key(kind: str, product_ids: list[str], scene: str | None,
              metric: str | None = None) -> str:
    quality_version = getattr(settings, "QUALITY_VERSION", QUALITY_VERSION)
    basis = "|".join([settings.SCHEMA_VERSION, settings.WEIGHTS_VERSION, quality_version, kind,
                      scene or "-", metric or "auto", *sorted(product_ids)])
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:40]


@lru_cache(maxsize=1)
def _llm() -> LLMClient:
    return LLMClient(settings.LLM_BASE_URL, settings.LLM_API_KEY, settings.LLM_MODEL,
                     settings.LLM_ENABLED, settings.LLM_TIMEOUT,
                     settings.LLM_REASONING_EFFORT)


@lru_cache(maxsize=1)
def _embedder() -> Embedder:
    return Embedder(settings.EMBED_BASE_URL, settings.EMBED_API_KEY, settings.EMBED_MODEL,
                    settings.EMBED_DIM, settings.EMBED_ENABLED, timeout=settings.EMBED_TIMEOUT)


@lru_cache(maxsize=1)
def _provider() -> DeepSeekWebProvider:
    return DeepSeekWebProvider(settings.DEEPSEEK_API_KEY, settings.DEEPSEEK_BASE_URL,
                               settings.DEEPSEEK_SEARCH_MODEL, settings.DEEPSEEK_TIMEOUT,
                               settings.DEEPSEEK_MAX_RETRIES)


async def _existing_facts(db: AsyncSession, product_ids: list[str]) -> dict[str, list["Fact"]]:
    """库里已选事实 → 流水线 Fact（带来源和置信度）。

    不能只传 {field: value}：refresh=False 命中已有事实时会跳过抓取，
    若没有带上原始 Fact，重算就只剩空集，_save 还会把原有事实覆盖掉。
    """
    from agent.types import Fact

    rows = (await db.execute(
        select(ProductFact).where(ProductFact.product_id.in_(product_ids),
                                  ProductFact.is_chosen.is_(True))
    )).scalars().all()
    out: dict[str, list[Fact]] = {pid: [] for pid in product_ids}
    for row in rows:
        if row.value_num is None:
            continue
        out.setdefault(row.product_id, []).append(Fact(
            product_id=row.product_id, field=row.field, value_num=row.value_num,
            value_raw=row.value_raw or str(row.value_num), unit=row.unit or "",
            method=row.method or "db", confidence=row.confidence or 0.5,
            tier=row.source_tier or 3, source_url=row.source_url or "",
            evidence_span=row.evidence_span or "", extractor=row.extractor or "",
            retrieved_at=row.retrieved_at, precalibrated=True,
        ))
    return out


async def _save(db: AsyncSession, result: dict) -> None:
    product_rows = {p["id"]: p for p in result["products"]}
    for pid, p in product_rows.items():
        exists = await db.get(Product, pid)
        if not exists:
            db.add(Product(id=pid, kind=p["kind"], display_name=p["display_name"],
                           vendor=p["vendor"],
                           meta={"aliases": p["aliases"], "variant": p.get("variant", "")}))
        else:
            meta = dict(exists.meta or {})
            meta["aliases"] = p["aliases"]
            meta["variant"] = p.get("variant") or meta.get("variant", "")
            exists.meta = meta
        for alias in p["aliases"]:
            alias_row = await db.get(ProductAlias, alias)
            if alias_row is None:
                db.add(ProductAlias(alias=alias, product_id=pid, kind="alias"))

    # 事实：写入所有候选；选定项 is_chosen=True，冲突项保留可追溯
    for pid in product_rows:
        await db.execute(delete(ProductFact).where(ProductFact.product_id == pid))
    chosen: dict[str, dict[str, str]] = {}
    for p in result["products"]:
        for field, fact in p["facts"].items():
            chosen.setdefault(p["id"], {})[field] = str(fact["value"])

    seen: set[tuple[str, str, str, str]] = set()
    save_now = datetime.now(timezone.utc)
    for fact in result["facts"]:
        identity = (fact.product_id, fact.field, fact.source_url or "", fact.value_raw)
        if identity in seen:
            continue
        seen.add(identity)
        is_chosen = chosen.get(fact.product_id, {}).get(fact.field) == str(fact.value_num)
        db.add(ProductFact(
            product_id=fact.product_id, field=fact.field,
            value_num=fact.value_num, value_raw=fact.value_raw, unit=fact.unit,
            method=fact.method, confidence=fact.confidence, source_tier=fact.tier,
            source_url=fact.source_url or "", evidence_span=fact.evidence_span[:2000],
            extractor=fact.extractor, is_chosen=is_chosen,
            retrieved_at=parse_dt(fact.retrieved_at) or save_now,
        ))

    # 证据快照：同一页面（content_hash）只存一次，供离线重放与原文核对
    same = result.get("evidence") or []
    if same:
        hashes = [row["content_hash"] for row in same]
        existing_hashes = set((await db.execute(
            select(Evidence.content_hash).where(Evidence.content_hash.in_(hashes))
        )).scalars().all())
        for row in same:
            if row["content_hash"] in existing_hashes:
                continue
            existing_hashes.add(row["content_hash"])
            db.add(Evidence(content_hash=row["content_hash"], url=row["url"],
                            provider=row.get("provider", "deepseek"),
                            raw_content=row["raw_content"][:20000],
                            fetched_at=datetime.fromisoformat(row["fetched_at"])))

    key = result["cache_key"]
    await db.execute(delete(Comparison).where(Comparison.cache_key == key))
    db.add(Comparison(
        cache_key=key, kind=result["kind"], product_ids=[p["id"] for p in result["products"]],
        result=_public_result(result),
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.CACHE_TTL_SECONDS),
    ))

    trace = result["trace"]
    db.add(RunTrace(trace_id=trace["trace_id"], payload=trace,
                    latency_ms=float(trace.get("latency_ms") or 0),
                    search_calls=int(trace.get("search_calls") or 0), cache_hit=False))
    await db.commit()


def _public_result(result: dict) -> dict:
    return {k: v for k, v in result.items() if k not in ("facts", "cache_key", "evidence")}


_EMBED_TASKS: set[asyncio.Task] = set()


def _embed_snapshot(result: dict) -> list[dict]:
    """提取后台向量化所需的最小快照，避免后台任务持有请求级对象。"""
    return [{
        "id": p["id"], "display_name": p["display_name"], "kind": p["kind"],
        "facts": {f: fact["value"] for f, fact in (p.get("facts") or {}).items()},
    } for p in result.get("products") or []]


async def _embed_products_job(items: list[dict]) -> None:
    """后台并发更新产品画像向量；失败/超时只记日志，不阻塞扫描返回与缓存。"""
    embedder = _embedder()
    if not embedder.available or not items:
        return

    async def one(item: dict):
        try:
            vec = await embedder.embed_product(item["display_name"], item["kind"], item["facts"])
            return item["id"], vec
        except Exception as exc:  # noqa: BLE001
            logger.warning("[scan] embed %s failed: %s", item["id"], str(exc)[:120])
            return item["id"], None

    try:
        pairs = await asyncio.wait_for(
            asyncio.gather(*(one(item) for item in items)),
            timeout=settings.EMBED_BATCH_TIMEOUT,
        )
    except asyncio.TimeoutError:
        logger.warning("[scan] embed batch timeout after %.1fs", settings.EMBED_BATCH_TIMEOUT)
        return
    pairs = [(pid, vec) for pid, vec in pairs if vec]
    if not pairs:
        return
    try:
        async with SessionLocal() as session:
            for pid, vec in pairs:
                product = await session.get(Product, pid)
                if product:
                    product.embedding = vec
            await session.commit()
    except Exception:  # noqa: BLE001
        logger.warning("[scan] embed persist failed", exc_info=True)


def _schedule_embed_products(result: dict) -> None:
    """把向量更新移出扫描关键路径（独立 DB 会话 + 强引用防任务被 GC）。"""
    items = _embed_snapshot(result)
    if not items or not _embedder().available:
        return
    try:
        task = asyncio.get_running_loop().create_task(_embed_products_job(items))
    except RuntimeError:
        return
    _EMBED_TASKS.add(task)
    task.add_done_callback(_EMBED_TASKS.discard)


async def _save_fill(db: AsyncSession, result: dict) -> dict:
    """把事实补足图的结果写入 PG；不生成 Comparison，只更新产品与事实。"""
    products = result.get("products") or []
    found = result.get("found") or {}
    sources = result.get("sources") or {}
    coverage = result.get("coverage") or {}
    missing_after = result.get("missing_after") or {}
    errors = result.get("errors") or {}
    now = datetime.now(timezone.utc)

    for product in products:
        exists = await db.get(Product, product.id)
        if not exists:
            db.add(Product(id=product.id, kind=product.kind, display_name=product.display_name,
                           vendor=product.vendor,
                           meta={"aliases": product.aliases, "variant": product.variant}))
        else:
            meta = dict(exists.meta or {})
            meta["aliases"] = product.aliases
            meta["variant"] = product.variant or meta.get("variant", "")
            exists.meta = meta
        for alias in product.aliases:
            if await db.get(ProductAlias, alias) is None:
                db.add(ProductAlias(alias=alias, product_id=product.id, kind="alias"))

    thresholds = thresholds_from_settings(settings)
    max_tier = int(getattr(settings, "VERIFIED_MAX_TIER", 2))
    min_conf = float(getattr(settings, "VERIFIED_MIN_CONFIDENCE", DEFAULT_MIN_CONFIDENCE))
    quality_reports: list[dict] = []
    reviewed: dict[str, list[Fact]] = {}
    for product in products:
        raw_facts = [f for f in found.get(product.id, []) if f.value_num is not None]
        chosen: dict[str, Fact] = {}
        for fact in raw_facts:
            if fact.field not in chosen:
                chosen[fact.field] = fact
        report = review_product(
            product.id, product.kind, chosen, [], profile=profile_for_kind(product.kind),
            now=now, thresholds=thresholds, max_tier=max_tier, min_confidence=min_conf,
        )
        quality_reports.append(report)
        reviewed[product.id] = list(chosen.values())

    quality = summarize_quality(quality_reports, [], thresholds=thresholds,
                                min_confidence=min_conf)

    for product in products:
        facts = reviewed.get(product.id, [])
        await db.execute(delete(ProductFact).where(ProductFact.product_id == product.id))
        seen: set[tuple[str, str, str]] = set()
        for fact in facts:
            identity = (fact.field, fact.source_url or "", str(fact.value_num))
            if identity in seen:
                continue
            seen.add(identity)
            db.add(ProductFact(
                product_id=product.id, field=fact.field, value_num=fact.value_num,
                value_raw=fact.value_raw, unit=fact.unit, method=fact.method,
                confidence=fact.confidence, source_tier=fact.tier,
                source_url=fact.source_url or "", evidence_span=fact.evidence_span[:2000],
                extractor=fact.extractor, is_chosen=True,
                retrieved_at=parse_dt(fact.retrieved_at) or now,
            ))

    originals: list[tuple[str, Source]] = []
    for product in products:
        originals.extend((product.id, s) for s in sources.get(product.id, []) if s.url and s.content)
    hashes = [content_hash(s.content) for _, s in originals]
    existing_hashes = set((await db.execute(
        select(Evidence.content_hash).where(Evidence.content_hash.in_(hashes))
    )).scalars().all()) if hashes else set()
    for _, src in originals:
        digest = content_hash(src.content)
        if digest in existing_hashes:
            continue
        existing_hashes.add(digest)
        db.add(Evidence(content_hash=digest, url=src.url, provider=src.provider,
                        raw_content=src.content[:20000], fetched_at=now))

    trace = dict(result.get("trace") or {})
    trace["errors"] = errors
    trace["quality_version"] = getattr(settings, "QUALITY_VERSION", QUALITY_VERSION)
    trace["quality"] = quality["summary"]
    db.add(RunTrace(trace_id=trace.get("trace_id") or f"fill-{int(now.timestamp() * 1000)}",
                    payload=trace, latency_ms=float(trace.get("latency_ms") or 0),
                    search_calls=int(trace.get("search_calls") or 0), cache_hit=False))
    await db.commit()

    return {
        "products": [{
            "id": p.id, "display_name": p.display_name, "vendor": p.vendor, "kind": p.kind,
            "variant": p.variant, "variant_label": variant_label(p.variant),
            "coverage": coverage.get(p.id, 0),
            "missing": missing_after.get(p.id, []),
            "facts": {f.field: {"value": f.value_num, "unit": f.unit,
                                "source_url": f.source_url, "tier": f.tier,
                                "confidence": quality["products"].get(p.id, {}).get("fields", {})
                                .get(f.field, {}).get("confidence", f.confidence),
                                "source_confidence": f.source_confidence,
                                "freshness": quality["products"].get(p.id, {}).get("fields", {})
                                .get(f.field, {}).get("freshness", "unknown"),
                                "flags": f.quality_flags,
                                "verified": quality["products"].get(p.id, {}).get("fields", {})
                                .get(f.field, {}).get("verified", False)}
                      for f in reviewed.get(p.id, [])},
        } for p in products],
        "quality": quality,
        "errors": errors,
        "trace": trace,
    }


async def fill_products(db: AsyncSession, names: list[str], *, kind: str | None = None,
                        scenes: list[str] | None = None, refresh: bool = False) -> dict:
    """批量探测新产品 / 补齐缺失事实，并写入同一个 PG。"""
    products = [resolve(n, kind=kind) for n in names]
    ids = [p.id for p in products]
    existing = {} if refresh else await _existing_facts(db, ids)
    result = await run_fact_fill(names, kind=kind, existing=existing,
                                 provider=_provider(), scenes=scenes)
    return await _save_fill(db, result)


async def _push_recent(public: dict) -> None:
    """把最近一次对比的摘要写进 Redis 列表（前端最近记录 / 运维排查用）。"""
    if not getattr(cache, "available", False):
        return
    trace = public.get("trace") or {}
    products = public.get("products") or []
    verdict = public.get("verdict") or ""
    if isinstance(verdict, dict):
        verdict = verdict.get("text") or ""
    entry = {
        "trace_id": trace.get("trace_id"),
        "at": trace.get("at") or datetime.now(timezone.utc).isoformat(),
        "kind": public.get("kind"),
        "products": [p.get("display_name") for p in products],
        "product_ids": [p.get("id") for p in products],
        "verdict": re.sub(r"<[^>]+>", "", str(verdict))[:160],
        "latency_ms": trace.get("latency_ms"),
        "search_calls": trace.get("search_calls"),
        "warnings": len(public.get("warnings") or []),
        "conflicts": len(public.get("conflicts") or []),
        "anomalies": int(((public.get("quality") or {}).get("summary") or {}).get("anomalies") or 0),
        "cache_hit": bool(trace.get("cache_hit")),
    }
    await cache.push_recent(entry, settings.RECENT_RUNS_MAX)


async def scan(db: AsyncSession, names: list[str], *, kind: str | None = None,
               scene: str | None = None, metric: str | None = None,
               refresh: bool = False) -> dict:
    """完整扫描：resolve → cache → fact_fill → scan → persist（LangGraph）。"""

    async def cache_lookup(key: str) -> dict | None:
        redis_key = f"p3:scan:{key}"
        cached = await cache.get_json(redis_key)
        if isinstance(cached, dict) and cached.get("products"):
            payload = dict(cached)
            payload["cache_key"] = key
            payload["trace"] = {**(payload.get("trace") or {}),
                                "cache_hit": True, "cache_source": "redis"}
            return payload
        row = await db.get(Comparison, key)
        if row and row.expires_at and row.expires_at > datetime.now(timezone.utc):
            payload = dict(row.result or {})
            payload["cache_key"] = key
            payload["trace"] = {**(payload.get("trace") or {}),
                                "cache_hit": True, "cache_source": "pg"}
            # 旧数据回填 Redis，后续命中不再查 PG
            await cache.set_json(redis_key, payload, settings.CACHE_TTL_SECONDS)
            return payload
        return None

    async def existing_loader(ids: list[str]) -> dict[str, list[Fact]]:
        return await _existing_facts(db, ids)

    async def persist(result: dict) -> None:
        await _save(db, result)
        public = _public_result(result)
        public["cache_key"] = result["cache_key"]
        # 先把结果写进缓存并返回；embedding 属于增强能力，移到后台并发执行
        await cache.set_json(f"p3:scan:{result['cache_key']}", public,
                             settings.CACHE_TTL_SECONDS)
        await _push_recent(public)
        _schedule_embed_products(result)

    async def finish_cache_hit(cached: dict, key: str, stage_ms: dict, elapsed_ms: float) -> dict:
        payload = dict(cached)
        payload["cache_key"] = key or payload.get("cache_key")
        trace = dict(payload.get("trace") or {})
        trace["cache_hit"] = True
        trace["cache_source"] = trace.get("cache_source") or "cache"
        trace["graph"] = "scan_graph"
        trace["graph_nodes"] = ["resolve", "cache"]
        trace["stage_ms"] = stage_ms
        trace["latency_ms"] = round(elapsed_ms or 0, 1)
        payload["trace"] = trace
        # 缓存命中是读路径：只写 Redis recent，不再往 PG run_traces 落一行
        await _push_recent(payload)
        return payload

    # 缓存命中快速路径：无需构建/编译 scan_graph，也无需 PG 写入；
    # Redis 命中时完全不碰数据库，PG 短暂不可用也能正常返回缓存结果。
    if not refresh:
        fast_started = time.perf_counter()
        _, fast_ids, fast_kind = resolve_scan_targets(
            names, kind, max_products=settings.SEARCH_MAX_PRODUCTS,
        )
        resolve_ms = round((time.perf_counter() - fast_started) * 1000, 1)
        fast_key = cache_key(fast_kind, fast_ids, scene, metric)
        cache_started = time.perf_counter()
        cached = await cache_lookup(fast_key)
        cache_ms = round((time.perf_counter() - cache_started) * 1000, 1)
        if cached:
            elapsed_ms = (time.perf_counter() - fast_started) * 1000
            return await finish_cache_hit(
                cached, fast_key,
                {"resolve": resolve_ms, "cache": cache_ms}, elapsed_ms,
            )

    final = await run_scan_graph(
        names, kind=kind, scene=scene, metric=metric, refresh=refresh,
        provider=_provider(), llm=_llm(), settings=settings,
        make_cache_key=cache_key, cache_lookup=cache_lookup,
        existing_loader=existing_loader, persist=persist,
    )
    if final.get("cached"):
        return await finish_cache_hit(
            final["cached"], final.get("cache_key") or "",
            final.get("stage_ms") or {}, final.get("elapsed_ms") or 0,
        )
    result = final.get("result")
    if not result:
        raise RuntimeError("scan graph 未产出结果")
    result["trace"]["stage_ms"] = final.get("stage_ms") or {}
    return _public_result(result)


async def single_product_facts(db: AsyncSession, name: str, *, kind: str | None = None,
                               refresh: bool = False) -> dict:
    """单产品建档 / 补缺：事实补足子图 + PG 落库，返回已选事实。"""
    product = resolve(name, kind=kind)
    if product.kind not in ("cpu", "gpu", "soc"):
        raise ValueError(f"不支持的产品品类：{product.kind}")
    filled = await fill_products(db, [name], kind=kind, refresh=refresh)
    row = next((p for p in filled.get("products") or [] if p.get("id") == product.id), None) or {}
    facts = [{"field": field, **(fact or {})}
             for field, fact in (row.get("facts") or {}).items()
             if (fact or {}).get("value") is not None]
    facts.sort(key=lambda f: f["field"])
    return {
        "product": {"id": product.id, "display_name": product.display_name,
                    "kind": product.kind, "vendor": product.vendor,
                    "variant": product.variant, "variant_label": variant_label(product.variant)},
        "facts": facts,
        "coverage": row.get("coverage"),
        "missing": row.get("missing") or [],
        "trace": filled.get("trace"),
        "errors": filled.get("errors"),
    }


async def similar_products(db: AsyncSession, query: str, limit: int = 5) -> list[dict]:
    embedder = _embedder()
    if not embedder.available:
        return []
    norm = " ".join((query or "").split()).strip().lower()
    if not norm:
        return []
    vector = None
    cache_key = "p3:embed:q:" + hashlib.sha256(
        f"{settings.EMBED_MODEL}|{norm}".encode("utf-8")
    ).hexdigest()[:40]
    cached = await cache.get_json(cache_key)
    if isinstance(cached, list) and len(cached) == settings.EMBED_DIM:
        vector = cached
    if vector is None:
        vector = await embedder.embed(query)
        if not vector:
            return []
        await cache.set_json(cache_key, vector, settings.CACHE_TTL_SECONDS)
    distance = Product.embedding.cosine_distance(vector)
    rows = (await db.execute(
        select(Product, distance.label("distance"))
        .where(Product.embedding.is_not(None))
        .order_by(distance)
        .limit(limit)
    )).all()
    return [{"id": p.id, "display_name": p.display_name, "kind": p.kind,
             "vendor": p.vendor, "distance": round(float(d), 4)} for p, d in rows]


async def manual_facts(db: AsyncSession, product_id: str, facts: list, replace: bool) -> dict:
    product = await db.get(Product, product_id)
    if not product:
        raise ValueError(f"产品 {product_id} 尚未建档")
    if replace:
        await db.execute(delete(ProductFact).where(ProductFact.product_id == product_id))
    seen: set[tuple[str, str, str]] = set()
    manual_now = datetime.now(timezone.utc)
    for fact in facts:
        identity = (fact.field, fact.source_url or "", str(fact.value))
        if identity in seen:
            continue
        seen.add(identity)
        db.add(ProductFact(product_id=product_id, field=fact.field, value_num=fact.value,
                           value_raw=str(fact.value), unit=fact.unit, method="manual",
                           confidence=fact.confidence, source_tier=fact.source_tier,
                           source_url=fact.source_url or "", evidence_span=fact.evidence_span,
                           extractor="manual", is_chosen=True, retrieved_at=manual_now))
    await db.commit()
    return {"product_id": product_id, "written": len(facts)}
