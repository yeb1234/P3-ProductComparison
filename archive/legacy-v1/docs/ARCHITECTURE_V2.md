# P3 v2 · 架构说明（已落地）

> 版本：v2.0 · 2026-11-17
> 运行态：API `127.0.0.1:12414` · MCP `127.0.0.1:12415`（`/mcp`）· PG `127.0.0.1:12504`（db `p3v2`）
> 本文描述**实际跑起来的 v2**，不是提案。v1（`12304/12404`）原样保留作为前端参照。

---

## 1. 这个项目到底是什么

P3 早期是一个"输入两个型号、让 LLM 编一张参数表"的单页 Demo。v2 把它重建成三件东西：

1. **产品事实层**：把网页里的 Geekbench 6 / 3DMark / 规格参数抽成带来源、置信度、原文片段的结构化事实，落 PostgreSQL，可查、可核对、可重扫。
2. **对比渲染层**：在同一批事实上做集合内归一和维度评分，输出一张能解释"为什么 A 赢"的表。
3. **P4 的数据源**：P4 是售前客服 Agent，用户问"这两台哪个值"时，P4 通过 MCP 调 P3 拿事实与对比结果，再组织话术。P3 不负责聊天，只负责"事实准确 + 可追溯"。

主线只有一个：**CPU / GPU / 手机 SoC 的 Geekbench 6 单核、多核**；GPU 横比用 **3DMark 同一场景**分数。跨场景不出综合分——这条在数据层执行，不靠 UI 提示。

扩展方向已预留：同一套 EAV + 注册表可以装汽车参数（`auto.*`），不新增表、不改评分代码结构。

---

## 2. 目录结构（前端 / 后端 / agent / 测试 / 评估 分家）

```
v2/
├── backend/                      Web 层，只做 HTTP + 落库，不含抽取逻辑
│   ├── Dockerfile                python:3.12-slim（走 daocloud 镜像）
│   ├── requirements.txt          fastapi / sqlalchemy[async] / asyncpg / pgvector / httpx
│   └── app/
│       ├── main.py               lifespan 建表（CREATE EXTENSION vector + create_all）
│       ├── config.py             Settings：检索预算、版本号、LLM/Embedding 开关
│       ├── schemas.py            ScanRequest / ManualFactsRequest / FactIn
│       ├── db/{models,session}.py
│       ├── routers/api.py
│       └── services/scan_service.py   缓存键 → 流水线 → 落库 → 向量
├── agent/                        纯 Python，可被 pytest / eval / MCP 直接调用
│   ├── pipeline.py               run_scan：解析 → 检索 → 抽取 → 融合 → 评分 → 结论
│   ├── domains/                  ★ 品类注册表
│   │   ├── base.py               FieldSpec / Dimension / DomainProfile
│   │   ├── electronics.py        bench.* / spec.* + 场景表 + 维度权重
│   │   └── auto.py               auto.* 字段与维度（占位，无解析规则）
│   ├── resolve.py                名称 → 稳定 ID（vendor|model-slug）+ 别名
│   ├── planner.py                按品类生成检索式
│   ├── providers/tavily.py       异步检索、退避、content_hash
│   ├── extract/rules.py          正则 + 区间校验 + 语义守卫
│   ├── fuse.py                   层级 → 票数 → 置信度；冲突落库
│   ├── score.py                  同场景守卫 + 集合内归一 + 缺项重算
│   ├── narrate.py                模板结论；LLM 只做解释
│   ├── embed.py                  bge-m3 产品画像向量
│   └── prompts/                  ★ 提示词独立版本化
│       ├── registry.yaml         version / file / sha256
│       ├── loader.py             sha 漂移校验；PROMPT_VERSION 可覆盖
│       └── v1/{extract_facts,verdict}.md
├── frontend/                     复用 v1 React UI（见 frontend/README.md）
├── tests/                        32 个纯函数单测，不连库
├── eval/golden/                  3 个 golden（cpu_gb6 / gpu_3dmark / soc_mixed_cn）
├── docs/
│   ├── DOMAIN-ROADMAP.md         汽车参数与 Agent 化路线
│   ├── EXTRACTION-NOTES.md       抽取缺陷档案（真实数据打出来的 6 个坑）
│   └── adr/                      0001–0005 决策记录
├── docker-compose.yml            pgvector:pg16 + backend（12414 / 12504）
└── .env / .env.example
```

分家的意义：`agent/` 不知道 FastAPI 存在，`backend/` 不知道正则长什么样。换前端、接 MCP、跑批处理都只动一层。

---

## 3. 运行拓扑

```mermaid
graph LR
    P4["P4 售前 Agent<br/>(LangGraph)"] -- "MCP streamable-http<br/>compare / facts / ranking" --> MCP["P3 MCP Server<br/>:12415"]
    MCP --> API["FastAPI /api<br/>:12414"]
    UI["v2 前端<br/>(复用 v1 UI)"] --> API
    API --> SVC["scan_service<br/>缓存键 + 落库"]
    SVC --> PIPE["agent.pipeline"]
    PIPE --> RES["resolve"]
    PIPE --> PLAN["planner"]
    PLAN --> TAV["Tavily<br/>advanced"]
    TAV --> EXT["extract.rules<br/>+ 校验守卫"]
    EXT --> FUSE["fuse<br/>层级优先"]
    FUSE --> FDB[("product_facts<br/>EAV")]
    FDB --> SCORE["score<br/>同场景 + 归一"]
    SCORE --> NARR["narrate<br/>模板 / LLM 解释"]
    SVC --> CMP[("comparisons<br/>cache_key + TTL")]
    SVC --> VEC[("products.embedding<br/>vector 1024")]
    NARR --> API
```

容器：`p3v2-pg`（`pgvector/pgvector:pg16`，healthy）+ `p3v2-backend`（`p3v2-backend:1.0`），compose 项目名 `v2`，卷 `v2_p3v2_pgdata`。

---

## 4. 数据模型

```mermaid
erDiagram
    PRODUCTS ||--o{ PRODUCT_ALIASES : named
    PRODUCTS ||--o{ PRODUCT_FACTS : has
    EVIDENCE ||--o{ PRODUCT_FACTS : backs
    PRODUCTS ||--o{ COMPARISONS : appears_in
    PRODUCTS ||--o{ RUN_TRACE : traced

    PRODUCTS {
        text id PK "amd|ryzen-7-9800x3d"
        text kind "cpu|gpu|soc"
        text display_name
        text vendor
        date released_at
        jsonb meta
        vector embedding "1024"
    }
    PRODUCT_FACTS {
        text product_id FK
        text field "bench.gb6.multi"
        numeric value_num
        text value_raw
        text unit
        text method "rule|llm|manual"
        smallint source_tier "1..4"
        real confidence
        text source_url
        text evidence_span
        text extractor
        bool is_chosen
    }
    EVIDENCE {
        text content_hash UK
        text url
        text provider
        text raw_content
        timestamptz fetched_at
    }
    COMPARISONS {
        text cache_key PK
        text[] product_ids
        jsonb result
        timestamptz expires_at
    }
    RUN_TRACE {
        text trace_id PK
        jsonb phases
        int search_calls
        text prompt_version
        text prompt_sha
    }
```

**字段命名带域前缀**（同一张表装所有品类）：

| 域 | 字段 |
|---|---|
| `bench.*` | `bench.gb6.single` / `bench.gb6.multi` / `bench.antutu.v11` / `bench.3dmark.<scene>` |
| `spec.*` | `spec.cores` / `spec.threads` / `spec.tdp_w` / `spec.node_nm` / `spec.vram_gb` |
| `auto.*`（预留） | `auto.power_hp` / `auto.torque_nm` / `auto.accel_0_100` / `auto.wheelbase_mm` / `auto.price_cny` … |

加品类 = 加一个 profile 文件，不改表结构、不加列。

**事实的一行代表一个候选值**：同一 `(product, field, source_url, value_raw)` 唯一。多来源不同值全部保留，只有 `is_chosen=True` 的那条进评分与展示；分歧另存 `comparisons.result.conflicts`。

---

## 5. 一次扫描的流水线

```mermaid
sequenceDiagram
    participant C as Client
    participant A as FastAPI
    participant S as scan_service
    participant P as pipeline
    participant T as Tavily
    participant F as fuse
    participant J as score
    participant D as PG

    C->>A: POST /api/scan {products, kind, scene?, refresh?}
    A->>S: cache_key = sha256(SCHEMA|WEIGHTS|kind|scene|sorted ids)[:40]
    S->>D: 查 comparisons（TTL 86400s）
    alt 命中且 refresh=false
        D-->>C: 直接返回 result
    else 未命中 / refresh=true
        S->>P: run_scan
        P->>P: resolve → canonical id（vendor|model-slug）
        P->>D: 读已有 facts（核心字段齐全则跳过检索）
        P->>T: 每产品 ≤3 条 query，并发 4
        T-->>P: url + content + content_hash（去重）
        P->>P: rules 抽取 + 区间校验 + 语义守卫
        P->>F: 层级优先 → 票数 → 置信度
        F->>D: product_facts 落库（含 evidence_span）
        P->>J: 同场景选择 + 集合内归一
        J->>D: comparisons + run_traces
        S->>S: embedding（若 EMBED_ENABLED）写 products.embedding
        S-->>C: result（facts / scores / conflicts / verdict / trace）
    end
```

预算：`SEARCH_MAX_PRODUCTS=8`、`SEARCH_MAX_CALLS_PER_PRODUCT=3`、并发 4；实测 CPU 两次对比 ~1.5–2.0s 返回（缓存未命中、Tavily advanced）。

---

## 6. 品类注册表

```python
FieldSpec(key, label, unit, lo, hi, direction, scenes=None)   # 合理区间 + 越大越好/越小越好
Dimension(key, label, weights | ratio, direction, scenes)      # 字段加权 或 两字段比值
DomainProfile(key, label, kinds, fields, dimensions, wildcards, scene_param)
```

- `electronics`：完整实现，`bench` + `spec` + 5 个维度（性能 / 能效 / 每瓦 / 显存 / 平台）。
- `auto`：只声明字段与维度（马力、扭矩、零百、轴距、油耗、续航、指导价…），**没有解析规则**，等真正做车参数时补。
- `wildcards` 用来把"场外信息"（如接口、插槽）当展示项，不参与评分。

评分的权重写在 profile 里，`score.py` 只认结构不认品类——换品类不改评分代码。

---

## 7. 抽取：规则优先，LLM 兜底，全部过校验

流程：`正则候选 → 单位/区间校验 → 语义守卫 → tier 分层`。LLM 默认关闭（`LLM_ENABLED=false`），只在规则抠不到时补抽，必须回抄 `evidence_span` 并过同一套校验。

真实数据打出来的 6 类缺陷（详见 `docs/EXTRACTION-NOTES.md`）：

| # | 现象 | 修法 |
|---|---|---|
| 1 | `"multi-core performance of the 9800X3D"` 抽出 9800 | 数字后加 `(?![0-9A-Za-z])`，禁止回溯截短 |
| 2 | `"Top Multi-Core Results … 3793 Single-Core"` 把单核当多核 | 标签到数字间隔收紧到 ≤9 个非数字字符；新增"分数在标签前"的 POST 正则 |
| 3 | 数值正则吞逗号：`"2980, multi-core"` 误配 | 数值统一 `(\d{1,3}(?:,\d{3})*|\d{3,6})` |
| 4 | `"Zen 5 cores"` 的 5 当核心数 | 前置词守卫 `zen|generation|架构` + 多候选遍历 |
| 5 | `"TDP points (65W, 105W, 170W)"` 的 65 当 TDP | 档位枚举守卫：后面 30 字内出现 `, \d+W` 或 `tdp points` 则丢弃 |
| 6 | `"3DMark Time Spy 5080"` 把型号当分数 | 分数须紧跟场景名（≤8 字）或 20 字内含 score/report/达到；且等于型号数字则丢弃 |
| 7 | `RTX 5080` 命中笔记本评测页，TDP 105W / 5nm | 实体解析加 `variant`（desktop/laptop），笔记本标题直接跳过；spec 上下文出现 TGP/Max-Q 也跳过 |
| 8 | YouTube 字幕里的 `Steel Nomad 9355` 被当分数 | 视频站点整源排除（字幕断句会让数字与上下文脱节） |

来源分层：`geekbench/UL/amd/intel/nvidia/apple/qualcomm`=1，`techpowerup/notebookcheck/cpu-monkey/tomshardware/anandtech`=2，`newegg/idc/wccftech`=3，`reddit`=4。
融合顺序：**层级 → 票数 → 置信度**。官方 120W 不会被社区 65W 顶掉，但两条同级同票时保留低值，冲突照实记进 `conflicts`。

---

## 8. 评分

- **性能**：GB6 加权，`cpu = 0.4×单核 + 0.6×多核`，`soc = 0.45/0.55`；GPU = 同场景 1.0。
- **同场景守卫**：按 `steel_nomad → speed_way → time_spy → port_royal → wild_life → solar_bay → fire_strike` 找公共场景；无公共场景则该维度全 `null`，`notes` 说明原因。
- **能效**：`node_nm` + `tdp_w`，方向 lower；缺项按剩余权重重算。
- **每瓦性能**：`性能指数 / TDP` 的比值，本组最高 = 100。
- 所有维度都是**集合内 min-max**：分数表达"这几台之间谁强"，不是跨代绝对分。
- 每维度输出 `breakdown`（字段、归一分、权重、coverage），结论只引用已落库事实。

---

## 9. 缓存与版本

```
cache_key = sha256("SCHEMA_VERSION|WEIGHTS_VERSION|kind|scene|sorted(ids)")[:40]
```

- `SCHEMA_VERSION=2.0`、`WEIGHTS_VERSION=bench-v1`、`PROMPT_VERSION`（空则用 registry 的 v1）。
- TTL 86400s；`refresh=true` 跳过缓存但**复用已入库事实**，只补缺字段。
- 提示词 `registry.yaml` 里记 sha256，加载时校验漂移；trace 里写 `prompt_version + prompt_sha`，能回答"这条结论是哪版提示词产的"。

---

## 9.5 P4 接入：MCP 客户端与确定性护栏

P4 售前 Agent 是最终入口，P3 是它在「用户问产品对比」时的数据后端。接入方式：

| 项 | 值 |
|---|---|
| 传输 | Streamable HTTP |
| P4 容器内地址 | `http://p3v2-mcp:8000/mcp`（P4 接入 `v2_default`） |
| 宿主调试地址 | `http://127.0.0.1:12415/mcp` |
| P4 侧工具 | `compare_benchmarks` / `get_bench_facts` / `search_bench_products`，仅 `presale` |
| 配置 | `P3_MCP_ENABLED` / `P3_MCP_URL` / `P3_MCP_TIMEOUT`（`backend/app/config.py`） |

P4 的工具层是自建注册表，不走 LangChain 工具列表；MCP 客户端包在
`app/agents/tools/product_bench_tool.py`，每次调用新建会话、解析 `content[0].text` 的 JSON。

**为什么要确定性护栏**：实测 Qwen3-8B 面对「5080 和 9070 XT 跑分差多少」会返回
`{"action":"respond","reply":"您好，请问有什么可以帮您？"}`。因此加 `rule_select_benchmark()`：
命中跑分信号 + 至少两个型号 → 直接指定工具，型号形态用于推断 `kind`。

**数据口径的一致性约束**（P3 侧，`agent/pipeline.py`）：
- 单核 ≥ 多核的候选直接剔除；多核 < 单核 × 1.5 也剔除，然后重新融合。
- 这样「文章里 285K 单核 3326 被抽成 9800X3D 的单核和多核」不会再进结果。

**实体解析约束**（`agent/resolve.py`）：
- `9800X3D` / `285K` 这类纯型号先走别名补全（→ Ryzen 7 9800X3D / Core Ultra 9 285K），
- 厂牌反推不再把「纯型号开头的 ASCII 串」当厂牌，避免生成 `9800x3d|9800x3d` 的重复产品。

## 10. 向量能力

`products.embedding vector(1024)`（`BAAI/bge-m3`，SiliconFlow）。扫描成功即写画像向量（名称 + 品类 + 已选事实拼接）。

实测 `GET /api/products/similar?q=RTX 5080&limit=3`：

| 返回 | distance |
|---|---|
| nvidia\|rtx-5080 | 0.3027 |
| amd\|rx-9070-xt | 0.4432 |
| amd\|ryzen-7-9800x3d | 0.5066 |

当前库内 4 个产品全部有向量（cpu 2 / gpu 2）。用途是"找替代型号"，不是语义搜索长文本。

---

## 11. API

| 端点 | 作用 |
|---|---|
| `GET /api/health` | 存活 + 版本 |
| `GET /api/domains` | 品类注册表（字段、维度、场景） |
| `POST /api/scan` | 对比入口：2–8 个产品、kind、可选 scene/refresh |
| `GET /api/products?kind=` | 产品列表 |
| `GET /api/products/{id}` | 产品详情 + 全部事实（含 span/tier/confidence） |
| `GET /api/products/{id}/facts` | 仅事实 |
| `GET /api/products/similar?q=&limit=` | 向量相似（注意参数是 `q`） |
| `GET /api/comparisons` | 历史对比（cache_key 索引） |
| `PUT /api/products/{id}/facts` | 人工覆写：`method=manual, confidence=1.0`，优先于自动抽取 |

**MCP（给 P4）**：`http://127.0.0.1:12415/mcp`，streamable-http，4 个工具：

| 工具 | 入参 | 返回 |
|---|---|---|
| `compare_products` | `products[] / kind / scene` | 事实值、维度分、冲突、结论（无原始数组） |
| `get_product_facts` | `product_id` | 已选事实 + tier/confidence/source_url/span |
| `search_products` | `query / kind / limit` | 稳定 ID 列表，未入库标记 `exists=false` |
| `benchmark_ranking` | `kind / field / limit` | 同字段排行，3DMark 必须带场景 |

已在 `v2_default` 网络内实测四个工具全部可调用（`compare_products` 返回 9800X3D / 285K 的 6 个字段与分数）。

`result` 结构：`products[].facts` / `scores.dimensions[].breakdown` / `scores.scene` / `conflicts[]` / `verdict` / `trace`。前端只读它需要的字段即可，旧 UI 不用改也能跑。

---

## 12. 验证（2026-11-17 实测）

| 项 | 结果 |
|---|---|
| 单元测试 | **44 passed**（resolve / rules / fuse / score / prompts / evidence） |
| 离线 eval | `recall=100.00% precision=100.00% expected=14 hit=14` |
| CPU 扫描 | AMD 9800X3D：GB6 3295 / 18650，4nm，8C16T，120W；Intel 285K：2813 / 25658，3nm，24C24T，125W |
| CPU 评分 | 性能 83.6 vs 94.2；能效 87.5 vs 98；每瓦 75.7 vs 100 |
| GPU 扫描 | RTX 5080 Time Spy 32642 / Fire Strike 16244 / TDP 360W / 4nm；RX 9070 XT Time Spy 29217 / Port Royal 17816 / Steel Nomad 8026 / TDP 330W / 4nm |
| GPU 评分 | 自动退到公共场景 `time_spy`：性能 100 vs 89.5；每瓦 100 vs 97.6 |
| 跨平台 | 9800X3D vs Apple M4 → kind=cross，综合性能 93.8 vs 90.4，带「跨平台仅供参考」警告 |
| 口径 | `metric=graphics` 时两卡均无图形分 → 分数返回 null + note，不拿综合分冒充 |

P4 聊天实测（SSE `/api/chat`，presale，Qwen3-8B）：
- CPU：9800X3D vs 285K → 单核 3295 / 2813、多核 18650 / 25658，综合性能指数 83.6 vs 94.2；
- GPU：RTX 5080 vs RX 9070 XT → Time Spy 32642 vs 29217，领先 3425 分（11.0%），指数 100 vs 89.5；
- 跨平台：9800X3D vs Apple M4 → 警告置顶，单核 M4 3767 领先、多核 9800X3D 18650 领先，综合 93.8 vs 90.4；
- 图形分口径：Time Spy Graphics 请求 → 两卡都缺图形分，回复「无法直接对比图形分」，未回退到综合分。

落库核对：`products` 4 行、`product_facts` 65 行（chosen 42）、`comparisons` 2 行、`evidence` 20 行（按 content_hash 去重）。

对比修复前后：GPU 的 `time_spy/port_royal/fire_strike` 曾全部落成型号数字 `5080/9070`，现已是真实分数；CPU 的 TDP 曾取到"档位枚举 65W"，现为 120W。

---

## 13. 已知边界（诚实清单）

1. **同场景但不同子版本**：`Time Spy Extreme`、`Steel Nomad Light` 已按场景后缀排除；剩下"图形分 vs 总分"未区分，接入 UL 官方结果页后再定。
2. **variant 只区分桌面/笔记本**：CPU 的桌面/移动（HX/H）还没拆；笔记本 GPU 单独入库时 ID 带 `-laptop`，不会被桌面版覆盖。
2. **跨平台 GB6 不可比**：iPhone SoC 与桌面 CPU 的 GB6 分不能同表排名，接口层未强制隔离；建议 `kind` 分组出分，而不是混一个榜。
3. **3DMark 口径**：当前取页面上"场景总分"，未区分 Graphics / CPU 子分；等用户拍板后用 `scene+metric` 复合字段。
4. **Tavily 额度**：8 产品 × 3 query 的硬上限；批量建库要走离线导入，不靠在线扫。
5. **前端未接 v2**：v1 UI 仍读 13 行手机参数；v2 的 result 已按维度组织，接法是新增渲染分支，不改布局。
6. **P4 运行副本未重建**：`p4-agent-app-1` 仍来自 worktree 且 env 为空，用户看到的还是旧行为；代码已验证，需从 `C:\FinalProjectYeb\P4Agent电商` 重建。
7. **人工覆写接口**：`PUT /facts` 已实现，前端还没有双击改值的入口。

---

## 14. 下一步（按依赖排序）

1. GPU 分数口径复核：区分图形分/总分、标注测试条件，必要时接 UL 官方结果页。
2. P4 接线：把 MCP `http://p3v2-mcp:8000/mcp`（同网络）或 `127.0.0.1:12415` 配进 P4 的工具注册，跑一次真实对话。
3. v2 前端渲染：GB6 双柱、3DMark 场景选择器、conflicts 标记、事实 tooltip（不改布局）。
4. 汽车 profile 落地：`trim` 实体、参数表、半归一评分（见 `docs/DOMAIN-ROADMAP.md`）。
5. 离线批处理：按型号清单跑 GB6 / 3DMark 建库，绕开额度。

---

## 15. 决策记录（ADR）

| ADR | 决策 | 文件 |
|---|---|---|
| 0001 | FastAPI + PostgreSQL + pgvector，放弃 SQLite | `docs/adr/0001-fastapi-postgres-pgvector.md` |
| 0002 | 事实层 EAV + 域前缀字段，不扩宽表 | `docs/adr/0002-eav-fact-layer.md` |
| 0003 | 规则优先、LLM 兜底，必须回抄证据 | `docs/adr/0003-rules-first-llm-fallback.md` |
| 0004 | 3DMark 以场景为一等维度，跨场景不出分 | `docs/adr/0004-same-scene-3dmark.md` |
| 0005 | 品类注册表驱动，评分与渲染不写死品类 | `docs/adr/0005-domain-registry.md` |
| 0006 | 同名产品按 variant 拆分，视频字幕源排除 | `docs/adr/0006-variant-and-source-hygiene.md` |
| 0007 | P4 以 MCP 客户端接入，跑分请求走确定性护栏 | `docs/adr/0007-p4-mcp-client.md` |
