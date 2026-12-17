# 部署与运维 Runbook

> 适用版本：P3F v2 · 最后核对：2026-12-17
> 适用环境：Windows / macOS / Linux + Docker Desktop / Docker Engine（Compose v2）。当前交付形态为**本机/内网单机部署**，不含鉴权与 TLS，禁止直接暴露公网。

## 1. 前置条件

- Docker Compose v2（`docker compose version` 可用）。
- 可用端口：`12303`、`12703`、`12415`、`12503`、`12603`（均不应被其他项目占用；本机其他项目曾占用 12304/12414 等，注意区分）。
- 首次启动前准备 `v2/.env`（从 `v2/.env.example` 复制），至少填 `DEEPSEEK_API_KEY`（扫描/补库依赖）；`EMBED_API_KEY` 可选；`LLM_*` 默认指向宿主本机 Strata Qwen4。
- 磁盘空间：镜像（Python 3.12-slim + 依赖 + 静态资源）与 PG 数据卷；数据量不大但建议保留数 GB 余量。

## 2. 启动、重建与升级

所有命令可在仓库根 `P3F/`（推荐）或 `v2/` 执行；根的 `docker-compose.yml` 仅 `name: v2` + `include: ./v2/docker-compose.yml`，两者等价。

```powershell
# 首次启动 / 全量重建（在仓库根 P3F/ 执行；也可在 v2/ 内执行，project 名同为 v2）
cd P3F
docker compose up -d --build

# 仅改后端/Agent/静态资源后重建 backend 与 mcp（pg/redis 不动）
docker compose up -d --build backend mcp

# 改 .env 后：env_file 在创建容器时注入，需重建容器才能生效
docker compose up -d --force-recreate backend mcp

# 查看状态与日志
docker compose ps
docker compose logs -f --tail 200 backend
docker compose logs -f --tail 200 mcp
docker logs --tail 200 p3v2-pg
```

容器与镜像：

| 服务 | 容器名 | 镜像 | 端口（宿主 → 容器） | 说明 |
|---|---|---|---|---|
| `db` | `p3v2-pg` | `docker.m.daocloud.io/pgvector/pgvector:pg16` | `127.0.0.1:12503 → 5432` | volume `v2_p3v2_pgdata`；`pg_isready` healthcheck |
| `redis` | `p3v2-redis` | `docker.m.daocloud.io/library/redis:7-alpine` | `127.0.0.1:12603 → 6379` | 非持久化（`save ""` / `appendonly no`）；`redis-cli ping` healthcheck |
| `backend` | `p3v2-backend` | `p3v2-backend:1.0`（本地 build） | `0.0.0.0:12303 → 8000`、`127.0.0.1:12703 → 8000` | 非 root 用户 `app` 运行；`/api/health` healthcheck |
| `mcp` | `p3v2-mcp` | 同 `p3v2-backend:1.0` | `127.0.0.1:12415 → 8000` | 启动命令 `python -m app.mcp_server`；无 healthcheck（已知边界） |

**升级流程（建议）**：

1. 先备份 PG（见 §4）并记录当前镜像标签，例如 `docker tag p3v2-backend:1.0 p3v2-backend:rollback-20261217`。
2. 拉取/合并代码，检查 `v2/.env.example` 是否有新增必填项并同步到 `v2/.env`。
3. `docker compose up -d --build backend mcp`（若 compose 文件也变了则 `docker compose up -d`）。
4. `docker compose ps` 等 `p3v2-backend` 显示 `healthy`；在宿主机运行只读冒烟（镜像默认不打包 `scripts/`）：

   ```powershell
   python v2\scripts\smoke_check.py --base http://127.0.0.1:12303
   ```

5. 验证失败回滚：恢复旧镜像 tag 后重建（`docker tag p3v2-backend:rollback-20261217 p3v2-backend:1.0; docker compose up -d --no-build backend mcp`），必要时用 §4 备份恢复数据。

**不要**在未备份数据卷的情况下执行 `docker compose down -v`（`-v` 会删除 `v2_p3v2_pgdata`）。`docker compose down` 不带 `-v` 安全。

## 3. 健康检查与验收

- 容器级：`docker ps --filter name=p3v2`（pg/redis/backend 应为 `healthy`；mcp 显示 `Up`）；`docker inspect p3v2-backend --format '{{.State.Health.Status}}'`。
- HTTP：
  - `GET http://127.0.0.1:12303/api/health` → `status: "ok"`，记录 `redis`（ok/down）、`quality.version`、`llm_model`、`search_model`、`embed_model`。
  - Swagger `http://127.0.0.1:12703/docs` 可打开。
  - 只读冒烟（不触发付费搜索）：`python v2\scripts\smoke_check.py --base http://127.0.0.1:12303 --strict-redis`。
  - MCP 端口连通：`Test-NetConnection 127.0.0.1 -Port 12415`（Linux/macOS 可用 `nc -zv 127.0.0.1 12415`）；P4 侧可调 `search_products` 做工具级验证。
- 完整测试与性能基线见 [`TESTING.md`](TESTING.md)。

## 4. 备份与恢复

### 4.1 PostgreSQL（必须备份）

数据卷实际名称：`v2_p3v2_pgdata`（Compose project=`v2`）。推荐逻辑备份（容器内生成再拷出，避免 PowerShell 重定向编码问题）：

```powershell
# 备份（生成带时间戳的 custom-format dump，先建好本地 backups 目录）
New-Item -ItemType Directory -Path .\backups -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd-HHmmss"
docker exec p3v2-pg pg_dump -U p3 -d p3v2 -Fc -f "/tmp/p3v2-$ts.dump"
docker cp "p3v2-pg:/tmp/p3v2-$ts.dump" ".\backups\p3v2-$ts.dump"
docker exec p3v2-pg rm "/tmp/p3v2-$ts.dump"

# 恢复（先停写入口，避免恢复期间写入）
docker compose stop backend mcp
docker cp ".\backups\p3v2-$ts.dump" p3v2-pg:/tmp/restore.dump
docker exec p3v2-pg pg_restore -U p3 -d p3v2 --clean --if-exists --no-owner /tmp/restore.dump
docker exec p3v2-pg rm /tmp/restore.dump
docker compose up -d backend mcp
```

- 首次/空库恢复前需确保扩展存在：`docker exec p3v2-pg psql -U p3 -d p3v2 -c "CREATE EXTENSION IF NOT EXISTS vector;"`；应用启动 `init_db()` 也会幂等补齐表和索引。
- 建议定期做「恢复到临时库/临时卷」演练并校验行数，而不是只看备份文件大小。
- 备份文件包含原始检索证据（`evidence.raw_content`）与产品事实，按内部数据管理，不上传公共盘/仓库。

### 4.2 Redis（不需要备份）

Redis 仅存 L2 扫描缓存、聊天会话与最近运行摘要，容器配置 `--save "" --appendonly no`，重启即清空。清空方式：

```powershell
docker exec p3v2-redis redis-cli FLUSHALL
```

- 清空后对比缓存回退到 PG `comparisons`（未过期仍可用）；聊天会话丢失，需用户重新提问。
- 切勿把 Redis 当唯一数据源；业务数据以 `p3v2-pg` 为准。

### 4.3 配置与密钥

`v2/.env` 含真实 API Key（DeepSeek / 硅基流动等），单独存放在受控位置备份，不随数据库 dump 分发，不提交 git。

## 5. 配置矩阵（v2/.env）

| 变量 | 默认 / 样例 | 说明 |
|---|---|---|
| `ENV` | `dev` | 运行环境标记（当前仅透传/保留） |
| `APP_NAME` | `P3 v2 · 数码产品跑分对比` | 应用显示名（可选）；默认值见 `config.py` |
| `DATABASE_URL` | `postgresql+asyncpg://p3:p3pass@db:5432/p3v2` | 容器内连接 compose 的 `db`；compose 的 `backend/mcp` 环境里也固定注入该值（改密码需同步 compose） |
| `REDIS_ENABLED` / `REDIS_URL` | `true` / `redis://127.0.0.1:12603/0` | compose 内覆盖为 `redis://redis:6379/0`；不可用时缓存降级不阻断 |
| `DEEPSEEK_API_KEY` | 空（必须填真实值） | DeepSeek 官方 key；唯一联网搜索通道，缺失时扫描/补库/严格联网失败 |
| `DEEPSEEK_BASE_URL` / `DEEPSEEK_SEARCH_MODEL` | `https://api.deepseek.com` / `deepseek-flash` | 搜索模型与端点 |
| `DEEPSEEK_TIMEOUT` / `DEEPSEEK_MAX_RETRIES` | `90` / `1` | 搜索请求超时与重试 |
| `SEARCH_MAX_CALLS_PER_PRODUCT` / `SEARCH_MAX_PRODUCTS` | `3` / `8` | 成本与规模护栏 |
| `PROMPT_VERSION` | 空 | 空 = 取 `agent/prompts/registry.yaml` 默认版本 |
| `SCHEMA_VERSION` / `WEIGHTS_VERSION` | `2.1` / `bench-v1.1` | 数据口径与评分权重版本 |
| `EMBED_ENABLED` / `EMBED_BASE_URL` / `EMBED_API_KEY` / `EMBED_MODEL` / `EMBED_DIM` | `true` / 硅基流动 / 空 / `BAAI/bge-m3` / `1024` | 产品画像向量；无 key 或失败时自动降级，不影响扫描 |
| `EMBED_TIMEOUT` / `EMBED_BATCH_TIMEOUT` | `10.0` / `15.0` | 单请求 / 后台整批 embedding 超时 |
| `LLM_ENABLED` / `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL` / `LLM_TIMEOUT` / `LLM_REASONING_EFFORT` | `true` / `http://host.docker.internal:47832/v1` / 空 / `qwen4-35b-a3b-compact` / `180` / `none` | 本机 Strata Qwen4，OpenAI 兼容；宿主直连为 `http://127.0.0.1:47831/v1`；若模型开思考需保持 `LLM_REASONING_EFFORT=none` 否则 `content` 可能为空 |
| `CACHE_TTL_SECONDS` / `RECENT_RUNS_MAX` / `CHAT_SESSION_TTL` | `86400` / `20` / `86400` | 缓存、最近运行条数、会话 TTL |
| `VERIFIED_MAX_TIER` / `VERIFIED_MIN_CONFIDENCE` | `2` / `0.7` | 严格信源判定阈值 |
| `QUALITY_VERSION` / `FACT_BENCH_FRESH_DAYS` / `FACT_SPEC_FRESH_DAYS` / `FACT_BENCH_MAX_AGE_DAYS` / `FACT_SPEC_MAX_AGE_DAYS` | `quality-v1` / `120` / `365` / `365` / `730` | 质量检查版本与新鲜度窗口（天） |
| `LOG_LEVEL` | `info` | Python logging 级别 |

> `.env.example` 已与 `config.py` 全部字段同步；新增配置项时三处（`config.py`、`.env.example`、本文档）必须同步。

## 6. 数据库运维速查

```powershell
# 进入 psql
docker exec -it p3v2-pg psql -U p3 -d p3v2

# 行数与索引检查示例
docker exec p3v2-pg psql -U p3 -d p3v2 -c "select relname, n_live_tup from pg_stat_user_tables order by relname;"
docker exec p3v2-pg psql -U p3 -d p3v2 -c "select indexname from pg_indexes where tablename in ('evidence','comparisons','product_facts') order by 1;"
```

- 表结构由应用启动 `init_db()` 自动幂等建表/补索引；当前没有独立 Alembic 迁移工具，破坏性 DDL 变更需先在备份上演练并补迁移脚本（已知边界）。
- 过期 `comparisons` / 历史 `run_traces` 当前不自动清理：可按 `expires_at` / `created_at` 定期清理（清理前备份，确认无缓存回查/审计需求）。
- 历史 v1 SQLite 导入（一次性、幂等跳过已存在 `legacy-*` key）：

  ```powershell
  docker cp archive\legacy-v1\backend\products.db p3v2-backend:/tmp/legacy.db
  docker cp v2\scripts\import_legacy_sqlite.py p3v2-backend:/tmp/import_legacy_sqlite.py
  docker exec p3v2-backend python /tmp/import_legacy_sqlite.py /tmp/legacy.db
  ```

## 7. 故障排查

### 7.1 `p3v2-backend` 崩溃循环，日志 `socket.gaierror: Temporary failure in name resolution`（连不上 postgres）

- **根因**：数据库容器 `p3v2-pg` 不在运行（本机曾出现 `p3v2-pg` Exited (255) 后 backend 持续重启、退出码 3；不是 OOM，`OOMKilled=false`）。Compose 的 `depends_on: service_healthy` 只保证首次启动顺序，PG 后续退出时 backend 不会自动等待，只会反复解析 hostname `db` 失败。
- **处理**：

  ```powershell
  docker compose ps -a
  docker logs --tail 200 p3v2-pg
  docker compose up -d db
  docker compose up -d backend mcp
  docker inspect p3v2-pg --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}'
  docker compose ps
  ```

- **预防**：先看 `p3v2-pg`/`p3v2-redis` 状态再看 backend；监控 `docker ps` 与 `/api/health`；不要把重启 backend 当作修复手段。若 PG 反复 Exited：查 12503 端口冲突、Windows Docker 磁盘/卷权限、`docker logs p3v2-pg`。

### 7.2 `p3v2-pg` 启动失败（Exited 255 / 端口占用）

- `docker ps -a` 查看退出码；`docker logs p3v2-pg` 看具体原因。
- 端口占用：`Get-NetTCPConnection -LocalPort 12503 -ErrorAction SilentlyContinue`（Windows）或 `lsof -i :12503`（macOS/Linux）；确认不是其他项目占用后释放或改 compose 端口映射（同时更新本文档/README）。
- 数据卷损坏：不要直接删 `v2_p3v2_pgdata`；先备份/保留现场，检查磁盘空间（`docker system df`）。

### 7.3 Redis 不可用

- `/api/health` 返回 `redis: "down"`，扫描仍可走 PG 缓存/直算；`/api/recent` 返回空，聊天会话不持久。
- `docker ps --filter name=p3v2-redis`；`docker compose up -d redis`；如 backend 启动时 Redis 未就绪，重启 backend 或依赖请求时重连。清缓存用 `docker exec p3v2-redis redis-cli KEYS 'p3:scan:*'` 查看 / `FLUSHALL` 全清。

### 7.4 本地 Qwen4 未加载 / 聊天或结论降级

- 宿主检查 `Invoke-RestMethod http://127.0.0.1:47831/v1/models`（返回模型列表非空）；确认容器能访问 `host.docker.internal:47832`（compose 已配置 `extra_hosts`）。
- 模型加载需要时间；超时/未加载时聊天记忆与 LLM 解释自动降级（帮助快速路径不受影响）。临时可设 `LLM_ENABLED=false` 验证非 LLM 路径（改 `.env` 后需重建容器）。

### 7.5 扫描/补库报搜索未配置或异常

- 确认 `v2/.env` 的 `DEEPSEEK_API_KEY` 已填真实值且容器已用新 env 重建（`docker compose up -d --force-recreate backend mcp`）。
- 检查 DeepSeek 账户余额/配额与网络；日志会打印 `[deepseek]` 警告（截断且不打印 key）。
- 不要通过修改代码绕过严格搜索预算；确有需要调整 `SEARCH_MAX_CALLS_PER_PRODUCT`/`SEARCH_MAX_PRODUCTS` 并评估成本。

### 7.6 页面仍是旧样式 / 静态资源 404

- 静态文件与共享 assets 打包在镜像内，修改 `v2/backend/web/` 后必须 `docker compose up -d --build backend mcp`。
- 验证 `/bench/assets/bench.js` 200 且 `Cache-Control` 含 `immutable`；HTML 内 `?v=` 应为 10 位摘要且无 `__P3_ASSET_V__`。若浏览器缓存旧 HTML，强制刷新一次（HTML max-age=300；资源 URL 带版本会自动失效）。

### 7.7 MCP 连接被拒绝（P4 报连不上 12415）

- `docker ps --filter name=p3v2-mcp` 是否为 Up；`docker logs --tail 200 p3v2-mcp` 看导入/建连错误。
- 宿主调用用 `http://127.0.0.1:12415/mcp`；同 Docker 网络内（P4 容器）用 `http://p3v2-mcp:8000/mcp`，不要用宿主端口。
- `p3v2-mcp` 无 healthcheck（已知边界）；若 backend/PG 未就绪，MCP 工具调用会失败，先恢复依赖服务。

### 7.8 端口冲突

`12303`（Web/API）、`12703`（API）、`12415`（MCP）、`12503`（PG）、`12603`（Redis）分别被其他项目占用时，先停冲突项目或调整 `v2/docker-compose.yml` 映射；调整后同步 README、API 文档与 P4 配置。

## 8. 日常巡检清单

- [ ] `docker ps --filter name=p3v2`：pg / redis / backend 为 healthy（mcp Up）。
- [ ] `GET /api/health`：`status=ok`、`redis=ok`、`quality.version=quality-v1`。
- [ ] `python v2\scripts\smoke_check.py --base http://127.0.0.1:12303 --strict-redis` 全 PASS。
- [ ] 磁盘与数据卷余量正常；按计划做 PG 逻辑备份并记录。
- [ ] 无异常重启循环（`docker inspect` RestartCount 不持续增长）。
- [ ] 密钥/配置变更走受控通道，`.env` 未进入版本库。