"""一次性导入旧 SQLite 的对比历史，写进统一 PG 的 comparisons 表。

只导历史，不导旧产品字段：旧册的字段口径（重量/屏幕/拍照）不属于 V2 profile。
运行：docker cp backend/products.db p3v2-backend:/tmp/legacy.db
      docker exec p3v2-backend python /tmp/import_legacy_sqlite.py /tmp/legacy.db
"""
from __future__ import annotations

import asyncio
import json
import sqlite3
import sys
from datetime import datetime, timezone

from app.db.models import Comparison
from app.db.session import SessionLocal
from agent.resolve import resolve


def _parse_dt(value: str | None):
    if not value:
        return datetime.now(timezone.utc)
    try:
        return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.now(timezone.utc)


async def main(path: str) -> None:
    conn = sqlite3.connect(path)
    cur = conn.cursor()
    cur.execute("select id, query_text, product_names, result_json, created_at from comparisons")
    rows = cur.fetchall()
    conn.close()

    inserted = skipped = 0
    async with SessionLocal() as db:
        for legacy_id, query_text, names_json, result_json, created_at in rows:
            cache_key = f"legacy-{legacy_id:04d}"
            if await db.get(Comparison, cache_key):
                skipped += 1
                continue
            try:
                names = json.loads(names_json)
                result = json.loads(result_json)
            except (TypeError, json.JSONDecodeError):
                skipped += 1
                continue
            if not isinstance(result, dict):
                skipped += 1
                continue
            product_ids = []
            for name in names:
                try:
                    product_ids.append(resolve(name, kind="soc").id)
                except ValueError:
                    product_ids.append("")
            result["_legacy"] = True
            result["_query_text"] = query_text
            result["product_names"] = names
            db.add(Comparison(cache_key=cache_key, kind="legacy", product_ids=product_ids,
                              result=result, created_at=_parse_dt(created_at),
                              expires_at=None))
            inserted += 1
        await db.commit()
    print(f"legacy history inserted={inserted} skipped={skipped} total={len(rows)}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/legacy.db"))
