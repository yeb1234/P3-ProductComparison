"""流水线内部的数据结构（与 ORM 解耦，便于单测 / eval 离线跑）。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Fact:
    product_id: str
    field: str
    value_num: float | None
    value_raw: str
    unit: str = ""
    method: str = "rule"          # rule | llm | manual | import
    confidence: float = 0.5
    tier: int = 3                 # 1 官方 2 专业库 3 聚合/媒体 4 社区
    source_url: str = ""
    evidence_span: str = ""
    extractor: str = ""
    query: str = ""
    # ---- 质量治理元数据（可选，保持旧构造方式兼容）----
    retrieved_at: datetime | str | None = None   # 抓取/复核时间，用于新鲜度判定
    source_confidence: float | None = None       # 抽取器原始置信度（校准前）
    quality_flags: list[str] = field(default_factory=list)
    precalibrated: bool = False                  # True = confidence 已含冲突/异常校准（从 PG 读回）

    @property
    def key(self) -> tuple[str, str, str, str]:
        return (self.product_id, self.field, self.source_url, self.value_raw)


@dataclass
class Source:
    title: str
    url: str
    content: str
    provider: str = "deepseek"
    score: float | None = None


@dataclass
class ResolvedProduct:
    id: str
    display_name: str
    vendor: str
    kind: str
    variant: str = ""             # desktop | laptop | ""（未知）
    aliases: list[str] = field(default_factory=list)


@dataclass
class Conflict:
    product_id: str
    field: str
    chosen: float | None
    candidates: list[dict]
    severity: str = "low"          # low | medium | high
    spread_pct: float = 0.0        # 最大相对差异（0.25 = 25%）
