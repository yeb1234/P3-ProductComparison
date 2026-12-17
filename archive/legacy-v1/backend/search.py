"""Tavily 搜索封装"""

import os
from typing import Optional
from tavily import TavilyClient

# 品牌中英文映射
BRAND_CN_TO_EN = {
    "苹果": "Apple",
    "小米": "Xiaomi",
    "三星": "Samsung",
    "华为": "Huawei",
    "荣耀": "Honor",
    "一加": "OnePlus",
    "谷歌": "Google",
    "红米": "Redmi",
    "真我": "Realme",
    "OPPO": "OPPO",
    "oppo": "OPPO",
    "vivo": "vivo",
    "iQOO": "iQOO",
    "iqoo": "iQOO",
    "红魔": "RedMagic",
    "努比亚": "nubia",
    "魅族": "Meizu",
    "联想": "Lenovo",
    "摩托罗拉": "Motorola",
    "索尼": "Sony",
    "诺基亚": "Nokia",
    "锤子": "Smartisan",
    "中兴": "ZTE",
    "黑鲨": "BlackShark",
    "传音": "TECNO",
    "酷派": "Coolpad",
    "天语": "K-Touch",
}

BRAND_EN_TO_CN = {v: k for k, v in BRAND_CN_TO_EN.items()}

# 需要用中文搜索词的品牌（中国品牌/中国市场为主的品牌）
CHINESE_BRANDS = {
    "Xiaomi",
    "Huawei",
    "Honor",
    "OnePlus",
    "Redmi",
    "Realme",
    "OPPO",
    "vivo",
    "iQOO",
    "RedMagic",
    "nubia",
    "Meizu",
    "Smartisan",
    "BlackShark",
    "ZTE",
    "Coolpad",
}

# ── 严格型号前缀→品牌映射 ──
# key 必须是单词边界匹配（前面不能是字母/数字），防止 k1 误匹配 k100
# 格式：(正则模式, 品牌)
import re as _re

MODEL_PREFIX_RULES = [
    # Apple
    (_re.compile(r'\biphone\b', _re.I), "Apple"),
    (_re.compile(r'\bipad\b', _re.I), "Apple"),
    (_re.compile(r'\bmacbook\b', _re.I), "Apple"),
    (_re.compile(r'\bairpods?\b', _re.I), "Apple"),
    (_re.compile(r'\bapple\s*watch\b', _re.I), "Apple"),
    (_re.compile(r'\bapple\s*vision\b', _re.I), "Apple"),
    # Samsung
    (_re.compile(r'\bgalaxy\b', _re.I), "Samsung"),
    (_re.compile(r'\bsm-\w+', _re.I), "Samsung"),  # SM-S9260 等型号
    (_re.compile(r'\bz\s*fold\b', _re.I), "Samsung"),
    (_re.compile(r'\bz\s*flip\b', _re.I), "Samsung"),
    # Xiaomi / Redmi / POCO
    (_re.compile(r'\bredmi\b', _re.I), "Xiaomi"),
    (_re.compile(r'\bpoco\b', _re.I), "Xiaomi"),
    # Huawei
    (_re.compile(r'\bmate\b', _re.I), "Huawei"),
    (_re.compile(r'\bpura\b', _re.I), "Huawei"),
    (_re.compile(r'\bnova\b', _re.I), "Huawei"),
    (_re.compile(r'畅享', _re.I), "Huawei"),
    # Honor
    (_re.compile(r'\bmagic\s*\d', _re.I), "Honor"),  # Magic 6, Magic7 等
    # OPPO
    (_re.compile(r'\bfind\s*[xn]\d', _re.I), "OPPO"),  # Find X8, Find N3
    (_re.compile(r'\breno\s*\d', _re.I), "OPPO"),  # Reno 12
    (_re.compile(r'\bk\s*1[0-9]\b', _re.I), "OPPO"),  # K10, K11, K12, K13
    (_re.compile(r'\bk\s*100\b', _re.I), "OPPO"),  # K100
    # vivo
    (_re.compile(r'\bx\s*200\b', _re.I), "vivo"),
    (_re.compile(r'\bx\s*100\b', _re.I), "vivo"),
    (_re.compile(r'\bx\s*fold\b', _re.I), "vivo"),
    (_re.compile(r'\bx\s*flip\b', _re.I), "vivo"),
    (_re.compile(r'\bs\s*(?:18|19|20)\b', _re.I), "vivo"),  # S18, S19, S20 仅限已知型号
    (_re.compile(r'\by\s*200\b', _re.I), "vivo"),
    # iQOO
    (_re.compile(r'\biqoo\b', _re.I), "iQOO"),
    # OnePlus
    (_re.compile(r'\bone\s*plus\b', _re.I), "OnePlus"),
    (_re.compile(r'\bace\s*\d', _re.I), "OnePlus"),  # Ace 3, Ace 3V
    # Google
    (_re.compile(r'\bpixel\b', _re.I), "Google"),
    # Motorola
    (_re.compile(r'\bmoto\b', _re.I), "Motorola"),
    (_re.compile(r'\brazr\b', _re.I), "Motorola"),
    # Nothing
    (_re.compile(r'\bnothing\s*phone\b', _re.I), "Nothing"),
    (_re.compile(r'\bnothing\s*ear\b', _re.I), "Nothing"),
    # Sony
    (_re.compile(r'\bxperia\b', _re.I), "Sony"),
    # Nokia
    (_re.compile(r'\bnokia\b', _re.I), "Nokia"),
]

# ── 缩写→标准品牌+型号 ──
# 用户输入 "16pro"、"s25u" 这种极度缩写时的映射
ABBREV_TO_FULLNAME = [
    # Apple iPhone 缩写
    (_re.compile(r'^(\d{2})\s*pro\s*max$', _re.I), r"iPhone \1 Pro Max"),
    (_re.compile(r'^(\d{2})\s*plus$', _re.I), r"iPhone \1 Plus"),
    (_re.compile(r'^(\d{2})\s*pro$', _re.I), r"iPhone \1 Pro"),
    (_re.compile(r'^(\d{2})\s*$', _re.I), r"iPhone \1"),  # 纯数字默认 iPhone
    # Samsung Galaxy S 缩写（s25, s25u, s25+, s24 ultra 等）
    (_re.compile(r'^s\s*(\d{2})\s*ultra$', _re.I), r"Samsung Galaxy S\1 Ultra"),
    (_re.compile(r'^s\s*(\d{2})\s*plus$', _re.I), r"Samsung Galaxy S\1 Plus"),
    (_re.compile(r'^s\s*(\d{2})\s*\+$', _re.I), r"Samsung Galaxy S\1+"),
    (_re.compile(r'^s\s*(\d{2})\s*u$', _re.I), r"Samsung Galaxy S\1 Ultra"),
    (_re.compile(r'^s\s*(\d{2})\s*$', _re.I), r"Samsung Galaxy S\1"),
    # Samsung Galaxy Z 缩写
    (_re.compile(r'^z\s*fold\s*(\d+)$', _re.I), r"Samsung Galaxy Z Fold\1"),
    (_re.compile(r'^z\s*flip\s*(\d+)$', _re.I), r"Samsung Galaxy Z Flip\1"),
    # Samsung Galaxy A 缩写
    (_re.compile(r'^a\s*(\d{2,3})\s*$', _re.I), r"Samsung Galaxy A\1"),
    # Pixel 缩写
    (_re.compile(r'^pixel\s*(\d+)\s*pro$', _re.I), r"Google Pixel \1 Pro"),
    (_re.compile(r'^pixel\s*(\d+)$', _re.I), r"Google Pixel \1"),
]

# 补搜用：字段→搜索词（简洁，不加修饰）
FIELD_TO_CN_SEARCH_TERM = {
    "release_date": "发布时间",
    "cpu_model": "CPU",
    "gpu_model": "GPU",
    "geekbench6": "Geekbench 6",
    "antutu_score": "安兔兔 v11",
    "dimensions": "尺寸",
    "weight": "重量",
    "screen_size": "屏幕",
    "camera_specs": "摄像头",
    "battery": "电池",
    "charging": "充电",
    "ram": "内存",
    "storage": "存储",
}


def get_tavily_client() -> Optional[TavilyClient]:
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return None
    return TavilyClient(api_key=api_key, timeout=300)  # 5 分钟超时


def normalize_product_name(name: str) -> str:
    """规范化产品名：中文品牌→英文、补品牌、展开缩写、统一空格。"""
    if not name:
        return name
    cleaned = name.strip()

    # 1. 中文品牌→英文（加空格分隔品牌和型号）
    for cn, en in BRAND_CN_TO_EN.items():
        if cn in cleaned and cn != en:
            cleaned = cleaned.replace(cn, en + " ", 1)
            break
    cleaned = cleaned.strip()

    # 2. 展开缩写（"16pro" → "iPhone 16 Pro"）
    for pattern, template in ABBREV_TO_FULLNAME:
        m = pattern.match(cleaned.strip())
        if m:
            expanded = m.expand(template)
            print(f"[Search] 缩写展开: {cleaned} → {expanded}")
            cleaned = expanded
            break

    # 3. 补品牌前缀（用户没写品牌时）
    brand = detect_brand(cleaned)
    if brand and not _name_has_brand(cleaned, brand):
        cleaned = f"{brand} {cleaned}"

    # 4. 统一多余空格
    cleaned = _re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned


def _name_has_brand(name: str, brand: str) -> bool:
    """检查名字里是否已经包含指定品牌（忽略大小写）。"""
    lowered = name.lower()
    brand_lower = brand.lower()
    # 英文品牌直接查
    if brand_lower in lowered:
        return True
    # 查中文对应
    cn = BRAND_EN_TO_CN.get(brand)
    if cn and cn in name:
        return True
    return False


def detect_brand(name: str) -> str | None:
    """从产品名中检测品牌。优先级：品牌名 > 型号前缀 > 缩写。"""
    if not name:
        return None
    cleaned = name.strip()
    lowered = cleaned.lower()

    # 1. 显式品牌名（中英文）
    for cn, en in BRAND_CN_TO_EN.items():
        if cn in cleaned or en.lower() in lowered:
            return en

    # 2. 型号前缀（正则匹配，严格单词边界）
    for pattern, brand in MODEL_PREFIX_RULES:
        if pattern.search(cleaned):
            return brand

    # 3. 缩写（极度简写，如 "16pro"、"s25u"）
    stripped = cleaned.strip()
    for pattern, _ in ABBREV_TO_FULLNAME:
        if pattern.match(stripped):
            s = stripped.lower()
            if s.startswith("s") and len(s) >= 2 and s[1:2].isdigit():
                return "Samsung"
            if s.startswith("pixel"):
                return "Google"
            if s.startswith("z ") or s.startswith("z fold") or s.startswith("z flip"):
                return "Samsung"
            if s[0].isdigit():
                return "Apple"

    return None


def is_chinese_brand_product(name: str) -> bool:
    brand = detect_brand(name)
    if brand:
        return brand in CHINESE_BRANDS
    return False


def localize_product_name_for_supplement(name: str) -> str:
    localized = name.strip()
    lowered = localized.lower()
    for cn, en in BRAND_CN_TO_EN.items():
        if en in CHINESE_BRANDS and en.lower() in lowered:
            localized = localized.replace(en, cn)
            localized = localized.replace(en.lower(), cn)
            break
    return localized.replace(" ", "")


def search_comparison(product_names: list[str]) -> dict:
    """第 1 轮搜索：每个产品只搜 name + specifications
    国内品牌不限定域名（国外源对国内型号区分差），国外品牌限定专业源。
    """
    import concurrent.futures

    client = get_tavily_client()
    if not client:
        return {"success": False, "error": "Tavily API Key 未配置", "text": ""}

    SPEC_DOMAINS = ["gsmarena.com", "kimovil.com", "phonedb.net"]

    def _do(original_name, search_name, use_chinese):
        domains = None if use_chinese else SPEC_DOMAINS
        try:
            r = client.search(
                query=f"{search_name} specifications",
                max_results=5,
                search_depth="advanced",
                include_domains=domains,
                include_raw_content=True,
            )
            text = _format_results(r.get("results", []))
            src = "全网" if use_chinese else "限定源"
            print(f"[Search] 第1轮({search_name}, {src}): {len(text)} 字符")
            return text
        except Exception as e:
            print(f"[Search] 第1轮({search_name}) 出错: {e}")
            return ""

    all_texts = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(product_names)) as executor:
        futures = []
        for name in product_names:
            use_chinese = is_chinese_brand_product(name)
            search_name = localize_product_name_for_supplement(name) if use_chinese else normalize_product_name(name)
            futures.append(executor.submit(_do, name, search_name, use_chinese))

        for future in concurrent.futures.as_completed(futures):
            try:
                text = future.result()
                if text:
                    all_texts.append(text)
            except Exception:
                pass

    combined_text = "\n\n".join(t for t in all_texts if t)
    return {"success": bool(combined_text), "text": combined_text, "error": None}


FIELD_TO_SEARCH_TERM = {
    "release_date": "release date",
    "cpu_model": "CPU",
    "gpu_model": "GPU",
    "geekbench6": "Geekbench 6",
    "antutu_score": "AnTuTu v11",
    "dimensions": "dimensions",
    "weight": "weight",
    "screen_size": "screen",
    "camera_specs": "camera",
    "battery": "battery",
    "charging": "charging",
    "ram": "RAM",
    "storage": "storage",
}

LEGACY_FIELD_KEYS = {
    "发售时间": "release_date",
    "发布日期": "release_date",
    "芯片": "cpu_model",
    "处理器": "cpu_model",
    "Benchmark": "geekbench6",
    "Geekbench 6": "geekbench6",
    "跑分": "geekbench6",
    "安兔兔": "antutu_score",
    "AnTuTu": "antutu_score",
    "手机尺寸": "dimensions",
    "尺寸": "dimensions",
    "重量": "weight",
    "屏幕": "screen_size",
    "显示": "screen_size",
    "摄像头": "camera_specs",
    "相机": "camera_specs",
    "电池": "battery",
    "电池容量": "battery",
    "充电": "charging",
    "内存": "ram",
    "存储": "storage",
    "操作系统": "os",
}


# 需要单独专搜的字段（Geekbench 和 AnTuTu）
# CPU/GPU 不单独搜，因为 Geekbench/AnTuTu 搜索结果通常会带 CPU 信息
# 如果 Geekbench/AnTuTu 搜完后 CPU/GPU 还是缺，并入拼词搜
SINGLE_SEARCH_FIELDS = {"geekbench6", "antutu_score"}


def _build_supplement_query(product_name: str, fields: list[str]) -> str:
    """构建补搜 query：产品名 + 字段搜索词，简洁拼接。"""
    use_chinese = is_chinese_brand_product(product_name)
    search_name = localize_product_name_for_supplement(product_name) if use_chinese else normalize_product_name(product_name)
    terms = []
    for f in fields:
        term = FIELD_TO_CN_SEARCH_TERM.get(f) if use_chinese else FIELD_TO_SEARCH_TERM.get(f, f)
        terms.append(term)
    return f"{search_name} {' '.join(terms)}"


def search_missing_fields(product_names: list[str], missing_fields: list[str]) -> dict:
    """补查缺失字段（并发）：
    - geekbench6 / antutu：单独搜（搜索结果通常会带 CPU 信息）
    - 其余字段：每 3 个一组拼一个 query × 每个产品
    """
    import concurrent.futures

    client = get_tavily_client()
    if not client:
        return {"success": False, "error": "Tavily API Key 未配置", "text": ""}

    # 规范化字段名
    canonical_fields = []
    for field in missing_fields:
        canonical = LEGACY_FIELD_KEYS.get(field, field)
        if canonical not in canonical_fields:
            canonical_fields.append(canonical)

    # 分离单独搜和拼词搜
    single_fields = [f for f in canonical_fields if f in SINGLE_SEARCH_FIELDS]
    group_fields = [f for f in canonical_fields if f not in SINGLE_SEARCH_FIELDS]

    tasks = []

    # 单独搜的字段：每个字段×每个产品
    for field in single_fields:
        for name in product_names:
            query = _build_supplement_query(name, [field])
            tasks.append((query, f"补搜({name}, {field})"))

    # 拼词搜的字段：每 3 个一组×每个产品
    for i in range(0, len(group_fields), 3):
        chunk = group_fields[i:i + 3]
        for name in product_names:
            query = _build_supplement_query(name, chunk)
            tasks.append((query, f"补搜({name}, {chunk})"))

    if not tasks:
        return {"success": False, "text": "", "error": None}

    def _do(task):
        query, label = task
        try:
            r = client.search(query=query, max_results=5, search_depth="advanced", include_raw_content=True)
            text = _format_results(r.get("results", []))
            print(f"[Search] {label}: {len(text)} 字符")
            return text
        except Exception as e:
            print(f"[Search] {label} 出错: {e}")
            return ""

    all_texts = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(_do, task) for task in tasks]
        for future in concurrent.futures.as_completed(futures):
            try:
                text = future.result()
                if text:
                    all_texts.append(text)
            except Exception:
                pass

    combined_text = "\n\n".join(t for t in all_texts if t)
    return {"success": bool(combined_text), "text": combined_text, "error": None}


def search_product_missing_field_groups(product_missing_fields: dict[str, list[str]]) -> dict:
    """数据库缺口补搜（并发）：
    - geekbench6 / antutu / cpu / gpu：每个字段单独搜
    - 其余字段：每 3 个一组拼一个 query
    - 所有产品一视同仁，全部并发
    """
    import concurrent.futures

    client = get_tavily_client()
    if not client:
        return {"success": False, "error": "Tavily API Key 未配置", "text": ""}

    tasks = []  # (query, product_name, label)

    for product_name, fields in product_missing_fields.items():
        canonical_fields = []
        for field in fields:
            canonical = LEGACY_FIELD_KEYS.get(field, field)
            if canonical not in canonical_fields:
                canonical_fields.append(canonical)

        single = [f for f in canonical_fields if f in SINGLE_SEARCH_FIELDS]
        group = [f for f in canonical_fields if f not in SINGLE_SEARCH_FIELDS]

        for field in single:
            query = _build_supplement_query(product_name, [field])
            tasks.append((query, product_name, f"缺口({product_name}, {field})"))

        for i in range(0, len(group), 3):
            chunk = group[i:i + 3]
            query = _build_supplement_query(product_name, chunk)
            tasks.append((query, product_name, f"缺口({product_name}, {chunk})"))

    if not tasks:
        return {"success": False, "text": "", "by_product": {}, "error": None}

    def _do(task):
        query, product_name, label = task
        try:
            r = client.search(query=query, max_results=5, search_depth="advanced", include_raw_content=True)
            text = _format_results(r.get("results", []))
            print(f"[Search] {label}: {len(text)} 字符")
            return (product_name, text)
        except Exception as e:
            print(f"[Search] {label} 出错: {e}")
            return (product_name, "")

    all_texts = []
    by_product_texts = {name: [] for name in product_missing_fields}

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(_do, task) for task in tasks]
        for future in concurrent.futures.as_completed(futures):
            try:
                product_name, text = future.result()
                if text:
                    all_texts.append(text)
                    by_product_texts[product_name].append(text)
            except Exception:
                pass

    by_product = {name: "\n\n".join(t for t in texts if t) for name, texts in by_product_texts.items()}
    combined_text = "\n\n".join(t for t in all_texts if t)
    return {"success": bool(combined_text), "text": combined_text, "by_product": by_product, "error": None}


# 单条搜索结果的正文上限。Tavily advanced + include_raw_content 会把整页 markdown
# 返回回来，单页动辄十几万字符；不截断的话主对比 prompt 会被撑到 45 万字符。
# 需要更完整的正文时用环境变量调大，不要在调用处再硬编码。
MAX_CHARS_PER_RESULT = int(os.getenv("P3F_MAX_CHARS_PER_RESULT", "6000"))


def _format_results(results: list) -> str:
    if not results:
        return ""
    formatted = []
    for r in results:
        title = r.get("title", "")
        content = r.get("raw_content") or r.get("content", "")
        if len(content) > MAX_CHARS_PER_RESULT:
            content = content[:MAX_CHARS_PER_RESULT] + "\n…（正文已截断）"
        url = r.get("url", "")
        formatted.append(f"[{title}]({url})\n{content}")
    return "\n\n---\n\n".join(formatted)
