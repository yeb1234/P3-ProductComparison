# ADR-0005: 品类注册表驱动，评分与渲染不写死品类

## Status
Accepted（electronics 已实现，auto 占位）

## Context
v1 的字段、场景、权重、文案全部写死在提示词和前端 `SPEC_LABELS` 里，换品类等于重写。
用户明确要求：以后要能对比汽车参数（汽车之家式表格），做成 Agent。

## Decision
- `agent/domains/` 定义 `FieldSpec`（key/label/unit/区间/方向）、`Dimension`（字段加权或比值）、
  `DomainProfile`（kinds/fields/dimensions/wildcards/scene_param）；
- 电子产品 profile 完整实现；汽车 profile 只声明 `auto.*` 字段与维度，作为路线图占位；
- `score.py` 只读 profile 结构，不认识具体字段名；
- 前端按 profile 渲染表格，而不是按 13 个写死的 key。

## Consequences

### Positive
- 加品类 = 加一个 profile 文件 + 一组解析规则，不改表、不改评分；
- 字段区间校验也来自 profile，新品类自动获得"宁缺勿错"的保护；
- 汽车参数可以复用同一套证据/冲突/缓存机制。

### Negative
- 跨品类共用 EAV 表，字段命名必须严格带前缀，拼错不会被数据库拦住；
- 汽车的"配置差异"（同一车型多配置）比电子产品复杂，profile 需要 `trim` 概念，当前未设计。

### Neutral
- 权重需要人工校准，首版参考公开评测的口径。

## Alternatives Considered
- **每品类独立服务**：部署与维护成本翻倍，个人项目不划算。
- **一套写死的手机 schema**：与"以后做车"直接冲突。

## References
- `v2/agent/domains/base.py`
- `v2/agent/domains/auto.py`
- `v2/docs/DOMAIN-ROADMAP.md`
