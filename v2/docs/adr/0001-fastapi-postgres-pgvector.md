# ADR-0001: 用 FastAPI + PostgreSQL + pgvector 作为底座

## Status
Accepted（2026-11-17，已落地运行）

## Context
v1 是 SQLite + 单进程 FastAPI，一次对比把"检索、抽取、评分、写文案"塞进一条同步链路。
要改成"事实可落库、可重扫、可被 P4 通过 MCP 消费"，需要：

- 真正的并发写与行级约束（多产品同时扫描）；
- 结构化 + 半结构化混合存储（事实是数值，证据是长文本，画像是向量）；
- 向量相似（找替代型号），不想再单独引入一个向量库；
- 部署简单，个人机器一条 compose 起得来。

## Decision
`FastAPI + SQLAlchemy(async) + asyncpg + PostgreSQL 16 + pgvector`，
容器用 `pgvector/pgvector:pg16`，产品画像存 `products.embedding vector(1024)`（bge-m3）。

## Consequences

### Positive
- 一张库同时解决事实、证据、缓存、向量，少一个 Milvus 依赖；
- `UNIQUE(product_id, field, source_url, value_raw)` 让重复扫描天然幂等；
- JSONB 存 meta、数组存 product_ids，扩展品类不用改表；
- 本地 compose 一条命令起，端口 12414 / 12504。

### Negative
- 比 SQLite 多一层运维（卷、健康检查、连接池）；
- pgvector 的 HNSW 索引在数据量大时要调参，当前 4 条数据用不到。

### Neutral
- 基础镜像必须走 daocloud 镜像源，Docker Hub 直连超时。

## Alternatives Considered
- **继续 SQLite**：并发写与向量都不成立，P4 接入后必炸。
- **PG + 独立 Milvus**：多一个中间件，个人项目过度设计。
- **MongoDB**：数值区间校验与唯一约束不如 PG 直接。

## References
- `v2/docker-compose.yml`
- `v2/backend/app/db/models.py`

## 后续注记（2026-12-17，不改写原决策）
- 当前运行端口已调整为 Web/API `12303`、API `12703`、MCP `12415`、PG `12503`、Redis `12603`（见 `docs/OPERATIONS.md`）；原 12414/12504 为早期规划端口。
- 搜索通道由 Tavily 切换为 DeepSeek 内置 `web_search`，Tavily 代码已归档；adapter/底座决策不变。
