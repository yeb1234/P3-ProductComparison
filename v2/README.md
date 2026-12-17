# P3F v2 · 数码性能事实与对比服务（交付总览）

P3F v2 是当前唯一生产实现：一个 FastAPI 后端 + PostgreSQL/pgvector + Redis + LangGraph，面向 CPU / GPU / 手机 SoC，把网页里的 Geekbench 6 单核/多核、3DMark 同场景分数与规格参数抽成**可追溯、有时效、带质量标记的结构化事实**，并提供四页工作台、REST API 与 MCP 工具。

> 旧 v1（React + Tavily + SQLite）已归档到仓库根 `archive/legacy-v1/`，不参与构建/部署；根目录 `README.md` 是仓库总入口，本文档是 v2 交付总览。

## 快速开始

前置：Docker Desktop / Docker Engine（Compose v2）。首次启动前在 `v2/` 下准备 `.env`：

```powershell
cd v2
copy .env.example .env
# 编辑 .env：至少填写 DEEPSEEK_API_KEY；EMBED_API_KEY 可选（不填自动降级）
cd ..
docker compose up -d --build
```

> 也可在 `v2/` 目录直接执行 `docker compose up -d --build`（compose project 名为 `v2`，数据卷为 `v2_p3v2_pgdata`）。

| 入口 | 地址 | 说明 |
|---|---|---|
| 新版工作台（中英混合 / 深色，默认） | http://127.0.0.1:12303/ | 同 `/bench`、`/bench/index.html` |
| 新版浅色 / 中文深色 / 中文浅色 | `/bench/light`、`/bench/zh`、`/bench/zh-light` | 四页顶栏可互切，共享 `/bench/assets/` |
| 经典首页 | http://127.0.0.1:12303/old | 旧 React 构建产物；`/classic` 307 到 `/old` |
| REST API / Swagger | http://127.0.0.1:12703/docs | 也可通过 12303 访问 `/api/*` |
| MCP | http://127.0.0.1:12415/mcp | streamable-http，给 P4 等下游 Agent |
| PostgreSQL + pgvector | 127.0.0.1:12503 | db `p3v2`，本地默认 `p3 / p3pass` |
| Redis | 127.0.0.1:12603 | L2 缓存 / 聊天会话 / 最近运行；非持久化、可降级 |

> 当前为**本机/内网部署形态**：无鉴权、无 TLS、12303 绑定 `0.0.0.0`，请勿直接暴露公网。安全边界与加固清单见 [`docs/SECURITY.md`](docs/SECURITY.md)。

## 交付目录

```text
v2/
├── README.md                 本文件：交付总览 + 快速开始 + 已知边界
├── CONTRIBUTING.md           开发/评审/测试/文档同步约定
├── docs/
│   ├── README.md             文档中心索引（含 ADR 目录）
│   ├── ARCHITECTURE.md       容器拓扑、模块边界、数据流、数据模型、性能设计
│   ├── API.md                REST API、MCP 工具签名、P4 兼容契约
│   ├── OPERATIONS.md         部署升级、备份恢复、配置矩阵、故障排查
│   ├── DATA-GOVERNANCE.md    严格信源规则、质量检查、字段口径
│   ├── TESTING.md            测试分层、命令、性能基线、发布检查清单
│   ├── SECURITY.md           密钥、端口、已知缺口与加固清单
│   ├── CHANGELOG.md          按日期变更记录
│   ├── DOMAIN-ROADMAP.md     品类扩展（汽车等）路线
│   ├── EXTRACTION-NOTES.md   抽取缺陷档案（历史检索背景已注明）
│   ├── examples/             /api/scan 响应示例与说明
│   └── adr/                  0001–0009 架构决策记录
├── backend/
│   ├── Dockerfile            非 root 用户 app；镜像仅打包运行所需文件
│   ├── requirements.txt      固定版本依赖（含测试依赖，见已知边界）
│   ├── app/
│   │   ├── main.py           应用入口、页面路由、静态 HTML/资源缓存与 ETag/gzip
│   │   ├── legacy_api.py     旧首页兼容：/api/chat、/api/scan/legacy、字段编辑/精修
│   │   ├── routers/          api.py（health/domains/scan/fill/products/…）、catalog.py（严格信源只读）
│   │   ├── services/         scan_service：缓存快速路径、LangGraph 编排、落库、后台 embedding
│   │   ├── db/               异步 ORM（products/product_aliases/evidence/product_facts/comparisons/run_traces）
│   │   ├── cache.py          Redis L2（扫描缓存 / 聊天会话 / 最近运行），不可用自动降级
│   │   ├── config.py         pydantic-settings 配置（见 .env.example）
│   │   ├── mcp_server.py     MCP 入口（4 个只读工具）
│   │   └── web/
│   │       ├── bench/        index.html / light.html / zh.html / zh-light.html（仅结构）
│   │       │   └── assets/   bench.css / bench-light.css / bench.js（四页共享，长缓存）
│   │       └── classic/      经典 React 构建产物（/old）
├── agent/                    与 Web 解耦，可被 scripts/eval/tests 直接调用
│   ├── graphs/               scan_graph / chat_graph / fact_fill
│   ├── domains/              electronics（已落地）、auto（占位）
│   ├── providers/            deepseek_web（唯一搜索通道）
│   ├── extract/rules.py      规则抽取 + 区间/边界校验
│   ├── resolve.py / planner.py / fuse.py / score.py / narrate.py / embed.py / llm.py
│   ├── quality.py            quality-v1 质量治理（新鲜度/置信度/冲突/异常/历史偏离）
│   ├── chat_parse.py         规则优先 + LLM 兜底意图解析
│   └── prompts/              版本化 Prompt（registry.yaml + v1/*.md）
├── scripts/                  smoke_check.py（只读冒烟）、import_legacy_sqlite.py（历史导入）
├── eval/                     golden 集 + 离线评估 run_eval.py
├── tests/                    13 个文件 / 104 个离线单测
├── docker-compose.yml        pgvector:pg16 + redis:7 + backend + mcp
├── pytest.ini
├── .dockerignore             排除 .env*、docs/tests/eval/scripts 等非运行文件
├── .env.example              配置样例（与 config.py 同步，不含真实密钥）
└── .env                      本地真实配置（已 .gitignore，不入库）
```

## 核心功能

- **四页工作台**：`/`（混合深色）、`/bench/light`（混合浅色）、`/bench/zh`（中文深色）、`/bench/zh-light`（中文浅色）；共享同一套 CSS/JS 与实时 API；2–4 款选品（渲染上限 8、兼容历史）、CPU+SoC 自动切跨平台、GPU 跨场景守卫、质量条/证据链/冲突弹窗/质量监测卡片；右下 Agent 支持「联网 MCP」开关（模型记忆优先、严格搜索路由、`web_disabled` 快速返回）。
- **统一入口**：一个 FastAPI 服务同时提供页面、`/api/chat`、`/api/scan/legacy`、V2 `/api/*`、Swagger 与经典 `/old`；`main.py` 内置 gzip、HTML 字节/ETag 缓存与 304。
- **扫描与事实补足**：`scan_graph` = `resolve → cache → (命中快速返回 | fact_fill → scan → persist)`；`fact_fill` 按缺口补搜（每产品 ≤3 条、最多 8 个产品）；Redis L2 + PG `comparisons` 回查；embedding 后台并发不阻塞返回。
- **严格信源**：`verified` 需非过期、无异常 flag，且人工校正或 `tier ≤ 2` + 校准置信度 ≥ 0.7 + 来源 URL + 原文片段；下游通过 `/api/catalog/*` 只读抽取，缺失字段显式返回 `missing`。
- **同场景硬规则**：3DMark 以场景 + 口径为一等维度，跨场景不出综合分；跨平台只比 Geekbench 6 并告警。
- **MCP**：`p3v2-mcp` 暴露 `compare_products` / `get_product_facts` / `search_products` / `benchmark_ranking`，供 P4 售前 Agent 等下游只读调用；工具签名与 catalog 响应结构为兼容契约。

## 当前验证基线（2026-12-17）

- 后端离线单测：`pytest -q` → **104 passed in 1.64s**（非 root 容器用户 `app`，不连库、不耗付费 API）。
- 离线评估：`python -m eval.run_eval` → `recall=100.00% precision=100.00% expected=14 hit=14`。
- 只读在线冒烟：`python scripts/smoke_check.py --base http://127.0.0.1:12303 --strict-redis` → 全部 PASS（具体项见 `docs/TESTING.md`）。
- 性能基线：缓存命中 `/api/scan` p50 **5.5ms**；帮助消息 **4.2ms**；重复 `similar` **8.5ms**；四页公共 JS/CSS 外链 + 版本长缓存后四页总传输 **206KB → 88.6KB（-57%）**。
- 最近一次容器：`p3v2-backend` 非 root + `/api/health` healthcheck 通过；pg/redis/backend healthy、mcp Up。

> 尚未重新执行的验证（控费/环境原因）：付费严格联网冷扫描、本地 Qwen4 加载状态下的真实记忆延迟、Headless Chrome 全量 E2E（脚本未入库）。详见 `docs/TESTING.md` §8。

## 文档导航

| 文档 | 用途 |
|---|---|
| [`docs/README.md`](docs/README.md) | 文档总索引 + ADR 目录 + 维护规则 |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | 架构拓扑 / 数据流 / 数据表 / 性能设计 / 已知边界 |
| [`docs/API.md`](docs/API.md) | REST 端点与请求响应、MCP 工具、P4 兼容约定 |
| [`docs/OPERATIONS.md`](docs/OPERATIONS.md) | 启停/升级/健康检查/备份恢复/配置矩阵/故障排查（含 pg 退出导致 backend 崩溃循环） |
| [`docs/DATA-GOVERNANCE.md`](docs/DATA-GOVERNANCE.md) | 严格信源规则、异常/冲突/新鲜度、只读消费边界 |
| [`docs/TESTING.md`](docs/TESTING.md) | 测试命令、性能基线、发布检查清单、未覆盖边界 |
| [`docs/SECURITY.md`](docs/SECURITY.md) | 密钥/端口/容器/供应链/事件响应与加固清单 |
| [`docs/CHANGELOG.md`](docs/CHANGELOG.md) | 2026-11-17 至 2026-12-17 变更记录 |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | 目录职责、代码/提示词/测试/文档同步约定 |
| 仓库根 [`../README.md`](../README.md) | 仓库总入口与交付目录 |
| 仓库根 [`../archive/README.md`](../archive/README.md) | 历史 v1/面试稿/UI 产物归档说明 |

## 已知边界

- **部署形态**：本机/内网单机；无 API 鉴权/限流/TLS；compose 中 PG 默认口令 `p3pass` 为本地演示值；下游只读目前是接口约定而非独立 DB 只读角色。详见 `docs/SECURITY.md`。
- **依赖与迁移**：`requirements.txt` 同时包含运行时与 pytest 依赖；无 Alembic 迁移（启动幂等建表/补索引），破坏性 DDL 需先备份演练。
- **PG 故障联动**：compose 仅在启动时等待 `db` healthy；若运行中 `p3v2-pg` 退出，backend 会因解析 `db` 失败进入重启循环（`socket.gaierror`），需先恢复 PG（见 `docs/OPERATIONS.md` §7.1）；mcp 暂无 healthcheck。
- **GPU / variant / 视频源**：3DMark `Time Spy Extreme` / `Steel Nomad Light` 已排除，但「图形分 vs 总分」口径仍待接 UL 官方页完善；variant 仅区分桌面/笔记本；YouTube/B 站等视频字幕源整源跳过。
- **跨平台与污染**：GB6 跨平台在接口层尚未强制按 kind 隔离（靠 `cross_platform` 告警与前端跨平台页签提示）；A vs B 文章可能把 B 规格抽到 A，当前靠来源层级与冲突记录兜底。
- **历史数据清理**：`run_traces` 与过期 `comparisons` 未自动清理；可手动按索引定期清理（先备份）。
- **汽车 / 移动端**：`auto` profile 只有字段与维度占位，无解析规则；工作台以桌面/笔记本为主，390px 下检查器与质量条在折叠下方、节点图/矩阵在容器内横向滚动。
- **开源许可**：仓库尚未声明 LICENSE；对外开源/分发前需补许可文件并核对第三方依赖许可。