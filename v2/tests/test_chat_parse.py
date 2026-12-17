"""聊天自然语言解析单测：口语缩写、品类前缀、场景/口径、错误不瞎猜。"""
import pytest

from agent.chat_parse import parse_rules


def test_phone_soc_prefix_and_aliases():
    intent = parse_rules("手机SOC，8EE6和8E5对比")
    assert intent["mode"] == "compare"
    assert intent["kind"] == "soc"
    assert intent["error"] is None
    assert intent["names"] == ["Snapdragon 8 Elite Extreme Gen 6",
                               "Snapdragon 8 Elite Gen 5"]


def test_compare_with_vendors():
    intent = parse_rules("对比 AMD Ryzen 7 9800X3D 和 Intel Core Ultra 7 265K")
    assert intent["mode"] == "compare"
    assert intent["kind"] == "cpu"
    assert intent["names"] == ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 7 265K"]


def test_short_model_aliases_and_tail_words():
    intent = parse_rules("9800X3D 和 285K 单核多核差多少")
    assert intent["mode"] == "compare"
    assert intent["names"] == ["Ryzen 7 9800X3D", "Core Ultra 9 285K"]
    assert intent["error"] is None


def test_gpu_scene_and_metric():
    intent = parse_rules("RTX 5080 和 RX 9070 XT Time Spy 图形分对比")
    assert intent["mode"] == "compare"
    assert intent["kind"] == "gpu"
    assert intent["scene"] == "time_spy"
    assert intent["metric"] == "graphics"
    assert intent["names"] == ["RTX 5080", "RX 9070 XT"]


def test_chinese_soc_vendors():
    intent = parse_rules("骁龙8 Elite Gen 5 和 天玑9500 对比")
    assert intent["mode"] == "compare"
    assert intent["kind"] == "soc"
    assert intent["error"] is None
    assert any("Snapdragon" in n for n in intent["names"])
    assert any("9500" in n for n in intent["names"])


def test_single_product():
    intent = parse_rules("查一下 265K")
    assert intent["mode"] == "single"
    assert intent["names"] == ["Core Ultra 7 265K"]


def test_unknown_returns_error_not_guess():
    intent = parse_rules("帮我看看")
    assert intent["mode"] == "unknown"
    assert intent["error"]
    assert intent["names"] == []


def test_refresh_word():
    intent = parse_rules("重搜 9800X3D 和 285K 对比")
    assert intent["refresh"] is True
    assert intent["mode"] == "compare"

def test_strict_search_intent_and_phrases_stripped():
    from agent.chat_parse import detect_strict_search

    assert detect_strict_search("严格搜索 对比 9800X3D 和 285K")
    assert detect_strict_search("帮我网上搜索一下 9800X3D 和 285K")
    assert detect_strict_search("对比 9800X3D 和 285K，联网查询")
    assert detect_strict_search("mcp搜索 9800X3D 和 285K")
    assert not detect_strict_search("对比 9800X3D 和 285K")
    assert not detect_strict_search("查一下 265K")

    intent = parse_rules("严格搜索 对比 AMD Ryzen 7 9800X3D 和 Intel Core Ultra 9 285K")
    assert intent["mode"] == "compare"
    assert intent["strict_search"] is True
    assert intent["refresh"] is True
    assert intent["names"] == ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 9 285K"]

    tail = parse_rules("对比 9800X3D 和 285K，严格搜索")
    assert tail["mode"] == "compare"
    assert tail["strict_search"] is True
    assert tail["names"] == ["Ryzen 7 9800X3D", "Core Ultra 9 285K"]
