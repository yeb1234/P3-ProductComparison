# ADR-0007：P4 以 MCP 客户端接入 P3，跑分请求走确定性护栏

## Status

Accepted（2026-11-17）

## Context

P3 已经不是独立 Demo，而是 P4 售前客服 Agent 的一部分：用户问「5080 和 9070 XT 差多少」时，
P4 需要真数据，而不是让模型凭记忆编。P3 已暴露 Streamable HTTP MCP（四个工具，12415）。

P4 的工具层是自建注册表（`TOOLS` + `register_tool`），有 JSON Schema 校验、读写分流、
按 agent 过滤，没有现成的 MCP 客户端适配器。实测本地 8B 模型在选工具这一步不稳定：
问跑分它会回「您好，请问有什么可以帮您？」。

## Decision

1. P4 新增 `backend/app/agents/tools/product_bench_tool.py`，作为 MCP **客户端**，
   把 P3 的工具收成三个业务工具：`compare_benchmarks` / `get_bench_facts` / `search_bench_products`，
   只注册给 `presale`。
2. 连接走 Docker 网络：P4 容器额外接入 `v2_default`，`P3_MCP_URL=http://p3v2-mcp:8000/mcp`；
   跨网络调试时用宿主 `127.0.0.1:12415`。
3. 加一条确定性护栏 `rule_select_benchmark()`：命中跑分关键词且能抠出 ≥2 个型号时，
   直接指定 `compare_benchmarks`，不让模型再选一次。型号形态用于推断 `kind`（CPU/GPU/SoC）。
4. P3 不可达、超时、返回业务错误时，工具只回降级话术，不抛异常、不阻塞对话。
5. P3 的 `compare_products` 把 `ValueError` 转成 `{"error": ...}` 返回，
   避免变成 MCP 的 `Error executing tool`（对调用方不可读）。

## Consequences

### Positive
- 跑分对话在 8B 模型上也能稳定命中工具，数字全部来自库，不靠记忆。
- P4 不需要引入额外的 MCP 框架，沿用现有注册表与审计链路。
- 口径错误（单核/多核错位）在 P3 侧被拦掉，P4 拿到的就是可用数据。

### Negative
- 护栏里的型号正则是演示级覆盖（RTX/RX/Ryzen/Ultra/M 系/骁龙），陌生命名会退回给模型。
- 每次工具调用新建一次 MCP 会话，握手成本约 0.3–1s，没有做连接池。
- P4 容器需要跨 compose 网络，部署时必须显式 `docker network connect` 或 compose 声明 external network。

### Neutral
- 工具默认不刷新 P3 缓存；需要最新数据时由 P3 侧 `refresh=true` 重扫。

## Alternatives Considered

**引入 langchain-mcp-adapters，把 MCP 工具直接塞进 LangGraph 工具列表**
- 否决：P4 的 executor 有六道关、二次确认、按 agent 过滤，外部工具绕开这层会破坏写操作的安全边界。

**让模型自由选工具，不加规则**
- 否决：实测同一句跑分问题，模型返回打招呼的概率很高；客服场景不能靠运气。

**P4 直连 P3 的 REST API**
- 否决：MCP 是既定集成方式，REST 会把两边的 schema 再耦合一次。

## References

- `v2/backend/app/mcp_server.py`（P3 四工具）
- `P4Agent电商/backend/app/agents/tools/product_bench_tool.py`（P4 客户端与护栏）
- `docs/ARCHITECTURE.md` §4.4（P4 MCP 接入现状；旧 `ARCHITECTURE_V2.md` 已归档到根 `archive/legacy-v1/docs/`）
