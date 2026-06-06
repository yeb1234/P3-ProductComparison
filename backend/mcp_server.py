"""MCP Server - P3 产品对比数据源（P4 电商专用）

工具覆盖 P4 电商全场景：
- 商品详情、对比结果、搜索、品牌列表
- 跑分排行、替代推荐、热门对比
- 多产品实时对比（P4 不用自己做搜索和 LLM）
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv

env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
load_dotenv(env_path)

from mcp.server.fastmcp import FastMCP

from chat import compare_products
from database import (
    get_product_by_name,
    list_products,
    search_products,
    get_products_by_brand,
    get_products_by_budget,
    find_alternatives,
    get_benchmark_ranking,
    get_popular_comparisons,
    find_cached_comparison,
    get_comparison_history,
)

mcp = FastMCP(
    "ProductCompare",
    instructions=(
        "产品对比数据库，供电商助手使用。\n"
        "用户问单产品参数 → query_product\n"
        "用户问 A 和 B 哪个好 → 先用 get_comparison 查缓存，没有则调 create_comparison 实时生成\n"
        "用户问多个产品对比 → create_comparison（支持 2-20 个产品）\n"
        "用户搜产品 → search_products\n"
        "用户问某品牌有什么 → list_by_brand\n"
        "用户说预算 3000 以内 → list_by_budget\n"
        "用户问性能排名 → benchmark_ranking\n"
        "用户想要替代推荐 → find_alternatives\n"
        "数据由 Tavily 实时搜索 + DeepSeek V4 生成，真实可靠。"
    ),
)


# ──────────────────────────────────────────────
# 核心：单产品 + 对比
# ──────────────────────────────────────────────

@mcp.tool()
def query_product(name: str) -> str:
    """查询单个产品的完整参数。

    返回 CPU、GPU、Geekbench 6 跑分、AnTuTu v11、屏幕、摄像头、电池、充电、
    尺寸、重量、发售时间等参数。支持模糊匹配（"苹果14"="iPhone 14"）。

    Args:
        name: 产品名称，如 "iPhone 16 Pro"、"小米15"
    """
    product = get_product_by_name(name)
    if not product:
        results = search_products(name)
        if results:
            names = [r["name"] for r in results[:5]]
            return _json({"提示": f"未精确匹配 '{name}'，找到相关产品", "匹配结果": names})
        return _json({"错误": f"数据库中未找到 '{name}'，该产品尚未被对比过"})

    return _json({
        "名称": product.get("name"),
        "品牌": product.get("brand"),
        "发售时间": product.get("release_date"),
        "CPU": product.get("cpu_model"),
        "GPU": product.get("gpu_model"),
        "Geekbench 6": product.get("geekbench6") or _fmt_gb6(product),
        "AnTuTu": _fmt_antutu(product),
        "内存": product.get("ram"),
        "存储": product.get("storage"),
        "屏幕": product.get("screen_size"),
        "刷新率": product.get("refresh_rate"),
        "摄像头": product.get("camera_specs") or product.get("camera_main"),
        "电池": product.get("battery"),
        "充电": product.get("charging"),
        "重量": product.get("weight"),
        "尺寸": product.get("dimensions"),
    })


@mcp.tool()
def get_comparison(product_names: list[str]) -> str:
    """查询多个产品的对比结果（含 AI 综合评价）。

    从数据库中查找已有的结构化对比数据，支持 2-20 个产品。
    包含参数对比表、优缺点、维度评分、AI 综合评价。

    Args:
        product_names: 产品名称列表，如 ["iPhone 16", "小米15"] 或 ["iPhone 16", "小米15", "华为Mate 70"]
    """
    if len(product_names) < 2:
        return _json({"错误": "至少需要 2 个产品进行对比"})

    cached = find_cached_comparison(product_names)

    # 模糊匹配
    if not cached and len(product_names) == 2:
        a_hits = search_products(product_names[0])[:3]
        b_hits = search_products(product_names[1])[:3]
        for a in a_hits:
            for b in b_hits:
                cached = find_cached_comparison([a["name"], b["name"]])
                if cached:
                    break
            if cached:
                break

    if not cached:
        return _json({
            "错误": f"未找到 {' vs '.join(product_names)} 的对比记录",
            "建议": "请先在 P3 网页端进行对比，或调用 create_comparison 实时生成",
        })

    return _json(cached.get("result", {}))


@mcp.tool()
def create_comparison(product_names: list[str]) -> str:
    """实时生成多个产品的对比结果。

    支持 2-20 个产品。P3 会：
    1. 用 Tavily 搜索每个产品的最新参数和跑分
    2. 用 DeepSeek V4 生成结构化对比（参数表 + 评分 + AI 综合评价）
    3. 结果自动存入数据库，下次直接 get_comparison 秒出

    整个流程约 30-60 秒，请耐心等待。

    Args:
        product_names: 产品名称列表，如 ["iPhone 16", "小米15"] 或 ["iPhone 16", "小米15", "华为Mate 70"]
    """
    if len(product_names) < 2:
        return _json({"错误": "至少需要 2 个产品进行对比"})
    if len(product_names) > 20:
        return _json({"错误": "最多支持 20 个产品同时对比"})

    query = "对比 " + "、".join(product_names)
    result = compare_products(query)

    if result.get("success") and result.get("result"):
        return _json(result["result"])

    return _json({
        "错误": result.get("error", "对比生成失败"),
        "建议": "请检查产品名称是否正确，或稍后重试",
    })


# ──────────────────────────────────────────────
# 搜索与浏览
# ──────────────────────────────────────────────

@mcp.tool()
def search_products_tool(query: str) -> str:
    """按关键词搜索产品。

    搜索产品名称、品牌、处理器等字段。适合用户在搜索框输入关键词时调用。

    Args:
        query: 搜索关键词，如 "iPhone"、"小米"、"骁龙8"
    """
    products = search_products(query)
    if not products:
        return _json({"提示": f"未找到匹配 '{query}' 的产品"})
    return _json([{
        "名称": p["name"],
        "品牌": p["brand"],
        "CPU": p.get("cpu_model"),
        "GPU": p.get("gpu_model"),
    } for p in products])


@mcp.tool()
def list_by_brand(brand: str) -> str:
    """列出某个品牌的所有产品。

    适合品牌旗舰店页面、"XX品牌有什么手机"这类问题。

    Args:
        brand: 品牌名，如 "Apple"、"小米"、"华为"、"Samsung"
    """
    products = get_products_by_brand(brand)
    if not products:
        return _json({"提示": f"数据库中暂无 {brand} 的产品"})
    return _json([{
        "名称": p["name"],
        "CPU": p.get("cpu_model"),
        "GPU": p.get("gpu_model"),
        "Geekbench 6": p.get("geekbench6") or _fmt_gb6(p),
        "AnTuTu": _fmt_antutu(p),
    } for p in products])


@mcp.tool()
def list_by_budget(max_price: int, category: str = "手机") -> str:
    """查询预算范围内的产品。

    适合用户说"3000以内有什么手机"、"5000以下推荐"等场景。
    按价格从低到高排列。

    Args:
        max_price: 最高预算（元），如 3000
        category: 产品类别，默认"手机"
    """
    products = get_products_by_budget(float(max_price), category)
    if not products:
        return _json({"提示": f"未找到 {max_price} 元以内的 {category}"})
    return _json({
        "条件": f"{max_price}元以内 {category}",
        "数量": len(products),
        "产品": [{
            "名称": p["name"],
            "品牌": p["brand"],
            "价格": p.get("price"),
            "CPU": p.get("cpu_model"),
            "Geekbench 6": p.get("geekbench6") or _fmt_gb6(p),
        } for p in products],
    })


# ──────────────────────────────────────────────
# 推荐与排行
# ──────────────────────────────────────────────

@mcp.tool()
def find_alternatives_tool(name: str, limit: int = 5) -> str:
    """找同类别、相近价位的替代产品。

    适合"和XX差不多的手机"、"XX的竞品有哪些"、"猜你喜欢"等推荐场景。
    按价格接近程度排序。

    Args:
        name: 参考产品名称，如 "iPhone 16"
        limit: 返回数量，默认 5
    """
    alternatives = find_alternatives(name, limit=limit)
    if not alternatives:
        return _json({"提示": f"未找到 '{name}' 的替代产品"})
    return _json({
        "参考产品": name,
        "替代推荐": [{
            "名称": p["name"],
            "品牌": p["brand"],
            "价格": p.get("price"),
            "CPU": p.get("cpu_model"),
            "GPU": p.get("gpu_model"),
            "Geekbench 6": p.get("geekbench6") or _fmt_gb6(p),
            "AnTuTu": _fmt_antutu(p),
        } for p in alternatives],
    })


@mcp.tool()
def benchmark_ranking(metric: str = "antutu", limit: int = 10) -> str:
    """按跑分排名，返回性能排行榜。

    适合"性能最强的手机"、"跑分最高的手机"等场景。

    Args:
        metric: 排名指标，可选 "antutu"(安兔兔)、"geekbench_single"(单核)、"geekbench_multi"(多核)
        limit: 返回数量，默认 10
    """
    ranking = get_benchmark_ranking(metric=metric, limit=limit)
    if not ranking:
        return _json({"提示": f"暂无 {metric} 跑分数据"})
    label = {"antutu": "AnTuTu", "geekbench_single": "Geekbench 6 单核", "geekbench_multi": "Geekbench 6 多核"}.get(metric, metric)
    return _json({
        "排名指标": label,
        "排行榜": [{**r, "排名": i + 1} for i, r in enumerate(ranking)],
    })


@mcp.tool()
def popular_comparisons(limit: int = 10) -> str:
    """查看热门对比组合。

    返回被对比次数最多的产品组合，适合"大家都在比什么"、热门推荐等场景。

    Args:
        limit: 返回数量，默认 10
    """
    popular = get_popular_comparisons(limit=limit)
    if not popular:
        return _json({"提示": "暂无对比记录"})
    return _json({
        "热门对比": [{
            "产品": p["products"],
            "对比次数": p.get("count", 1),
            "最近对比": p.get("created_at"),
        } for p in popular],
    })


# ──────────────────────────────────────────────
# 辅助函数
# ──────────────────────────────────────────────

def _json(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def _fmt_gb6(product: dict) -> str:
    s = product.get("geekbench6_single")
    m = product.get("geekbench6_multi")
    return f"{s}/{m}" if s and m else "未查到"


def _fmt_antutu(product: dict) -> str:
    score = product.get("antutu_score")
    ver = product.get("antutu_version")
    if score:
        return f"{score}" + (f" ({ver})" if ver else "")
    return "未查到"


if __name__ == "__main__":
    mcp.run()
