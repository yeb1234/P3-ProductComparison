# P3 优化记录

## 2026-06-06 Simplified Search 分支

### 搜索逻辑大简化

**之前的搜索流程（过度设计）**：
```
第 1 轮：每个产品 3-4 个 query（specifications + CPU + Geekbench + AnTuTu）
数据库缺口补搜：每个字段单独搜
补搜循环：每个字段单独搜
→ 3 个产品可能触发 20+ 次 Tavily 请求，串行执行，非常慢
```

**现在的搜索流程（简洁高效）**：
```
第 1 轮：每个产品 1 次 "{name} specifications"（并发）
补搜：Geekbench 6 / AnTuTu v11 单独搜，其余每 3 个一组拼词
→ 3 个产品第 1 轮只有 3 次请求，补搜也很少
```

### 搜索词精简

**之前**：每个字段堆砌大量修饰词
```
camera_specs → "rear camera front camera megapixel aperture specifications"
charging → "wired charging wireless charging watt"
```

**现在**：每个字段一个关键词
```
camera_specs → "camera"
charging → "charging"
```

理由：Tavily advanced 搜索深度本身就能返回详细内容，堆砌关键词反而干扰搜索结果。

### 补搜策略优化

**之前**：每个字段单独搜一次，CPU/GPU 也单独搜
**现在**：
- Geekbench 6 / AnTuTu v11 单独搜（搜索结果通常会顺带包含 CPU 信息）
- 其余字段每 3 个一组拼一个 query
- CPU/GPU 不单独搜，如果 Geekbench/AnTuTu 搜完后还缺，并入拼词搜

### 填充率概念移除

**之前**：计算填充率百分比，90% 阈值判断是否需要补搜
**现在**：只判断有没有空缺字段，有就补，没有就结束

### 新增 GPU 字段

- models.py：`gpu_model` 列
- database.py：建表升级
- search.py：搜索词映射
- chat.py：SPEC_ORDER / SPEC_TO_DB_FIELDS / 提示词
- 前端：SPEC_LABELS

### AnTuTu 版本锁定

只提取 v11 版本分数，v10 及更早版本丢弃不入库。正则判断 `\bv\s*11\b`。

---

## 2026-06-06 其他优化

### 超时配置拉满（测试阶段）

| 位置 | 超时时间 |
|------|----------|
| 前端 fetch AbortController | 10 分钟 |
| Vite proxy timeout | 10 分钟 |
| Tavily client timeout | 5 分钟/次 |
| LLM ChatOpenAI request_timeout | 10 分钟/次 |
| Uvicorn timeout_keep_alive | 5 分钟 |

### 并发化

- `search_comparison`：所有产品的搜索并发执行
- `search_missing_fields`：所有补搜任务并发执行
- `search_product_missing_field_groups`：数据库缺口补搜并发执行
- `_pre_extract_and_update`：LLM 预提取并发执行

### AI 综合评价加长

提示词从 3-5 句改成 15-30 句、500-1000 字，要求逐维度深入分析，引用具体参数数值。

### 前端导航优化

- Logo 可点击回首页
- 顶栏加返回按钮
- 结果页顶部操作栏（首页 / 重新对比 / 新建对比）
- 底部三按钮（返回首页 / 重新对比 / 新建对比）
- loading 加"可能需要 30-60 秒"提示

### 品牌识别体系

三级识别：
1. 显式品牌名（26 个中英文映射）
2. 型号前缀正则匹配（严格单词边界）
3. 缩写展开（16pro→iPhone 16 Pro，s25u→Samsung Galaxy S25 Ultra）
4. LLM 兜底

支持无限数量产品对比（a-z, aa-ab, ...）。

### 关键字匹配兜底

`_has_value` 扩充空值黑名单：暂无、暂无数据、不清楚、不确定、待查、未公布、not available、TBD 等 20+ 种变体。

### 搜索上下文传递给 Summary

`_generate_product_summary` 新增 `search_context` 参数，LLM 从原始网页内容中提取更多信息丰富 summary，截断从 500 → 1000 字符。
