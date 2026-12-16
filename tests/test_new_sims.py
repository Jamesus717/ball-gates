import random

import gate_flood
import gate_focus
import gate_rings


def play(sim, cap=60.0):
    while not sim.placed and sim.t < cap:
        sim.step()
    return sim


def test_focus_meets_in_ellipse_only():
    seed, knobs, info = gate_focus.find_focus(random.Random(1))
    sim = gate_focus.Focus(seed, knobs)
    spreads = []
    while not sim.placed:
        for kind, _, _ in sim.step():
            if kind in ("break", "crack"):
                spreads.append((kind, sim.spread()))
    meets = [s for k, s in spreads if k == "break"]
    misses = [s for k, s in spreads if k == "crack"]
    assert len(meets) == knobs["meets"] and max(meets) < 0.02      # all balls in one dot, every time
    assert max(misses) > 0.5                                         # the stadium scatters them
    again = play(gate_focus.Focus.from_dict(sim.to_dict()))
    assert again.to_dict()["results"] == sim.to_dict()["results"]


def test_flood_finds_both_outcomes_and_replays():
    for want in (True, False):
        seed, knobs, info = gate_flood.find_flood(random.Random(3), want)
        sim = play(gate_flood.Flood(seed, knobs, {"format": "flood"}))
        assert sim.placed and sim.made_it == want
        assert (sim.rows_short() == 0) == want and sim.rows_short() <= 3
        again = play(gate_flood.Flood.from_dict(sim.to_dict()))
        assert again.to_dict() == sim.to_dict()


def test_floatrings_keeps_its_gravity():
    rng = random.Random(2)
    found = gate_rings.find_rings(rng, cls=gate_rings.FloatRings, extra={"gravity": 0.0})
    assert found
    seed, rings, info = found
    sim = gate_rings.FloatRings(seed, rings, {"format": "floatrings", "gravity": 0.0})
    d = play(sim).to_dict()
    assert d["format"] == "floatrings" and d["gravity"] == 0.0
    again = play(gate_rings.FloatRings.from_dict(d))
    assert again.gravity == 0.0 and again.to_dict()["results"] == d["results"]


def test_galton_close_and_replays():
    import gate_galton
    seed, knobs, info = gate_galton.find_galton(random.Random(4))
    sim = play(gate_galton.Galton(seed, knobs, {"format": "galton"}))
    d = sim.to_dict()
    assert sim.placed and 1 <= d["results"]["margin"] <= 4 and sum(sim.counts) == knobs["n"]
    assert abs(sum(sim.expected()) - 1) < 1e-9
    assert play(gate_galton.Galton.from_dict(d)).to_dict() == d


def test_ramps_close_race_and_bowl_meets():
    import gate_ramps
    seed, knobs, info = gate_ramps.find_ramps(random.Random(5))
    sim = play(gate_ramps.Ramps(seed, knobs, {"format": "ramps"}))
    d = sim.to_dict()
    assert sim.placed and d["results"]["winner"] != "STRAIGHT"
    assert d["results"]["bowl_meetings"] == knobs["meets"]
    assert play(gate_ramps.Ramps.from_dict(d)).to_dict() == d


def test_chaos_splits_in_range_and_replays():
    import gate_chaos
    seed, knobs, info = gate_chaos.find_chaos(random.Random(6))
    sim = play(gate_chaos.Chaos(seed, knobs, {"format": "chaos"}))
    d = sim.to_dict()
    assert sim.placed and 7.0 <= sim.split_at <= 16.0
    assert play(gate_chaos.Chaos.from_dict(d)).to_dict() == d
