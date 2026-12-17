# ADR-0003: 规则优先、LLM 兜底，且必须回抄证据

## Status
Accepted（已落地，LLM 默认关闭）

## Context
v1 所有字段靠一段巨型提示词抽，贵、慢、不可单测，且提示词里的约束（如"AnTuTu 只要 v11"）会被模型无视。
Geekbench / 3DMark 的写法高度固定，用正则 + 区间校验可以做到确定、可回归。

## Decision
- 规则抽取为主：正则候选 → 单位归一 → 区间校验 → 语义守卫；
- `LLM_ENABLED=false` 为默认，规则抠不到时才调 LLM；
- LLM 输出必须是 `{field, value_raw, evidence_span, confidence}`，`evidence_span` 必填，
  且要过与规则相同的校验器，否则丢弃；
- 每条事实记 `extractor`（如 `gb6.single.post` / `3dmark.steel_nomad`），便于回溯。

## Consequences

### Positive
- 关掉 LLM 也能完整跑（当前生产路径就是纯规则）；
- 单测可穷举边界（32 个用例，含 7 个噪声守卫）；
- 错误可定位：出问题看 `extractor` 就知道是哪条正则。

### Negative
- 规则要持续维护（新写法、中文源格式）；
- 语义型字段（如"影像算法特点"）仍需要 LLM，做不到全确定。

### Neutral
- 提示词仍保留版本化（`agent/prompts/registry.yaml` + sha256），但只服务兜底路径与结论措辞。

## Alternatives Considered
- **纯 LLM**：不可复现、成本高、无法回归。
- **纯规则**：语义字段覆盖不了。
- **外部 API（GSMArena/AnTuTu）**：无公开授权接口，合规与稳定性都不成立。

## References
- `v2/agent/extract/rules.py`
- `v2/tests/test_extract_rules.py`
- `v2/docs/EXTRACTION-NOTES.md`
