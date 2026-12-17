"""评分单测：CPU 权重、GPU 同场景守卫、缺项重算。"""
from agent.domains.electronics import PROFILE
from agent.score import pick_scene, score_products


def _dim(result, name):
    return next(d for d in result["dimensions"] if d["dimension"] == name)


def test_cpu_weighting():
    facts = {
        "a": {"bench.gb6.single": 3000, "bench.gb6.multi": 20000},
        "b": {"bench.gb6.single": 2500, "bench.gb6.multi": 15000},
    }
    result = score_products(facts, PROFILE, "cpu")
    perf = _dim(result, "性能")
    assert perf["values"]["a"] == 100.0
    # 单核 2500/3000=83.3，多核 15000/20000=75，0.4/0.6 加权 = 78.3
    assert perf["values"]["b"] == 78.3


def test_gpu_same_scene_required():
    facts = {
        "a": {"bench.3dmark.steel_nomad.overall": 8000},
        "b": {"bench.3dmark.steel_nomad.overall": 6000},
    }
    result = score_products(facts, PROFILE, "gpu")
    assert result["scene"] == "steel_nomad"
    assert result["metric"] == "overall"
    assert _dim(result, "性能")["values"] == {"a": 100.0, "b": 75.0}


def test_gpu_different_scene_is_incomparable():
    facts = {
        "a": {"bench.3dmark.steel_nomad.overall": 8000},
        "b": {"bench.3dmark.time_spy.overall": 12000},
    }
    result = score_products(facts, PROFILE, "gpu")
    assert result["scene"] is None
    perf = _dim(result, "性能")
    assert perf["values"] == {"a": None, "b": None}
    assert any("不可" in n for n in result["notes"])


def test_gpu_graphics_metric_is_optional():
    facts = {
        "a": {"bench.3dmark.time_spy.overall": 32000,
              "bench.3dmark.time_spy.graphics": 34000},
        "b": {"bench.3dmark.time_spy.overall": 29000,
              "bench.3dmark.time_spy.graphics": 30000},
    }
    result = score_products(facts, PROFILE, "gpu", metric="graphics")
    assert result["metric"] == "graphics"
    assert _dim(result, "性能")["values"] == {"a": 100.0, "b": 88.2}


def test_gpu_auto_falls_back_to_graphics():
    facts = {
        "a": {"bench.3dmark.time_spy.graphics": 34000},
        "b": {"bench.3dmark.time_spy.graphics": 30000},
    }
    result = score_products(facts, PROFILE, "gpu")
    assert result["metric"] == "graphics"
    assert any("自动改用" in n for n in result["notes"])


def test_cross_platform_uses_gb6_only():
    facts = {
        "cpu": {"bench.gb6.single": 3000, "bench.gb6.multi": 20000,
                "bench.3dmark.time_spy.overall": 30000},
        "soc": {"bench.gb6.single": 2800, "bench.gb6.multi": 8000},
    }
    result = score_products(facts, PROFILE, "cross")
    assert result["scene"] is None
    perf = _dim(result, "性能（跨平台·GB6）")
    # 单核 2800/3000=93.3，多核 8000/20000=40，各 50% = 66.7
    assert perf["values"]["soc"] == 66.7


def test_missing_term_renormalizes():
    facts = {
        "a": {"bench.gb6.single": 3000, "bench.gb6.multi": 20000},
        "b": {"bench.gb6.single": 2500},
    }
    perf = _dim(score_products(facts, PROFILE, "cpu"), "性能")
    # b 只有单核项：按剩余权重重算，而不是把多核当 0 分
    assert perf["values"]["b"] == 83.3
    assert perf["basis"]["b"]["renormalized"] is True


def test_pick_scene_prefers_known_order():
    facts = {"a": {"bench.3dmark.wild_life.overall": 1, "bench.3dmark.steel_nomad.overall": 1},
             "b": {"bench.3dmark.wild_life.overall": 1, "bench.3dmark.steel_nomad.overall": 1}}
    scene, metric, _ = pick_scene(facts, ["a", "b"])
    assert scene == "steel_nomad"
    assert metric == "overall"
