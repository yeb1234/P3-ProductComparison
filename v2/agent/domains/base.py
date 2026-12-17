"""领域模型抽象：电子产品 / 汽车共用同一套字段、维度与评分骨架。

设计要点：
1. 字段命名带域前缀（bench.gb6.single、auto.wheelbase_mm），EAV 表不为品类改表结构；
2. 每个品类是一份 profile（字段规格 + 评分维度），换品类只加 profile，不动流水线；
3. 基准族（Geekbench / 3DMark）带"可比性守卫"：3DMark 必须同场景才可横向比。
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class FieldSpec:
    key: str
    label: str
    unit: str = ""
    lo: float | None = None          # 合理区间，越界直接判为解析错误
    hi: float | None = None
    direction: str = "higher"        # higher / lower（lower 表示越小越好）
    display: bool = True             # 是否进对比表


@dataclass(frozen=True)
class Dimension:
    """一个评分维度：按权重把若干字段归一后加权；或算一个比值（如每瓦性能）。"""
    name: str
    terms: tuple[tuple[str, float], ...] = ()   # (字段, 权重)
    ratio: tuple[str, str] | None = None        # (分子, 分母)，算比值后越高越好
    note: str = ""


@dataclass
class DomainProfile:
    key: str
    label: str
    kinds: dict[str, str]                      # kind -> 中文名
    fields: dict[str, FieldSpec]
    dimensions: dict[str, list[Dimension]]     # kind -> 维度列表
    wildcards: dict[str, FieldSpec] = field(default_factory=dict)  # 前缀 -> 规格
    scene_param: str | None = None             # 需要"同场景"守卫的字段前缀

    def spec_for(self, field_key: str) -> FieldSpec | None:
        if field_key in self.fields:
            return self.fields[field_key]
        for prefix, spec in self.wildcards.items():
            if field_key.startswith(prefix):
                return FieldSpec(
                    key=field_key, label=f"{spec.label} · {field_key[len(prefix):].replace('_', ' ')}",
                    unit=spec.unit, lo=spec.lo, hi=spec.hi, direction=spec.direction,
                )
        return None

    def all_field_keys(self, kind: str) -> list[str]:
        return [k for k, s in self.fields.items() if s.display]
