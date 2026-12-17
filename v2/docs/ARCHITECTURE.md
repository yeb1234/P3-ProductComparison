# P3 v2 架构说明

> 状态：当前生产实现（v2） · 最后核对：2026-12-17
> 运行态：Web `0.0.0.0:12303` / API+Swagger `127.0.0.1:12703` / MCP `127.0.0.1:12415` / PG `127.0.0.1:12503` / Redis `127.0.0.1:12603`。端口与操作细节见 [`OPERATIONS.md`](OPERATIONS.md)。

## 1. 定位与边界

P3F v2 是一个**数码性能事实与对比服务**：

- 面向 CPU / GPU / 手机 SoC，抽取 Geekbench 6 单核/多核、3DMark 同场景分数（overall / graphics / cpu）与关键规格，形成可追溯、有时效、有质量标记的结构化事实。
- 提供四页工作台（中英混合/纯中文 × 深/浅色）、兼容旧首页 `/old`、REST API 与 MCP 工具。
- 对下游（P4 电商售前 Agent 等）只读暴露「严格信源」（`/api/catalog/*` 与 MCP），P3 不负责客服话术与交易链路。

**硬规则**：

1. **同场景可横比**：3DMark 必须同一场景 + 同一口径才出对比分；跨场景不出综合分。
2. **跨平台限定**：桌面 CPU 与手机 SoC 跨平台只比 Geekbench 6，响应带 `cross_platform` 告警，不混用 3DMark/安兔兔排名。
3. **规则优先、LLM 兜底**：抽取先走确定性规则，LLM 兜底也必须回抄原文 `evidence_span`；结论优先模板/LLM 解释，不编造数字。
4. **单一搜索通道**：联网搜索统一走 DeepSeek 内置 `web_search`（`deepseek-flash`），旧 Tavily Provider 已归档不再引用。
5. **严格信源不可放宽**：`verified` 由质量治理层统一判定，详见 [`DATA-GOVERNANCE.md`](DATA-GOVERNANCE.md)。

## 2. 部署拓扑

```text
                 宿主机浏览器 / 下游调用方
                          │
        ┌─────────────────┴──────────────────────────────┐
        │ 0.0.0.0:12303 (Web/API 页面)   127.0.0.1:12703 (API/Swagger)
        ▼                                                ▼
┌──────────────────────────────────────────────────────────────┐
│ p3v2-backend  (FastAPI + Uvicorn, 容器内 :8000, 非 root 用户)  │
│  ├─ main.py：四页工作台 / 静态资源 / 旧版经典页 / gzip / 缓存头 │
│  ├─ legacy_api.py：/api/chat、/api/scan/legacy、旧首页兼容      │
│  ├─ routers/api.py：scan / fill / products / comparisons 等    │
│  ├─ routers/catalog.py：严格信源只读接口                       │
│  ├─ services/scan_service.py：扫描编排、缓存快速路径、持久化     │
│  └─ agent/*：解析/检索/抽取/融合/质量/评分/LangGraph/Prompt     │
└───────┬───────────────────────────────┬───────────────────────┘
        │ asyncpg + pgvector            │ redis.asyncio（可降级）
        ▼                               ▼
┌────────────────────┐          ┌────────────────────┐
│ p3v2-pg           │          │ p3v2-redis         │
│ pgvector:pg16     │          │ redis:7-alpine     │
│ volume:           │          │ 非持久化            │
│ v2_p3v2_pgdata    │          │ L2 缓存/会话/最近运行│
└────────────────────┘          └────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ p3v2-mcp (同镜像，python -m app.mcp_server, 容器内 :8000)      │
│  streamable-http，宿主机 127.0.0.1:12415/mcp，4 个只读工具     │
└──────────────────────────────────────────────────────────────┘
```

外部依赖：

- **DeepSeek 官方**（`DEEPSEEK_BASE_URL`，默认 `https://api.deepseek.com`）：内置 `web_search` / `read_url`，模型默认 `deepseek-flash`。仅扫描/补库/严格联网问答调用，受 `SEARCH_MAX_CALLS_PER_PRODUCT=3`、`SEARCH_MAX_PRODUCTS=8` 约束。
- **本地 Qwen4**（默认 `http://host.docker.internal:47832/v1`，OpenAI 兼容，`qwen4-35b-a3b-compact`，`LLM_REASONING_EFFORT=none`）：意图对齐/记忆回答/结论解释；不可用时按降级路径工作。容器通过 `extra_hosts: host.docker.internal:host-gateway` 访问。
- **硅基流动**（`https://api.siliconflow.cn/v1`，`BAAI/bge-m3`，1024 维）：产品画像 embedding 与相似检索；无 key/失败时后台降级，不阻塞扫描。

## 3. 代码模块边界

```text
v2/
├── backend/app/
│   ├── main.py             应用入口、路由挂载、静态 HTML/资源响应缓存与 ETag/gzip
│   ├── legacy_api.py       旧首页兼容：/api/chat（走 chat_graph）、/api/scan/legacy、字段编辑/精修
│   ├── routers/api.py      健康/品类/扫描/补库/产品/相似/对比/最近运行
│   ├── routers/catalog.py  严格信源只读：目录/单产品/批量 extract/证据快照
│   ├── services/           扫描编排、缓存快速路径、持久化、后台 embedding
│   ├── db/                 SQLAlchemy 异步模型与会话、幂等建表/索引
│   ├── cache.py            Redis L2（扫描缓存/聊天会话/最近运行），异常自动降级
│   ├── mcp_server.py       MCP 入口与 4 个只读工具
│   └── web/
│       ├── bench/          四页工作台 HTML（仅结构 + window.P3_LANG）与 assets/
│       └── classic/        经典 React 构建产物（/old）
├── agent/
│   ├── graphs/             scan_graph / chat_graph / fact_fill
│   ├── domains/            品类注册表（electronics、auto 占位）
│   ├── providers/          deepseek_web（唯一搜索通道）
│   ├── extract/rules.py    规则抽取、区间/边界校验
│   ├── resolve.py          产品名 → 稳定 ID / variant / 别名
│   ├── planner.py          按品类生成检索式与预算
│   ├── fuse.py             多源冲突显式化
│   ├── quality.py          质量治理：新鲜度/置信度/冲突/常理/历史偏离
│   ├── score.py            集合内归一、维度权重、同场景守卫
│   ├── narrate.py          结论生成（模板 + LLM 解释）
│   ├── chat_parse.py       规则优先 + LLM 兜底意图解析
│   ├── embed.py            产品画像向量（复用 AsyncClient）
│   ├── llm.py              OpenAI 兼容客户端（复用 AsyncClient）
│   └── prompts/            版本化 Prompt（registry.yaml + v1/*.md）
├── eval/                   golden 集与离线评估
├── scripts/                运维/迁移/冒烟脚本
└── tests/                  离线单测
```

**依赖方向**：`backend/app → agent`，`agent` 不反向依赖 `app.*`；`scripts`/`eval`/`tests` 可直接调用 `agent`。Web 层只做参数解析、鉴权/限额（当前未实现）、编排与序列化。

## 4. 请求与数据流

### 4.1 扫描对比 `POST /api/scan`（及 `/api/scan/legacy`）

```text
请求 products[2..8], kind?, scene?, metric?, refresh?
   │
   ▼
scan_service.scan
   ├─ 校验/解析产品 → resolve_scan_targets()（稳定 ID、品类约束）
   ├─ cache_key 计算（幂等）
   ├─ refresh=false 且缓存可用？
   │     ├─ Redis p3:scan:{key} 命中 ────────► 直接返回（快速路径，不编译图、不写 RunTrace）
   │     └─ PG comparisons 未过期命中 ───────► 回填 Redis + 标记 cache_source=pg 后返回
   └─ 未命中 → 运行 LangGraph scan_graph:
         resolve → cache → fact_fill（缺口才补搜，每产品 ≤3 条）
                 → scan（检索/抽取/融合/评分/结论）
                 → persist（PG 事实与对比落库、Redis 缓存、最近运行、后台 embedding）
```

- 落库模型见 §5；`trace.stage_ms` 记录各阶段耗时、搜索调用数、是否使用 LLM。
- 持久化顺序：PG 保存 → Redis 缓存 → `push_recent` → 调度后台 embedding 任务（独立 `SessionLocal`，受 `EMBED_BATCH_TIMEOUT=15s` 限制，单请求 `EMBED_TIMEOUT=10s`，失败只记日志）。
- `refresh=true` 忽略缓存强制重扫。
- 响应中的 `facts` 包含选定值、来源 tier/url、置信度、`evidence_span`、质量问题标记；`conflicts`、`warnings`、`cross_platform` 显式返回。

### 4.2 聊天 / Agent `POST /api/chat`

```text
understand（规则优先：品类前缀/场景/口径/刷新词/缩写别名；失败才本地 Qwen4）
   → memory（模型记忆优先，注入解析出的规范名）
   → 路由分支：
       compare      对比产品（调用扫描/对比）
       single       单产品事实
       web_search   通用联网问答（严格标记时跳过记忆；通用问答不写入严格信源库）
       evidence     追问来源/差距（复用会话上下文，不重扫）
   → respond
```

- 请求体：`{message, force_refresh?, session_id?, network_mcp?}`；`session_id` 会话上下文存 Redis（默认 TTL 86400s）；前端右下 Agent 面板的「联网 MCP」开关通过 `localStorage p3_network_mcp` 跨四页持久化。
- `network_mcp=false` 时只允许模型记忆/库内回答；需要联网的请求快速返回 `path=web_disabled`，不发起搜索。
- 帮助类消息走快速路径：跳过图构建/编译与 Redis 会话写入，响应字段形状保持一致。
- 旧首页通过同一 `/api/chat` 兼容层访问；`/api/scan/legacy` 返回 `{success, result(旧首页格式), raw(V2 原始)}`。
- **不做 SSE 流式**（当前边界）。

### 4.3 下游严格信源读取

- `GET /api/catalog/products`：目录 + 覆盖统计（chosen / verified / freshness / quality）。
- `GET /api/catalog/products/{id}`：单产品严格信源事实与 `source`/`evidence`；`verified_only=true` 默认只返回通过严格信源规则的字段，缺失列在 `missing_fields`。
- `POST /api/catalog/extract`：批量只读抽取（1–20 个产品，可指定字段），缺失显式进入 `missing`，不用其他口径填充。
- `GET /api/catalog/evidence/{content_hash}`：原文检索快照，供审计回放。
- 下游只读是**接口层约定**（当前数据库账号未拆只读角色，见 `SECURITY.md` 已知缺口）。

### 4.4 MCP（P4 集成）

- 服务：`p3v2-mcp`，同镜像换启动命令 `python -m app.mcp_server`，streamable-http，宿主 `127.0.0.1:12415/mcp`；同 Docker 网络内用 `http://p3v2-mcp:8000/mcp`。
- 工具：`compare_products` / `get_product_facts` / `search_products` / `benchmark_ranking`；均只读，`compare_products` 在解析失败时返回 `{error, products}` 业务错误而不是协议异常。
- 兼容约定：工具签名与 `/api/catalog/*` 返回结构对 P4 为稳定契约，改动需先评估 P4 客户端与护栏，见 ADR-0007 与 [`API.md`](API.md)。

## 5. 数据模型（PostgreSQL + pgvector）

启动时 `init_db()` 幂等执行 `CREATE EXTENSION IF NOT EXISTS vector`、`create_all()` 以及补齐索引 `ix_evidence_url`、`ix_comparisons_expires_at`。

| 表 | 主键 | 关键字段 | 作用 |
|---|---|---|---|
| `products` | `id`（如 `amd\|ryzen-7-9800x3d`） | `kind`(cpu/gpu/soc)、`display_name`、`vendor`、`released_at`、`meta`(JSONB 含 variant/aliases)、`embedding vector(1024)`、`created_at` | 产品实体与画像向量 |
| `product_aliases` | `alias` | `product_id`(FK cascade)、`kind` | 名称/别名解析 |
| `product_facts` | `id` BigInt | `product_id`、`field`、`value_num`、`value_raw`、`unit`、`method`(rule/llm/manual/import)、`confidence`、`source_tier`(1–4)、`source_url`、`evidence_span`、`extractor`、`is_chosen`、`retrieved_at`；索引 `ix_fact_product_field(product_id, field)` | 事实层（EAV，多候选并存，选定值 `is_chosen=true`） |
| `evidence` | `id` | `url`(索引)、`content_hash`(唯一)、`provider`、`query`、`raw_content`、`fetched_at` | 原文证据快照，可离线回放 |
| `comparisons` | `cache_key` | `kind`、`product_ids`(JSONB)、`result`(JSONB)、`created_at`、`expires_at`(索引) | 对比结果持久化缓存（Redis 未命中时回查） |
| `run_traces` | `trace_id` | `payload`(JSONB)、`latency_ms`、`search_calls`、`cache_hit`、`created_at` | 运行轨迹；缓存命中快速路径不写新行（控制读路径写放大） |

队列/缓存键（Redis）：

- `p3:scan:{cache_key}`：对比结果 L2 缓存（TTL 由 `CACHE_TTL_SECONDS` 默认 86400s 控制）。
- `p3:chat:{session_id}`：聊天会话上下文（`CHAT_SESSION_TTL` 默认 86400s）。
- `p3:recent`：最近运行列表（`RECENT_RUNS_MAX=20`，7 天过期，写入使用无事务 pipeline 合并 `lpush+ltrim+expire`）。
- `p3:embed:q:<sha256>`：相似检索查询向量缓存（TTL 同 `CACHE_TTL_SECONDS`，避免重复调用硅基流动）。

## 6. 静态资源与前端交付

- 四页工作台：`/`（混合深色）、`/bench/light`（混合浅色）、`/bench/zh`（中文深色）、`/bench/zh-light`（中文浅色）；HTML 只保留结构（约 21.8–21.9KB）与内联 `window.P3_LANG` 设置。
- 公共资源位于 `backend/web/bench/assets/`：`bench.css`、`bench-light.css`、`bench.js`，HTML 在加载脚本前按 `/bench/assets/<file>?v=__P3_ASSET_V__` 引用。
- 响应时 `main.py` 计算三个资源文件 `mtime_ns+size` 的 10 位摘要注入版本号，并把版本计入 HTML ETag；任一资源变化会自动刷新引用 URL 与 HTML ETag。
- 缓存策略：`/bench/assets/{filename}` 白名单三文件（其余 404），带 `Cache-Control: public, max-age=31536000, immutable`、`ETag`/`Last-Modified`、支持 304 与 gzip；HTML 为 `public, max-age=300`；`/old` 经典页同走静态 HTML 缓存。
- 经典版 React 构建产物在 `backend/web/classic/`，挂载 `/assets`，入口 `/old`，`/classic` 307 到 `/old`。
- 前端为原生 HTML/CSS/JS 工作台（无 Node 构建链），四页共用同一脚本与实时 API；改样式只改 `assets/`，避免重新内联。

## 7. 质量、评分与品类扩展

- **质量治理**（`agent/quality.py`）：`quality-v1` 检查 freshness、confidence、conflict、sanity、historical_divergence；阈值见 `.env.example` 与 `DATA-GOVERNANCE.md`。结果写入事实/目录/对比响应，并影响 `verified` 与前端质量卡。
- **评分**（`agent/score.py`）：集合内归一 + 维度权重 `bench-v1.1`；3DMark 同场景守卫；跨平台只比 GB6 并告警。
- **品类注册表**（`agent/domains/`）：`electronics` 已落地，`auto` 为占位；字段标签/单位/方向/维度由 `/api/domains` 输出，前端按返回元数据渲染。路线见 `DOMAIN-ROADMAP.md`。

## 8. 性能设计要点（2026-12-17）

| 层次 | 措施 |
|---|---|
| HTTP 连接 | `agent/llm.py`、`providers/deepseek_web.py`、`agent/embed.py` 惰性复用 `httpx.AsyncClient`（含事件循环变化校验与 `aclose()`），重试复用连接 |
| 扫描读路径 | `refresh=false` 先解析目标 + cache key + 缓存查询；Redis/PG 命中直接返回，不构建/编译 LangGraph、不写 `RunTrace` |
| 写路径 | 持久化后立即返回；embedding 独立会话后台并发 + 整批超时，失败不阻塞；`push_recent` pipeline 合并 3 次 RTT |
| 向量检索 | client/embedder 单例 + 查询向量 Redis 缓存；重复查询跳过外部 embedding 调用 |
| 聊天 | 帮助消息跳过图编译与 Redis 会话写；会话上下文复用避免重扫 |
| 数据库 | `evidence.url`、`comparisons.expires_at` 索引幂等补齐 |
| 传输 | gzip 中间件（≥800B）；HTML 字节/ETag 进程内缓存；共享 CSS/JS 外链化与 immutable 长缓存 |

实测数据与前后对比见 [`TESTING.md`](TESTING.md)。

## 9. 已知架构边界

- 单 FastAPI 单体（同时服务页面/API）+ 同镜像 MCP 容器；未拆分独立前端构建链、未做 SSE/WebSocket 流式、未做多租户与鉴权。
- 向量检索用 pgvector 暴力/近似索引未建 HNSW/IVFFlat；当前数据量小，`similar` 走向量查询 + Redis 查询缓存。
- 原始检索/翻译/对比历史中的 GPU 分数口径仍存在「图形分 vs 总分」未区分，等接 UL 官方结果页；variant 仅区分桌面/笔记本；视频字幕源整源排除。
- `run_traces` 历史数据未自动清理；`comparisons` 过期行未定时清理（可按 `expires_at` 索引批量清理）。
- 汽车 profile 仅注册字段与维度，解析/检索规则未实现。
- 前端工作台以桌面/笔记本为主；移动端 390px 下检查器与质量条在折叠下方，节点图/参数矩阵在容器内横向滚动（预期行为）。