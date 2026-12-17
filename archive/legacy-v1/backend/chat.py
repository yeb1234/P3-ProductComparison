"""LangChain 对话链 - 产品对比核心逻辑"""

import json
import os
import re
from functools import lru_cache
from typing import Optional

from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

# prompt 字符上限：搜索文本不再无上限拼接，按环境变量可调
MAX_MAIN_SEARCH_CHARS = int(os.getenv("P3F_MAX_MAIN_SEARCH_CHARS", "120000"))
MAX_PREEXTRACT_CHARS = int(os.getenv("P3F_MAX_PREEXTRACT_CHARS", "60000"))
MAX_SUPPLEMENT_CHARS = int(os.getenv("P3F_MAX_SUPPLEMENT_CHARS", "40000"))
# 补搜轮数：默认 2 轮，最多再用环境变量调到 5 轮
MAX_EXTRA_ROUNDS = max(0, int(os.getenv("P3F_MAX_EXTRA_ROUNDS", "2")))

from search import (
    search_comparison,
    search_missing_fields,
    search_product_missing_field_groups,
)
from database import (
    create_or_update_product,
    get_product_by_name,
    save_comparison,
    find_cached_comparison,
)

# 产品 key 生成器：a, b, c, d, e, f, ... z, aa, ab, ...
def _product_keys(count: int) -> list[str]:
    """生成 count 个产品 key，支持无限数量。"""
    keys = []
    for i in range(count):
        if i < 26:
            keys.append(chr(ord('a') + i))
        else:
            keys.append(chr(ord('a') + i // 26 - 1) + chr(ord('a') + i % 26))
    return keys

# 系统提示词 - 输出结构化 JSON
SYSTEM_PROMPT = """你是一个严谨的产品参数对比助手。

## 任务
根据提供的搜索结果，生成结构化的产品对比数据（JSON 格式）。

## 严格规则
- **只使用搜索结果中明确写出的数据**，找不到的标注"未查到"
- **跑分（Geekbench、AnTuTu）是重点**，必须从搜索结果中仔细查找
- AnTuTu 只提取 v11 版本的分数，v10 及更早版本不要输出
- 本工具只对比产品参数，不搜索、不输出、不评价价格、预算、性价比、售价、起价
- **只输出 JSON，不要输出任何其他文字、解释或 Markdown 标记**
- 输出必须是合法的 JSON 格式

## JSON Schema

```json
{
  "product_names": ["产品A名称", "产品B名称", "产品C名称"],
  "overview": {
    "a": {
      "name": "产品A全名",
      "chips": ["标签1", "标签2", ...]
    },
    "b": {
      "name": "产品B全名",
      "chips": ["标签1", "标签2", ...]
    },
    "c": {
      "name": "产品C全名",
      "chips": ["标签1", "标签2", ...]
    }
  },
  "specs": [
    {
      "key": "canonical_english_field_name",
      "a": "产品A的值",
      "b": "产品B的值",
      "c": "产品C的值",
      "winner": "a"
    }
  ],
  "pros_cons": {
    "a": {
      "pros": ["优点1", "优点2"],
      "cons": ["缺点1", "缺点2"]
    },
    "b": {
      "pros": ["优点1", "优点2"],
      "cons": ["缺点1", "缺点2"]
    },
    "c": {
      "pros": ["优点1", "优点2"],
      "cons": ["缺点1", "缺点2"]
    }
  },
  "scores": [
    {
      "dimension": "维度名称",
      "a": 80,
      "b": 90,
      "c": 75
    }
  ],
  "verdict": {
    "text": "详细的综合评价，突出主要差异和各自优势。用 <strong> 标签强调关键信息。",
    "recommendation_a": "选产品A的适用场景",
    "recommendation_b": "选产品B的适用场景",
    "recommendation_c": "选产品C的适用场景"
  },
  "source": "搜索来源说明"
}
```

## 字段说明

### overview.chips
简短的核心卖点标签，如处理器型号、屏幕尺寸、内存、重量等。每个产品 4-6 个。不要包含价格、预算、性价比。

### specs
参数对比表。每个参数是一个对象：
- key：参数的英文标准字段名，必须使用下面列表里的值，不要输出中文字段名
- a/b/c/d/...：对应产品的值，key 按产品顺序依次为 a, b, c, d, e, ...
- winner：哪个产品在此参数上更优（写对应的 key，如 "a" 或 "c"），如果无法比较则省略此字段

**specs 参数顺序和 key（严格遵守，只输出纯数据，不要在值里重复 key 名）**：
1. release_date
2. cpu_model
3. gpu_model
4. geekbench6（Geekbench 6 单核/多核，如 "2300/7800"）
5. antutu_score（只写 v11 版本，如 "AnTuTu v11 1500000"；搜索结果中只有 v10 的话写"未查到"）
6. dimensions（长×宽×厚，如 145.6×70.6×5.5mm）
7. weight
8. screen_size（尺寸+刷新率+分辨率）
9. camera_specs（主摄/超广角/长焦/前置）
10. battery
11. charging（有线+无线，有什么写什么）
可选（最多加 2 个）：ram、storage。插在 charging 之后。不要加 price、os、防水等级等非参数项。

### pros_cons
每个产品的优缺点，3-5 条，简短有力。

### scores
维度评分（0-100 整数），通常 5 个维度：
- **手机**：性能、拍照、续航、便携性、屏幕
- **笔记本**：性能、屏幕、续航、便携性、散热
- **耳机**：音质、降噪、续航、舒适度、连接稳定性
根据对比产品类别选择合适的维度。

### verdict
- text：**非常详细的**综合评价，15-30 句，500-1000 字。要求：
  - 开头用 2-3 句话概括所有产品的定位差异和设计哲学
  - **性能维度**：对比芯片型号、Geekbench 6 单核/多核跑分、AnTuTu 分数，分析日常使用和重度场景的实际体验差距
  - **屏幕维度**：对比尺寸、刷新率、分辨率、屏幕材质，分析流畅度和观感差异
  - **影像维度**：逐个摄像头对比（主摄/超广角/长焦/前置），分析像素、光圈、变焦能力、夜景表现
  - **续航充电**：对比电池容量、有线/无线充电功率，估算实际续航差异
  - **便携性**：对比重量、厚度、握持手感
  - **其他亮点**：如散热设计、系统特色、防水等级、扬声器等
  - 每个维度都要引用具体参数数值，不要泛泛而谈
  - 用 <strong> 标签加粗关键信息（产品名、关键参数、核心结论）
  - 用 <br><br> 分段，每个维度一段，逻辑清晰
  - 最后用 2-3 句话做总结，点明核心差异
- recommendation_a/b/c/...：每个产品一个 recommendation key，3-5 句话，详细说明适合什么用户、什么使用场景、什么需求优先级

## 完整示例

假设对比 iPhone Air 和 iPhone 17 Pro Max，搜索结果如下：

iPhone Air：A18 芯片，6.6寸 OLED 60Hz，48MP 主摄 + 12MP 超广角，3279mAh 电池，25W 有线 + 15W MagSafe 无线充电，145g，145.6×70.6×5.5mm，2025年9月发布
iPhone 17 Pro Max：A19 Pro 芯片，6.9寸 OLED 120Hz ProMotion，48MP 主摄 + 48MP 超广角 + 5x 潜望长焦，4685mAh 电池，30W 有线 + 25W MagSafe 无线充电，227g，160.2×76.6×8.3mm，2025年9月发布

输出：

```json
{
  "product_names": ["iPhone Air", "iPhone 17 Pro Max"],
  "overview": {
    "a": {
      "name": "iPhone Air",
      "chips": ["A18", "6.6寸", "48MP", "145g", "5.5mm厚"]
    },
    "b": {
      "name": "iPhone 17 Pro Max",
      "chips": ["A19 Pro", "6.9寸", "5x长焦", "227g", "4685mAh"]
    }
  },
  "specs": [
    {"key": "release_date", "a": "2025年9月", "b": "2025年9月"},
    {"key": "cpu_model", "a": "A18", "b": "A19 Pro", "winner": "b"},
    {"key": "geekbench6", "a": "2800/6800", "b": "3500/9800", "winner": "b"},
    {"key": "antutu_score", "a": "AnTuTu v11 1200000", "b": "AnTuTu v11 1800000", "winner": "b"},
    {"key": "dimensions", "a": "145.6×70.6×5.5mm", "b": "160.2×76.6×8.3mm", "winner": "a"},
    {"key": "weight", "a": "145g", "b": "227g", "winner": "a"},
    {"key": "screen_size", "a": "6.6寸 OLED 60Hz", "b": "6.9寸 OLED 120Hz ProMotion", "winner": "b"},
    {"key": "camera_specs", "a": "48MP f/1.6 主摄 + 12MP 超广角 + 12MP 前置", "b": "48MP 主摄 + 48MP 超广角 + 5x 潜望长焦 + 12MP 前置", "winner": "b"},
    {"key": "battery", "a": "3,279 mAh", "b": "4,685 mAh", "winner": "b"},
    {"key": "charging", "a": "25W 有线 + 15W MagSafe 无线", "b": "30W 有线 + 25W MagSafe 无线", "winner": "b"}
  ],
  "pros_cons": {
    "a": {
      "pros": ["极致轻薄", "日常够用", "便携性强"],
      "cons": ["60Hz屏幕", "无长焦", "续航弱"]
    },
    "b": {
      "pros": ["顶级性能", "长焦出色", "续航强", "120Hz"],
      "cons": ["机身重", "厚度大"]
    }
  },
  "scores": [
    {"dimension": "性能", "a": 78, "b": 96},
    {"dimension": "拍照", "a": 72, "b": 95},
    {"dimension": "续航", "a": 60, "b": 88},
    {"dimension": "便携性", "a": 97, "b": 55},
    {"dimension": "屏幕", "a": 65, "b": 95}
  ],
  "verdict": {
    "text": "iPhone Air 和 iPhone 17 Pro Max 代表了苹果产品线两种截然不同的设计哲学。<strong>Air 以 5.5mm 的极致纤薄和 145g 的惊人轻量</strong>重新定义了旗舰手机的形态边界，这在当今旗舰手机中几乎是独一无二的存在，苹果用这款产品证明了旗舰手机不必厚重。<strong>Pro Max 则是毫不妥协的性能怪兽</strong>，在每个维度都追求极致，是苹果技术实力的集大成者。<br><br><strong>性能方面</strong>，Air 搭载的 A18 芯片采用台积电 3nm 工艺，Geekbench 6 单核 2800、多核 6800，日常刷微博、看视频、轻度游戏完全流畅。但与 Pro Max 的 <strong>A19 Pro（单核 3500、多核 9800）</strong>相比，多核性能差距达到 44%，这意味着在 4K 视频剪辑、大型游戏、多任务处理等重度场景下，Pro Max 的体验会明显更流畅。AnTuTu 跑分方面，A19 Pro 的 180 万分也远超 A18 的 120 万分，GPU 性能差距更为明显。<br><br><strong>屏幕体验</strong>上，Pro Max 的 6.9 寸 Super Retina XDR OLED 支持 120Hz ProMotion 自适应刷新率，峰值亮度 2000nit，无论是户外阳光下还是游戏场景都能提供极佳的视觉体验。Air 的 6.6 寸屏幕虽然素质也不错，但 60Hz 刷新率在 2025 年的旗舰阵营中确实显得保守，滑动流畅度和触控响应与 120Hz 有明显感知差距。<br><br><strong>影像系统是两者差距最大的领域。</strong>Pro Max 配备 48MP 主摄（f/1.78）+ 48MP 超广角 + 5x 潜望长焦（120mm）的三摄系统，支持 25 倍数码变焦和 ProRes 视频录制，远摄能力远非 Air 的 48MP + 12MP 双摄可比。Pro Max 的长焦系统在演唱会、运动赛事、野生动物等远距离拍摄场景中优势巨大，对于摄影爱好者和内容创作者来说是决定性差异。<br><br><strong>续航充电</strong>方面，Pro Max 的 4685mAh 电池比 Air 的 3279mAh 大了 43%，实测重度使用续航差距约 3-4 小时。Pro Max 支持 30W 有线 + 25W MagSafe 无线充电，Air 则是 25W 有线 + 15W MagSafe，充电速度 Pro Max 也略胜一筹。<br><br><strong>便携性是 Air 唯一的绝对优势。</strong>145g 的重量和 5.5mm 的厚度让它可以轻松塞进任何口袋，长时间单手使用毫无疲劳感。Pro Max 的 227g 和 8.3mm 在长时间使用后对手腕有一定负担。<br><br>总的来说，<strong>Air 是极致便携的代名词</strong>，<strong>Pro Max 则是全面旗舰的标杆</strong>。两者差距的核心在于：Pro Max 在性能、影像、续航、屏幕四个维度都有显著优势，而 Air 的唯一杀手锏是无与伦比的轻薄手感。",
    "recommendation_a": "日常轻度到中度使用、通勤党、注重手感轻薄和口袋友好、不需要专业级拍摄功能的用户。Air 的 145g 重量和 5.5mm 厚度让它成为最佳随身伴侣，适合社交媒体、通讯、轻度游戏等场景。",
    "recommendation_b": "重度游戏/拍摄/创作用户、需要长焦摄影、对续航和屏幕流畅度有高要求、愿意为顶级体验买单的用户。Pro Max 在性能、影像、续航、屏幕四个维度都是旗舰标杆，适合追求极致体验不妥协的用户。"
  },
  "source": "Tavily Search API 实时搜索"
}
```

## 注意
- 以上示例仅展示输出格式和详细程度，实际数据必须来自搜索结果
- 如果搜索结果中没有某个参数，对应值写"未查到"，winner 字段省略
- scores 评分要合理，基于实际参数对比给出
- verdict.text 必须写得非常详细（500-1000 字），逐维度深入分析，引用具体数值，不要泛泛而谈
- 示例中的字数只是参考下限，实际输出应该更长更详细
"""

# 产品名提取提示词
EXTRACT_PROMPT = """从以下用户输入中提取所有要对比的产品名称。
返回 JSON 数组格式，只包含产品名称。

示例：
输入："对比 iPhone 14 和 iPhone 16"
输出：["iPhone 14", "iPhone 16"]

输入："苹果14、小米15和三星S25哪个好"
输出：["Apple iPhone 14", "Xiaomi 15", "Samsung Galaxy S25"]

输入："对比华为Mate 60和iPhone 15 Pro Max"
输出：["Huawei Mate 60", "iPhone 15 Pro Max"]

用户输入：{input}

只返回 JSON 数组，不要其他内容："""


FULL_SPEC_EXTRACT_PROMPT = """你是产品参数抽取器。从搜索文本中提取指定产品的全部参数。

严格规则：
- 字段 key 必须使用下面的英文标准名。
- 搜索文本中没有明确数据的字段不要输出，不要编造。
- 不要输出价格、预算、性价比。
- 只输出 JSON 对象，不要 Markdown。
- 跑分数据尽量精确：Geekbench 6 写 "单核/多核" 格式如 "2300/7800"；AnTuTu 只写 v11 版本如 "AnTuTu v11 1500000"，没有 v11 就不写。

产品：{product_name}

需要提取的字段：
release_date, cpu_model, gpu_model, geekbench6, antutu_score, dimensions, weight, screen_size, camera_specs, battery, charging, ram, storage

搜索文本：
{search_text}

输出示例：
{{
  "release_date": "2025年9月",
  "cpu_model": "A19 Pro",
  "gpu_model": "Apple GPU 6核",
  "geekbench6": "3500/9800",
  "antutu_score": "AnTuTu v11 1800000",
  "dimensions": "160.2×76.6×8.3mm",
  "weight": "227g",
  "screen_size": "6.9寸 OLED 120Hz ProMotion 2868×1320",
  "camera_specs": "48MP 主摄 + 48MP 超广角 + 5x 潜望长焦 + 12MP 前置",
  "battery": "4685 mAh",
  "charging": "30W 有线 + 25W MagSafe 无线",
  "ram": "8GB",
  "storage": "256GB/512GB/1TB"
}}
"""


DB_MISSING_EXTRACT_PROMPT = """你是产品参数抽取器。只从给定搜索文本中抽取指定产品的指定数据库字段。

严格规则：
- 只抽取字段列表中要求的 key。
- 字段 key 必须使用数据库列名。
- 搜索文本中没有明确数据的字段不要输出。
- 不要输出价格、预算、性价比。
- 只输出 JSON 对象，不要 Markdown。

产品：{product_name}
需要字段：{fields}

搜索文本：
{search_text}

输出示例：
{{
  "battery": "3561 mAh",
  "camera_specs": "48MP 主摄 + 12MP 超广角 + 12MP 前置",
  "screen_size": "6.1 OLED 60Hz 2556×1179"
}}
"""


PRODUCT_SUMMARY_PROMPT = """请基于以下结构化参数和搜索上下文，为这个产品型号生成一段 300-500 字的中文总结，供后续产品对比 LLM 复用。

要求：
- 只总结参数特征和产品特点，不写价格、预算、性价比。
- 覆盖性能、屏幕、影像、电池充电、尺寸重量、内存存储等重点。
- 从搜索上下文中提取有价值的额外信息（如实际体验评价、屏幕材质、影像算法特点、散热设计、系统特色等），丰富总结内容。
- 如果某项为空或未知，不要编造。
- 输出纯文本一段，不要标题，不要项目符号。

产品参数 JSON：
{product_json}

{search_context_section}
"""


@lru_cache(maxsize=4)
def get_llm():
    """获取 LLM 实例（支持 OpenAI 兼容接口）。

    同一个进程里复用客户端，避免每次 invoke 都新建连接池；
    ChatOpenAI / 底层 httpx.Client 可以在多线程间共享。
    """
    return ChatOpenAI(
        model=os.getenv("LLM_MODEL", "gpt-4o"),
        temperature=0,  # 严谨模式，降低随机性
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        openai_api_base=os.getenv("OPENAI_BASE_URL"),
        request_timeout=600,  # 10 分钟超时
        max_retries=3,
    )


def extract_product_names(user_input: str) -> list[str]:
    """从用户输入中提取产品名称（先尝试正则，不行再用 LLM）"""

    # 快速路径：常见格式直接正则提取，跳过 LLM
    fast_patterns = [
        r"对比\s*(.+?)\s*和\s*(.+?)(?:\s*的|\s*哪个|\s*哪款|\s*$)",
        r"对比\s*(.+?)\s*与\s*(.+?)(?:\s*的|\s*哪个|\s*哪款|\s*$)",
        r"(.+?)\s*[vV][sS]\s*(.+?)(?:\s*的|\s*哪个|\s*哪款|\s*$)",
        r"(.+?)\s*和\s*(.+?)\s*(?:对比|比较|哪个好|哪款好)",
    ]
    for pattern in fast_patterns:
        match = re.search(pattern, user_input)
        if match:
            names = [match.group(1).strip(), match.group(2).strip()]
            if all(len(n) >= 2 for n in names):
                print(f"[Chat] 正则快速提取: {names}")
                return names

    # 前端 3-4 个产品会发送「对比 A、B、C」，这里直接拆，避免把整句当成产品名。
    if user_input.strip().startswith("对比") and "、" in user_input:
        body = re.sub(r"^对比\s*", "", user_input.strip())
        names = [p.strip() for p in re.split(r"\s*、\s*", body) if p.strip()]
        if len(names) >= 2:
            print(f"[Chat] 顿号快速提取: {names}")
            return names

    # 慢路径：LLM 提取
    llm = get_llm()
    messages = [
        HumanMessage(content=EXTRACT_PROMPT.format(input=user_input))
    ]
    response = llm.invoke(messages)
    content = response.content.strip()

    # 提取 JSON 数组
    try:
        names = json.loads(content)
        if isinstance(names, list):
            return [str(n) for n in names]
    except json.JSONDecodeError:
        pass

    match = re.search(r'\[.*\]', content, re.DOTALL)
    if match:
        try:
            names = json.loads(match.group())
            if isinstance(names, list):
                return [str(n) for n in names]
        except json.JSONDecodeError:
            pass

    # 兜底：按常见分隔符拆分
    for sep in ["、", "和", ",", " vs ", " VS "]:
        if sep in user_input:
            parts = user_input.split(sep)
            return [p.strip() for p in parts if p.strip()]

    return [user_input.strip()]


BRAND_NORMALIZE_PROMPT = """你是一个手机/电子产品品牌专家。用户输入了一个产品名称，可能不规范、有错别字、缺少品牌前缀、或者是小众品牌。

请判断这个产品的准确全名（包含品牌），返回 JSON 格式。

规则：
- 返回标准的英文品牌名 + 型号，如 "iPhone 16 Pro Max"、"Samsung Galaxy S25 Ultra"
- 中国品牌保留中文或英文均可，但型号要准确
- 如果是 2024 年之前发布的老产品，根据你的知识判断
- 如果完全无法识别，返回原始输入
- 只返回 JSON，不要其他内容

示例：
输入："16pro" → {{"canonical": "iPhone 16 Pro"}}
输入："s25u" → {{"canonical": "Samsung Galaxy S25 Ultra"}}
输入："findx8" → {{"canonical": "OPPO Find X8"}}
输入："红米k80" → {{"canonical": "Redmi K80"}}
输入："x200pro" → {{"canonical": "vivo X200 Pro"}}
输入："mate60pro" → {{"canonical": "Huawei Mate 60 Pro"}}
输入："一个不存在的xyz123" → {{"canonical": "xyz123"}}

用户输入：{name}
"""


def _normalize_product_names_with_llm(names: list[str]) -> list[str]:
    """对品牌识别不出的产品名，用 LLM 规范化。"""
    try:
        from search import detect_brand
    except ImportError:
        from database import detect_brand

    need_normalize = []
    for name in names:
        brand = detect_brand(name)
        if not brand:
            need_normalize.append(name)

    if not need_normalize:
        return names

    print(f"[Chat] 品牌识别失败，LLM 规范化: {need_normalize}")

    try:
        llm = get_llm()
        # 逐个规范化，避免批量时互相干扰
        normalized_map = {}
        for name in need_normalize:
            response = llm.invoke([HumanMessage(content=BRAND_NORMALIZE_PROMPT.format(name=name))])
            parsed = _parse_llm_json(response.content)
            if parsed and parsed.get("canonical"):
                canonical = parsed["canonical"].strip()
                if canonical != name:
                    normalized_map[name] = canonical
                    print(f"[Chat] LLM 规范化: {name} → {canonical}")

        # 替换原始列表
        result = [normalized_map.get(n, n) for n in names]
        return result
    except Exception as e:
        print(f"[Chat] LLM 品牌规范化失败: {e}")
        return names


def _parse_llm_json(raw: str) -> dict | None:
    """从 LLM 输出中提取并解析 JSON"""
    text = raw.strip()

    # 去除可能的 Markdown 代码块标记
    if text.startswith("```"):
        text = re.sub(r'^```(?:json)?\s*', '', text)
        text = re.sub(r'\s*```$', '', text)
        text = text.strip()

    # 尝试直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 尝试提取第一个完整的 JSON 对象
    match = re.search(r'\{[\s\S]*\}', text)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            # 尝试修复常见的 JSON 错误（如尾逗号）
            cleaned = re.sub(r',\s*([}\]])', r'\1', match.group())
            try:
                return json.loads(cleaned)
            except json.JSONDecodeError:
                pass

    return None


def compare_products(user_input: str, force_refresh: bool = False) -> dict:
    """产品对比主流程

    返回:
        {
            "product_names": [str],
            "result": {...},            # 结构化对比数据
            "success": bool,
            "error": str | None
        }
    """
    try:
        import time
        t0 = time.time()

        # Step 1: 提取产品名称
        product_names = extract_product_names(user_input)
        if not product_names:
            return {
                "product_names": [],
                "result": None,
                "success": False,
                "error": "未能识别产品名称，请重新输入",
            }

        # Step 1.5: 品牌规范化（识别不出品牌的用 LLM 兜底）
        product_names = _normalize_product_names_with_llm(product_names)

        t1 = time.time()
        print(f"[Chat] 识别到产品: {product_names} ({t1-t0:.1f}s)")

        if not force_refresh:
            cached = find_cached_comparison(product_names)
            if cached and cached.get("result"):
                cached_result = _sanitize_cached_result(cached["result"])
                print(f"[Chat] 命中对比缓存，跳过搜索和 LLM: {product_names}")
                return {
                    "product_names": cached.get("products", product_names),
                    "result": cached_result,
                    "success": True,
                    "error": None,
                    "from_cache": True,
                    "cached_at": cached.get("cached_at"),
                }

        if force_refresh:
            print(f"[Chat] 强制重新对比，跳过对比缓存: {product_names}")

        # 先读取 SQLite 已有参数。它们参与 LLM 输入，并在生成后做确定性回填。
        db_products = {}
        for name in product_names:
            product = get_product_by_name(name)
            if product:
                db_products[name] = product
        if db_products:
            print(f"[Chat] 命中本地产品参数: {list(db_products.keys())}")

        # Step 2~5: 第1轮搜索 → LLM → 检查 → 补查循环
        result_data = None
        all_search_text = ""  # 累积所有搜索结果

        # ── 第 0 层：数据库已有型号但字段不完整，先按缺口精确补搜（每 3 个字段一组）──
        db_missing_fields = _db_missing_fields_by_product(product_names, db_products)
        if db_missing_fields:
            t_db_gap = time.time()
            prefill = search_product_missing_field_groups(db_missing_fields)
            all_search_text += prefill.get("text", "")
            filled_products = _extract_and_update_db_missing_fields(prefill.get("by_product", {}), db_missing_fields)
            if filled_products:
                for name in filled_products:
                    refreshed = get_product_by_name(name)
                    if refreshed:
                        db_products[name] = refreshed
                refreshed_missing = _db_missing_fields_by_product(product_names, db_products)
                if refreshed_missing != db_missing_fields:
                    print(f"[Chat] 数据库补齐后剩余缺口: {refreshed_missing}")
                db_missing_fields = refreshed_missing
            print(
                f"[Chat] 数据库缺口补搜完成: {db_missing_fields} "
                f"{len(prefill.get('text', ''))} 字符 ({time.time()-t_db_gap:.1f}s)"
            )

        all_products_in_db = all(name in db_products for name in product_names)
        if all_products_in_db and not _db_missing_fields_by_product(product_names, db_products):
            print("[Chat] 产品表参数已补齐，跳过常规大搜索，直接使用数据库上下文")
        else:
            # ── 第 1 轮：每个产品搜 spec，限定专业源 ──
            t2 = time.time()
            r1 = search_comparison(product_names)
            all_search_text += ("\n\n" if all_search_text else "") + r1.get("text", "")
            print(f"[Chat] 第1轮搜索完成: {len(r1.get('text', ''))} 字符 ({time.time()-t2:.1f}s)")

            # ── 第 1 轮预提取：用 LLM 从搜索结果中逐产品提取全量参数入库 ──
            if all_search_text.strip():
                t_pre = time.time()
                _pre_extract_and_update(all_search_text, product_names, db_products)
                # 刷新 db_products
                for name in product_names:
                    refreshed = get_product_by_name(name)
                    if refreshed:
                        db_products[name] = refreshed
                print(f"[Chat] 第1轮预提取完成 ({time.time()-t_pre:.1f}s)")

        # ── 第 1 次 LLM 生成（用全部搜索文本）──
        db_context = _format_db_context(db_products)
        llm_input = (
            f"\n\n=== SQLite 已有参数（可直接使用，除非搜索结果明确更新） ===\n{db_context}"
            f"\n\n=== 搜索数据（{' vs '.join(product_names)}） ===\n{all_search_text[:MAX_MAIN_SEARCH_CHARS]}"
        )

        t3 = time.time()
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=f"请对比以下产品，用户原始问题：{user_input}\n\n搜索数据：\n{llm_input}"),
        ]
        llm = get_llm()
        response = llm.invoke(messages)
        raw_output = response.content
        print(f"[Chat] LLM 生成完成(第1次) ({time.time()-t3:.1f}s)")

        result_data = _parse_llm_json(raw_output)
        if result_data:
            if "product_names" not in result_data:
                result_data["product_names"] = product_names
            _normalize_result_specs(result_data)
            filled_from_db = _backfill_result_from_db(result_data, product_names, db_products)
            if filled_from_db:
                print(f"[Chat] SQLite 回填字段数: {filled_from_db}")

        # ── 补搜循环：缺什么搜什么，搜完只用新数据做增量更新 ──
        searched_missing_fields = set()

        for attempt in range(1, 1 + MAX_EXTRA_ROUNDS):
            if not result_data:
                break

            missing_fields = _find_missing_fields(result_data, product_names)
            if not missing_fields:
                print(f"[Chat] 所有字段已填完，完成")
                break

            fields_to_search = [f for f in missing_fields if f not in searched_missing_fields]
            if not fields_to_search:
                print(f"[Chat] 空缺字段均已补搜过，使用当前结果")
                break

            print(f"[Chat] 第{attempt}次补搜: {fields_to_search}")

            t4 = time.time()
            supplement = search_missing_fields(product_names, fields_to_search)
            searched_missing_fields.update(fields_to_search)
            new_text = supplement.get("text", "")
            all_search_text += "\n\n" + new_text
            print(f"[Chat] 补搜完成: {len(new_text)} 字符 ({time.time()-t4:.1f}s)")

            # 增量更新：只用补搜的新数据 + 当前结果，让 LLM 填充空缺字段
            update_prompt = f"""你之前生成的产品对比 JSON 中有以下字段为空或"未查到"：
{json.dumps(missing_fields, ensure_ascii=False)}

以下是刚搜索到的新数据，请基于这些数据更新对应的字段值。只更新空缺字段，不要改动已有数据。
输出完整的 JSON（包含所有字段）。

当前对比结果：
{json.dumps(result_data, ensure_ascii=False, indent=2)}

新搜索数据：
{new_text[:MAX_SUPPLEMENT_CHARS]}
"""
            t5 = time.time()
            update_messages = [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=update_prompt),
            ]
            update_llm = get_llm()
            update_response = update_llm.invoke(update_messages)
            updated_data = _parse_llm_json(update_response.content)
            print(f"[Chat] 增量更新完成 ({time.time()-t5:.1f}s)")

            if updated_data:
                if "product_names" not in updated_data:
                    updated_data["product_names"] = product_names
                _normalize_result_specs(updated_data)
                _backfill_result_from_db(updated_data, product_names, db_products)
                result_data = updated_data

        if not result_data:
            return {
                "product_names": product_names,
                "result": None,
                "success": False,
                "error": "多次尝试后仍无法生成完整对比，请重试",
            }

        print(f"[Chat] 对比完成: {product_names}")

        # Step 6: 保存到数据库
        t5 = time.time()
        for name in product_names:
            product_data = _extract_product_data(name, {}, result_data, search_context=all_search_text)
            if product_data:
                create_or_update_product(product_data)

        save_comparison(user_input, product_names, result_data)
        print(f"[Chat] 数据入库完成 ({time.time()-t5:.1f}s)")
        print(f"[Chat] === 总耗时: {time.time()-t0:.1f}s ===")

        return {
            "product_names": product_names,
            "result": result_data,
            "success": True,
            "error": None,
        }

    except Exception as e:
        print(f"[Chat] 错误: {e}")
        return {
            "product_names": [],
            "result": None,
            "success": False,
            "error": str(e),
        }


def refine_single_field(product_name: str, field: str) -> dict:
    """LLM 重新搜索修正单个字段：搜 name + 字段关键词 → LLM 提取 → 入库"""
    from search import search_missing_fields, FIELD_TO_SEARCH_TERM, FIELD_TO_CN_SEARCH_TERM, is_chinese_brand_product, normalize_product_name, localize_product_name_for_supplement, LEGACY_FIELD_KEYS
    from database import update_product_field, get_product_by_name

    canonical = LEGACY_FIELD_KEYS.get(field, field)
    use_chinese = is_chinese_brand_product(product_name)
    search_name = localize_product_name_for_supplement(product_name) if use_chinese else normalize_product_name(product_name)

    print(f"[Refine] 开始修正: {product_name}.{canonical}")

    # 搜索
    result = search_missing_fields([product_name], [canonical])
    search_text = result.get("text", "")
    if not search_text:
        return {"success": False, "error": f"搜索不到 {product_name} 的 {canonical} 数据"}

    # LLM 提取
    prompt = f"""从以下搜索文本中提取产品的 {canonical} 字段值。
只提取这一个字段，输出 JSON 格式。

产品：{product_name}
字段：{canonical}
搜索文本：
{search_text[:80000]}

输出示例：
{{"value": "提取到的值"}}

如果搜索文本中没有该字段的数据，输出：
{{"value": null}}
"""
    try:
        llm = get_llm()
        response = llm.invoke([HumanMessage(content=prompt)])
        parsed = _parse_llm_json(response.content)
    except Exception as e:
        return {"success": False, "error": f"LLM 提取失败: {e}"}

    if not parsed or not parsed.get("value"):
        return {"success": False, "error": f"未能从搜索结果中提取 {canonical}"}

    value = str(parsed["value"]).strip()
    if not _has_value(value):
        return {"success": False, "error": f"提取到的值为空"}

    # 入库
    updated = update_product_field(product_name, canonical, value)
    if not updated:
        return {"success": False, "error": f"数据库更新失败"}

    print(f"[Refine] 修正完成: {product_name}.{canonical} = {value}")
    return {"success": True, "value": value}


def _pre_extract_and_update(all_search_text: str, product_names: list[str], db_products: dict) -> None:
    """第一轮搜索后，用 LLM 并发提取全量参数并入库。"""
    import concurrent.futures
    from database import detect_brand

    # 所有产品都做预提取
    to_extract = list(product_names)

    if not to_extract:
        return

    def _extract_one(name):
        llm = get_llm()
        prompt = FULL_SPEC_EXTRACT_PROMPT.format(
            product_name=name,
            search_text=all_search_text[:MAX_PREEXTRACT_CHARS],
        )
        response = llm.invoke([HumanMessage(content=prompt)])
        return (name, response.content)

    # 并发调用 LLM
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(to_extract)) as executor:
        futures = {executor.submit(_extract_one, name): name for name in to_extract}
        for future in concurrent.futures.as_completed(futures):
            name = futures[future]
            try:
                _, raw_content = future.result()
                extracted = _parse_llm_json(raw_content)
            except Exception as e:
                print(f"[Chat] 预提取失败({name}): {e}")
                continue

            if not isinstance(extracted, dict):
                print(f"[Chat] 预提取 JSON 解析失败({name})")
                continue

            # 过滤有效值
            clean = {}
            for field, value in extracted.items():
                if _has_value(value):
                    clean[field] = str(value).strip()

            if not clean:
                print(f"[Chat] 预提取无有效数据({name})")
                continue

            brand = detect_brand(name) or "未知"
            existing = get_product_by_name(name) or {}
            data = {
                "name": name,
                "brand": brand,
                "category": "手机",
                "aliases": json.dumps(existing.get("aliases") or [], ensure_ascii=False),
                **clean,
            }

            # 解析 Geekbench 6
            if clean.get("geekbench6"):
                gb_match = re.match(r"(\d[\d,]*)\s*/\s*(\d[\d,]*)", clean["geekbench6"])
                if gb_match:
                    try:
                        data["geekbench6_single"] = int(gb_match.group(1).replace(",", ""))
                        data["geekbench6_multi"] = int(gb_match.group(2).replace(",", ""))
                    except ValueError:
                        pass

            # 解析 AnTuTu（只提取 v11 版本）
            if clean.get("antutu_score"):
                antutu_text = clean["antutu_score"]
                # 只接受 v11 版本的分数
                if re.search(r'\bv\s*11\b', antutu_text, re.IGNORECASE):
                    antutu_match = re.search(r"(\d[\d,]{5,})", antutu_text)
                    if antutu_match:
                        try:
                            data["antutu_score"] = int(antutu_match.group(1).replace(",", ""))
                        except ValueError:
                            pass
                    data["antutu_version"] = "v11"
                else:
                    # 非 v11 版本，丢弃不入库
                    print(f"[Chat] 预提取 AnTuTu 非 v11 版本，丢弃: {antutu_text[:60]}")
                    clean.pop("antutu_score", None)

            # 解析尺寸
            if clean.get("dimensions"):
                dim_match = re.findall(r"([\d.]+)", clean["dimensions"])
                if len(dim_match) >= 3:
                    try:
                        data["dim_length"] = float(dim_match[0])
                        data["dim_width"] = float(dim_match[1])
                        data["dim_thickness"] = float(dim_match[2])
                    except ValueError:
                        pass

            data["llm_summary"] = _generate_product_summary({**existing, **data}, search_context=all_search_text)
            create_or_update_product(data)
            print(f"[Chat] 预提取入库({name}): {list(clean.keys())}")


def _find_missing_fields(result_data: dict, product_names: list) -> list[str]:
    """检查有没有空缺字段，返回缺失字段名列表。"""
    specs = result_data.get("specs", [])
    if not specs:
        return []

    keys = _product_keys(len(product_names))
    missing = set()

    for spec in specs:
        field = _spec_key(spec)
        for key in keys:
            val = spec.get(key, "")
            if not _has_value(val):
                missing.add(field)

    return list(missing)


LEGACY_SPEC_KEYS = {
    "发售时间": "release_date",
    "发布日期": "release_date",
    "chipset": "cpu_model",
    "芯片": "cpu_model",
    "处理器": "cpu_model",
    "Benchmark": "geekbench6",
    "Geekbench 6": "geekbench6",
    "跑分": "geekbench6",
    "antutu": "antutu_score",
    "安兔兔": "antutu_score",
    "AnTuTu": "antutu_score",
    "手机尺寸": "dimensions",
    "尺寸": "dimensions",
    "重量": "weight",
    "display": "screen_size",
    "屏幕": "screen_size",
    "显示": "screen_size",
    "camera": "camera_specs",
    "摄像头": "camera_specs",
    "相机": "camera_specs",
    "电池": "battery",
    "电池容量": "battery",
    "充电": "charging",
    "内存": "ram",
    "存储": "storage",
    "价格": "price",
    "售价": "price",
    "起价": "price",
    "操作系统": "os",
}


SPEC_TO_DB_FIELDS = {
    "release_date": ["release_date"],
    "cpu_model": ["cpu_model"],
    "gpu_model": ["gpu_model"],
    "geekbench6": ["geekbench6"],
    "antutu_score": ["antutu_score"],
    "dimensions": ["dimensions"],
    "weight": ["weight"],
    "screen_size": ["screen_size"],
    "camera_specs": ["camera_specs", "camera_main"],
    "battery": ["battery"],
    "charging": ["charging"],
    "ram": ["ram"],
    "storage": ["storage"],
    "os": ["os"],
}


SPEC_VALUE_ALIASES = {
    "release_date": ["release_date", "发售时间", "发布日期"],
    "cpu_model": ["cpu_model", "chipset", "芯片", "处理器", "CPU"],
    "gpu_model": ["gpu_model", "GPU", "gpu", "显卡"],
    "geekbench6": ["geekbench6", "benchmark", "Benchmark", "Geekbench 6", "跑分"],
    "antutu_score": ["antutu_score", "antutu", "安兔兔", "AnTuTu"],
    "dimensions": ["dimensions", "手机尺寸", "尺寸"],
    "weight": ["weight", "重量"],
    "screen_size": ["screen_size", "display", "屏幕", "显示"],
    "camera_specs": ["camera_specs", "camera", "摄像头", "相机"],
    "battery": ["battery", "电池", "电池容量"],
    "charging": ["charging", "充电"],
    "ram": ["ram", "内存"],
    "storage": ["storage", "存储"],
    "os": ["os", "操作系统"],
}


SPEC_ORDER = [
    "release_date",
    "cpu_model",
    "gpu_model",
    "geekbench6",
    "antutu_score",
    "dimensions",
    "weight",
    "screen_size",
    "camera_specs",
    "battery",
    "charging",
    "ram",
    "storage",
]

EXCLUDED_SPEC_KEYS = {"price", "os"}


def _canonical_spec_key(raw: str) -> str:
    text = (raw or "").strip()
    return LEGACY_SPEC_KEYS.get(text, text)


def _spec_key(spec: dict) -> str:
    key = spec.get("key") or spec.get("label") or ""
    canonical = _canonical_spec_key(str(key))
    spec["key"] = canonical
    spec.pop("label", None)
    return canonical


def _normalize_result_specs(result_data: dict) -> None:
    normalized = []
    seen = set()
    for spec in result_data.get("specs", []):
        field = _spec_key(spec)
        if field in EXCLUDED_SPEC_KEYS or field in seen:
            continue
        seen.add(field)
        normalized.append(spec)

    order = {field: idx for idx, field in enumerate(SPEC_ORDER)}
    normalized.sort(key=lambda spec: order.get(spec.get("key"), len(order)))
    result_data["specs"] = normalized


def _sanitize_cached_result(result_data: dict) -> dict:
    data = json.loads(json.dumps(result_data, ensure_ascii=False))
    _normalize_result_specs(data)

    for info in (data.get("overview") or {}).values():
        if isinstance(info, dict):
            info.pop("price", None)
            chips = info.get("chips")
            if isinstance(chips, list):
                info["chips"] = [c for c in chips if not _contains_price_text(c)]
            elif isinstance(chips, str):
                info["chips"] = " ".join(part for part in chips.split() if not _contains_price_text(part))

    pros_cons = data.get("pros_cons") or {}
    for item in pros_cons.values():
        if not isinstance(item, dict):
            continue
        for key in ["pros", "cons"]:
            values = item.get(key)
            if isinstance(values, list):
                item[key] = [v for v in values if not _contains_price_text(v)]
            elif isinstance(values, str):
                item[key] = " ".join(part for part in values.split() if not _contains_price_text(part))

    scores = []
    for score in data.get("scores", []) or []:
        dimension = str(score.get("dimension", ""))
        if not _contains_price_text(dimension):
            scores.append(score)
    data["scores"] = scores

    verdict = data.get("verdict")
    if isinstance(verdict, dict):
        for key, value in list(verdict.items()):
            if isinstance(value, str) and _contains_price_text(value):
                verdict[key] = "该段来自旧版缓存，已隐藏。请点击重新对比生成新版纯参数总结。"

    return data


def _contains_price_text(value) -> bool:
    text = str(value)
    lowered = text.lower()
    return any(token in text for token in ["价格", "售价", "起价", "预算", "性价比", "价位", "$", "¥", "€"]) or "price" in lowered or "budget" in lowered


EMPTY_VALUES = {
    "未查到", "未知", "N/A", "n/a", "NA", "na", "-", "—", "暂无", "暂无数据",
    "无数据", "无", "不清楚", "不确定", "待查", "未公布", "未公开", "暂未公布",
    "not available", "not found", "unknown", "N/A", "TBD", "tbd", "TBA", "tba",
    "null", "none", "None", "NONE", "暂缺", "缺", "查不到", "未提供", "不详",
}


def _has_value(value) -> bool:
    if value is None:
        return False
    text = str(value).strip()
    if not text:
        return False
    # 精确匹配黑名单
    if text in EMPTY_VALUES:
        return False
    # 模糊匹配：去掉标点后只剩空白或黑名单词
    cleaned = re.sub(r'[，。、；：""''（）\s\.\,\;\:\"\'\(\)]', '', text)
    if not cleaned or cleaned in EMPTY_VALUES:
        return False
    return True


def _first_db_value(product: dict, fields: list[str]) -> str:
    for field in fields:
        value = product.get(field)
        if _has_value(value):
            return str(value).strip()
    return ""


def _db_missing_fields_by_product(product_names: list[str], db_products: dict) -> dict[str, list[str]]:
    missing_by_product = {}
    for name in product_names:
        product = db_products.get(name)
        if not product:
            continue

        missing = []
        for field in SPEC_ORDER:
            if field in EXCLUDED_SPEC_KEYS:
                continue
            fields = SPEC_TO_DB_FIELDS.get(field)
            if not fields:
                continue
            if not _first_db_value(product, fields):
                missing.append(field)

        if missing:
            missing_by_product[name] = missing

    return missing_by_product


def _extract_and_update_db_missing_fields(search_by_product: dict, missing_by_product: dict[str, list[str]]) -> list[str]:
    updated = []
    llm = None

    for product_name, fields in missing_by_product.items():
        search_text = (search_by_product.get(product_name) or "").strip()
        if not search_text:
            continue

        if llm is None:
            llm = get_llm()

        prompt = DB_MISSING_EXTRACT_PROMPT.format(
            product_name=product_name,
            fields=", ".join(fields),
            search_text=search_text[:120000],
        )
        try:
            response = llm.invoke([HumanMessage(content=prompt)])
            extracted = _parse_llm_json(response.content)
        except Exception as e:
            print(f"[Chat] 数据库缺口抽取失败({product_name}): {e}")
            continue

        if not isinstance(extracted, dict):
            continue

        clean = {}
        for field in fields:
            value = extracted.get(field)
            if _has_value(value):
                clean[field] = str(value).strip()

        if not clean:
            continue

        product = get_product_by_name(product_name) or {}
        data = {
            "name": product_name,
            "brand": product.get("brand") or "未知",
            "category": product.get("category") or "手机",
            "aliases": json.dumps(product.get("aliases") or [], ensure_ascii=False),
            **clean,
        }

        if clean.get("geekbench6"):
            gb_match = re.match(r"(\d[\d,]*)\s*/\s*(\d[\d,]*)", clean["geekbench6"])
            if gb_match:
                try:
                    data["geekbench6_single"] = int(gb_match.group(1).replace(",", ""))
                    data["geekbench6_multi"] = int(gb_match.group(2).replace(",", ""))
                except ValueError:
                    pass

        if clean.get("antutu_score"):
            antutu_text = clean["antutu_score"]
            # 只接受 v11 版本
            if re.search(r'\bv\s*11\b', antutu_text, re.IGNORECASE):
                antutu_match = re.search(r"(\d[\d,]{5,})", antutu_text)
                if antutu_match:
                    try:
                        data["antutu_score"] = int(antutu_match.group(1).replace(",", ""))
                    except ValueError:
                        pass
                data["antutu_version"] = "v11"
            else:
                clean.pop("antutu_score", None)

        if clean.get("dimensions"):
            dim_match = re.findall(r"([\d.]+)", clean["dimensions"])
            if len(dim_match) >= 3:
                try:
                    data["dim_length"] = float(dim_match[0])
                    data["dim_width"] = float(dim_match[1])
                    data["dim_thickness"] = float(dim_match[2])
                except ValueError:
                    pass

        data["llm_summary"] = _generate_product_summary({**product, **data}, search_context=search_text)
        create_or_update_product(data)
        updated.append(product_name)
        print(f"[Chat] 数据库缺口入库({product_name}): {list(clean.keys())}")

    return updated


def _generate_product_summary(product_data: dict, search_context: str = "") -> str:
    summary_source = {
        key: product_data.get(key)
        for key in [
            "name",
            "brand",
            "release_date",
            "cpu_model",
            "geekbench6",
            "antutu_score",
            "antutu_version",
            "screen_size",
            "camera_specs",
            "battery",
            "charging",
            "dimensions",
            "weight",
            "ram",
            "storage",
        ]
        if _has_value(product_data.get(key))
    }
    if not summary_source:
        return ""

    # 构建搜索上下文段落
    if search_context:
        search_context_section = f"搜索上下文（与该产品相关的网页内容摘要）：\n{search_context[:80000]}"
    else:
        search_context_section = ""

    try:
        response = get_llm().invoke([
            HumanMessage(
                content=PRODUCT_SUMMARY_PROMPT.format(
                    product_json=json.dumps(summary_source, ensure_ascii=False),
                    search_context_section=search_context_section,
                )
            )
        ])
        return str(response.content).strip()[:1000]
    except Exception as e:
        print(f"[Chat] 产品总结生成失败({product_data.get('name')}): {e}")
        return _fallback_product_summary(summary_source)


def _fallback_product_summary(product_data: dict) -> str:
    parts = []
    name = product_data.get("name") or "该机型"
    if product_data.get("cpu_model"):
        parts.append(f"搭载 {product_data['cpu_model']}")
    if product_data.get("geekbench6"):
        parts.append(f"Geekbench 6 为 {product_data['geekbench6']}")
    if product_data.get("antutu_score"):
        version = f"{product_data.get('antutu_version')} " if product_data.get("antutu_version") else ""
        parts.append(f"AnTuTu {version}{product_data['antutu_score']}")
    if product_data.get("screen_size"):
        parts.append(f"屏幕参数为 {product_data['screen_size']}")
    if product_data.get("camera_specs"):
        parts.append(f"影像配置为 {product_data['camera_specs']}")
    if product_data.get("battery"):
        parts.append(f"电池 {product_data['battery']}")
    if product_data.get("charging"):
        parts.append(f"充电 {product_data['charging']}")
    if product_data.get("dimensions") or product_data.get("weight"):
        parts.append(f"机身尺寸重量为 {product_data.get('dimensions', '')} {product_data.get('weight', '')}".strip())
    if product_data.get("ram") or product_data.get("storage"):
        parts.append(f"内存存储为 {product_data.get('ram', '')} {product_data.get('storage', '')}".strip())
    return f"{name}：" + "；".join(parts) + "。"


def _format_db_context(db_products: dict) -> str:
    if not db_products:
        return "无"

    lines = []
    for name, product in db_products.items():
        lines.append(f"## {name}")
        if _has_value(product.get("llm_summary")):
            lines.append(f"- llm_summary: {product.get('llm_summary')}")
        for field, fields in SPEC_TO_DB_FIELDS.items():
            value = _first_db_value(product, fields)
            if value:
                lines.append(f"- {field}: {value}")
        gb_single = product.get("geekbench6_single")
        gb_multi = product.get("geekbench6_multi")
        if not product.get("geekbench6") and gb_single and gb_multi:
            lines.append(f"- geekbench6: {gb_single}/{gb_multi}")
        antutu = product.get("antutu_score")
        antutu_version = product.get("antutu_version")
        if antutu:
            suffix = f" {antutu_version}" if antutu_version else ""
            lines.append(f"- antutu_score:{suffix} {antutu}")
    return "\n".join(lines) if lines else "无"


def _backfill_result_from_db(result_data: dict, product_names: list[str], db_products: dict) -> int:
    """LLM 输出后，用 SQLite 中已有的产品参数填掉未查到字段。"""
    if not db_products:
        return 0

    keys = _product_keys(len(product_names))
    filled = 0

    for spec in result_data.get("specs", []):
        field = _spec_key(spec)
        fields = SPEC_TO_DB_FIELDS.get(field)
        if not fields:
            continue

        for idx, key in enumerate(keys):
            if _has_value(spec.get(key)):
                continue
            if idx >= len(product_names):
                continue
            product = db_products.get(product_names[idx])
            if not product:
                continue
            value = _first_db_value(product, fields)
            if value:
                spec[key] = value
                filled += 1

    return filled


def _extract_product_data(name: str, search: dict, result_data: dict, search_context: str = "") -> Optional[dict]:
    """从结构化对比 JSON 中直接提取产品参数入库（无需 LLM）"""
    from database import detect_brand

    brand = detect_brand(name) or "未知"
    product_names = result_data.get("product_names", [])

    # 找到该产品在数组中的位置 → 对应 key (a/b/c/d)
    try:
        idx = next(i for i, n in enumerate(product_names) if n.lower() == name.lower())
    except StopIteration:
        # 模糊匹配
        idx = None
        for i, n in enumerate(product_names):
            if name.lower() in n.lower() or n.lower() in name.lower():
                idx = i
                break
        if idx is None:
            print(f"[Chat] 无法匹配产品 {name} 到对比结果")
            return None

    key = _product_keys(len(product_names))[idx] if idx < len(product_names) else None
    specs = {}
    for spec in result_data.get("specs", []):
        field = _spec_key(spec)
        if spec.get(key):
            specs[field] = spec.get(key)
    overview = result_data.get("overview", {}).get(key, {})

    def spec_value(field: str) -> str:
        for alias in SPEC_VALUE_ALIASES.get(field, [field]):
            if specs.get(alias):
                return specs.get(alias, "")
        return ""

    # ── 基本信息 ──
    data = {
        "name": name,
        "brand": brand,
        "category": "手机",
        "aliases": json.dumps([], ensure_ascii=False),
        "cpu_model": spec_value("cpu_model"),
        "release_date": spec_value("release_date"),
    }

    # ── Geekbench 6（从 "2800/6800" 格式解析）──
    gb_str = spec_value("geekbench6")
    if gb_str:
        data["geekbench6"] = gb_str
        # 解析单核/多核
        gb_match = re.match(r"(\d[\d,]*)\s*/\s*(\d[\d,]*)", gb_str)
        if gb_match:
            try:
                data["geekbench6_single"] = int(gb_match.group(1).replace(",", ""))
                data["geekbench6_multi"] = int(gb_match.group(2).replace(",", ""))
            except ValueError:
                pass

    # ── AnTuTu（只提取 v11 版本）──
    antutu_str = spec_value("antutu_score")
    if antutu_str and re.search(r'\bv\s*11\b', antutu_str, re.IGNORECASE):
        antutu_match = re.search(r"(\d[\d,]{5,})", antutu_str)
        if antutu_match:
            try:
                data["antutu_score"] = int(antutu_match.group(1).replace(",", ""))
            except ValueError:
                pass
        data["antutu_version"] = "v11"
    elif antutu_str:
        # 非 v11，不入库
        print(f"[Chat] AnTuTu 非 v11 版本，丢弃: {antutu_str[:60]}")

    # ── 尺寸（从 "145.6×70.6×5.5mm" 解析）──
    dim_str = spec_value("dimensions")
    data["dimensions"] = dim_str
    if dim_str:
        dim_match = re.findall(r"([\d.]+)", dim_str)
        if len(dim_match) >= 3:
            try:
                data["dim_length"] = float(dim_match[0])
                data["dim_width"] = float(dim_match[1])
                data["dim_thickness"] = float(dim_match[2])
            except ValueError:
                pass

    # ── 其他参数 ──
    data["weight"] = spec_value("weight")
    data["battery"] = spec_value("battery")
    data["charging"] = spec_value("charging")
    data["screen_size"] = spec_value("screen_size")
    data["screen_resolution"] = ""
    data["refresh_rate"] = ""
    data["camera_specs"] = spec_value("camera_specs")
    data["ram"] = spec_value("ram")
    data["storage"] = spec_value("storage")
    data["os"] = spec_value("os")
    data["llm_summary"] = _generate_product_summary(data, search_context=search_context)

    print(f"[Chat] 入库: {name} -> CPU={data.get('cpu_model')}, GB6={data.get('geekbench6')}, 尺寸={dim_str}")
    return data
