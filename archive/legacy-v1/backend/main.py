"""FastAPI 后端入口 - 产品对比服务"""

import json
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# 加载 .env（从项目根目录）
env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
load_dotenv(env_path)

# 修复代理导致的 SSL 问题
os.environ["NO_PROXY"] = "*"

from chat import compare_products, refine_single_field
from database import (
    get_product_by_name,
    list_products,
    search_products,
    get_comparison_history,
    get_product_benchmark,
    update_product_field,
)


# ========== 生命周期 ==========

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("=" * 50)
    print("  P3 产品对比服务启动")
    print("  http://localhost:8001")
    print("=" * 50)
    yield
    print("服务关闭")


app = FastAPI(title="P3 产品对比", version="2.0.0", lifespan=lifespan)

# CORS - 允许前端跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ========== 请求/响应模型 ==========

class FieldUpdateRequest(BaseModel):
    field: str
    value: str


class ChatRequest(BaseModel):
    message: str
    force_refresh: bool = False


class ChatResponse(BaseModel):
    product_names: list[str]
    result: dict | None = None
    success: bool
    error: str | None = None
    from_cache: bool = False
    cached_at: str | None = None


# ========== 接口 ==========

@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    """聊天接口 - 发送对比请求

    对比链路（Tavily + 同步 LLM）全程是阻塞 IO，这里刻意用普通 def，
    让 FastAPI 丢进线程池执行，不占用事件循环；否则一个对比请求会把
    整个进程的其他请求全部堵住。
    """
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="消息不能为空")

    result = compare_products(req.message, force_refresh=req.force_refresh)

    return ChatResponse(
        product_names=result["product_names"],
        result=result.get("result"),
        success=result["success"],
        error=result.get("error"),
        from_cache=result.get("from_cache", False),
        cached_at=result.get("cached_at"),
    )


@app.get("/api/products")
def api_list_products(brand: str = None, category: str = None):
    """列出所有产品"""
    return list_products(brand=brand, category=category)


@app.get("/api/products/search")
def api_search_products(q: str = ""):
    """搜索产品"""
    if not q.strip():
        return []
    return search_products(q)


@app.get("/api/products/{name}")
def api_get_product(name: str):
    """查询单个产品"""
    product = get_product_by_name(name)
    if not product:
        raise HTTPException(status_code=404, detail=f"未找到产品: {name}")
    return product


@app.put("/api/products/{name}/field")
def api_update_field(name: str, req: FieldUpdateRequest):
    """更新产品的单个字段（手动纠正）"""
    result = update_product_field(name, req.field, req.value)
    if not result:
        raise HTTPException(status_code=404, detail=f"未找到产品或字段无效: {name}.{req.field}")
    return result


@app.post("/api/products/{name}/refine")
def api_refine_field(name: str, req: FieldUpdateRequest):
    """LLM 重新搜索修正单个字段（同步 IO，走线程池）"""
    result = refine_single_field(name, req.field)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "修正失败"))
    return result


@app.get("/api/benchmark/{name}")
def api_get_benchmark(name: str):
    """查询产品跑分"""
    result = get_product_benchmark(name)
    if not result:
        raise HTTPException(status_code=404, detail=f"未找到产品: {name}")
    return result


@app.get("/api/comparisons")
def api_get_comparisons(limit: int = 20):
    """查询对比历史"""
    return get_comparison_history(limit=limit)


@app.get("/api/health")
async def health():
    """健康检查"""
    return {"status": "ok", "service": "P3 产品对比"}


# ========== 启动 ==========

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=True, timeout_keep_alive=300)
