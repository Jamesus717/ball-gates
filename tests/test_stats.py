"""stats.py: per-format view stats from Buffer, with recorded responses (no network)."""
import csv
import json
import os
import re
import sys
from datetime import datetime, timezone

import buffer_post as bp
import stats

# Recorded from Buffer's GraphQL API on 2026-12-14 (ids and links swapped for fakes), plus edge cases.
RECORDED = {
    "yt1": {"id": "yt1", "status": "sent", "channelService": "youtube", "sentAt": "2026-12-05T12:00:59.108Z",
            "externalLink": "https://www.youtube.com/shorts/AAA", "metricsUpdatedAt": "2026-12-13T15:54:01.692Z",
            "metrics": [{"type": "reactions", "value": 13}, {"type": "comments", "value": 1},
                        {"type": "engagementRate", "value": 0.98}, {"type": "views", "value": 1427}]},
    "ig1": {"id": "ig1", "status": "sent", "channelService": "instagram", "sentAt": "2026-12-05T12:04:09.053Z",
            "externalLink": "https://www.instagram.com/reel/BBB/", "metricsUpdatedAt": "2026-12-14T14:42:56.110Z",
            "metrics": [{"type": "reactions", "value": 1}, {"type": "comments", "value": 5},
                        {"type": "views", "value": 1339}, {"type": "shares", "value": 0},
                        {"type": "averageTimeWatched", "value": 21.75}, {"type": "reach", "value": 1085}]},
    "yt2": {"id": "yt2", "status": "sent", "channelService": "youtube", "sentAt": "2026-12-11T15:04:00Z",
            "externalLink": "https://www.youtube.com/shorts/CCC", "metricsUpdatedAt": "2026-12-13T15:54:00Z",
            "metrics": [{"type": "reactions", "value": 11}, {"type": "views", "value": 881}]},
    "yt3": {"id": "yt3", "status": "sent", "channelService": "youtube", "sentAt": "2026-12-12T17:03:00Z",
            "externalLink": "https://www.youtube.com/shorts/DDD", "metricsUpdatedAt": "2026-12-13T15:54:00Z",
            "metrics": [{"type": "reactions", "value": 9}, {"type": "views", "value": 1224}]},
    # sent after Buffer last pulled numbers: the old reading must not count
    "ig2": {"id": "ig2", "status": "sent", "channelService": "instagram", "sentAt": "2026-12-14T17:13:00Z",
            "externalLink": "", "metricsUpdatedAt": "2026-12-12T17:43:00Z", "metrics": []},
    "yt4": {"id": "yt4", "status": "scheduled", "channelService": "youtube", "sentAt": None,
            "externalLink": None, "metricsUpdatedAt": None, "metrics": None},
}
POSTS_CSV = [
    ["posted", "file", "service", "channel", "post_id", "status", "due_at", "title"],
    ["2026-12-05T01:08", "short_a.mp4", "youtube", "Borty Gaming", "yt1", "scheduled", "", "A"],
    ["2026-12-05T01:08", "short_a.mp4", "instagram", "bortybuilds", "ig1", "scheduled", "", "A"],
    ["2026-12-05T01:08", "short_a.mp4", "tiktok", "tt", "", "failed: queue full", "", "A"],
    ["2026-12-10T18:00", "duel_b.mp4", "youtube", "Borty Gaming", "yt2", "scheduled", "", "B"],
    ["2026-12-11T18:00", "weird_c.mp4", "youtube", "Borty Gaming", "yt3", "scheduled", "", "C"],
    ["2026-12-14T09:00", "trio_d.mp4", "instagram", "bortybuilds", "ig2", "scheduled", "", "D"],
    ["2026-12-14T09:00", "trio_d.mp4", "youtube", "Borty Gaming", "yt4", "scheduled", "", "D"],
    ["2026-12-14T09:00", "trio_d.mp4", "youtube", "Borty Gaming", "yt4", "scheduled", "", "D"],   # dupe row
]
NOW = datetime(2026, 12, 14, 18, 0, tzinfo=timezone.utc)


class FakeResp:
    status_code = 200

    def __init__(self, body):
        self.body = body

    def json(self):
        return self.body


class FakeSession:
    """Answers aliased `post(input: {id: "..."})` queries from RECORDED; unknown ids -> null + error."""
    def __init__(self):
        self.queries = []

    def post(self, url, json=None, timeout=None):
        q = json["query"]
        self.queries.append(q)
        assert "mutation" not in q.lower()
        data, errors = {}, []
        for alias, pid in re.findall(r'(\w+): post\(input: \{id: "([^"]+)"\}\)', q):
            data[alias] = RECORDED.get(pid)
            if pid not in RECORDED:
                errors.append({"message": "Post not found"})
        return FakeResp({"data": data, "errors": errors})


class FakeBuffer:
    def __init__(self, key):
        self.s = FakeSession()
        FakeBuffer.last = self


def write_posted(tmp_path):
    done = tmp_path / "posted"
    done.mkdir()
    with open(done / "posts.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(POSTS_CSV)
    # weird_c's meta says it's really a rings video
    (done / "weird_c.meta.json").write_text(json.dumps({"title": "C", "race": {"format": "rings"}}))
    return done


def test_format_from_meta_then_prefix(tmp_path):
    done = write_posted(tmp_path)
    assert stats.fmt_of("weird_c.mp4", str(done)) == "rings"
    assert stats.fmt_of("short_x.mp4", str(done)) == "classic"
    assert stats.fmt_of("duel_x.mp4", str(done)) == "duel"
    assert stats.fmt_of("flood_x.mp4", str(done)) == "flood"


def test_posted_rows_skips_failed_and_dupes(tmp_path):
    done = write_posted(tmp_path)
    ids = [r["post_id"] for r in stats.posted_rows(str(done / "posts.csv"))]
    assert ids == ["yt1", "ig1", "yt2", "yt3", "ig2", "yt4"]


def test_fetch_batches_and_is_read_only(monkeypatch):
    monkeypatch.setattr(stats, "BATCH", 2)
    bf = FakeBuffer("k")
    out = stats.fetch_posts(bf, ["yt1", "ig1", "gone"])
    assert len(bf.s.queries) == 2
    assert all(q.startswith("query") for q in bf.s.queries)
    assert out["yt1"]["metrics"][3]["value"] == 1427
    assert out["gone"] is None                          # unknown post: kept as None, no crash


def test_read_only_refuses_mutations():
    try:
        stats.read_only(FakeBuffer("k"), "mutation { deletePost(input: {id: \"x\"}) { id } }")
    except ValueError:
        return
    raise AssertionError("a mutation got through")


def test_snapshot_ages_and_stale_metrics(tmp_path):
    done = write_posted(tmp_path)
    rows = stats.posted_rows(str(done / "posts.csv"))
    snap = {r["post_id"]: r for r in stats.snapshot(rows, RECORDED, NOW, str(done))}
    assert snap["yt1"]["views"] == 1427 and snap["yt1"]["likes"] == 13 and snap["yt1"]["format"] == "classic"
    assert snap["yt1"]["age_h"] == 195.9
    assert snap["ig1"]["avg_watch_s"] == 21.75
    assert snap["ig2"]["views"] == "" and snap["ig2"]["age_h"] == ""     # metricsUpdatedAt before sentAt
    assert snap["yt4"]["status"] == "scheduled"
    assert snap["yt3"]["format"] == "rings"


def test_at_age_picks_nearest_in_window():
    rs = [{"age_h": "30", "views": "100"}, {"age_h": "50", "views": "500"}, {"age_h": "70", "views": "700"},
          {"age_h": "170", "views": "1700"}]
    assert stats.at_age(rs, "48h") == 500
    assert stats.at_age(rs, "7d") == 1700
    assert stats.at_age([{"age_h": "20", "views": "5"}], "48h") is None


def test_summary_uses_history_for_48h(tmp_path):
    done = write_posted(tmp_path)
    rows = stats.posted_rows(str(done / "posts.csv"))
    current = stats.snapshot(rows, RECORDED, NOW, str(done))
    # a reading of yt1 saved 2 days after it went out
    old = dict(next(r for r in current if r["post_id"] == "yt1"), age_h="47.5", views="600",
               metrics_at="2026-12-07T11:30:00Z", snapshot_at="2026-12-07T12:00:00Z")
    summary = {(s["service"], s["format"]): s for s in stats.summarize(current, [old])}
    c = summary[("youtube", "classic")]
    assert c["videos"] == 1 and c["median_48h"] == 600 and c["median_7d"] == 1427     # 195.9 h = 8.2 days
    assert c["median_now"] == 1427 and c["best"]["file"] == "short_a.mp4"
    assert summary[("youtube", "duel")]["median_48h"] == 881                           # 48.8 h old now
    assert ("youtube", "rings") not in summary            # 22.8 h old: under MIN_AGE_H
    assert summary[("youtube", "ALL")]["videos"] == 2
    assert ("instagram", "trio") not in summary            # no numbers yet


def test_main_json_and_snapshot(tmp_path, monkeypatch, capsys):
    done = write_posted(tmp_path)
    monkeypatch.setattr(bp, "Buffer", FakeBuffer)
    monkeypatch.setattr(bp, "api_key", lambda: "k")
    monkeypatch.setattr(sys, "argv", ["stats.py", "--json", "--posted", str(done)])
    stats.main()
    out = json.loads(capsys.readouterr().out)
    assert {(s["service"], s["format"]) for s in out["summary"]} >= {("youtube", "classic"), ("instagram", "classic")}
    files = os.listdir(done / "stats")
    assert len(files) == 1 and files[0].endswith(".csv")
    with open(done / "stats" / files[0], encoding="utf-8") as f:
        assert len(list(csv.DictReader(f))) == 6
    # second run the same day replaces the file, and the table prints
    monkeypatch.setattr(sys, "argv", ["stats.py", "--posted", str(done)])
    stats.main()
    text = capsys.readouterr().out
    assert "YOUTUBE" in text and "INSTAGRAM" in text
    assert os.listdir(done / "stats") == files
    # offline: no API at all
    monkeypatch.setattr(bp, "Buffer", None)
    monkeypatch.setattr(sys, "argv", ["stats.py", "--offline", "--json", "--posted", str(done)])
    stats.main()
    assert json.loads(capsys.readouterr().out)["summary"]
