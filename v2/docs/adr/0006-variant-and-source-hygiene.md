# ADR-0006: 同名产品按 variant 拆分，且排除视频字幕源

## Status
Accepted（2026-11-17，已验证）

## Context
搜 `RTX 5080` 会同时命中桌面卡和笔记本 GPU。两者同名但 TDP 105W vs 360W、工艺 5nm vs 4nm，
混在一起会让"能效/每瓦"维度直接算错。另一个污染源是 YouTube 评测视频：字幕断句后
`[8:33] Steel Nomad` 与 `9355` 在文本上相邻，但语义上并不是一条完整的分数陈述。

## Decision
1. `resolve()` 增加 `variant`：`laptop` / `desktop`（GPU 默认 desktop）。
   笔记本版 ID 追加 `-laptop`，与桌面版是两个产品。
2. 抽取时，`variant=desktop` 的产品跳过标题含 laptop/notebook/笔记本/移动版的源；
   `spec.*` 字段若上下文出现 `TGP / Max-Q / mobile` 也跳过。
3. 视频站点（youtube / youtu.be / bilibili / douyin / tiktok）整源不进抽取。
4. 检索式对桌面 GPU 追加 `desktop` 关键词，降低命中笔记本页的概率。

## Consequences

### Positive
- RTX 5080 的 `tdp_w` 从错误的 105W 修正为 360W，`node_nm` 从 5 修正为 4；
- 笔记本版可以单独入库、单独对比，不会被桌面版覆盖；
- 分数不再来自字幕转录，来源可信度提升。

### Negative
- 视频里确实可能有真实跑分（画面上的结果页），排除后覆盖率下降；
- `variant` 只覆盖 GPU 与显式命名的 CPU，HX/H 移动版仍未拆分。

### Neutral
- 厂商官网导航栏若出现 "Laptop"，可能误跳过整页；目前只在标题命中，风险可控。

## Alternatives Considered
- **只靠来源层级压制**：笔记本评测也可能是 tier 2，压不住。
- **按数值区间推断**：360W 与 105W 都合法，无法判定哪个属于桌面版。
- **保留视频源但降低置信度**：字幕断句错误无法用置信度表达，仍会污染分数。

## References
- `v2/agent/resolve.py`
- `v2/agent/extract/rules.py`
- `v2/docs/EXTRACTION-NOTES.md`
