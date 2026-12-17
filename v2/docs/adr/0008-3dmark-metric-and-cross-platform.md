# ADR-0008: 3DMark 口径分离与跨平台对比策略

## Status
Accepted

## Context

P3 作为 P4 售前 Agent 的跑分数据源，客户会问「Time Spy 图形分多少」「9800X3D 和 M4 单核谁强」。
旧实现有两个问题：

1. 3DMark 只存 `bench.3dmark.<scene>` 一个数。页面上 Overall / Graphics / CPU 三个分数同时存在时，
   抽到哪个取决于文本顺序，客户问图形分可能拿到综合分。
2. 桌面 CPU 与手机 SoC 属于不同 `kind`，跨 kind 比较直接拒绝。但客户真实会拿 9800X3D 和 Apple M4
   比 GB6 单核；完全拒绝会让 Agent 答不了，放开又会把不同散热/功耗墙的数字当成同条件。

约束：Geekbench 6 / 3DMark / 安兔兔三套工具本身不可互换；3DMark 不同场景也不可互换；
跨平台只有 GB6 的 single/multi 是同一 workload。

## Decision

### 3DMark 口径

字段改为 `bench.3dmark.<scene>.<metric>`，`metric ∈ overall | graphics | cpu`，由调用方显式传入；
不传时默认 `overall`。

- 抽取：`_metric_near` 取数字前面最近的 Overall/Graphics/CPU 标签，找不到再看数字后 20 字。
- 评分：`pick_scene(scene, metric)` 只在该 metric 内选场景；指定 metric 缺数据时**不跨口径回退**，
  返回 `null` + note。
- MCP：`compare_products(..., scene, metric)` 透传，响应带 `metric` / `metric_label`；
  任一产品缺该口径就不出分，并说明原因。

### 跨平台

- 新增 `DIMENSIONS["cross"]`：只允许 CPU 与 SoC 混合，只用 `bench.gb6.single` / `bench.gb6.multi`
  各 50% 加权。
- 响应带 `cross_platform: true` 和固定警告：
  「跨平台对比（桌面 CPU vs 手机 SoC）：仅使用 Geekbench 6 单核/多核（同一 workload），
  不同平台的散热、功耗墙与调度差异很大，结果仅供参考，不等于实际体验。」
- P4 渲染时把警告放在回答最前面，并在工具返回里写死「谁高谁低」，避免小模型把加权指数
  误读成单核/多核分数。
- GPU 与 CPU/SoC 混合仍然拒绝；跨平台范围暂不扩到 GPU。

## Consequences

### Positive
- 客户问「图形分」不会再拿到综合分；缺数据时明确说缺，可信度高于凑一个数。
- 跨平台问题有答案，且限制写在回答最前面，售前不会把 GB6 当实际体验承诺。
- 口径进入缓存键 `kind|scene|metric`，同一对产品不同口径不会互相覆盖。

### Negative
- 数据覆盖要求变高：RX 9070 XT 没有图形分，`metric=graphics` 时整组返回 null。
- 跨平台只用 GB6，无法回答「M4 和 5080 谁强」这类跨品类问题。
- 来源层级混用仍存在：官方页 tier1 与评测站 tier2 可能给出不同统计口径。

### Neutral
- `SCHEMA_VERSION=2.1`、`WEIGHTS_VERSION=bench-v1.1`，改口径必须清 `comparisons`。
- 前端 UI 不改，口径只体现在 API/MCP 响应字段。

## Alternatives Considered

**自动挑最高分口径**
- 拒绝：同一场景 Overall 恒高于 Graphics，自动挑会让所有问题都答成综合分，等于没区分。

**跨平台直接黑名单**
- 拒绝：客户明确会问桌面 vs 手机，全拒绝等于把常见问题推给人工。

**跨平台混用 3DMark / 安兔兔做换算**
- 拒绝：两套 workload 不同，换算系数没有公开依据，属于编数据。

**跨平台扩到 GPU**
- 暂缓：GPU 与 SoC 的图形负载差异更大，且当前 3DMark 图形分覆盖不全，先不做。

## References

- `v2/agent/domains/electronics.py`（`METRICS`、`DIMENSIONS["cross"]`）
- `v2/agent/extract/rules.py`（`_extract_3dmark`、`_metric_near`）
- `v2/agent/score.py`（`pick_scene` / `score_products`）
- `v2/backend/app/mcp_server.py`（`compare_products`）
- `docs/EXTRACTION-NOTES.md` 第 13–15 节
- ADR-0007: P4 MCP 客户端接入
