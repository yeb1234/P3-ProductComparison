# 示例数据

| 文件 | 说明 |
|---|---|
| `sample-scan-response.json` | 一份真实 `/api/scan` 风格响应快照（CPU 对比），字段包含 `products / scores / verdict / conflicts / cross_platform / trace / cache_key` 等，供 API 消费方联调参考。 |

说明：

- 示例为历史抓取产物，数值用于展示**响应结构**，不应当作当前实时数据或权威结论；需要最新数据请调用 `/api/scan` 或 `/api/catalog/*`。
- 下游电商/客服 Agent 的严格信源只读契约优先看 `GET /api/catalog/products/{id}` 与 `POST /api/catalog/extract`，字段语义见 `docs/API.md` 与 `docs/DATA-GOVERNANCE.md`。