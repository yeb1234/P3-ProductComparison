# 脚本说明

| 脚本 | 用途 | 是否连库/联网 | 典型用法 |
|---|---|---|---|
| `smoke_check.py` | 只读冒烟：健康检查、只读 API、四页工作台与共享资源、`/old` 与 `/classic` | 只访问本机 HTTP 服务，不触发扫描 | `python scripts/smoke_check.py --base http://127.0.0.1:12303` |
| `import_legacy_sqlite.py` | 一次性导入旧 v1 SQLite 对比历史到 v2 PG（`kind=legacy`） | 连 PG；只读输入 SQLite | 见 `docs/OPERATIONS.md`「历史数据导入」 |

`smoke_check.py` 在宿主机直接运行即可（Python 3.10+，仅标准库，只访问本机 HTTP 服务，不触发付费搜索）。

> 镜像内默认只打包 `backend/app`、`backend/web`、`agent`，不包含 `scripts/`；因此不要用 `docker exec p3v2-backend python /app/scripts/...`。如需在容器里执行，请显式挂载脚本目录，并把 `--base` 指向可访问的服务地址。