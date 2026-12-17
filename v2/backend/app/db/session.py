"""异步数据库会话 + 启动初始化（启用 vector 扩展、建表）。"""
from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.db.models import Base

engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True, echo=False)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)
        # 已有库不会由 create_all 补索引，这里幂等补齐（证据按 URL 回查 / 过期对比清理）
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_evidence_url ON evidence (url)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_comparisons_expires_at ON comparisons (expires_at)"))


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
