import random

import gate_harmono
import gate_jumps
import gate_pendwave
from formats import REGISTRY


def play(sim, cap=90.0):
    while not sim.placed and sim.t < cap:
        sim.step()
    return sim


def test_registered():
    assert {"pendwave", "jumps", "harmono"} <= set(REGISTRY)


def test_pendwave_lines_up_and_replays():
    seed, knobs, info = gate_pendwave.find_pendwave(random.Random(7))
    sim = gate_pendwave.PendWave(seed, knobs, {"format": "pendwave"})
    lines = []
    while not sim.placed:
        lines += [i for kind, i, _ in sim.step() if kind == "lines"]
    assert lines == [4, 3, 2, 3, 4]
    assert abs(sim.done_at - knobs["T"]) < 0.02
    assert all(abs(sim.pos(i, knobs["T"]) - 1) < 1e-9 for i in range(knobs["n"]))   # all back in line
    d = sim.to_dict()
    assert play(gate_pendwave.PendWave.from_dict(d)).to_dict() == d


def test_jumps_every_shape_fills_and_replays():
    for shape in gate_jumps.SHAPES:
        knobs = {"shape": shape, "rot": 0, "total": 5000, "hue": 0.1}
        sim = play(gate_jumps.Jumps(11, knobs, {"format": "jumps"}))
        d = sim.to_dict()
        assert sim.placed and d["results"]["dots"] == 5000
        b = gate_jumps.BOX
        assert all(b[0] < x < b[2] and b[1] < y < b[3] for x, y in sim.corners)
        assert play(gate_jumps.Jumps.from_dict(d)).to_dict() == d


def test_jumps_avoids_recent_shapes():
    used = ["triangle", "carpet", "box", "pentagon"]
    for s in range(10):
        assert gate_jumps.find_jumps(random.Random(s), used)[1]["shape"] == "hexagon"


def test_harmono_fits_counts_loops_and_replays():
    seed, knobs, info = gate_harmono.find_harmono(random.Random(8))
    sim = play(gate_harmono.Harmono(seed, knobs, {"format": "harmono"}))
    d = sim.to_dict()
    assert sim.placed and d["results"]["loops"] == info["loops"] >= 10
    assert 22 <= knobs["length"] <= 30
    assert play(gate_harmono.Harmono.from_dict(d)).to_dict() == d
