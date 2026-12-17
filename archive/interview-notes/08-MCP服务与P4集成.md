# MCP 服务与 P4 集成

## 什么是 MCP？

MCP（Model Context Protocol）是 Anthropic 提出的标准化 AI 工具协议。让 AI 助手能调用外部工具获取数据。

## P3 的 MCP Server

P3 作为 MCP Server，暴露 9 个工具给 P4 电商助手调用：

```
P4 电商助手（MCP Client）
    │
    │ MCP 协议
    ▼
P3 MCP Server（mcp_server.py）
    │
    ├── query_product(name)           -- 单产品详情
    ├── get_comparison(product_names) -- 查缓存对比
    ├── create_comparison(product_names) -- 实时生成对比
    ├── search_products_tool(query)   -- 关键词搜索
    ├── list_by_brand(brand)          -- 品牌列表
    ├── list_by_budget(max_price)     -- 预算筛选
    ├── find_alternatives_tool(name)  -- 替代推荐
    ├── benchmark_ranking(metric)     -- 跑分排行
    └── popular_comparisons()         -- 热门对比
```

## 9 个工具详解

### 核心工具

| 工具 | 输入 | 输出 | 典型场景 |
|------|------|------|---------|
| `query_product` | 产品名 | 完整参数 JSON | "iPhone 16 Pro 参数" |
| `get_comparison` | 产品名列表 | 对比结果 JSON | "A和B哪个好"（已有数据） |
| `create_comparison` | 产品名列表 | 对比结果 JSON | "A和B哪个好"（新数据） |

### 搜索与浏览

| 工具 | 输入 | 输出 | 典型场景 |
|------|------|------|---------|
| `search_products_tool` | 关键词 | 产品列表 | 搜索框 |
| `list_by_brand` | 品牌名 | 产品列表 | 品牌旗舰店 |
| `list_by_budget` | 最高预算 | 产品列表 | "3000以内" |

### 推荐与排行

| 工具 | 输入 | 输出 | 典型场景 |
|------|------|------|---------|
| `find_alternatives_tool` | 产品名 | 替代推荐 | "和XX差不多的" |
| `benchmark_ranking` | 指标 | 排行榜 | "性能最强的" |
| `popular_comparisons` | 无 | 热门组合 | "大家都在比什么" |

## P4 调用流程

```
用户："iPhone 16 和小米15 哪个好？"
    │
    ▼ P4 电商助手
    先调 get_comparison(["iPhone 16", "小米15"])
    │
    ├─ 命中缓存 → 直接返回结果
    │
    └─ 未命中 → 调 create_comparison(["iPhone 16", "小米15"])
        │
        ▼ P3 内部
        Tavily 搜索 → LLM 生成 → 入库 → 返回结果
        │
        ▼ 下次
        get_comparison 直接命中缓存（秒出）
```

## MCP 配置

P4 接入配置（Claude Desktop / Cursor 等）：

```json
{
  "mcpServers": {
    "product-compare": {
      "command": "python",
      "args": ["C:\\ProjectYeb\\P3June\\backend\\mcp_server.py"],
      "env": {
        "OPENAI_API_KEY": "你的key",
        "OPENAI_BASE_URL": "https://token.sensenova.cn/v1",
        "TAVILY_API_KEY": "你的key"
      }
    }
  }
}
```

## 双用途设计

P3 同时服务于两个场景：

```
场景 1：独立 Web 应用
  用户 → 浏览器 → FastAPI → 对比结果页面

场景 2：MCP 数据源
  P4 电商助手 → MCP 协议 → P3 MCP Server → 结构化数据
```

**共享的底层**：
- 同一个 `compare_products()` 函数
- 同一个 SQLite 数据库
- 同一套搜索和 LLM 逻辑

## 面试讲法

> "P3 有一个 MCP Server，暴露 9 个工具给下游 P4 电商助手调用。核心是 `get_comparison` 和 `create_comparison`——先查缓存，没有就实时生成。这样 P4 不需要自己做搜索和 LLM，直接调 P3 就能拿到结构化的对比数据。P3 同时作为独立 Web 应用和 MCP 数据源，共享同一套搜索、LLM、数据库逻辑，是典型的双用途设计。"
