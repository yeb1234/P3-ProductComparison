"""实体解析单测：ID 稳定、品牌不串、品类判定正确。"""
import pytest

from agent.resolve import detect_kind, detect_vendor, resolve


@pytest.mark.parametrize("name,vendor,kind", [
    ("AMD Ryzen 7 9800X3D", "amd", "cpu"),
    ("Intel Core Ultra 9 285K", "intel", "cpu"),
    ("RTX 5080", "nvidia", "gpu"),
    ("RX 9070 XT", "amd", "gpu"),
    ("Arc B580", "intel", "gpu"),
    ("Snapdragon 8 Elite Gen 5", "qualcomm", "soc"),
    ("天玑 9500", "mediatek", "soc"),
    ("A19 Pro", "apple", "soc"),
])
def test_vendor_and_kind(name, vendor, kind):
    assert detect_vendor(name) == vendor
    assert detect_kind(name) == kind


def test_id_is_stable_and_namespaced():
    a = resolve("AMD Ryzen 7 9800X3D")
    b = resolve("amd  ryzen 7 9800x3d ")
    assert a.id == b.id == "amd|ryzen-7-9800x3d"


def test_desktop_and_laptop_variant_are_separate():
    desktop = resolve("RTX 5080")
    laptop = resolve("RTX 5080 Laptop")
    assert desktop.variant == "desktop"
    assert desktop.id == "nvidia|rtx-5080"
    assert laptop.variant == "laptop"
    assert laptop.id == "nvidia|rtx-5080-laptop"


@pytest.mark.parametrize("name,variant,pid", [
    ("Intel Core Ultra 9 285K", "desktop", "intel|core-ultra-9-285k"),
    ("Intel Core Ultra 7 255H", "laptop", "intel|core-ultra-7-255h-laptop"),
    ("Core i7-13700H", "laptop", "intel|core-i7-13700h-laptop"),
    ("AMD Ryzen 7 9800X3D", "desktop", "amd|ryzen-7-9800x3d"),
    ("AMD Ryzen 7 8845HS", "laptop", "amd|ryzen-7-8845hs-laptop"),
    ("AMD Ryzen AI 9 HX 370", "laptop", "amd|ryzen-ai-9-hx-370-laptop"),
    ("RTX 5080", "desktop", "nvidia|rtx-5080"),
    ("RTX 5080 Laptop", "laptop", "nvidia|rtx-5080-laptop"),
])
def test_desktop_and_laptop_products_get_distinct_ids(name, variant, pid):
    product = resolve(name)
    assert product.variant == variant
    assert product.id == pid


def test_laptop_cpu_source_keeps_variant_label():
    from agent.resolve import variant_label
    assert variant_label(resolve("Intel Core Ultra 7 255H").variant) == "笔记本"
    assert variant_label(resolve("Intel Core Ultra 9 285K").variant) == "桌面"


def test_legacy_record_without_variant_meta_infers_from_id():
    from agent.resolve import variant_from_record, variant_label
    assert variant_from_record("intel|core-ultra-9-285k", "cpu", {}) == "desktop"
    assert variant_from_record("nvidia|rtx-5080-laptop", "gpu", None) == "laptop"
    assert variant_from_record("intel|core-i7-13700h", "cpu", {}) == "laptop"
    assert variant_from_record("amd|ryzen-7-8845hs", "cpu", {}) == "laptop"
    assert variant_from_record("amd|ryzen-ai-9-hx-370", "cpu", {}) == "laptop"
    assert variant_label(variant_from_record("intel|core-ultra-9-285k", "cpu", {})) == "桌面"


def test_unknown_kind_raises():
    with pytest.raises(ValueError):
        resolve("某个没听说过的型号")
