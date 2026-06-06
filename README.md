# P3 产品对比网页

基于 Tavily 实时搜索 + DeepSeek V4 的智能产品参数对比工具，附带 MCP Server 供 P4 电商项目作为数据源。

## 核心功能

- 输入 2-20 个产品名称，自动搜索并生成结构化对比
- 参数表：发售时间、CPU、GPU、Geekbench 6、AnTuTu v11、尺寸、重量、屏幕、摄像头、电池、充电、内存、存储
- 维度评分（性能/拍照/续航/便携性/屏幕，0-100）
- AI 综合评价（500-1000 字详细分析）+ 购买建议
- 对比结果自动存入 SQLite，相同产品二次查询秒级命中
- 参数纠正：双击表格 cell 可手动编辑或 AI 重新搜索修正
- 浅色/深色主题切换
- 品牌智能识别（26 个品牌 + 型号前缀 + 缩写展开 + LLM 兜底）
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
| 搜索 | Tavily Search API |
| LLM | DeepSeek V4 Flash（SenseNova） |
| 数据库 | SQLite + SQLAlchemy |
| MCP | Python MCP SDK（FastMCP） |

## 搜索逻辑

```
用户输入 → 品牌识别+规范化 → 查缓存 → 命中直接返回
  ↓ 未命中
第 1 轮："{name} specifications" × 每个产品（并发）
  ↓
LLM 预提取（并发）→ 入库
  ↓
对比 LLM → 生成结构化 JSON
  ↓
有空缺？→ 补搜（Geekbench/AnTuTu 单独搜，其余 3 个一组拼词）
  ↓
增量更新 → 还有空缺继续补 → 没了就结束 → 入库
```

### 搜索词（每个字段一个关键词）

| 字段 | 英文 | 中文 |
|------|------|------|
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

### 品牌识别（四级）

1. 显式品牌名映射（26 个）
2. 型号前缀正则（27 条）
3. 缩写展开（16 条规则）
4. LLM 兜底

## 项目结构

```
P3June/
├── README.md
├── OPTIMIZATION_LOG.md     # 优化记录
├── .env                    # API Key 配置
├── backend/
│   ├── main.py             # FastAPI 入口 (8001)
│   ├── chat.py             # 核心对比引擎 + 提示词
│   ├── search.py           # Tavily 搜索 + 品牌识别
│   ├── database.py         # SQLite CRUD + 缓存
│   ├── models.py           # Product + Comparison 表
│   ├── mcp_server.py       # MCP Server (9 个工具)
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── App.jsx
│       ├── index.css
│       ├── components/
│       │   └── ComparisonPage.jsx
│       └── services/
│           └── api.js
└── instructions/           # 面试教学文档 (17 个)
```

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/chat` | 发送对比请求 |
| GET | `/api/products` | 列出所有产品 |
| GET | `/api/products/search?q=` | 搜索产品 |
| GET | `/api/products/{name}` | 查询单产品 |
| PUT | `/api/products/{name}/field` | 手动纠正字段 |
| POST | `/api/products/{name}/refine` | AI 重新搜索修正 |
| GET | `/api/benchmark/{name}` | 查询跑分 |
| GET | `/api/comparisons` | 对比历史 |
| GET | `/api/health` | 健康检查 |

## MCP Server（P4 数据源）

| 工具 | 用途 | 典型场景 |
|------|------|---------|
| `query_product` | 单产品详情 | 商品详情页 |
| `get_comparison` | 查缓存对比 | "A和B哪个好" |
| `create_comparison` | 实时生成对比 | 新产品对比 |
| `search_products_tool` | 关键词搜索 | 搜索框 |
| `list_by_brand` | 品牌列表 | 品牌旗舰店 |
| `list_by_budget` | 预算筛选 | "3000以内" |
| `find_alternatives` | 替代推荐 | "和XX差不多的" |
| `benchmark_ranking` | 跑分排行 | 性能排行榜 |
| `popular_comparisons` | 热门对比 | 热门推荐 |
