"""请求/响应模型。"""
from __future__ import annotations

from pydantic import BaseModel, Field


class ScanRequest(BaseModel):
    products: list[str] = Field(min_length=2, max_length=8)
    kind: str | None = None          # cpu | gpu | soc；留空按名称判断
    scene: str | None = None         # 3DMark 场景，留空自动找公共场景
    metric: str | None = None        # 3DMark 口径：overall / graphics / cpu；留空自动
    refresh: bool = False            # 忽略库内已有事实，强制重搜


class FactIn(BaseModel):
    field: str
    value: float
    unit: str = ""
    source_url: str = ""
    source_tier: int = 3
    confidence: float = 0.9
    evidence_span: str = ""


class ManualFactsRequest(BaseModel):
    facts: list[FactIn]
    replace: bool = False


class FillRequest(BaseModel):
    """批量探测：1–8 个产品名，走搜索事实补足图并入库。"""
    products: list[str] = Field(min_length=1, max_length=8)
    kind: str | None = None
    scenes: list[str] = Field(default_factory=lambda: ["time_spy", "steel_nomad"])
    refresh: bool = False
