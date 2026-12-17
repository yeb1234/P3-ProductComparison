# ADR-0004: 3DMark 以场景为一等维度，跨场景不出综合分

## Status
Accepted（已落地）

## Context
3DMark 有 Steel Nomad / Speed Way / Time Spy / Port Royal / Wild Life / Solar Bay / Fire Strike
等多个场景，同一张卡在不同场景的分数没有可比性。v1 把 3DMark 当一个字段，导致「Time Spy 18000」
和「Steel Nomad 9000」被放在一起排名，结论是错的。

## Decision
- 事实字段按场景拆：`bench.3dmark.<scene>`，场景清单固定在 `agent/domains/electronics.py`；
- 评分时找**公共场景**，顺序 `steel_nomad → speed_way → time_spy → port_royal → wild_life →
  solar_bay → fire_strike`；
- 没有公共场景时整维 `null`，写 `notes` 说明，绝不跨场景折算；
- `result.scores.scene` 回传实际使用的场景，前端可显示「本对比基于 Steel Nomad」。

## Consequences

### Positive
- 结论可辩护："同为 Steel Nomad，100 vs 76.3"；
- 不会因为某产品只测了 Time Spy 就被排除或错排；
- 场景是缓存键的一部分，换场景不会命中旧结果。

### Negative
- 覆盖度下降：两个产品没有公共场景时该维度就是空的（这是正确行为，不是缺陷）；
- 场景清单需要随 UL 更新维护。

### Neutral
- 当前取"场景总分"，未区分 Graphics / CPU 子分，等口径拍板后再加 `scene+metric` 复合字段。

## Alternatives Considered
- **跨场景加权折算**：没有公开换算系数，属于造数据。
- **只留 Time Spy**：老卡/新卡覆盖不全，且移动端场景缺失。
- **LLM 判断"大致可比"**：不可复现，直接否掉。

## References
- `v2/agent/score.py`
- `v2/agent/domains/electronics.py`
