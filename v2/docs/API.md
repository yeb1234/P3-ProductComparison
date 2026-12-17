# P3 v2 接口契约（REST + MCP）

> 最后核对：2026-12-17 · 代码以 `v2/backend/app/` 为准
> Base URL（本机）：Web/API `http://127.0.0.1:12303`，API 专用映射 `http://127.0.0.1:12703`；Swagger `/docs`。
> 所有 `/api/*` 同时可从 12303 与 12703 访问；外部调用建议使用 `127.0.0.1:12703`。

## 1. 通用约定

- 请求/响应默认 JSON（UTF-8）；响应体 ≥800B 自动 gzip（取决于客户端 `Accept-Encoding`）。
- 参数校验失败返回 FastAPI 标准 `422`；业务校验失败（如无法解析产品名、产品数量不合法）返回 `400 {"detail": "..."}`；资源不存在返回 `404`。
- 当前无 API 鉴权/限流；`12303` 绑定 `0.0.0.0` 而 `12703/12503/12603/12415` 仅本机监听，安全边界见 [`SECURITY.md`](SECURITY.md)。
- 当前无版本前缀（无 `/v1`）；v2 同时保留 `/api/chat`、`/api/scan/legacy` 等旧首页兼容路径。
- 外部调用计数：`/api/scan`、`/api/scan/legacy`、`/api/chat`（联网分支）、`/api/products/fill`、`/api/products/{name}/refine` 可能触发 DeepSeek 内置搜索（按 token 计费）；只读查询（`/api/catalog/*`、`/api/products`、`/api/domains`、`/api/health` 等）不触发搜索。

## 2. 页面路由（非 API）

| 路径 | 返回 | 说明 |
|---|---|---|
| `GET /`、`/bench`、`/bench/index.html` | 中英混合深色工作台 HTML | 默认首页 |
| `GET /bench/light`、`/bench/light.html` | 中英混合浅色工作台 HTML | |
| `GET /bench/zh`、`/bench/zh.html` | 纯中文深色工作台 HTML | |
| `GET /bench/zh-light`、`/bench/zh-light.html` | 纯中文浅色工作台 HTML | |
| `GET /bench/assets/{filename}` | CSS/JS | 仅允许 `bench.css`、`bench-light.css`、`bench.js`；其余 404；gzip + ETag/Last-Modified + `Cache-Control: public, max-age=31536000, immutable`，支持 304 |
| `GET /old`、`/old/`、`/old/index.html` | 经典 React 首页 HTML | `Cache-Control: public, max-age=300`，ETag/304 |
| `GET /classic` | `307 Location: /old` | 旧书签兼容 |
| `GET /assets/{file}` | 经典版构建静态文件 | 由 FastAPI StaticFiles 提供 |

四页 HTML 响应注入资源版本（`?v=<10位摘要>`），无 `__P3_ASSET_V__` 占位符残留。

## 3. 系统与元数据

### `GET /api/health`

无参数。返回示例：

```json
{
  "status": "ok",
  "service": "P3 v2 · 数码产品跑分对比",
  "version": "2.0.0",
  "schema_version": "2.1",
  "weights_version": "bench-v1.1",
  "redis": "ok",
  "redis_enabled": true,
  "llm_enabled": true,
  "llm_model": "qwen4-35b-a3b-compact",
  "search_model": "deepseek-flash",
  "embed_model": "BAAI/bge-m3",
  "max_products": 8,
  "quality": {
    "version": "quality-v1",
    "thresholds": {"bench_fresh_days": 120, "spec_fresh_days": 365, "bench_max_age_days": 365, "spec_max_age_days": 730},
    "min_confidence": 0.7,
    "max_tier": 2,
    "checks": ["freshness", "confidence", "conflict", "sanity", "historical_divergence"]
  },
  "graphs": {
    "scan": "resolve→cache→fact_fill→scan→persist",
    "chat": "understand→memory→compare|single|web_search|evidence→respond",
    "fact_fill": "resolve→gaps→search_fill→merge"
  }
}
```

> `llm_enabled=true` 只表示配置开关；本地 Qwen4 未加载时，聊天记忆/LLM 解释路径会降级，不代表 `/api/health` 失败。`redis=down` 时服务自动降级为 no-op 缓存。

### `GET /api/domains`

返回品类/profile 元数据（顶层为 profile 键：`electronics`、`auto`；其中 `electronics` 覆盖 `cpu/gpu/soc` kinds）：`label`、`kinds`、`fields`（展示字段的 `label/unit/direction`）、`dimensions`（维度名/字段/权重/说明）、`scene_param`。前端按此渲染换品类。

## 4. 扫描 / 补库 / 产品

### `POST /api/scan`

请求体（`ScanRequest`）：

```json
{
  "products": ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 9 285K"],
  "kind": "cpu",
  "scene": null,
  "metric": null,
  "refresh": false
}
```

- `products`：2–8 个产品名（稳定 ID 或常见别名/型号）；`kind` 可选 `cpu|gpu|soc`，留空按名称推断；`scene`/`metric` 仅 GPU 3DMark 使用（留空自动找公共场景/口径）；`refresh=true` 跳过缓存强制重扫。
- 成功响应（核心字段，完整样例见 [`examples/sample-scan-response.json`](examples/sample-scan-response.json)）：
  `kind`、`scene`、`notes`、`trace`（`stage_ms`、搜索调用、`llm`、`cache_hit` 等）、`scores`（`metric`/`metric_label`/`dimensions[]`/集合内归一）、`products[]`（`id/display_name/kind/vendor/variant/coverage/missing/facts{field:{value,unit,source_url,tier,confidence,...}}`）、`verdict`、`warnings[]`、`conflicts[]`、`cross_platform`、`cache_key`；缓存命中时带 `cache_source`（如 `redis` / `pg`）。
- 错误：`400` 产品数量/解析/品类混用不合法；`422` schema 校验失败。
- 缓存：Redis `p3:scan:{cache_key}` → PG `comparisons`（未过期回填 Redis）→ 未命中才跑图；缓存命中不写 `run_traces`。

### `POST /api/products/fill`

请求体（`FillRequest`）：`products`（1–8）、`kind?`、`scenes?`（默认 `["time_spy","steel_nomad"]`）、`refresh=false`。走 `fact_fill` 图（每产品 ≤3 条查询）并落 PG；返回 `products` 列表及各产品事实、覆盖与 trace。

### `GET /api/products`

查询参数：`kind?`、`limit`（默认 50，最大 200）。返回按创建时间倒序的产品数组：`id/display_name/kind/vendor/released_at/variant/variant_label`。

### `GET /api/products/similar`

查询参数：`q`（必填）、`limit`（默认 5，最大 20）。用产品画像 embedding 做相似检索；查询向量缓存于 Redis `p3:embed:q:<sha256>`；Embedding 未启用/不可用时返回 `[]`（不阻断）。

### `GET /api/products/{product_id}`

路径参数为稳定 ID（如 `amd|ryzen-7-9800x3d`）。返回产品详情与全部 fact 行（`field/value/raw/unit/method/tier/confidence/source_url/chosen/retrieved_at/span`）；不存在返回 `404`。

### `POST /api/products/{product_id}/facts`

请求体（`ManualFactsRequest`）：

```json
{
  "facts": [
    {"field": "bench.gb6.single", "value": 3420, "unit": "分", "source_url": "https://...", "source_tier": 1, "confidence": 0.99, "evidence_span": "原文片段"}
  ],
  "replace": false
}
```

人工写入/校正事实（`method=manual`，`is_chosen=true`）；`replace=true` 先清掉该产品既有 facts；产品不存在返回 `400`。返回 `{product_id, written}`。

### `GET /api/comparisons`

查询参数：`limit`（默认 10，最大 50）。返回最近对比列表，兼容旧首页字段：每条包含 `cache_key/kind/product_ids/created_at/expires_at/verdict/id/query_text/product_names/result_json`。

### `GET /api/recent`

查询参数：`limit`（默认 20，最大 50）。返回 `{items: [...], redis: bool}`，来自 Redis `p3:recent`（最近运行摘要：`trace_id/kind/products/verdict/cache/latency`）。

## 5. 聊天 / 旧首页兼容接口

### `POST /api/chat`

请求体（`LegacyChatRequest`）：

```json
{
  "message": "对比 9800X3D 和 285K",
  "force_refresh": false,
  "session_id": "可选，最多 64 字符",
  "network_mcp": true
}
```

- `network_mcp`：默认 `true`；模型记忆优先，没把握再严格查库/联网；显式「严格搜索/网上搜索/联网查询」跳过记忆直接联网（产品问题强制 refresh；通用问答走 DeepSeek 联网问答且不写入 P3 严格信源库）；`false` 时只允许模型记忆/库内回答，需要联网的请求返回 `path=web_disabled` 且不联网。
- 返回：`product_names`、`result`（旧首页格式）、`success`、`error`、`reply`、`followups[]`、`mode`、`path`、`strict_search`、`network_mcp`、`web_used`、`intent`、`from_cache`、`cached_at`、`session_id`、`raw`（V2 原始 payload）、`single`、`graph`。
- 帮助类消息快速返回，字段形状不变。
- 不提供 SSE 流式；超时由客户端控制，内部 LLM/搜索超时见 `.env.example`。

### `POST /api/scan/legacy`

请求体同 `ScanRequest`（2–8 个产品）。返回 `{success: true, result: <旧首页结构>, raw: <V2 scan 响应>}`；工作台 RUN/RESCAN/选品器使用此接口。

### 旧首页字段编辑 / 精修 / 跑分速查

| 方法与路径 | 请求体 | 行为 |
|---|---|---|
| `PUT /api/products/{name}/field` | `{field, value}` | 旧字段名映射到 V2 字段（如 `geekbench6_single`→`bench.gb6.single`、`tdp`→`spec.tdp_w`）；支持 `geekbench6` 写入单/多核；未映射旧字段存为 `legacy.*` 不参与评分。返回 `{success, product_id, field, value}` |
| `POST /api/products/{name}/refine` | `{field, value}` | 按产品名调用 `fill_products` 联网补库并返回字段值；解析失败/未搜到返回 `{success:false, error}`（HTTP 200） |
| `GET /api/benchmark/{name}` | 无 | 返回指定产品已选跑分事实；产品不存在 `404` |

> `{name}` 可为中文/别名，由 `agent.resolve` 归一；这些接口属于兼容层，新集成优先使用 V2 `/api/scan`、`/api/catalog/*`。

## 6. 严格信源只读接口 `/api/catalog/*`

数据治理口径见 [`DATA-GOVERNANCE.md`](DATA-GOVERNANCE.md)。`verified_only=true` 时仅返回 `verified=true` 的字段，缺失字段显式返回，不用其他口径填充。

### `GET /api/catalog/products`

查询参数：`kind?`、`q?`（按名称或 ID 模糊匹配）、`limit`（默认 100，最大 200）、`offset`（默认 0）。返回：

```json
{
  "total": 14, "offset": 0, "limit": 100,
  "products": [{
    "id": "amd|ryzen-7-9800x3d", "display_name": "Ryzen 7 9800X3D",
    "kind": "cpu", "vendor": "AMD", "variant": "desktop", "variant_label": "...",
    "facts_total": 12, "chosen_facts": 8, "verified_facts": 7,
    "verified_fields": ["bench.gb6.single", "..."],
    "last_retrieved_at": "2026-12-17T...", "freshness_status": "fresh",
    "quality": {"freshness": {...}, "stale_facts": 0, "flagged_facts": 0, "conflict_facts": 0, "avg_confidence": 0.92, "min_confidence": 0.7, "anomalies": []}
  }]
}
```

### `GET /api/catalog/products/{product_id}`

查询参数：`fields?`（逗号分隔字段过滤）、`verified_only`（默认 `true`）。返回产品信息、`verified_rule`（阈值与规则快照）、`quality`、`facts[]`（每个事实含 `value/raw/unit/verified/chosen/confidence/freshness{status,age_days,fresh_days,max_age_days}/flags/conflict/source{url,tier,confidence,stored_confidence,method,extractor,span,retrieved_at}/evidence{content_hash,excerpt,fetched_at}`）、`missing_fields`、`profile_fields`。产品不存在 `404`。

### `POST /api/catalog/extract`

请求体（`ExtractRequest`，1–20 个去重后产品）：

```json
{
  "product_ids": ["amd|ryzen-7-9800x3d", "intel|core-ultra-9-285k"],
  "fields": ["bench.gb6.single", "bench.gb6.multi", "spec.tdp_w"],
  "verified_only": true
}
```

返回：`verified_only`、`verified_rule`、`products`、`missing_products`（库内不存在的 ID）、`fields`、`data`（按 `product_id → field → fact|null`）、`missing`（请求字段中未取到 verified 值的 `{product_id, field}`）。全部产品不存在返回 `404`。

### `GET /api/catalog/evidence/{content_hash}`

按原文 content_hash 取 `evidence` 快照：`content_hash/url/provider/query/fetched_at/raw_content`；不存在 `404`。

## 7. MCP 工具（`p3v2-mcp`）

- 地址：宿主机 `http://127.0.0.1:12415/mcp`（streamable-http）；同 Docker 网络 `http://p3v2-mcp:8000/mcp`。
- 服务名：`P3 Bench Facts` v2.0.0。4 个只读工具：

| 工具 | 参数 | 返回与说明 |
|---|---|---|
| `compare_products` | `products: list[str]`（2–8）、`kind?`、`scene?`、`metric?`（`overall|graphics|cpu`） | 调 `scan_service.scan(refresh=False)` 后压缩为 `{kind, scene, metric, metric_label, cross_platform, warnings, products[{id,name,facts{field:value},coverage}], dimensions[{name,values,breakdown}], conflicts, notes, verdict}`；解析失败返回 `{error, products}` 业务错误（不让协议层抛异常） |
| `get_product_facts` | `product_id: str` | 取该产品 `is_chosen=true` 事实，含 `value/unit/raw/tier/confidence/source_url/span(≤240)/extractor`；未知 ID 返回 `{error: "unknown product_id: ..."}` |
| `search_products` | `query: str`、`kind?`、`limit=5` | 按 ID/显示名模糊查库，返回 `{results:[{id,name,kind,exists:true}]}`；未入库时用 `agent.resolve` 解析并返回 `exists:false`（解析不了则空列表） |
| `benchmark_ranking` | `kind`、`field`（如 `bench.gb6.multi`）、`limit=10`（1–50） | 按同字段降序返回 `{field, kind, ranking:[{product_id,name,value,unit}]}`；3DMark 字段必须带场景+口径（如 `bench.3dmark.time_spy.graphics`），否则返回 `{error}`；只返回同字段，不跨场景混排 |

**P4 / 下游兼容契约**：工具名、参数与返回键、`/api/catalog/*` 字段结构为既有下游依赖；修改前先评估 P4 客户端与护栏并有对应单测/回归。

## 8. 示例与冒烟

- `/api/scan` 响应快照：`docs/examples/sample-scan-response.json`（仅结构参考，不是实时数据）。
- 只读在线检查：`python v2/scripts/smoke_check.py --base http://127.0.0.1:12303`（见 [`OPERATIONS.md`](OPERATIONS.md)）。
- 测试命令与基线：见 [`TESTING.md`](TESTING.md)。