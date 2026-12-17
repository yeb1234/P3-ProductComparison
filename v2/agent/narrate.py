"""结论生成：默认模板（确定性、可审计）；LLM 开启时按 verdict 提示词润色，
但输入只给已落库事实，失败自动回落模板。"""
from __future__ import annotations

from agent.llm import LLMClient


def _fmt(value: float | None) -> str:
    return "—" if value is None else f"{value:g}"


def template_verdict(summary: dict) -> str:
    products = summary.get("products", [])
    if len(products) < 2:
        return "产品数量不足，无法生成对比结论。"

    dims = summary.get("scores", {}).get("dimensions", [])
    kind = summary.get("kind")
    scene_label = summary.get("scores", {}).get("scene_label") or summary.get("scores", {}).get("scene")
    metric_label = summary.get("scores", {}).get("metric_label") or ""
    warnings = summary.get("warnings") or []

    names = {p["id"]: p["display_name"] for p in products}
    lead: list[str] = []
    for dim in dims:
        if not dim.get("winner"):
            continue
        winner = names.get(dim["winner"], dim["winner"])
        lead.append(f"{dim['dimension']}由 {winner} 领先（指数 {_fmt(dim['values'].get(dim['winner']))}）")

    if kind == "gpu":
        if scene_label:
            basis = f"按 3DMark {scene_label} {metric_label}横向比较".replace("  ", " ")
        else:
            basis = "未找到共同 3DMark 场景，GPU 分数不可直接横比，仅并列展示"
    elif kind == "cross":
        basis = "按 Geekbench 6 单核/多核跨平台比较，结果仅供参考"
    else:
        basis = "按 Geekbench 6 单核/多核加权"

    missing = summary.get("missing", [])
    tail = f"仍有 {len(missing)} 个字段未检索到（{'、'.join(missing[:3])}），相关维度按剩余权重重算。" if missing else ""
    body = "；".join(lead) if lead else "目前没有足够的跑分事实，只完成了产品建档。"
    prefix = ("⚠ " + "；".join(warnings) + "。") if warnings else ""
    return f"{prefix}{basis}。{body}。{tail}".strip()


async def llm_verdict(summary: dict, prompt_text: str, llm: LLMClient) -> str | None:
    if not llm.available:
        return None
    products = [{"name": p["display_name"], "facts": p.get("facts", {})} for p in summary.get("products", [])]
    user = (
        f"品类：{summary.get('kind')}\n"
        f"场景：{summary.get('scores', {}).get('scene')}\n"
        f"产品与事实：{products}\n"
        f"评分：{summary.get('scores', {}).get('dimensions')}\n"
        f"缺失：{summary.get('missing')}\n"
        f"必须提示的限制：{summary.get('warnings') or '无'}"
    )
    text = await llm.chat(prompt_text, user, temperature=0.3, max_tokens=400)
    return (text or "").strip() or None
