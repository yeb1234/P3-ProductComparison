"""实体解析：产品名 → 稳定 ID + 别名集合 + 品类。

原则：ID 只由规范字段生成，别名再脏也落在同一行；宁可判"不确定"也不猜错品类。
"""
from __future__ import annotations

import re
import unicodedata

from agent.types import ResolvedProduct

VENDORS = {
    "amd": "amd", "超威": "amd", "ryzen": "amd", "threadripper": "amd", "epyc": "amd",
    "intel": "intel", "英特尔": "intel", "core": "intel", "xeon": "intel", "ultra": "intel",
    "nvidia": "nvidia", "英伟达": "nvidia", "geforce": "nvidia", "rtx": "nvidia", "gtx": "nvidia",
    "apple": "apple", "苹果": "apple",
    "qualcomm": "qualcomm", "高通": "qualcomm",
    "mediatek": "mediatek", "联发科": "mediatek", "联发科技": "mediatek",
    "samsung": "samsung", "三星": "samsung",
    "google": "google", "谷歌": "google",
    "huawei": "huawei", "华为": "huawei",
    "xiaomi": "xiaomi", "小米": "xiaomi",
}

_KIND_RULES = [
    ("gpu", re.compile(r"\b(rtx|gtx|geforce|radeon\s+rx|rx\s?\d{3,4}|arc\s?(a|b)?\d{3})\b", re.I)),
    ("soc", re.compile(r"\b(snapdragon|dimensity|exynos|tensor|kirin|helio)\b|骁龙|天玑|麒麟|猎户座", re.I)),
    ("soc", re.compile(r"\b(a1[0-9]|m[1-5])\b", re.I)),
    ("cpu", re.compile(r"\b(ryzen|threadripper|epyc|xeon|core\s+(i[3579]|ultra)|i[3579]-\d{4,5})\b", re.I)),
]


def normalize_name(name: str) -> str:
    text = unicodedata.normalize("NFKC", name or "").strip()
    text = re.sub(r"[（(].*?[)）]", " ", text)          # 去掉括号里的补充说明
    text = re.sub(r"\s+", " ", text)
    return text.strip()


_MODEL_ALIASES = {
    # 用户口语只报型号，不报系列；不补全会生成 "9800x3d|9800x3d" 这种重复产品
    "9800x3d": "Ryzen 7 9800X3D",
    "7800x3d": "Ryzen 7 7800X3D",
    "9700x": "Ryzen 7 9700X",
    "285k": "Core Ultra 9 285K",
    "265k": "Core Ultra 7 265K",
    "245k": "Core Ultra 5 245K",
    "14900k": "Core i9-14900K",
    "13900k": "Core i9-13900K",
    # 手机 SoC 口语缩写（8EE6 = Snapdragon 8 Elite Extreme Gen 6；8E5 = Snapdragon 8 Elite Gen 5）
    "8ee6": "Snapdragon 8 Elite Extreme Gen 6",
    "8e5": "Snapdragon 8 Elite Gen 5",
    "8elite5": "Snapdragon 8 Elite Gen 5",
    "8eliteextreme6": "Snapdragon 8 Elite Extreme Gen 6",
}


def canonical_name(name: str) -> str:
    text = normalize_name(name)
    # 中文口语品牌词对齐英文官方名，避免同一个产品建出两份档案
    text = re.sub(r"^骁龙\s*", "Snapdragon ", text)
    text = re.sub(r"^天玑\s*", "Dimensity ", text)
    text = re.sub(r"^锐龙\s*", "Ryzen ", text)
    return _MODEL_ALIASES.get(text.lower(), text)


def detect_vendor(name: str) -> str:
    low = normalize_name(name).lower()
    for token, vendor in VENDORS.items():
        if token in low:
            return vendor
    # 型号前缀反推品牌（避免 "RTX 5080" 被判成 rtx 这个"品牌"）
    if re.search(r"\b(rtx|gtx|geforce)\b", low):
        return "nvidia"
    if re.search(r"\bradeon\b|\brx\s?\d{3,4}\b", low):
        return "amd"
    if re.search(r"\barc\b", low):
        return "intel"
    # 中文品牌词后常紧跟型号数字（骁龙8 / 天玑9500），不能用 \b 收尾
    if re.search(r"snapdragon|骁龙", low):
        return "qualcomm"
    if re.search(r"dimensity|天玑", low):
        return "mediatek"
    if re.search(r"exynos|猎户座", low):
        return "samsung"
    if re.search(r"\ba\d{2}\s*(pro|max|bionic|fusion)?\b", low):
        return "apple"
    if re.search(r"\bm[1-5]\s*(pro|max|ultra)?\b", low) and not re.search(r"\b(ryzen|rx|rtx)\b", low):
        return "apple"
    head = re.split(r"[\s\-]+", low)[0] if low else ""
    # 纯型号（9800X3D / 285K）不能被当成厂牌，否则会建出 "9800x3d|9800x3d" 的重复产品
    if head.isascii() and re.search(r"\d", head):
        return "unknown"
    return head if head.isascii() else "unknown"


def detect_kind(name: str, default: str | None = None) -> str | None:
    low = normalize_name(name)
    for kind, pattern in _KIND_RULES:
        if pattern.search(low):
            return kind
    return default


def slugify(name: str) -> str:
    text = normalize_name(name).lower()
    text = text.replace("+", " plus ")
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", text)
    return re.sub(r"-{2,}", "-", text).strip("-")


_LAPTOP_RE = re.compile(r"\b(laptop|notebook|mobile|max-q)\b|笔记本|移动版|游戏本", re.I)
_DESKTOP_RE = re.compile(r"\b(desktop)\b|桌面版|台式", re.I)

# 移动 CPU 的型号后缀，不能只靠 "Laptop" 这个词：
# Core Ultra 7 255H / i7-13700H / Ryzen 7 8845HS / Ryzen AI 9 HX 370。
_CPU_LAPTOP_RE = re.compile(
    r"(?:"
    r"core\s+ultra\s+\d+\s+\d{3,5}\s*(?:h|hk|hx|hs|u|p|v)\b"
    r"|core\s+i[3579]\s+\d{3,5}\s*(?:h|hk|hx|u|p)\b"
    r"|i[3579]-\d{4,5}\s*(?:h|hk|hx|u|p)\b"
    r"|ryzen\s+(?:ai\s+)?\d+\s+(?:hx\s+)?\d{3,4}(?:h|hs|hx|u)\b"
    r"|ryzen\s+ai\s+\d+\s+hx\s+\d{3,4}\b"
    r")",
    re.I,
)

VARIANT_LABELS = {"desktop": "桌面", "laptop": "笔记本", "mobile": "移动", "": ""}


def variant_label(variant: str) -> str:
    return VARIANT_LABELS.get(variant or "", variant or "")


def variant_from_record(product_id: str, kind: str, meta: dict | None) -> str:
    """兼容旧库：早期产品没写 meta.variant，按 ID 后缀和品类补默认桌面/笔记本。"""
    stored = (meta or {}).get("variant") or ""
    if stored:
        return stored
    if (product_id or "").endswith("-laptop"):
        return "laptop"
    if kind == "cpu":
        # 旧库里的移动 CPU 可能没有 -laptop 后缀，只能从型号尾缀补判。
        slug = (product_id or "").split("|")[-1]
        if (re.search(r"(?:^|-)\d{3,5}(?:h|hk|hx|hs|u|p|v)$", slug, re.I)
                or re.search(r"-(?:hx|hs)-\d{3,4}$", slug, re.I)):
            return "laptop"
    if kind in ("cpu", "gpu"):
        return "desktop"
    return ""


def detect_variant(name: str, kind: str) -> str:
    """桌面 / 笔记本。同名产品两版参数差很大，必须分开建档。

    GPU 默认桌面；CPU 默认桌面；只有明确的后缀 / 关键词才判笔记本。
    """
    text = normalize_name(name)
    if _LAPTOP_RE.search(text) or (kind == "cpu" and _CPU_LAPTOP_RE.search(text)):
        return "laptop"
    if _DESKTOP_RE.search(text):
        return "desktop"
    if kind in ("gpu", "cpu"):
        return "desktop"
    return ""


def resolve(name: str, kind: str | None = None) -> ResolvedProduct:
    display = canonical_name(name)
    vendor = detect_vendor(display)
    resolved_kind = detect_kind(display, default=kind)
    if not resolved_kind:
        raise ValueError(f"无法判断“{name}”是 CPU / GPU / 手机 SoC / 车型，请显式指定 kind")

    variant = detect_variant(display, resolved_kind)
    slug = slugify(display)
    if vendor != "unknown" and slug.startswith(vendor + "-"):
        slug = slug[len(vendor) + 1:]
    if variant == "laptop" and not slug.endswith("-laptop"):
        slug = f"{slug}-laptop"
    pid = f"{vendor}|{slug}"
    aliases = list({display.lower(), display.lower().replace(" ", ""), slug,
                    f"{vendor} {slug.replace('-', ' ')}"})
    return ResolvedProduct(id=pid, display_name=display, vendor=vendor,
                           kind=resolved_kind, variant=variant, aliases=aliases)
