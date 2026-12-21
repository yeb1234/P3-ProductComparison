<h1 align="center">P3F · 数码性能对比与严格信源平台</h1>

<p align="center">
  <strong>把跑分和规格变成带来源、置信度、原文片段与时效的结构化事实</strong><br>
  FastAPI · LangGraph · PostgreSQL / pgvector · Redis · MCP
</p>

<p align="center">
  <a href="v2/README.md">v2 交付总览</a> · <a href="v2/docs/README.md">文档中心</a> · <a href="v2/docs/ARCHITECTURE.md">架构</a> · <a href="v2/docs/API.md">API</a>
</p>

P3F 面向 CPU / GPU / 手机 SoC 的性能对比场景：从公开网页抽取 Geekbench 6 单核 / 多核、3DMark 同场景分数与规格参数，落入 PostgreSQL + pgvector；对外提供四页工作台、REST API 与只读 MCP，供下游售前 Agent / 电商消费「严格信源」。

当前交付版本为 **v2**（`v2/` 是唯一生产实现）；旧 v1 已移入 `archive/legacy-v1/`，仅作历史追溯。

## 演示

<p align="center">
  <a href="docs/demo/p3-demo.mp4"><img src="docs/demo/p3-demo.gif" width="760" alt="P3F 动态演示"></a>
</p>

<p align="center"><sub>图谱与参数矩阵 → 严格信源选品对比 → PRESALE AGENT 选品问答 · <a href="docs/demo/p3-demo.mp4">完整演示 MP4（约 49 秒）</a></sub></p>

## 核心看点

- **严格信源**：候选事实全部保留在事实层；只有同时满足「已选定 + 未过期 + 无异常 + 人工校正或 `tier <= 2` 且 `confidence >= 0.7` 且带来源 / 原文片段」才标记 `verified`。下游通过 `/api/catalog/*` 只读抽取，缺失字段显式返回 `missing`。
- **同场景硬规则**：3DMark 以「场景 + 口径（overall / graphics / cpu）」为一等维度，跨场景不生成综合分；跨平台只比 Geekbench 6，并显式告警。
- **Agent 按需取证**：`scan_graph` 支持缓存命中快路径 / `fact_fill` / `scan` / `persist`；`chat_graph` 规则解析 + 模型记忆优先，严格按需查库或联网。
- **性能与降级**：缓存命中扫描 p50 5.5ms；四页公共 CSS/JS 外链化 + 内容版本长缓存，总传输 206KB → 88.6KB（-57%）；Redis 不可用时自动降级。
- **可验证结果**：`pytest -q` 104 passed；离线 eval recall / precision 100%（14/14）；只提供 4 个只读 MCP 工具，不替下游下推荐结论。

## 数据流

```text
公开网页 / 评测源
  → 抓取与解析 → 事实抽取（规格 / Geekbench / 3DMark）
  → 去重、冲突检测、置信度与时效判定 → PostgreSQL 事实层 + pgvector
  → 四页工作台 / REST API / 只读 MCP → 下游售前 Agent
```

四页工作台共享 `/bench/assets/` 静态资源：`/`（中英混合深色）、`/bench/light`、`/bench/zh`、`/bench/zh-light`；经典 React 首页保留在 `/old`。

## 快速开始

前置：Docker Desktop（Compose v2）。先在 `v2/` 下复制 `.env.example` 为 `.env`，填入 `DEEPSEEK_API_KEY`（`EMBED_API_KEY` 可选，未填时 embedding 自动降级）。

```powershell
docker compose up -d --build
```

| 入口 | 地址 |
|---|---|
| 工作台（默认） | <http://127.0.0.1:12303/> |
| REST API / Swagger | <http://127.0.0.1:12703/docs> |
| MCP（给下游 Agent） | <http://127.0.0.1:12415/mcp> |
| PostgreSQL / Redis | `127.0.0.1:12503` / `127.0.0.1:12603` |

仅用于本机 / 内网开发演示：默认未启用 API 鉴权与 TLS，请勿直接暴露公网；上线前先读 [`v2/docs/SECURITY.md`](v2/docs/SECURITY.md)。

## 文档

- [v2/README.md](v2/README.md)：交付总览、路由表、目录与边界
- [v2/docs/README.md](v2/docs/README.md)：文档中心索引（含 ADR）
- [ARCHITECTURE.md](v2/docs/ARCHITECTURE.md) · [API.md](v2/docs/API.md) · [DATA-GOVERNANCE.md](v2/docs/DATA-GOVERNANCE.md)
- [OPERATIONS.md](v2/docs/OPERATIONS.md) · [TESTING.md](v2/docs/TESTING.md) · [SECURITY.md](v2/docs/SECURITY.md)
- [CHANGELOG.md](v2/docs/CHANGELOG.md) · [archive/README.md](archive/README.md)

## 边界与许可

仓库当前尚未声明开源许可证（LICENSE）；对外分发前请补充许可文件并确认第三方依赖许可。内部交付以 `v2/` 与根目录 `docker-compose.yml` 为准。