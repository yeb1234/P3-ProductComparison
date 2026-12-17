"""P3 → P4 的 MCP 接口。

P4 是售前客服 Agent，用户问"这两台哪个值"时，它通过 MCP 拿 P3 的事实与对比结果，
再组织话术。P3 只出事实和分数，不负责聊天。

启动：python -m app.mcp_server（streamable-http，容器内 8000，宿主 12415）
"""
from __future__ import annotations

import os
import re

from mcp.server.mcpserver import MCPServer
from sqlalchemy import select

from agent.domains import PROFILES
from app.db.models import Product, ProductFact
from app.db.session import SessionLocal
from app.services import scan_service

PORT = int(os.getenv("MCP_PORT", "8000"))
mcp = MCPServer("P3 Bench Facts", version="2.0.0",
                description="数码产品跑分事实：Geekbench 6 单核/多核 + 3DMark 同场景")


def _compact(result: dict) -> dict:
    """给 LLM 看的形状：只要值、维度分、冲突和结论，不带原始 facts 数组。"""
    return {
        "kind": result["kind"],
        "scene": result.get("scene"),
        "metric": result.get("scores", {}).get("metric"),
        "metric_label": result.get("scores", {}).get("metric_label"),
        "cross_platform": result.get("cross_platform", False),
        "warnings": result.get("warnings", []),
        "products": [
            {"id": p["id"], "name": p["display_name"],
             "facts": {k: v["value"] for k, v in p["facts"].items()},
             "coverage": p.get("coverage")}
            for p in result["products"]
        ],
        "dimensions": [
            {"name": d["dimension"], "values": d["values"], "breakdown": d.get("breakdown", [])}
            for d in result["scores"]["dimensions"]
        ],
        "conflicts": result.get("conflicts", []),
        "notes": result.get("notes", []),
        "verdict": result.get("verdict", ""),
    }


@mcp.tool()
async def compare_products(products: list[str], kind: str | None = None,
                           scene: str | None = None, metric: str | None = None) -> dict:
    """对比 2–8 个数码产品。CPU/SoC 用 Geekbench 6；GPU 用 3DMark 同场景同口径。

    metric 可选 overall / graphics / cpu（3DMark 综合/图形/处理器分），留空自动选；
    跨平台（CPU vs 手机 SoC）只比 Geekbench 6，并在 warnings 里给出提示。
    """
    try:
        async with SessionLocal() as db:
            result = await scan_service.scan(db, products, kind=kind, scene=scene,
                                             metric=metric, refresh=False)
    except ValueError as exc:
        # 解析不了的名字（如只给了 "5080"）要作为业务错误返回给调用方，
        # 不能让异常冒泡成 "Error executing tool"，P4 那边拿不到任何可读信息
        return {"error": str(exc), "products": products}
    return _compact(result)


@mcp.tool()
async def get_product_facts(product_id: str) -> dict:
    """按稳定 ID 取一个产品的已选事实（含来源与原文片段）。ID 形如 amd|ryzen-7-9800x3d。"""
    async with SessionLocal() as db:
        product = await db.get(Product, product_id)
        if product is None:
            return {"error": f"unknown product_id: {product_id}"}
        rows = (await db.execute(
            select(ProductFact).where(ProductFact.product_id == product_id,
                                      ProductFact.is_chosen.is_(True))
        )).scalars().all()
        return {
            "id": product.id, "name": product.display_name, "kind": product.kind,
            "facts": {r.field: {"value": r.value_num, "unit": r.unit, "raw": r.value_raw,
                                "tier": r.source_tier, "confidence": r.confidence,
                                "source_url": r.source_url, "span": r.evidence_span[:240],
                                "extractor": r.extractor} for r in rows},
        }


@mcp.tool()
async def search_products(query: str, kind: str | None = None, limit: int = 5) -> dict:
    """按名称片段查已入库产品，返回稳定 ID；未入库的型号会被标记 exists=false。"""
    from agent.resolve import resolve

    async with SessionLocal() as db:
        stmt = select(Product)
        if kind:
            stmt = stmt.where(Product.kind == kind)
        rows = (await db.execute(stmt)).scalars().all()
        q = query.lower().strip()
        hits = [p for p in rows if q and (q in p.id.lower() or q in p.display_name.lower())]
        out = [{"id": p.id, "name": p.display_name, "kind": p.kind, "exists": True}
               for p in hits[:limit]]
        if not out:
            try:
                resolved = resolve(query, kind=kind)
                out.append({"id": resolved.id, "name": resolved.display_name,
                            "kind": resolved.kind, "exists": False})
            except ValueError:
                pass
        return {"results": out}


@mcp.tool()
async def benchmark_ranking(kind: str, field: str, limit: int = 10) -> dict:
    """按某个跑分字段排行，例如 field=bench.gb6.multi。只返回同字段，不跨场景混排。"""
    if field.startswith("bench.3dmark.") and not re.match(
            r"bench\.3dmark\.[a-z_]+\.(overall|graphics|cpu)$", field):
        return {"error": "3DMark 必须指定场景和口径，如 bench.3dmark.time_spy.graphics"}
    if field not in {f for p in PROFILES.values() for f in p.fields} \
            and not field.startswith("bench.3dmark.") \
            and field not in ("bench.antutu.v10", "bench.antutu.v11"):
        return {"error": f"unknown field: {field}"}
    async with SessionLocal() as db:
        rows = (await db.execute(
            select(ProductFact, Product).join(Product, Product.id == ProductFact.product_id)
            .where(ProductFact.field == field, ProductFact.is_chosen.is_(True),
                   Product.kind == kind)
            .order_by(ProductFact.value_num.desc()).limit(max(1, min(limit, 50)))
        )).all()
        return {"field": field, "kind": kind,
                "ranking": [{"product_id": p.id, "name": p.display_name,
                             "value": f.value_num, "unit": f.unit} for f, p in rows]}


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=PORT)
