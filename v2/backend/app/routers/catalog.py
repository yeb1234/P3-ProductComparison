"""严格信源只读接口：给下游电商网站从 P3 PG 抽取「已验证」数据。

数据治理口径（P3 由数据维护部门专门维护，下游只读不写）：
- 事实层 product_facts 保留全部候选（is_chosen 标记选定值），来源可追溯；
- 证据层 evidence 按 content_hash 存原始检索快照（raw_content），可离线重放；
- 本接口只把「严格信源」暴露给电商：is_chosen=True 且 value_num 非空，且满足：
  1) 未过期（跑分超过 365 天 / 规格超过 730 天视为 stale，一票否决）；
  2) 未被常理/异常监测打标（flags 为空）；
  3) method == "manual"（维护部门人工录入），或自动抽取满足 source_tier <= VERIFIED_MAX_TIER、
     confidence >= VERIFIED_MIN_CONFIDENCE，且带 source_url 与 evidence_span（能回抄原文）。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from agent.domains import profile_for_kind
from agent.quality import audit_stored_facts, thresholds_from_settings
from agent.resolve import variant_from_record, variant_label
from app.config import settings
from app.db.models import Evidence, Product, ProductFact
from app.db.session import get_session

router = APIRouter(prefix="/catalog", tags=["catalog"])


class ExtractRequest(BaseModel):
    product_ids: list[str] = Field(min_length=1, max_length=20)
    fields: list[str] | None = None
    verified_only: bool = True


def _audit(product_id: str, kind: str, rows: list[ProductFact]) -> dict:
    return audit_stored_facts(
        product_id, kind, rows,
        profile=profile_for_kind(kind),
        thresholds=thresholds_from_settings(settings),
        max_tier=settings.VERIFIED_MAX_TIER,
        min_confidence=settings.VERIFIED_MIN_CONFIDENCE,
    )


def _verified_rule() -> dict:
    return {
        "max_tier": settings.VERIFIED_MAX_TIER,
        "min_confidence": settings.VERIFIED_MIN_CONFIDENCE,
        "require_evidence_span": True,
        "manual_allowed": True,
        "freshness_windows_days": thresholds_from_settings(settings),
        "block_on_flags": True,
        "stale_blocks_verified": True,
    }


def _fact_payload(fact: ProductFact, quality: dict | None = None) -> dict:
    q = quality or {}
    fresh = {
        "status": q.get("freshness", "unknown"),
        "age_days": q.get("age_days"),
        "fresh_days": q.get("fresh_days"),
        "max_age_days": q.get("max_age_days"),
    }
    confidence = q.get("confidence", fact.confidence)
    return {
        "field": fact.field,
        "value": fact.value_num,
        "raw": fact.value_raw,
        "unit": fact.unit,
        "verified": bool(q.get("verified", False)),
        "chosen": bool(fact.is_chosen),
        "confidence": confidence,
        "freshness": fresh,
        "flags": list(q.get("flags") or []),
        "conflict": q.get("conflict"),
        "source": {
            "url": fact.source_url,
            "tier": fact.source_tier,
            "confidence": confidence,
            "stored_confidence": fact.confidence,
            "method": fact.method,
            "extractor": fact.extractor,
            "span": (fact.evidence_span or "")[:600],
            "retrieved_at": fact.retrieved_at.isoformat() if fact.retrieved_at else None,
        },
    }


async def _evidence_hashes(db: AsyncSession, urls: list[str]) -> dict[str, dict]:
    urls = [u for u in dict.fromkeys(urls) if u]
    if not urls:
        return {}
    rows = (await db.execute(
        select(Evidence.url, Evidence.content_hash, Evidence.fetched_at,
               func.substr(Evidence.raw_content, 1, 160).label("excerpt"))
        .where(Evidence.url.in_(urls))
        .order_by(Evidence.fetched_at.desc())
    )).all()
    out: dict[str, dict] = {}
    for url, content_hash, fetched_at, excerpt in rows:
        out.setdefault(url, {"content_hash": content_hash, "excerpt": excerpt,
                             "fetched_at": fetched_at.isoformat() if fetched_at else None})
    return out


@router.get("/products")
async def catalog_products(kind: str | None = None, q: str | None = None,
                           limit: int = Query(100, le=200), offset: int = 0,
                           db: AsyncSession = Depends(get_session)):
    """已入库产品目录（附带严格信源覆盖情况）。"""
    stmt = select(Product).order_by(Product.display_name).offset(offset).limit(limit)
    if kind:
        stmt = stmt.where(Product.kind == kind)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(Product.display_name.ilike(like) | Product.id.ilike(like))
    products = (await db.execute(stmt)).scalars().all()
    ids = [p.id for p in products]
    fact_rows = (await db.execute(
        select(ProductFact).where(ProductFact.product_id.in_(ids))
    )).scalars().all() if ids else []
    by_pid: dict[str, list[ProductFact]] = {pid: [] for pid in ids}
    for row in fact_rows:
        by_pid.setdefault(row.product_id, []).append(row)

    out = []
    for p in products:
        rows = by_pid.get(p.id, [])
        chosen = [f for f in rows if f.is_chosen and f.value_num is not None]
        audit = _audit(p.id, p.kind, rows)
        verified_fields = audit["verified_fields"]
        chosen_fields = len({f.field for f in chosen})
        freshness = audit["freshness"]
        if freshness.get("stale"):
            f_status = "stale"
        elif freshness.get("aging"):
            f_status = "aging"
        elif freshness.get("fresh"):
            f_status = "fresh"
        else:
            f_status = "unknown"
        times = [f.retrieved_at for f in rows if f.retrieved_at]
        variant = variant_from_record(p.id, p.kind, p.meta)
        out.append({
            "id": p.id,
            "display_name": p.display_name,
            "kind": p.kind,
            "vendor": p.vendor,
            "variant": variant,
            "variant_label": variant_label(variant),
            "facts_total": len(rows),
            "chosen_facts": chosen_fields,
            "verified_facts": len(verified_fields),
            "verified_fields": verified_fields,
            "last_retrieved_at": max(times).isoformat() if times else None,
            "freshness_status": f_status,
            "quality": {
                "freshness": freshness,
                "stale_facts": audit["stale_facts"],
                "flagged_facts": audit["flagged_facts"],
                "conflict_facts": audit["conflict_facts"],
                "avg_confidence": audit["avg_confidence"],
                "min_confidence": audit["min_confidence"],
                "anomalies": audit["anomalies"],
            },
        })
    return {"total": len(out), "offset": offset, "limit": limit, "products": out}


@router.get("/products/{product_id}")
async def catalog_product(product_id: str,
                          fields: str | None = None,
                          verified_only: bool = True,
                          db: AsyncSession = Depends(get_session)):
    """单个产品的严格信源记录；fields=a,b 只取指定字段。"""
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="产品不存在")
    wanted = {f.strip() for f in fields.split(",") if f.strip()} if fields else None
    rows = (await db.execute(
        select(ProductFact).where(ProductFact.product_id == product_id).order_by(ProductFact.field)
    )).scalars().all()
    audit = _audit(product_id, product.kind, rows)
    q_fields = audit["fields"]
    selected: list[ProductFact] = []
    for fact in rows:
        if not fact.is_chosen or fact.value_num is None:
            continue
        if wanted is not None and fact.field not in wanted:
            continue
        if verified_only and not (q_fields.get(fact.field) or {}).get("verified"):
            continue
        selected.append(fact)

    hashes = await _evidence_hashes(db, [f.source_url for f in selected])
    facts = []
    for fact in selected:
        item = _fact_payload(fact, q_fields.get(fact.field))
        ev = hashes.get(fact.source_url or "")
        item["evidence"] = ev
        facts.append(item)

    variant = variant_from_record(product.id, product.kind, product.meta)
    profile = profile_for_kind(product.kind)
    declared = sorted(profile.all_field_keys(product.kind)) if profile else []
    have_fields = {f.field for f in selected}
    return {
        "id": product.id,
        "display_name": product.display_name,
        "kind": product.kind,
        "vendor": product.vendor,
        "variant": variant,
        "variant_label": variant_label(variant),
        "verified_only": verified_only,
        "verified_rule": _verified_rule(),
        "quality": {
            "freshness": audit["freshness"],
            "stale_facts": audit["stale_facts"],
            "flagged_facts": audit["flagged_facts"],
            "conflict_facts": audit["conflict_facts"],
            "avg_confidence": audit["avg_confidence"],
            "min_confidence": audit["min_confidence"],
            "anomalies": audit["anomalies"],
        },
        "facts": facts,
        "missing_fields": [f for f in declared if wanted is None or f in wanted
                           if f not in have_fields],
        "profile_fields": declared,
    }


@router.post("/extract")
async def catalog_extract(payload: ExtractRequest,
                          db: AsyncSession = Depends(get_session)):
    """批量抽取指定字段（电商详情页 / 对比模块可直接消费）。"""
    ids = list(dict.fromkeys(payload.product_ids))
    products = (await db.execute(select(Product).where(Product.id.in_(ids)))).scalars().all()
    by_id = {p.id: p for p in products}
    missing_products = [pid for pid in ids if pid not in by_id]
    if not products:
        raise HTTPException(status_code=404, detail="产品不存在：" + "、".join(missing_products))

    wanted = list(dict.fromkeys(payload.fields)) if payload.fields else None
    rows = (await db.execute(
        select(ProductFact).where(ProductFact.product_id.in_(list(by_id))).order_by(ProductFact.field)
    )).scalars().all()
    rows_by_pid: dict[str, list[ProductFact]] = {pid: [] for pid in by_id}
    for fact in rows:
        rows_by_pid.setdefault(fact.product_id, []).append(fact)
    audits = {pid: _audit(pid, by_id[pid].kind, rows_by_pid.get(pid, [])) for pid in by_id}
    hashes = await _evidence_hashes(db, [f.source_url for f in rows if f.is_chosen])

    data: dict[str, dict[str, dict | None]] = {pid: {} for pid in ids}
    if wanted is not None:
        for pid in ids:
            for field in wanted:
                data[pid][field] = None

    for fact in rows:
        if not fact.is_chosen or fact.value_num is None:
            continue
        if wanted is not None and fact.field not in wanted:
            continue
        q_field = (audits.get(fact.product_id, {}).get("fields") or {}).get(fact.field) or {}
        if payload.verified_only and not q_field.get("verified"):
            continue
        item = _fact_payload(fact, q_field)
        item["evidence"] = hashes.get(fact.source_url or "")
        data.setdefault(fact.product_id, {})[fact.field] = item

    missing: list[dict] = []
    if wanted is not None:
        for pid in ids:
            for field in wanted:
                if data.get(pid, {}).get(field) is None:
                    missing.append({"product_id": pid, "field": field})
    return {
        "verified_only": payload.verified_only,
        "verified_rule": _verified_rule(),
        "products": [{"id": p.id, "display_name": p.display_name, "kind": p.kind}
                     for p in products],
        "missing_products": missing_products,
        "fields": wanted,
        "data": data,
        "missing": missing,
    }


@router.get("/evidence/{content_hash}")
async def catalog_evidence(content_hash: str, db: AsyncSession = Depends(get_session)):
    """按 content_hash 取回原始检索快照（原文核对 / 审计）。"""
    row = (await db.execute(
        select(Evidence).where(Evidence.content_hash == content_hash)
    )).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="证据不存在")
    return {
        "content_hash": row.content_hash,
        "url": row.url,
        "provider": row.provider,
        "query": row.query,
        "fetched_at": row.fetched_at.isoformat() if row.fetched_at else None,
        "raw_content": row.raw_content,
    }