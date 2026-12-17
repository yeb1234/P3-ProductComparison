"""产品画像向量：用于"和它差不多的"检索（pgvector cosine）。

没配 key 时静默跳过——向量是增强能力，不是主链路依赖。
"""
from __future__ import annotations

import asyncio
import logging

import httpx

logger = logging.getLogger(__name__)


class Embedder:
    def __init__(self, base_url: str, api_key: str, model: str, dim: int = 1024,
                 enabled: bool = True, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.dim = dim
        self.enabled = bool(enabled and api_key and base_url and model)
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None
        self._loop = None

    @property
    def available(self) -> bool:
        return self.enabled

    def _http(self) -> httpx.AsyncClient:
        """复用连接池；并发批量 embedding 共享 TLS 会话。"""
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

    async def embed(self, text: str) -> list[float] | None:
        if not self.available or not text.strip():
            return None
        try:
            resp = await self._http().post(
                f"{self.base_url}/embeddings",
                json={"model": self.model, "input": text[:8000]},
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=self.timeout,
            )
            if resp.status_code >= 400:
                logger.warning("[embed] HTTP %s: %s", resp.status_code, resp.text[:160])
                return None
            vector = resp.json()["data"][0]["embedding"]
            return vector if len(vector) == self.dim else None
        except Exception as e:  # noqa: BLE001
            logger.warning("[embed] %s: %s", type(e).__name__, str(e)[:160])
            return None

    async def embed_product(self, display_name: str, kind: str, facts: dict[str, float]) -> list[float] | None:
        parts = [f"{display_name}（{kind}）"]
        labels = {
            "bench.gb6.single": "Geekbench 6 单核",
            "bench.gb6.multi": "Geekbench 6 多核",
            "spec.tdp_w": "功耗(W)",
            "spec.node_nm": "制程(nm)",
            "spec.vram_gb": "显存(GB)",
        }
        for field, value in facts.items():
            label = labels.get(field)
            if not label and field.startswith("bench.3dmark."):
                label = "3DMark " + field.split(".")[-1].replace("_", " ")
            if label:
                parts.append(f"{label} {value:g}")
        return await self.embed("；".join(parts))
