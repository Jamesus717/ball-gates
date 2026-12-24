import random

import gate_butterfly
import gate_fireflies
import gate_forks
import gate_video
from formats import REGISTRY


def play(sim, cap=60.0):
    while not sim.placed and sim.t < cap:
        sim.step()
    return sim


def test_registered_and_renderable():
    new = {"butterfly", "forks", "fireflies"}
    assert new <= set(REGISTRY) and new <= set(gate_video.SIMS)
    assert len({f.slot for f in REGISTRY.values()}) == len(REGISTRY)


def test_butterfly_is_close_and_replays():
    seed, knobs, info = gate_butterfly.find_butterfly(random.Random(5))
    sim = play(gate_butterfly.Butterfly(seed, knobs, {"format": "butterfly"}))
    d = sim.to_dict()
    r = d["results"]
    assert r["left"] + r["right"] == knobs["n"] and (r["left"], r["right"]) == (info["left"], info["right"])
    assert 0.02 <= abs(r["left"] - r["right"]) / knobs["n"] <= 0.20 and r["changes"] >= 2
    assert sim.mixed >= gate_butterfly.MIXED * sim.fight               # a real fight, not one clump
    assert 7 <= r["split"] <= 14.1 and 15 <= sim.t <= 30
    assert play(gate_butterfly.Butterfly.from_dict(d)).to_dict() == d


def test_forks_really_have_that_many_paths():
    for name in gate_forks.MAPS:
        sim = gate_forks.Forks(1, {"map": name, "flip": False, "length": 24.0, "hue": 0.1})
        seen = {}
        while not sim.placed:
            sim.step()
            mid = (sim.edges[sim.stage] + sim.edges[sim.stage + 1]) / 2
            if sim.stage not in seen and sim.u >= mid:                 # half way through a stage
                seen[sim.stage] = len({round(v, 5) for v in sim.orbit})
        for stage, n in enumerate(gate_forks.SPOTS):
            assert seen[stage] == n if n else seen[stage] > 100, (name, stage, seen)
        assert play(gate_forks.Forks.from_dict(sim.to_dict())).to_dict() == sim.to_dict()


def test_forks_avoids_recent_looks():
    used = [("logistic", False), ("logistic", True), ("sine", False)]
    assert gate_forks.find_forks(random.Random(1), used)[1] | {"map": "sine", "flip": True} == \
        gate_forks.find_forks(random.Random(1), used)[1]


def test_fireflies_sync_in_range_and_replay():
    seed, knobs, info = gate_fireflies.find_fireflies(random.Random(2), avoid=("rings", "sunflower", "honeycomb"))
    assert knobs["layout"] == "scatter"
    sim = play(gate_fireflies.Fireflies(seed, knobs, {"format": "fireflies"}))
    d = sim.to_dict()
    assert 12 <= d["results"]["synced"] <= 22.1 and sim.order >= 0.95 and max(sim.phase) < 3.15
    assert play(gate_fireflies.Fireflies.from_dict(d)).to_dict() == d


def test_firefly_layouts_fit_the_field():
    for name in gate_fireflies.LAYOUTS:
        pts = gate_fireflies.places(name, 120, random.Random(3))
        assert 90 <= len(pts) <= 175, name
        assert max((x - gate_fireflies.CX) ** 2 + (y - gate_fireflies.CY) ** 2 for x, y in pts) <= (gate_fireflies.R + 2) ** 2
