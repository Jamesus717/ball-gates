"""YouTube daily cap in buffer_post.py: counting posts.csv per local day and dropping YouTube at the cap."""
import csv
from datetime import date, datetime

import buffer_post as bp

HEADER = ["posted", "file", "service", "channel", "post_id", "status", "due_at", "title"]
CHANS = [{"service": "tiktok", "name": "t"}, {"service": "instagram", "name": "i"},
         {"service": "youtube", "name": "y"}]
DAY_A = date(2026, 12, 11)
DAY_B = date(2026, 12, 12)


def due(d, hour):
    """due_at as buffer_post writes it (UTC), for a local time on day d: keeps tests timezone-proof."""
    return bp.utc(datetime(d.year, d.month, d.day, hour, 0).astimezone())


def row(service, d, hour=12, status="scheduled"):
    return ["2026-12-10T09:00:00", "short_x.mp4", service, "c", "id", status, due(d, hour), "t"]


def write_csv(path, rows, header=True):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if header:
            w.writerow(HEADER)
        w.writerows(rows)
    return str(path)


def services(chans):
    return [c["service"] for c in chans]


def test_under_limit_keeps_youtube(tmp_path):
    p = write_csv(tmp_path / "posts.csv", [row("youtube", DAY_A, 12), row("youtube", DAY_A, 15),
                                           row("tiktok", DAY_A, 12), row("instagram", DAY_A, 15)])
    counts = bp.youtube_counts(p)
    assert counts[DAY_A] == 2
    use, msg = bp.pick_channels(CHANS, DAY_A, counts, 3)
    assert services(use) == ["tiktok", "instagram", "youtube"]
    assert msg is None


def test_at_limit_skips_youtube_only(tmp_path):
    p = write_csv(tmp_path / "posts.csv", [row("youtube", DAY_A, h) for h in (12, 15, 17)])
    counts = bp.youtube_counts(p)
    use, msg = bp.pick_channels(CHANS, DAY_A, counts, 3)
    assert services(use) == ["tiktok", "instagram"]
    assert "youtube: SKIPPED" in msg and "3/3" in msg and "2026-12-11" in msg


def test_different_days_counted_separately(tmp_path):
    p = write_csv(tmp_path / "posts.csv", [row("youtube", DAY_A, h) for h in (12, 15, 17)])
    counts = bp.youtube_counts(p)
    assert counts[DAY_B] == 0
    use, msg = bp.pick_channels(CHANS, DAY_B, counts, 3)
    assert "youtube" in services(use) and msg is None


def test_missing_csv(tmp_path):
    counts = bp.youtube_counts(str(tmp_path / "nope.csv"))
    assert not counts
    use, msg = bp.pick_channels(CHANS, DAY_A, counts, 3)
    assert "youtube" in services(use) and msg is None


def test_empty_csv(tmp_path):
    assert not bp.youtube_counts(write_csv(tmp_path / "header_only.csv", []))
    blank = tmp_path / "blank.csv"
    blank.write_text("", encoding="utf-8")
    assert not bp.youtube_counts(str(blank))


def test_failed_posts_dont_count(tmp_path):
    rows = [row("youtube", DAY_A, h) for h in (12, 15)] + [row("youtube", DAY_A, 17, status="failed: boom")]
    assert bp.youtube_counts(write_csv(tmp_path / "posts.csv", rows))[DAY_A] == 2


def test_draft_without_due_at_counts_on_posted_date(tmp_path):
    r = ["2026-12-11T10:00:00", "short_x.mp4", "youtube", "c", "id", "draft", "", "t"]
    assert bp.youtube_counts(write_csv(tmp_path / "posts.csv", [r]))[DAY_A] == 1


def test_counter_blocks_fourth_post_in_same_run():
    counts = bp.Counter()
    kept = []
    for _ in range(4):
        use, _msg = bp.pick_channels(CHANS, DAY_A, counts, 3)
        kept.append("youtube" in services(use))
        if kept[-1]:
            counts[DAY_A] += 1
    assert kept == [True, True, True, False]


def test_cap_zero_means_no_cap():
    counts = bp.Counter({DAY_A: 10})
    use, msg = bp.pick_channels(CHANS, DAY_A, counts, 0)
    assert "youtube" in services(use) and msg is None


def test_default_cap_is_three():
    assert bp.YT_PER_DAY == 3
