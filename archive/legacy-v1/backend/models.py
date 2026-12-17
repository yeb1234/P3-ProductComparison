"""SQLAlchemy 数据库模型 - 产品参数与对比记录"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()


class Product(Base):
    """产品参数表"""
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False, unique=True)  # 标准名称，如 "iPhone 14"
    brand = Column(String(100), nullable=False)               # 品牌，如 "Apple"
    category = Column(String(100), default="手机")             # 分类
    aliases = Column(Text, default="[]")                       # JSON 数组，别名列表

    # 处理器
    cpu_model = Column(String(200))          # 如 "A15 Bionic"
    gpu_model = Column(String(200))          # 如 "Apple GPU 5核"
    cpu_cores = Column(String(50))           # 如 "6核"
    cpu_frequency = Column(String(100))      # 如 "3.23 GHz"

    # 跑分（重点）
    geekbench6 = Column(String(100))         # Geekbench 6 合并格式 "单核/多核"，如 "2300/7800"
    geekbench6_single = Column(Integer)      # Geekbench 6 单核（旧字段兼容）
    geekbench6_multi = Column(Integer)       # Geekbench 6 多核（旧字段兼容）
    antutu_score = Column(Integer)           # AnTuTu 总分
    antutu_version = Column(String(20))      # AnTuTu 版本，如 "v10"

    # 内存存储
    ram = Column(String(50))                 # 如 "8GB"
    storage = Column(String(100))            # 如 "128GB/256GB/512GB"

    # 屏幕
    screen_size = Column(String(50))         # 如 "6.1英寸"
    screen_resolution = Column(String(100))  # 如 "2532x1170"
    screen_type = Column(String(100))        # 如 "OLED"
    refresh_rate = Column(String(30))        # 如 "120Hz"
    screen_brightness = Column(String(50))   # 如 "2000nits"

    # 电池与充电
    battery = Column(String(50))             # 如 "3279mAh"
    charging_wired = Column(String(100))     # 如 "25W"
    charging_wireless = Column(String(100))  # 如 "15W MagSafe"
    charging = Column(String(200))           # 完整充电信息，如 "25W有线 + 15W MagSafe无线"

    # 相机
    camera_main = Column(String(200))        # 如 "48MP f/1.6"
    camera_ultra = Column(String(100))       # 超广角，如 "12MP"
    camera_tele = Column(String(100))        # 长焦，如 "5x 潜望长焦"
    camera_front = Column(String(100))       # 前置，如 "12MP"
    camera_specs = Column(Text)              # 完整相机参数文本

    # 尺寸重量
    weight = Column(String(50))              # 如 "145g"
    dimensions = Column(String(100))         # 如 "145.6×70.6×5.5mm"
    dim_length = Column(Float)               # 长 mm
    dim_width = Column(Float)                # 宽 mm
    dim_thickness = Column(Float)            # 厚 mm

    # 系统与价格
    os = Column(String(100))                 # 如 "iOS 18"
    price = Column(String(100))              # 如 "5999元起"
    release_date = Column(String(50))        # 如 "2022-09"
    llm_summary = Column(Text)               # 约 200 字单机型参数总结，供对比 LLM 复用

    # 时间戳
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    def to_dict(self):
        """转为字典"""
        import json
        return {
            "id": self.id,
            "name": self.name,
            "brand": self.brand,
            "category": self.category,
            "aliases": json.loads(self.aliases) if self.aliases else [],
            "cpu_model": self.cpu_model,
            "gpu_model": self.gpu_model,
            "cpu_cores": self.cpu_cores,
            "cpu_frequency": self.cpu_frequency,
            "geekbench6": self.geekbench6,
            "geekbench6_single": self.geekbench6_single,
            "geekbench6_multi": self.geekbench6_multi,
            "antutu_score": self.antutu_score,
            "antutu_version": self.antutu_version,
            "ram": self.ram,
            "storage": self.storage,
            "screen_size": self.screen_size,
            "screen_resolution": self.screen_resolution,
            "screen_type": self.screen_type,
            "refresh_rate": self.refresh_rate,
            "screen_brightness": self.screen_brightness,
            "battery": self.battery,
            "charging_wired": self.charging_wired,
            "charging_wireless": self.charging_wireless,
            "charging": self.charging,
            "camera_main": self.camera_main,
            "camera_ultra": self.camera_ultra,
            "camera_tele": self.camera_tele,
            "camera_front": self.camera_front,
            "camera_specs": self.camera_specs,
            "weight": self.weight,
            "dimensions": self.dimensions,
            "dim_length": self.dim_length,
            "dim_width": self.dim_width,
            "dim_thickness": self.dim_thickness,
            "os": self.os,
            "price": self.price,
            "release_date": self.release_date,
            "llm_summary": self.llm_summary,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Comparison(Base):
    """对比历史记录表"""
    __tablename__ = "comparisons"

    id = Column(Integer, primary_key=True, autoincrement=True)
    query_text = Column(Text, nullable=False)       # 用户原始输入
    product_names = Column(Text, nullable=False)    # JSON 数组，参与对比的产品名
    result_json = Column(Text, nullable=False)      # JSON 格式的对比结果
    created_at = Column(DateTime, default=datetime.now)

    def to_dict(self):
        import json
        return {
            "id": self.id,
            "query_text": self.query_text,
            "product_names": json.loads(self.product_names),
            "result_json": json.loads(self.result_json),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
