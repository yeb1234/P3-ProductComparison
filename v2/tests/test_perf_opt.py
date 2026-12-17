"""性能优化相关的纯函数回归：ETag 304 匹配、扫描目标解析、embedding 快照、静态资源缓存。"""
from __future__ import annotations

import pytest
from starlette.requests import Request

from agent.graphs.scan_graph import resolve_scan_targets
from app import main as app_main
from app.main import _asset_response, _bench_asset_version, _etag_matches, _html_response
from app.services.scan_service import _embed_snapshot


def _req(headers: dict[str, str] | None = None) -> Request:
    scope = {
        "type": "http", "method": "GET", "path": "/", "query_string": b"",
        "headers": [(k.lower().encode("latin-1"), v.encode("latin-1"))
                    for k, v in (headers or {}).items()],
    }
    return Request(scope)


def test_etag_matches_handles_weak_and_list():
    assert _etag_matches('"abc"', '"abc"') is True
    assert _etag_matches('W/"abc"', '"abc"') is True
    assert _etag_matches('"other", W/"abc"', '"abc"') is True
    assert _etag_matches("*", '"abc"') is True
    assert _etag_matches('"other"', '"abc"') is False
    assert _etag_matches(None, '"abc"') is False


def test_resolve_scan_targets_shared_validation():
    products, ids, kind = resolve_scan_targets(
        ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 9 285K"], "cpu", max_products=8,
    )
    assert kind == "cpu"
    assert ids == ["amd|ryzen-7-9800x3d", "intel|core-ultra-9-285k"]
    assert [p.display_name for p in products] == ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 9 285K"]

    with pytest.raises(ValueError, match="至少两个产品"):
        resolve_scan_targets(["AMD Ryzen 7 9800X3D"], "cpu")
    with pytest.raises(ValueError, match="一次最多对比"):
        resolve_scan_targets(["Ryzen 7 9800X3D", "Core Ultra 9 285K", "Core i7 14700K"], "cpu",
                             max_products=2)
    with pytest.raises(ValueError, match="不能跨品类"):
        resolve_scan_targets(["RTX 5080", "AMD Ryzen 7 9800X3D"], None)


def test_embed_snapshot_contains_only_needed_fields():
    result = {
        "products": [
            {"id": "amd|ryzen-7-9800x3d", "display_name": "Ryzen 7 9800X3D", "kind": "cpu",
             "facts": {"bench.gb6.single": {"value": 3417, "unit": "分"}},
             "coverage": 1.0},
        ],
    }
    assert _embed_snapshot(result) == [{
        "id": "amd|ryzen-7-9800x3d", "display_name": "Ryzen 7 9800X3D", "kind": "cpu",
        "facts": {"bench.gb6.single": 3417},
    }]


def test_bench_assets_response_long_cache_and_whitelist():
    version = _bench_asset_version()
    assert len(version) == 10 and version == _bench_asset_version()
    for name in app_main.BENCH_ASSET_FILES:
        resp = _asset_response(name, _req())
        assert resp.status_code == 200
        assert "immutable" in resp.headers["cache-control"]
        assert resp.headers["etag"]
        cached = _asset_response(name, _req({"if-none-match": resp.headers["etag"]}))
        assert cached.status_code == 304 and cached.body == b""
    assert _asset_response("../zh-light.html", _req()).status_code == 404
    assert _asset_response("missing.js", _req()).status_code == 404


def test_bench_html_injects_asset_version_and_etag():
    version = _bench_asset_version()
    path = app_main.WEB_DIR / "bench" / "zh-light.html"
    resp = _html_response(path, _req())
    body = resp.body.decode("utf-8")
    assert resp.status_code == 200
    assert f"/bench/assets/bench-light.css?v={version}" in body
    assert f"/bench/assets/bench.js?v={version}" in body
    assert "__P3_ASSET_V__" not in body
    conditional = _html_response(path, _req({"if-none-match": resp.headers["etag"]}))
    assert conditional.status_code == 304 and conditional.body == b""