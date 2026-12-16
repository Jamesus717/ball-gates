import random

import pytest

import gate_mystery
import gate_sorting
import gate_video
from formats import REGISTRY
from gate_shapes import SHAPES


def play(sim, cap=45.0):
    events = []
    while not sim.placed and sim.t < cap:
        events += sim.step()
    return events


def test_registered_and_rendered_by_their_own_sims():
    for name in ("mystery", "sorting"):
        assert name in REGISTRY and name in gate_video.SIMS
    assert len({f.slot for f in REGISTRY.values()}) == len(REGISTRY)


@pytest.mark.parametrize("shape", SHAPES)
def test_every_outline_fits_and_the_circles_rebuild_it(shape):
    pts = gate_mystery.outline(shape, rot=10, mirror=True)
    assert len(pts) == gate_mystery.N
    assert max(abs(p.real) for p in pts) <= gate_mystery.SIZE / 2 + 1
    assert max(abs(p.imag) for p in pts) <= gate_mystery.SIZE / 2 + 1
    centre, terms = gate_mystery.series(pts)
    # all the circles together land on the outline (the one left out, the Nyquist term, is tiny)
    for i in (0, 40, 133, 200):
        z = centre + sum(c * gate_mystery.cmath.exp(2j * gate_mystery.math.pi * k * i / gate_mystery.N) for k, c in terms)
        assert abs(z - pts[i]) < 6


def test_mystery_replays_from_its_json():
    seed, knobs, _ = gate_mystery.find_mystery(random.Random(4))
    a = gate_mystery.Mystery(seed, knobs, {"theme": "dark", "format": "mystery"})
    events = play(a)
    assert a.placed and ("podium", -1, 0) in events
    b = gate_mystery.Mystery.from_dict(a.to_dict())
    assert play(b) == events and b.done_at == a.done_at


def test_mystery_skips_recent_shapes():
    used = [s for s in SHAPES if s != "key"]
    assert gate_mystery.find_mystery(random.Random(1), used)[1]["shape"] == "key"
    assert gate_mystery.find_mystery(random.Random(1), list(SHAPES))[1]["shape"] in SHAPES


@pytest.mark.parametrize("kind", gate_sorting.KINDS)
def test_every_algorithm_sorts_every_input(kind):
    for seed in range(5):
        values = gate_sorting.make_values(seed, kind)
        for name, (_, algo) in gate_sorting.ALGOS.items():
            a = list(range(len(values)))
            for _ in algo(a, lambda i: values[a[i]]):
                pass
            assert [values[b] for b in a] == sorted(values), name


def test_sorting_finds_a_close_race_and_replays_it():
    last = None
    for n in range(12):
        seed, knobs, info = gate_sorting.find_sorting(random.Random(n), last)
        assert knobs["kind"] != last
        last = knobs["kind"]
        a = gate_sorting.Sorting(seed, knobs, {"format": "sorting"})
        events = play(a)
        assert a.placed
        times = sorted(a.done)
        assert times[0] >= gate_sorting.FIRST_MIN - 0.1 and times[-1] <= gate_sorting.SLOWEST + 0.1
        assert knobs["algos"][a.order[0]] == info["winner"]
        if n < 2:
            b = gate_sorting.Sorting.from_dict(a.to_dict())
            assert play(b) == events and b.done == a.done


@pytest.mark.parametrize("name", ["mystery", "sorting"])
def test_show_draws_full_frames(name):
    module, sim_class, show_class = gate_video.SIMS[name]
    mod = __import__(module)
    rng = random.Random(7)
    found = gate_mystery.find_mystery(rng) if name == "mystery" else gate_sorting.find_sorting(rng)
    show = getattr(mod, show_class)(getattr(mod, sim_class)(found[0], found[1], {"theme": "light"}), intro=1.0)
    assert show.frame().size == (1080, 1920)
    while not show.done:
        show.advance()
    for _ in range(120):
        show.advance()
    assert show.frame().size == (1080, 1920)
