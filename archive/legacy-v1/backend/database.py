"""数据库操作层 - CRUD 操作"""

import json
import os
from typing import Optional
from sqlalchemy import create_engine, or_
from sqlalchemy.orm import sessionmaker, Session

from models import Base, Product, Comparison

# 数据库路径
DB_PATH = os.path.join(os.path.dirname(__file__), "products.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)


def init_db():
    """初始化数据库，创建所有表"""
    Base.metadata.create_all(engine)

    # 升级旧表结构：给 products 表加新列（已存在则跳过）
    from sqlalchemy import text
    new_columns = [
        ("geekbench6", "TEXT"),
        ("gpu_model", "TEXT"),
        ("screen_brightness", "TEXT"),
        ("charging_wired", "TEXT"),
        ("charging_wireless", "TEXT"),
        ("camera_ultra", "TEXT"),
        ("camera_tele", "TEXT"),
        ("camera_front", "TEXT"),
        ("weight", "TEXT"),
        ("dimensions", "TEXT"),
        ("dim_length", "REAL"),
        ("dim_width", "REAL"),
        ("dim_thickness", "REAL"),
        ("llm_summary", "TEXT"),
    ]
    with engine.connect() as conn:
        for col_name, col_type in new_columns:
            try:
                conn.execute(text(f"ALTER TABLE products ADD COLUMN {col_name} {col_type}"))
                conn.commit()
                print(f"[DB] 新增列: {col_name}")
            except Exception:
                pass  # 列已存在，忽略

    print(f"[DB] 数据库已初始化: {DB_PATH}")


def get_db() -> Session:
    """获取数据库会话"""
    db = SessionLocal()
    try:
        return db
    except Exception:
        db.close()
        raise


# ========== 品牌别名映射 ==========

BRAND_ALIASES = {
    "Apple": ["苹果", "apple", "iphone", "ipad", "macbook", "airpods"],
    "Xiaomi": ["小米", "xiaomi", "mi", "redmi", "红米", "poco"],
    "Samsung": ["三星", "samsung", "galaxy"],
    "Huawei": ["华为", "huawei", "pura"],
    "OPPO": ["oppo", "find x", "find n", "reno"],
    "vivo": ["vivo", "x200", "x100", "x fold", "x flip"],
    "iQOO": ["iqoo"],
    "Google": ["谷歌", "google", "pixel"],
    "OnePlus": ["一加", "oneplus", "ace"],
    "Honor": ["荣耀", "honor", "magic"],
    "Nothing": ["nothing"],
    "Motorola": ["摩托罗拉", "motorola", "moto", "razr"],
    "Sony": ["索尼", "sony", "xperia"],
    "Nokia": ["诺基亚", "nokia"],
    "Meizu": ["魅族", "meizu"],
    "Lenovo": ["联想", "lenovo"],
    "RedMagic": ["红魔", "redmagic"],
    "nubia": ["努比亚", "nubia"],
    "ZTE": ["中兴", "zte"],
    "BlackShark": ["黑鲨", "blackshark"],
    "Smartisan": ["锤子", "smartisan"],
    "TECNO": ["传音", "tecno"],
    "Coolpad": ["酷派", "coolpad"],
}

# 品牌关键词 → 标准品牌名
BRAND_KEYWORDS = {}
for brand, aliases in BRAND_ALIASES.items():
    for alias in aliases:
        BRAND_KEYWORDS[alias.lower()] = brand


def detect_brand(text: str) -> Optional[str]:
    """从文本中检测品牌"""
    text_lower = text.lower()
    for keyword, brand in BRAND_KEYWORDS.items():
        if keyword in text_lower:
            return brand
    return None


# ========== Product CRUD ==========

def update_product_field(product_name: str, field: str, value: str) -> Optional[dict]:
    """更新产品的单个字段（用户手动纠正用）"""
    # 验证字段合法
    valid_columns = {c.name for c in Product.__table__.columns}
    if field not in valid_columns:
        return None

    db = get_db()
    try:
        product = db.query(Product).filter(Product.name == product_name).first()
        if not product:
            return None
        setattr(product, field, value)
        db.commit()
        db.refresh(product)
        print(f"[DB] 手动纠正: {product_name}.{field} = {value}")
        return product.to_dict()
    finally:
        db.close()


def create_or_update_product(data: dict) -> Product:
    """创建或更新产品（按 name 匹配）"""
    db = get_db()
    try:
        existing = db.query(Product).filter(Product.name == data["name"]).first()
        if existing:
            # 更新
            for key, value in data.items():
                if key != "name" and _is_meaningful_value(value):
                    setattr(existing, key, value)
            db.commit()
            db.refresh(existing)
            print(f"[DB] 更新产品: {existing.name}")
            return existing
        else:
            # 创建
            clean_data = {
                key: value
                for key, value in data.items()
                if key in {"name", "brand", "category", "aliases"} or _is_meaningful_value(value)
            }
            product = Product(**clean_data)
            db.add(product)
            db.commit()
            db.refresh(product)
            print(f"[DB] 新增产品: {product.name}")
            return product
    finally:
        db.close()


def get_product_by_name(name: str) -> Optional[dict]:
    """按名称查询产品（支持别名和模糊匹配）"""
    db = get_db()
    try:
        # 1. 精确匹配
        product = db.query(Product).filter(Product.name == name).first()
        if product:
            return product.to_dict()

        # 2. 别名匹配
        all_products = db.query(Product).all()
        for p in all_products:
            aliases = json.loads(p.aliases) if p.aliases else []
            if name in aliases or name.lower() in [a.lower() for a in aliases]:
                return p.to_dict()

        # 3. 模糊匹配（包含关系）
        product = db.query(Product).filter(
            or_(
                Product.name.ilike(f"%{name}%"),
                Product.aliases.ilike(f"%{name}%"),
            )
        ).first()
        if product:
            return product.to_dict()

        # 4. 品牌 + 型号部分匹配
        brand = detect_brand(name)
        if brand:
            # 提取型号部分
            model_part = name
            for keyword in BRAND_KEYWORDS:
                model_part = model_part.lower().replace(keyword, "").strip()
            product = db.query(Product).filter(
                Product.brand == brand,
                Product.name.ilike(f"%{model_part}%"),
            ).first()
            if product:
                return product.to_dict()

        return None
    finally:
        db.close()


def list_products(brand: Optional[str] = None, category: Optional[str] = None) -> list:
    """列出产品"""
    db = get_db()
    try:
        query = db.query(Product)
        if brand:
            query = query.filter(Product.brand.ilike(f"%{brand}%"))
        if category:
            query = query.filter(Product.category.ilike(f"%{category}%"))
        return [p.to_dict() for p in query.all()]
    finally:
        db.close()


def search_products(query: str) -> list:
    """关键词搜索产品"""
    db = get_db()
    try:
        products = db.query(Product).filter(
            or_(
                Product.name.ilike(f"%{query}%"),
                Product.brand.ilike(f"%{query}%"),
                Product.cpu_model.ilike(f"%{query}%"),
                Product.aliases.ilike(f"%{query}%"),
            )
        ).all()
        return [p.to_dict() for p in products]
    finally:
        db.close()


# ========== Comparison CRUD ==========

def save_comparison(query_text: str, product_names: list, result_data: dict) -> dict:
    """保存对比记录"""
    db = get_db()
    try:
        comparison = Comparison(
            query_text=query_text,
            product_names=json.dumps(product_names, ensure_ascii=False),
            result_json=json.dumps(result_data, ensure_ascii=False),
        )
        db.add(comparison)
        db.commit()
        db.refresh(comparison)
        print(f"[DB] 保存对比记录: {product_names}")
        return comparison.to_dict()
    finally:
        db.close()


def get_comparison_history(limit: int = 20) -> list:
    """获取对比历史"""
    db = get_db()
    try:
        comparisons = db.query(Comparison).order_by(
            Comparison.created_at.desc()
        ).limit(limit).all()
        return [c.to_dict() for c in comparisons]
    finally:
        db.close()


def find_cached_comparison(product_names: list) -> dict | None:
    """查找缓存的对比结果（相同产品组合）"""
    db = get_db()
    try:
        # 标准化产品名集合（排序后比较）
        target_set = set(n.strip().lower() for n in product_names)
        target_count = len(target_set)

        # 查找所有对比记录
        comparisons = db.query(Comparison).order_by(
            Comparison.created_at.desc()
        ).all()

        for c in comparisons:
            try:
                names = json.loads(c.product_names)
                cached_set = set(n.strip().lower() for n in names)
                # 完全匹配相同的产品组合
                if cached_set == target_set and len(cached_set) == target_count:
                    result = json.loads(c.result_json)
                    print(f"[DB] 命中缓存对比: {names}")
                    return {
                        "products": names,
                        "result": result,
                        "from_cache": True,
                        "cached_at": c.created_at.isoformat() if c.created_at else None,
                    }
            except (json.JSONDecodeError, Exception):
                continue
        return None
    finally:
        db.close()


def get_product_benchmark(name: str) -> Optional[dict]:
    """专门查询产品的跑分信息"""
    product = get_product_by_name(name)
    if not product:
        return None
    return {
        "name": product["name"],
        "brand": product["brand"],
        "cpu_model": product["cpu_model"],
        "geekbench6_single": product["geekbench6_single"],
        "geekbench6_multi": product["geekbench6_multi"],
        "antutu_score": product["antutu_score"],
        "antutu_version": product["antutu_version"],
    }


# ========== P4 电商扩展查询 ==========

def get_products_by_brand(brand: str) -> list:
    """按品牌查询所有产品"""
    db = get_db()
    try:
        products = db.query(Product).filter(
            Product.brand.ilike(f"%{brand}%")
        ).all()
        return [p.to_dict() for p in products]
    finally:
        db.close()


def get_products_by_budget(max_price: float, category: str = "手机") -> list:
    """查询价格区间内的产品

    Args:
        max_price: 最高价格（数字部分）
        category: 产品类别
    """
    db = get_db()
    try:
        products = db.query(Product).filter(
            Product.category.ilike(f"%{category}%")
        ).all()
        # 价格字段是文本（如 "¥5,999 起"、"$829"），需要提取数字比较
        result = []
        for p in products:
            if not p.price:
                continue
            nums = _extract_price_number(p.price)
            if nums is not None and nums <= max_price:
                result.append(p.to_dict())
        # 按价格排序
        result.sort(key=lambda x: _extract_price_number(x.get("price", "")) or 0)
        return result
    finally:
        db.close()


def find_alternatives(name: str, limit: int = 5) -> list:
    """找同类别、相近价位的替代产品"""
    product = get_product_by_name(name)
    if not product:
        return []
    db = get_db()
    try:
        target_price = _extract_price_number(product.get("price", ""))
        category = product.get("category", "手机")

        candidates = db.query(Product).filter(
            Product.category.ilike(f"%{category}%"),
            Product.name != product["name"],
        ).all()

        if target_price:
            # 按价格接近程度排序
            scored = []
            for c in candidates:
                cp = _extract_price_number(c.price)
                if cp is not None:
                    scored.append((abs(cp - target_price), c.to_dict()))
            scored.sort(key=lambda x: x[0])
            return [s[1] for s in scored[:limit]]
        else:
            return [c.to_dict() for c in candidates[:limit]]
    finally:
        db.close()


def get_benchmark_ranking(metric: str = "antutu", limit: int = 10) -> list:
    """按跑分排名

    Args:
        metric: "antutu" 或 "geekbench_single" 或 "geekbench_multi"
        limit: 返回数量
    """
    db = get_db()
    try:
        products = db.query(Product).all()
        scored = []
        for p in products:
            d = p.to_dict()
            if metric == "antutu":
                score = d.get("antutu_score")
            elif metric == "geekbench_single":
                score = d.get("geekbench6_single")
            elif metric == "geekbench_multi":
                score = d.get("geekbench6_multi")
            else:
                score = None
            if score:
                scored.append({"name": d["name"], "brand": d["brand"], "score": score, "cpu": d.get("cpu_model")})
        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:limit]
    finally:
        db.close()


def get_popular_comparisons(limit: int = 10) -> list:
    """获取热门对比（被对比次数最多的组合）"""
    db = get_db()
    try:
        comparisons = db.query(Comparison).order_by(
            Comparison.created_at.desc()
        ).limit(50).all()

        # 统计产品出现频次
        from collections import Counter
        pair_counter = Counter()
        for c in comparisons:
            try:
                names = json.loads(c.product_names)
                pair_key = tuple(sorted(n.strip().lower() for n in names))
                pair_counter[pair_key] += 1
            except Exception:
                continue

        # 返回热门组合
        result = []
        for pair, count in pair_counter.most_common(limit):
            # 找到对应的对比记录
            for c in comparisons:
                names = json.loads(c.product_names)
                if tuple(sorted(n.strip().lower() for n in names)) == pair:
                    result.append({
                        "products": names,
                        "count": count,
                        "created_at": c.created_at.isoformat() if c.created_at else None,
                    })
                    break
        return result
    finally:
        db.close()


def _extract_price_number(price_str: str) -> Optional[float]:
    """从价格字符串中提取数字，如 '¥5,999 起' → 5999"""
    import re
    if not price_str:
        return None
    nums = re.findall(r"[\d,]+\.?\d*", price_str.replace("，", ","))
    if nums:
        try:
            return float(nums[0].replace(",", ""))
        except ValueError:
            return None
    return None


def _is_meaningful_value(value) -> bool:
    """避免用空值或未查到覆盖数据库里已有的有效参数。"""
    if value is None:
        return False
    if isinstance(value, str):
        normalized = value.strip()
        if not normalized:
            return False
        if normalized in {"未查到", "未知", "N/A", "n/a", "-", "—"}:
            return False
        if "未查到" in normalized and len(normalized) <= 12:
            return False
    return True


# 启动时初始化
init_db()
