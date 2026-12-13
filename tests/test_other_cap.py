import csv
from datetime import date
import buffer_post as bp

HEAD = ["posted", "video", "service", "channel", "id", "status", "due_at", "title"]

def test_service_counts_by_day_skips_failed(tmp_path):
    p = tmp_path / "posts.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(HEAD)
        w.writerow(["2026-12-13T09:00:00", "a.mp4", "tiktok", "t", "1", "scheduled", "2026-12-14T12:00:00.000Z", "x"])
        w.writerow(["2026-12-13T09:00:00", "b.mp4", "tiktok", "t", "", "failed: limit", "", "x"])
        w.writerow(["2026-12-13T09:00:00", "c.mp4", "instagram", "i", "2", "scheduled", "2026-12-14T17:00:00.000Z", "x"])
    c = bp.service_counts("tiktok", str(p))
    assert c[date(2026, 12, 14)] == 1 and sum(c.values()) == 1
    assert bp.service_counts("instagram", str(p))[date(2026, 12, 14)] == 1
