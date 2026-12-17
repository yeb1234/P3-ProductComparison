"""ORM：产品 / 别名 / 事实(EAV) / 对比缓存 / 证据 / trace。"""
from __future__ import annotations

from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (BigInteger, Boolean, Date, DateTime, Float, ForeignKey, Index,
                        Integer, String, Text, UniqueConstraint, func)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.config import settings


class Base(DeclarativeBase):
    pass


class Product(Base):
    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String(120), primary_key=True)      # amd|ryzen-7-9800x3d
    kind: Mapped[str] = mapped_column(String(20), nullable=False)        # cpu | gpu | soc
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    vendor: Mapped[str | None] = mapped_column(String(80))
    released_at: Mapped[date | None] = mapped_column(Date)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(settings.EMBED_DIM), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProductAlias(Base):
    __tablename__ = "product_aliases"

    alias: Mapped[str] = mapped_column(String(200), primary_key=True)    # 归一后的别名
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20), default="alias")


class Evidence(Base):
    __tablename__ = "evidence"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    url: Mapped[str] = mapped_column(Text, default="", index=True)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True)
    provider: Mapped[str] = mapped_column(String(30), default="deepseek")
    query: Mapped[str] = mapped_column(Text, default="")
    raw_content: Mapped[str] = mapped_column(Text, default="")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProductFact(Base):
    """EAV 事实：一个字段可以有多条（多源 / 多版本），选定值由 is_chosen 标记。"""
    __tablename__ = "product_facts"
    __table_args__ = (
        UniqueConstraint("product_id", "field", "source_url", "value_raw", name="uq_fact"),
        Index("ix_fact_product_field", "product_id", "field"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    field: Mapped[str] = mapped_column(String(80), nullable=False)       # bench.gb6.single 等
    value_num: Mapped[float | None] = mapped_column(Float)
    value_raw: Mapped[str] = mapped_column(Text, default="")
    unit: Mapped[str] = mapped_column(String(30), default="")
    method: Mapped[str] = mapped_column(String(20), default="rule")      # rule|llm|manual|import
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    source_tier: Mapped[int] = mapped_column(Integer, default=3)         # 1官方 2专业库 3聚合 4社区
    source_url: Mapped[str] = mapped_column(Text, default="")
    evidence_span: Mapped[str] = mapped_column(Text, default="")
    extractor: Mapped[str] = mapped_column(String(40), default="")
    is_chosen: Mapped[bool] = mapped_column(Boolean, default=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Comparison(Base):
    __tablename__ = "comparisons"

    cache_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))
    product_ids: Mapped[list] = mapped_column(JSONB)
    result: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class RunTrace(Base):
    __tablename__ = "run_traces"

    trace_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSONB)
    latency_ms: Mapped[float] = mapped_column(Float, default=0)
    search_calls: Mapped[int] = mapped_column(Integer, default=0)
    cache_hit: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
