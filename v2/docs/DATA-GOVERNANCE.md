# 数据治理与严格信源规则（quality-v1）

> 最后核对：2026-12-17 · 实现：`agent/quality.py`、`backend/app/routers/catalog.py`、`backend/app/services/scan_service.py`
> 对外契约：`GET /api/catalog/products/{id}` 与 `POST /api/catalog/extract` 的 `verified` 字段即本文件定义的严格信源集合。

## 1. 数据分层

| 层 | 存储 | 说明 |
|---|---|---|
| 产品实体 | `products` | 稳定 ID（如 `amd\|ryzen-7-9800x3d`）、品类、variant、别名元数据、1024 维画像向量 |
| 证据快照 | `evidence` | 按 `content_hash` 存原文 `raw_content`、URL、provider、query、抓取时间，可离线回放与审计 |
| 事实候选 | `product_facts` | 同一 `product_id + field` 可保留多条候选；`is_chosen=true` 表示当前选定值；永不静默覆盖历史候选 |
| 质量审计 | 运行时计算 | `quality.py` 对选定事实动态计算新鲜度、校准置信度、异常 flags、冲突与 `verified`（写入响应，不单独建表） |
| 对比结果 | `comparisons` | 扫描结果持久化与 PG 缓存；`expires_at` 过期后不在缓存回查中使用 |

## 2. 字段口径与来源分层

- 字段命名：`bench.*` 为跑分（如 `bench.gb6.single`、`bench.gb6.multi`、`bench.3dmark.<scene>.<metric>`、`bench.antutu.v10/v11`）；`spec.*` 为规格（如 `spec.tdp_w`、`spec.cores`、`spec.threads`、`spec.vram_gb`、`spec.node_nm`）。
- 来源层级 `source_tier`：`1` 官方、`2` 专业数据库/权威评测库、`3` 聚合站、`4` 社区/论坛。
- 抽取方法 `method`：`rule`（规则抽取）、`llm`（LLM 兜底，必须回抄 `evidence_span`）、`manual`（人工校正）、`import`（历史导入）。
- 3DMark 以场景 + 口径为一等维度：`bench.3dmark.time_spy.{overall|graphics|cpu}`、`bench.3dmark.steel_nomad.*` 等；跨场景不出综合分。视频字幕源（YouTube/B 站等）整源排除；笔记本/桌面 variant 分开建档。

## 3. 新鲜度窗口（天）

| 配置项 | 默认 | 含义 |
|---|---|---|
| `FACT_BENCH_FRESH_DAYS` | 120 | 跑分类事实 `fresh` 上限 |
| `FACT_BENCH_MAX_AGE_DAYS` | 365 | 跑分类事实最大可接受年龄，超过即 `stale` |
| `FACT_SPEC_FRESH_DAYS` | 365 | 规格类事实 `fresh` 上限 |
| `FACT_SPEC_MAX_AGE_DAYS` | 730 | 规格类事实最大可接受年龄，超过即 `stale` |

状态与置信度：

- `fresh`（score 1.0）：`age ≤ fresh_days`；
- `aging`（score 0.85）：`fresh_days < age ≤ max_age_days`；
- `stale`（score 0.55）：`age > max_age_days` —— **一票否决，不进入严格信源**；
- `unknown`（score 0.7 衰减；按 `is_field_fresh_enough` 允许进入 verified 判定，但校准置信度乘以新鲜度因子）。
- 校准置信度：`effective_confidence = clamp(stored_confidence × (0.75 + 0.25 × freshness_score))`（`unknown` 时 score 取 0.7），误差/冲突另有衰减系数（见 `quality.py`）。

## 4. 异常 / 常理检查（sanity flags）

以下任一 flag 命中即对 `verified` 一票否决（需人工复核或修正数据）：

| 代码 | 级别 | 触发条件（摘要） |
|---|---|---|
| `OUT_OF_RANGE` | high | 字段值超出品类注册表定义的合理区间 `[lo, hi]` |
| `THREADS_LT_CORES` | high | `spec.threads < spec.cores` |
| `THREADS_TOO_HIGH` | medium | 线程数 > 核心数 × 2.5 |
| `NON_INTEGER_COUNT` | medium | 核心数/线程数非整数 |
| `GB6_MULTI_LE_SINGLE` | high | GB6 多核/单核比值 ≤ 1.05（口径串写） |
| `GB6_MULTI_RATIO_LOW` | medium | GB6 多核/单核比值 < 1.5 |
| `GB6_MULTI_RATIO_HIGH` | high | GB6 多核/单核比值 > 16（疑似单核/多核串写） |
| `3DMARK_GRAPHICS_GT_OVERALL` | medium | 同场景图形分 > 综合分 × 1.8 |
| `ANTUTU_VERSION_INVERSION` | medium | 安兔兔 v11 < v10 × 0.7（疑似版本口径写反） |
| `TDP_LOW_FOR_CORES` | medium | 核心数 ≥ 32 且 `spec.tdp_w < 15` |

## 5. 冲突与历史偏离

- **同字段候选冲突**：已选值与任一未选候选相对偏差 > 5% 即记录冲突；`spread`（极差 / 最大值）分级：`low ≤ 15%`、`medium 15–35%`、`high > 35%`。
- **高严重度冲突封禁**：`severity=high` 且竞争候选存在 `tier ≤ 2` 时，对该字段追加 `CONFLICT_HIGH` flag，**暂停 `verified` 资格**。
- **历史偏离保护（`HISTORICAL_DIVERGENCE`）**：新值与库内未过期旧值偏差超过品类阈值（默认跑分 35%、规格等按 `HISTORY_DIFF_THRESHOLD`）时，拒绝覆盖旧值并产出 `medium` 异常记录，需人工复核（新值不入选/不进入严格信源）。

## 6. 严格信源（`verified`）判定规则

对某产品每条 `is_chosen=true` 且 `value_num` 非空的事实，必须同时满足：

1. `freshness_status != "stale"`；
2. 无任何异常 flags（`flags == []`，含 `CONFLICT_HIGH`）；
3. 满足下列之一：
   - `method == "manual"`（人工校正；**仍受新鲜度与异常 flags 约束**，但不要求 tier / URL / span）；
   - 自动抽取：`source_tier ≤ VERIFIED_MAX_TIER`（默认 2）且 `effective_confidence ≥ VERIFIED_MIN_CONFIDENCE`（默认 0.7）且 `source_url` 非空且 `evidence_span` 非空。

`GET /api/catalog/products/{id}` 返回的 `verified_rule` 会附带本次阈值快照。`/api/catalog/extract` 默认 `verified_only=true`：

- 仅返回通过上述规则的字段；
- 请求的 `fields` 中取不到的字段显式列在 `missing: [{product_id, field}]`，**不用其他口径/未验证候选取代填位**；
- 库内不存在的产品列在 `missing_products`；全部不存在返回 `404`。

## 7. 写入、人工校正与维护职责

- **自动扫描**：`POST /api/scan`、`POST /api/products/fill`、聊天中的产品对比会触发检索/抽取/入库；每次补足受每产品 ≤3 条搜索、最多 8 个产品约束。
- **人工校正**：`POST /api/products/{product_id}/facts`（`method=manual`，`is_chosen=true`；`replace=true` 会删除该产品既有 facts 后重建，需谨慎）。旧首页兼容接口 `PUT /api/products/{name}/field`、`POST /api/products/{name}/refine` 仍保留，但新集成应优先使用 V2 接口。
- **下游只读**：P4/电商通过 `/api/catalog/*` 或 MCP 只读消费，不写 PG。当前只读是接口约定与网络/部署边界，数据库账号尚未拆分只读角色（见 `SECURITY.md` 缺口）。
- **维护部门职责**：定期检查 `anomalies`（尤其 `HISTORICAL_DIVERGENCE`、`ANTUTU_VERSION_INVERSION`）、过期 `stale_facts` 与 `missing_fields`；需要更新权威数据时优先人工录入附来源/原文，再触发重新扫描与评估。

## 8. 质量版本与验收

- 规则版本：`QUALITY_VERSION=quality-v1`（暴露在 `/api/health` 与对比/目录响应）。
- 单测：`tests/test_quality.py` 覆盖新鲜度、置信度、冲突、异常、严格信源与 read-side 审计；离线 eval：`python -m eval.run_eval` 验证抽取 golden 集（14/14，recall/precision 100%）。
- 任何放宽/调整上述规则的改动都需更新本文件、`CHANGELOG.md` 与测试；破坏性口径变化需新增 ADR。