"""聊天 LangGraph：understand → (compare | single | evidence) → respond。

- 会话上下文存 Redis（products / kind / scene / metric / 最近证据摘要），
  支持“来源是哪”“多核差多少”“换 Steel Nomad 场景对比”这类追问；
- compare / single 的实际执行由调用方注入（backend 里接 scan_service.scan /
  single_product_facts / 两阶段的 LangGraph）；
- 所有失败都转成可读文本，不再把裸 ValueError 抛给用户。
"""
from __future__ import annotations

import html
import logging
import re
import time
from typing import Any, Awaitable, Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from agent.chat_parse import (
    detect_strict_search, is_help_message, parse_rules, understand_message,
)

logger = logging.getLogger(__name__)

_HELP_TEXT = (
    "可以直接这样说：\n"
    "• 对比 AMD Ryzen 7 9800X3D 和 Intel Core Ultra 9 285K\n"
    "• 对比 9800X3D、285K 和 265K（多产品对比）\n"
    "• 手机SOC，8EE6和8E5对比\n"
    "• RTX 5080 和 RX 9070 XT Time Spy 图形分对比\n"
    "• 查一下 265K（单产品建档）\n"
    "• 严格搜索 对比 9800X3D 和 285K（跳过模型记忆，直接联网核查）\n"
    "默认先凭模型自有知识回答，没把握再联网；右下角「联网 MCP」开关可关闭联网。\n"
    "也可以点标题栏「从库里选产品」多选（2–4 款）后直接对比。"
)

_FOLLOWUP_RE = re.compile(
    r"来源|出处|证据|链接|source|场景|换|只看|单核|多核|每瓦|图形|处理器分|跑分|性能|差距|差多少|"
    r"对比|比较|谁强|哪个|安兔兔|time\s*spy|steel\s*nomad",
    re.I,
)

_FACT_LABELS = {
    "bench.gb6.single": "GB6 单核",
    "bench.gb6.multi": "GB6 多核",
    "bench.antutu.v11": "安兔兔 v11",
    "bench.antutu.v10": "安兔兔 v10",
    "bench.3dmark.time_spy.overall": "Time Spy 综合",
    "bench.3dmark.time_spy.graphics": "Time Spy 图形",
    "bench.3dmark.time_spy.cpu": "Time Spy CPU",
    "bench.3dmark.steel_nomad.overall": "Steel Nomad 综合",
    "spec.cores": "核心",
    "spec.threads": "线程",
    "spec.tdp_w": "功耗",
    "spec.node_nm": "制程",
    "spec.vram_gb": "显存",
}


_MEMORY_SYSTEM = """你是 P3 数码硬件助手。现在处于「模型自有知识优先」阶段，只能凭你训练时记住的知识回答。
规则：
1. 禁止假装联网搜索，禁止编造来源链接或引用标记。
2. 如果你了解这个问题：用中文简洁回答（涉及跑分/规格可以给大致判断和量级，但要说明是凭记忆、不同版本/驱动可能有差异）。
3. 如果你不了解、问题涉及最新/实时数据或精确跑分而你记不准、或者信息不足：不要硬答，返回 can_answer=false。
4. 只输出一个 JSON 对象，不要 markdown 代码块，不要解释。格式：
{"can_answer": true|false, "answer": "中文回答（can_answer=false 时留空）", "confidence": "high|medium|low", "missing": ["缺少的信息"]}"""

_MEMORY_FOLLOWUPS = ["严格搜索核实一下", "联网搜索最新数据", "帮助"]
_WEB_DISABLED_REPLY = (
    "联网 MCP 已关闭，当前不会发起网络检索。\n"
    "模型自有知识里没有足够把握回答这个问题。可以点开右下角「联网 MCP」开关后重试，"
    "或直接点标题栏「从库里选产品」走本地 P3 严格信源库对比。"
)


class ChatState(TypedDict, total=False):
    session_id: str
    message: str
    force_refresh: bool
    network_mcp: bool
    intent: dict
    context: dict
    memory: dict | None
    web_result: dict | None
    payload: dict | None
    single: dict | None
    reply: str
    followups: list[str]
    mode: str
    path: str
    error: str | None
    success: bool
    nodes: list[str]


def _clean_html(text: Any) -> str:
    out = str(text or "")
    out = re.sub(r"<br\s*/?>", "\n", out, flags=re.I)
    out = re.sub(r"<[^>]+>", "", out)
    return html.unescape(out).strip()


def _friendly_error(exc: Exception) -> str:
    if isinstance(exc, ValueError):
        return str(exc)
    return f"执行失败（{type(exc).__name__}）：{str(exc)[:200]}"


def _fmt_num(value: Any) -> str:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{num:g}"


def _evidence_digest(payload: dict, limit: int = 10) -> list[dict]:
    rows: list[dict] = []
    for product in payload.get("products") or []:
        for field, fact in (product.get("facts") or {}).items():
            if not fact.get("source_url"):
                continue
            rows.append({
                "product": product.get("display_name"),
                "field": field,
                "label": _FACT_LABELS.get(field, field),
                "value": fact.get("value"),
                "unit": fact.get("unit") or "",
                "url": fact.get("source_url"),
                "tier": fact.get("tier", 3),
                "confidence": fact.get("confidence"),
                "span": (fact.get("span") or "")[:140],
            })
    rows.sort(key=lambda r: (r.get("tier") or 3, -(r.get("confidence") or 0)))
    # 每个 (产品, 字段) 只留一条，避免同一字段刷屏
    seen: set[tuple] = set()
    out: list[dict] = []
    for row in rows:
        key = (row["product"], row["field"])
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
        if len(out) >= limit:
            break
    return out


def _followups_for(kind: str | None) -> list[str]:
    if kind == "gpu":
        return ["这些数据的来源是哪？", "每瓦性能谁更强？", "换 Steel Nomad 场景对比"]
    if kind == "soc":
        return ["这些数据的来源是哪？", "安兔兔跑分呢？", "每瓦性能谁更强？"]
    if kind == "cross":
        return ["只看 Geekbench 6 单核谁强？", "这些数据的来源是哪？"]
    return ["这些数据的来源是哪？", "每瓦性能谁更强？", "多核差多少？"]


def _focus_line(payload: dict, message: str) -> str | None:
    """追问具体口径时，从事实里直接补一行数字（不依赖 LLM 复述）。"""
    low = message.lower()
    products = payload.get("products") or []
    if len(products) < 2:
        return None
    field = None
    if "安兔兔" in message or "antutu" in low:
        field = "bench.antutu.v11"
    elif "单核" in message:
        field = "bench.gb6.single"
    elif "多核" in message:
        field = "bench.gb6.multi"
    elif "每瓦" in message:
        for dim in (payload.get("scores") or {}).get("dimensions") or []:
            if "每瓦" in str(dim.get("dimension") or ""):
                values = dim.get("values") or {}
                parts = [f"{p['display_name']} {_fmt_num(values.get(p['id']))}"
                         for p in products if values.get(p["id"]) is not None]
                if parts:
                    return "每瓦性能（多核/功耗，指数）：" + " vs ".join(parts)
        return None
    if not field:
        return None
    parts = []
    for p in products:
        fact = (p.get("facts") or {}).get(field)
        if fact and fact.get("value") is not None:
            parts.append(f"{p['display_name']} {_fmt_num(fact['value'])} {fact.get('unit') or ''}".strip())
    # 安兔兔可能只有 v10
    if not parts and field == "bench.antutu.v11":
        field = "bench.antutu.v10"
        for p in products:
            fact = (p.get("facts") or {}).get(field)
            if fact and fact.get("value") is not None:
                parts.append(f"{p['display_name']} {_fmt_num(fact['value'])} {fact.get('unit') or ''}".strip())
    if not parts:
        return None
    label = _FACT_LABELS.get(field, field)
    return f"{label}：{' vs '.join(parts)}"


def _single_reply(data: dict) -> str:
    product = data.get("product") or {}
    facts = data.get("facts") or []
    parts = []
    for fact in facts:
        value = fact.get("value")
        if value is None:
            continue
        label = _FACT_LABELS.get(fact.get("field"), fact.get("field"))
        unit = fact.get("unit") or ""
        parts.append(f"{label} {_fmt_num(value)}{(' ' + unit) if unit else ''}")
    head = product.get("display_name") or product.get("id") or "产品"
    tag = str(product.get("kind") or "").upper()
    if product.get("variant_label"):
        tag = f"{tag}·{product['variant_label']}" if tag else product["variant_label"]
    if parts:
        reply = f"{head}（{tag}）：" + "；".join(parts[:10]) + "。"
    else:
        reply = f"{head} 已建档，但暂未检索到可用跑分 / 规格数据。"
    missing = data.get("missing") or []
    if missing:
        reply += f"\n还有 {len(missing)} 个字段缺口：{'、'.join(missing[:4])}。"
    return reply


def build_chat_graph(
    *,
    llm,
    compare_fn: Callable[..., Awaitable[dict]],
    single_fn: Callable[..., Awaitable[dict]],
    load_state: Callable[[str], Awaitable[dict]] | None = None,
    save_state: Callable[[str, dict], Awaitable[None]] | None = None,
    web_answer_fn: Callable[[str], Awaitable[dict]] | None = None,
):
    async def understand_node(state: ChatState) -> dict:
        message = state.get("message") or ""
        nodes = list(state.get("nodes") or []) + ["understand"]
        try:
            context = await load_state(state.get("session_id") or "") if load_state else {}
        except Exception:  # noqa: BLE001
            context = {}
        context = context if isinstance(context, dict) else {}

        if is_help_message(message):
            return {"intent": {"mode": "help", "names": [], "source": "rules", "error": None},
                    "context": context, "nodes": nodes}

        intent = await understand_message(message, llm)
        if intent.get("mode") not in ("compare", "single") or intent.get("error"):
            # 追问：沿用上一轮的产品 / 场景 / 口径
            ctx_products = context.get("products") or []
            if ctx_products and not intent.get("names"):
                if re.search(r"来源|出处|证据|链接|source", message, re.I):
                    intent = {"mode": "evidence", "names": ctx_products, "source": "context",
                              "error": None}
                else:
                    parsed = parse_rules(message)
                    if (parsed.get("scene") or parsed.get("metric") or parsed.get("refresh")
                            or _FOLLOWUP_RE.search(message)):
                        intent = {
                            "mode": "compare", "names": ctx_products,
                            "kind": context.get("kind"),
                            "scene": parsed.get("scene") or context.get("scene"),
                            "metric": parsed.get("metric") or context.get("metric"),
                            "refresh": bool(parsed.get("refresh")),
                            "source": "context", "error": None,
                        }
            elif intent.get("mode") == "single" and context.get("products") \
                    and re.match(r"^(?:和|与|跟)", message.strip()) \
                    and intent.get("names") and intent["names"][0] not in context["products"]:
                # 上一轮单产品 + “和 285K 对比” → 自动拼成对比
                names = list(dict.fromkeys([context["products"][0], *intent["names"]]))[:2]
                intent = {**intent, "mode": "compare", "names": names,
                          "kind": None if context.get("kind") != intent.get("kind") else intent.get("kind"),
                          "source": "context"}
        if detect_strict_search(message) and intent.get("mode") != "help":
            intent = {**intent, "strict_search": True, "refresh": True}
        return {"intent": intent, "context": context, "nodes": nodes}

    def llm_available() -> bool:
        return bool(llm is not None and getattr(llm, "available", False))

    def route_after_understand(state: ChatState) -> str:
        intent = state.get("intent") or {}
        mode = intent.get("mode")
        network = bool(state.get("network_mcp", True))
        if mode == "help":
            return "respond"
        if mode == "evidence":
            return "evidence"
        if intent.get("strict_search"):
            # 明确要求严格 / 网上搜索：跳过模型自有知识，直接联网
            if not network:
                return "respond"
            if mode in ("compare", "single") and not intent.get("error"):
                return mode
            return "web_search" if web_answer_fn is not None else "respond"
        if state.get("context") is not None and intent.get("source") == "context" and not network:
            return "respond"
        if llm_available():
            return "memory"
        if intent.get("error"):
            return "respond"
        if mode in ("compare", "single"):
            return mode if network else "respond"
        return "respond"

    def route_after_memory(state: ChatState) -> str:
        memory = state.get("memory") or {}
        if memory.get("can_answer"):
            return "respond"
        intent = state.get("intent") or {}
        mode = intent.get("mode")
        network = bool(state.get("network_mcp", True))
        if not network:
            return "respond"
        err = str(intent.get("error") or "")
        if not err and mode == "compare":
            return "compare"
        if not err and mode == "single":
            return "single"
        # 通用问题（非品类混选等硬错误）允许联网兜底；品类硬守卫仍拦截
        if err and not (mode == "unknown" and "不能跨品类" not in err and "GPU 只能" not in err):
            return "respond"
        return "web_search" if web_answer_fn is not None else "respond"

    async def compare_node(state: ChatState) -> dict:
        intent = state.get("intent") or {}
        nodes = list(state.get("nodes") or []) + ["compare"]
        refresh = bool(state.get("force_refresh") or intent.get("refresh")
                       or intent.get("strict_search"))
        try:
            payload = await compare_fn(
                intent["names"], kind=intent.get("kind"), scene=intent.get("scene"),
                metric=intent.get("metric"), refresh=refresh,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("[chat] compare failed: %s", str(exc)[:200])
            return {"error": _friendly_error(exc), "payload": None, "nodes": nodes}
        context = {
            "products": [p.get("display_name") for p in payload.get("products") or []],
            "product_ids": [p.get("id") for p in payload.get("products") or []],
            "kind": payload.get("kind"),
            "scene": payload.get("scene"),
            "metric": (payload.get("scores") or {}).get("metric"),
            "evidence": _evidence_digest(payload),
        }
        return {"payload": payload, "context": context, "nodes": nodes, "error": None}

    async def single_node(state: ChatState) -> dict:
        intent = state.get("intent") or {}
        nodes = list(state.get("nodes") or []) + ["single"]
        refresh = bool(state.get("force_refresh") or intent.get("refresh")
                       or intent.get("strict_search"))
        try:
            data = await single_fn(intent["names"][0], kind=intent.get("kind"), refresh=refresh)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[chat] single failed: %s", str(exc)[:200])
            return {"error": _friendly_error(exc), "single": None, "nodes": nodes}
        product = data.get("product") or {}
        context = {
            "products": [product.get("display_name")] if product.get("display_name") else [],
            "product_ids": [product.get("id")] if product.get("id") else [],
            "kind": product.get("kind"),
            "scene": None, "metric": None, "evidence": [],
        }
        return {"single": data, "context": context, "nodes": nodes, "error": None}

    async def evidence_node(state: ChatState) -> dict:
        nodes = list(state.get("nodes") or []) + ["evidence"]
        return {"nodes": nodes, "error": None}

    async def memory_node(state: ChatState) -> dict:
        """先让模型凭自有知识回答；只产出草稿回复，不写 P3 严格信源库。"""
        nodes = list(state.get("nodes") or []) + ["memory"]
        if not llm_available() or not hasattr(llm, "chat_json"):
            return {"memory": {"can_answer": False, "reason": "llm_unavailable"}, "nodes": nodes}
        message = state.get("message") or ""
        context = state.get("context") or {}
        intent = state.get("intent") or {}
        ctx_products = context.get("products") or []
        intent_names = intent.get("names") or []
        lines = []
        if intent_names:
            lines.append("识别到的产品：" + "、".join(str(n) for n in intent_names))
        if ctx_products:
            lines.append("会话上下文产品：" + "、".join(str(n) for n in ctx_products))
        lines.append(f"用户问题：{message}")
        user = "\n".join(lines)
        try:
            raw = await llm.chat_json(_MEMORY_SYSTEM, user)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[chat] memory failed: %s", str(exc)[:200])
            return {"memory": {"can_answer": False, "reason": "llm_error"}, "nodes": nodes}
        if not isinstance(raw, dict) or not raw.get("can_answer"):
            missing = raw.get("missing") if isinstance(raw, dict) else None
            reason = ""
            if isinstance(missing, list) and missing:
                reason = str(missing[0])[:160]
            elif isinstance(raw, dict) and raw.get("reason"):
                reason = str(raw.get("reason"))[:160]
            return {"memory": {"can_answer": False, "reason": reason or "模型记忆没有把握"},
                    "nodes": nodes}
        answer = str(raw.get("answer") or "").strip()
        if not answer:
            return {"memory": {"can_answer": False, "reason": "模型没有给出回答"},
                    "nodes": nodes}
        return {"memory": {"can_answer": True, "answer": answer,
                           "confidence": str(raw.get("confidence") or "medium")},
                "nodes": nodes}

    async def web_search_node(state: ChatState) -> dict:
        nodes = list(state.get("nodes") or []) + ["web_search"]
        if web_answer_fn is None:
            return {"error": "联网搜索未配置", "nodes": nodes}
        try:
            data = await web_answer_fn(state.get("message") or "")
        except Exception as exc:  # noqa: BLE001
            logger.warning("[chat] web search failed: %s", str(exc)[:200])
            return {"error": _friendly_error(exc), "web_result": None, "nodes": nodes}
        if not isinstance(data, dict) or not str(data.get("answer") or "").strip():
            return {"error": "联网搜索没有返回可用结果", "web_result": None, "nodes": nodes}
        return {"web_result": data, "error": None, "nodes": nodes}

    async def respond_node(state: ChatState) -> dict:
        nodes = list(state.get("nodes") or []) + ["respond"]
        intent = state.get("intent") or {}
        mode = intent.get("mode")
        error = state.get("error") or intent.get("error")
        context = state.get("context") or {}
        memory = state.get("memory") or {}
        web_result = state.get("web_result") or {}
        network = bool(state.get("network_mcp", True))
        strict = bool(intent.get("strict_search"))

        if mode == "help":
            return {"reply": _HELP_TEXT, "followups": ["对比 9800X3D 和 285K", "手机SOC，8EE6和8E5对比"],
                    "success": True, "error": None, "path": "help", "nodes": nodes}

        if mode == "evidence":
            rows = context.get("evidence") or []
            if not rows:
                reply = "当前会话还没有可追溯的证据，先做一次对比再问来源吧。"
            else:
                lines = ["最近一次对比的可追溯来源（tier 越低越权威，原文快照已存 PG evidence 表）："]
                for i, row in enumerate(rows[:8], 1):
                    lines.append(
                        f"{i}. [T{row.get('tier', '?')}] {row.get('product')} · {row.get('label')} "
                        f"{_fmt_num(row.get('value'))} {row.get('unit') or ''} — {row.get('url')}"
                    )
                lines.append("严格信源只读抽取：GET /api/catalog/products/{id} 或 POST /api/catalog/extract。")
                reply = "\n".join(lines)
            return {"reply": reply, "followups": ["和 285K 对比", "帮助"],
                    "success": True, "error": None, "path": "evidence", "nodes": nodes}

        if memory.get("can_answer"):
            reply = (
                "[模型自有知识 · 未联网核实]\n"
                + str(memory.get("answer") or "").strip()
                + "\n\n（以上凭模型记忆回答，未写入 P3 严格信源库；需要严格数据可回复「严格搜索」并确保联网 MCP 已开启。）"
            )
            return {"reply": reply, "followups": list(_MEMORY_FOLLOWUPS),
                    "success": True, "error": None, "mode": "memory", "path": "memory", "nodes": nodes}

        needs_network = strict or (bool(memory) and not memory.get("can_answer")) or (
            mode in ("compare", "single") and not state.get("payload") and not state.get("single")
        )
        if not network and needs_network:
            return {"reply": _WEB_DISABLED_REPLY,
                    "followups": ["打开联网 MCP 后重试", "帮助"],
                    "success": False, "error": "web_disabled", "path": "web_disabled",
                    "mode": "web_disabled", "nodes": nodes}

        if web_result:
            lines = [str(web_result.get("answer") or "").strip()]
            sources = web_result.get("sources") or []
            src_lines = []
            for i, src in enumerate(sources[:6], 1):
                if not isinstance(src, dict) or not src.get("url"):
                    continue
                title = str(src.get("title") or "").strip()
                src_lines.append(f"{i}. {title + ' — ' if title else ''}{src.get('url')}")
            if src_lines:
                lines.append("\n来源（联网检索）：\n" + "\n".join(src_lines))
            lines.append("\n（联网问答结果未写入 P3 严格信源库；产品对比/选品仍走严格信源入库链路。）")
            path = "web_direct" if strict else "web_fallback"
            return {"reply": "\n".join(lines), "followups": ["严格搜索核实一下", "帮助"],
                    "success": True, "error": None, "mode": "web", "path": path, "nodes": nodes}

        if error:
            reply = f"没查成：{error}"
            followups = ["对比 9800X3D 和 285K", "手机SOC，8EE6和8E5对比"] if mode in ("help", "unknown", None) else []
            return {"reply": reply, "followups": followups, "error": error,
                    "success": False, "path": "error", "nodes": nodes}

        if mode == "single" and state.get("single"):
            reply = _single_reply(state["single"])
            path = "strict_web" if strict else ("web_fallback" if state.get("memory") is not None else "single")
            return {"reply": reply, "followups": ["这些数据的来源是哪？", "帮助"],
                    "success": True, "error": None, "path": path, "nodes": nodes}

        if mode == "compare" and state.get("payload"):
            payload = state["payload"]
            text = _clean_html(payload.get("verdict")) or "对比完成。"
            focus = _focus_line(payload, state.get("message") or "")
            if focus:
                text = f"{focus}\n{text}"
            warnings = payload.get("warnings") or []
            if warnings:
                text = f"{text}\n⚠ {'；'.join(str(w) for w in warnings)}"
            followups = _followups_for(payload.get("kind"))
            path = "strict_web" if strict else ("web_fallback" if state.get("memory") is not None else "compare")
            return {"reply": text, "followups": followups, "success": True,
                    "error": None, "path": path, "nodes": nodes}

        return {"reply": "没识别到具体产品。可以这样说：对比 9800X3D 和 285K。",
                "followups": ["对比 9800X3D 和 285K", "帮助"], "success": False,
                "error": intent.get("error") or "unknown", "path": "unknown", "nodes": nodes}

    builder = StateGraph(ChatState)
    builder.add_node("understand", understand_node)
    builder.add_node("memory", memory_node)
    builder.add_node("compare", compare_node)
    builder.add_node("single", single_node)
    builder.add_node("web_search", web_search_node)
    builder.add_node("evidence", evidence_node)
    builder.add_node("respond", respond_node)
    builder.add_edge(START, "understand")
    builder.add_conditional_edges("understand", route_after_understand, {
        "compare": "compare", "single": "single", "evidence": "evidence",
        "memory": "memory", "web_search": "web_search", "respond": "respond",
    })
    builder.add_conditional_edges("memory", route_after_memory, {
        "compare": "compare", "single": "single",
        "web_search": "web_search", "respond": "respond",
    })
    builder.add_edge("compare", "respond")
    builder.add_edge("single", "respond")
    builder.add_edge("web_search", "respond")
    builder.add_edge("evidence", "respond")
    builder.add_edge("respond", END)
    return builder.compile()


async def run_chat_graph(
    message: str,
    *,
    session_id: str = "",
    force_refresh: bool = False,
    network_mcp: bool = True,
    llm=None,
    compare_fn: Callable[..., Awaitable[dict]],
    single_fn: Callable[..., Awaitable[dict]],
    web_answer_fn: Callable[[str], Awaitable[dict]] | None = None,
    load_state: Callable[[str], Awaitable[dict]] | None = None,
    save_state: Callable[[str, dict], Awaitable[None]] | None = None,
) -> dict[str, Any]:
    started = time.perf_counter()
    # 帮助是纯静态回复：跳过 LangGraph 构建+编译（约 5ms），也不写会话状态
    if is_help_message(message):
        context: dict = {}
        if load_state is not None and session_id:
            try:
                context = await load_state(session_id) or {}
            except Exception:  # noqa: BLE001
                context = {}
        return {
            "session_id": session_id,
            "reply": _HELP_TEXT,
            "followups": ["对比 9800X3D 和 285K", "手机SOC，8EE6和8E5对比"],
            "success": True,
            "error": None,
            "mode": "help",
            "path": "help",
            "strict_search": False,
            "network_mcp": bool(network_mcp),
            "web_used": False,
            "intent": {"mode": "help", "names": [], "source": "rules", "error": None},
            "context": context if isinstance(context, dict) else {},
            "payload": None,
            "single": None,
            "memory": None,
            "graph": {
                "graph": "chat_graph",
                "nodes": ["understand", "respond"],
                "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            },
        }
    graph = build_chat_graph(
        llm=llm, compare_fn=compare_fn, single_fn=single_fn,
        web_answer_fn=web_answer_fn,
        load_state=load_state, save_state=save_state,
    )
    final = await graph.ainvoke({
        "session_id": session_id, "message": message, "force_refresh": force_refresh,
        "network_mcp": bool(network_mcp),
    })
    context = final.get("context") or {}
    if save_state is not None and session_id and context:
        try:
            await save_state(session_id, context)
        except Exception:  # noqa: BLE001
            logger.warning("[chat] save session state failed", exc_info=True)
    payload = final.get("payload")
    single = final.get("single")
    trace = (payload or {}).get("trace") or ((single or {}).get("trace") or {})
    web_used = bool(final.get("web_result")) or bool(
        trace.get("search_calls") and not trace.get("cache_hit")
    )
    return {
        "session_id": session_id,
        "reply": final.get("reply") or "",
        "followups": final.get("followups") or [],
        "success": bool(final.get("success")),
        "error": final.get("error"),
        "mode": final.get("mode") or (final.get("intent") or {}).get("mode"),
        "path": final.get("path") or "",
        "strict_search": bool((final.get("intent") or {}).get("strict_search")),
        "network_mcp": bool(network_mcp),
        "web_used": web_used,
        "intent": final.get("intent") or {},
        "context": context,
        "payload": payload,
        "single": single,
        "memory": final.get("memory"),
        "graph": {
            "graph": "chat_graph",
            "nodes": final.get("nodes") or [],
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        },
    }