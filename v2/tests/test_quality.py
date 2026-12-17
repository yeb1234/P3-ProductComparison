"""数据质量治理单测：新鲜度、置信度校准、冲突、常理异常与 Catalog 只读审计。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from agent.domains import profile_for_kind
from agent.fuse import fuse
from agent.pipeline import run_scan
from agent.quality import (audit_stored_facts, freshness_info, merge_refreshed,
                           review_product, sanity_flags)
from agent.types import Fact

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)


def test_freshness_windows_for_bench_and_spec():
    fresh = freshness_info(NOW - timedelta(days=30), "bench.gb6.single", now=NOW)
    aging = freshness_info(NOW - timedelta(days=200), "bench.gb6.single", now=NOW)
    stale = freshness_info(NOW - timedelta(days=400), "bench.gb6.single", now=NOW)
    spec_aging = freshness_info(NOW - timedelta(days=400), "spec.cores", now=NOW)
    spec_stale = freshness_info(NOW - timedelta(days=800), "spec.cores", now=NOW)
    unknown = freshness_info(None, "spec.cores", now=NOW)

    assert fresh["status"] == "fresh" and fresh["score"] == 1.0
    assert aging["status"] == "aging" and 0.8 <= aging["score"] < 1.0
    assert stale["status"] == "stale" and stale["score"] < 0.7
    assert spec_aging["status"] == "aging"
    assert spec_stale["status"] == "stale"
    assert unknown["status"] == "unknown" and unknown["age_days"] is None


def test_sanity_flags_detect_impossible_relations_and_ranges():
    profile = profile_for_kind("cpu")
    issues = sanity_flags("cpu", {
        "spec.cores": 8, "spec.threads": 4,
        "bench.gb6.single": 3200, "bench.gb6.multi": 3300,
    }, profile)
    codes = {i["code"] for i in issues}
    assert "THREADS_LT_CORES" in codes
    assert "GB6_MULTI_LE_SINGLE" in codes

    # multi 低于 800 会触发 OUT_OF_RANGE
    issues2 = sanity_flags("cpu", {"bench.gb6.multi": 500}, profile)
    assert any(i["code"] == "OUT_OF_RANGE" for i in issues2)

    # 正常 9800X3D / 285K 参数不应误报
    good = sanity_flags("cpu", {
        "spec.cores": 8, "spec.threads": 16,
        "bench.gb6.single": 3386, "bench.gb6.multi": 19222,
        "spec.node_nm": 4, "spec.tdp_w": 120,
    }, profile)
    assert good == []


def test_review_product_penalizes_conflict_and_anomaly_and_blocks_verified():
    now = NOW
    conflict_facts = [
        Fact(product_id="p", field="spec.tdp_w", value_num=120, value_raw="120",
             tier=1, confidence=0.95, source_url="https://www.amd.com/x",
             evidence_span="TDP 120W", retrieved_at=now),
        Fact(product_id="p", field="spec.tdp_w", value_num=65, value_raw="65",
             tier=3, confidence=0.7, source_url="https://example.com/x",
             evidence_span="TDP 65W", retrieved_at=now),
    ]
    values, chosen, conflicts = fuse(conflict_facts)
    assert conflicts and conflicts[0].severity == "high"
    assert conflicts[0].spread_pct > 0.4

    # 同产品再放一个线程数不可能的关系
    chosen["spec.cores"] = Fact(
        product_id="p", field="spec.cores", value_num=8, value_raw="8",
        tier=1, confidence=0.95, source_url="https://www.amd.com/x",
        evidence_span="8 cores", method="rule", retrieved_at=now)
    chosen["spec.threads"] = Fact(
        product_id="p", field="spec.threads", value_num=4, value_raw="4",
        tier=1, confidence=0.95, source_url="https://www.amd.com/x",
        evidence_span="4 threads", method="rule", retrieved_at=now)

    report = review_product("p", "cpu", chosen, conflicts,
                            profile=profile_for_kind("cpu"), now=now)
    tdp_q = report["fields"]["spec.tdp_w"]
    assert tdp_q["conflict"] == "high"
    assert tdp_q["confidence"] < 0.95
    assert report["fields"]["spec.threads"]["flags"] == ["THREADS_LT_CORES"]
    assert report["fields"]["spec.threads"]["verified"] is False
    assert any(a["code"] == "THREADS_LT_CORES" for a in report["anomalies"])


def test_review_product_stale_fact_not_verified():
    old = NOW - timedelta(days=500)
    chosen = {
        "bench.gb6.single": Fact(
            product_id="p", field="bench.gb6.single", value_num=3386, value_raw="3386",
            tier=1, confidence=0.95, source_url="https://browser.geekbench.com/x",
            evidence_span="single 3386", retrieved_at=old),
    }
    report = review_product("p", "cpu", chosen, [], profile=profile_for_kind("cpu"), now=NOW)
    q = report["fields"]["bench.gb6.single"]
    assert q["freshness"] == "stale"
    assert q["verified"] is False
    assert q["confidence"] < 0.95


def test_merge_refreshed_rejects_divergence_and_allows_stale_replacement():
    old = Fact(product_id="p", field="bench.gb6.single", value_num=3386, value_raw="3386",
               tier=1, confidence=0.95, retrieved_at=NOW - timedelta(days=10))
    fresh_bad = Fact(product_id="p", field="bench.gb6.single", value_num=1200, value_raw="1200",
                     tier=1, confidence=0.95, retrieved_at=NOW)
    kept, anomalies = merge_refreshed([old], [fresh_bad], now=NOW)
    assert [f.value_num for f in kept] == [3386]
    assert anomalies and anomalies[0]["code"] == "HISTORICAL_DIVERGENCE"

    old_stale = Fact(product_id="p", field="bench.gb6.single", value_num=3386, value_raw="3386",
                     tier=1, confidence=0.95, retrieved_at=NOW - timedelta(days=500))
    kept2, anomalies2 = merge_refreshed([old_stale], [fresh_bad], now=NOW)
    assert [f.value_num for f in kept2] == [1200]
    assert anomalies2 == []


def _row(field, value, *, chosen=True, tier=1, confidence=0.95, method="rule",
         retrieved_at=None, url="https://browser.geekbench.com/x", span="span"):
    return SimpleNamespace(
        field=field, value_num=value, source_tier=tier, confidence=confidence,
        source_url=url, evidence_span=span, method=method, is_chosen=chosen,
        retrieved_at=retrieved_at if retrieved_at is not None else NOW,
    )


def test_audit_stored_facts_blocks_stale_and_flagged_and_detects_conflict():
    rows = [
        _row("bench.gb6.single", 3386),
        _row("bench.gb6.multi", 19222, retrieved_at=NOW - timedelta(days=500)),  # stale
        _row("spec.cores", 8),
        _row("spec.threads", 4),  # 不符合常理
        # 同字段候选冲突：9800X3D 单核 6000 社区源（相对差 >35%）
        _row("bench.gb6.single", 6000, chosen=False, tier=4, confidence=0.55,
             url="https://forum.example.com/x"),
    ]
    audit = audit_stored_facts("p", "cpu", rows, profile=profile_for_kind("cpu"), now=NOW)
    fields = audit["fields"]
    assert fields["bench.gb6.single"]["verified"] is True
    assert fields["bench.gb6.single"]["conflict"]["severity"] == "high"
    assert fields["bench.gb6.multi"]["freshness"] == "stale"
    assert fields["bench.gb6.multi"]["verified"] is False
    assert "THREADS_LT_CORES" in fields["spec.threads"]["flags"]
    assert fields["spec.threads"]["verified"] is False
    assert audit["stale_facts"] == 1
    assert audit["conflict_facts"] == 1
    assert "bench.gb6.multi" not in audit["verified_fields"]
    assert "spec.threads" not in audit["verified_fields"]


def test_audit_high_conflict_with_credible_source_blocks_verified():
    rows = [
        _row("bench.gb6.single", 3386, tier=1, confidence=0.95),
        _row("bench.gb6.single", 5600, chosen=False, tier=2, confidence=0.85,
             url="https://www.notebookcheck.net/x"),
    ]
    audit = audit_stored_facts("p", "cpu", rows, profile=profile_for_kind("cpu"), now=NOW)
    q = audit["fields"]["bench.gb6.single"]
    assert q["conflict"]["severity"] == "high"
    assert "CONFLICT_HIGH" in q["flags"]
    assert q["verified"] is False


def test_audit_dedupes_chosen_candidates_same_value():
    rows = [
        _row("bench.gb6.single", 3386, tier=2, confidence=0.85),
        _row("bench.gb6.single", 3386, tier=1, confidence=0.95),
    ]
    audit = audit_stored_facts("p", "cpu", rows, profile=profile_for_kind("cpu"), now=NOW)
    assert audit["freshness"]["fresh"] == 1
    assert audit["verified_fields"] == ["bench.gb6.single"]


@pytest.mark.asyncio
async def test_run_scan_quality_report_flags_anomaly_even_when_search_skipped(monkeypatch):
    now = datetime.now(timezone.utc)
    existing = {
        "amd|ryzen-7-9800x3d": [
            Fact(product_id="amd|ryzen-7-9800x3d", field="bench.gb6.single", value_num=3386,
                 value_raw="3386", tier=1, confidence=0.95,
                 source_url="https://browser.geekbench.com/x", evidence_span="single 3386",
                 retrieved_at=now),
            Fact(product_id="amd|ryzen-7-9800x3d", field="bench.gb6.multi", value_num=19222,
                 value_raw="19222", tier=1, confidence=0.95,
                 source_url="https://browser.geekbench.com/x", evidence_span="multi 19222",
                 retrieved_at=now),
            Fact(product_id="amd|ryzen-7-9800x3d", field="spec.cores", value_num=8,
                 value_raw="8", tier=1, confidence=0.95,
                 source_url="https://www.amd.com/x", evidence_span="8 cores", retrieved_at=now),
            Fact(product_id="amd|ryzen-7-9800x3d", field="spec.threads", value_num=4,
                 value_raw="4", tier=1, confidence=0.95,
                 source_url="https://www.amd.com/x", evidence_span="4 threads", retrieved_at=now),
        ],
        "intel|core-ultra-9-285k": [
            Fact(product_id="intel|core-ultra-9-285k", field="bench.gb6.single", value_num=3125,
                 value_raw="3125", tier=1, confidence=0.95,
                 source_url="https://browser.geekbench.com/y", evidence_span="single 3125",
                 retrieved_at=now),
            Fact(product_id="intel|core-ultra-9-285k", field="bench.gb6.multi", value_num=24500,
                 value_raw="24500", tier=1, confidence=0.95,
                 source_url="https://browser.geekbench.com/y", evidence_span="multi 24500",
                 retrieved_at=now),
        ],
    }
    settings = SimpleNamespace(
        SEARCH_MAX_CALLS_PER_PRODUCT=3, PROMPT_VERSION="", SCHEMA_VERSION="2.1",
        WEIGHTS_VERSION="bench-v1.1", VERIFIED_MIN_CONFIDENCE=0.7, VERIFIED_MAX_TIER=2,
        FACT_BENCH_FRESH_DAYS=120, FACT_SPEC_FRESH_DAYS=365,
        FACT_BENCH_MAX_AGE_DAYS=365, FACT_SPEC_MAX_AGE_DAYS=730,
        LLM_MODEL="qwen4-test",
    )
    result = await run_scan(
        ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 9 285K"],
        existing=existing, provider=SimpleNamespace(), llm=None, settings=settings,
    )
    quality = result["quality"]
    assert quality["version"] == "quality-v1"
    assert quality["summary"]["anomalies"] >= 1
    assert quality["summary"]["verified_facts"] < quality["summary"]["chosen_facts"]
    anomaly_codes = {a["code"] for a in quality["anomalies"]}
    assert "THREADS_LT_CORES" in anomaly_codes
    assert any("常理/异常" in w or "异常标记" in w for w in result["warnings"])
    fact = result["products"][0]["facts"]["spec.threads"]
    assert fact["verified"] is False
    assert "THREADS_LT_CORES" in fact["flags"]
    assert fact["confidence"] < fact["source_confidence"]
    assert result["trace"]["quality_version"] == "quality-v1"