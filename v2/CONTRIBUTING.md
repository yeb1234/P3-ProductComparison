# 开发与维护约定（Contributing）

本仓库当前生产实现为 `v2/`，历史 v1 位于根 `archive/legacy-v1/`，**不要修改归档内容来修 v2 Bug**。改代码前先读 `v2/README.md` 与 `docs/ARCHITECTURE.md`，并保持 `docs/` 同步。

## 1. 本地开发流程

1. 准备 `v2/.env`（从 `.env.example` 复制；真实 key 不入库）。
2. 启动/构建：

   ```powershell
   docker compose up -d --build
   ```

3. 改动后最小验证（以下命令在仓库根 `P3F/` 执行）：

   ```powershell
   # 104 个离线单测（挂载本地代码到镜像，不依赖数据库）
   docker run --rm --entrypoint sh `
     -v "${PWD}\v2\tests:/app/tests:ro" `
     -v "${PWD}\v2\agent:/app/agent:ro" `
     -v "${PWD}\v2\backend\app:/app/app:ro" `
     p3v2-backend:1.0 -lc "cd /app && PYTHONPATH=/app pytest -q"

   # 离线抽取评估（不联网）
   docker run --rm -w /app -e PYTHONPATH=/app `
     -v "${PWD}\v2\agent:/app/agent:ro" `
     -v "${PWD}\v2\backend\app:/app/app:ro" `
     -v "${PWD}\v2\eval:/app/eval:ro" `
     p3v2-backend:1.0 python -m eval.run_eval

   # 只读在线冒烟（不触发付费搜索）
   python v2\scripts\smoke_check.py --base http://127.0.0.1:12303
   ```

4. 改动 `docker-compose.yml` / `Dockerfile` / 静态资源 / 路由后需重建并重新跑冒烟；改动 Prompt 后需更新 `agent/prompts/registry.yaml` 版本与 sha256 并以测试/评估验证。

## 2. 目录职责（不要混放）

| 目录 | 放什么 | 不放什么 |
|---|---|---|
| `v2/backend/app/` | FastAPI 路由、ORM、缓存封装、扫描服务编排、MCP 入口 | 纯算法/抽取规则（放 `agent/`） |
| `v2/backend/web/` | 四页工作台 HTML 与共享 `bench/assets`、经典版 `/old` 构建产物 | 临时截图、设计草稿 |
| `v2/agent/` | 与 Web 解耦的解析、规划、检索、抽取、融合、质量、评分、LangGraph、Prompt | 请求对象 / FastAPI 路由 |
| `v2/tests/` | 离线单测（不连库、不耗付费 API） | 一次性脚本、fixture 大文件 |
| `v2/eval/` | golden 数据与离线评估入口 | 报告产物（不要入库） |
| `v2/scripts/` | 可重复运行的运维/迁移/冒烟脚本（附 `README.md`） | 临时排查脚本 |
| `v2/docs/` | 当前有效文档、ADR、示例 | 历史 v1 文档（放根 `archive/`） |

## 3. 代码与工程约定

- Python 3.12 + async；类型标注 + `from __future__ import annotations`；注释与用户可读文案以中文为主。
- 路由只做参数校验与编排，核心业务留在 `agent/` 或 `app/services/`；`agent/` 不 import `app.*`（保持可独立测试/被 scripts/eval 调用）。
- 严格信源语义不可放宽：`verified` 判定、同场景 3DMark 守卫、跨平台告警、缺失字段 `missing` 均为契约；改规则必须走 ADR + 新增/更新 `tests/test_quality.py`。
- 提示词放 `agent/prompts/v1/*.md` 并通过 `registry.yaml` 版本化；禁止把长 Prompt 硬编码进 Python。
- 密钥只从环境变量读取；日志不打印 key、Authorization、完整证据原文。
- 静态工作台四页必须同步；公共样式/脚本改 `backend/web/bench/assets/`，HTML 只保留结构并保留 `__P3_ASSET_V__` 版本占位符。

## 4. 测试与文档同步

- 新增/修改解析、抽取、评分、质量、缓存、资源路由行为时，在 `v2/tests/` 补离线单测；目标保持全量 `pytest -q` 通过。
- 变更 API 形状、MCP 工具签名、端口、环境变量、镜像/容器名时，同步更新 `docs/API.md`、`docs/OPERATIONS.md`、`.env.example` 与 `CHANGELOG.md`。
- 涉及性能的改动请提供前后数据（p50/p95、传输体积或数据库行数），记入 `docs/TESTING.md` 或 `CHANGELOG.md`。
- 提交前跑一次 `scripts/smoke_check.py`；不提交真实 `.env`、数据库导出、测试报告、截图或 `node_modules`。

## 5. 提交与评审

- 提交信息建议采用 `<area>: <变更>`，例如 `api: 补充 smoke check 脚本`、`docs: 增加运维 Runbook`、`agent: 修复 3DMark 口径解析`。
- 评审关注点：是否破坏严格信源/只读边界、是否引入付费联网调用或密钥泄漏、是否同步四页前端与文档、是否补充回归测试。
- 不主动扩大范围清理用户文件；历史材料只归档不删除，确需删除须先确认。