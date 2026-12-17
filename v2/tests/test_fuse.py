"""融合单测：冲突显式化、来源层级优先。"""
from agent.fuse import fuse
from agent.types import Fact


def test_tier_wins_on_conflict():
    facts = [
        Fact(product_id="p", field="bench.gb6.single", value_num=2980, value_raw="2980",
             tier=1, confidence=0.95, source_url="https://browser.geekbench.com/x"),
        Fact(product_id="p", field="bench.gb6.single", value_num=3600, value_raw="3600",
             tier=4, confidence=0.55, source_url="https://forum.example.com/x"),
    ]
    values, chosen, conflicts = fuse(facts)
    assert values["bench.gb6.single"] == 2980
    assert chosen["bench.gb6.single"].tier == 1
    assert conflicts and conflicts[0].field == "bench.gb6.single"


def test_close_values_do_not_raise_conflict():
    facts = [
        Fact(product_id="p", field="bench.gb6.multi", value_num=18500, value_raw="18500", tier=2,
             source_url="https://www.techpowerup.com/x"),
        Fact(product_id="p", field="bench.gb6.multi", value_num=18600, value_raw="18600", tier=2,
             source_url="https://www.notebookcheck.net/x"),
    ]
    _, _, conflicts = fuse(facts)
    assert conflicts == []
