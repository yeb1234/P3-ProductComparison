"""事实质量治理：新鲜度、置信度校准、来源冲突与不符合常理监测。

设计原则：
- 宁缺勿错：可疑值降置信度并打标，严重异常直接阻止下游电商把它当作严格信源；
- 所有规则纯函数、带版本号；阈值可由 app.config 传入，便于审计与回归；
- 不依赖 ORM，扫描流水线与 Catalog 只读接口共用同一套规则。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

QUALITY_VERSION = "quality-v1"

# 新鲜度窗口（天）：跑分更新快，规格相对稳定
FRESH_DAYS_BENCH = 120
FRESH_DAYS_SPEC = 365
MAX_AGE_DAYS_BENCH = 365
MAX_AGE_DAYS_SPEC = 730

UNKNOWN_FRESHNESS_SCORE = 0.7
CONFIDENCE_FLOOR = 0.5
DEFAULT_MIN_CONFIDENCE = 0.7

# 冲突严重度 → 置信度系数
CONFLICT_FACTORS = {"low": 0.95, "medium": 0.88, "high": 0.78}
# 单类异常严重度 → 置信度扣减
ANOMALY_PENALTY = {"low": 0.05, "medium": 0.12, "high": 0.2}
MAX_ANOMALY_PENALTY = 0.45
# 历史值偏离保护阈值（相对差）
HISTORY_DIFF_THRESHOLD = {"bench": 0.30, "spec": 0.40}


def clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def parse_dt(value: Any) -> datetime | None:
    """把 datetime / ISO 字符串统一成 UTC aware datetime。"""
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if not text:
            return None
        try:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def field_class(field: str) -> str:
    return "bench" if (field or "").startswith("bench.") else "spec"


def default_thresholds() -> dict:
    return {
        "bench_fresh_days": FRESH_DAYS_BENCH,
        "spec_fresh_days": FRESH_DAYS_SPEC,
        "bench_max_age_days": MAX_AGE_DAYS_BENCH,
        "spec_max_age_days": MAX_AGE_DAYS_SPEC,
    }


def thresholds_from_settings(settings) -> dict:
    return {
        "bench_fresh_days": int(getattr(settings, "FACT_BENCH_FRESH_DAYS", FRESH_DAYS_BENCH)),
        "spec_fresh_days": int(getattr(settings, "FACT_SPEC_FRESH_DAYS", FRESH_DAYS_SPEC)),
        "bench_max_age_days": int(getattr(settings, "FACT_BENCH_MAX_AGE_DAYS", MAX_AGE_DAYS_BENCH)),
        "spec_max_age_days": int(getattr(settings, "FACT_SPEC_MAX_AGE_DAYS", MAX_AGE_DAYS_SPEC)),
    }


def freshness_info(retrieved_at: Any, field: str, *, now: datetime | None = None,
                   bench_fresh_days: int | None = None,
                   spec_fresh_days: int | None = None,
                   bench_max_age_days: int | None = None,
                   spec_max_age_days: int | None = None) -> dict:
    """计算单条事实的新鲜程度：fresh / aging / stale / unknown。"""
    cls = field_class(field)
    fresh_days = (bench_fresh_days if cls == "bench" else spec_fresh_days)
    max_age = (bench_max_age_days if cls == "bench" else spec_max_age_days)
    fresh_days = int(fresh_days if fresh_days is not None else (
        FRESH_DAYS_BENCH if cls == "bench" else FRESH_DAYS_SPEC))
    max_age = int(max_age if max_age is not None else (
        MAX_AGE_DAYS_BENCH if cls == "bench" else MAX_AGE_DAYS_SPEC))

    dt = parse_dt(retrieved_at)
    if dt is None:
        return {"status": "unknown", "age_days": None, "score": UNKNOWN_FRESHNESS_SCORE,
                "fresh_days": fresh_days, "max_age_days": max_age}
    current = parse_dt(now) or datetime.now(timezone.utc)
    age_days = max(0.0, round((current - dt).total_seconds() / 86400.0, 1))
    if age_days <= fresh_days:
        status, score = "fresh", 1.0
    elif age_days <= max_age:
        status, score = "aging", 0.85
    else:
        status, score = "stale", 0.55
    return {"status": status, "age_days": age_days, "score": score,
            "fresh_days": fresh_days, "max_age_days": max_age}


def freshness_factor(score: float) -> float:
    return 0.75 + 0.25 * clamp(float(score))


def conflict_severity(spread_pct: float) -> str:
    if spread_pct > 0.35:
        return "high"
    if spread_pct > 0.15:
        return "medium"
    return "low"


def conflict_blocks_verified(severity: str | None, competing_tier: int | None) -> bool:
    """高严重度冲突且对手也是严格信源级别（tier<=2）时，暂停 verified 资格。"""
    return severity == "high" and competing_tier is not None and int(competing_tier) <= 2


def _competing_tier(conflict: Any) -> int | None:
    """找出与已选值不同且层级最高的候选层级。"""
    if isinstance(conflict, dict):
        chosen = conflict.get("chosen")
        candidates = conflict.get("candidates") or []
    else:
        chosen = getattr(conflict, "chosen", None)
        candidates = getattr(conflict, "candidates", []) or []
    tiers: list[int] = []
    for cand in candidates:
        try:
            value = float(cand.get("value"))
        except (TypeError, ValueError, AttributeError):
            continue
        if chosen is not None and value == float(chosen):
            continue
        if chosen is not None and chosen != 0:
            rel = abs(value - float(chosen)) / max(abs(value), abs(float(chosen)), 1e-9)
            if rel <= 0.05:
                continue
        try:
            tiers.append(int(cand.get("tier") or 4))
        except (TypeError, ValueError):
            continue
    return min(tiers) if tiers else None


def _issue(code: str, severity: str, fields: list[str], message: str) -> dict:
    return {"code": code, "severity": severity, "fields": list(fields), "message": message}


def sanity_flags(kind: str, values: dict[str, float], profile=None) -> list[dict]:
    """跨字段/区间常理检查。返回 issue 列表；每条 issue 标明涉及的字段。"""
    issues: list[dict] = []
    profile = profile

    # 1) 字段规格区间（STORED 数据兜底检查；抽取阶段已有同样过滤）
    if profile is not None:
        for field, value in values.items():
            if value is None:
                continue
            spec = profile.spec_for(field)
            if not spec:
                continue
            if (spec.lo is not None and value < spec.lo) or (spec.hi is not None and value > spec.hi):
                issues.append(_issue(
                    "OUT_OF_RANGE", "high", [field],
                    f"{field}={value:g} 超出合理区间 [{spec.lo}, {spec.hi}]"))

    # 2) 核心/线程关系
    cores, threads = values.get("spec.cores"), values.get("spec.threads")
    if cores is not None and threads is not None:
        if threads < cores:
            issues.append(_issue(
                "THREADS_LT_CORES", "high", ["spec.cores", "spec.threads"],
                f"线程数 {threads:g} 小于核心数 {cores:g}，参数不成立"))
        elif cores > 0 and threads > cores * 2.5:
            issues.append(_issue(
                "THREADS_TOO_HIGH", "medium", ["spec.cores", "spec.threads"],
                f"线程数 {threads:g} 超过核心数 {cores:g} 的 2.5 倍，不符合常见 SMT 结构"))
    for field in ("spec.cores", "spec.threads"):
        v = values.get(field)
        if v is not None and abs(v - round(v)) > 1e-6:
            issues.append(_issue(
                "NON_INTEGER_COUNT", "medium", [field], f"{field}={v:g} 不是整数"))

    # 3) Geekbench 6 单核/多核比例（单核不可能 ≥ 多核，多核也不该只高一点或高得离谱）
    single, multi = values.get("bench.gb6.single"), values.get("bench.gb6.multi")
    if single and multi and single > 0 and multi > 0:
        ratio = multi / single
        if ratio <= 1.05:
            issues.append(_issue(
                "GB6_MULTI_LE_SINGLE", "high", ["bench.gb6.single", "bench.gb6.multi"],
                f"GB6 多核 {multi:g} 未明显高于单核 {single:g}（比值 {ratio:.2f}），口径可疑"))
        elif ratio < 1.5:
            issues.append(_issue(
                "GB6_MULTI_RATIO_LOW", "medium", ["bench.gb6.single", "bench.gb6.multi"],
                f"GB6 多核/单核仅 {ratio:.2f}，低于常见 1.5 倍下限"))
        elif ratio > 16:
            issues.append(_issue(
                "GB6_MULTI_RATIO_HIGH", "high", ["bench.gb6.single", "bench.gb6.multi"],
                f"GB6 多核/单核高达 {ratio:.2f}，疑似单核/多核口径串写"))

    # 4) 3DMark 同场景：graphics 分显著高于 overall 超过 1.8 倍时可疑
    scenes: dict[str, dict[str, float]] = {}
    for field, value in values.items():
        parts = field.split(".")
        if len(parts) == 4 and parts[0] == "bench" and parts[1] == "3dmark":
            scenes.setdefault(parts[2], {})[parts[3]] = value
    for scene, metrics in scenes.items():
        overall, graphics = metrics.get("overall"), metrics.get("graphics")
        if overall and graphics and overall > 0 and graphics > overall * 1.8:
            issues.append(_issue(
                "3DMARK_GRAPHICS_GT_OVERALL", "medium",
                [f"bench.3dmark.{scene}.overall", f"bench.3dmark.{scene}.graphics"],
                f"{scene} 图形分 {graphics:g} 超过综合分 {overall:g} 的 1.8 倍"))

    # 5) 安兔兔 v11 通常不低于 v10 的 70%
    v10, v11 = values.get("bench.antutu.v10"), values.get("bench.antutu.v11")
    if v10 and v11 and v11 < v10 * 0.7:
        issues.append(_issue(
            "ANTUTU_VERSION_INVERSION", "medium",
            ["bench.antutu.v10", "bench.antutu.v11"],
            f"安兔兔 v11 {v11:g} 明显低于 v10 {v10:g}，疑似版本口径写反"))

    # 6) 高核心数却配极低功耗
    tdp = values.get("spec.tdp_w")
    if cores is not None and tdp is not None and cores >= 32 and tdp < 15:
        issues.append(_issue(
            "TDP_LOW_FOR_CORES", "medium", ["spec.cores", "spec.tdp_w"],
            f"{cores:g} 核仅标 {tdp:g}W，功耗与规格不匹配"))
    return issues


def flags_by_field(issues: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for issue in issues:
        for field in issue.get("fields") or []:
            out.setdefault(field, []).append(issue)
    return out


def is_field_fresh_enough(freshness: dict) -> bool:
    """过期（stale）事实不能再充当严格信源；unknown 允许进入但按 0.7 衰减。"""
    return freshness.get("status") != "stale"


def fact_is_verified(*, method: str, tier: int, confidence: float, source_url: str,
                     evidence_span: str, freshness_status: str, flags: list[str] | None,
                     max_tier: int = 2, min_confidence: float = DEFAULT_MIN_CONFIDENCE) -> bool:
    """严格信源判定（扫描流水线与 Catalog 共用）。

    - 过期（stale）一票否决；
    - 被常理/异常监测打标的一票否决（需人工复核后再修正）；
    - manual 仍受新鲜度与异常约束，但不要求 tier/ URL / span。
    """
    if freshness_status == "stale":
        return False
    if flags:
        return False
    if (method or "") == "manual":
        return True
    return bool(
        int(tier or 9) <= int(max_tier)
        and float(confidence or 0) >= float(min_confidence)
        and (source_url or "").strip()
        and (evidence_span or "").strip()
    )


def _calibrated_confidence(raw: float, *, severity_by_field: dict[str, str],
                           issues: list[dict], field: str) -> tuple[float, str | None]:
    raw = clamp(float(raw or 0.0))
    severity = severity_by_field.get(field)
    conflict_factor = CONFLICT_FACTORS.get(severity, 1.0) if severity else 1.0
    seen: set[str] = set()
    penalty = 0.0
    for issue in issues:
        code = issue.get("code") or ""
        if code in seen:
            continue
        seen.add(code)
        penalty += ANOMALY_PENALTY.get(issue.get("severity") or "medium", 0.12)
    penalty = min(MAX_ANOMALY_PENALTY, penalty)
    calibrated = clamp(raw * conflict_factor * (1.0 - penalty), lo=min(CONFIDENCE_FLOOR, raw))
    return round(calibrated, 3), severity


def review_product(product_id: str, kind: str, chosen: dict[str, Any], conflicts: list[Any], *,
                   profile=None, extra_anomalies: list[dict] | None = None,
                   now: datetime | None = None, thresholds: dict | None = None,
                   max_tier: int = 2, min_confidence: float = DEFAULT_MIN_CONFIDENCE) -> dict:
    """对单个产品的已选事实做质量复核（原地更新 chosen Fact 的置信度/标记）。"""
    thresholds = thresholds or default_thresholds()
    values = {f: fact.value_num for f, fact in chosen.items() if fact.value_num is not None}
    issues = sanity_flags(kind, values, profile)

    # 冲突严重度映射
    severity_by_field: dict[str, str] = {}
    competing_by_field: dict[str, int | None] = {}
    for c in conflicts:
        field = getattr(c, "field", None) if not isinstance(c, dict) else c.get("field")
        severity = getattr(c, "severity", None) if not isinstance(c, dict) else c.get("severity")
        if field:
            if not severity:
                spread = float(getattr(c, "spread_pct", 0.0) if not isinstance(c, dict) else c.get("spread_pct", 0.0))
                severity = conflict_severity(spread)
            severity_by_field[field] = severity
            competing_by_field[field] = _competing_tier(c)

    by_field = flags_by_field(issues)
    fields_report: dict[str, dict] = {}
    freshness_counts = {"fresh": 0, "aging": 0, "stale": 0, "unknown": 0}
    verified_count = 0

    for field, fact in chosen.items():
        if fact.value_num is None:
            continue
        field_issues = by_field.get(field, [])
        flags = sorted({i["code"] for i in field_issues})
        raw_conf = float(fact.source_confidence if fact.source_confidence is not None else fact.confidence)
        fact.source_confidence = round(raw_conf, 3)
        if getattr(fact, "precalibrated", False):
            # 从 PG 读回的置信度已经过冲突/异常校准，复核时不再重复扣减
            calibrated = round(clamp(raw_conf), 3)
            severity = severity_by_field.get(field)
        else:
            calibrated, severity = _calibrated_confidence(
                raw_conf, severity_by_field=severity_by_field, issues=field_issues, field=field)
        # 落库值 = 校准后（冲突+异常）置信度；新鲜度衰减在展示/读取时动态计算
        fact.confidence = calibrated

        fresh = freshness_info(
            getattr(fact, "retrieved_at", None), field, now=now,
            bench_fresh_days=thresholds.get("bench_fresh_days"),
            spec_fresh_days=thresholds.get("spec_fresh_days"),
            bench_max_age_days=thresholds.get("bench_max_age_days"),
            spec_max_age_days=thresholds.get("spec_max_age_days"),
        )
        freshness_counts[fresh["status"]] = freshness_counts.get(fresh["status"], 0) + 1
        effective = round(clamp(calibrated * freshness_factor(fresh["score"])), 3)
        blocked = conflict_blocks_verified(severity, competing_by_field.get(field))
        report_flags = sorted({*flags, *(["CONFLICT_HIGH"] if blocked else [])})
        if hasattr(fact, "quality_flags"):
            fact.quality_flags = report_flags
        verified = fact_is_verified(
            method=getattr(fact, "method", ""), tier=getattr(fact, "tier", 9),
            confidence=effective, source_url=getattr(fact, "source_url", ""),
            evidence_span=getattr(fact, "evidence_span", ""),
            freshness_status=fresh["status"], flags=report_flags,
            max_tier=max_tier, min_confidence=min_confidence,
        )
        if verified:
            verified_count += 1
        fields_report[field] = {
            "confidence": effective,
            "calibrated_confidence": calibrated,
            "source_confidence": round(raw_conf, 3),
            "freshness": fresh["status"],
            "age_days": fresh["age_days"],
            "fresh_days": fresh["fresh_days"],
            "max_age_days": fresh["max_age_days"],
            "flags": report_flags,
            "conflict": severity,
            "verified": verified,
        }

    anomalies = [
        {"product_id": product_id, "field": (i.get("fields") or [""])[0],
         "code": i["code"], "severity": i["severity"], "message": i["message"]}
        for i in issues
    ]
    for item in extra_anomalies or []:
        anomalies.append({
            "product_id": item.get("product_id") or product_id,
            "field": item.get("field") or "",
            "code": item.get("code") or "ANOMALY",
            "severity": item.get("severity") or "medium",
            "message": item.get("message") or "",
            **{k: v for k, v in item.items() if k not in ("product_id", "field", "code", "severity", "message")},
        })

    confs = [r["confidence"] for r in fields_report.values()]
    return {
        "product_id": product_id,
        "kind": kind,
        "avg_confidence": round(sum(confs) / len(confs), 3) if confs else None,
        "min_confidence": round(min(confs), 3) if confs else None,
        "verified_facts": verified_count,
        "chosen_facts": len(fields_report),
        "freshness": freshness_counts,
        "flags": sorted({flag for r in fields_report.values() for flag in r["flags"]}),
        "fields": fields_report,
        "anomalies": anomalies,
    }


def summarize_quality(reports: list[dict], conflicts: list[dict], *, thresholds: dict | None = None,
                      min_confidence: float = DEFAULT_MIN_CONFIDENCE,
                      extra_anomalies: list[dict] | None = None) -> dict:
    """汇总一次扫描/对比的质量报告，供 API 与前端展示。"""
    seen_anomalies: set[tuple] = set()
    anomalies: list[dict] = []
    for report in reports:
        for item in report.get("anomalies") or []:
            key = (item.get("product_id"), item.get("field"), item.get("code"), item.get("message"))
            if key in seen_anomalies:
                continue
            seen_anomalies.add(key)
            anomalies.append(item)
    for item in extra_anomalies or []:
        key = (item.get("product_id"), item.get("field"), item.get("code"), item.get("message"))
        if key in seen_anomalies:
            continue
        seen_anomalies.add(key)
        anomalies.append(item)

    fresh_counts = {"fresh": 0, "aging": 0, "stale": 0, "unknown": 0}
    low_conf = 0
    verified = 0
    total_fields = 0
    for report in reports:
        for k, v in (report.get("freshness") or {}).items():
            fresh_counts[k] = fresh_counts.get(k, 0) + int(v)
        for field in (report.get("fields") or {}).values():
            total_fields += 1
            if field.get("confidence", 0) < min_confidence:
                low_conf += 1
            if field.get("verified"):
                verified += 1
    high_conflicts = sum(1 for c in conflicts if (c.get("severity") or "low") == "high")
    severity_counts = {"high": 0, "medium": 0, "low": 0}
    for item in anomalies:
        sev = item.get("severity") or "medium"
        severity_counts[sev] = severity_counts.get(sev, 0) + 1

    th = thresholds or default_thresholds()
    return {
        "version": QUALITY_VERSION,
        "thresholds": {**th, "min_confidence": min_confidence,
                       "conflict_tolerance": 0.05,
                       "history_diff": HISTORY_DIFF_THRESHOLD},
        "summary": {
            "products": len(reports),
            "chosen_facts": total_fields,
            "verified_facts": verified,
            "low_confidence": low_conf,
            "freshness": fresh_counts,
            "stale": fresh_counts.get("stale", 0),
            "aging": fresh_counts.get("aging", 0),
            "conflicts": len(conflicts),
            "high_conflicts": high_conflicts,
            "anomalies": len(anomalies),
            "anomaly_severity": severity_counts,
        },
        "products": {r["product_id"]: r for r in reports},
        "anomalies": anomalies,
    }


def merge_refreshed(existing_facts: list[Any], new_facts: list[Any], *,
                    now: datetime | None = None) -> tuple[list[Any], list[dict]]:
    """重扫合并：新值覆盖旧值，但与库内旧值偏离过大时拒绝新值并产出异常记录。"""
    old_by_field: dict[str, Any] = {}
    for f in existing_facts:
        if getattr(f, "value_num", None) is not None and f.field not in old_by_field:
            old_by_field[f.field] = f

    kept: list[Any] = []
    anomalies: list[dict] = []
    rejected_fields: set[tuple[str, float]] = set()
    for f in new_facts:
        old = old_by_field.get(f.field)
        if old is not None and f.value_num is not None and old.value_num not in (None, 0):
            rel = abs(float(f.value_num) - float(old.value_num)) / abs(float(old.value_num))
            cls = field_class(f.field)
            threshold = HISTORY_DIFF_THRESHOLD.get(cls, 0.35)
            old_fresh = freshness_info(getattr(old, "retrieved_at", None), f.field, now=now)
            if rel > threshold and old_fresh["status"] != "stale":
                rejected_fields.add((f.field, round(float(f.value_num), 4)))
                anomalies.append({
                    "product_id": f.product_id, "field": f.field,
                    "code": "HISTORICAL_DIVERGENCE", "severity": "medium",
                    "message": (f"{f.field} 新值 {f.value_num:g} 与库内 {old.value_num:g} "
                                f"相差 {rel * 100:.0f}%，已拒绝覆盖，需人工复核"),
                    "old_value": old.value_num, "new_value": f.value_num,
                    "diff_pct": round(rel * 100, 1),
                })
                continue
        kept.append(f)

    present = {f.field for f in kept}
    for f in existing_facts:
        if f.field not in present:
            kept.append(f)
    return kept, anomalies


def audit_stored_facts(product_id: str, kind: str, rows: list[Any], *, profile=None,
                       now: datetime | None = None, thresholds: dict | None = None,
                       max_tier: int = 2, min_confidence: float = DEFAULT_MIN_CONFIDENCE) -> dict:
    """Catalog 只读侧审计：对库里 ProductFact 行动态计算新鲜度/异常/冲突/verified。

    rows 需具备 field/value_num/source_tier/confidence/source_url/evidence_span/
    method/is_chosen/retrieved_at 属性。
    """
    thresholds = thresholds or default_thresholds()
    chosen_candidates = [r for r in rows if getattr(r, "is_chosen", False) and getattr(r, "value_num", None) is not None]
    # 同字段多条候选命中同一个值时，只取质量最好的一条作为代表（可追溯性不丢）
    best_by_field: dict[str, Any] = {}
    for row in chosen_candidates:
        dt = parse_dt(getattr(row, "retrieved_at", None))
        rank = (int(getattr(row, "source_tier", 9) or 9),
                -float(getattr(row, "confidence", 0) or 0),
                -(dt.timestamp() if dt else 0.0))
        cur = best_by_field.get(row.field)
        if cur is None:
            best_by_field[row.field] = (rank, row)
        elif rank < cur[0]:
            best_by_field[row.field] = (rank, row)
    chosen_rows = [pair[1] for pair in best_by_field.values()]
    values = {r.field: float(r.value_num) for r in chosen_rows}
    issues = sanity_flags(kind, values, profile)
    by_field = flags_by_field(issues)
    chosen_values = {r.field: float(r.value_num) for r in chosen_rows}

    # 候选冲突：同字段存在与已选值偏差 >5% 的未选候选
    conflicts_by_field: dict[str, dict] = {}
    for row in rows:
        if getattr(row, "value_num", None) is None:
            continue
        if row.field not in chosen_values:
            continue
        chosen_val = chosen_values[row.field]
        val = float(row.value_num)
        if val == 0 and chosen_val == 0:
            same = True
        else:
            same = abs(val - chosen_val) / max(abs(val), abs(chosen_val), 1e-9) <= 0.05
        if same:
            continue
        info = conflicts_by_field.setdefault(row.field, {"values": {round(chosen_val, 2)}, "tiers": []})
        info["values"].add(round(val, 2))
        info["tiers"].append(int(row.source_tier or 3))
    conflict_map: dict[str, dict] = {}
    for field, info in conflicts_by_field.items():
        distinct = sorted(info["values"])
        spread = (max(distinct) - min(distinct)) / max(max(distinct), 1e-9) if distinct else 0.0
        conflict_map[field] = {"severity": conflict_severity(spread),
                               "spread_pct": round(spread, 3),
                               "candidates": len(distinct),
                               "min_competing_tier": min(info["tiers"]) if info["tiers"] else None}

    fields_report: dict[str, dict] = {}
    anomalies = [
        {"product_id": product_id, "field": (i.get("fields") or [""])[0],
         "code": i["code"], "severity": i["severity"], "message": i["message"]}
        for i in issues
    ]
    fresh_counts = {"fresh": 0, "aging": 0, "stale": 0, "unknown": 0}
    verified_fields: list[str] = []
    for row in chosen_rows:
        field = row.field
        field_issues = by_field.get(field, [])
        flags = sorted({i["code"] for i in field_issues})
        fresh = freshness_info(
            getattr(row, "retrieved_at", None), field, now=now,
            bench_fresh_days=thresholds.get("bench_fresh_days"),
            spec_fresh_days=thresholds.get("spec_fresh_days"),
            bench_max_age_days=thresholds.get("bench_max_age_days"),
            spec_max_age_days=thresholds.get("spec_max_age_days"),
        )
        fresh_counts[fresh["status"]] = fresh_counts.get(fresh["status"], 0) + 1
        stored_conf = float(getattr(row, "confidence", 0.5) or 0.5)
        effective = round(clamp(stored_conf * freshness_factor(fresh["score"])), 3)
        conflict = conflict_map.get(field)
        blocked = conflict_blocks_verified(
            conflict["severity"] if conflict else None,
            conflict.get("min_competing_tier") if conflict else None,
        )
        report_flags = sorted({*flags, *(["CONFLICT_HIGH"] if blocked else [])})
        verified = fact_is_verified(
            method=getattr(row, "method", ""), tier=getattr(row, "source_tier", 9),
            confidence=effective, source_url=getattr(row, "source_url", ""),
            evidence_span=getattr(row, "evidence_span", ""),
            freshness_status=fresh["status"], flags=report_flags,
            max_tier=max_tier, min_confidence=min_confidence,
        )
        if verified:
            verified_fields.append(field)
        fields_report[field] = {
            "confidence": effective,
            "stored_confidence": round(stored_conf, 3),
            "freshness": fresh["status"],
            "age_days": fresh["age_days"],
            "fresh_days": fresh["fresh_days"],
            "max_age_days": fresh["max_age_days"],
            "flags": report_flags,
            "conflict": conflict,
            "verified": verified,
        }
    confs = [v["confidence"] for v in fields_report.values()]
    return {
        "product_id": product_id,
        "fields": fields_report,
        "anomalies": anomalies,
        "freshness": fresh_counts,
        "verified_fields": sorted(verified_fields),
        "avg_confidence": round(sum(confs) / len(confs), 3) if confs else None,
        "min_confidence": round(min(confs), 3) if confs else None,
        "stale_facts": fresh_counts.get("stale", 0),
        "flagged_facts": sum(1 for v in fields_report.values() if v["flags"]),
        "conflict_facts": len(conflict_map),
    }