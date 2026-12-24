import pytest

import boss
import buffer_post
import rhythm

CASES = [(b, s) for b in boss.BOSSES for s in range(25)]


@pytest.mark.parametrize("name,seed", CASES)
def test_battle_is_playable(name, seed):
    c = boss.make_chart(name, seed)
    assert c == boss.make_chart(name, seed)
    assert 40 < c["seconds"] < 58
    moves = [m for _, m in c["rounds"]]
    assert len(set(moves)) == 4 and {"toes", "thumb", "clench"} < set(moves)
    start = c["rounds"][moves.index("thumb")][0]
    stop = c["rounds"][moves.index("thumb") + 1][0]
    taps = [n for n in c["notes"] if start <= n[0] < stop]
    assert {n[1] for n in taps} == {0, 1, 2, 3}                         # every finger gets used
    for (a, _, dur), (b, _, _) in zip(taps, taps[1:]):                  # one thumb: one finger at a time
        assert b - (a + dur) >= boss.GAP - .001
    assert all(n[1] < 2 for n in c["notes"] if not start <= n[0] < stop)
    for lane in range(4):
        mine = [n for n in c["notes"] if n[1] == lane]
        for (a, _, dur), (b, _, _) in zip(mine, mine[1:]):
            assert b - (a + dur) >= boss.GAP - .001                     # time to let go before the next one
    for a, b in c["still"]:                                            # stay still means nothing to press
        assert all(at + dur <= a or at >= b - .001 for at, _, dur in c["notes"])
    assert len(c["still"]) == 2
    assert all(at + dur < c["end"] for at, _, dur in c["notes"])


@pytest.mark.parametrize("name", boss.BOSSES)
def test_rounds_get_harder(name):
    work = [0.0] * 4                                                   # seconds of holding plus number of presses, per second
    for seed in range(25):
        c = boss.make_chart(name, seed)
        for r in range(4):
            bars = [b for b in c["bars"] if b[2] == r + 1 and b[0] < c["finish"]]
            for t, spb, _ in bars:
                got = [n for n in c["notes"] if t - .001 <= n[0] < t + 4 * spb - .001]
                work[r] += sum(1 + n[2] for n in got) / (4 * spb * len(bars))
    assert work == sorted(work) and work[3] > 1.5 * work[0]


def test_health_only_falls_and_ends_at_zero():
    c = boss.make_chart("gongzo", 3)
    hp = [boss.health(c, t / 10) for t in range(int(c["end"] * 10) + 1)]
    assert hp[0] == 1 and hp == sorted(hp, reverse=True) and boss.health(c, c["end"]) < 1e-9
    assert boss.health(c, c["finish"]) > .15                            # the finisher matters


@pytest.mark.parametrize("name", boss.BOSSES)
def test_every_scene_draws(name):
    c = boss.make_chart(name, 2)
    show = boss.Battle(c)
    for t in [0, c["still"][0][0] + 1, c["finish"] + 1, c["end"], c["seconds"]] + [s + 4 for s, _ in c["rounds"]]:
        assert show.frame(t).size == (1080, 1920)


def test_captions_and_turns():
    for name in boss.BOSSES:
        meta = boss.meta_for(boss.make_chart(name, 1))
        assert len(meta["title"]) <= 100 and "stay still" in meta["caption"]
        assert buffer_post.is_duel(f"boss_{name}_x.mp4", meta)           # keeps its YouTube place
    assert sorted(b for d in (10, 11) for b in boss.daily_bosses(d, 2)) == sorted(boss.BOSSES)
