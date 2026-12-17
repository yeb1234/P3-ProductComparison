"""聊天自然语言解析：规则优先，解析失败再交给本地 Qwen4 兜底。

解决的问题：
- “手机SOC，8EE6和8E5对比”这类带品类前缀 / 尾部动词 / 口语缩写的句子；
- 规则认不出的别名（如 8EE6 / 8E5）由 LLM 对齐到规范产品名，再统一走 resolve 校验；
- 永远不猜错品类：resolve 失败就明确返回 error，而不是硬跑一次搜索。
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from agent.resolve import canonical_name, resolve

SCENE_WORDS = [
    (r"steel\s*nomad\s*light", "steel_nomad_light"),
    (r"steel\s*nomad", "steel_nomad"),
    (r"time\s*spy|timespy", "time_spy"),
    (r"speed\s*way|speedway", "speed_way"),
    (r"port\s*royal|portroyal", "port_royal"),
    (r"wild\s*life|wildlife", "wild_life"),
    (r"solar\s*bay|solarbay", "solar_bay"),
    (r"fire\s*strike|firestrike", "fire_strike"),
]
METRIC_WORDS = [
    (r"图形分|显卡分|graphics\s*(?:score)?", "graphics"),
    (r"处理器分|cpu\s*分", "cpu"),
    (r"综合分|总分|overall\s*(?:score)?", "overall"),
]
_REFRESH_RE = re.compile(r"重搜|重新搜|重新查|刷新|refresh|联网查|最新数据", re.I)
# 用户明确要求严格 / 联网 / 网上搜索：必须跳过模型记忆，直接走联网检索
_STRICT_SEARCH_RE = re.compile(
    r"严格\s*(?:搜索|检索|查询|查)(?:一下)?|严格信源|"
    r"(?:联网|网上|在线|网络)\s*(?:搜索|检索|查询|查|搜)(?:一下)?|联网\s*mcp|"
    r"(?:搜一下|搜一搜|搜索一下|上网搜|上网查|搜网络|查网络)(?:下|一下)?|"
    r"web\s*search|search\s+(?:the\s+)?web|mcp\s*(?:搜索|检索|查|搜)|"
    r"(?:必须|强制|只走|只用)\s*(?:联网|搜索|检索|上网|mcp)|"
    r"最新\s*(?:数据|跑分|行情|报价|价格)|实时\s*(?:数据|跑分|行情|报价|价格)",
    re.I,
)
_KIND_PREFIX_RE = re.compile(
    r"^(?:手机\s*soc|手机soc|手机芯片|手机处理器|移动芯片|移动处理器|跨平台|\bcross\b|\bsoc\b|\bcpu\b|\bgpu\b|显卡|独显)"
    r"\s*[：:，,、\-—]*\s*",
    re.I,
)
_LEAD_VERB_RE = re.compile(
    r"^(?:请|帮我|麻烦|我想|想|给我|看看|看下|问下|问一下|查一下|测一下)?\s*"
    r"(?:对比|比较|compare|比一比|比一下)\s*",
    re.I,
)
_SPLIT_RE = re.compile(r"\s*(?:vs\.?|和|与|及|跟|、|，|,|;|；|\+|＋|对比)\s*", re.I)
_QUALIFIER_SPLIT_RE = re.compile(
    r"\s+(?:单核|多核|跑分|性能|参数|差距|区别|怎么样|怎么选|如何|多少|吗|呢|请|帮我)",
    re.I,
)
_TAIL_RE = re.compile(
    r"\s*(?:的)?(?:单核多核|单核|多核|跑分|性能|参数|差距|区别|差多少分?|差多少|怎么样|怎么选|如何|"
    r"哪个更好?|哪个强|谁更强?|谁好|谁强|多少分?|吗|呢|啊|呀|对比|比较|一下)\s*[？?！!。.~～]*$",
    re.I,
)
_KIND_TOKENS = {"手机soc", "soc", "cpu", "gpu", "显卡", "独显", "跨平台", "cross", "手机芯片", "移动芯片"}
_HELP_RE = re.compile(r"^(?:你好|hi|hello|帮助|help|怎么用|能做什么|你能做什么|使用说明)[\s？?！!。]*$", re.I)

LLM_PARSE_SYSTEM = """你是 P3F 硬件跑分助手的意图解析器。只输出一个 JSON 对象，不要解释。
JSON 字段：
{"action":"compare|single|unknown","products":["产品规范名"],"kind":"cpu|gpu|soc|cross|null",
 "scene":"time_spy|steel_nomad|steel_nomad_light|speed_way|port_royal|wild_life|solar_bay|fire_strike|null",
 "metric":"overall|graphics|cpu|null","refresh":true|false}
规则：
- 口语型号缩写必须展开为官方名称：8EE6 → Snapdragon 8 Elite Extreme Gen 6；8E5 → Snapdragon 8 Elite Gen 5；
  9800X3D → Ryzen 7 9800X3D；285K → Core Ultra 9 285K；265K → Core Ultra 7 265K；
  9800X3D 这类桌面 CPU 不要加去别的品牌前缀，按官方写法输出。
- 用户只提到一个产品：action=single，products 只有一个。
- 用户要对比、问谁强、问差距：action=compare，products 两个或更多。
- 手机 / 手机Soc / 移动芯片 → kind=soc；显卡 / GPU → gpu；桌面 CPU → cpu；CPU 和手机芯片混比 → cross。
- 没提具体产品：action=unknown，products 留空数组。
- 不确定的字段填 null，不要编造产品。"""


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text or "")).strip()


def _kind_from_token(token: str) -> str:
    low = token.lower()
    if "跨平台" in token or "cross" in low:
        return "cross"
    if "soc" in low or "手机" in token or "移动" in token:
        return "soc"
    if "gpu" in low or "显卡" in token or "独显" in token:
        return "gpu"
    return "cpu"


def _clean_part(part: str) -> str:
    part = part.strip(" \t\"'“”")
    part = _QUALIFIER_SPLIT_RE.split(part, maxsplit=1)[0].strip()
    for _ in range(4):
        new = _TAIL_RE.sub("", part).strip()
        if new == part:
            break
        part = new
    part = re.sub(r"^(?:对比|比较|和|与|及)\s*", "", part)
    part = re.sub(r"^[的\s]+|[的\s]+$", "", part)
    return part.strip(" \t\"'“”")


def _strip_words(text: str, patterns: list[tuple[str, str]]) -> tuple[str, str | None]:
    found: str | None = None
    for pattern, value in patterns:
        if re.search(pattern, text, re.I):
            if found is None:
                found = value
            text = re.sub(pattern, " ", text, flags=re.I)
    return text, found


def _resolve_names(parts: list[str], kind_hint: str | None) -> tuple[list[str], str | None, str | None]:
    """返回 (规范显示名列表, 最终品类, 错误信息)。"""
    hint = None if kind_hint == "cross" else kind_hint
    try:
        resolved = [resolve(canonical_name(p), kind=hint) for p in parts]
    except ValueError as exc:
        return parts, kind_hint, str(exc)
    names = [p.display_name for p in resolved]
    kinds = {p.kind for p in resolved}
    if len(kinds) > 1 and "gpu" in kinds:
        return names, "cross", "不能跨品类对比：GPU 只能与 GPU 比；CPU / SoC 之间可跨平台比 Geekbench 6"
    return names, ("cross" if len(kinds) > 1 else kinds.pop()), None


def detect_strict_search(message: str) -> bool:
    """是否明确要求严格搜索 / 网上搜索 / 联网检索。"""
    return bool(_STRICT_SEARCH_RE.search(_norm(message)))


def parse_rules(message: str) -> dict[str, Any]:
    """纯规则解析。返回 mode=compare|single|unknown + names/kind/scene/metric/refresh/error/source。"""
    raw = _norm(message)
    text = raw
    strict_search = detect_strict_search(raw)
    refresh = strict_search or bool(_REFRESH_RE.search(text))
    if strict_search:
        text = _STRICT_SEARCH_RE.sub(" ", text)
        text = re.sub(r"^(?:请|帮我|麻烦|我想|想|给我)\s*", "", text).strip()
        text = re.sub(r"[，,;；]\s*$", "", text).strip()
    if refresh:
        text = _REFRESH_RE.sub(" ", text)

    text, scene = _strip_words(text, SCENE_WORDS)
    text, metric = _strip_words(text, METRIC_WORDS)

    # 去掉中文口语里的前导查询动词（“查一下 265K”“帮我看看 285K”）
    text = re.sub(
        r"^(?:请|帮我|麻烦|我想|想|给我)?\s*"
        r"(?:查一下|查下|查查|看看|看下|测一下|测测|测下|问一下|问下|搜一下|找一下|了解一下|介绍一下)\s*",
        "", text,
    ).strip()
    text = _LEAD_VERB_RE.sub("", text).strip()

    kind_hint: str | None = None
    prefix = _KIND_PREFIX_RE.match(text)
    if prefix:
        kind_hint = _kind_from_token(prefix.group(0))
        text = text[prefix.end():]
    else:
        # 句尾/句中单独出现的品类词（“8EE6和8E5 手机SoC对比”）
        m = re.search(r"\s(?:手机\s*soc|手机soc|手机芯片|mobile\s*soc|soc|跨平台)(?=\s|$)", text, re.I)
        if m:
            kind_hint = _kind_from_token(m.group(0))
            text = (text[:m.start()] + " " + text[m.end():]).strip()

    text = re.sub(r"^(?:一下|下)\s*", "", text).strip()
    parts_raw = _SPLIT_RE.split(text) if text else []
    parts: list[str] = []
    for part in parts_raw:
        cleaned = _clean_part(part)
        if not cleaned or cleaned.lower() in _KIND_TOKENS:
            continue
        if cleaned not in parts:
            parts.append(cleaned)

    base = {"mode": "unknown", "names": [], "kind": kind_hint, "scene": scene,
            "metric": metric, "refresh": refresh, "strict_search": strict_search,
            "source": "rules", "error": None}
    if not parts:
        base["error"] = "没识别到产品名，例如：对比 AMD Ryzen 7 9800X3D 和 Intel Core Ultra 9 285K"
        return base
    if len(parts) == 1:
        names, kind, err = _resolve_names(parts, kind_hint)
        base.update({"mode": "single" if not err else "unknown",
                     "names": names if not err else [], "kind": kind, "error": err})
        return base

    names, kind, err = _resolve_names(parts, kind_hint)
    base.update({"mode": "compare" if not err else "unknown",
                 "names": names if not err else [], "kind": kind, "error": err})
    return base


def is_help_message(message: str) -> bool:
    return bool(_HELP_RE.match(_norm(message)))


async def llm_parse(message: str, llm) -> dict[str, Any] | None:
    if llm is None or not getattr(llm, "available", False):
        return None
    data = await llm.chat_json(LLM_PARSE_SYSTEM, _norm(message))
    if not isinstance(data, dict):
        return None
    action = str(data.get("action") or "unknown")
    products = [str(x).strip() for x in (data.get("products") or []) if str(x).strip()]
    kind = data.get("kind") if data.get("kind") in ("cpu", "gpu", "soc", "cross") else None
    scene = data.get("scene") if data.get("scene") in {v for _, v in SCENE_WORDS} else None
    metric = data.get("metric") if data.get("metric") in ("overall", "graphics", "cpu") else None
    refresh = bool(data.get("refresh") or detect_strict_search(message))
    if not products:
        return None
    names, final_kind, err = _resolve_names(products, kind)
    if err:
        return None
    if action == "single" or (len(names) == 1 and action != "compare"):
        mode = "single"
    elif len(names) >= 2:
        mode = "compare"
    else:
        return None
    return {"mode": mode, "names": names, "kind": final_kind or kind, "scene": scene,
            "metric": metric, "refresh": refresh,
            "strict_search": detect_strict_search(message),
            "source": "llm", "error": None}


async def understand_message(message: str, llm=None) -> dict[str, Any]:
    """规则解析 → 失败时 LLM 兜底；都失败则返回规则错误信息。"""
    intent = parse_rules(message)
    if intent["mode"] in ("compare", "single") and not intent.get("error"):
        return intent
    llm_intent = await llm_parse(message, llm)
    if llm_intent:
        return llm_intent
    return intent