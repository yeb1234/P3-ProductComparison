"""旧版 React 首页的兼容 API。

旧前端只认 `/api/chat` + `overview/specs/scores/verdict` 那套结构；
数据统一走 V2 的 PG / LangGraph / DeepSeek 事实链，不再启动旧 Tavily 后端。
"""
from __future__ import annotations

import html
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from agent.resolve import canonical_name, resolve, variant_label
from app.db.models import Product, ProductAlias, ProductFact
from app.db.session import get_session
from app.services import scan_service

router = APIRouter()

_PHONE_RE = re.compile(
    r"\b(iphone|ipad|galaxy|pixel|mate|pura|redmi|oneplus|oppo|vivo|honor|"
    r"xiaomi|realme|nothing)\b|手机|平板", re.I
)
_QUALIFIER_RE = re.compile(
    r"\s+(?:单核|多核|跑分|性能|参数|差距|区别|怎么样|怎么选|如何|多少|吗|呢|请|帮我)",
    re.I,
)
_VENDOR_KIND = {"cpu", "gpu", "soc"}


class LegacyChatRequest(BaseModel):
    message: str
    force_refresh: bool = False
    session_id: str = ""
    network_mcp: bool = True


class LegacyFieldRequest(BaseModel):
    field: str
    value: str = ""


class LegacyScanRequest(BaseModel):
    products: list[str] = Field(min_length=2, max_length=8)
    kind: str | None = None
    scene: str | None = None
    metric: str | None = None
    refresh: bool = False


def parse_products(message: str) -> list[str]:
    """把“对比 A 和 B”拆成产品名，兼容旧首页固定的 prompt 格式。"""
    text = (message or "").strip()
    text = re.sub(r"^(?:请|帮我|麻烦|我想|想)?\s*(?:帮我)?\s*(?:对比|比较|compare)\s*",
                  "", text, flags=re.I)
    text = re.sub(r"^一下\s*", "", text)
    text = re.sub(r"[?？。!！]+$", "", text)
    parts = re.split(r"\s*(?:和|与|及|vs\.?|、|，|,|;|；|\+)\s*", text, flags=re.I)
    cleaned: list[str] = []
    for part in parts:
        part = part.strip(" \t\"'“”")
        part = _QUALIFIER_RE.split(part, maxsplit=1)[0].strip()
        part = re.sub(r"^(?:对比|比较)\s*", "", part)
        if part:
            cleaned.append(part)
    return cleaned[:8]


def _resolve_name(name: str):
    try:
        return resolve(canonical_name(name))
    except ValueError:
        # 旧首页里有 iPhone / 手机型号，V2 的 profile 只有 SoC 这一档。
        if _PHONE_RE.search(name):
            return resolve(canonical_name(name), kind="soc")
        raise


def _fact(product: dict, field: str) -> dict | None:
    return (product.get("facts") or {}).get(field)


def _value(product: dict, field: str) -> float | None:
    fact = _fact(product, field)
    value = fact.get("value") if fact else None
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _fmt(value: float | None, unit: str = "") -> str:
    if value is None:
        return "未查到"
    text = f"{value:g}"
    return f"{text} {unit}".strip()


def _cell(product: dict, field: str, unit: str = "") -> str:
    fact = _fact(product, field)
    if not fact:
        return "未查到"
    return _fmt(fact.get("value"), fact.get("unit") or unit)


def _winner(values: dict[str, float | None], lower: bool = False) -> str | None:
    scored = {k: v for k, v in values.items() if v is not None}
    if not scored:
        return None
    return (min if lower else max)(scored, key=scored.get)


def _spec_row(key: str, label: str, cells: dict[str, str],
              numbers: dict[str, float | None], lower: bool = False) -> dict:
    row = {"key": key, "label": label, **cells}
    winner = _winner(numbers, lower=lower)
    if winner:
        row["winner"] = winner
    return row


def to_legacy_result(result: dict) -> dict:
    """V2 scan 结果 → 旧 React 首页可直接渲染的结构。"""
    products = result.get("products") or []
    ids = [p.get("id") for p in products]
    keys = [chr(97 + i) if i < 26 else f"p{i}" for i in range(len(products))]
    by_key = {k: (products[i] if i < len(products) else {}) for i, k in enumerate(keys)}

    overview: dict[str, dict] = {}
    for i, key in enumerate(keys):
        product = products[i]
        chips = [product.get("kind", "").upper()]
        if product.get("variant_label"):
            chips.append(product["variant_label"])
        coverage = product.get("coverage")
        if coverage is not None:
            chips.append(f"覆盖 {round(float(coverage) * 100)}%")
        overview[key] = {"name": product.get("display_name") or product.get("id"),
                         "chips": [c for c in chips if c]}

    kind = result.get("kind") or "cpu"
    specs: list[dict] = []

    def add_cells(field: str, unit: str = "") -> dict[str, str]:
        return {k: _cell(by_key[k], field, unit) for k in keys}

    def add_numbers(field: str) -> dict[str, float | None]:
        return {k: _value(by_key[k], field) for k in keys}

    def add_row(key: str, label: str, field: str, unit: str = "", lower: bool = False):
        cells = add_cells(field, unit)
        numbers = add_numbers(field)
        if any(v is not None for v in numbers.values()):
            specs.append(_spec_row(key, label, cells, numbers, lower))

    # Geekbench 6 单核/多核合并成一行，和旧前端表头一致。
    gb6_cells, gb6_numbers = {}, {}
    for k in keys:
        single = _value(by_key[k], "bench.gb6.single")
        multi = _value(by_key[k], "bench.gb6.multi")
        gb6_cells[k] = (" / ".join(_fmt(v) for v in (single, multi) if v is not None)
                        if single is not None or multi is not None else "未查到")
        gb6_numbers[k] = multi if multi is not None else single
    if any(v is not None for v in gb6_numbers.values()):
        specs.append(_spec_row("geekbench6", "Geekbench 6", gb6_cells, gb6_numbers))

    if kind == "soc":
        add_row("antutu_score", "AnTuTu v11", "bench.antutu.v11", "分")

    if kind == "gpu":
        scene = (result.get("scores") or {}).get("scene")
        if scene:
            for field, label in (
                ("bench.3dmark.time_spy.overall", "Time Spy · overall"),
                ("bench.3dmark.time_spy.graphics", "Time Spy · graphics"),
                ("bench.3dmark.time_spy.cpu", "Time Spy · CPU"),
                ("bench.3dmark.steel_nomad.overall", "Steel Nomad · overall"),
            ):
                if f".{scene}." in field:
                    add_row(field, label, field, "分")
        add_row("vram_gb", "显存", "spec.vram_gb", "GB")
    else:
        cores = {k: _value(by_key[k], "spec.cores") for k in keys}
        threads = {k: _value(by_key[k], "spec.threads") for k in keys}
        cells = {}
        for k in keys:
            c, t = cores[k], threads[k]
            cells[k] = (f"{c:g}C / {t:g}T" if c is not None and t is not None
                        else _fmt(c) if c is not None else "未查到")
        if any(v is not None for v in cores.values()):
            specs.append(_spec_row("cores_threads", "核心 / 线程", cells, cores))
        add_row("tdp_w", "功耗", "spec.tdp_w", "W", lower=True)
        add_row("node_nm", "制程", "spec.node_nm", "nm", lower=True)

    if kind == "gpu":
        add_row("tdp_w", "功耗 / TGP", "spec.tdp_w", "W", lower=True)
        add_row("node_nm", "制程", "spec.node_nm", "nm", lower=True)

    score_rows = []
    for dim in (result.get("scores") or {}).get("dimensions") or []:
        row = {"dimension": dim.get("dimension"), "note": dim.get("note")}
        for key, pid in zip(keys, ids):
            row[key] = (dim.get("values") or {}).get(pid)
        winner_id = dim.get("winner")
        if winner_id in ids:
            row["winner"] = keys[ids.index(winner_id)]
        score_rows.append(row)

    raw_verdict = result.get("verdict") or ""
    verdict_text = html.escape(str(raw_verdict)).replace("\n", "<br>")

    return {
        "product_names": [p.get("display_name") or p.get("id") for p in products],
        "product_ids": ids,
        "overview": overview,
        "specs": specs,
        "pros_cons": {},
        "scores": score_rows,
        "verdict": {"text": verdict_text},
        "source": "DeepSeek 内置搜索 · P3F PG",
        "warnings": result.get("warnings") or [],
        "kind": kind,
        "scene": result.get("scene"),
    }


@router.post("/chat")
async def legacy_chat(req: LegacyChatRequest, db: AsyncSession = Depends(get_session)):
    """聊天入口：LangGraph（understand → compare/single/evidence → respond）。

    保留旧 React 首页认的 product_names / result / success / error / from_cache 字段，
    同时返回 reply / followups / graph，供新版工作台右下角 Agent 使用。
    """
    from agent.graphs.chat_graph import run_chat_graph
    from app.cache import cache

    async def compare_fn(names, kind=None, scene=None, metric=None, refresh=False):
        return await scan_service.scan(db, names, kind=kind, scene=scene,
                                       metric=metric, refresh=refresh)

    async def single_fn(name, kind=None, refresh=False):
        return await scan_service.single_product_facts(db, name, kind=kind, refresh=refresh)

    async def web_answer_fn(query: str) -> dict:
        provider = scan_service._provider()
        if not provider.available:
            raise ValueError("联网搜索未配置（DEEPSEEK_API_KEY 为空）")
        outcome = await provider.answer_with_meta(query)
        if not outcome.answer and not outcome.sources:
            raise ValueError("联网搜索未返回结果")
        return {
            "answer": outcome.answer or "（联网搜索未返回正文，仅拿到以下来源）",
            "sources": [{"title": s.title or "", "url": s.url}
                        for s in outcome.sources[:6] if s.url],
            "queries": outcome.queries[:6],
        }

    session_id = (req.session_id or "").strip()[:64]
    out = await run_chat_graph(
        req.message, session_id=session_id, force_refresh=req.force_refresh,
        network_mcp=req.network_mcp,
        llm=scan_service._llm(), compare_fn=compare_fn, single_fn=single_fn,
        web_answer_fn=web_answer_fn if req.network_mcp else None,
        load_state=cache.get_chat_state, save_state=cache.save_chat_state,
    )
    payload = out.get("payload")
    legacy = to_legacy_result(payload) if payload else None
    trace = (payload or {}).get("trace") or {}
    if payload:
        product_names = [p.get("display_name") for p in payload.get("products") or []]
    elif out.get("single"):
        product_names = [out["single"]["product"]["display_name"]]
    else:
        product_names = (out.get("context") or {}).get("products") or []
    return {
        "product_names": product_names,
        "result": legacy,
        "success": bool(out.get("success")),
        "error": out.get("error"),
        "reply": out.get("reply"),
        "followups": out.get("followups") or [],
        "mode": out.get("mode"),
        "path": out.get("path"),
        "strict_search": bool(out.get("strict_search")),
        "network_mcp": bool(req.network_mcp),
        "web_used": bool(out.get("web_used")),
        "intent": out.get("intent"),
        "from_cache": bool(trace.get("cache_hit")),
        "cached_at": None,
        "session_id": out.get("session_id") or session_id,
        "raw": payload,
        "single": out.get("single"),
        "graph": out.get("graph"),
    }


@router.post("/scan/legacy")
async def legacy_scan(req: LegacyScanRequest, db: AsyncSession = Depends(get_session)):
    try:
        payload = await scan_service.scan(db, req.products, kind=req.kind, scene=req.scene,
                                          metric=req.metric, refresh=req.refresh)
        return {"success": True, "result": to_legacy_result(payload), "raw": payload}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


_OLD_FIELD_MAP = {
    "geekbench6": ("bench.gb6", ""),
    "geekbench6_single": ("bench.gb6.single", "分"),
    "geekbench6_multi": ("bench.gb6.multi", "分"),
    "benchmark": ("bench.gb6.single", "分"),
    "antutu_score": ("bench.antutu.v11", "分"),
    "antutu": ("bench.antutu.v11", "分"),
    "tdp": ("spec.tdp_w", "W"),
    "tdp_w": ("spec.tdp_w", "W"),
    "node": ("spec.node_nm", "nm"),
    "node_nm": ("spec.node_nm", "nm"),
    "cores": ("spec.cores", "核"),
    "cpu_cores": ("spec.cores", "核"),
    "threads": ("spec.threads", "线程"),
    "vram": ("spec.vram_gb", "GB"),
    "vram_gb": ("spec.vram_gb", "GB"),
}


def _numbers(text: str) -> list[float]:
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", str(text or ""))]


async def _write_fact(db: AsyncSession, product_id: str, field: str, raw: str, unit: str) -> None:
    nums = _numbers(raw)
    value = nums[0] if nums else None
    await db.execute(
        update(ProductFact)
        .where(ProductFact.product_id == product_id, ProductFact.field == field)
        .values(is_chosen=False)
    )
    existing = (await db.execute(
        select(ProductFact).where(
            ProductFact.product_id == product_id,
            ProductFact.field == field,
            ProductFact.source_url == "legacy-edit",
            ProductFact.value_raw == str(raw),
        )
    )).scalar_one_or_none()
    if existing:
        existing.is_chosen = True
        existing.value_num = value
    else:
        db.add(ProductFact(product_id=product_id, field=field, value_num=value,
                           value_raw=str(raw), unit=unit, method="manual", confidence=1.0,
                           source_tier=1, source_url="legacy-edit", evidence_span="",
                           extractor="legacy.ui", is_chosen=True))


async def _ensure_product(db: AsyncSession, name: str):
    product = _resolve_name(name)
    row = await db.get(Product, product.id)
    if row is None:
        row = Product(id=product.id, kind=product.kind, display_name=product.display_name,
                      vendor=product.vendor,
                      meta={"aliases": product.aliases, "variant": product.variant,
                            "legacy": True})
        db.add(row)
    for alias in product.aliases:
        if await db.get(ProductAlias, alias) is None:
            db.add(ProductAlias(alias=alias, product_id=product.id, kind="alias"))
    return product, row


@router.put("/products/{name}/field")
async def legacy_update_field(name: str, req: LegacyFieldRequest,
                              db: AsyncSession = Depends(get_session)):
    try:
        product, _ = await _ensure_product(db, name)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    old = req.field.strip()
    mapped = _OLD_FIELD_MAP.get(old)
    if old == "geekbench6":
        nums = _numbers(req.value)
        if len(nums) >= 2:
            await _write_fact(db, product.id, "bench.gb6.single", str(nums[0]), "分")
            await _write_fact(db, product.id, "bench.gb6.multi", str(nums[1]), "分")
        elif nums:
            await _write_fact(db, product.id, "bench.gb6.single", str(nums[0]), "分")
        else:
            raise HTTPException(status_code=400, detail="Geekbench 6 需要数字")
    elif mapped:
        field, unit = mapped
        await _write_fact(db, product.id, field, req.value, unit)
    else:
        # 旧首页支持的手机尺寸/重量等字段，V2 profile 没有对应列；保留为 legacy.* 不参与评分。
        field = old if old.startswith(("spec.", "bench.")) else f"legacy.{old}"
        await _write_fact(db, product.id, field, req.value, "")
    await db.commit()
    return {"success": True, "product_id": product.id, "field": req.field, "value": req.value}


@router.post("/products/{name}/refine")
async def legacy_refine_field(name: str, req: LegacyFieldRequest,
                              db: AsyncSession = Depends(get_session)):
    try:
        product = _resolve_name(name)
    except ValueError as exc:
        return {"success": False, "error": str(exc)}
    try:
        filled = await scan_service.fill_products(db, [name], refresh=True)
    except Exception as exc:  # noqa: BLE001
        return {"success": False, "error": f"{type(exc).__name__}: {str(exc)[:180]}"}
    facts = {}
    for row in filled.get("products") or []:
        if row.get("id") == product.id:
            facts = row.get("facts") or {}
            break
    old = req.field.strip()
    if old in ("geekbench6", "benchmark"):
        single = (facts.get("bench.gb6.single") or {}).get("value")
        multi = (facts.get("bench.gb6.multi") or {}).get("value")
        if single is None and multi is None:
            return {"success": False, "error": "未搜到 Geekbench 6 数据"}
        value = " / ".join(_fmt(float(v)) for v in (single, multi) if v is not None)
        return {"success": True, "value": value, "product_id": product.id}
    mapped = _OLD_FIELD_MAP.get(old)
    field = mapped[0] if mapped else old
    fact = facts.get(field)
    if not fact:
        return {"success": False, "error": f"未搜到 {old}"}
    return {"success": True, "value": _fmt(fact.get("value"), fact.get("unit") or ""),
            "product_id": product.id}


@router.get("/benchmark/{name}")
async def legacy_benchmark(name: str, db: AsyncSession = Depends(get_session)):
    try:
        product = _resolve_name(name)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    row = await db.get(Product, product.id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"未找到产品: {name}")
    facts = (await db.execute(
        select(ProductFact).where(ProductFact.product_id == product.id,
                                 ProductFact.is_chosen.is_(True))
    )).scalars().all()
    values = {f.field: f for f in facts}
    return {
        "name": row.display_name, "brand": row.vendor, "kind": row.kind,
        "variant": row.meta.get("variant") if row.meta else "",
        "variant_label": variant_label((row.meta or {}).get("variant", "")),
        "cpu_model": (values.get("legacy.cpu_model").value_raw if values.get("legacy.cpu_model") else ""),
        "gpu_model": (values.get("legacy.gpu_model").value_raw if values.get("legacy.gpu_model") else ""),
        "geekbench6_single": (values.get("bench.gb6.single").value_num if values.get("bench.gb6.single") else None),
        "geekbench6_multi": (values.get("bench.gb6.multi").value_num if values.get("bench.gb6.multi") else None),
        "antutu_score": (values.get("bench.antutu.v11").value_num if values.get("bench.antutu.v11") else None),
    }
