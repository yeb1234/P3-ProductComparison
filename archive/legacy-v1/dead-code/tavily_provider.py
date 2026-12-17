"""Tavily 检索实现：英文/海外权威站点为主，带有限退避与降级。"""
from __future__ import annotations

import asyncio
import hashlib
import logging

import httpx

from agent.types import Source

logger = logging.getLogger(__name__)


class TavilyProvider:
    name = "tavily"

    def __init__(self, api_key: str, base_url: str = "https://api.tavily.com",
                 depth: str = "advanced", timeout: float = 20.0, retries: int = 2):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.depth = depth
        self.timeout = timeout
        self.retries = retries

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    async def search(self, query: str, *, max_results: int = 5,
                     domains: list[str] | None = None) -> list[Source]:
        if not self.available:
            return []
        payload = {
            "query": query,
            "max_results": max(1, min(max_results, 10)),
            "search_depth": self.depth,
            "include_answer": False,
            "include_raw_content": False,
            "topic": "general",
        }
        if domains:
            payload["include_domains"] = domains
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

        for attempt in range(self.retries + 1):
            if attempt:
                await asyncio.sleep(0.5 * 2 ** (attempt - 1))
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.post(f"{self.base_url}/search", json=payload, headers=headers)
                if resp.status_code == 429 or resp.status_code >= 500:
                    continue
                resp.raise_for_status()
                data = resp.json()
                out: list[Source] = []
                for r in data.get("results", []) if isinstance(data, dict) else []:
                    url = str(r.get("url") or "")
                    content = str(r.get("content") or "")
                    if not url or not content:
                        continue
                    out.append(Source(
                        title=str(r.get("title") or ""), url=url, content=content,
                        provider=self.name, score=r.get("score"),
                    ))
                return out
            except (httpx.TimeoutException, httpx.HTTPError) as e:
                logger.warning("[tavily] %s: %s", type(e).__name__, str(e)[:120])
                continue
            except Exception as e:  # noqa: BLE001
                logger.warning("[tavily] 未预期异常 %s: %s", type(e).__name__, str(e)[:120])
                break
        return []


def content_hash(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()
