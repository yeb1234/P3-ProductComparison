# P3 产品对比网页

基于 Tavily 实时搜索 + DeepSeek V4 的智能产品参数对比工具，附带 MCP Server 供 P4 电商项目作为数据源。

## 核心功能

- 输入 2-4 个产品名称，自动搜索并生成结构化对比
- 参数表：发售时间、芯片、Geekbench 6、AnTuTu、手机尺寸、重量、屏幕、摄像头、电池、充电、内存、存储
- 维度评分（性能/拍照/续航/便携性/屏幕，0-100）
- AI 综合评价 + 购买建议
- 对比结果自动存入 SQLite，相同产品二次查询 38ms 命中
- 浅色/深色主题切换
- MCP Server（9 个工具）供 P4 电商调用

## 快速启动

### 1. 配置 API Key

```bash
cp .env.example .env
# 编辑 .env，填入：
#   OPENAI_API_KEY=你的key
#   OPENAI_BASE_URL=https://token.sensenova.cn/v1
#   LLM_MODEL=deepseek-v4-flash
#   TAVILY_API_KEY=你的key
```

### 2. 启动后端

```bash
cd backend
pip install -r requirements.txt
python main.py
```

后端运行在 http://localhost:8001

### 3. 启动前端

```bash
cd frontend
npm install
npm run dev
```

前端运行在 http://localhost:5173

## 技术栈

| 层 | 技术 |
|---|------|
| 前端 | React 19 + Vite 6 + TailwindCSS 4 |
| 后端 | Python FastAPI + LangChain |
| 搜索 | Tavily Search API（1-2 轮智能补漏） |
| LLM | DeepSeek V4 Flash（SenseNova） |
| 数据库 | SQLite + SQLAlchemy |
| MCP | Python MCP SDK（FastMCP） |

## 项目结构

```
P3June/
├── README.md
├── TEST_REPORT.md          # 测试数据与性能报告
├── .env                    # API Key 配置
├── backend/
│   ├── main.py             # FastAPI 入口 (8001)
│   ├── chat.py             # LangChain 对话链 + JSON 生成
│   ├── search.py           # Tavily 搜索（对比+智能补漏）
│   ├── database.py         # SQLite CRUD + 扩展查询
│   ├── models.py           # Product + Comparison 表
│   ├── mcp_server.py       # MCP Server (9 个工具)
│   └── requirements.txt
└── frontend/
    ├── index.html
    ├── vite.config.js
    ├── package.json
    └── src/
        ├── App.jsx
        ├── index.css
        ├── components/
        │   └── ComparisonPage.jsx
        └── services/
            └── api.js
```

## MCP Server（P4 数据源）

9 个工具：

| 工具 | 用途 | 典型场景 |
|------|------|---------|
| `query_product` | 单产品详情 | 商品详情页 |
| `get_comparison` | 查缓存对比 | "A和B哪个好"（已有数据） |
| `create_comparison` | 实时生成对比 | "A和B哪个好"（新数据） |
| `search_products_tool` | 关键词搜索 | 搜索框 |
| `list_by_brand` | 品牌列表 | 品牌旗舰店 |
| `benchmark_ranking` | 跑分排行 | 性能排行榜 |
| `popular_comparisons` | 热门对比 | 热门推荐 |

P4 接入配置：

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

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/chat` | 发送对比请求 |
| GET | `/api/products` | 列出所有产品 |
| GET | `/api/products/search?q=` | 搜索产品 |
| GET | `/api/products/{name}` | 查询单产品 |
| GET | `/api/benchmark/{name}` | 查询跑分 |
| GET | `/api/comparisons` | 对比历史 |
| GET | `/api/health` | 健康检查 |
