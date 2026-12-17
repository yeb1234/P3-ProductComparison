"""HTTP 路由：健康 / 品类 / 扫描 / 产品 / 对比 / 相似。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent.domains import PROFILES
from agent.resolve import variant_from_record, variant_label
from app.cache import cache
from app.config import settings
from app.legacy_api import to_legacy_result
from agent.quality import thresholds_from_settings
from app.db.models import Comparison, Product, ProductFact
from app.db.session import get_session
from app.schemas import FillRequest, ManualFactsRequest, ScanRequest
from app.services import scan_service

router = APIRouter()


@router.get("/health")
async def health():
    redis_ok = await cache.ping()
    return {"status": "ok", "service": settings.APP_NAME, "version": "2.0.0",
            "schema_version": settings.SCHEMA_VERSION, "weights_version": settings.WEIGHTS_VERSION,
            "redis": "ok" if redis_ok else "down",
            "redis_enabled": settings.REDIS_ENABLED,
            "llm_enabled": settings.LLM_ENABLED,
            "llm_model": settings.LLM_MODEL if settings.LLM_ENABLED else None,
            "search_model": settings.DEEPSEEK_SEARCH_MODEL,
            "embed_model": settings.EMBED_MODEL if settings.EMBED_ENABLED else None,
            "max_products": settings.SEARCH_MAX_PRODUCTS,
            "quality": {
                "version": settings.QUALITY_VERSION,
                "thresholds": thresholds_from_settings(settings),
                "min_confidence": settings.VERIFIED_MIN_CONFIDENCE,
                "max_tier": settings.VERIFIED_MAX_TIER,
                "checks": ["freshness", "confidence", "conflict", "sanity", "historical_divergence"],
            },
            "graphs": {"scan": "resolve→cache→fact_fill→scan→persist",
                       "chat": "understand→memory→compare|single|web_search|evidence→respond",
                       "fact_fill": "resolve→gaps→search_fill→merge"}}


@router.get("/recent")
async def recent_runs(limit: int = Query(20, le=50)):
    """Redis 里最近 20 次对比的摘要（最新在前）。"""
    return {"items": await cache.list_recent(limit), "redis": await cache.ping()}


@router.get("/domains")
async def domains():
    """给前端换品类用的元数据：字段标签、单位、方向、维度。"""
    return {key: {
        "label": p.label,
        "kinds": p.kinds,
        "fields": {k: {"label": f.label, "unit": f.unit, "direction": f.direction}
                   for k, f in p.fields.items() if f.display},
        "dimensions": {kind: [{"name": d.name, "terms": list(d.terms),
                               "ratio": d.ratio, "note": d.note}
                              for d in dims] for kind, dims in p.dimensions.items()},
        "scene_param": p.scene_param,
    } for key, p in PROFILES.items()}


@router.post("/scan")
async def scan(payload: ScanRequest, db: AsyncSession = Depends(get_session)):
    try:
        return await scan_service.scan(db, payload.products, kind=payload.kind,
                                       scene=payload.scene, metric=payload.metric,
                                       refresh=payload.refresh)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/products/fill")
async def fill_products(payload: FillRequest, db: AsyncSession = Depends(get_session)):
    """批量探测：DeepSeek 内置搜索 → 事实补足 LangGraph → PG 入库。"""
    try:
        return await scan_service.fill_products(
            db, payload.products, kind=payload.kind, scenes=payload.scenes,
            refresh=payload.refresh,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.get("/products")
async def products(kind: str | None = None, limit: int = Query(50, le=200),
                   db: AsyncSession = Depends(get_session)):
    stmt = select(Product).order_by(Product.created_at.desc()).limit(limit)
    if kind:
        stmt = stmt.where(Product.kind == kind)
    rows = (await db.execute(stmt)).scalars().all()
    return [{"id": p.id, "display_name": p.display_name, "kind": p.kind,
             "vendor": p.vendor, "released_at": p.released_at,
             "variant": variant_from_record(p.id, p.kind, p.meta),
             "variant_label": variant_label(variant_from_record(p.id, p.kind, p.meta))}
            for p in rows]


@router.get("/products/similar")
async def similar(q: str, limit: int = Query(5, le=20), db: AsyncSession = Depends(get_session)):
    return await scan_service.similar_products(db, q, limit)


@router.get("/products/{product_id}")
async def product_detail(product_id: str, db: AsyncSession = Depends(get_session)):
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="产品不存在")
    facts = (await db.execute(
        select(ProductFact).where(ProductFact.product_id == product_id)
        .order_by(ProductFact.field)
    )).scalars().all()
    return {
        "id": product.id, "display_name": product.display_name, "kind": product.kind,
        "vendor": product.vendor,
        "variant": variant_from_record(product.id, product.kind, product.meta),
        "variant_label": variant_label(variant_from_record(product.id, product.kind, product.meta)),
        "facts": [{"field": f.field, "value": f.value_num, "raw": f.value_raw, "unit": f.unit,
                   "method": f.method, "tier": f.source_tier, "confidence": f.confidence,
                   "source_url": f.source_url, "chosen": f.is_chosen,
                   "retrieved_at": f.retrieved_at.isoformat() if f.retrieved_at else None,
                   "span": f.evidence_span[:300]} for f in facts],
    }


@router.post("/products/{product_id}/facts")
async def write_facts(product_id: str, payload: ManualFactsRequest,
                      db: AsyncSession = Depends(get_session)):
    try:
        return await scan_service.manual_facts(db, product_id, payload.facts, payload.replace)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.get("/comparisons")
async def comparisons(limit: int = Query(10, le=50), db: AsyncSession = Depends(get_session)):
    rows = (await db.execute(
        select(Comparison).order_by(Comparison.created_at.desc()).limit(limit)
    )).scalars().all()
    out = []
    for c in rows:
        result = c.result or {}
        if result.get("_legacy"):
            product_names = result.get("product_names") or []
            legacy_json = result
            query_text = result.get("_query_text") or " vs ".join(product_names)
        else:
            product_names = [p.get("display_name") or p.get("id")
                             for p in (result.get("products") or [])]
            query_text = " vs ".join(product_names)
            try:
                legacy_json = to_legacy_result(result)
            except Exception:  # noqa: BLE001
                legacy_json = result
        out.append({
            "cache_key": c.cache_key, "kind": c.kind, "product_ids": c.product_ids,
            "created_at": c.created_at, "expires_at": c.expires_at,
            "verdict": result.get("verdict"),
            "id": c.cache_key, "query_text": query_text,
            "product_names": product_names, "result_json": legacy_json,
        })
    return out
