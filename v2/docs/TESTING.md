# 测试、验收与性能基线

> 最后核对：2026-12-17 · 当前基线：**104 passed**；离线 eval **100%（14/14）**；只读 smoke 全部 PASS（见 §6）
> 所有命令默认在仓库根 `P3F/` 以 PowerShell 7 执行；镜像为本地构建的 `p3v2-backend:1.0`。

## 1. 测试分层

| 层次 | 范围 | 是否联网 / 连库 | 入口 |
|---|---|---|---|
| 离线单测 | `agent` 纯函数、LangGraph 图逻辑、解析/抽取/融合/评分/质量、FastAPI 静态资源缓存、旧接口兼容 | 不联网、不连真实 PG（fake/mock 依赖） | `pytest -q`（`v2/tests/`，104 用例） |
| 离线评估 | golden 抽取集（CPU GB6、GPU 3DMark、SoC 中英混合） | 不联网 | `python -m eval.run_eval` |
| 只读在线冒烟 | 健康检查、只读 API、四页工作台与共享资源缓存头、`/old`、`/classic` | 只访问本机已启动服务；不触发扫描/付费搜索 | `python v2/scripts/smoke_check.py` |
| 人工/历史全量回归 | 四页工作台 Headless Chrome（多分辨率、交互、选品器、Agent、证据/质量页签） | 需真实服务、真实数据；历史为临时脚本，未纳入仓库自动化 | 见 §5 回归记录与边界 |

## 2. 离线单测

`v2/tests/` 当前 13 个测试文件、104 个用例：

- `test_chat_graph.py`、`test_chat_parse.py`：聊天路由、记忆/严格搜索/证据追问、帮助快速路径、联网开关；
- `test_scan_graph.py`、`test_fact_fill_graph.py`：扫描与补足 LangGraph 状态、缓存/持久化编排；
- `test_extract_rules.py`、`test_resolve.py`、`test_fuse.py`、`test_score.py`：规则抽取、名称解析/variant、冲突融合、同场景评分；
- `test_quality.py`：新鲜度、置信度校准、冲突/异常、严格信源、读写侧审计；
- `test_evidence.py`、`test_prompts.py`：证据回抄、Prompt 版本/sha 校验；
- `test_legacy_api.py`：`/api/scan/legacy`、`/api/chat` 等旧首页兼容字段；
- `test_perf_opt.py`：ETag 弱匹配/列表/`*`、资源长缓存与白名单、HTML 资源版本注入、扫描目标解析与 embedding 快照裁剪。

执行（挂载本地代码到镜像，避免依赖已构建镜像里的旧代码）：

```powershell
# 在仓库根 P3F/ 执行
docker run --rm --entrypoint sh `
  -v "${PWD}\v2\tests:/app/tests:ro" `
  -v "${PWD}\v2\agent:/app/agent:ro" `
  -v "${PWD}\v2\backend\app:/app/app:ro" `
  p3v2-backend:1.0 -lc "cd /app && PYTHONPATH=/app pytest -q"
```

预期：`104 passed`（2026-12-17 非 root 容器用户 `app` 实测 `104 passed in 1.64s`；此前性能优化阶段实测 3.02s，差异属正常波动）。若容器内没有挂载 `pytest.ini`，pytest 仍从 `/app/tests` 发现用例；不要对只读挂载执行 `compileall` 之类会写 `__pycache__` 的操作。

## 3. 离线评估

```powershell
docker run --rm -w /app -e PYTHONPATH=/app `
  -v "${PWD}\v2\agent:/app/agent:ro" `
  -v "${PWD}\v2\backend\app:/app/app:ro" `
  -v "${PWD}\v2\eval:/app/eval:ro" `
  p3v2-backend:1.0 python -m eval.run_eval
```

预期输出：`recall=100.00% precision=100.00% expected=14 hit=14`（3 份 golden：`cpu_gb6.json`、`gpu_3dmark.json`、`soc_mixed_cn.json`）。

> 评估只覆盖离线抽取规则/融合，不验证实时网页变化；每次改 Prompt/抽取规则都应同时跑单测与 eval。

## 4. 只读在线冒烟

服务启动后执行（宿主机有 Python 3.10+ 即可，仅标准库）：

```powershell
python v2\scripts\smoke_check.py --base http://127.0.0.1:12303 --strict-redis
```

检查内容：`/api/health`（status/redis/quality）、`/api/domains`、`/api/recent`、`/api/catalog/products`、四页工作台 HTML 的版本化资源引用、`/bench/assets/{bench.css,bench-light.css,bench.js}` 的 200 + 长缓存/ETag、`/old` 200、`/classic` 307 到 `/old`。脚本只做 GET/读请求，不会触发 DeepSeek 搜索。

## 5. 性能基线与历史验收记录（2026-12-17）

### 5.1 后端/Agent 实测（本机 Docker live）

| 指标 | 优化前 | 优化后 | 变化 |
|---|---|---|---|
| `POST /api/scan` 缓存命中 p50（15 次） | 11.9ms | **5.5ms**（p95 6.8ms） | 约 -54% |
| `POST /api/scan/legacy` 缓存命中 p50（15 次） | 12.0ms | **6.6ms**（p95 8.9ms） | 约 -45% |
| 缓存命中期间 `run_traces` 新增行数（15 次） | 每次 +1 | **0（442 → 442）** | 读路径不写 PG |
| `POST /api/chat` 帮助消息 p50（10 次） | 9.0ms | **4.2ms**（p95 4.9ms） | 约 -53%（跳过图编译） |
| `GET /api/products/similar` 重复查询 p50 | 223.1ms（首次 388.8ms） | **8.5ms**（换大小写 6.9ms） | 约 -97%（查询向量缓存） |
| `/api/health` p50 | 4.4ms | 4.4ms | 保持 |
| `/api/catalog/products?limit=200` p50 | 10.6ms | 10.6ms | 保持 |

实现要点：LLM/搜索/Embedding 复用 `httpx.AsyncClient`；扫描缓存快速路径不编译 LangGraph、不写 `RunTrace`；embedding 后台并发 + 整批超时；聊天帮助快速路径；`push_recent` pipeline 合并；`evidence.url`、`comparisons.expires_at` 索引幂等补齐。

### 5.2 前端静态资源实测

| 指标 | 拆分前 | 拆分后 | 变化 |
|---|---|---|---|
| `/bench/zh-light` HTML raw | 195,023B | **21,904B** | -88.8% |
| `/bench/zh-light` HTML gzip 传输 | 51,573B | **6,842B** | -86.7% |
| 四页 fresh profile 总传输（1470×956） | 约 206,009B | **88,630B** | -57.0% |
| 同主题第二页（如 `/` → `/bench/zh`） | 约 51KB | **7.1KB** | 约 -86% |
| 首屏 `/` 冷启动总传输 | 51,126B | 52,714B | 因 CSS/JS 独立请求略增约 1.6KB（可接受） |
| 条件请求 `If-None-Match` | 支持缺失 | **304 / 0B body** | ETag + Last-Modified 生效 |
| 资源缓存头 | 无独立资源 | `public, max-age=31536000, immutable` | 白名单 3 文件，其余 404 |

资源：`backend/web/bench/assets/bench.css`（61,380B）、`bench-light.css`（65,601B）、`bench.js`（104,901B）；四页 HTML 均只保留结构（21.8–21.9KB）。实测四页 8 行参数矩阵 / 7 节点、节点重叠 0、横向溢出 0、质量条首屏可见（1470×956 top=236；1366×768 与 1920×1080 均首屏），390×844 无 body 横向溢出（节点图/矩阵容器内横向滚动）；console error / 未捕获异常 / HTTP≥400 均为 0。

> 上述浏览器全量回归使用本机 Headless Chrome 临时脚本执行，**脚本未纳入仓库**；当前仓库内的自动化覆盖为 104 单测 + 离线 eval + 只读 smoke。后续如需 CI 化，建议把 Headless E2E 补成可重复脚本。

## 6. 当前验收状态（2026-12-17 文档与结构整理后已复核）

- 离线单测：`104 passed in 1.64s`（非 root 容器用户 `app`，挂载本地 `tests/agent/backend/app` 只读执行）。
- 离线 eval：`recall=100.00% precision=100.00% expected=14 hit=14`（`cpu_gb6 6/6`、`gpu_3dmark 4/4`、`soc_mixed_cn 4/4`）。
- 镜像重建（非 root `app` + backend healthcheck + `.dockerignore` 收紧）：`p3v2-backend` 状态 `healthy`、`User=app`；`p3v2-mcp` `Up`、`User=app`、无 healthcheck（已知边界）；`p3v2-pg`、`p3v2-redis` healthy。
- 只读冒烟 `python v2\scripts\smoke_check.py --base http://127.0.0.1:12303 --strict-redis`：**12 项全部 PASS**（健康检查、domains、recent、catalog、四页工作台与版本化资源、bench.css/bench.js 长缓存与 ETag、`/old` 200、`/classic` 307 → `/old`）。
- 本轮没有发起新的付费严格联网冷扫描；历史 2026-12-16/17 的 live 实测记录保留在 `CHANGELOG.md`。本地 Qwen4 未加载时，真实模型记忆延迟未重测。

## 7. 发布前检查清单

- [ ] `pytest -q` 全绿（当前基线 104 passed），新增行为有对应单测。
- [ ] `python -m eval.run_eval` 100%（当前 14/14）。
- [ ] 修改容器/静态资源/依赖后已 `docker compose up -d --build backend mcp`，`docker ps` 中 pg/redis/backend 为 healthy。
- [ ] `python v2\scripts\smoke_check.py --base http://127.0.0.1:12303 --strict-redis` 全部 PASS（含四页与 `/old`）。
- [ ] `/api/health` 返回 `status=ok`、`quality.version=quality-v1`；MCP `127.0.0.1:12415` 可连通且工具签名未破坏 P4 契约。
- [ ] 若改了 `docs/`/接口/端口/环境变量，已同步 `README.md`、`docs/API.md`、`docs/OPERATIONS.md`、`.env.example` 与 `CHANGELOG.md`。
- [ ] 未提交 `.env`、备份 dump、日志、截图、`__pycache__`、`node_modules` 等非交付物。

## 8. 未覆盖边界 / 不默认执行项

- **付费联网冷扫描**：不在单测/CI/smoke 中执行（DeepSeek 搜索按 token 计费）；发版前如需验证，请手动对 1 组已知产品执行并记录费用与结果。
- **真实本地 Qwen4 记忆/解释延迟**：依赖宿主模型加载状态；未加载时走降级路径，不阻塞发版。
- **浏览器 E2E 自动化**：历史实测已完成但脚本未入库；没有像视觉/交互回归的 CI 门槛（见 §5 备注）。
- **压测/容量**：未做高并发或长时间稳定性压测；`similar` 向量检索未建 ANN 索引，数据量增大后需评估。
- **第三方数据源变化**：未验证外部站点改版后的抽取鲁棒性；依赖规则单测与质量异常（`HISTORICAL_DIVERGENCE`、sanity flags）兜底。