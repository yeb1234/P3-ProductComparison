"""DeepSeek V4.1 Flash 模型内置搜索 provider。

搜索不再由客户端直接打搜索引擎，而是把 `deepseek_web_search` 声明给模型，
由服务端完成检索，再把 `server_tool_calls[].calls[].sources` 归一成 Source。
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass, field

import httpx

from agent.types import Source

logger = logging.getLogger(__name__)

AUTHORITATIVE_SITES = (
    "geekbench.com", "benchmarks.ul.com", "techpowerup.com", "notebookcheck.net",
    "nvidia.com", "amd.com", "intel.com", "apple.com", "qualcomm.com",
)


@dataclass
class SearchOutcome:
    sources: list[Source] = field(default_factory=list)
    queries: list[str] = field(default_factory=list)
    searched: bool = False
    raw: dict = field(default_factory=dict)
    answer: str = ""


class DeepSeekWebProvider:
    name = "deepseek"

    def __init__(self, api_key: str, base_url: str = "https://api.deepseek.com",
                 model: str = "deepseek-flash", timeout: float = 90.0,
                 retries: int = 1):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.retries = retries
        self._client: httpx.AsyncClient | None = None
        self._loop = None

    @property
    def available(self) -> bool:
        return bool(self.api_key and self.base_url and self.model)

    def _http(self) -> httpx.AsyncClient:
        """复用一个 AsyncClient，避免每次搜索都重新做 DNS/TLS 握手。"""
        loop = asyncio.get_running_loop()
        if self._client is None or self._client.is_closed or self._loop is not loop:
            self._client = httpx.AsyncClient(
                timeout=self.timeout,
                limits=httpx.Limits(max_keepalive_connections=5, max_connections=10),
            )
            self._loop = loop
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
        self._client = None
        self._loop = None

    async def search(self, query: str, *, max_results: int = 5,
                     domains: list[str] | None = None) -> list[Source]:
        outcome = await self.search_with_meta(query, max_results=max_results, domains=domains)
        return outcome.sources

    async def search_with_meta(self, query: str, *, max_results: int = 5,
                               domains: list[str] | None = None) -> SearchOutcome:
        """让模型自己联网搜索，客户端只消费结构化 sources。

        注意：`deepseek_web_search` 不支持 allowed_domains 参数；把站点偏好写进
        prompt，而不是 tools 参数，否则官方接口会直接 400。
        """
        if not self.available:
            return SearchOutcome()
        site_hint = "、".join(domains or AUTHORITATIVE_SITES[:6])
        system = (
            "你是联网检索执行器，不是问答助手。必须调用 deepseek_web_search 搜索给定查询；"
            "不要凭记忆回答，不要编造结果。优先权威站点："
            f"{site_hint}。只需要完成搜索，不要展开分析。"
        )
        payload = {
            "model": self.model,
            "thinking": {"type": "disabled"},
            "tools": [{"type": "deepseek_web_search"}, {"type": "deepseek_read_url"}],
            "temperature": 0.0,
            "max_tokens": 200,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": query},
            ],
        }
        data = await self._post(payload)
        if not data:
            return SearchOutcome()
        message = ((data.get("choices") or [{}])[0].get("message") or {})
        sources: list[Source] = []
        queries: list[str] = []
        for step in message.get("server_tool_calls") or []:
            for call in step.get("calls") or []:
                if call.get("status") != "completed":
                    continue
                action = call.get("action") or {}
                raw_queries = action.get("queries") or []
                if isinstance(raw_queries, str):
                    raw_queries = [raw_queries]
                queries.extend(str(q) for q in raw_queries if q)
                for item in call.get("sources") or []:
                    url = str(item.get("url") or "")
                    snippet = str(item.get("snippet") or item.get("summary") or "")
                    if not url or not snippet:
                        continue
                    sources.append(Source(
                        title=str(item.get("title") or ""), url=url,
                        content=snippet, provider=self.name,
                        score=item.get("authority") if isinstance(item.get("authority"), (int, float)) else None,
                    ))
        # 去重：同一 URL 可能被多轮查询命中，保留更长的摘要。
        deduped: dict[str, Source] = {}
        for src in sources:
            if src.url not in deduped or len(src.content) > len(deduped[src.url].content):
                deduped[src.url] = src
        return SearchOutcome(sources=list(deduped.values())[:max_results],
                             queries=queries, searched=bool(queries or sources), raw=data)

    async def answer_with_meta(self, query: str, *, max_results: int = 6) -> SearchOutcome:
        """通用联网问答：必须调用 deepseek_web_search 检索后回答，供聊天兜底使用。

        与严格入库链路不同：这里只返回回答 + 来源，不写 P3 PG 事实表，避免把
        未按字段校验的联网摘要污染严格信源库。
        """
        if not self.available:
            return SearchOutcome()
        system = (
            "你是 P3 数码硬件问答助手。现在必须调用 deepseek_web_search 联网检索后再回答；"
            "不要只凭记忆回答，不要编造数字或来源。用中文简洁回答，涉及跑分/规格时只写"
            "检索到的内容并注明来源站点；找不到就明确说没查到。不要输出 JSON 或 markdown 表格。"
        )
        payload = {
            "model": self.model,
            "thinking": {"type": "disabled"},
            "tools": [{"type": "deepseek_web_search"}, {"type": "deepseek_read_url"}],
            "temperature": 0.2,
            "max_tokens": 800,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": query},
            ],
        }
        data = await self._post(payload)
        if not data:
            return SearchOutcome()
        message = ((data.get("choices") or [{}])[0].get("message") or {})
        outcome = self._outcome_from_message(message)
        outcome.answer = str(message.get("content") or "").strip()
        outcome.sources = outcome.sources[:max_results]
        return outcome

    async def extract_facts(self, product_name: str, fields: list[str],
                            *, existing: dict[str, float] | None = None,
                            kind: str = "cpu", scene_hint: str = "",
                            variant: str = "") -> tuple[list[dict], SearchOutcome]:
        """搜索 + 事实补足：一次模型调用完成检索和 JSON 事实抽取。

        模型返回的 facts 只作为候选，调用方仍须用 profile 的区间校验和 fuse 规则。
        """
        if not self.available:
            return [], SearchOutcome()
        allowed = "\n".join(f"- {f}" for f in fields) or "- （无）"
        known = json.dumps(existing or {}, ensure_ascii=False)
        variant_hint = {
            "desktop": "桌面版：排除笔记本 / 移动版 / Max-Q 评测页。",
            "laptop": "笔记本/移动版：排除桌面版评测页；同名桌面型号的分数不能混用。",
        }.get(variant, "未标注变体：优先使用明确标注桌面或笔记本的页面。")
        system = (
            "你是数码产品事实抽取器。必须先调用 deepseek_web_search 联网核实，"
            "只输出一个 JSON 对象，不要 markdown 代码块，不要解释。格式："
            '{"facts":[{"field":"bench.gb6.single","value":3295,'
            '"source_url":"https://...","evidence":"原文中支撑该数值的短句"}]}。'
            "来源硬规则：bench.gb6.* 只采用 browser.geekbench.com 的 v6 CPU 结果页；"
            "bench.3dmark.* 只采用 3dmark.com 或 benchmarks.ul.com；"
            "spec.* 只采用厂商官网、techpowerup.com、notebookcheck.net 的规格页。"
            "只能使用给定字段；value 必须是数字；找不到或不确定的字段不要输出。"
            "不要把其他产品的分数当成目标产品的分数；对比文章里的竞品数据必须排除。"
            f"变体规则：{variant_hint}"
        )
        user = (
            f"产品：{product_name}\n品类：{kind}\n变体：{variant or '未知'}\n"
            f"3DMark 场景提示：{scene_hint or 'time_spy / steel_nomad'}\n"
            f"已有事实（不要覆盖）：{known}\n需要补足的字段：\n{allowed}"
        )
        payload = {
            "model": self.model,
            "thinking": {"type": "disabled"},
            "tools": [{"type": "deepseek_web_search"}, {"type": "deepseek_read_url"}],
            "temperature": 0.0,
            "max_tokens": 1200,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        data = await self._post(payload)
        if not data:
            return [], SearchOutcome()
        message = ((data.get("choices") or [{}])[0].get("message") or {})
        outcome = self._outcome_from_message(message)
        facts = self._parse_fact_json(message.get("content") or "")
        return facts, outcome

    def _outcome_from_message(self, message: dict) -> SearchOutcome:
        sources: list[Source] = []
        queries: list[str] = []
        for step in message.get("server_tool_calls") or []:
            for call in step.get("calls") or []:
                if call.get("status") != "completed":
                    continue
                action = call.get("action") or {}
                raw_queries = action.get("queries") or []
                if isinstance(raw_queries, str):
                    raw_queries = [raw_queries]
                queries.extend(str(q) for q in raw_queries if q)
                for item in call.get("sources") or []:
                    url = str(item.get("url") or "")
                    snippet = str(item.get("snippet") or item.get("summary") or "")
                    if url and snippet:
                        sources.append(Source(
                            title=str(item.get("title") or ""), url=url, content=snippet,
                            provider=self.name,
                            score=item.get("authority") if isinstance(item.get("authority"), (int, float)) else None,
                        ))
        return SearchOutcome(sources=sources, queries=queries,
                             searched=bool(queries or sources), raw=message)

    @staticmethod
    def _parse_fact_json(text: str) -> list[dict]:
        if not text:
            return []
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return []
        try:
            data = json.loads(match.group())
        except json.JSONDecodeError:
            return []
        rows = data.get("facts") if isinstance(data, dict) else None
        return rows if isinstance(rows, list) else []

    async def _post(self, payload: dict) -> dict | None:
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        for attempt in range(self.retries + 1):
            if attempt:
                await asyncio.sleep(0.6 * attempt)
            try:
                resp = await self._http().post(
                    f"{self.base_url}/chat/completions", json=payload, headers=headers,
                    timeout=self.timeout,
                )
                if resp.status_code == 429 or resp.status_code >= 500:
                    logger.warning("[deepseek] HTTP %s, retry", resp.status_code)
                    continue
                if resp.status_code >= 400:
                    logger.warning("[deepseek] HTTP %s: %s", resp.status_code, resp.text[:200])
                    return None
                return resp.json()
            except (httpx.TimeoutException, httpx.HTTPError) as e:
                logger.warning("[deepseek] %s: %s", type(e).__name__, str(e)[:120])
                continue
        return None


def content_hash(text: str) -> str:
    import hashlib
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()
