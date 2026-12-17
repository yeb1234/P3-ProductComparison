"""抽取规则单测：GB6 / 3DMark / 规格字段，越界值必须丢弃。"""
from agent.domains.electronics import PROFILE
from agent.extract.rules import extract, tier_of
from agent.types import Source


def _extract(text: str, url: str = "https://www.techpowerup.com/review/x", model_name: str = ""):
    return extract([Source(title="review", url=url, content=text)], "amd|test", PROFILE,
                   model_name=model_name)


def test_gb6_single_and_multi():
    text = "Geekbench 6 single-core score 2980, multi-core score 18500."
    facts = {f.field: f.value_num for f in _extract(text)}
    assert facts["bench.gb6.single"] == 2980
    assert facts["bench.gb6.multi"] == 18500


def test_3dmark_scene_mapping():
    text = "3DMark Steel Nomad score 7850, Time Spy 24500."
    facts = {f.field: f.value_num for f in _extract(text)}
    assert facts["bench.3dmark.steel_nomad.overall"] == 7850
    assert facts["bench.3dmark.time_spy.overall"] == 24500


def test_3dmark_graphics_and_overall_are_split():
    text = ("3DMark Time Spy overall score 32642, "
            "Time Spy Graphics Score 30000, CPU Score 15000.")
    facts = {f.field: f.value_num for f in _extract(text)}
    assert facts["bench.3dmark.time_spy.overall"] == 32642
    assert facts["bench.3dmark.time_spy.graphics"] == 30000
    assert facts["bench.3dmark.time_spy.cpu"] == 15000


def test_specs_and_units():
    text = "8 cores / 16 threads, TDP 120W, TSMC 4nm, 16GB GDDR7"
    facts = {f.field: f.value_num for f in _extract(text)}
    assert facts["spec.cores"] == 8
    assert facts["spec.threads"] == 16
    assert facts["spec.tdp_w"] == 120
    assert facts["spec.node_nm"] == 4
    assert facts["spec.vram_gb"] == 16


def test_out_of_range_is_dropped():
    # 单核 150 分低于合理下限，必须丢掉而不是落库
    facts = {f.field: f.value_num for f in _extract("Geekbench 6 single-core 150")}
    assert "bench.gb6.single" not in facts


def test_model_number_is_not_a_score():
    # "9800X3D" 里的 9800 是型号，不是多核分
    facts = {f.field: f.value_num for f in _extract("The multi-core performance of the 9800X3D is strong.")}
    assert not any(k.startswith("bench.gb6") for k in facts)


def test_gb6_score_before_label():
    # Geekbench 结果页是"分数 标签"顺序
    text = "Top results: 3793 Single-Core Score 21647 Multi-Core Score Geekbench 6.3.0"
    facts = {f.field: f.value_num for f in _extract(text)}
    assert facts["bench.gb6.single"] == 3793
    assert facts["bench.gb6.multi"] == 21647


def test_label_without_nearby_score_is_ignored():
    # "Multi-Core Results … 3793" 里的 3793 属于单核，不能当多核分
    facts = {f.field: f.value_num for f in _extract("Top Multi-Core Results … 3793 Single-Core Score")}
    assert facts.get("bench.gb6.multi") is None


def test_zen_generation_is_not_core_count():
    facts = {f.field: f.value_num for f in _extract("Built on Zen 5 cores, it runs 8 cores / 16 threads.")}
    assert facts["spec.cores"] == 8


def test_tdp_enumeration_is_ignored():
    # "65W, 105W, 170W" 是 TDP 档位，不是这颗 CPU 的功耗
    facts = {f.field: f.value_num for f in _extract("At standard TDP points (65W, 105W, 170W) it shines.")}
    assert "spec.tdp_w" not in facts


def test_3dmark_does_not_take_model_number():
    # "Steel Nomad RTX 5080" 里的 5080 是型号，不是分数
    facts = {f.field: f.value_num for f in
             _extract("3DMark Steel Nomad RTX 5080 specs", model_name="RTX 5080")}
    assert not any(k.startswith("bench.3dmark") for k in facts)


def test_3dmark_score_near_keyword():
    facts = {f.field: f.value_num for f in
             _extract("3DMark Steel Nomad the card scores 9355 points")}
    assert facts["bench.3dmark.steel_nomad.overall"] == 9355


def test_cpu_z_single_core_is_not_geekbench():
    # Reddit 线程里 "CPU-Z Single Core: ~785, CPU-Z Multi Core: ~8700" 曾被当成 GB6
    text = "CPU-Z Single Core: ~785 (stock), CPU-Z Multi Core: ~8700+"
    facts = {f.field: f.value_num for f in _extract(text)}
    assert not any(k.startswith("bench.gb6") for k in facts)


def test_geekbench_page_ignores_cpu_z_numbers():
    text = ("Geekbench 6 single-core 3121 multi-core 17771. "
            "CPU-Z Single Core: ~785, CPU-Z Multi Core: ~8700+")
    facts = {f.field: f.value_num for f in _extract(text)}
    assert facts.get("bench.gb6.single") == 3121
    assert "bench.gb6.multi" not in facts or facts["bench.gb6.multi"] == 17771


def test_laptop_source_is_ignored_for_desktop_card():
    sources = [Source(title="RTX 5080 Laptop review", url="https://www.techpowerup.com/x",
                      content="TDP 105W, 16GB GDDR7")]
    facts = extract(sources, "nvidia|rtx-5080", PROFILE, model_name="RTX 5080",
                    variant="desktop")
    assert facts == []


def test_video_transcript_is_not_a_benchmark_source():
    sources = [Source(title="RTX 5080 review video", url="https://www.youtube.com/watch?v=x",
                      content="Steel Nomad score 9355 points")]
    facts = extract(sources, "nvidia|rtx-5080", PROFILE, model_name="RTX 5080",
                    variant="desktop")
    assert facts == []


def test_time_spy_extreme_is_not_time_spy():
    facts = {f.field: f.value_num for f in
             _extract("Then in Time Spy Extreme it scored a 14078 and dropped.")}
    assert not any(k.startswith("bench.3dmark.time_spy") for k in facts)


def test_tier_by_domain():
    assert tier_of("https://browser.geekbench.com/v6/cpu/123") == 1
    assert tier_of("https://www.techpowerup.com/review/x") == 2
    assert tier_of("https://someblog.example.com/x") == 3
