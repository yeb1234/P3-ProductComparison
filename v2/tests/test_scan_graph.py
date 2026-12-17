"""扫描全流程 LangGraph 单测：缓存命中短路 / miss 走全链 / 校验报错。"""
from types import SimpleNamespace

import pytest

import agent.graphs.scan_graph as scan_graph_mod
from agent.graphs.scan_graph import run_scan_graph
from agent.types import Source


def _settings():
    return SimpleNamespace(SEARCH_MAX_PRODUCTS=8, SCHEMA_VERSION="2.1",
                           WEIGHTS_VERSION="bench-v1.1", LLM_MODEL="qwen4-test")


def _key(kind, ids, scene, metric):
    return "|".join([kind, scene or "-", metric or "auto", *sorted(ids)])


@pytest.mark.asyncio
async def test_scan_graph_cache_hit_skips_pipeline():
    called = {"persist": 0}

    async def cache_lookup(key):
        return {"kind": "cpu", "products": [{"display_name": "A"}, {"display_name": "B"}],
                "verdict": "cached"}

    async def persist(result):
        called["persist"] += 1

    final = await run_scan_graph(
        ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 9 285K"],
        provider=None, llm=SimpleNamespace(available=False), settings=_settings(),
        make_cache_key=_key, cache_lookup=cache_lookup, persist=persist,
    )
    assert final["cached"]["verdict"] == "cached"
    assert "result" not in final
    assert called["persist"] == 0
    assert final["stage_ms"]["resolve"] >= 0
    assert final["stage_ms"]["cache"] >= 0


@pytest.mark.asyncio
async def test_scan_graph_miss_runs_fact_fill_scan_and_persist(monkeypatch):
    captured = {}

    async def fake_fact_fill(names, *, kind=None, existing=None, provider=None, scenes=None):
        captured["fact_fill_existing"] = existing
        return {
            "found": {"amd|ryzen-7-9800x3d": []},
            "sources": {"amd|ryzen-7-9800x3d": [
                Source(title="Geekbench", url="https://browser.geekbench.com/v6/cpu/1",
                       content="single-core score 3386 multi-core 19222"),
            ]},
            "coverage": {"amd|ryzen-7-9800x3d": 1.0},
            "missing_after": {}, "errors": {},
            "trace": {"search_calls": 2, "latency_ms": 10.0},
        }

    async def fake_run_scan(names, *, kind=None, scene=None, metric=None, existing=None,
                            refresh=False, provider=None, llm=None, settings=None,
                            max_products=8):
        captured["scan_existing"] = existing
        return {
            "kind": "cpu", "scene": "gb6", "products": [
                {"id": "amd|ryzen-7-9800x3d", "display_name": "AMD Ryzen 7 9800X3D"},
                {"id": "intel|core-ultra-9-285k", "display_name": "Intel Core Ultra 9 285K"},
            ],
            "scores": {}, "verdict": "ok", "conflicts": [], "notes": [], "warnings": [],
            "cross_platform": False,
            "trace": {"trace_id": "t1", "search_calls": 1, "latency_ms": 5.0},
            "facts": [], "evidence": [],
        }

    async def existing_loader(ids):
        return {"amd|ryzen-7-9800x3d": [], "intel|core-ultra-9-285k": []}

    async def persist(result):
        captured["persisted"] = result

    monkeypatch.setattr(scan_graph_mod, "run_fact_fill", fake_fact_fill)
    monkeypatch.setattr(scan_graph_mod, "run_scan", fake_run_scan)

    final = await run_scan_graph(
        ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 9 285K"],
        provider=object(), llm=SimpleNamespace(available=True), settings=_settings(),
        make_cache_key=_key, cache_lookup=lambda k: _none(), existing_loader=existing_loader,
        persist=persist,
    )
    result = final["result"]
    assert result["trace"]["graph"] == "scan_graph"
    assert result["trace"]["graph_nodes"] == ["resolve", "cache", "fact_fill", "scan", "persist"]
    assert result["trace"]["llm_model"] == "qwen4-test"
    assert result["trace"]["search_calls"] == 3  # scan 1 + fact_fill 2
    assert result["trace"]["fact_fill"]["search_calls"] == 2
    # fact_fill 的原文快照合并进 evidence
    assert len(result["evidence"]) == 1
    assert result["evidence"][0]["url"] == "https://browser.geekbench.com/v6/cpu/1"
    assert "content_hash" in result["evidence"][0]
    assert captured["persisted"] is result
    assert "persist" in final["stage_ms"]


async def _none():
    return None


@pytest.mark.asyncio
async def test_scan_graph_rejects_unknown_kind_and_single_product():
    with pytest.raises(ValueError):
        await run_scan_graph(
            ["某个没听说过的型号", "AMD Ryzen 7 9800X3D"],
            provider=None, llm=None, settings=_settings(), make_cache_key=_key,
        )
    with pytest.raises(ValueError):
        await run_scan_graph(
            ["AMD Ryzen 7 9800X3D"], provider=None, llm=None,
            settings=_settings(), make_cache_key=_key,
        )


@pytest.mark.asyncio
async def test_scan_graph_rejects_gpu_cross():
    with pytest.raises(ValueError):
        await run_scan_graph(
            ["RTX 5080", "AMD Ryzen 7 9800X3D"],
            provider=None, llm=None, settings=_settings(), make_cache_key=_key,
        )