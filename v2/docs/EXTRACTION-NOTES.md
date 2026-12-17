# 抽取缺陷档案（真实数据打出来的坑）

> 记录 v2 在早期真实检索（当时为 Tavily 通道；现统一为 DeepSeek 内置 `web_search`，Tavily 代码已归档）上暴露的抽取错误、定位过程与最终修法。缺陷模式与修法对现行规则抽取仍然适用。
> 所有修法都有对应单测，用例在 `tests/test_extract_rules.py`。
> 结论先行：**分数类字段的错误几乎都不是"模型笨"，而是正则的边界没定死。**

---

## 1. 型号数字被当成分数

**现象**

```
AMD Ryzen 7 9800X3D → bench.gb6.multi = 9800
RTX 5080            → bench.3dmark.time_spy = 5080
```

**原因**：原文 `"multi-core performance of the 9800X3D"`、`"3DMark Time Spy 5080"`，
数字离标签足够近，正则直接命中型号。

**修法**

- 数字末尾加 `(?![0-9A-Za-z])`。注意必须同时排除字母：`(\d[\d,]{3,6})` 是贪婪的，
  遇到 `9800X3D` 会先吃到 `9800`，回溯成 `980` 也能"成功"，前瞻只挡数字挡不住。
- 3DMark 增加型号排除集：从 `product.display_name` 抽 3–5 位数字（`{"5080","9070"}`），命中即跳过。

---

## 2. 标签距离过远：单核分数被记成多核

**现象**

```
Top Multi-Core Results … 3793 Single-Core Score 21647 Multi-Core Score
```

第一条 `Multi-Core` 抓到的是 11 个字符外的 **3793（单核分）**。

**修法**

- 标签到数字的非数字间隔收紧到 `[^\d\n%]{0,9}`。
  - 10 会误吃 `" Results … "`（正好 10 字）；
  - 9 能容纳 `" score reached "`（9 字）。
- 新增 POST 正则 `(\d+)\s*(single|multi)[\s-]?core`，处理 Geekbench 结果页
  `"3793 Single-Core Score 21647 Multi-Core Score"` 的"分数在前"写法。

---

## 3. 数值正则吞逗号

**现象**：`"2980, multi-core"` 中的 2980 被 POST 正则匹配成多核分。

**原因**：`(\d[\d,]{3,6})` 会把分隔逗号吃进分组，然后 `\s*` 跳过空格接上 `multi-core`。

**修法**：统一数字单元

```python
_NUM = r"(\d{1,3}(?:,\d{3})*|\d{3,6})"
```

分组保证落在数字上，逗号只能是千分位。

---

## 4. 语义噪声：架构代次 / TDP 档位

| 原文 | 被误抽 | 修法 |
|---|---|---|
| `Zen 5 cores` | `spec.cores=5` | 命中位置前 20 字含 `zen/generation/架构` 则跳过；用 `finditer` 继续找下一个候选 |
| `TDP points (65W, 105W, 170W)` | `spec.tdp_w=65` | 数字后 30 字内再出现 `,\s*\d+\s*W` 或上下文含 `tdp points` 则跳过 |
| `Geekbench 5 ...` | GB5 分进 GB6 | 命中前后 80 字含 `geekbench 5 / gb5` 则跳过 |

关键点：守卫要"跳过并继续找"，不能"命中即放弃整个字段"，否则一个噪声词就让字段缺失。

---

## 5. 来源层级被票数碾压

**现象**：AMD 9800X3D 的 TDP 一度是 65W（idc 的档位文章），官方/电商的 120W 没被选中。

**修法**

- `_TIER_BY_HOST` 扩到官方 1 / 专业库 2 / 电商媒体 3 / 社区 4；
- 融合顺序改为 **层级 → 票数 → 置信度**。

修完后 120W（newegg, tier 3）压过 65W（idc, tier 3）与 105W（reddit, tier 4）。
同级同票时仍可能选到低值，冲突会进 `conflicts`，这是已知余量。

---

## 6. 3DMark 分数准入

**规则（两条满足其一才算分数）**

1. 分数紧跟场景名，中间非数字字符 ≤ 8；或
2. 场景名到数字的 gap 末 20 字内出现 `score / 分数 / 得分 / 成绩 / report / record / achiev / reach`。

**效果**

| 文本 | 判定 |
|---|---|
| `Steel Nomad: 9355` | ✅ |
| `Steel Nomad the card scores 7850` | ✅（gap 含 `scores`） |
| `Steel Nomad Results … 3793` | ❌（gap 9 字且无关键词） |
| `Time Spy RTX 5080` | ❌（5080 在型号排除集） |

---

## 7. 同源不同物：桌面卡 vs 笔记本卡

**现象**：`RTX 5080` 抽到 `tdp_w=105 / node_nm=5`。实际桌面版是 360W / 4nm，105W 是笔记本 GPU。

**修法**（ADR-0006）

- `resolve()` 产出 `variant`，笔记本 ID 变 `nvidia|rtx-5080-laptop`；
- `variant=desktop` 跳过标题含 laptop/notebook 的源；
- `spec.*` 上下文含 `TGP / Max-Q / mobile` 时丢弃该条；
- 检索式补 `desktop` 关键词。

修完后 RTX 5080 = 360W / 4nm，RX 9070 XT = 330W / 4nm。

---

## 8. 视频字幕不是规格源

**现象**：`Steel Nomad 9355` 来自 YouTube 字幕片段，前后是"风扇噪音"之类的断句。

**修法**：youtube / bilibili / douyin / tiktok 整源跳过，不进抽取；来源分层里也降到 4。

**代价**：覆盖率下降。排除后 RTX 5080 失去 Steel Nomad 分，对比自动退到 Time Spy——这是正确行为，
不是 bug（没有公共场景就不该硬比）。

---

## 9. 子场景混同：Time Spy Extreme ≠ Time Spy

**现象**：RX 9070 XT 的 `time_spy=14078`，原文是
`"Then in Time Spy Extreme it scored a 14078"`——基础场景的标签是 Extreme 的子串。

**修法**：匹配到场景名后，看紧随其后的 18 个字符；出现
`extreme / light / unlimited / stress / benchmark loop` 就跳过这次命中。
`Steel Nomad Light` 同理。

**效果**：同一篇文章里 29217（基础 Time Spy）被正确选中，对比从 100 vs 43.1 修正为 100 vs 89.5。

---

## 10. 单核/多核错位：3326 同时成了单核和多核

**现象**：P4 接入后第一轮 CPU 对比，9800X3D 显示 `GB6 单核 3326 / 多核 3326`，
而 3326 实际是旁边 285K 的单核分——跨产品污染 + 标签错位叠加。

**修法**（`agent/pipeline.py` 融合后）：
- 单核 ≥ 多核 × 0.95 的单核候选剔除，重新融合；
- 多核 < 单核 × 1.5 的多核候选剔除；
- 单核被剔掉后，仍用剩余单核候选的最大值判断多核是否偏低。

**效果**：9800X3D 回到单核 2965–3121 / 多核 17771–18725，性能指数从 14.7 修回 83.5。

---

## 11. 实体解析把纯型号当厂牌

**现象**：`resolve("9800X3D", kind="cpu")` 判不出品牌，回退取首个 token 当 vendor，
生成 `9800x3d|9800x3d` 这种重复产品，参数另建一份，和 `amd|ryzen-7-9800x3d` 分家。

**修法**：
- `_MODEL_ALIASES` 补全口语型号（9800X3D → Ryzen 7 9800X3D，285K → Core Ultra 9 285K）；
- `detect_vendor` 遇到「含数字的纯 ASCII 型号头」返回 unknown，不再当品牌；
- `VENDORS` 补 ryzen / core / ultra / geforce 等系列名到对应厂商。

---

## 12. refresh=False 无缓存时会洗掉已有事实

**现象**：清掉 `comparisons` 缓存后调 MCP，返回的产品覆盖率为 0%，库里事实也被重写成空。
原因：跳过抓取时只把 `existing` 当「判断依据」，没有把已选事实并入融合输入，
`_save` 先 delete 再按空结果写入。

**修法**：
- `_existing_facts` 返回完整 `Fact`（带 tier / confidence / source_url / span）；
- `run_scan` 把被跳过产品的事实并入 `all_facts` 再融合；
- MCP 的 `compare_products` 把 `ValueError` 转成 `{"error": ...}`，调用方能读到原因。

---

## 13. 3DMark 三口径：综合分 / 图形分 / 处理器分

同一场景页面上常同时出现 `Overall / Graphics / CPU` 三个数字，早先只存一个 `bench.3dmark.<scene>`，
导致客户问「图形分」时拿综合分冒充。改为：

```
bench.3dmark.<scene>.<metric>   metric ∈ overall | graphics | cpu
```

`_metric_near(text, start, end)` 只取数字**前面最近**的口径标签（60 字窗口），
找不到再看数字后 20 字（少数页面写成 `32642 Graphics Score`）。
`pick_scene(scene, metric)` 在指定口径缺数据时不做跨口径回退，直接返回 null + note；
只有「没指定场景」时才退到公共场景，且仍按同一 metric 比较。

取舍：宁缺勿错。RX 9070 XT 只有综合分，客户选 graphics 时返回 null，
而不是把 29217 当图形分。

## 14. GB6 污染守卫：同页混排 CPU-Z / Cinebench

Geekbench 聚合页和评测文章里常把 GB6 与 CPU-Z、Cinebench 数字排在一起。
第一版 `is_gb6` 要求页面必须出现 Geekbench，导致重扫 9800X3D 时整页 GB6 被丢空；
放宽成「页面提到 Geekbench 或数字附近有 score/分数」后，CPU-Z 的数字又被误收。

最终守卫：
- `page_is_gb6`：整页判断，命中 `geekbench` 才信；
- `is_gb6(pos)`：只检查数字**前面 90 字**有没有 `cpu-z / cinebench / passmark / blender / v-ray / aida64`。
  检查后面会误伤同段合法的 Geekbench 数字（`test_geekbench_page_ignores_cpu_z_numbers` 就这么挂的）。

## 15. POST 形式串位：`single-core 3121 multi-core 17771`

`RE_GB6_MULTI_POST` 会把 `3121` 前面的 `multi-core` 当成它的标签，抽出 `multi=3121`。
`_post_label_ok(text, pos, opposite)` 的判断是：

- 数字前 25 字出现相反标签；
- **且**这 25 字里没有别的三位数。

两个条件同时满足才丢弃。这样 `3793 Single-Core Score 21647 Multi-Core Score`
里的 21647 仍会被保留（25 字窗口里有 3793），而 `single-core 3121 multi-core`
里的 3121 会被丢掉。窗口从 30 缩到 25、并加上「存在其它三位数」是两次回归测试逼出来的。

## 16. 遗留问题（未修，写在这免得忘）

- **图形分数据源**：5080 曾抽出 `time_spy.graphics=24424`/`cpu=10231`，与 overall 32642 明显不匹配，
  来源未核实，已按「宁缺勿错」删除；接 UL 官方结果页后再补。
- **跨产品污染**：一篇"A vs B"的文章里，B 的规格可能被抽到 A 上。当前靠"产品名在片段内"这种弱约束挡不住，
  需要实体级 span 归属（把句子先绑定到提及的产品）。
- **TDP 语义**：`TDP`、`PPT`、`MTP`、`eco mode 65W` 是四个不同概念，当前统一按 `tdp_w` 存，容易歧义。
- **CPU 的桌面/移动**：`HX/H` 后缀还没拆 variant，笔记本 CPU 与桌面 CPU 可能混。
- **来源层级混用**：285K 用 Geekbench Browser 官方页（tier1，单条提交），9800X3D 用 Notebookcheck
  评测值（tier2，手动补录），同一张表里两者统计口径不同，比较时会提示来源冲突。
