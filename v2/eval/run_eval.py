"""离线抽取评估：golden 文档 → 字段级召回/准确率。

用法：python -m eval.run_eval（在 v2 目录，PYTHONPATH=.）
CI 建议：recall < 0.8 直接失败，避免"改规则把分抽丢了"悄悄上线。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from agent.domains.electronics import PROFILE
from agent.extract.rules import extract
from agent.types import Source

GOLDEN_DIR = Path(__file__).parent / "golden"
THRESHOLD = 0.8


def run() -> int:
    files = sorted(GOLDEN_DIR.glob("*.json"))
    total_expected = total_hit = total_predicted = total_correct = 0
    per_field: dict[str, list[int]] = {}

    print(f"{'fixture':<22}{'expect':>7}{'hit':>5}{'wrong':>7}{'miss':>6}")
    for path in files:
        case = json.loads(path.read_text(encoding="utf-8"))
        facts = extract([Source(title=case["title"], url=case["url"], content=case["content"])],
                        case["id"], PROFILE)
        got = {f.field: f.value_num for f in facts}
        expect = {k: float(v) for k, v in case["expect"].items()}

        hit = wrong = miss = 0
        for field, want in expect.items():
            per_field.setdefault(field, [0, 0])
            per_field[field][1] += 1
            if field not in got:
                miss += 1
            elif abs(got[field] - want) <= max(1.0, abs(want) * 0.01):
                hit += 1
                per_field[field][0] += 1
            else:
                wrong += 1
        extra = len(set(got) - set(expect))
        total_expected += len(expect)
        total_hit += hit
        total_predicted += len(got)
        total_correct += hit
        print(f"{path.stem:<22}{len(expect):>7}{hit:>5}{wrong:>7}{miss:>6}  extra={extra}")

    recall = total_hit / total_expected if total_expected else 0
    precision = total_correct / total_predicted if total_predicted else 0
    print(f"\nrecall={recall:.2%} precision={precision:.2%} "
          f"expected={total_expected} hit={total_hit} predicted={total_predicted}")
    for field, (h, n) in sorted(per_field.items()):
        print(f"  {field:<26}{h}/{n}")
    return 0 if recall >= THRESHOLD else 1


if __name__ == "__main__":
    sys.exit(run())
