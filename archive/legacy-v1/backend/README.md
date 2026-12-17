# 旧 v1 后端（已停用）

这个目录是 P3 最早的 FastAPI + SQLite 实现。2026-11-25 起统一后端迁到
`../v2/backend`，`12304` 由统一容器接管，本目录不再启动，也不参与任何请求。

保留原因只有两个：

- `products.db` 是旧首页 22 条对比历史的原始数据源，已通过
  `../v2/scripts/import_legacy_sqlite.py` 导入 PG；
- 旧字段口径（手机重量/屏幕/拍照等）只作历史记录，不进入 V2 的 CPU/GPU/SoC profile。

不要在这里重新 `docker compose up`，根目录的 `docker-compose.legacy-v1.yml` 同样只是留档。
