"""YouTube refuses a 3rd post on a day (posts buffer_post doesn't know about): move YouTube to the next day."""
import json
import sys

import buffer_post as bp


class FakeBuffer:
    def __init__(self, key):
        self.calls = []

    def org_and_channels(self):
        return "org", [{"service": "instagram", "name": "i"}, {"service": "youtube", "name": "y"}]

    def upload(self, org, path):
        return "asset"

    def post(self, chan, asset, meta, draft, due=None):
        self.calls.append((chan["service"], due))
        FakeBuffer.last = self
        n_yt = sum(1 for s, _ in self.calls if s == "youtube")
        if chan["service"] == "youtube" and n_yt <= 2:
            raise RuntimeError("You have already scheduled the maximum number of posts YouTube allows in a day (2).")
        return {"id": "p", "status": "scheduled", "dueAt": due}


def test_youtube_full_day_moves_on(tmp_path, monkeypatch):
    q, done = tmp_path / "queue", tmp_path / "posted"
    q.mkdir()
    (q / "duel_x.mp4").write_bytes(b"")
    (q / "duel_x.meta.json").write_text(json.dumps({"title": "t", "race": {"format": "duel"}}))
    monkeypatch.setattr(bp, "QUEUE", str(q))
    monkeypatch.setattr(bp, "DONE", str(done))
    monkeypatch.setattr(bp, "Buffer", FakeBuffer)
    monkeypatch.setattr(bp, "api_key", lambda: "k")
    monkeypatch.setattr(sys, "argv", ["buffer_post.py", "--queue"])
    bp.main()                                  # no SystemExit: the video got posted
    yt = [d for s, d in FakeBuffer.last.calls if s == "youtube"]
    assert len(yt) == 3 and len({d[:10] for d in yt}) == 3      # 3 tries, each on a later day
    assert (done / "duel_x.mp4").exists()                       # moved out of the queue
