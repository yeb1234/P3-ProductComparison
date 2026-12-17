# ADR-0002: 事实层用 EAV + 域前缀字段，不扩宽表

## Status
Accepted（已落地）

## Context
v1 是 30 列宽表，10 列从未被填充；一个字段只能存一个值，来源、置信度、原文片段无处可放。
后续要加汽车参数（马力、轴距、零百…），宽表每加品类就要 `ALTER TABLE`。

## Decision
`product_facts` 存 EAV：`(product_id, field, value_num, value_raw, unit, method, source_tier,
confidence, source_url, evidence_span, extractor, is_chosen)`。
字段名带域前缀：`bench.gb6.single` / `bench.3dmark.steel_nomad` / `spec.tdp_w` / `auto.power_hp`。
同一字段的多个候选全部落库，只有 `is_chosen=True` 进评分。

## Consequences

### Positive
- 加品类零表结构变更；
- 多源分歧可见（`conflicts` 直接由未选中的候选生成）；
- 解析器升级后可以离线重放历史 evidence 做回归。

### Negative
- 单表字段多、查询要带 `field` 过滤，索引必须建对（`(product_id, field, is_chosen)`）；
- 读"一张宽表"要应用层拼装，前端拿到的仍是对象，不影响契约。

### Neutral
- 域前缀是约定，不是外键；拼错字段名只能靠测试兜。

## Alternatives Considered
- **继续宽表 + `*_source` 列**：列数爆炸，仍无法多值。
- **每品类一张表**：评分与渲染要分叉，违背"加品类只加 profile"。
- **纯 JSONB**：区间校验和排序都难受。

## References
- `v2/backend/app/db/models.py`
- `v2/agent/domains/base.py`
