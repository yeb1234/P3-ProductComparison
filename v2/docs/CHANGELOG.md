# 变更记录（CHANGELOG）

本项目采用按日期记录的方式维护；版本号暂沿用应用内 `2.0.0`，发布制品以镜像 tag `p3v2-backend:1.0` 与代码快照为准。

## 2026-12-17 — 商业交付结构整理与文档体系

### 目录与仓库卫生

- 根目录只保留 `README.md`、`docker-compose.yml`、`.gitignore`、`v2/`、`archive/`；旧 v1 的 `backend/`、`frontend/`、`scripts/`、`start-all.bat`、`docker-compose.legacy-v1.yml`、备份 compose、旧 `.env`/`.env.example`、`style.json` 与 v1 根文档统一归档到 `archive/legacy-v1/`；面试稿与 UI 设计运行产物归档到 `archive/interview-notes/`、`archive/ui-design-runs/`。
- 重写根 `README.md` 为 v2 交付入口与导航；新增 `archive/README.md`、根 `.gitignore` 扩充（密钥、缓存、日志、构建产物、OS 文件）。
- 删除 v2 中失效的 `frontend/README.md` 占位目录（已有四页工作台）；将游离的 `v2/scan3.json` 移入 `docs/examples/sample-scan-response.json` 并加说明；将未被引用的 `agent/providers/tavily.py` 移入归档死代码目录。
- `.dockerignore` 收紧为仅保留运行必要内容（排除 `.env*`、docs/tests/eval/scripts/frontend、Markdown 等），降低误打密钥与无关文件风险。
- `v2/.env.example` 补齐 `config.py` 已有但样例缺失的配置项（`ENV`、`EMBED_TIMEOUT`、`EMBED_BATCH_TIMEOUT`、`QUALITY_VERSION`、`FACT_*_DAYS`）。

### 交付化与安全基线

- `backend/Dockerfile` 改为非 root 用户 `app` 运行并 chown `/app`；`docker-compose.yml` 为 `backend` 增加 `/api/health` healthcheck，`mcp` 改为依赖 `backend` healthy。
- 新增只读冒烟脚本 `v2/scripts/smoke_check.py`（健康检查、只读 API、四页工作台与共享资源缓存头、`/old`、`/classic` 307），不触发付费搜索。
- 新增文档体系：`v2/CONTRIBUTING.md`；`v2/docs/README.md`、`ARCHITECTURE.md`、`API.md`、`OPERATIONS.md`、`DATA-GOVERNANCE.md`、`TESTING.md`、`SECURITY.md`、`CHANGELOG.md`、`adr/0009-delivery-structure-and-perf.md`、`examples/README.md`；更新 `EXTRACTION-NOTES.md` 标注历史 Tavily 背景，修正 ADR-0007 对旧架构文档的引用、ADR-0001 增加端口变更注记。
- `v2/README.md` 精简为交付总览 + 导航，历史实测细节保留在本变更记录与 `TESTING.md`。

### 验证

- `pytest -q`：**104 passed in 1.64s**（非 root 容器用户 `app`）；`eval.run_eval`：recall/precision 100%（`expected=14 hit=14`）。
- 重建镜像后 `p3v2-backend` 状态 `healthy`、`User=app`，`p3v2-mcp` `Up`、`User=app`；`/api/health` `status=ok`、`redis=ok`、`quality=quality-v1`。
- `python v2/scripts/smoke_check.py --base http://127.0.0.1:12303 --strict-redis`：**12/12 PASS**（四页工作台与共享资源、长缓存/ETag、`/old` 200、`/classic` 307）。

## 2026-12-17 — 性能优化二阶段：四页公共 CSS/JS 外链化与资源长缓存

- 将四份工作台 HTML 内联的 CSS/JS 拆为共享资源：`backend/web/bench/assets/bench.css`（61,380B）、`bench-light.css`（65,601B）、`bench.js`（104,901B）；四页 HTML 仅保留结构（21.8–21.9KB）与 `window.P3_LANG`。
- `backend/app/main.py` 增加 `_bench_asset_version()`（三资源 `mtime_ns+size` 10 位摘要）、HTML 版本注入 `__P3_ASSET_V__` 与资源版本计入 HTML ETag；新增 `/bench/assets/{filename}` 白名单路由（其余路径 404），带 gzip、ETag/Last-Modified、`Cache-Control: public, max-age=31536000, immutable`、支持 304；HTML 保持 `public, max-age=300`。
- 实测：`/bench/zh-light` HTML raw 195,023B → 21,904B（-88.8%），gzip 51,573B → 6,842B（-86.7%）；四页 fresh profile 总传输 206,009B → 88,630B（-57.0%）；同主题第二页约 7.1KB（-86%）。
- 新增 2 个资源缓存单测：`test_bench_assets_response_long_cache_and_whitelist`、`test_bench_html_injects_asset_version_and_etag`；`pytest -q` 102 → **104 passed**（3.02s）；eval 14/14；重建镜像后四页 Headless Chrome 回归通过（节点重叠 0、横向溢出 0、console/HTTP 错误 0）。

## 2026-12-17 — 性能优化一阶段：后端 / Agent 请求路径与缓存

- `agent/llm.py`、`agent/providers/deepseek_web.py`、`agent/embed.py` 复用 `httpx.AsyncClient`（含事件循环变化校验与 `aclose()`）。
- `backend/app/services/scan_service.py` 扫描缓存命中快速路径（`resolve_scan_targets` + cache key + Redis/PG 查询），命中时不编译 LangGraph、不写 PG `RunTrace`；embedding 持久化后置后台并发任务（单请求/整批超时，失败不阻塞）；client/embedder/LLM 单例；`similar_products` 查询向量 Redis 缓存。
- `agent/graphs/chat_graph.py` 帮助消息跳过图编译与 Redis 会话写；`backend/app/cache.py` 的 `push_recent` 合并为单次 pipeline；`main.py` 静态 HTML 字节缓存、ETag/304、`GZipMiddleware(minimum_size=800)`；ORM/`init_db` 补齐 `ix_evidence_url`、`ix_comparisons_expires_at` 索引。
- 实测：`/api/scan` 缓存命中 p50 11.9 → 5.5ms；`/api/scan/legacy` 12.0 → 6.6ms；`/api/chat` 帮助 9.0 → 4.2ms；`/api/products/similar` 重复查询 223.1 → 8.5ms；命中 15 次扫描期间 `run_traces` 0 新增（442 → 442）；`/bench/zh-light` gzip 传输 51,573B（原 195,023B 无压缩）。
- 新增 `tests/test_perf_opt.py`；`pytest -q` 99 → **102 passed**；eval 14/14；镜像重建与接口实测通过。

## 2026-12-16 — UI v3、质量治理 quality-v1 与全量回归

- 四页工作台视觉 v3：字体换为 `Segoe UI Variable / Segoe UI / PingFang SC / Microsoft YaHei UI` 体系，统一字号阶梯（辅助 11.5–12px、正文 13.5–14px、表格 14.5–15px、标题 22px），去掉窄体大写与宽字距；节点/按钮/标签/卡片/弹窗圆角与间距统一；质量条移到选中对象下方首屏可见；MCP 质量监测改为卡片网格；证据链/冲突弹窗显示新鲜度、严重度与差异百分比。
- 质量治理 `quality-v1`：新鲜度窗口（跑分 120/365 天、规格 365/730 天）、校准置信度、冲突分级与高冲突封禁、常理异常检查（区间/核心线程/GB6 比例/3DMark 比例/安兔兔版本/功耗）、历史偏离保护；写入 `/api/health`、扫描/目录/提取响应与前端展示。
- 工作台交互：四页共享脚本支持多产品（2–4 选品，渲染上限 8）、CPU+SoC 自动跨平台页签、GPU 跨场景守卫提示；右下 Agent 增加「联网 MCP」开关（`localStorage p3_network_mcp`）与严格搜索路由；模型记忆优先与 `web_disabled` 快速返回分支落地。
- 测试与回归：`pytest -q` **99 passed**（新增 `tests/test_quality.py`）；eval 14/14；Headless Chrome 四页多分辨率（1470×956 / 1366×768 / 1920×1080 / 390×844）与选品器/证据链/质量弹窗交互通过，console/HTTP 错误 0；成功导入 v1 SQLite 22 条历史（`kind=legacy`）。

## 2026-11-25 — 严格信源、事实层与测试基线

- 严格信源只读接口 `/api/catalog/*`（目录/单产品/批量 extract/证据快照）与质量口径落地，下游电商只读抽取；`/api/health` 暴露 redis/模型/quality/graphs。
- 事实补足 LangGraph、聊天 LangGraph（规则优先 + LLM 兜底）、扫描持久化与 Redis L2 缓存稳定；`pytest -q` **62 passed**；离线 eval recall/precision 100%（14/14）。

## 2026-11-17 — P3 v2 底座落地

- 采用 FastAPI + PostgreSQL/pgvector + Redis + LangGraph 重构 v2（参见 ADR-0001～0008）：事实层 EAV、证据哈希、同场景 3DMark、品类注册表、variant 拆分与视频源排除、P4 MCP 客户端接入与确定性护栏。
- 旧 v1（React + Tavily + SQLite）保留为历史参照；后续（2026-12-17）已整体归档到根 `archive/legacy-v1/`，v2 为唯一生产实现。