import random

import gate_collatz
import gate_primes
import gate_sandpile
import gate_video
from formats import REGISTRY


def play(sim, cap=90.0):
    while not sim.placed and sim.t < cap:
        sim.step()
    return sim


def test_registered_and_renderable():
    assert {"sandpile", "collatz", "primes"} <= set(REGISTRY)
    assert {"sandpile", "collatz", "primes"} <= set(gate_video.SIMS)
    assert len({f.slot for f in REGISTRY.values()}) == len(REGISTRY)


def test_sandpile_touches_at_the_searched_count_and_replays():
    seed, knobs, info = gate_sandpile.find_sandpile(random.Random(4))
    sim = play(gate_sandpile.Sandpile(seed, knobs, {"format": "sandpile"}))
    d = sim.to_dict()
    assert sim.placed and d["results"]["grains"] == info["grains"]
    assert gate_sandpile.GRAINS[0] <= info["grains"] <= gate_sandpile.GRAINS[1]
    assert abs(sim.touched_at - knobs["length"]) < 0.1                 # the touch lands at the planned time
    assert max(sim.pile.g[i] for i in range(len(sim.pile.g)) if not gate_sandpile.EDGE[i]) <= 3
    assert play(gate_sandpile.Sandpile.from_dict(d)).to_dict() == d


def test_collatz_longest_is_last_not_biggest_and_replays():
    seed, knobs, info = gate_collatz.find_collatz(random.Random(5))
    st = info["steps"]
    assert len(set(st)) == 4 and info["longest"] != max(knobs["nums"])
    top = sorted(st)
    assert 1 <= top[-1] - top[-2] <= 5 and gate_collatz.LONGEST[0] <= top[-1] <= gate_collatz.LONGEST[1]
    sim = play(gate_collatz.Collatz(seed, knobs, {"format": "collatz"}))
    d = sim.to_dict()
    assert sim.placed and d["results"]["order"][-1] == info["longest"]
    assert [len(gate_collatz.path(n)) - 1 for n in d["results"]["order"]] == sorted(st)
    assert play(gate_collatz.Collatz.from_dict(d)).to_dict() == d


def test_collatz_path():
    assert len(gate_collatz.path(27)) - 1 == 111 and max(gate_collatz.path(27)) == 9232


def test_primes_counts_and_euler_line():
    knobs = {"start": 41, "n": 61, "turn": 0, "mirror": False, "length": 22.0, "hue": 0.1}
    sim = play(gate_primes.Primes(1, knobs, {"format": "primes"}))
    d = sim.to_dict()
    ok = gate_primes.sieve(41 + 61 * 61)
    assert sim.placed and d["results"]["primes"] == sum(ok[41:41 + 61 * 61])
    assert d["results"]["line"] >= 30                                    # n^2 + n + 41 lines up on a diagonal
    assert len(set(sim.cells)) == 61 * 61
    assert play(gate_primes.Primes.from_dict(d)).to_dict() == d


def test_primes_avoids_recent_starts():
    seed, knobs, info = gate_primes.find_primes(random.Random(2), avoid=(1, 41))
    assert knobs["start"] not in (1, 41)
