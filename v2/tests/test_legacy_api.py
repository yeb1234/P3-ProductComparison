"""旧首页兼容层的纯函数回归：产品名拆分 + V2 结果翻译。"""
from __future__ import annotations

from app.legacy_api import parse_products, to_legacy_result


def _cpu_payload():
    return {
        "kind": "cpu",
        "scene": None,
        "verdict": "285K 多核领先。",
        "warnings": [],
        "products": [
            {"id": "amd|ryzen-7-9800x3d", "display_name": "AMD Ryzen 7 9800X3D",
             "kind": "cpu", "variant": "desktop", "variant_label": "桌面", "coverage": 0.67,
             "facts": {
                 "bench.gb6.single": {"value": 3417, "unit": "分"},
                 "bench.gb6.multi": {"value": 18655, "unit": "分"},
                 "spec.cores": {"value": 8, "unit": "核"},
                 "spec.threads": {"value": 16, "unit": "线程"},
                 "spec.tdp_w": {"value": 120, "unit": "W"},
                 "spec.node_nm": {"value": 4, "unit": "nm"},
             }},
            {"id": "intel|core-ultra-9-285k", "display_name": "Intel Core Ultra 9 285K",
             "kind": "cpu", "variant": "desktop", "variant_label": "桌面", "coverage": 1.0,
             "facts": {
                 "bench.gb6.single": {"value": 3445, "unit": "分"},
                 "bench.gb6.multi": {"value": 24551, "unit": "分"},
                 "spec.cores": {"value": 24, "unit": "核"},
                 "spec.threads": {"value": 24, "unit": "线程"},
                 "spec.tdp_w": {"value": 125, "unit": "W"},
                 "spec.node_nm": {"value": 3, "unit": "nm"},
             }},
        ],
        "scores": {"dimensions": [
            {"dimension": "性能", "values": {"amd|ryzen-7-9800x3d": 85.3,
                                              "intel|core-ultra-9-285k": 100},
             "winner": "intel|core-ultra-9-285k"},
        ]},
    }


def test_parse_compare_phrase_and_question_tail():
    assert parse_products("对比 AMD Ryzen 7 9800X3D 和 Intel Core Ultra 7 265K") == [
        "AMD Ryzen 7 9800X3D", "Intel Core Ultra 7 265K"]
    assert parse_products("9800X3D 和 285K 单核多核差多少") == ["9800X3D", "285K"]


def test_cpu_result_has_legacy_specs_and_scores():
    out = to_legacy_result(_cpu_payload())
    assert out["product_names"] == ["AMD Ryzen 7 9800X3D", "Intel Core Ultra 9 285K"]
    assert out["overview"]["a"]["chips"] == ["CPU", "桌面", "覆盖 67%"]
    gb6 = next(row for row in out["specs"] if row["key"] == "geekbench6")
    assert gb6["a"] == "3417 / 18655"
    assert gb6["b"] == "3445 / 24551"
    assert gb6["winner"] == "b"
    assert out["scores"][0]["a"] == 85.3
    assert out["scores"][0]["winner"] == "b"
    assert "285K 多核领先" in out["verdict"]["text"]


def test_gpu_result_uses_3dmark_rows_not_gb6():
    payload = _cpu_payload()
    payload["kind"] = "gpu"
    payload["products"] = [
        {"id": "nvidia|rtx-5080", "display_name": "RTX 5080", "kind": "gpu",
         "variant": "desktop", "variant_label": "桌面", "coverage": 0.8,
         "facts": {"bench.3dmark.steel_nomad.overall": {"value": 8762, "unit": "分"},
                   "bench.3dmark.time_spy.overall": {"value": 32642, "unit": "分"},
                   "spec.vram_gb": {"value": 16, "unit": "GB"},
                   "spec.tdp_w": {"value": 360, "unit": "W"},
                   "spec.node_nm": {"value": 4, "unit": "nm"}}},
        {"id": "nvidia|rtx-5080-laptop", "display_name": "RTX 5080 Laptop", "kind": "gpu",
         "variant": "laptop", "variant_label": "笔记本", "coverage": 0.6,
         "facts": {"bench.3dmark.steel_nomad.overall": {"value": 5236, "unit": "分"},
                   "spec.vram_gb": {"value": 16, "unit": "GB"},
                   "spec.node_nm": {"value": 5, "unit": "nm"}}},
    ]
    payload["scores"] = {"scene": "steel_nomad", "dimensions": [
        {"dimension": "性能", "values": {"nvidia|rtx-5080": 100,
                                          "nvidia|rtx-5080-laptop": 63.5},
         "winner": "nvidia|rtx-5080"},
    ]}
    out = to_legacy_result(payload)
    keys = [row["key"] for row in out["specs"]]
    assert "geekbench6" not in keys
    assert any(key.startswith("bench.3dmark") for key in keys)
    assert "vram_gb" in keys
    assert out["overview"]["a"]["chips"][:2] == ["GPU", "桌面"]
