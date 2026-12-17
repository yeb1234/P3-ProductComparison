# frontend（v2）

这一轮不改 UI 架构，目录先占位，避免以后前端代码又长回 `backend/` 里。

现状：v1 的 React 19 + Vite 6 + Tailwind 4 单页对比站仍在 `..\frontend\`，容器跑在
`http://localhost:12304`，nginx 把 `/api` 反代到 `p3-compare-backend:8001`。

v2 接入方式（下一步做，不在本轮）：

1. 复制 `..\frontend\` 到本目录，`nginx.conf` 的 upstream 改成 `p3v2-backend:8000`；
2. `ComparisonPage.jsx` 的 13 行手机参数改成按 `/api/domains` 返回的字段渲染：
   - `scores.dimensions[]` → 评分区（已有 `breakdown`，可做悬浮解释）；
   - `products[].facts` → 参数表，按 profile 分组（bench / spec）；
   - GPU 对比时若 `scores.scene` 为 `null`，表头直接标注"不同 3DMark 场景，不可横比"；
3. `result` 里的 `conflicts` 渲染成"数据有分歧"标记，点开看候选值与来源。

在没改前端之前，v2 只提供 API（`http://127.0.0.1:12414/docs`），v1 页面继续用 v1 后端。
