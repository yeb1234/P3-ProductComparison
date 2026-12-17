"""提示词版本化单测：默认版本可读、sha 稳定、未注册版本要报错。"""
from agent.prompts.loader import load_prompt, registry


def test_default_versions_loadable():
    versions = registry().versions()
    assert versions == {"extract_facts": "v1", "verdict": "v1"}
    for key in versions:
        asset = load_prompt(key)
        assert len(asset.sha256) == 64
        assert asset.text.strip()


def test_prompt_contains_hard_constraints():
    verdict = load_prompt("verdict").text
    assert "3DMark" in verdict and "不许自己造" in verdict


def test_unknown_version_raises():
    import pytest
    with pytest.raises(KeyError):
        load_prompt("verdict", "v9")
