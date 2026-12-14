"""Views per format: which kind of Short (classic, duel, trio, flood, rings...) gets the most views?

    python stats.py                 # fetch stats for every post in posted/posts.csv, print tables, save a snapshot
    python stats.py --json          # same, as JSON (for other scripts)
    python stats.py --no-save       # don't write posted/stats/<date>.csv
    python stats.py --offline       # no API calls: re-read the saved snapshots only

Data: Buffer's GraphQL API (the same key as buffer_post.py). Each sent post has `metrics`
(views, reactions = likes, comments, shares, reach, watch time) and `metricsUpdatedAt`.
READ ONLY: this script only ever sends GraphQL `query` requests, never a mutation.

Buffer only gives today's totals, not a history. So every run saves posted/stats/<date>.csv
(one row per post), and the "48h" and "7d" columns use whichever saved reading is nearest
that age (36-72 h, 6-9 days after the post went out). Run it daily and those columns fill in.

Format: race.format in the video's .meta.json in posted/ if it's there, else the file name
(short_* = classic, duel_* = duel, trio_*, flood_*, rings_*...).
"""
import argparse
import csv
import glob
import json
import os
import statistics
from datetime import datetime, timezone

import buffer_post as bp

HERE = os.path.dirname(os.path.abspath(__file__))
DONE = os.path.join(HERE, "posted")
BATCH = 25                                   # posts per GraphQL request
WINDOWS = {"48h": (36, 72), "7d": (6 * 24, 9 * 24)}   # hours after sending that count as "about 48h" / "about 7d"
TARGET = {"48h": 48, "7d": 7 * 24}
MIN_AGE_H = 24                               # younger posts stay out of the "now" columns (0 views would drag them down)
METRICS = {"views": "views", "likes": "reactions", "comments": "comments", "shares": "shares",
           "reach": "reach", "avg_watch_s": "averageTimeWatched"}
FIELDS = ["snapshot_at", "file", "format", "service", "channel", "post_id", "status", "sent_at",
          "metrics_at", "age_h", *METRICS, "link", "title"]
POST_FIELDS = "id status channelService sentAt externalLink metricsUpdatedAt metrics { type value }"


def fmt_of(file, done=DONE):
    """Format of a posted video: its meta's race.format, else the file-name prefix (short_ = classic)."""
    meta = os.path.join(done, os.path.splitext(file)[0] + ".meta.json")
    if os.path.exists(meta):
        try:
            with open(meta, encoding="utf-8") as f:
                fmt = ((json.load(f).get("race") or {}).get("format"))
            if fmt:
                return fmt
        except (OSError, ValueError):
            pass
    prefix = os.path.basename(file).split("_", 1)[0]
    return "classic" if prefix in ("short", "") else prefix


def posted_rows(path=None):
    """posts.csv rows that point at a real Buffer post (failed and id-less rows left out), one per post id."""
    path = path or os.path.join(DONE, "posts.csv")
    out, seen = [], set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                pid = (row.get("post_id") or "").strip()
                if pid and pid not in seen and not (row.get("status") or "").startswith("failed"):
                    seen.add(pid)
                    out.append(row)
    return out


def read_only(bf, query, variables=None):
    """Run a GraphQL query (never a mutation) and return (data, errors), keeping partial data."""
    if query.lstrip().lower().startswith("mutation"):
        raise ValueError("stats.py is read-only: no mutations")
    r = bf.s.post(bp.API, json={"query": query, "variables": variables or {}}, timeout=60)
    if r.status_code != 200:
        raise SystemExit(f"Buffer API {r.status_code}: {r.text[:300]}")
    out = r.json()
    return out.get("data") or {}, out.get("errors") or []


def fetch_posts(bf, ids):
    """post id -> Buffer post dict (None when Buffer can't find it). Batches ids with GraphQL aliases."""
    out = {}
    for i in range(0, len(ids), BATCH):
        chunk = ids[i:i + BATCH]
        q = "query {" + " ".join(f'p{n}: post(input: {{id: {json.dumps(pid)}}}) {{ {POST_FIELDS} }}'
                                 for n, pid in enumerate(chunk)) + " }"
        data, _ = read_only(bf, q)
        for n, pid in enumerate(chunk):
            out[pid] = data.get(f"p{n}")
    return out


def parse_t(s):
    if not s:
        return None
    s = s.strip().replace("Z", "+00:00")
    try:
        t = datetime.fromisoformat(s)
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def iso(t):
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if t else ""


def snapshot(rows, posts, now, done=DONE):
    """One snapshot row per posts.csv row, merged with what Buffer says about the post."""
    out = []
    for row in rows:
        p = posts.get(row["post_id"]) or {}
        m = {x["type"]: x["value"] for x in (p.get("metrics") or [])}
        sent = parse_t(p.get("sentAt"))
        at = parse_t(p.get("metricsUpdatedAt"))
        age = round((at - sent).total_seconds() / 3600, 1) if sent and at else ""
        if age != "" and age < 0:            # Buffer's numbers predate the post going out: none yet
            m, age = {}, ""
        snap = {"snapshot_at": iso(now), "file": row["file"], "format": fmt_of(row["file"], done),
                "service": row["service"], "channel": row.get("channel", ""), "post_id": row["post_id"],
                "status": p.get("status") or ("missing" if row["post_id"] in posts else row.get("status", "")),
                "sent_at": iso(sent), "metrics_at": iso(at), "age_h": age,
                "link": p.get("externalLink") or "", "title": row.get("title", "")}
        for col, key in METRICS.items():
            snap[col] = m.get(key, "") if m else ""
        out.append(snap)
    return out


def snap_path(now, stats_dir):
    return os.path.join(stats_dir, f"{now.astimezone():%Y-%m-%d}.csv")


def save(snap, now, stats_dir):
    os.makedirs(stats_dir, exist_ok=True)
    path = snap_path(now, stats_dir)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(snap)
    return path


def load_history(stats_dir, skip=None):
    """Every row of every saved snapshot (but `skip`, the file this run is about to replace)."""
    out = []
    for path in sorted(glob.glob(os.path.join(stats_dir, "*.csv"))):
        if skip and os.path.abspath(path) == os.path.abspath(skip):
            continue
        with open(path, encoding="utf-8") as f:
            out.extend(csv.DictReader(f))
    return out


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def at_age(readings, key):
    """Views from the reading nearest the target age (48h / 7d), if one falls in the window, else None."""
    lo, hi = WINDOWS[key]
    best = None
    for r in readings:
        age, views = num(r.get("age_h")), num(r.get("views"))
        if age is None or views is None or not lo <= age <= hi:
            continue
        if best is None or abs(age - TARGET[key]) < abs(best[0] - TARGET[key]):
            best = (age, views)
    return best[1] if best else None


def latest(snap_rows):
    """post id -> its newest reading (by metrics_at, then snapshot_at)."""
    out = {}
    for r in snap_rows:
        k = (r.get("metrics_at") or "", r.get("snapshot_at") or "")
        if r["post_id"] not in out or k >= out[r["post_id"]][0]:
            out[r["post_id"]] = (k, r)
    return {pid: r for pid, (_, r) in out.items()}


def median(xs):
    return statistics.median(xs) if xs else None


def summarize(current, history):
    """Per service, per format: videos, median views at ~48h and ~7d, median/mean views now, likes, best video."""
    by_post = {}
    for r in history + current:
        by_post.setdefault(r["post_id"], []).append(r)
    now = latest(current) if current else latest(history)
    groups = {}
    for pid, r in now.items():
        if r.get("status") != "sent" or num(r.get("views")) is None or (num(r.get("age_h")) or 0) < MIN_AGE_H:
            continue
        for fmt in (r["format"], "ALL"):
            groups.setdefault((r["service"], fmt), []).append((r, by_post[pid]))
    out = []
    for (svc, fmt), items in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1] == "ALL", kv[0][1])):
        views = [num(r["views"]) for r, _ in items]
        likes = [num(r["likes"]) for r, _ in items if num(r.get("likes")) is not None]
        h48 = [v for v in (at_age(rs, "48h") for _, rs in items) if v is not None]
        d7 = [v for v in (at_age(rs, "7d") for _, rs in items) if v is not None]
        top, _ = max(items, key=lambda it: num(it[0]["views"]))
        out.append({"service": svc, "format": fmt, "videos": len(items),
                    "median_48h": median(h48), "n_48h": len(h48),
                    "median_7d": median(d7), "n_7d": len(d7),
                    "median_now": median(views), "mean_now": round(statistics.mean(views), 1),
                    "median_likes": median(likes),
                    "likes_per_1k_views": round(1000 * sum(likes) / sum(views), 1) if sum(views) else None,
                    "best": {"file": top["file"], "views": num(top["views"]), "link": top.get("link", ""),
                             "title": top.get("title", "")}})
    return out


def show(v):
    if v is None:
        return "-"
    return f"{v:,.0f}" if abs(v) >= 10 or float(v).is_integer() else f"{v:.1f}"


def table(summary, current):
    lines = []
    for svc in sorted({s["service"] for s in summary}):
        lines.append(f"\n{svc.upper()}")
        head = ["format", "videos", "med 48h (n)", "med 7d (n)", "med now", "mean now", "likes/1k", "best video"]
        rows = [[s["format"], str(s["videos"]), f"{show(s['median_48h'])} ({s['n_48h']})",
                 f"{show(s['median_7d'])} ({s['n_7d']})", show(s["median_now"]), show(s["mean_now"]),
                 show(s["likes_per_1k_views"]), f"{show(s['best']['views'])}  {s['best']['file']}"]
                for s in summary if s["service"] == svc]
        widths = [max(len(r[i]) for r in [head] + rows) for i in range(len(head))]
        for r in [head] + rows:
            lines.append("  " + "  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip())
        if all(not s["median_now"] for s in summary if s["service"] == svc):
            lines.append("  (every reading is 0: Buffer probably doesn't get this service's numbers)")
    left = {}
    for r in current:
        if r.get("status") != "sent":
            why = r.get("status") or "unknown"
        elif num(r.get("views")) is None or (num(r.get("age_h")) or 0) < MIN_AGE_H:
            why = f"no numbers yet or under {MIN_AGE_H} h old"
        else:
            continue
        left[why] = left.get(why, 0) + 1
    if left:
        lines.append("\nLeft out: " + ", ".join(f"{n} {why}" for why, n in sorted(left.items())))
    if left.get("error"):
        lines.append("  (error = Buffer failed to publish it, e.g. YouTube's daily limit)")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true", help="print JSON instead of tables")
    ap.add_argument("--no-save", action="store_true", help="don't write posted/stats/<date>.csv")
    ap.add_argument("--offline", action="store_true", help="no API calls: summarize the saved snapshots")
    ap.add_argument("--posted", default=DONE, help="folder with posts.csv, the .meta.json files and stats/ "
                                                   "(default posted/)")
    args = ap.parse_args()
    stats_dir = os.path.join(args.posted, "stats")

    now = datetime.now(timezone.utc)
    replacing = None if args.offline or args.no_save else snap_path(now, stats_dir)
    history = load_history(stats_dir, skip=replacing)   # a 2nd run today replaces today's file
    saved = None
    if args.offline:
        if not history:
            raise SystemExit(f"no snapshots in {stats_dir}: run without --offline first")
        current = list(latest(history).values())
    else:
        rows = posted_rows(os.path.join(args.posted, "posts.csv"))
        if not rows:
            raise SystemExit("posts.csv has no posts yet")
        posts = fetch_posts(bp.Buffer(bp.api_key()), [r["post_id"] for r in rows])
        current = snapshot(rows, posts, now, args.posted)
        if not args.no_save:
            saved = save(current, now, stats_dir)
    summary = summarize(current, history)
    if args.json:
        print(json.dumps({"generated": iso(now), "snapshot": saved, "summary": summary}, indent=1))
    else:
        print(f"Views per format, {now.astimezone():%a %d %b %Y %H:%M}  (Buffer metrics; 48h = 36-72 h, 7d = 6-9 days)")
        print(table(summary, current))
        if saved:
            print(f"\nsnapshot: {saved}")


if __name__ == "__main__":
    main()
