# P3 v2 文档中心

本目录是 P3F v2 的**当前有效文档**。历史 v1 文档与早期面试材料已移至仓库根 `archive/`，不要作为现状依据。

## 阅读路径

| 文档 | 适合谁看 | 内容 |
|---|---|---|
| [`../README.md`](../README.md) | 所有人 | 交付总览、快速开始、路由表、目录树、已知边界 |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | 研发 / 架构评审 | 容器拓扑、模块边界、扫描/聊天/目录读取数据流、数据模型、缓存与资源交付 |
| [`API.md`](API.md) | 前端 / 下游 Agent / 集成方 | REST API 请求响应、状态码、MCP 四工具签名、P4 兼容契约 |
| [`OPERATIONS.md`](OPERATIONS.md) | 运维 / 部署 / 值班 | 启动与升级、健康检查、日志、备份恢复、配置项、故障排查（含 pg 退出导致后端崩溃循环） |
| [`DATA-GOVERNANCE.md`](DATA-GOVERNANCE.md) | 数据维护 / 下游电商 | 严格信源规则、质量检查、字段口径、人工校正与只读消费边界 |
| [`TESTING.md`](TESTING.md) | 研发 / 验收 | 测试分层、执行命令、性能基线、发布前检查清单与未覆盖边界 |
| [`SECURITY.md`](SECURITY.md) | 研发 / 运维 / 安全评审 | 密钥管理、端口暴露、默认口令、容器权限、已知缺口与加固清单 |
| [`CHANGELOG.md`](CHANGELOG.md) | 所有人 | 按日期记录已交付变更 |
| [`DOMAIN-ROADMAP.md`](DOMAIN-ROADMAP.md) | 产品 / 研发 | 从数码跑分扩展到汽车等品类的演进路线 |
| [`EXTRACTION-NOTES.md`](EXTRACTION-NOTES.md) | 数据 / 算法 | 真实数据暴露的抽取缺陷与修法（历史检索通道背景已注明） |
| [`examples/`](examples/) | 集成方 | `/api/scan` 响应示例与说明 |
| [`../CONTRIBUTING.md`](../CONTRIBUTING.md) | 开发者 | 代码结构约定、测试/文档同步、提交与评审要求 |

## 架构决策记录（ADR）

| 编号 | 标题 | 状态 |
|---|---|---|
| [0001](adr/0001-fastapi-postgres-pgvector.md) | 用 FastAPI + PostgreSQL + pgvector 作为底座 | Accepted（端口以 OPERATIONS 为准） |
| [0002](adr/0002-eav-fact-layer.md) | 事实层用 EAV + 域前缀字段，不扩宽表 | Accepted |
| [0003](adr/0003-rules-first-llm-fallback.md) | 规则优先、LLM 兜底，且必须回抄证据 | Accepted |
| [0004](adr/0004-same-scene-3dmark.md) | 3DMark 以场景为一等维度，跨场景不出综合分 | Superseded in part by 0008 |
| [0005](adr/0005-domain-registry.md) | 品类注册表驱动，评分与渲染不写死品类 | Accepted |
| [0006](adr/0006-variant-and-source-hygiene.md) | 同名产品按 variant 拆分，且排除视频字幕源 | Accepted |
| [0007](adr/0007-p4-mcp-client.md) | P4 以 MCP 客户端接入 P3，跑分请求走确定性护栏 | Accepted |
| [0008](adr/0008-3dmark-metric-and-cross-platform.md) | 3DMark 口径分离与跨平台对比策略 | Accepted |
| [0009](adr/0009-delivery-structure-and-perf.md) | 性能优化、共享资源外链化与商业交付目录/文档体系 | Accepted |

## 文档维护规则

- 运行端口、镜像名、接口路径、测试数量、性能数字以本目录文档与根 `README.md` 为准；改代码/配置时同步更新对应文档与 `CHANGELOG.md`。
- 历史决策保持 ADR 原文，不直接改写结论；若后续变更推翻旧决策，新增 ADR 并标注 Superseded。
- 真实密钥、个人路径与内网凭据不写入文档；命令中的本机路径仅作示例。
- 文档入口只保留 [`../README.md`](../README.md) 与本文，避免散落的临时说明文件。