# 归档说明（Archive）

本目录保存 P3 项目的历史资料，**不参与当前部署、构建与测试，也不是对外交付主体**。

| 路径 | 内容 | 状态 |
|---|---|---|
| `legacy-v1/backend/`、`frontend/`、`scripts/`、`start-all.bat`、`docker-compose.legacy-v1.yml` | v1 单体 FastAPI + React/Vite + Tavily/SQLite 实现 | 仅历史参考；v1 服务已停用，端口 8001 / 5173 / 12304 不再作为交付入口 |
| `legacy-v1/docs/` | v1 的 `README-v1.md`、`FLOWCHART.md`、`OPTIMIZATION_LOG.md`、`TEST_REPORT.md` 与早期 `ARCHITECTURE_V2.md` | 内容与当前 v2 架构/端口不一致，仅供追溯 |
| `legacy-v1/backups/` | 旧 `docker-compose.yml.bak` / `.bak2` | 备份，不参与运行 |
| `legacy-v1/.env`、`.env.example` | v1 遗留配置（含旧变量名，密钥不入库） | 已由 `.gitignore` 忽略 |
| `legacy-v1/v2-frontend-placeholder-README.md` | v2 早期占位说明（当时 v2 还没有前端） | 当前 v2 前端在 `v2/backend/web/`，此说明已失效 |
| `legacy-v1/dead-code/tavily_provider.py` | 已不再被任何代码引用的 Tavily Provider | 现行唯一搜索通道是 DeepSeek 内置 `web_search` |
| `interview-notes/` | 早期面试讲解稿（基于 v1 架构） | 非交付文档，引用前需按 v2 现状核对 |
| `ui-design-runs/` | 早期 UI 设计运行记录与截图产物 | 非交付文档 |

## 当前生产入口

- 代码与文档：`v2/`（入口见 `v2/README.md` 与 `v2/docs/README.md`）
- 启动入口：仓库根目录 `docker-compose.yml`（`include: ./v2/docker-compose.yml`）

> 归档内容如确需重新运行，请先核对端口、依赖和配置；不要直接用于生产环境。