# P3 产品对比网页

基于 Tavily 实时搜索 + DeepSeek V4 的智能产品参数对比工具，附带 MCP Server 供 P4 电商项目作为数据源。

## 核心功能

- 输入 2-20 个产品名称，自动搜索并生成结构化对比
- 参数表：发售时间、CPU、GPU、Geekbench 6、AnTuTu v11、尺寸、重量、屏幕、摄像头、电池、充电、内存、存储
- 维度评分（性能/拍照/续航/便携性/屏幕，0-100）
- AI 综合评价（500-1000 字详细分析）+ 购买建议
- 对比结果自动存入 SQLite，相同产品二次查询秒级命中
- 浅色/深色主题切换
- 品牌智能识别（中英文品牌名 + 型号前缀 + 缩写展开 + LLM 兜底）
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
| 搜索 | Tavily Search API（简化多轮搜索） |
| LLM | DeepSeek V4 Flash（SenseNova） |
| 数据库 | SQLite + SQLAlchemy |
| MCP | Python MCP SDK（FastMCP） |

## 搜索逻辑

### 整体流程

```
用户输入产品名
    ↓
品牌识别 + 规范化（中英文映射、缩写展开、LLM 兜底）
    ↓
查缓存 → 命中直接返回
    ↓
第 1 轮：每个产品搜 1 次 "{name} specifications"（并发）
    ↓
LLM 预提取：逐产品从搜索结果中提取全量参数入库（并发）
    ↓
对比 LLM：生成结构化 JSON
    ↓
有空缺？→ 补搜：
  - 缺 Geekbench 6 → "{name} Geekbench 6"（通常带 CPU 信息）
  - 缺 AnTuTu v11 → "{name} AnTuTu v11"（通常带 CPU 信息）
  - 其余字段 → 每 3 个一组拼 "{name} 重量 屏幕 电池"
    ↓
搜完再生成 LLM → 还有空缺继续补 → 没了就结束
    ↓
结果入库
```

### 搜索词（每个字段一个关键词，不啰嗦）

| 字段 | 英文搜索词 | 中文搜索词 |
|------|-----------|-----------|
| release_date | release date | 发布时间 |
| cpu_model | CPU | CPU |
| gpu_model | GPU | GPU |
| geekbench6 | Geekbench 6 | Geekbench 6 |
| antutu_score | AnTuTu v11 | 安兔兔 v11 |
| dimensions | dimensions | 尺寸 |
| weight | weight | 重量 |
| screen_size | screen | 屏幕 |
| camera_specs | camera | 摄像头 |
| battery | battery | 电池 |
| charging | charging | 充电 |
| ram | RAM | 内存 |
| storage | storage | 存储 |

### 补搜策略

- **单独搜**：Geekbench 6、AnTuTu v11（搜索结果通常会顺带包含 CPU/GPU 信息）
- **拼词搜**：其余字段每 3 个一组，`"{name} 重量 屏幕 电池"`
- **并发执行**：所有 Tavily 搜索和 LLM 预提取均并发

### 品牌识别

三级识别，最后一级 LLM 兜底：

1. **显式品牌名**：中英文品牌映射（26 个品牌）
2. **型号前缀**：正则匹配（iPhone、Galaxy、Find X、Mate、Pixel 等）
3. **缩写展开**：`16pro` → `iPhone 16 Pro`，`s25u` → `Samsung Galaxy S25 Ultra`
4. **LLM 兜底**：以上都识别不了时调 LLM 规范化

### AnTuTu 版本

只提取 v11 版本的分数，v10 及更早版本丢弃不入库。

## 项目结构

```
P3June/
├── README.md
├── TEST_REPORT.md          # 测试数据与性能报告
├── .env                    # API Key 配置
├── backend/
│   ├── main.py             # FastAPI 入口 (8001)
│   ├── chat.py             # LangChain 对话链 + JSON 生成
│   ├── search.py           # Tavily 搜索（简化多轮）
│   ├── database.py         # SQLite CRUD + 品牌识别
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
