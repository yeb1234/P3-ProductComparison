"""Redis 存取层：L2 扫描缓存 / 聊天会话上下文 / 最近运行记录。

Redis 不可用时全部降级为 no-op（返回 None / False），不阻断主流程；
`/api/health` 会暴露 redis 的真实连接状态。
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any

import redis.asyncio as aioredis

from app.config import settings

logger = logging.getLogger(__name__)


class RedisStore:
    def __init__(self, url: str, enabled: bool = True):
        self.url = url
        self.enabled = enabled
        self._client: aioredis.Redis | None = None
        self.available = False

    # ---- 连接管理 ----
    async def connect(self) -> bool:
        if not self.enabled or not self.url:
            self.available = False
            return False
        try:
            self._client = aioredis.from_url(
                self.url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
            )
            await self._client.ping()
            self.available = True
            logger.info("[redis] connected %s", self.url)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[redis] unavailable: %s", str(exc)[:140])
            self._client = None
            self.available = False
        return self.available

    async def close(self) -> None:
        if self._client is not None:
            try:
                await self._client.aclose()
            except Exception:  # noqa: BLE001
                pass
        self._client = None
        self.available = False

    async def ping(self) -> bool:
        if self._client is None:
            return await self.connect()
        try:
            await self._client.ping()
            self.available = True
            return True
        except Exception:  # noqa: BLE001
            self.available = False
            return False

    # ---- JSON 基础存取 ----
    async def get_json(self, key: str) -> Any | None:
        if not self.available or self._client is None:
            return None
        try:
            raw = await self._client.get(key)
            return json.loads(raw) if raw else None
        except Exception as exc:  # noqa: BLE001
            logger.warning("[redis] get %s failed: %s", key, str(exc)[:100])
            return None

    async def set_json(self, key: str, value: Any, ttl: int | None = None) -> bool:
        if not self.available or self._client is None:
            return False
        try:
            data = json.dumps(value, ensure_ascii=False, default=str)
            await self._client.set(key, data, ex=ttl)
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("[redis] set %s failed: %s", key, str(exc)[:100])
            return False

    async def delete(self, key: str) -> None:
        if not self.available or self._client is None:
            return
        try:
            await self._client.delete(key)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[redis] delete %s failed: %s", key, str(exc)[:100])

    # ---- 最近运行记录（列表，头部最新）----
    async def push_recent(self, entry: dict, max_items: int = 20) -> None:
        if not self.available or self._client is None:
            return
        try:
            key = "p3:recent"
            # 一次 pipeline 往返完成 push + 截断 + TTL，减少 Redis RTT
            pipe = self._client.pipeline(transaction=False)
            pipe.lpush(key, json.dumps(entry, ensure_ascii=False, default=str))
            pipe.ltrim(key, 0, max(max_items - 1, 0))
            pipe.expire(key, 7 * 86400)
            await pipe.execute()
        except Exception as exc:  # noqa: BLE001
            logger.warning("[redis] recent push failed: %s", str(exc)[:100])

    async def list_recent(self, limit: int = 20) -> list[dict]:
        if not self.available or self._client is None:
            return []
        try:
            rows = await self._client.lrange("p3:recent", 0, max(limit - 1, 0))
            out: list[dict] = []
            for row in rows:
                try:
                    out.append(json.loads(row))
                except Exception:  # noqa: BLE001
                    continue
            return out
        except Exception as exc:  # noqa: BLE001
            logger.warning("[redis] recent list failed: %s", str(exc)[:100])
            return []

    # ---- 聊天会话上下文 ----
    async def get_chat_state(self, session_id: str) -> dict:
        if not session_id:
            return {}
        data = await self.get_json(f"p3:chat:{session_id}")
        return data if isinstance(data, dict) else {}

    async def save_chat_state(self, session_id: str, state: dict, ttl: int = 86400) -> None:
        if not session_id:
            return
        payload = dict(state)
        payload["updated_at"] = time.time()
        await self.set_json(f"p3:chat:{session_id}", payload, ttl)

    async def reset_chat_state(self, session_id: str) -> None:
        await self.delete(f"p3:chat:{session_id}")


cache = RedisStore(settings.REDIS_URL, settings.REDIS_ENABLED)