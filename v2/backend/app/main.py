"""启动入口：建表 / 向量扩展、挂路由。"""
from __future__ import annotations

import email.utils
import hashlib
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from app.cache import cache
from app.config import settings
from app.db.session import init_db
from app.legacy_api import router as legacy_router
from app.routers.api import router
from app.routers.catalog import router as catalog_router

logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

WEB_DIR = Path(__file__).resolve().parents[1] / "web"
BENCH_ASSETS_DIR = WEB_DIR / "bench" / "assets"
BENCH_ASSET_FILES = ("bench.css", "bench-light.css", "bench.js")
_HTML_CACHE: dict[str, tuple[int, int, str, str, str, bytes]] = {}
_ASSET_CACHE: dict[str, tuple[int, int, str, str, bytes]] = {}
_ASSET_VERSION_CACHE: tuple[tuple, str] | None = None


def _bench_asset_version() -> str:
    """四页共享静态资源的内容版本：任一文件 mtime/size 变化即刷新 URL 与 HTML ETag。"""
    global _ASSET_VERSION_CACHE
    sig = []
    for name in BENCH_ASSET_FILES:
        try:
            stat = (BENCH_ASSETS_DIR / name).stat()
            sig.append((name, stat.st_mtime_ns, stat.st_size))
        except OSError:
            sig.append((name, 0, 0))
    sig_tuple = tuple(sig)
    if _ASSET_VERSION_CACHE is not None and _ASSET_VERSION_CACHE[0] == sig_tuple:
        return _ASSET_VERSION_CACHE[1]
    digest = hashlib.md5()
    for name, mtime_ns, size in sig_tuple:
        digest.update(f"{name}:{mtime_ns}:{size}|".encode("utf-8"))
    version = digest.hexdigest()[:10]
    _ASSET_VERSION_CACHE = (sig_tuple, version)
    return version


def _etag_matches(if_none_match: str | None, etag: str) -> bool:
    """解析 If-None-Match（支持逗号列表与弱 ETag W/"..."）。"""
    if not if_none_match:
        return False
    target = etag.strip().strip('"')
    for part in if_none_match.split(","):
        token = part.strip()
        if token == "*":
            return True
        if token.startswith("W/"):
            token = token[2:].strip()
        if token.strip('"') == target:
            return True
    return False


def _html_response(path: Path, request: Request) -> Response:
    """静态 HTML：进程内缓存字节 + ETag/Last-Modified + Cache-Control（支持 304）。

    工作台四页只保留页面结构，公共 CSS/JS 在 /bench/assets；
    `__P3_ASSET_V__` 在响应时替换为资源版本号，资源变更会自动刷新 HTML ETag 与引用 URL。
    """
    stat = path.stat()
    key = str(path)
    is_bench = path.parent == (WEB_DIR / "bench")
    asset_v = _bench_asset_version() if is_bench else ""
    cached = _HTML_CACHE.get(key)
    if (cached is None or cached[0] != stat.st_mtime_ns
            or cached[1] != stat.st_size or cached[2] != asset_v):
        data = path.read_bytes()
        if asset_v:
            data = data.replace(b"__P3_ASSET_V__", asset_v.encode("ascii"))
        etag_src = f"{stat.st_mtime_ns}-{stat.st_size}" + (f"-{asset_v}" if asset_v else "")
        etag = '"' + hashlib.md5(etag_src.encode("utf-8")).hexdigest() + '"'
        last_modified = email.utils.formatdate(stat.st_mtime, usegmt=True)
        cached = (stat.st_mtime_ns, stat.st_size, asset_v, etag, last_modified, data)
        _HTML_CACHE[key] = cached
    _, _, _, etag, last_modified, data = cached
    headers = {
        "ETag": etag,
        "Last-Modified": last_modified,
        "Cache-Control": "public, max-age=300",
    }
    if _etag_matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=headers)
    return Response(content=data, media_type="text/html; charset=utf-8", headers=headers)


def _asset_response(filename: str, request: Request) -> Response:
    """工作台公共 CSS/JS：带内容版本参数访问时长缓存（immutable），未命中条件请求走 304。"""
    if filename not in BENCH_ASSET_FILES:
        return Response(status_code=404)
    path = BENCH_ASSETS_DIR / filename
    try:
        stat = path.stat()
    except OSError:
        return Response(status_code=404)
    cached = _ASSET_CACHE.get(filename)
    if cached is None or cached[0] != stat.st_mtime_ns or cached[1] != stat.st_size:
        etag = '"' + hashlib.md5(
            f"{stat.st_mtime_ns}-{stat.st_size}".encode("utf-8")
        ).hexdigest() + '"'
        last_modified = email.utils.formatdate(stat.st_mtime, usegmt=True)
        cached = (stat.st_mtime_ns, stat.st_size, etag, last_modified, path.read_bytes())
        _ASSET_CACHE[filename] = cached
    _, _, etag, last_modified, data = cached
    headers = {
        "ETag": etag,
        "Last-Modified": last_modified,
        "Cache-Control": "public, max-age=31536000, immutable",
    }
    if _etag_matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=headers)
    media_type = ("text/css; charset=utf-8" if filename.endswith(".css")
                  else "application/javascript; charset=utf-8")
    return Response(content=data, media_type=media_type, headers=headers)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await cache.connect()
    yield
    await cache.close()


app = FastAPI(title=settings.APP_NAME, version="2.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:12303", "http://127.0.0.1:12303",
                   "http://localhost:12304", "http://127.0.0.1:12304",
                   "http://localhost:12414", "http://127.0.0.1:12414",
                   "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
# 工作台 HTML / 公共 CSS/JS / JSON 接口启用 gzip（HTML 21.8KB → 约 6.8KB）
app.add_middleware(GZipMiddleware, minimum_size=800)
# 旧首页 /api/chat 等兼容路由先注册；其余 /api 仍走 V2。
app.include_router(legacy_router, prefix="/api")
app.include_router(router, prefix="/api")
app.include_router(catalog_router, prefix="/api")

if (WEB_DIR / "classic" / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIR / "classic" / "assets"), name="assets")


@app.get("/", include_in_schema=False)
async def bench_home(request: Request):
    """根路径默认给新版工作台（深色 /bench）。"""
    return _html_response(WEB_DIR / "bench" / "index.html", request)


@app.get("/bench", include_in_schema=False)
async def bench_alias(request: Request):
    return _html_response(WEB_DIR / "bench" / "index.html", request)


@app.get("/bench/index.html", include_in_schema=False)
async def bench_index_html(request: Request):
    return _html_response(WEB_DIR / "bench" / "index.html", request)


@app.get("/bench/light", include_in_schema=False)
async def bench_light(request: Request):
    return _html_response(WEB_DIR / "bench" / "light.html", request)


@app.get("/bench/light.html", include_in_schema=False)
async def bench_light_html(request: Request):
    return _html_response(WEB_DIR / "bench" / "light.html", request)


@app.get("/bench/zh", include_in_schema=False)
async def bench_zh(request: Request):
    """纯中文界面（深色），与中英混合版共享同一套脚本与实时数据。"""
    return _html_response(WEB_DIR / "bench" / "zh.html", request)


@app.get("/bench/zh.html", include_in_schema=False)
async def bench_zh_html(request: Request):
    return _html_response(WEB_DIR / "bench" / "zh.html", request)


@app.get("/bench/zh-light", include_in_schema=False)
async def bench_zh_light(request: Request):
    """纯中文界面（浅色）。"""
    return _html_response(WEB_DIR / "bench" / "zh-light.html", request)


@app.get("/bench/zh-light.html", include_in_schema=False)
async def bench_zh_light_html(request: Request):
    return _html_response(WEB_DIR / "bench" / "zh-light.html", request)


@app.get("/bench/assets/{filename}", include_in_schema=False)
async def bench_asset(filename: str, request: Request):
    """四份工作台共享的 CSS/JS（带 ?v=版本号，长期缓存）。"""
    return _asset_response(filename, request)


@app.get("/old", include_in_schema=False)
@app.get("/old/", include_in_schema=False)
@app.get("/old/index.html", include_in_schema=False)
async def classic_old(request: Request):
    """老版经典 React 首页，挂在 /old。"""
    return _html_response(WEB_DIR / "classic" / "index.html", request)


@app.get("/classic", include_in_schema=False)
async def classic_alias():
    return RedirectResponse(url="/old")
