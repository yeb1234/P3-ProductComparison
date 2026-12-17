"""P3 v2 配置：基准测试主线（Geekbench 6 / 3DMark）+ PostgreSQL/pgvector。"""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "P3 v2 · 数码产品跑分对比"
    ENV: str = "dev"

    # ---- 数据库（PostgreSQL + pgvector）----
    DATABASE_URL: str = "postgresql+asyncpg://p3:p3pass@localhost:12504/p3v2"

    # ---- 搜索（DeepSeek 模型内置 web_search；不再使用 Tavily）----
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    DEEPSEEK_SEARCH_MODEL: str = "deepseek-flash"
    DEEPSEEK_TIMEOUT: float = 90.0
    DEEPSEEK_MAX_RETRIES: int = 1
    SEARCH_MAX_CALLS_PER_PRODUCT: int = 3
    SEARCH_MAX_PRODUCTS: int = 8

    # ---- 提示词版本化（agent/prompts/registry.yaml）----
    PROMPT_VERSION: str = ""           # 空 = 用 registry 默认版本
    SCHEMA_VERSION: str = "2.1"
    WEIGHTS_VERSION: str = "bench-v1.1"

    # ---- LLM：默认走本机 Strata Qwen4（OpenAI 兼容）----
    LLM_ENABLED: bool = True
    LLM_BASE_URL: str = "http://host.docker.internal:47832/v1"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "qwen4-35b-a3b-compact"
    LLM_TIMEOUT: float = 180.0
    LLM_REASONING_EFFORT: str = "none"   # none = 关闭 Qwen4 思考，直接出 content

    # ---- 向量（产品画像 embedding，用于"和它差不多的"检索）----
    EMBED_ENABLED: bool = True
    EMBED_BASE_URL: str = "https://api.siliconflow.cn/v1"
    EMBED_API_KEY: str = ""
    EMBED_MODEL: str = "BAAI/bge-m3"
    EMBED_DIM: int = 1024
    EMBED_TIMEOUT: float = 10.0
    EMBED_BATCH_TIMEOUT: float = 15.0

    CACHE_TTL_SECONDS: int = 86400
    LOG_LEVEL: str = "info"

    # ---- Redis（P3 专用 12603：L2 缓存 / 聊天会话 / 最近运行记录）----
    REDIS_ENABLED: bool = True
    REDIS_URL: str = "redis://127.0.0.1:12603/0"
    RECENT_RUNS_MAX: int = 20
    CHAT_SESSION_TTL: int = 86400

    # ---- 严格信源（给下游电商只读抽取）：verified 判定阈值 ----
    VERIFIED_MAX_TIER: int = 2
    VERIFIED_MIN_CONFIDENCE: float = 0.7

    # ---- 数据质量治理：新鲜度窗口（天）与冲突/异常规则版本 ----
    QUALITY_VERSION: str = "quality-v1"
    FACT_BENCH_FRESH_DAYS: int = 120
    FACT_SPEC_FRESH_DAYS: int = 365
    FACT_BENCH_MAX_AGE_DAYS: int = 365
    FACT_SPEC_MAX_AGE_DAYS: int = 730


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
