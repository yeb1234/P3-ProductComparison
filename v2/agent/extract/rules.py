"""规则抽取：从检索结果里抠 Geekbench 6 / 3DMark / 规格。

设计：规则优先、能回抄原文（evidence_span）；LLM 只在规则抠不到时兜底，
且输出必须过同一套校验器，避免"编分数"。
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from agent.domains.base import DomainProfile
from agent.domains.electronics import SCENES
from agent.types import Fact, Source

_NUM = r"(\d{1,3}(?:,\d{3})*|\d{3,6})"      # 支持 3,793 与 3793，末尾不会带逗号

RE_GB6_SINGLE = re.compile(
    r"(?:single[\s-]?core|单核(?:性能)?)[^\S\n]*(?:score|分数|成绩|得分|分)?[^\d\n%]{0,9}"
    + _NUM + r"(?![0-9A-Za-z])", re.I)
RE_GB6_MULTI = re.compile(
    r"(?:multi[\s-]?core|多核(?:性能)?)[^\S\n]*(?:score|分数|成绩|得分|分)?[^\d\n%]{0,9}"
    + _NUM + r"(?![0-9A-Za-z])", re.I)
# "3793 Single-Core Score 21647 Multi-Core Score" 这种分数在标签前面的写法
RE_GB6_SINGLE_POST = re.compile(_NUM + r"(?![0-9A-Za-z])\s*(?:single[\s-]?core|单核)", re.I)
RE_GB6_MULTI_POST = re.compile(_NUM + r"(?![0-9A-Za-z])\s*(?:multi[\s-]?core|多核)", re.I)
RE_ANTUTU = re.compile(r"(?:安兔兔|antutu)[^\n]{0,40}?(\d{5,7})(?![0-9A-Za-z])", re.I)
RE_CORES = re.compile(r"(\d{1,3})\s*(?:cores?|核)\b", re.I)
RE_THREADS = re.compile(r"(\d{1,3})\s*(?:threads?|线程)\b", re.I)
RE_CT = re.compile(r"(\d{1,3})\s*C\s*/\s*(\d{1,3})\s*T", re.I)
RE_TDP = re.compile(r"(?:TDP|功耗|基础功耗)[^\d\n]{0,15}(\d{1,3}(?:\.\d)?)\s*(?:W|瓦)", re.I)
RE_NODE = re.compile(r"(\d{1,2}(?:\.\d)?)\s*nm\b", re.I)
RE_VRAM = re.compile(r"(?:VRAM|显存)[^\d\n]{0,10}(\d{1,2})\s*GB", re.I)
RE_VRAM2 = re.compile(r"(\d{1,2})\s*GB\s*(?:GDDR\d?\w*|HBM\d?\w*)", re.I)

_TIER_BY_HOST = {
    "geekbench.com": 1, "browser.geekbench.com": 1,
    "benchmarks.ul.com": 1, "ul.com": 1,
    "amd.com": 1, "intel.com": 1, "nvidia.com": 1, "apple.com": 1, "qualcomm.com": 1,
    "techpowerup.com": 2, "notebookcheck.net": 2, "cpu-monkey.com": 2,
    "tomshardware.com": 2, "anandtech.com": 2,
    "newegg.com": 3, "idc.com": 3, "wccftech.com": 3,
    "reddit.com": 4, "youtube.com": 4, "youtu.be": 4, "bilibili.com": 4,
}
_CONF_BY_TIER = {1: 0.95, 2: 0.85, 3: 0.7, 4: 0.55}


def tier_of(url: str) -> int:
    host = re.sub(r"^https?://", "", url or "").split("/")[0].lower()
    for key, tier in _TIER_BY_HOST.items():
        if host == key or host.endswith("." + key):
            return tier
    return 3


def to_number(raw: str) -> float | None:
    try:
        return float(str(raw).replace(",", "").replace(" ", ""))
    except (TypeError, ValueError):
        return None


def _span(text: str, start: int, end: int, width: int = 90) -> str:
    left = max(0, start - width)
    right = min(len(text), end + width)
    return re.sub(r"\s+", " ", text[left:right]).strip()


def _extract_3dmark(text: str, product_id: str, url: str, tier: int,
                    confidence: float, model_numbers: set[str],
                    retrieved_at: datetime | None = None) -> list[Fact]:
    facts: list[Fact] = []
    for scene_key, label in SCENES.items():
        for m in re.finditer(re.escape(label), text, re.I):
            # "Time Spy Extreme" / "Steel Nomad Light" 是另一个场景，不能记到基础场景
            tail = text[m.end(): m.end() + 18].lstrip().lower()
            if re.match(r"(extreme|light|unlimited|stress|benchmark loop)", tail):
                continue
            window = text[m.end(): m.end() + 70]
            seen_metrics: set[str] = set()
            for num in re.finditer(r"\d[\d,]{2,7}(?![0-9A-Za-z])", window):
                gap = window[:num.start()]
                # 分数要么紧跟场景名（≤8 个非数字字符），要么前面 12 字内出现 score/分数
                if len(gap.strip()) > 8 and not re.search(
                        r"(score|分数|得分|成绩|report|record|achiev|reach)", gap[-20:], re.I):
                    continue
                value = to_number(num.group())
                if value is None or not (300 <= value <= 60000):
                    continue
                if 2000 <= value <= 2035:            # 年份不是分数
                    continue
                if str(int(value)) in model_numbers:  # "Time Spy 5080" 里的 5080 是型号
                    continue
                metric = _metric_near(text, m.end() + num.start(), m.end() + num.end())
                if metric in seen_metrics:
                    continue
                seen_metrics.add(metric)
                facts.append(Fact(
                    product_id=product_id, field=f"bench.3dmark.{scene_key}.{metric}",
                    value_num=value, value_raw=num.group(), unit="分", method="rule",
                    confidence=confidence, tier=tier, source_url=url,
                    evidence_span=_span(text, m.start(), num.end() + m.end()),
                    extractor=f"3dmark.{scene_key}.{metric}",
                    retrieved_at=retrieved_at,
                ))
                if len(seen_metrics) >= 3:
                    break
    return facts


def _post_label_ok(text: str, pos: int, opposite: str) -> bool:
    """POST 形式的数字（分数在标签前）是否真属于后面的标签。

    "Geekbench 6 single-core 3121 multi-core 17771" 里 3121 被 MULTI_POST
    误认成多核；判断依据是：数字前 25 字出现了相反标签，且没有别的三位数。
    这样 "3793 Single-Core Score 21647 Multi-Core Score" 仍能正确取下 21647。
    """
    before = text[max(0, pos - 25):pos].lower()
    if not re.search(rf"{opposite}[\s-]?core", before):
        return True
    return bool(re.search(r"\d{3,}", before))


def _metric_near(text: str, start: int, end: int) -> str:
    """判断这个数字是综合分 / 图形分 / 处理器分。

    只看数字前面的标签，取“离数字最近”的那个：一段话里常常同时出现
    overall / Graphics / CPU 三个标签，用前后各 45 字的窗口会互相串。
    """
    before = text[max(0, start - 60):start].lower()
    labels = [
        ("graphics", r"(graphics?\s*(score)?|图形分|显卡分|gpu\s*score)"),
        ("cpu", r"(cpu\s*score|处理器分|cpu分)"),
        ("overall", r"(overall\s*(score)?|总分|综合分|3dmark\s*score)"),
    ]
    best: tuple[int, str] = (-1, "")
    for metric, pattern in labels:
        for m in re.finditer(pattern, before):
            if m.start() > best[0]:
                best = (m.start(), metric)
    if best[1]:
        return best[1]
    # 少数页面把标签写在数字后面："32642 Graphics Score"
    after = text[end:end + 20].lower()
    for metric, pattern in labels:
        if re.search(pattern, after):
            return metric
    return "overall"


def extract(sources: list[Source], product_id: str, profile: DomainProfile,
            queries: list[str] | None = None, model_name: str = "",
            variant: str = "") -> list[Fact]:
    """按 profile 里的字段规格抽事实；越界值直接丢弃（宁缺勿错）。"""
    out: list[Fact] = []
    model_numbers = set(re.findall(r"\d{3,5}", model_name or ""))
    laptop_re = re.compile(r"\b(laptop|notebook)\b|笔记本|移动版", re.I)
    desktop_re = re.compile(r"\b(desktop)\b|桌面版|台式", re.I)
    video_hosts = ("youtube.com", "youtu.be", "bilibili.com", "douyin.com", "tiktok.com")
    fetched_at = datetime.now(timezone.utc)
    for src in sources:
        # 桌面卡不要读笔记本评测页；同名不同物，TDP / 工艺会全错
        if variant == "desktop" and laptop_re.search(src.title or ""):
            continue
        # 笔记本版也不要读桌面评测页
        if variant == "laptop" and desktop_re.search(src.title or ""):
            continue
        # 视频字幕不是规格来源：数字对不上上下文，宁缺勿错
        if any(h in (src.url or "") for h in video_hosts):
            continue
        text = f"{src.title}\n{src.content}"
        tier = tier_of(src.url)
        conf = _CONF_BY_TIER.get(tier, 0.7)

        def add(field: str, raw: str, start: int, end: int, extractor: str) -> None:
            spec = profile.spec_for(field)
            value = to_number(raw)
            if not spec or value is None:
                return
            if spec.lo is not None and value < spec.lo:
                return
            if spec.hi is not None and value > spec.hi:
                return
            if variant == "desktop" and field.startswith("spec."):
                ctx = text[max(0, start - 60):end + 60]
                if re.search(r"(TGP|Max-Q|mobile|laptop|notebook)", ctx, re.I):
                    return
            out.append(Fact(product_id=product_id, field=field, value_num=value,
                            value_raw=raw, unit=spec.unit, method="rule", confidence=conf,
                            tier=tier, source_url=src.url, evidence_span=_span(text, start, end),
                            extractor=extractor, retrieved_at=fetched_at))

        def is_old_geekbench(pos: int) -> bool:
            """Geekbench 5 / Geekbench 7 都不是 GB6 口径，数字可能差一大截，宁缺勿错。"""
            context = text[max(0, pos - 80):pos].lower()
            return bool(re.search(r"geekbench\s*[57]|geekbench[57]\b|\bgb[57]\b", context))

        # 「single core 785」这种数字可能是 CPU-Z / Cinebench，不是 Geekbench 6。
        # 整个页面必须提到 Geekbench，且数字附近不能是别的基准，否则一律不收。
        page_is_gb6 = ("geekbench" in text.lower()
                       or "geekbench" in (src.title or "").lower()
                       or "geekbench.com" in (src.url or ""))

        def is_gb6(pos: int) -> bool:
            # 只看数字前面的标签：CPU-Z / Cinebench 的标签在数字前，
            # 若把后面的文字也算进来，同一段里的对比数据会误伤 Geekbench 的数字。
            before = text[max(0, pos - 90):pos].lower()
            other = re.search(r"(cpu-z|cinebench|passmark|blender|v-ray|aida64|cpu profile)", before)
            if other:
                return False
            near = text[max(0, pos - 110):pos + 70].lower()
            return page_is_gb6 or bool(re.search(r"(score|分数|得分|成绩)", near))

        if page_is_gb6:
            for m in RE_GB6_SINGLE.finditer(text):
                if not is_old_geekbench(m.start()) and is_gb6(m.start()):
                    add("bench.gb6.single", m.group(1), m.start(1), m.end(1), "gb6.single")
            for m in RE_GB6_SINGLE_POST.finditer(text):
                if not is_old_geekbench(m.start()) and is_gb6(m.start()) \
                        and _post_label_ok(text, m.start(), "multi"):
                    add("bench.gb6.single", m.group(1), m.start(1), m.end(1), "gb6.single.post")
            for m in RE_GB6_MULTI.finditer(text):
                if not is_old_geekbench(m.start()) and is_gb6(m.start()):
                    add("bench.gb6.multi", m.group(1), m.start(1), m.end(1), "gb6.multi")
            for m in RE_GB6_MULTI_POST.finditer(text):
                if not is_old_geekbench(m.start()) and is_gb6(m.start()) \
                        and _post_label_ok(text, m.start(), "single"):
                    add("bench.gb6.multi", m.group(1), m.start(1), m.end(1), "gb6.multi.post")
        for m in RE_ANTUTU.finditer(text):
            near = text[max(0, m.start() - 24):m.end() + 12].lower()
            # v12 及以上是新口径（分数整体高一截），当前 profile 没有对应字段，不能塞进 v11
            if re.search(r"(?:v|版本)\s*1[2-9]|安兔兔\s*1[2-9]|antutu\s*1[2-9]", near):
                continue
            ver = "v10" if (re.search(r"(?:v|版本)\s*10|安兔兔\s*10|antutu\s*10", near)
                             and "v11" not in near) else "v11"
            add(f"bench.antutu.{ver}", m.group(1), m.start(1), m.end(1), f"antutu.{ver}")

        m = RE_CT.search(text)
        if m:
            add("spec.cores", m.group(1), m.start(1), m.end(1), "cores")
            add("spec.threads", m.group(2), m.start(2), m.end(2), "threads")
        else:
            for m in RE_CORES.finditer(text):
                # "Zen 5 cores" / "5 核架构" 里的数字是架构代次，不是核心数
                before = text[max(0, m.start(1) - 16):m.start(1)]
                if re.search(r"(zen|generation|架构)\s*$", before, re.I):
                    continue
                add("spec.cores", m.group(1), m.start(1), m.end(1), "cores")
                break
            m = RE_THREADS.search(text)
            if m:
                add("spec.threads", m.group(1), m.start(1), m.end(1), "threads")

        for pattern, field, name in ((RE_TDP, "spec.tdp_w", "tdp"),
                                     (RE_NODE, "spec.node_nm", "node"),
                                     (RE_VRAM, "spec.vram_gb", "vram"),
                                     (RE_VRAM2, "spec.vram_gb", "vram")):
            m = pattern.search(text)
            if not m:
                continue
            if field == "spec.tdp_w":
                # "TDP points (65W, 105W, 170W)" 是档位枚举，不是这颗 U 的功耗
                tail = text[m.end(): m.end() + 30]
                if re.search(r"\s*,\s*\d+\s*W", tail) or "tdp points" in text[
                        max(0, m.start() - 20): m.end() + 20].lower():
                    continue
            add(field, m.group(1), m.start(1), m.end(1), name)

        if profile.key == "electronics":
            out.extend(_extract_3dmark(text, product_id, src.url, tier, conf, model_numbers,
                                       fetched_at))
    return out
