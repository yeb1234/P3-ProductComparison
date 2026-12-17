"""DeepSeek 内置搜索 provider 与事实补足图的最小回归。"""
from __future__ import annotations

import pytest

from agent.graphs.fact_fill import _field_set, run_fact_fill
from agent.providers.deepseek_web import DeepSeekWebProvider, SearchOutcome
from agent.resolve import resolve
from agent.types import Fact, Source


def _search_response():
    return {
        "choices": [{
            "message": {
                "content": "",
                "server_tool_calls": [{
                    "calls": [{
                        "type": "deepseek_web_search", "kind": "search", "status": "completed",
                        "action": {"type": "search", "queries": ["RTX 5080 specs"]},
                        "sources": [
                            {"url": "https://www.nvidia.com/rtx-5080",
                             "title": "RTX 5080", "snippet": "CUDA cores 10752, 16GB GDDR7"},
                            {"url": "https://www.nvidia.com/rtx-5080",
                             "title": "RTX 5080 duplicate",
                             "snippet": "longer snippet: 16GB GDDR7, 10752 CUDA cores"},
                        ],
                    }]
                }],
            }
        }]
    }


@pytest.mark.asyncio
async def test_search_normalizes_server_tool_sources(monkeypatch):
    provider = DeepSeekWebProvider("test-key")
    payloads = []

    async def fake_post(payload):
        payloads.append(payload)
        return _search_response()

    monkeypatch.setattr(provider, "_post", fake_post)
    outcome = await provider.search_with_meta("RTX 5080 specs", max_results=5)
    assert outcome.searched is True
    assert outcome.queries == ["RTX 5080 specs"]
    assert len(outcome.sources) == 1
    assert outcome.sources[0].url == "https://www.nvidia.com/rtx-5080"
    assert outcome.sources[0].provider == "deepseek"
    assert "10752" in outcome.sources[0].content
    assert payloads[0]["tools"][0]["type"] == "deepseek_web_search"
    assert payloads[0]["model"] == "deepseek-flash"


@pytest.mark.asyncio
async def test_extract_facts_reads_json_and_keeps_search_metadata(monkeypatch):
    provider = DeepSeekWebProvider("test-key")
    response = _search_response()
    response["choices"][0]["message"]["content"] = (
        '{"facts":[{"field":"spec.vram_gb","value":"16GB",'
        '"source_url":"https://www.nvidia.com/rtx-5080","evidence":"16GB GDDR7"}]}'
    )

    async def fake_post(payload):
        return response

    monkeypatch.setattr(provider, "_post", fake_post)
    rows, outcome = await provider.extract_facts(
        "NVIDIA RTX 5080", ["spec.vram_gb"], kind="gpu"
    )
    assert rows[0]["field"] == "spec.vram_gb"
    assert rows[0]["value"] == "16GB"
    assert outcome.searched is True


def test_gpu_fields_do_not_include_cpu_or_antutu_fields():
    fields = _field_set(resolve("RTX 5080 Laptop"), ["time_spy"])
    assert "spec.vram_gb" in fields
    assert "spec.tdp_w" in fields
    assert "bench.3dmark.time_spy.overall" in fields
    assert "bench.gb6.single" not in fields
    assert "bench.antutu.v11" not in fields
    assert "spec.cores" not in fields


def test_cpu_fields_stay_on_gb6_and_spec():
    fields = _field_set(resolve("Intel Core Ultra 7 255H"))
    assert "bench.gb6.single" in fields
    assert "bench.3dmark.time_spy.overall" not in fields
    assert "spec.vram_gb" not in fields


class FakeProvider:
    def __init__(self):
        self.extract_calls = 0

    async def extract_facts(self, product_name, fields, **kwargs):
        self.extract_calls += 1
        return ([
            {"field": "bench.gb6.single", "value": 3417,
             "source_url": "https://browser.geekbench.com/v6/cpu/1", "evidence": "single 3417"},
            {"field": "bench.gb6.multi", "value": 18655,
             "source_url": "https://browser.geekbench.com/v6/cpu/1", "evidence": "multi 18655"},
            {"field": "spec.cores", "value": 8,
             "source_url": "https://www.amd.com/9800x3d", "evidence": "8 cores"},
            {"field": "bench.gb6.single", "value": 999999,
             "source_url": "https://example.com/bad", "evidence": "out of range"},
        ], SearchOutcome(
            sources=[
                Source("Geekbench", "https://browser.geekbench.com/v6/cpu/1",
                       "single 3417 multi 18655", provider="deepseek"),
                Source("AMD", "https://www.amd.com/9800x3d",
                       "8 cores 16 threads", provider="deepseek"),
            ],
            queries=["9800X3D Geekbench 6"],
            searched=True,
        ))

    async def search(self, query, *, max_results=5, domains=None):
        return []


@pytest.mark.asyncio
async def test_fact_fill_graph_only_fills_gaps_and_validates_ranges():
    existing = {
        "amd|ryzen-7-9800x3d": [
            Fact(product_id="amd|ryzen-7-9800x3d", field="bench.gb6.single",
                 value_num=3295, value_raw="3295", confidence=0.9),
        ]
    }
    provider = FakeProvider()
    result = await run_fact_fill(["AMD Ryzen 7 9800X3D"], existing=existing,
                                 provider=provider, scenes=["time_spy"])
    facts = {f.field: f.value_num for f in result["found"]["amd|ryzen-7-9800x3d"]}

    assert provider.extract_calls == 1
    assert facts["bench.gb6.single"] == 3295          # 已有值不被覆盖
    assert facts["bench.gb6.multi"] == 18655
    assert facts["spec.cores"] == 8
    assert result["coverage"]["amd|ryzen-7-9800x3d"] >= 0.5
    assert "bench.antutu.v11" not in result["missing_after"]["amd|ryzen-7-9800x3d"]
    assert result["trace"]["graph"] == "fact_fill"
