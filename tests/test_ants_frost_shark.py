import random

import gate_ants
import gate_frost
import gate_shark
import gate_video
from formats import REGISTRY


def play(sim, cap=90.0):
    while not sim.placed and sim.t < cap:
        sim.step()
    return sim


def test_registered_and_renderable():
    assert {"ants", "frost", "shark"} <= set(REGISTRY)
    assert {"ants", "frost", "shark"} <= set(gate_video.SIMS)


def test_ants_escapes_after_its_road_and_replays():
    seed, knobs, info = gate_ants.find_ants(random.Random(3))
    assert gate_ants.STEPS[0] <= knobs["steps"] <= gate_ants.STEPS[1]
    sim = play(gate_ants.Ants(seed, knobs, {"format": "ants"}))
    d = sim.to_dict()
    assert sim.placed and d["results"]["steps"] == knobs["steps"] and d["results"]["wall"] == info["wall"]
    assert sim.highway_at and sim.highway_at < sim.count
    assert abs(sim.escaped_at - knobs["length"]) < 0.05                # the escape lands at the end of the plan
    assert play(gate_ants.Ants.from_dict(d)).to_dict() == d


def test_frost_touches_a_wall_with_a_near_miss_and_replays():
    seed, knobs, info = gate_frost.find_frost(random.Random(4))
    sim = play(gate_frost.Frost(seed, knobs, {"format": "frost"}))
    d = sim.to_dict()
    assert sim.placed and d["results"]["wall"] == info["wall"]
    gaps = d["results"]["gaps"]
    assert gaps[info["wall"] - 1] == 0 and sorted(gaps)[1] == info["runner_up_gap"]
    assert play(gate_frost.Frost.from_dict(d)).to_dict() == d


def test_shark_count_matches_search_and_replays():
    seed, knobs, info = gate_shark.find_shark(random.Random(5))
    sim = play(gate_shark.Shark(seed, knobs, {"format": "shark"}))
    d = sim.to_dict()
    assert sim.placed and d["results"]["survivors"] == info["survivors"] <= gate_shark.SURVIVORS[1]
    assert d["results"]["eaten"] + d["results"]["survivors"] == knobs["n"]
    assert sim.end_at <= gate_shark.LIMIT + 1e-9
    assert play(gate_shark.Shark.from_dict(d)).to_dict() == d
