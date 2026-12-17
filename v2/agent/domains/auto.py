"""汽车 profile（路线图占位）。

现在只声明字段与维度，不接解析规则——等真正做"汽车之家式参数表"时，
按 docs/DOMAIN-ROADMAP.md 的顺序补：实体（品牌|车系|年款|配置）→ 参数源 →
规则解析器 → 评分权重。字段命名已经按 auto.* 预留，不会与电子产品冲突。
"""
from __future__ import annotations

from agent.domains.base import Dimension, DomainProfile, FieldSpec

FIELDS = {
    "auto.power_hp": FieldSpec("auto.power_hp", "最大马力", "Ps", 50, 1600),
    "auto.torque_nm": FieldSpec("auto.torque_nm", "最大扭矩", "N·m", 60, 1600),
    "auto.accel_0_100": FieldSpec("auto.accel_0_100", "零百加速", "s", 2, 20, direction="lower"),
    "auto.length_mm": FieldSpec("auto.length_mm", "车长", "mm", 2500, 6000),
    "auto.width_mm": FieldSpec("auto.width_mm", "车宽", "mm", 1400, 2200),
    "auto.height_mm": FieldSpec("auto.height_mm", "车高", "mm", 1000, 2200),
    "auto.wheelbase_mm": FieldSpec("auto.wheelbase_mm", "轴距", "mm", 1800, 3600),
    "auto.curb_weight_kg": FieldSpec("auto.curb_weight_kg", "整备质量", "kg", 700, 3200, direction="lower"),
    "auto.fuel_l100km": FieldSpec("auto.fuel_l100km", "综合油耗", "L/100km", 3, 20, direction="lower"),
    "auto.ev_range_km": FieldSpec("auto.ev_range_km", "纯电续航", "km", 100, 1200),
    "auto.trunk_l": FieldSpec("auto.trunk_l", "后备厢容积", "L", 150, 2500),
    "auto.price_cny": FieldSpec("auto.price_cny", "指导价", "元", 20000, 3000000, direction="lower"),
}

DIMENSIONS = {
    "car": [
        Dimension("动力", (("auto.power_hp", 0.5), ("auto.accel_0_100", 0.5)),
                  note="马力越大、零百越快越好"),
        Dimension("空间", (("auto.wheelbase_mm", 0.6), ("auto.trunk_l", 0.4))),
        Dimension("能耗", (("auto.fuel_l100km", 0.6), ("auto.ev_range_km", 0.4)),
                  note="油车看油耗、电车看续航，缺项自动重算"),
        Dimension("价格", (("auto.price_cny", 1.0),)),
    ],
}

PROFILE = DomainProfile(
    key="auto",
    label="汽车（按车型/年款/配置对比）",
    kinds={"car": "乘用车"},
    fields=FIELDS,
    dimensions=DIMENSIONS,
)
