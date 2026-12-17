"""聊天 LangGraph 单测：帮助 / 错误友好 / 对比回复 / 来源追问 / 会话上下文。"""
import pytest

from agent.graphs.chat_graph import run_chat_graph


def _payload():
    return {
        "kind": "cpu", "scene": "gb6", "warnings": [],
        "products": [
            {"id": "amd|ryzen-7-9800x3d", "display_name": "AMD Ryzen 7 9800X3D",
             "facts": {"bench.gb6.single": {"value": 3386, "unit": "分",
                                            "source_url": "https://www.geekbench.com/x",
                                            "tier": 1, "confidence": 0.95, "span": "single 3386"},
                       "bench.gb6.multi": {"value": 19222, "unit": "分",
                                           "source_url": "https://www.geekbench.com/x",
                                           "tier": 1, "confidence": 0.95, "span": "multi 19222"}}},
            {"id": "intel|core-ultra-9-285k", "display_name": "Intel Core Ultra 9 285K",
             "facts": {}},
        ],
        "scores": {"dimensions": [{"dimension": "性能", "values": {
            "amd|ryzen-7-9800x3d": 60, "intel|core-ultra-9-285k": 61}}]},
        "verdict": "按 Geekbench 6 单核/多核加权。",
        "trace": {"cache_hit": True},
    }


@pytest.mark.asyncio
async def test_help_message():
    out = await run_chat_graph(
        "帮助", llm=None,
        compare_fn=lambda *a, **k: None, single_fn=lambda *a, **k: None,
    )
    assert out["success"] is True
    assert "可以直接这样说" in out["reply"]
    assert out["mode"] == "help"
    assert "respond" in out["graph"]["nodes"]


@pytest.mark.asyncio
async def test_unknown_message_is_friendly_not_traceback():
    out = await run_chat_graph(
        "帮我看看", llm=None,
        compare_fn=lambda *a, **k: None, single_fn=lambda *a, **k: None,
    )
    assert out["success"] is False
    assert "没查成" in out["reply"]
    assert "Traceback" not in out["reply"]


@pytest.mark.asyncio
async def test_compare_error_friendly():
    async def boom(*a, **k):
        raise ValueError("显卡只能与显卡比")

    out = await run_chat_graph(
        "RTX 5080 和 RTX 5070 Ti 对比", llm=None,
        compare_fn=boom, single_fn=boom,
    )
    assert out["success"] is False
    assert "显卡只能与显卡比" in out["reply"]


@pytest.mark.asyncio
async def test_compare_reply_and_context_saved():
    saved = {}

    async def compare_fn(names, kind=None, scene=None, metric=None, refresh=False):
        assert names == ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 9 285K"]
        return _payload()

    async def save_state(sid, state):
        saved[sid] = state

    out = await run_chat_graph(
        "对比 AMD Ryzen 7 9800X3D 和 Intel Core Ultra 9 285K", llm=None,
        session_id="s1", compare_fn=compare_fn, single_fn=compare_fn,
        save_state=save_state,
    )
    assert out["success"] is True
    assert "Geekbench 6" in out["reply"]
    assert len(out["followups"]) >= 1
    assert saved["s1"]["products"] == ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 9 285K"]
    assert saved["s1"]["evidence"][0]["url"] == "https://www.geekbench.com/x"


@pytest.mark.asyncio
async def test_followup_evidence_uses_session_context():
    context = {
        "products": ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 9 285K"],
        "kind": "cpu",
        "evidence": [{"product": "AMD Ryzen 7 9800X3D", "label": "GB6 单核", "value": 3386,
                      "unit": "分", "url": "https://www.geekbench.com/x", "tier": 1}],
    }

    async def load_state(sid):
        return context

    async def compare_fn(*a, **k):
        raise AssertionError("来源追问不应该重新跑扫描")

    out = await run_chat_graph(
        "来源是哪？", llm=None, session_id="s1",
        compare_fn=compare_fn, single_fn=compare_fn, load_state=load_state,
    )
    assert out["success"] is True
    assert out["mode"] == "evidence"
    assert "https://www.geekbench.com/x" in out["reply"]


@pytest.mark.asyncio
async def test_followup_metric_reuses_products():
    called = {}

    async def compare_fn(names, kind=None, scene=None, metric=None, refresh=False):
        called.update({"names": names, "scene": scene})
        return _payload()

    context = {"products": ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 9 285K"],
               "kind": "cpu", "scene": "gb6", "metric": None, "evidence": []}

    async def load_state(sid):
        return context

    out = await run_chat_graph(
        "单核差多少？", llm=None, session_id="s1",
        compare_fn=compare_fn, single_fn=compare_fn, load_state=load_state,
    )
    assert out["success"] is True
    assert called["names"] == context["products"]
    assert "GB6 单核" in out["reply"]

class _FakeLLM:
    """假的本地模型：解析 system prompt 决定返回意图 JSON 还是记忆 JSON。"""

    def __init__(self, memory=None, parse=None):
        self.available = True
        self.memory = memory if memory is not None else {"can_answer": False, "missing": ["记不准"]}
        self.parse = parse
        self.calls = []

    async def chat_json(self, system, user):
        if "意图解析器" in system:
            self.calls.append("parse")
            return self.parse
        if "模型自有知识优先" in system:
            self.calls.append("memory")
            return self.memory
        self.calls.append("other")
        return None


def _never(*a, **k):
    raise AssertionError("不应该调用该回调")


@pytest.mark.asyncio
async def test_memory_first_answers_without_compare_or_web():
    calls = {"web": 0}

    async def web_fn(q):
        calls["web"] += 1
        return {"answer": "不该联网", "sources": []}

    llm = _FakeLLM({"can_answer": True, "answer": "9800X3D 是游戏向 CPU，285K 多核更强。", "confidence": "medium"})
    out = await run_chat_graph(
        "对比 AMD Ryzen 7 9800X3D 和 Intel Core Ultra 9 285K", llm=llm,
        compare_fn=_never, single_fn=_never, web_answer_fn=web_fn,
    )
    assert out["success"] is True
    assert out["path"] == "memory"
    assert out["mode"] == "memory"
    assert "模型自有知识" in out["reply"]
    assert "9800X3D 是游戏向 CPU" in out["reply"]
    assert "memory" in out["graph"]["nodes"]
    assert "compare" not in out["graph"]["nodes"]
    assert calls["web"] == 0


@pytest.mark.asyncio
async def test_memory_fail_falls_back_to_scan():
    called = {}

    async def compare_fn(names, kind=None, scene=None, metric=None, refresh=False):
        called.update({"names": names, "refresh": refresh})
        return _payload()

    llm = _FakeLLM({"can_answer": False, "missing": ["精确跑分"]})
    out = await run_chat_graph(
        "对比 AMD Ryzen 7 9800X3D 和 Intel Core Ultra 9 285K", llm=llm,
        compare_fn=compare_fn, single_fn=_never,
    )
    assert out["success"] is True
    assert out["path"] == "web_fallback"
    assert called["names"] == ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 9 285K"]
    assert called["refresh"] is False
    assert out["graph"]["nodes"][:3] == ["understand", "memory", "compare"]
    assert "Geekbench 6" in out["reply"]


@pytest.mark.asyncio
async def test_strict_search_skips_memory_and_forces_refresh():
    called = {}

    async def compare_fn(names, kind=None, scene=None, metric=None, refresh=False):
        called.update({"names": names, "refresh": refresh})
        return _payload()

    llm = _FakeLLM({"can_answer": True, "answer": "不应该走记忆", "confidence": "high"})
    out = await run_chat_graph(
        "严格搜索 对比 AMD Ryzen 7 9800X3D 和 Intel Core Ultra 9 285K", llm=llm,
        compare_fn=compare_fn, single_fn=_never,
    )
    assert out["success"] is True
    assert out["path"] == "strict_web"
    assert out["strict_search"] is True
    assert called["refresh"] is True
    assert "memory" not in llm.calls
    assert out["graph"]["nodes"] == ["understand", "compare", "respond"]


@pytest.mark.asyncio
async def test_network_off_blocks_compare_after_memory_fail():
    calls = {"web": 0}

    async def web_fn(q):
        calls["web"] += 1
        return {"answer": "不该联网", "sources": []}

    llm = _FakeLLM({"can_answer": False, "missing": ["需要联网"]})
    out = await run_chat_graph(
        "对比 AMD Ryzen 7 9800X3D 和 Intel Core Ultra 9 285K", llm=llm,
        compare_fn=_never, single_fn=_never, web_answer_fn=web_fn, network_mcp=False,
    )
    assert out["success"] is False
    assert out["error"] == "web_disabled"
    assert out["path"] == "web_disabled"
    assert "联网 MCP 已关闭" in out["reply"]
    assert "memory" in llm.calls
    assert calls["web"] == 0


@pytest.mark.asyncio
async def test_network_off_allows_memory_answer():
    llm = _FakeLLM({"can_answer": True, "answer": "凭记忆回答。", "confidence": "high"})
    out = await run_chat_graph(
        "对比 AMD Ryzen 7 9800X3D 和 Intel Core Ultra 9 285K", llm=llm,
        compare_fn=_never, single_fn=_never, network_mcp=False,
    )
    assert out["success"] is True
    assert out["path"] == "memory"
    assert "凭记忆回答" in out["reply"]


@pytest.mark.asyncio
async def test_strict_search_network_off_blocks_without_memory():
    llm = _FakeLLM({"can_answer": True, "answer": "不应该走记忆", "confidence": "high"})
    out = await run_chat_graph(
        "严格搜索 对比 AMD Ryzen 7 9800X3D 和 Intel Core Ultra 9 285K", llm=llm,
        compare_fn=_never, single_fn=_never, network_mcp=False,
    )
    assert out["success"] is False
    assert out["error"] == "web_disabled"
    assert "memory" not in llm.calls
    assert out["graph"]["nodes"] == ["understand", "respond"]


@pytest.mark.asyncio
async def test_general_question_memory_fail_falls_back_to_web_answer():
    seen = {}

    async def web_fn(q):
        seen["query"] = q
        return {"answer": "联网检索结果：这是通用解释。",
                "sources": [{"title": "TechPowerUp", "url": "https://www.techpowerup.com/x"}]}

    llm = _FakeLLM(memory={"can_answer": False, "missing": ["比较新的行情"]}, parse=None)
    out = await run_chat_graph(
        "深度学习框架哪个好？", llm=llm,
        compare_fn=_never, single_fn=_never, web_answer_fn=web_fn,
    )
    assert out["success"] is True
    assert out["path"] == "web_fallback"
    assert out["mode"] == "web"
    assert "联网检索结果" in out["reply"]
    assert "https://www.techpowerup.com/x" in out["reply"]
    assert "web_search" in out["graph"]["nodes"]
    assert seen["query"] == "深度学习框架哪个好？"


@pytest.mark.asyncio
async def test_strict_general_question_goes_direct_web_without_memory():
    async def web_fn(q):
        return {"answer": "直接联网结果", "sources": [{"title": "Source", "url": "https://example.com/a"}]}

    llm = _FakeLLM({"can_answer": True, "answer": "不应该走记忆", "confidence": "high"}, parse=None)
    out = await run_chat_graph(
        "严格搜索 深度学习框架哪个好？", llm=llm,
        compare_fn=_never, single_fn=_never, web_answer_fn=web_fn,
    )
    assert out["success"] is True
    assert out["path"] == "web_direct"
    assert out["mode"] == "web"
    assert "memory" not in llm.calls
    assert out["graph"]["nodes"] == ["understand", "web_search", "respond"]
    assert "直接联网结果" in out["reply"]


@pytest.mark.asyncio
async def test_network_off_general_question_blocks_web():
    async def web_fn(q):
        raise AssertionError("不应该联网")

    llm = _FakeLLM(memory={"can_answer": False, "missing": ["不知道"]}, parse=None)
    out = await run_chat_graph(
        "深度学习框架哪个好？", llm=llm,
        compare_fn=_never, single_fn=_never, web_answer_fn=web_fn, network_mcp=False,
    )
    assert out["success"] is False
    assert out["error"] == "web_disabled"
    assert "联网 MCP 已关闭" in out["reply"]
