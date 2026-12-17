"""可选的 OpenAI 兼容 LLM 调用：抽事实兜底 + 结论生成。

默认关闭。关闭/失败时，抽取走规则，结论走模板，不影响落库。
默认走本机 Strata 的 Qwen4（OpenAI 兼容接口，无需 key）；
如切回 DeepSeek 官方，则继续用 thinking disabled 关闭思考。
"""
from __future__ import annotations

import asyncio
import json
import logging
import re

import httpx

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(self, base_url: str, api_key: str, model: str, enabled: bool = False,
                 timeout: float = 60.0, reasoning_effort: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.enabled = bool(enabled and base_url and model)
        self.timeout = timeout
        self.reasoning_effort = reasoning_effort
        self._client: httpx.AsyncClient | None = None
        self._loop = None

    @property
    def available(self) -> bool:
        return self.enabled

    def _http(self) -> httpx.AsyncClient:
        """惰性复用连接池；跨事件循环（测试/重载）时自动重建。"""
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

    async def chat(self, system: str, user: str, temperature: float = 0.2,
                   max_tokens: int = 1200) -> str | None:
        if not self.available:
            return None
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if "deepseek.com" in self.base_url:
            # DeepSeek V4.1 Flash 默认思考模式；事实抽取/结论只要最终文本，
            # 关闭思考避免 max_tokens 被推理内容吃掉。
            payload["thinking"] = {"type": "disabled"}
        elif self.reasoning_effort:
            # Strata / llama.cpp 约定：reasoning_effort=none 即关闭思考，
            # 否则 Qwen4 先把 token 花在 reasoning_content 上，content 为空。
            payload["reasoning_effort"] = self.reasoning_effort
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        try:
            resp = await self._http().post(
                f"{self.base_url}/chat/completions", json=payload,
                headers=headers, timeout=self.timeout,
            )
            if resp.status_code >= 400:
                logger.warning("[llm] HTTP %s: %s", resp.status_code, resp.text[:200])
                return None
            data = resp.json()
            message = data["choices"][0]["message"]
            content = message.get("content")
            if not content and message.get("reasoning_content"):
                logger.warning("[llm] empty content, only reasoning_content returned; "
                               "check reasoning_effort / thinking setting")
            return content
        except Exception as e:  # noqa: BLE001
            logger.warning("[llm] %s: %s", type(e).__name__, str(e)[:160])
            return None

    async def chat_json(self, system: str, user: str) -> dict | None:
        text = await self.chat(system, user, temperature=0.0)
        if not text:
            return None
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            return None