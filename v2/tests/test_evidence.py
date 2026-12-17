"""证据快照：同一页面只落一次，空内容不入库。"""
from agent.pipeline import collect_evidence
from agent.types import Source


def test_evidence_dedup_by_content():
    sources = {
        "a": [Source(title="t", url="https://x/1", content="same body")],
        "b": [Source(title="t", url="https://x/1", content="same body"),
              Source(title="t", url="https://x/2", content="other body")],
    }
    rows = collect_evidence(sources)
    assert len(rows) == 2
    assert [r["url"] for r in rows] == ["https://x/1", "https://x/2"]
    assert all(len(r["content_hash"]) == 64 for r in rows)


def test_evidence_skips_empty():
    rows = collect_evidence({"a": [Source(title="t", url="https://x/3", content="")]})
    assert rows == []
