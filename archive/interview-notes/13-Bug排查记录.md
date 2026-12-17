# Bug 排查记录

## Bug 1：补搜死循环

### 现象
补搜轮数跑满 5 轮，Geekbench 6 和 AnTuTu 始终填不上，每次补搜后 LLM 还是输出"未查到"。

### 排查过程
1. 看日志：补搜确实搜到了数据（"补查完成: 51233 字符"）
2. 看 LLM 输入：all_search_text 已经累积到 30 万字符
3. 分析：补搜的新数据（~5000 字）被追加到 30 万字的全文末尾
4. LLM 重新看全部 30 万字时，补搜的小量数据被前面大量文本淹没

### 根因
补搜后 LLM 重新生成时看的是全部累积文本，补搜的新数据占比太小（1.6%），被淹没。

### 修复
改成增量更新：只把补搜的新数据 + 当前结果 JSON 发给 LLM，不重看全文。

```python
# Before: LLM 重新看全部
llm_input = all_search_text[:450000]  # 30 万字

# After: 只看新数据
update_prompt = f"""
你之前的结果里 {missing_fields} 是空的，这是新搜到的数据，请更新。
当前结果：{json.dumps(result_data)}
新数据：{new_text[:100000]}
"""
```

### 教训
LLM 的注意力有限，输入越长，对细节的关注度越低。补搜的小量数据需要单独突出，不能混在大文本里。

---

## Bug 2：3-4 个产品对比后回到 2 个输入框

### 现象
用户输入 3 个产品对比完成后，点"返回"或"首页"，输入框变回 2 个，第 3 个产品名丢失。

### 排查过程
1. 看 `goHome()`：`setInputs(["", ""])` — 重置为 2 个空输入框
2. 看 `goBack()`：同样重置
3. 看 `runCompare()`：成功后没有同步 inputs

### 根因
`goHome` 和 `goBack` 都把 inputs 重置为 `["", ""]`，没有保留用户输入。

### 修复
```javascript
// Before
const goHome = () => {
  setInputs(["", ""]);  // 重置
};

// After
const goHome = () => {
  // 保留 inputs，不重置
};

// 对比成功后同步 inputs
const resultNames = data.result.product_names || names;
setInputs(resultNames);
```

---

## Bug 3：OPPO/vivo 品牌识别失败

### 现象
用户输入 "OPPO Find X8" 或 "vivo X200"，`detect_brand()` 返回 None，走英文搜索路径。

### 排查过程
1. 看 `BRAND_CN_TO_EN`：没有 OPPO 和 vivo 的中文映射
2. `is_chinese_brand_product()` 依赖 `BRAND_CN_TO_EN`，匹配不到就返回 False
3. OPPO/vivo 在 `CHINESE_BRANDS` 集合里有，但入口 `BRAND_CN_TO_EN` 没有

### 根因
`BRAND_CN_TO_EN` 只有 9 个品牌，OPPO 和 vivo 的中英文名相同，没有被收录。

### 修复
```python
BRAND_CN_TO_EN = {
    # ... 原有 9 个
    "OPPO": "OPPO",    # 新增
    "vivo": "vivo",    # 新增
    "iQOO": "iQOO",    # 新增
    "红魔": "RedMagic", # 新增
    # ... 共 26 个
}
```

---

## Bug 4：AnTuTu v10 分数混入

### 现象
对比结果里 AnTuTu 分数忽高忽低，有时是 v10 分数（~100 万），有时是 v11 分数（~150 万）。

### 排查过程
1. 搜索结果里同时有 v10 和 v11 的数据
2. LLM 提取时没有版本判断，随机选一个
3. v10 和 v11 评分标准不同，混用严重误导

### 根因
提示词只说"注明版本"，没有要求只提取 v11。

### 修复
1. 搜索词锁定：`"AnTuTu v11 score"` 而不是 `"AnTuTu benchmark score"`
2. 正则判断：只接受 `\bv\s*11\b` 匹配的结果
3. 提示词明确："只写 v11 版本，搜索结果中只有 v10 的话写'未查到'"

---

## Bug 5：国内品牌搜索结果不精准

### 现象
搜 "vivo X9 Pro" 时，gsmarena 返回的是笼统的 "vivo X9" 系列，分不清 X9、X9 Pro、X9s。

### 排查过程
1. 第 1 轮搜索限定了 `include_domains=["gsmarena.com", ...]`
2. 国外源对国内品牌型号区分很粗
3. 国内源（如 zol.com.cn）区分更精准

### 根因
所有品牌都用同一套域名限定策略，没有区分国内外品牌。

### 修复
```python
# 国内品牌不限定域名
domains = None if use_chinese else SPEC_DOMAINS
r = client.search(query=query, include_domains=domains, ...)
```

---

## Bug 6：搜索词堆砌导致结果不精准

### 现象
搜索词 `"iPhone 16 full specifications release date chipset dimensions weight display camera battery charging RAM storage"` 返回的结果反而不如简短的 `"iPhone 16 specifications"`。

### 排查过程
1. 对比两种搜索词的结果质量
2. 长搜索词被搜索引擎拆分成多个片段匹配，相关性下降
3. 短搜索词让搜索引擎自己判断最相关的内容

### 根因
Tavily 的 advanced 搜索深度本身就能返回详细内容，堆砌关键词反而干扰排序。

### 修复
每个字段只用一个关键词，搜索词从 `"full specifications release date chipset dimensions ..."` 简化为 `"specifications"`。

---

## 面试讲法

> "项目中遇到的最典型的 bug 是补搜死循环。补搜回来的数据被追加到 30 万字的全文末尾，LLM 重新看全部文本时，补搜的小量数据被淹没，反复输出'未查到'。排查过程是看日志确认补搜确实搜到了数据，然后分析 LLM 输入发现新数据占比只有 1.6%。修复方案是改成增量更新——只把新数据和当前结果发给 LLM，不让它重看全文。这个 bug 教会我一个原则：LLM 的注意力有限，输入越长对细节的关注度越低，关键数据需要单独突出。"
