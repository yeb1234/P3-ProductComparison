# ADR-0009: 性能优化、共享资源外链化与商业交付目录/文档体系

- 状态：Accepted
- 日期：2026-12-17
- 相关：ADR-0001（底座）、ADR-0007（P4 MCP 契约）、`docs/ARCHITECTURE.md`、`docs/OPERATIONS.md`、`docs/TESTING.md`

## Context

1. 2026-12-17 前后端性能审计发现：
   - 后端/Agent 每次 LLM、搜索与 Embedding 请求都新建 `httpx` 连接；`/api/scan` 缓存命中仍构建/编译 LangGraph 并写 PG `RunTrace`；embedding 同步阻塞扫描返回；`similar` 每次重复调用外部 embedding；`push_recent` 产生多次 Redis RTT；静态 HTML 每次读盘且无压缩/ETag。
   - 四页工作台各自内联 190–195KB 的 CSS/JS（大量重复），跨页切换重复下载，HTML 冷启动体积大。
2. 仓库长期混放 v1 代码/文档/面试稿/UI 运行产物与 v2 实现，根 `README.md`、`ARCHITECTURE_V2.md` 等仍描述 Tavily/旧端口；缺少商业交付常见的 API、运维、数据治理、测试、安全、变更日志与文档索引。
3. 历史容器以 root 运行、`.dockerignore` 未排除文档/测试/eval、`.env.example` 缺少部分现行配置项；`p3v2-backend` 无 healthcheck，曾在 `p3v2-pg` 退出后陷入 `socket.gaierror` 崩溃循环。

## Decision

1. **请求路径与缓存（一阶段）**
   - `agent/llm.py`、`deepseek_web.py`、`embed.py` 惰性复用 `httpx.AsyncClient`（事件循环变化校验 + `aclose`）。
   - `scan_service.scan` 在 `refresh=false` 时走「resolve → cache key → Redis/PG 查询」快速路径，命中不编译图、不写 `RunTrace`；embedding 在持久化后调度后台并发任务并设整批超时；`similar` 缓存查询向量；帮助消息跳过 chat graph 编译/会话写；`push_recent` 使用单次 pipeline；补齐 `evidence.url` 与 `comparisons.expires_at` 索引。
   - HTML 响应进程内缓存字节 + ETag/Last-Modified + gzip + 304。
2. **共享前端资源（二阶段）**
   - 四页 HTML 只保留结构与 `window.P3_LANG`，公共样式/脚本拆到 `backend/web/bench/assets/{bench.css,bench-light.css,bench.js}`；HTML 用 `?v=__P3_ASSET_V__` 引用，版本由三资源 `mtime_ns+size` 摘要注入并计入 HTML ETag。
   - `/bench/assets/{filename}` 白名单 3 文件，带长缓存 `public, max-age=31536000, immutable`、gzip、ETag/Last-Modified、304；其余路径 404；HTML 保持 `max-age=300`。
   - 取舍：首屏 `/` 冷启动总传输略增约 1.6KB（CSS/JS 独立请求），换取跨页共享缓存后四页总传输下降 57%；接受。
3. **交付目录与文档体系**
   - 根目录只保留 `README.md`、`docker-compose.yml`、`.gitignore`、`v2/`、`archive/`；v1 代码/旧文档/面试稿/UI 运行产物统一移入 `archive/`（保留不删除）；v2 为唯一生产与交付主体。
   - 清理过时占位 `v2/frontend/` 与死代码 `agent/providers/tavily.py`；游离 `scan3.json` 作为示例响应移入 `docs/examples/`。
   - 新建 `v2/docs/` 索引与 ARCHITECTURE / API / OPERATIONS / DATA-GOVERNANCE / TESTING / SECURITY / CHANGELOG，新增 `CONTRIBUTING.md` 与本 ADR；`v2/README.md` 收敛为交付入口。
   - `.env.example` 与 `config.py` 同步；`.dockerignore` 收紧；Dockerfile 非 root `app` 用户；compose 为 backend 增加 healthcheck、mcp 依赖 backend healthy。
   - 严格信源、同场景 3DMark、P4 MCP 工具签名与 `/api/catalog/*` 响应结构保持不变。

## Consequences

- 正面：缓存命中扫描 p50 11.9→5.5ms；帮助消息 9.0→4.2ms；重复 `similar` 223.1→8.5ms；四页 HTML+资源总传输 206KB→88.6KB；仓库根可读性与交付导航明显提升；部署/备份/故障排查/安全边界有据可循；容器默认非 root 且有 backend healthcheck。
- 代价/约束：静态资源改动需重建镜像；HTML 引用版本与 ETag 随资源变化刷新；`p3v2-pg` 退出后 backend 仍会进入重启（compose 仅在启动时等待 healthy，后续靠巡检/监控发现）；仍无鉴权/TLS/只读 DB 角色，定位保持本机/内网；浏览器 E2E 自动化脚本未入库；历史 `run_traces`/过期 `comparisons` 未自动清理。
- 后续候选（未在本 ADR 执行）：拆分 `requirements-dev.txt`、加 API 鉴权与限流、PG 只读角色、Alembic 迁移、ANN 索引、Headless E2E 脚本与 CI、LICENSE 选型。