import random
from datetime import date

import batch
from formats import REGISTRY


def test_registry_has_the_formats():
    assert {"duel", "trio", "rings", "floatrings", "focus", "flood"} <= set(REGISTRY)
    assert len({f.slot for f in REGISTRY.values()}) == len(REGISTRY)
    assert len({f.prefix for f in REGISTRY.values()}) == len(REGISTRY)


def test_daily_picks_distinct_and_avoids_yesterday(tmp_path):
    p = str(tmp_path / "log.json")
    first = batch.pick_daily(random.Random(1), 2, date(2026, 1, 1), p)
    assert len(set(first)) == 2
    for seed in range(20):
        nxt = batch.pick_daily(random.Random(seed), 1, date(2026, 1, 2), p)
        assert nxt[0] not in first             # the one format left over is the only fresh one
