import array
import random
import subprocess
import wave

import pytest

import buffer_post
import rhythm
import rhythm_sound

CASES = [(g, s) for g in rhythm.GAMES for s in range(25)]


@pytest.mark.parametrize("game,seed", CASES)
def test_chart_is_playable(game, seed):
    c, g = rhythm.make_chart(game, seed), rhythm.GAMES[game]
    assert c == rhythm.make_chart(game, seed)
    assert 30 < c["seconds"] < 58                                       # a Short, with room to spare
    for lane in range(c["lanes"]):
        mine = [n for n in c["notes"] if n[1] == lane]
        assert mine                                                    # every column gets used
        for (a, _, dur), (b, _, _) in zip(mine, mine[1:]):
            assert b - (a + dur) >= g["gap"] - .001                     # time to let go before the next one
    assert all(at + dur < c["end"] for at, _, dur in c["notes"])
    if game == "fingers":                                              # one thumb: never two fingers at once
        assert all(b[0] > a[0] + a[2] for a, b in zip(c["notes"], c["notes"][1:]))


@pytest.mark.parametrize("game", rhythm.GAMES)
def test_levels_get_busier(game):
    totals = [0.0] * 4
    for seed in range(25):
        c = rhythm.make_chart(game, seed)
        edges = [s for s, _ in c["levels"]] + [c["end"]]
        for i in range(4):
            totals[i] += len({n[0] for n in c["notes"] if edges[i] <= n[0] < edges[i + 1]}) / (edges[i + 1] - edges[i])
    assert totals == sorted(totals) and totals[3] > 1.8 * totals[0]


def test_move_is_fully_shut_on_the_note():
    c = rhythm.make_chart("feet", 1)
    for lane in range(2):
        mine = [n for n in c["notes"] if n[1] == lane]
        for at, _, dur in mine:
            assert rhythm.pressed(mine, at) == rhythm.pressed(mine, at + dur) == 1.0
    assert rhythm.pressed([(5.0, 0, 0.0)], 4.8) == rhythm.pressed([(5.0, 0, 0.0)], 5.3) == 0.0


@pytest.mark.parametrize("game", rhythm.GAMES)
def test_every_pose_draws(game):
    n, show = len(rhythm.GAMES[game]["lanes"]), rhythm.Show(rhythm.make_chart(game, 2))
    for i in range(n):
        for k in range(9):
            assert show.pose([k / 8 if x == i else 0 for x in range(n)]).getbbox()
    for t in (0, 10, show.c["end"], show.c["seconds"]):
        assert show.frame(t).size == (1080, 1920)


def test_music_has_a_pluck_on_the_note(tmp_path):
    """The same tune with and without its notes differs from the note's own moment on, not before."""
    c = rhythm.make_chart("wink", 4)
    first = c["notes"][0][0]
    tracks = []
    for notes in (c["notes"], []):
        p = str(tmp_path / "a.wav")
        rhythm_sound.compose({**c, "notes": notes, "seconds": first + .5, "end": first + .4}, p)
        with wave.open(p) as w:
            tracks.append(array.array("h", w.readframes(w.getnframes())))
    diff = [abs(a - b) for a, b in zip(*tracks)]
    at = int(first * rhythm_sound.RATE)
    assert max(diff[at:at + 2000]) > 3000


def test_post_uses_the_rhythm_caption():
    sent = {}
    bf = buffer_post.Buffer("x")
    bf.gql = lambda q, v=None: sent.update(v["input"]) or {"createPost": {"post": {"id": 1}}}
    meta = rhythm.meta_for(rhythm.make_chart("wink", 1))
    bf.post({"service": "instagram", "id": "c"}, "a", meta, False)
    assert sent["text"] == meta["caption"] and "ball" not in sent["text"].lower()
    assert len(meta["title"]) <= 100
    assert buffer_post.is_duel("rhythm_wink_x.mp4", meta)               # keeps its YouTube place


def test_daily_takes_turns():
    days = [g for d in (100, 101) for g in rhythm.daily_games(d, 2)]
    assert sorted(days) == ["clench", "feet", "fingers", "wink"]       # two days, every daily game once


def test_eyebrows_join_at_level_three_without_speeding_up():
    assert len(set(rhythm.GAMES["wink"]["bpm"])) == 1
    for seed in range(25):
        c = rhythm.make_chart("wink", seed)
        brows = [n[0] for n in c["notes"] if n[1] == 1]
        assert brows and min(brows) >= c["levels"][2][0] - .001


@pytest.mark.parametrize("game", [g for g in rhythm.GAMES if g != "fingers"])
def test_hard_levels_hold_one_side_while_the_other_taps(game):
    for seed in range(25):
        c = rhythm.make_chart(game, seed)
        taps = [n for a, x, dur in c["notes"] if dur for n in c["notes"] if n[1] != x and a < n[0] < a + dur]
        hard = c["levels"][2][0]
        assert len(taps) >= 4 and all(n[0] >= hard - .001 for n in taps)


def test_easy_levels_have_variety():
    """Level 1 isn't just left, right, left, right, and long notes turn up early."""
    early = 0
    for seed in range(25):
        c = rhythm.make_chart("wink", seed)
        one = [n for n in c["notes"] if n[0] < c["levels"][1][0]]
        assert len({n[1] for n in one}) == 2
        early += any(n[2] for n in one)
    assert early > 10


def test_clench_claps(tmp_path):
    c = rhythm.make_chart("clench", 3)
    assert c["sound"] == "clap"
    smack = rhythm_sound.hand_clap(random.Random(1))
    assert .3 < max(map(abs, smack)) < 3


def test_run_daily_makes_rhythm_games_and_never_tiktok():
    sh = open("run_daily.sh").read()
    assert "rhythm.py --daily" in sh and "--skip tiktok" in sh and "batch.py" not in sh
    subprocess.run(["bash", "-n", "run_daily.sh"], check=True)
