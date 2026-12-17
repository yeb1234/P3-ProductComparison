#!/usr/bin/env python3
"""P3 v2 只读冒烟检查：不触发扫描/聊天，不产生付费搜索调用。

用法：
    python scripts/smoke_check.py
    python scripts/smoke_check.py --base http://127.0.0.1:12303 --strict-redis
    docker exec p3v2-backend python /app/scripts/smoke_check.py --base http://127.0.0.1:8000

检查项：
1. /api/health（status/redis/quality）
2. /api/domains、/api/recent、/api/catalog/products（读接口可用）
3. 四页工作台（/、/bench/light、/bench/zh、/bench/zh-light）200 且资源引用已版本化
4. /bench/assets 下 CSS/JS 可访问且带长缓存头
5. /old 经典首页 200，/classic 307 跳转 /old
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser


@dataclass
class Result:
    name: str
    ok: bool
    detail: str


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


def _get(url: str, timeout: float = 8.0, follow: bool = True) -> tuple[int, dict, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": "p3-smoke/1.0"})
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, {k.lower(): v for k, v in exc.headers.items()}, exc.read()


class _AssetCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.assets: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in ("link", "script"):
            return
        data = dict(attrs)
        url = data.get("href") if tag == "link" else data.get("src")
        if url and url.startswith("/bench/assets/"):
            self.assets.append(url)


def _check_assets_in_html(base: str, path: str) -> Result:
    code, _, body = _get(base + path)
    if code != 200:
        return Result(f"GET {path}", False, f"HTTP {code}")
    text = body.decode("utf-8", "replace")
    if "__P3_ASSET_V__" in text:
        return Result(f"GET {path}", False, "HTML 仍含未替换的 __P3_ASSET_V__")
    parser = _AssetCollector()
    parser.feed(text)
    if len(parser.assets) != 2:
        return Result(f"GET {path}", False, f"期望 2 个共享资源引用，实际 {parser.assets}")
    for url in parser.assets:
        if "?v=" not in url or len(url.rsplit("?v=", 1)[1]) < 6:
            return Result(f"GET {path}", False, f"资源缺少版本参数: {url}")
    return Result(f"GET {path}", True, f"HTML 200，资源 {', '.join(parser.assets)}")


def _check_asset(base: str, html_path: str) -> list[Result]:
    code, _, body = _get(base + html_path)
    if code != 200:
        return []
    parser = _AssetCollector()
    parser.feed(body.decode("utf-8", "replace"))
    out: list[Result] = []
    for url in dict.fromkeys(parser.assets):
        acode, headers, abody = _get(base + url)
        cc = headers.get("cache-control", "")
        ok = acode == 200 and len(abody) > 0 and "immutable" in cc and "etag" in headers
        out.append(Result(f"GET {url}", ok, f"HTTP {acode}, {len(abody)}B, Cache-Control={cc}"))
    return out


def run(base: str, strict_redis: bool = False) -> list[Result]:
    base = base.rstrip("/")
    results: list[Result] = []

    # 1) 健康检查
    try:
        code, _, body = _get(base + "/api/health")
        if code != 200:
            results.append(Result("GET /api/health", False, f"HTTP {code}"))
        else:
            data = json.loads(body)
            ok = data.get("status") == "ok"
            detail = (f"status={data.get('status')} redis={data.get('redis')} "
                      f"quality={data.get('quality', {}).get('version')}")
            if data.get("redis") != "ok":
                if strict_redis:
                    ok = False
                    detail += "（--strict-redis 要求 redis=ok）"
                else:
                    detail += "（Redis 不可用会降级，未按失败处理）"
            results.append(Result("GET /api/health", ok, detail))
    except Exception as exc:  # noqa: BLE001
        results.append(Result("GET /api/health", False, f"{type(exc).__name__}: {exc}"))

    # 2) 只读 API
    for path, extractor in (
        ("/api/domains", lambda d: f"profiles={','.join(sorted(d))}"),
        ("/api/recent?limit=5", lambda d: f"items={len(d.get('items') or [])}"),
        ("/api/catalog/products?limit=5", lambda d: f"products={len(d.get('products') or [])}"),
    ):
        try:
            code, _, body = _get(base + path)
            if code != 200:
                results.append(Result(f"GET {path}", False, f"HTTP {code}"))
                continue
            data = json.loads(body)
            results.append(Result(f"GET {path}", True, f"HTTP 200, {extractor(data)}"))
        except Exception as exc:  # noqa: BLE001
            results.append(Result(f"GET {path}", False, f"{type(exc).__name__}: {exc}"))

    # 3) 四页工作台
    for path in ("/", "/bench/light", "/bench/zh", "/bench/zh-light"):
        try:
            results.append(_check_assets_in_html(base, path))
        except Exception as exc:  # noqa: BLE001
            results.append(Result(f"GET {path}", False, f"{type(exc).__name__}: {exc}"))

    # 4) 共享资源（从首页提取）
    try:
        results.extend(_check_asset(base, "/"))
    except Exception as exc:  # noqa: BLE001
        results.append(Result("GET /bench/assets/*", False, f"{type(exc).__name__}: {exc}"))

    # 5) 经典版与旧书签跳转
    try:
        code, _, body = _get(base + "/old")
        ok = code == 200 and b"<script" in body
        results.append(Result("GET /old", ok, f"HTTP {code}, {len(body)}B"))
    except Exception as exc:  # noqa: BLE001
        results.append(Result("GET /old", False, f"{type(exc).__name__}: {exc}"))
    try:
        code, headers, _ = _get(base + "/classic", follow=False)
        loc = headers.get("location", "")
        results.append(Result("GET /classic", code == 307 and loc == "/old",
                              f"HTTP {code}, Location={loc}"))
    except Exception as exc:  # noqa: BLE001
        results.append(Result("GET /classic", False, f"{type(exc).__name__}: {exc}"))

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="P3 v2 只读冒烟检查")
    parser.add_argument("--base", default="http://127.0.0.1:12303", help="服务地址")
    parser.add_argument("--strict-redis", action="store_true", help="Redis 非 ok 时判定失败")
    args = parser.parse_args()
    results = run(args.base, args.strict_redis)
    for item in results:
        mark = "PASS" if item.ok else "FAIL"
        print(f"[{mark}] {item.name} — {item.detail}")
    failed = [r for r in results if not r.ok]
    print(f"\n合计 {len(results)} 项，通过 {len(results) - len(failed)}，失败 {len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())