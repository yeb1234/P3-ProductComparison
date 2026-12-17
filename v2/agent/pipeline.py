"""扫描流水线：解析 → 补搜 → 规则抽取（LLM 兜底）→ 融合 → 评分 → 结论。

只在"确有必要"时发检索：产品已有完整跑分事实就跳过，节省 DeepSeek 搜索与 token 额度。
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone

from agent.domains import get_profile, profile_for_kind
from agent.embed import Embedder
from agent.extract.rules import extract
from agent.fuse import fuse
from agent.llm import LLMClient
from agent.narrate import llm_verdict, template_verdict
from agent.planner import queries_for
from agent.prompts.loader import load_prompt, registry
from agent.providers.deepseek_web import DeepSeekWebProvider, content_hash
from agent.quality import (DEFAULT_MIN_CONFIDENCE, QUALITY_VERSION, freshness_info,
                           merge_refreshed, review_product, summarize_quality,
                           thresholds_from_settings)
from agent.resolve import resolve, variant_label
from agent.score import score_products
from agent.types import Fact, ResolvedProduct, Source

logger = logging.getLogger(__name__)

CORE_FIELDS = {
    "cpu": ["bench.gb6.single", "bench.gb6.multi"],
    "soc": ["bench.gb6.single", "bench.gb6.multi"],
    "gpu": [],
}

MISSING_FIELDS = {
    "cpu": ["bench.gb6.single", "bench.gb6.multi", "spec.cores",
            "spec.threads", "spec.tdp_w", "spec.node_nm"],
    "soc": ["bench.gb6.single", "bench.gb6.multi", "bench.antutu.v11",
            "bench.antutu.v10", "spec.cores", "spec.threads",
            "spec.tdp_w", "spec.node_nm"],
    "cross": ["bench.gb6.single", "bench.gb6.multi"],
}


def collect_evidence(sources_by_product: dict[str, list[Source]]) -> list[dict]:
    """把检索到的原文按 content_hash 去重，供落库做证据快照。"""
    seen: set[str] = set()
    rows: list[dict] = []
    fetched_at = datetime.now(timezone.utc).isoformat()
    for sources in sources_by_product.values():
        for src in sources:
            if not src.url or not src.content:
                continue
            digest = content_hash(src.content)
            if digest in seen:
                continue
            seen.add(digest)
            rows.append({"url": src.url, "provider": src.provider, "content_hash": digest,
                         "raw_content": src.content, "fetched_at": fetched_at})
    return rows


def _has_core_facts(kind: str, facts: dict[str, float]) -> bool:
    if kind == "gpu":
        return any(k.startswith("bench.3dmark.") for k in facts)
    return all(f in facts for f in CORE_FIELDS.get(kind, []))


def _fact_payload(fact: Fact, quality: dict | None = None) -> dict:
    q = quality or {}
    payload = {"value": fact.value_num, "unit": fact.unit, "source_url": fact.source_url,
               "tier": fact.tier, "confidence": q.get("confidence", fact.confidence),
               "span": fact.evidence_span[:240], "extractor": fact.extractor,
               "method": fact.method, "raw": fact.value_raw}
    if q:
        payload.update({
            "source_confidence": q.get("source_confidence", fact.confidence),
            "calibrated_confidence": q.get("calibrated_confidence", fact.confidence),
            "freshness": q.get("freshness", "unknown"),
            "age_days": q.get("age_days"),
            "flags": q.get("flags") or [],
            "conflict": q.get("conflict"),
            "verified": bool(q.get("verified")),
        })
    return payload


def _core_facts_fresh(product: ResolvedProduct, existing_facts: list[Fact], *,
                      now: datetime, thresholds: dict) -> bool:
    values = {f.field: f.value_num for f in existing_facts if f.value_num is not None}
    if not _has_core_facts(product.kind, values):
        return False
    core_fields = CORE_FIELDS.get(product.kind) or []
    for f in existing_facts:
        if f.value_num is None:
            continue
        is_core = f.field in core_fields or (product.kind == "gpu" and f.field.startswith("bench.3dmark."))
        if not is_core:
            continue
        fresh = freshness_info(
            f.retrieved_at, f.field, now=now,
            bench_fresh_days=thresholds.get("bench_fresh_days"),
            spec_fresh_days=thresholds.get("spec_fresh_days"),
            bench_max_age_days=thresholds.get("bench_max_age_days"),
            spec_max_age_days=thresholds.get("spec_max_age_days"),
        )
        if fresh["status"] == "stale":
            return False
    return True


async def _search_product(product: ResolvedProduct, provider,
                          sem: asyncio.Semaphore, budget: dict,
                          scene_hint: list[str]) -> tuple[list[Source], list[str]]:
    queries = queries_for(product, scene_hint)
    sources: list[Source] = []
    used: list[str] = []
    for query in queries:
        if budget["left"] <= 0:
            break
        async with sem:
            budget["left"] -= 1
            used.append(query)
            try:
                results = await provider.search(query, max_results=5, domains=None)
            except Exception as e:  # noqa: BLE001
                logger.warning("[search] %s: %s", type(e).__name__, str(e)[:120])
                results = []
        for r in results:
            if r.url and not any(s.url == r.url for s in sources):
                sources.append(r)
    return sources, used


def _merge_refreshed(existing_facts: list[Fact], new_facts: list[Fact]) -> list[Fact]:
    """重扫时不让可疑来源把已确认的分数打回去（兼容旧调用，异常审计在 run_scan 中另行收集）。"""
    kept, _ = merge_refreshed(existing_facts, new_facts)
    return kept


def _group_outliers(products: list[ResolvedProduct],
                    facts_map: dict[str, dict[str, float]]) -> list[dict]:
    """同品类 >=3 个产品时，监测同口径跑分明显偏离组内中位数（8 倍以上）的量级异常。"""
    out: list[dict] = []
    for kind in ("cpu", "soc", "gpu"):
        group = [p for p in products if p.kind == kind]
        if len(group) < 3:
            continue
        fields: set[str] = set()
        for p in group:
            fields.update(f for f in facts_map.get(p.id, {})
                          if f.startswith("bench."))
        for field in sorted(fields):
            pairs = [(p, float(facts_map[p.id][field])) for p in group
                     if facts_map.get(p.id, {}).get(field) not in (None, 0)]
            if len(pairs) < 3:
                continue
            ordered = sorted(v for _, v in pairs)
            median = ordered[len(ordered) // 2]
            for p, val in pairs:
                if val > median * 8 or (median > 0 and val < median / 8):
                    ratio = val / median if median else 0
                    out.append({
                        "product_id": p.id, "field": field,
                        "code": "GROUP_OUTLIER", "severity": "medium",
                        "message": (f"{field}={val:g} 为同组中位数 {median:g} 的 {ratio:.2f} 倍，"
                                    "疑似量级/口径异常"),
                        "median": median, "value": val, "ratio": round(ratio, 2),
                    })
    return out


async def run_scan(names: list[str], *, kind: str | None = None, scene: str | None = None,
                   metric: str | None = None,
                   existing: dict[str, list[Fact]] | None = None, refresh: bool = False,
                   provider: DeepSeekWebProvider | None = None, llm: LLMClient | None = None,
                   settings=None, max_products: int = 8) -> dict:
    started = time.perf_counter()
    existing = existing or {}
    settings = settings or _settings()
    scan_now = datetime.now(timezone.utc)
    thresholds = thresholds_from_settings(settings)
    min_conf = float(getattr(settings, "VERIFIED_MIN_CONFIDENCE", DEFAULT_MIN_CONFIDENCE))
    max_tier = int(getattr(settings, "VERIFIED_MAX_TIER", 2))

    if len(names) < 2:
        raise ValueError("至少两个产品才能对比")
    if len(names) > max_products:
        raise ValueError(f"一次最多对比 {max_products} 个产品")

    products: list[ResolvedProduct] = []
    for name in names:
        products.append(resolve(name, kind=kind))
    kinds = {p.kind for p in products}
    cross_platform = len(kinds) > 1
    if cross_platform and "gpu" in kinds:
        # 显卡与 CPU/SoC 没有任何同口径基准（3DMark 与 GB6 不可换算）
        raise ValueError(f"不能跨品类对比：{'、'.join(sorted(kinds))}；"
                         "CPU / SoC 之间可跨平台比 Geekbench 6，显卡只能与显卡比")
    resolved_kind = "cross" if cross_platform else kinds.pop()
    profile = profile_for_kind("cpu" if resolved_kind == "cross" else resolved_kind)
    warnings: list[str] = []
    variants = {p.variant for p in products if p.variant}
    if "desktop" in variants and "laptop" in variants:
        warnings.append(
            "本组混有桌面版与笔记本版：同名/同代产品的功耗墙、散热和持续性能不同，"
            "跑分只能作为同口径参考，不能当作同一台机器的实际体验。")
    if cross_platform:
        labels = {"cpu": "桌面 CPU", "soc": "手机 SoC"}
        parts = " vs ".join(labels.get(k, k) for k in sorted(kinds))
        warnings.append(
            f"跨平台对比（{parts}）：仅使用 Geekbench 6 单核/多核（同一 workload），"
            "不同平台的散热、功耗墙与调度差异很大，结果仅供参考，不等于实际体验。")
        metric = None

    if provider is None:
        provider = DeepSeekWebProvider(settings.DEEPSEEK_API_KEY, settings.DEEPSEEK_BASE_URL,
                                       settings.DEEPSEEK_SEARCH_MODEL, settings.DEEPSEEK_TIMEOUT,
                                       settings.DEEPSEEK_MAX_RETRIES)
    scene_hint = [k for k in ("steel_nomad", "speed_way", "time_spy")]

    sem = asyncio.Semaphore(4)
    budget = {"left": max(1, settings.SEARCH_MAX_CALLS_PER_PRODUCT * len(products))}
    sources_by_product: dict[str, list[Source]] = {}
    queries_by_product: dict[str, list[str]] = {}
    skipped: list[str] = []

    async def handle(product: ResolvedProduct) -> None:
        existing_facts = existing.get(product.id, [])
        if not refresh and _core_facts_fresh(product, existing_facts, now=scan_now,
                                              thresholds=thresholds):
            skipped.append(product.id)
            sources_by_product[product.id] = []
            queries_by_product[product.id] = []
            return
        sources, used = await _search_product(product, provider, sem, budget, scene_hint)
        sources_by_product[product.id] = sources
        queries_by_product[product.id] = used

    await asyncio.gather(*(handle(p) for p in products))

    all_facts: list[Fact] = []
    anomalies_by_product: dict[str, list[dict]] = {p.id: [] for p in products}
    for product in products:
        facts = extract(sources_by_product.get(product.id, []), product.id, profile,
                        queries_by_product.get(product.id), model_name=product.display_name,
                        variant=product.variant)
        if product.id in skipped:
            # 没重新抓取的，用库里的已选事实参与融合；否则空集会把原有数据洗掉
            facts.extend(existing.get(product.id, []))
        elif existing.get(product.id):
            # 重扫只接受没有明显偏离的新值，没覆盖到的字段沿用库里的；偏离项记入异常审计
            facts, diffs = merge_refreshed(existing[product.id], facts, now=scan_now)
            anomalies_by_product[product.id].extend(diffs)
        if llm and llm.available and not _has_core_facts(product.kind, {f.field: 1 for f in facts}):
            facts.extend(await _llm_extract(llm, product, profile,
                                            sources_by_product.get(product.id, []),
                                            settings))
        all_facts.extend(facts)

    facts_map: dict[str, dict[str, float]] = {p.id: {} for p in products}
    chosen_by_product: dict[str, dict[str, Fact]] = {}
    conflicts: list[dict] = []
    quality_reports: list[dict] = []
    drop_anomalies: list[dict] = []
    for product in products:
        product_facts = [f for f in all_facts if f.product_id == product.id]
        values, chosen, product_conflicts = fuse(product_facts)

        # 口径一致性：单核不可能 ≥ 多核，多核也不该只比单核高一点点。
        # 实际遇到的污染是文章里「285K 单核 3326」被同时抽成 9800X3D 的单核和多核。
        if resolved_kind in ("cpu", "soc"):
            single, multi = values.get("bench.gb6.single"), values.get("bench.gb6.multi")
            if single and multi and single >= multi * 0.95:
                dropped = [f.value_num for f in product_facts
                           if f.field == "bench.gb6.single"
                           and f.value_num is not None and f.value_num >= multi * 0.95]
                product_facts = [
                    f for f in product_facts
                    if not (f.field == "bench.gb6.single"
                            and f.value_num is not None and f.value_num >= multi * 0.95)
                ]
                if dropped:
                    drop_anomalies.append({
                        "product_id": product.id, "field": "bench.gb6.single",
                        "code": "GB6_SINGLE_GE_MULTI", "severity": "high",
                        "message": f"单核候选 {max(dropped):g} 不低于多核 {multi:g}，已剔除该单核值",
                    })
                values, chosen, product_conflicts = fuse(product_facts)
                single, multi = values.get("bench.gb6.single"), values.get("bench.gb6.multi")
            if single and multi and multi < single * 1.5:
                dropped = [f.value_num for f in product_facts
                           if f.field == "bench.gb6.multi"
                           and f.value_num is not None and f.value_num < single * 1.5]
                product_facts = [
                    f for f in product_facts
                    if not (f.field == "bench.gb6.multi"
                            and f.value_num is not None and f.value_num < single * 1.5)
                ]
                if dropped:
                    drop_anomalies.append({
                        "product_id": product.id, "field": "bench.gb6.multi",
                        "code": "GB6_MULTI_RATIO_LOW", "severity": "medium",
                        "message": f"多核候选 {min(dropped):g} 不足单核 {single:g} 的 1.5 倍，已剔除",
                    })
                values, chosen, product_conflicts = fuse(product_facts)
            elif multi and not single:
                # 单核被剔掉时，仍要用单核候选的上限判断多核是否明显偏低
                singles = [f.value_num for f in product_facts
                           if f.field == "bench.gb6.single" and f.value_num is not None]
                if singles and multi < max(singles) * 1.5:
                    dropped = [f.value_num for f in product_facts
                               if f.field == "bench.gb6.multi"
                               and f.value_num is not None
                               and f.value_num < max(singles) * 1.5]
                    product_facts = [
                        f for f in product_facts
                        if not (f.field == "bench.gb6.multi"
                                and f.value_num is not None
                                and f.value_num < max(singles) * 1.5)
                    ]
                    if dropped:
                        drop_anomalies.append({
                            "product_id": product.id, "field": "bench.gb6.multi",
                            "code": "GB6_MULTI_RATIO_LOW", "severity": "medium",
                            "message": f"多核候选 {min(dropped):g} 不足单核上限 {max(singles):g} 的 1.5 倍，已剔除",
                        })
                    values, chosen, product_conflicts = fuse(product_facts)

        facts_map[product.id] = values
        chosen_by_product[product.id] = chosen
        conflicts.extend([{
            "product_id": c.product_id, "field": c.field, "chosen": c.chosen,
            "candidates": c.candidates, "severity": c.severity, "spread_pct": c.spread_pct,
        } for c in product_conflicts])
        report = review_product(
            product.id, product.kind, chosen, product_conflicts,
            profile=profile_for_kind(product.kind),
            extra_anomalies=anomalies_by_product.get(product.id),
            now=scan_now, thresholds=thresholds,
            max_tier=max_tier, min_confidence=min_conf,
        )
        report["anomalies"] = [*report.get("anomalies", []),
                               *[a for a in drop_anomalies if a["product_id"] == product.id]]
        quality_reports.append(report)

    # 同品类多产品量级离群监测（需 >=3 个同品类产品，避免小样本误报）
    group_anomalies = _group_outliers(products, facts_map)
    quality = summarize_quality(
        quality_reports, conflicts, thresholds=thresholds, min_confidence=min_conf,
        extra_anomalies=group_anomalies,
    )
    qsum = quality["summary"]
    if qsum["stale"]:
        warnings.append(f"质量监测：{qsum['stale']} 条已选事实超过新鲜度上限，建议重新扫描或人工复核。")
    if qsum["high_conflicts"]:
        warnings.append(f"质量监测：存在 {qsum['high_conflicts']} 条高严重度来源冲突，已按来源层级选值并下调置信度。")
    if qsum["anomalies"]:
        warnings.append(f"质量监测：常理/异常检查发现 {qsum['anomalies']} 项异常标记，相关事实已降权，复核前不进入严格信源。")

    score_result = score_products(facts_map, profile, resolved_kind, scene, metric)
    score_result["notes"] = list(score_result.get("notes") or []) + warnings
    missing: list[str] = []
    missing_fields = MISSING_FIELDS.get(resolved_kind, [])
    if resolved_kind == "gpu":
        missing_fields = ["spec.vram_gb", "spec.tdp_w", "spec.node_nm"]
        scene_key = score_result.get("scene")
        metric_key = score_result.get("metric") or "overall"
        if scene_key:
            missing_fields = [*missing_fields, f"bench.3dmark.{scene_key}.{metric_key}"]
    for product in products:
        for field in missing_fields:
            if facts_map[product.id].get(field) is None:
                missing.append(f"{product.display_name}:{field}")

    summary_products = []
    for product in products:
        qfields = (quality["products"].get(product.id) or {}).get("fields") or {}
        summary_products.append({
            "id": product.id,
            "display_name": product.display_name,
            "vendor": product.vendor,
            "kind": product.kind,
            "variant": product.variant,
            "variant_label": variant_label(product.variant),
            "aliases": product.aliases,
            "facts": {f: _fact_payload(chosen_by_product[product.id][f], qfields.get(f))
                      for f in chosen_by_product[product.id]},
            "coverage": round(len(facts_map[product.id]) / max(len(profile.all_field_keys(resolved_kind)), 1), 2),
        })

    summary = {"kind": resolved_kind, "products": summary_products,
               "scores": score_result, "missing": missing,
               "cross_platform": cross_platform, "warnings": warnings}

    prompt_versions: dict[str, dict] = {}
    verdict_prompt = None
    try:
        for key in ("extract_facts", "verdict"):
            asset = load_prompt(key, settings.PROMPT_VERSION or None)
            prompt_versions[key] = {"version": asset.version, "sha256": asset.sha256[:12]}
            if key == "verdict":
                verdict_prompt = asset.text
    except Exception as e:  # noqa: BLE001
        logger.warning("[prompt] %s", str(e)[:160])

    verdict = None
    if llm and llm.available and verdict_prompt:
        verdict = await llm_verdict(summary, verdict_prompt, llm)
    if not verdict:
        verdict = template_verdict(summary)

    elapsed = round((time.perf_counter() - started) * 1000, 1)
    trace = {
        "trace_id": f"scan-{int(time.time() * 1000)}",
        "kind": resolved_kind,
        "scene": score_result.get("scene"),
        "product_ids": [p.id for p in products],
        "variants": {p.id: p.variant for p in products},
        "search_calls": settings.SEARCH_MAX_CALLS_PER_PRODUCT * len(products) - budget["left"],
        "queries": queries_by_product,
        "skipped_search": skipped,
        "prompt_versions": prompt_versions,
        "llm": bool(llm and llm.available),
        "latency_ms": elapsed,
        "at": datetime.now(timezone.utc).isoformat(),
        "schema_version": settings.SCHEMA_VERSION,
        "weights_version": settings.WEIGHTS_VERSION,
        "quality_version": QUALITY_VERSION,
        "quality": qsum,
    }

    return {
        "kind": resolved_kind,
        "scene": score_result.get("scene"),
        "products": summary_products,
        "scores": score_result,
        "verdict": verdict,
        "conflicts": conflicts,
        "notes": score_result.get("notes", []),
        "warnings": warnings,
        "cross_platform": cross_platform,
        "quality": quality,
        "trace": trace,
        "facts": all_facts,
        "evidence": collect_evidence(sources_by_product),
    }


async def _llm_extract(llm: LLMClient, product: ResolvedProduct, profile,
                       sources: list[Source], settings) -> list[Fact]:
    if not sources:
        return []
    try:
        prompt = load_prompt("extract_facts", settings.PROMPT_VERSION or None)
    except Exception:  # noqa: BLE001
        return []
    text = "\n\n".join(f"[{s.title}]({s.url})\n{s.content[:1200]}" for s in sources[:3])
    data = await llm.chat_json(prompt.text, f"产品：{product.display_name}\n\n{text}")
    if not data:
        return []
    out: list[Fact] = []
    for item in (data.get("facts") or [])[:12]:
        field = str(item.get("field") or "")
        spec = profile.spec_for(field)
        if not spec:
            continue
        try:
            value = float(item.get("value"))
        except (TypeError, ValueError):
            continue
        if (spec.lo is not None and value < spec.lo) or (spec.hi is not None and value > spec.hi):
            continue
        out.append(Fact(product_id=product.id, field=field, value_num=value,
                        value_raw=str(item.get("value")), unit=spec.unit, method="llm",
                        confidence=0.75, tier=3, evidence_span=str(item.get("evidence") or "")[:240],
                        extractor="llm.extract_facts", retrieved_at=datetime.now(timezone.utc)))
    return out


def _settings():
    from app.config import settings
    return settings
