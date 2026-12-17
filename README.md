# P3F · 数码性能对比与严格信源平台

P3F 面向 CPU / GPU / 手机 SoC 的性能对比场景：把公开网页里的 Geekbench 6 单核/多核、3DMark 同场景分数与规格参数抽取为**带来源、置信度、原文片段与时效**的结构化事实，落入 PostgreSQL + pgvector；对外提供四页工作台、REST API 与 MCP 工具，供下游售前 Agent / 电商只读消费「严格信源」。

**当前交付版本：v2（本仓库唯一生产实现）**。旧 v1（React + Tavily + SQLite）已整体移入 `archive/legacy-v1/`，仅作历史追溯，不参与部署。

## 快速开始

前置：Docker Desktop（Compose v2），Windows / macOS / Linux 均可。首次运行前在 `v2/` 下准备 `.env`（从 `.env.example` 复制并填入 `DEEPSEEK_API_KEY`；`EMBED_API_KEY` 可选，未填时 embedding 自动降级）。

```powershell
cd P3F
# 首次：在 v2/ 下复制 .env.example 为 .env，并填入 DEEPSEEK_API_KEY（EMBED_API_KEY 可选）
docker compose up -d --build
```

| 入口 | 地址 | 说明 |
|---|---|---|
| 新版工作台（中英混合 / 深色，默认） | http://127.0.0.1:12303/ | 四页共享 `/bench/assets/` 静态资源；浅色 `/bench/light`，纯中文 `/bench/zh`、`/bench/zh-light` |
| 经典首页 | http://127.0.0.1:12303/old | React 构建产物，兼容旧书签；`/classic` 307 跳转 |
| REST API / Swagger | http://127.0.0.1:12703/docs | OpenAPI 文档；服务同端口 12303 亦可访问 `/api/*` |
| MCP（给 P4 等下游 Agent） | http://127.0.0.1:12415/mcp | streamable-http，4 个只读工具 |
| PostgreSQL（pgvector） | 127.0.0.1:12503 | db `p3v2`，本地默认 `p3 / p3pass`（仅本机监听） |
| Redis（L2 缓存 / 会话 / 最近运行） | 127.0.0.1:12603 | 非持久化，不可用时自动降级 |

> 仅用于本机/内网开发演示：当前未启用 API 鉴权与 TLS，请勿直接暴露公网；上线前请阅读 `v2/docs/SECURITY.md`。

## 交付目录

```text
P3F/
├── README.md                  仓库入口（本文件）
├── docker-compose.yml         统一启动入口：name: v2 + include ./v2/docker-compose.yml
├── archive/                   历史归档（不参与构建/测试/部署）
│   ├── README.md
│   ├── legacy-v1/             v1 代码、旧文档、备份、占位文档、死代码
│   ├── interview-notes/       早期面试讲解稿
│   └── ui-design-runs/        早期 UI 设计运行产物
└── v2/                        ★ 当前交付代码与文档
    ├── README.md              交付总览与快速开始
    ├── CONTRIBUTING.md        开发与维护约定
    ├── docs/                  文档中心（架构 / API / 运维 / 治理 / 测试 / 安全 / 变更日志 / ADR）
    ├── backend/               FastAPI 应用、ORM、静态四页工作台、MCP 服务
    ├── agent/                 与 Web 解耦的 LangGraph、检索、抽取、质量与评分核心
    ├── tests/                 104 个离线单测
    ├── eval/                  golden 集与离线评估脚本
    ├── scripts/               运维/迁移/冒烟脚本
    ├── docker-compose.yml     4 容器编排（db / redis / backend / mcp）
    └── .env.example           配置样例（不含真实密钥）
```

## 核心能力（v2）

- **统一入口**：一个 FastAPI 进程同时服务四页工作台（中英混合/纯中文 × 深/浅色）、`/old` 经典首页、两套 REST API 与 Swagger。
- **严格信源**：事实层保留全部候选；满足「已选定 + 未过期 + 无异常标记 + 人工校正或 `tier ≤ 2` 且 `confidence ≥ 0.7` 且带来源/原文片段」才对外标记 `verified`；下游通过 `/api/catalog/*` 只读抽取，缺失字段显式返回 `missing`。
- **同场景硬规则**：3DMark 以场景 + 口径（overall / graphics / cpu）为一等维度，跨场景不出综合分；跨平台（桌面 CPU vs 手机 SoC）只比 Geekbench 6 并显式告警。
- **LangGraph 流程**：`scan_graph`（缓存命中快速路径 / fact_fill / scan / persist）、`chat_graph`（规则解析 + 模型记忆优先，严格按需查库/联网）、`fact_fill`（缺口补搜）。
- **性能基线（2026-12-17 实测）**：缓存命中扫描 p50 5.5ms，帮助消息 4.2ms，重复 `similar` 8.5ms；四页公共 CSS/JS 外链化 + 内容版本长缓存，四页总传输 206KB → 88.6KB（-57%）。
- **质量**：`pytest -q` 104 passed；离线 eval recall/precision 100%（14/14）。

更完整的架构、接口契约、部署运维、测试验收与故障排查请从 **[`v2/README.md`](v2/README.md)** 或 **[`v2/docs/README.md`](v2/docs/README.md)** 进入。

## 文档导航

| 文档 | 用途 |
|---|---|
| [`v2/README.md`](v2/README.md) | 交付总览、路由表、目录说明、快速开始与已知边界 |
| [`v2/docs/README.md`](v2/docs/README.md) | 文档中心索引（含 ADR 目录） |
| [`v2/docs/ARCHITECTURE.md`](v2/docs/ARCHITECTURE.md) | 当前系统架构、数据流、存储与模块边界 |
| [`v2/docs/API.md`](v2/docs/API.md) | REST API、MCP 工具签名、下游兼容契约 |
| [`v2/docs/OPERATIONS.md`](v2/docs/OPERATIONS.md) | 部署、升级、备份恢复、健康检查与故障排查 |
| [`v2/docs/DATA-GOVERNANCE.md`](v2/docs/DATA-GOVERNANCE.md) | 严格信源规则、质量检查与字段口径 |
| [`v2/docs/TESTING.md`](v2/docs/TESTING.md) | 测试分层、执行命令、性能基线与发布验收 |
| [`v2/docs/SECURITY.md`](v2/docs/SECURITY.md) | 密钥管理、端口暴露、已知安全边界与加固清单 |
| [`v2/docs/CHANGELOG.md`](v2/docs/CHANGELOG.md) | 版本变更记录 |
| [`archive/README.md`](archive/README.md) | 历史归档说明（v1 等，不参与交付） |

## 许可与交付说明

当前仓库尚未声明开源许可证（LICENSE）。对外分发或开源前请先补充合适的许可文件并确认第三方依赖许可；内部交付请以 `v2/` 目录与根目录 Compose 为准。