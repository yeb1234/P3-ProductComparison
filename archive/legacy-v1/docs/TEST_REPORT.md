# P3 测试报告

测试日期：2026-06-06

---

## 1. 测试环境

| 项目 | 值 |
|------|-----|
| OS | Windows 11 Pro 10.0.26200 |
| Python | 3.11.9 |
| Node.js | v22.14.0 |
| 后端端口 | 8001 |
| 前端端口 | 5173 |
| LLM | DeepSeek V4 Flash (SenseNova) |
| 搜索引擎 | Tavily Search API |

---

## 2. 端到端对比测试

### 测试用例：小米15 vs iPhone 16

**API 调用：**
```bash
curl -X POST http://localhost:8001/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "对比小米15和iPhone 16"}'
```

**结果：**
- success: true
- specs: 12 行（10 必查 + 2 可选）
- scores: 5 维度
- verdict: 有

**参数表输出：**

| 参数 | 小米15 | iPhone 16 | 胜出 |
|------|--------|-----------|------|
| 发售时间 | 2024年10月 | 2024年9月 | - |
| 芯片 | Snapdragon 8 Elite (3nm) | Apple A18 (3nm) | 小米15 |
| Geekbench 6 | 3053/9261 | 3264/7899 | 小米15 |
| AnTuTu | AnTuTu v10 3084263 | AnTuTu v10 1985600 | 小米15 |
| 手机尺寸 | 152.3×71.2×8.08mm | 147.6×71.6×7.8mm | - |
| 重量 | 189g | 170g | iPhone 16 |
| 屏幕 | 6.4英寸 2670×1200 | 6.1英寸 2556×1179 60Hz | 小米15 |
| 摄像头 | 50MP主摄+50MP潜望长焦 | 48MP主摄+12MP超广角 | iPhone 16 |
| 电池 | 5240 mAh | 3561 mAh | 小米15 |
| 充电 | 90W有线 | 25W MagSafe无线 | 小米15 |
| 内存 | 12GB/16GB | 8GB | 小米15 |
| 存储 | 256/512GB/1TB | 128/256/512GB | 小米15 |

**维度评分：**

| 维度 | 小米15 | iPhone 16 |
|------|--------|-----------|
| 性能 | 88 | 85 |
| 拍照 | 82 | 85 |
| 续航 | 90 | 65 |
| 便携性 | 80 | 90 |
| 屏幕 | 88 | 72 |

---

## 3. 性能数据

### 3.1 首次对比（冷启动）

| 阶段 | 耗时 | 说明 |
|------|------|------|
| 产品名提取 | 0.0s | 正则快速路径，跳过 LLM |
| Tavily 搜索 | 5.9s | 3 轮搜索，advanced 深度 |
| LLM 生成 | 19.8s | DeepSeek V4 Flash |
| 数据入库 | 0.0s | 直接从 JSON 提取，无额外 LLM |
| **总计** | **~49s** | |

### 3.2 缓存命中

| 场景 | 耗时 |
|------|------|
| API 缓存命中 | 38ms |
| MCP get_comparison | 3ms |

### 3.3 性能优化措施

| 优化 | 效果 |
|------|------|
| 正则提取产品名（跳过 LLM） | 省 3-5s |
| 两个产品合并一轮搜（vs 分开搜） | 省 10-15s |
| 4 轮搜索 → 3 轮 | 省 3-5s |
| Product 数据从 JSON 直接提取 | 省 5-8s（去掉一个 LLM 调用） |
| 缓存机制 | 重复查询 38ms |

---

## 4. 搜索策略

### 当前 3 轮搜索

| 轮次 | 查询 | max_results | 深度 | 目标 |
|------|------|-------------|------|------|
| 1 | 英文综合 | 5 | advanced | 参数 + 尺寸 + 跑分 |
| 2 | 中文综合 | 4 | advanced | 补充中文源数据 |
| 3 | 跑分深挖 | 5 | advanced | Geekbench 6 + AnTuTu |

**搜索词示例（轮次 1）：**
```
Xiaomi 15 vs iPhone 16 specifications comparison performance
release_date cpu_model geekbench6 antutu_score dimensions weight screen_size camera_specs battery charging ram storage
```

---

## 5. 数据入库验证

### Product 表字段覆盖

| 字段 | 来源 | 状态 |
|------|------|------|
| name | LLM 提取 | ✅ |
| brand | 自动检测 | ✅ |
| cpu_model | specs["cpu_model"] | ✅ |
| geekbench6 | specs["geekbench6"] | ✅ |
| geekbench6_single | 解析 "3053/9261" | ✅ |
| geekbench6_multi | 解析 "3053/9261" | ✅ |
| antutu_score | specs["antutu_score"] | ✅ |
| dimensions | specs["dimensions"] | ✅ |
| dim_length/width/thickness | 解析 "152.3×71.2×8.08mm" | ✅ |
| weight | specs["weight"] | ✅ |
| battery | specs["battery"] | ✅ |
| charging | specs["charging"] | ✅ |
| release_date | specs["release_date"] | ✅ |
| camera_specs | specs["camera_specs"] | ✅ |
| ram | specs["ram"] | ✅ |
| storage | specs["storage"] | ✅ |

### Comparison 表

| 字段 | 内容 |
|------|------|
| query_text | 用户原始输入 |
| product_names | ["小米15", "iPhone 16"] |
| result_json | 完整结构化 JSON（含 verdict、scores、specs） |

---

## 6. MCP 工具测试

| 工具 | 测试结果 | 备注 |
|------|---------|------|
| query_product | ✅ | 返回完整参数 |
| get_comparison | ✅ 3ms | 缓存命中 |
| create_comparison | ✅ ~49s | 触发完整流程 |
| search_products_tool | ✅ | 模糊搜索 |
| list_by_brand | ✅ | 按品牌筛选 |
| benchmark_ranking | ✅ | 跑分排行 |
| popular_comparisons | ✅ | 热门组合 |

---

## 7. 前端验证

| 功能 | 状态 |
|------|------|
| 浅色主题默认 | ✅ |
| 深色主题切换 | ✅ |
| 产品卡片渲染 | ✅ |
| 参数表格 + 胜者高亮 | ✅ |
| 维度评分条 | ✅ |
| AI 综合评价 | ✅ |
| 历史对比列表 | ✅ |
| Vite proxy → 后端 | ✅ |
| 响应式（移动端） | ✅ |

---

## 8. 已知限制

| 问题 | 原因 | 影响 |
|------|------|------|
| LLM 生成耗时 ~20s | DeepSeek V4 API 响应速度 | 首次对比 49s |
| 偶尔搜不到尺寸/重量 | Tavily 返回不稳定 | 部分参数显示"未查到" |
| 仅支持手机类别 | 当前 prompt 和模型针对手机 | 扩展需改 prompt |

---

## 9. 测试命令参考

### 测试后端健康
```bash
node -e "fetch('http://localhost:8001/api/health').then(r=>r.json()).then(console.log)"
```

### 测试对比 API
```bash
node -e "
fetch('http://localhost:8001/api/chat', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({message: '对比小米15和iPhone 16'})
}).then(r=>r.json()).then(d=>console.log(d.success, d.result?.specs?.length, 'specs'))
"
```

### 测试缓存速度
```bash
node -e "
const t=Date.now();
fetch('http://localhost:8001/api/chat', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({message: '对比小米15和iPhone 16'})
}).then(r=>r.json()).then(d=>console.log('Cache:', Date.now()-t+'ms'))
"
```

### 测试 MCP 工具
```bash
cd backend
python -c "
import sys, os, json, time
sys.path.insert(0, '.')
os.environ.setdefault('OPENAI_API_KEY', 'test')
os.environ.setdefault('TAVILY_API_KEY', 'test')
from mcp_server import get_comparison
t0 = time.time()
result = get_comparison('小米15', 'iPhone 16')
print(f'MCP: {(time.time()-t0)*1000:.0f}ms | specs: {len(json.loads(result).get(\"specs\",[]))}')
"
```
