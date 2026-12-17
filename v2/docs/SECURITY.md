# 安全与合规边界（Security）

> 最后核对：2026-12-17 · 当前定位：**本机/内网开发与交付演示环境，禁止直接暴露公网**

## 1. 当前安全现状摘要

| 项 | 现状 | 说明 |
|---|---|---|
| API 鉴权 / 多租户 | **未实现** | 无登录、无 API Key、无限流；`/api/*` 与 MCP 均可被本机/内网访问者调用 |
| TLS / HTTPS | **未实现** | 由 FastAPI/Uvicorn 直接提供 HTTP；生产需置于带 TLS 的反向代理之后 |
| 密钥管理 | `.env` + 环境变量 | `v2/.env` 不入库、不进 `.dockerignore` 构建上下文；`.env.example` 不含真实值 |
| 默认数据库口令 | compose 明文 `p3 / p3pass`（仅本机监听） | 仅用于本地演示；生产必须改强口令并改用 secret 管理 |
| 端口暴露 | `12303` 绑定 `0.0.0.0`；`12703/12415/12503/12603` 仅 `127.0.0.1` | `12303` 在局域网可达，存在无鉴权访问风险；其他仅本机 |
| 容器权限 | backend/mcp 以非 root 用户 `app` 运行（2026-12-17 起） | Dockerfile 创建系统用户并 `USER app`；未设 `read_only`、未 drop capabilities（Docker 默认能力集） |
| 下游只读边界 | `/api/catalog/*` 只暴露 verified 数据 + 接口层只读约定 | 数据库账号未拆分只读角色（已知缺口） |
| 上游外联 | DeepSeek 官方（搜索）、硅基流动（embedding）、本地 Qwen4 | 仅出站 HTTPS/HTTP；不发付费请求给测试/冒烟脚本 |

## 2. 密钥与配置

- 真实密钥只放 `v2/.env`（`DEEPSEEK_API_KEY`、`EMBED_API_KEY`、可选 `LLM_API_KEY`）；**不要**写入代码、文档、测试、示例 JSON、提交历史或日志。
- `.gitignore` 已忽略 `.env`、`.env.*`（保留 `.env.example`）；`v2/.dockerignore` 排除 `.env` 与 `.env.*`，降低误打进镜像的风险。
- 归档目录 `archive/legacy-v1/.env` 是旧配置，已被忽略且不参与构建；不要把它拷回 `v2/`。
- 修改 `.env` 后必须重建容器（`docker compose up -d --force-recreate backend mcp`）才生效；`env_file` 不在 `docker restart` 时重新读取。
- 建议：本地与生产使用不同 key；按最小额度分配 DeepSeek/硅基流动 key；怀疑泄漏时立即在控制台吊销并轮换。
- 外部依赖镜像来自 `docker.m.daocloud.io` 与 `pip` 清华源（`ARG PIP_INDEX_URL`）；高安全要求环境建议将基础镜像固定到 digest、搭建内网私有源并做依赖审计。

## 3. 网络与访问控制

| 端口 | 绑定 | 用途 | 暴露建议 |
|---|---|---|---|
| `12303` | `0.0.0.0` | 四页工作台 + `/api/*` + `/old` | 仅内网使用；公网必须前置鉴权/TLS/WAF；不需要局域网访问时改为 `127.0.0.1:12303:8000` |
| `12703` | `127.0.0.1` | API / Swagger | 本机开发/调试；Swagger 暴露完整契约，勿公网开放 |
| `12415` | `127.0.0.1` | MCP（给 P4） | 仅本机或同 Docker 网络（P4 用 `http://p3v2-mcp:8000/mcp`） |
| `12503` | `127.0.0.1` | PostgreSQL | 仅本机调试；不要映射到 `0.0.0.0` |
| `12603` | `127.0.0.1` | Redis | 仅本机；无密码（依赖本机绑定与内网隔离） |

- CORS 白名单在 `backend/app/main.py` 硬编码 `localhost/127.0.0.1` 的 12303/12304/12414/5173 等开发来源；生产如暴露自定义域名需同步收紧，不要改为 `*` 并携带凭据。
- 任何代理层都应限制请求体大小、超时与 `/api/scan`、`/api/products/fill`、`/api/chat` 的调用频率（当前应用内无限流，存在付费搜索成本放大风险）。
- 工作台四页无用户登录，数据来自公共事实库；不要在其中输入敏感信息（聊天消息与 session 会写入 Redis，检索 query/evidence 会写入 PG）。

## 4. 数据、日志与备份安全

- PG `evidence.raw_content` 保存外部网页原文快照；`run_traces`/`comparisons` 保存用户对比/聊天引发的查询与结果；属于内部数据资产，不随意外传或公开分享。
- 日志：应用日志会打印检索/外部调用警告（截断 100–140 字符），不主动打印 API key；排障时仍应避免把完整 `.env`、请求头 `Authorization`、备份 dump 贴到工单/群聊。
- 备份：`pg_dump` 产物包含全部事实/证据/对比历史；存放于受控目录或加密存储，不提交 git。`v2/.env` 单独加密备份。
- Redis 非持久化；不要在其中存放唯一数据或敏感个人信息。
- 人工校正接口 `POST /api/products/{pid}/facts`、`PUT /api/products/{name}/field` 无鉴权，任何可访问 12303/12703 的主体都能写库；当前仅适用于可信内网/本机。

## 5. 容器与供应链

- 镜像构建上下文通过 `.dockerignore` 排除 `.env*`、`tests/`、`docs/`、`eval/`、`scripts/`、`frontend/`、Markdown 等非运行文件，减少敏感文件与无关代码进入镜像。
- 运行用户为非 root `app`（`PYTHONDONTWRITEBYTECODE=1`，无需写应用目录即可运行；表初始化只写 PG）。
- 依赖在 `v2/backend/requirements.txt` 全部钉版本；测试依赖（`pytest`、`pytest-asyncio`）当前与运行时依赖同文件，属于已知可优化项（拆分 `requirements-dev.txt` 可进一步缩小生产镜像）。
- 对外部 API 的调用仅通过配置的 `DEEPSEEK_BASE_URL` / `EMBED_BASE_URL` / `LLM_BASE_URL`；不要将 base URL 指向不可信地址（会收到或发送关键内容）。
- 镜像标签当前为 `p3v2-backend:1.0`（本地构建）；生产建议使用不可变版本 tag 或 digest，并保留上一个版本用于回滚。

## 6. 已知安全缺口与上线前加固清单

| 缺口 | 风险 | 加固建议 |
|---|---|---|
| 无鉴权/配额 | 任意调用可消耗 DeepSeek 搜索额度、写人工事实、触发搜索 | 网关层加 API Key/OIDC、rate limit、审计日志；管理写接口仅内网/管理员 |
| 无 TLS | 明文传输聊天/查询 | 反向代理终结 TLS + HSTS；仅内网亦建议 |
| compose 明文数据库口令 | 源码可见默认口令 | 使用 Docker secret / 外部密管；修改 PG 口令并同步 `DATABASE_URL`；split read-only DB 角色给下游 |
| 下游只读仅靠接口约定 | 下游若拿同库 admin 账号可写 | 为 catalog 只读用户单独建 PG 角色（仅 SELECT 视图/表）并限制网络 |
| 无请求体/并发上限 | 大 JSON/并发扫描拖垮进程或放大费用 | Uvicorn/代理限制 body、并发与超时；设置搜索预算与告警 |
| 容器缺少额外加固 | 默认 capabilities、可写文件系统 | `read_only: true` + tmpfs、`security_opt: no-new-privileges`、cap_drop ALL、资源 limits |
| 无审计与告警 | 异常重启/密钥滥用难发现 | 采集日志与 `/api/health`、PG 连接失败告警（如 `p3v2-pg` 退出导致 backend crash loop） |

## 7. 事件响应速查

1. **怀疑 key 泄漏**：在 DeepSeek/硅基流动控制台吊销并轮换 key → 更新 `v2/.env` → `docker compose up -d --force-recreate backend mcp` → 检查日志/账单是否有异常调用。
2. **异常写入/污染数据**：暂停 backend/mcp（`docker compose stop backend mcp`）→ 备份现场 → 从备份恢复 PG（见 `OPERATIONS.md` §4）→ 清理 Redis（`FLUSHALL`）→ 审计 `product_facts`/`comparisons` 的 `method=manual` 与异常 flags。
3. **服务被公网扫描/滥用**：立即收紧端口映射（12303 改 `127.0.0.1` 或前置鉴权代理）→ 限制出站/API 额度 → 检查容器与 PG 日志。
4. **容器异常退出**：先看依赖顺序（PG/Redis 是否 healthy）与退出码/OOM，再决定重启顺序；不要反复重启 backend 掩盖数据库故障（见 `OPERATIONS.md` §7.1）。