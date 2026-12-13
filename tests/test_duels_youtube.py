"""Duels first on YouTube: duels never skip YouTube (moved to the next day with room), classics are capped per day."""
from collections import Counter
from datetime import date, datetime

import buffer_post as bp
from test_youtube_cap import CHANS, DAY_A, DAY_B, due, services, write_csv

SLOTS = "12:00,15:00,17:00,20:00"


def at(d, hour):
    return datetime(d.year, d.month, d.day, hour, 0).astimezone()


def yt_row(d, hour, file):
    return ["2026-12-10T09:00:00", file, "youtube", "c", "id", "scheduled", due(d, hour), "t"]


def test_other_formats_are_priority_too():
    for fmt in ("trio", "rings", "someday"):
        assert bp.is_duel(f"queue/{fmt}_2026-12-13_1.mp4")
        assert bp.is_duel("x.mp4", {"race": {"format": fmt}})
    assert not bp.is_duel("queue/short_2026-12-13_1.mp4")


def test_is_duel():
    assert bp.is_duel("queue/duel_2026-12-11_1.mp4")
    assert bp.is_duel("x.mp4", {"race": {"format": "duel"}})
    assert not bp.is_duel("queue/short_2026-12-11_1.mp4", {"race": {"format": "classic"}})


def test_classic_counts_leave_out_duels(tmp_path):
    p = write_csv(tmp_path / "p.csv", [yt_row(DAY_A, 12, "duel_a.mp4"), yt_row(DAY_A, 15, "short_b.mp4")])
    assert bp.youtube_counts(p)[DAY_A] == 2
    assert bp.youtube_counts(p, classic_only=True)[DAY_A] == 1
    assert bp.youtube_slots(p) == {due(DAY_A, 12)[:16], due(DAY_A, 15)[:16]}


def test_duel_on_full_day_moves_to_next_day():
    counts, classic = Counter({DAY_A: 3}), Counter({DAY_A: 1})
    used = {bp.utc(at(DAY_A, h))[:16] for h in (12, 15, 17)}
    use, yt_when, msg = bp.plan_youtube(CHANS, at(DAY_A, 20), DAY_A, True, counts, classic, 3, 1, SLOTS, used)
    assert "youtube" in services(use)
    assert yt_when == at(DAY_B, 12)
    assert "duel moved" in msg


def test_duel_skips_taken_youtube_minute():
    counts = Counter({DAY_A: 3, DAY_B: 1})
    used = {bp.utc(at(DAY_B, 12))[:16]}
    _, yt_when, _ = bp.plan_youtube(CHANS, at(DAY_A, 20), DAY_A, True, counts, Counter(), 3, 1, SLOTS, used)
    assert yt_when == at(DAY_B, 15)


def test_duel_with_room_keeps_its_slot():
    use, yt_when, msg = bp.plan_youtube(CHANS, at(DAY_A, 12), DAY_A, True, Counter({DAY_A: 2}), Counter(), 3, 1,
                                        SLOTS, set())
    assert "youtube" in services(use) and yt_when == at(DAY_A, 12) and msg is None


def test_second_classic_of_day_skips_youtube():
    use, yt_when, msg = bp.plan_youtube(CHANS, at(DAY_A, 17), DAY_A, False, Counter({DAY_A: 1}),
                                        Counter({DAY_A: 1}), 3, 1, SLOTS, set())
    assert services(use) == ["tiktok", "instagram"]
    assert "classic" in msg


def test_classic_limit_off():
    use, _, msg = bp.plan_youtube(CHANS, at(DAY_A, 17), DAY_A, False, Counter({DAY_A: 2}),
                                  Counter({DAY_A: 2}), 3, -1, SLOTS, set())
    assert "youtube" in services(use) and msg is None


def test_draft_duel_on_full_day_still_skips():
    use, yt_when, msg = bp.plan_youtube(CHANS, None, DAY_A, True, Counter({DAY_A: 3}), Counter(), 3, 1, SLOTS, set())
    assert "youtube" not in services(use) and yt_when is None and "SKIPPED" in msg


def test_classic_skips_minute_taken_by_moved_duel():
    used = {bp.utc(at(DAY_B, 12))[:16]}
    use, _, msg = bp.plan_youtube(CHANS, at(DAY_B, 12), DAY_B, False, Counter({DAY_B: 1}), Counter(), 3, 1,
                                  SLOTS, used)
    assert services(use) == ["tiktok", "instagram"] and "moved duel" in msg


def test_duel_on_minute_taken_by_moved_duel_moves_again():
    used = {bp.utc(at(DAY_B, 12))[:16]}
    use, yt_when, msg = bp.plan_youtube(CHANS, at(DAY_B, 12), DAY_B, True, Counter({DAY_B: 1}), Counter(), 3, 1,
                                        SLOTS, used)
    assert "youtube" in services(use) and yt_when == at(DAY_B, 15) and "duel moved" in msg
