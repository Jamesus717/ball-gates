"""Post the videos batch.py made (queue/) to TikTok, Instagram Reels and YouTube Shorts through Buffer.

    python buffer_post.py --dry-run        # show what would go out, send nothing
    python buffer_post.py                  # DRAFTS on every channel: approve them in Buffer
    python buffer_post.py --queue          # schedule each video at the next free time slot (goes public)
    python buffer_post.py --queue --slots 12:00,17:00,20:00
    python buffer_post.py --file uploaded/short_x.mp4 --only youtube

Needs BUFFER_API_KEY in .env (Buffer > Settings > API; the key needs the
assets:write and assets:read scopes for uploads). The video is uploaded to
Buffer once, then one post is made per channel. Done videos move to posted/
and every post is logged in posted/posts.csv.

Buffer free plan: 3 channels, 10 scheduled posts per channel at a time.
Drafts don't count towards that limit; --queue posts do.

Time slots (your PC's local time): each video gets the next free slot at least
20 minutes away, the same slot on every channel. Used slots are read from
posted/posts.csv, so running it twice never doubles up a slot. Default slots
12:00, 17:00 and 20:00: lunch, after school/work, and evening, the usual best
times for Shorts, Reels and TikTok.

YouTube cap: the channel only takes about 3 uploads a day, so once a calendar
day (local) already has YT_PER_DAY YouTube posts in posted/posts.csv, later
videos for that day skip YouTube and still go to TikTok and Instagram
(--yt-per-day N to change it, 0 = no cap).
Duels (and every other non-classic format: 1v1v1 trios, rings, anything new in formats/) come first
on YouTube: such a video never skips YouTube. If its slot's day is
full, its YouTube copy goes out at the next slot on a day with room (TikTok and
Instagram keep the normal slot). Classic races get at most YT_CLASSIC_PER_DAY of
a day's YouTube posts (--yt-classic-per-day N, -1 = no limit), so YouTube is
mostly duels. A post counts on the local date of
its due_at, or the date it was made if it has none (drafts). Failed posts don't
count.
"""
import argparse
from collections import Counter
import base64
import csv
import glob
import json
import os
import shutil
import sys
from datetime import datetime, timedelta, timezone

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
QUEUE = os.path.join(HERE, "queue")
DONE = os.path.join(HERE, "posted")
API = "https://api.buffer.com"
UPLOADS = "https://uploads.buffer.com/uploads"
YT_CATEGORY = "24"   # Entertainment
SERVICES = ("tiktok", "instagram", "youtube")
SLOTS = "12:00,17:00,20:00"
LEAD = timedelta(minutes=20)        # never schedule closer than this to now
OTHER_PER_DAY = 1                   # TikTok / Instagram posts per calendar day (keeps each under Buffer's 10 scheduled)
YT_PER_DAY = 2                      # YouTube uploads per calendar day (local): YouTube itself allows max 2 scheduled
YT_DAY_FULL = "maximum number of posts youtube allows"   # YouTube's error when a day is already full
YT_CLASSIC_PER_DAY = 1              # of those, at most this many classic races: duels do better there


def api_key():
    key = os.environ.get("BUFFER_API_KEY")
    env = os.path.join(HERE, ".env")
    if not key and os.path.exists(env):
        with open(env, encoding="utf-8") as f:
            for line in f:
                if line.startswith("BUFFER_API_KEY="):
                    key = line.split("=", 1)[1].strip().strip('"')
    if not key:
        raise SystemExit("BUFFER_API_KEY is missing: put it in .env")
    return key


class Buffer:
    def __init__(self, key):
        self.s = requests.Session()
        self.s.headers["Authorization"] = "Bearer " + key

    def gql(self, query, variables=None):
        r = self.s.post(API, json={"query": query, "variables": variables or {}}, timeout=60)
        if r.status_code != 200:
            raise SystemExit(f"Buffer API {r.status_code}: {r.text[:300]}")
        out = r.json()
        if out.get("errors"):
            raise SystemExit(f"Buffer API error: {out['errors'][0].get('message')}")
        return out["data"]

    def org_and_channels(self):
        orgs = self.gql("{ account { organizations { id name } } }")["account"]["organizations"]
        org = orgs[0]["id"]
        chans = self.gql("query($id: OrganizationId!) { channels(input: {organizationId: $id}) "
                         "{ id name service type isDisconnected } }", {"id": org})["channels"]
        return org, [c for c in chans if c["service"] in SERVICES and not c["isDisconnected"]]

    def upload(self, org, path):
        """Send the file to Buffer's upload service (tus, one request up to 100 MB). Returns the asset id."""
        size = os.path.getsize(path)
        if size > 100 * 1024 * 1024:
            raise SystemExit(f"{os.path.basename(path)} is over 100 MB: needs a chunked tus upload")
        b64 = lambda s: base64.b64encode(s.encode()).decode()
        with open(path, "rb") as f:
            r = self.s.post(UPLOADS, data=f, timeout=600, headers={
                "Tus-Resumable": "1.0.0",
                "Content-Type": "application/offset+octet-stream",
                "Upload-Length": str(size),
                "Upload-Metadata": f"filename {b64(os.path.basename(path))},organizationId {b64(org)}",
            })
        if r.status_code not in (200, 201):
            hint = " (does the API key have the assets:write scope?)" if r.status_code == 403 else ""
            raise SystemExit(f"upload failed {r.status_code}{hint}: {r.text[:300]}")
        asset = r.json()
        if asset.get("status") != "ready":
            raise SystemExit(f"upload not ready: {asset.get('status')}")
        return asset["id"]

    def post(self, chan, asset, meta, draft, due=None):
        title = meta["title"]
        caption = meta.get("caption") or f"{title.replace(' #shorts', '')}\n\nComment your guess before the end!\n\n" \
                  "#maths #satisfying #simulation #ballrace #fyp"
        md = {}
        if chan["service"] == "youtube":
            text = meta["description"]
            md = {"youtube": {"title": title[:100], "categoryId": YT_CATEGORY, "privacy": "public",
                              "madeForKids": False, "type": "short"}}
        elif chan["service"] == "instagram":
            text = caption
            md = {"instagram": {"type": "reel", "shouldShareToFeed": True}}
        else:
            text = caption
        inp = {"text": text, "channelId": chan["id"], "schedulingType": "automatic",
               "mode": "customScheduled" if due else "addToQueue", "saveToDraft": draft,
               "assets": [{"video": {"id": asset, "metadata": {"thumbnailOffset": 1000}}}]}
        if md:
            inp["metadata"] = md
        if due:
            inp["dueAt"] = due
        data = self.gql("mutation($input: CreatePostInput!) { createPost(input: $input) { "
                        "... on PostActionSuccess { post { id dueAt status } } "
                        "... on MutationError { message } } }", {"input": inp})["createPost"]
        if "message" in data:
            raise RuntimeError(data["message"])
        return data["post"]


def queued():
    out = []
    for mp4 in sorted(glob.glob(os.path.join(QUEUE, "*.mp4"))):
        meta = mp4[:-4] + ".meta.json"
        if os.path.exists(meta):
            out.append((mp4, meta))
    return out


def used_slots():
    """dueAt times already taken by scheduled posts (from posts.csv), as UTC ISO strings to the minute."""
    path = os.path.join(DONE, "posts.csv")
    out = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("due_at") and not row["status"].startswith("failed"):
                    out.add(row["due_at"][:16])
    return out


def day_of(row):
    """Local calendar date a posts.csv row counts on: its due_at if scheduled, else when it was made."""
    due = (row.get("due_at") or "").strip()
    if due:
        t = datetime.strptime(due[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
        return t.astimezone().date()
    return datetime.strptime(row["posted"][:10], "%Y-%m-%d").date()


def is_duel(name, meta=None):
    """True for a priority (non-classic) video: a duel, trio, rings or any later format. Its meta format
    says so, else its file name does (classic videos are short_*; every other format has its own prefix)."""
    race = (meta or {}).get("race") or {}
    fmt = race.get("format")
    if fmt:
        return fmt != "classic"
    base = os.path.basename(name or "")
    return bool(base) and not base.startswith("short_") and "_" in base


def service_counts(service, path=None):
    """Counter of local date -> live (not failed) posts on that day for one service."""
    path = path or os.path.join(DONE, "posts.csv")
    out = Counter()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("service") == service and not (row.get("status") or "").startswith("failed"):
                    out[day_of(row)] += 1
    return out


def youtube_rows(path=None):
    """posts.csv rows that are live YouTube posts (failed ones left out). Missing/empty CSV -> []."""
    path = path or os.path.join(DONE, "posts.csv")
    out = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("service") == "youtube" and not (row.get("status") or "").startswith("failed"):
                    out.append(row)
    return out


def youtube_counts(path=None, classic_only=False):
    """Counter of local date -> YouTube posts on that day (classic_only: only non-duel videos)."""
    out = Counter()
    for row in youtube_rows(path):
        if classic_only and is_duel(row.get("file")):
            continue
        try:
            out[day_of(row)] += 1
        except (KeyError, ValueError):
            pass
    return out


def youtube_slots(path=None):
    """dueAt times (UTC ISO, to the minute) already taken by YouTube posts."""
    return {row["due_at"][:16] for row in youtube_rows(path) if row.get("due_at")}


def next_youtube_time(after, slots, counts, cap, used):
    """First slot time at or after `after` on a day with fewer than `cap` YouTube posts and no
    YouTube post at that minute. Used to move a duel's YouTube copy off a full day."""
    times = sorted(tuple(int(x) for x in s.split(":")) for s in slots.split(","))
    day = after.date()
    for _ in range(366):
        if not cap or counts[day] < cap:
            for h, m in times:
                t = datetime(day.year, day.month, day.day, h, m).astimezone()
                if t >= after and utc(t)[:16] not in used:
                    return t
        day += timedelta(days=1)
    raise RuntimeError("no free YouTube slot in the next year")


def plan_youtube(chans, when, day, duel, counts, classic, cap, classic_cap, slots, used):
    """Where a video goes: (channels, YouTube time, message or None).
    Classic: normal cap, plus at most classic_cap classics a day (-1 = no limit).
    Duel (scheduled only): never skips YouTube; on a full day its YouTube copy moves to the next day with room."""
    use, msg = pick_channels(chans, day, counts, cap)
    has_yt = any(c["service"] == "youtube" for c in chans)
    if not has_yt:
        return use, when, None
    if duel and when is not None and (msg or utc(when)[:16] in used):
        yt_when = next_youtube_time(when, slots, counts, cap, used)
        why = f"{day:%Y-%m-%d} is full" if msg else "that minute already has a YouTube post"
        return chans, yt_when, f"  youtube: {why}, duel moved to {yt_when:%a %d %b %H:%M}"
    if not duel and not msg and classic_cap >= 0 and classic[day] >= classic_cap:
        msg = f"  youtube: SKIPPED (classic, {classic[day]}/{classic_cap} classic YouTube posts already on {day:%Y-%m-%d})"
        return [c for c in chans if c["service"] != "youtube"], when, msg
    if not duel and not msg and when is not None and utc(when)[:16] in used:
        msg = f"  youtube: SKIPPED (classic, a moved duel already has YouTube at {when:%a %d %b %H:%M})"
        return [c for c in chans if c["service"] != "youtube"], when, msg
    return use, when, msg


def pick_channels(chans, day, counts, cap):
    """Channels for a post on `day`: drops YouTube when that day already has `cap` YouTube posts (cap 0 = no cap).
    Returns (channels, skip_message or None)."""
    if cap and counts[day] >= cap and any(c["service"] == "youtube" for c in chans):
        msg = f"  youtube: SKIPPED ({counts[day]}/{cap} YouTube posts already on {day:%Y-%m-%d})"
        return [c for c in chans if c["service"] != "youtube"], msg
    return chans, None


def slot_times(slots, used):
    """Endless next free slots: aware datetimes in local time, at least LEAD from now."""
    times = sorted(tuple(int(x) for x in s.split(":")) for s in slots.split(","))
    now = datetime.now().astimezone()
    day = now.date()
    while True:
        for h, m in times:
            t = datetime(day.year, day.month, day.day, h, m).astimezone()
            if t >= now + LEAD and utc(t)[:16] not in used:
                yield t
        day += timedelta(days=1)


def utc(t):
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def log(rows):
    os.makedirs(DONE, exist_ok=True)
    path = os.path.join(DONE, "posts.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["posted", "file", "service", "channel", "post_id", "status", "due_at", "title"])
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--queue", action="store_true", help="schedule at the next free slots (public) instead of drafts")
    ap.add_argument("--slots", default=SLOTS, help=f"posting times, local, comma separated (default {SLOTS})")
    ap.add_argument("--limit", type=int, default=0, help="post at most this many videos (default: all)")
    ap.add_argument("--only", choices=SERVICES, help="post to just this service")
    ap.add_argument("--skip", action="append", choices=SERVICES, default=[],
                    help="never post to this service (repeatable), e.g. --skip tiktok while posting it by hand")
    ap.add_argument("--file", help="post this mp4 (needs its .meta.json) instead of queue/; it isn't moved")
    ap.add_argument("--yt-per-day", type=int, default=YT_PER_DAY,
                    help=f"max YouTube posts per calendar day, then skip YouTube (default {YT_PER_DAY}, 0 = no cap)")
    ap.add_argument("--yt-classic-per-day", type=int, default=YT_CLASSIC_PER_DAY,
                    help=f"max classic (non-duel) YouTube posts per day (default {YT_CLASSIC_PER_DAY}, -1 = no limit)")
    ap.add_argument("--other-per-day", type=int, default=OTHER_PER_DAY,
                    help=f"max TikTok and max Instagram posts per calendar day (default {OTHER_PER_DAY}, 0 = no cap)")
    ap.add_argument("--dry-run", action="store_true", help="list what would be posted, send nothing")
    args = ap.parse_args()

    todo = [(args.file, args.file[:-4] + ".meta.json")] if args.file else queued()
    if args.limit:
        todo = todo[:args.limit]
    if not todo:
        print("queue/ is empty: run batch.py first")
        return

    bf = Buffer(api_key())
    org, chans = bf.org_and_channels()
    if args.only:
        chans = [c for c in chans if c["service"] == args.only]
    chans = [c for c in chans if c["service"] not in args.skip]
    if not chans:
        raise SystemExit("no connected TikTok / Instagram / YouTube channels in Buffer")
    how = "queue" if args.queue else "draft"
    print("channels: " + ", ".join(f"{c['service']} ({c['name']})" for c in chans))

    failed = False
    slots = slot_times(args.slots, used_slots())
    yt = youtube_counts()
    ytc = youtube_counts(classic_only=True)
    yt_used = youtube_slots()
    other = {s: service_counts(s) for s in SERVICES if s != "youtube"}
    for mp4, meta_path in todo:
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
        name = os.path.basename(mp4)
        when = next(slots) if args.queue else None
        at = f" at {when:%a %d %b %H:%M}" if when else ""
        day = when.date() if when else datetime.now().date()
        duel = is_duel(name, meta)
        use, yt_when, skipped = plan_youtube(chans, when, day, duel, yt, ytc, args.yt_per_day,
                                             args.yt_classic_per_day, args.slots, yt_used)
        yt_day = yt_when.date() if yt_when else day
        capped = [c["service"] for c in use if c["service"] in other and args.other_per_day
                  and other[c["service"]][day] >= args.other_per_day]
        use = [c for c in use if c["service"] not in capped]

        def count_yt():
            yt[yt_day] += 1
            if not duel:
                ytc[yt_day] += 1
            if yt_when:
                yt_used.add(utc(yt_when)[:16])
        print(f"{'would post' if args.dry_run else 'post'} as {how}{at}: {name}  {meta['title']}")
        if skipped:
            print(skipped)
        for svc in capped:
            print(f"  {svc}: SKIPPED ({other[svc][day]}/{args.other_per_day} {svc} posts already on {day:%Y-%m-%d})")
        if args.dry_run:
            if any(c["service"] == "youtube" for c in use):
                count_yt()
            for c in use:
                if c["service"] in other:
                    other[c["service"]][day] += 1
            continue
        if not use:
            print("  nothing to post to for this video: left where it is")
            continue
        asset = bf.upload(org, mp4)
        rows, ok = [], True
        for c in use:
            try:
                at_c = yt_when if c["service"] == "youtube" else when
                for _ in range(7):
                    try:
                        p = bf.post(c, asset, meta, draft=not args.queue, due=utc(at_c) if at_c else None)
                        break
                    except RuntimeError as e:
                        if not (c["service"] == "youtube" and at_c and YT_DAY_FULL in str(e).lower()):
                            raise
                        # YouTube says that day is full (posts we don't know about): mark it full, try the next day
                        cap = args.yt_per_day or YT_PER_DAY
                        full = at_c.date()
                        yt[full] = max(yt[full], cap)
                        nxt = datetime(full.year, full.month, full.day).astimezone() + timedelta(days=1)
                        yt_when = at_c = next_youtube_time(nxt, args.slots, yt, cap, yt_used)
                        yt_day = yt_when.date()
                        print(f"  youtube: {full:%Y-%m-%d} full on YouTube, moved to {yt_when:%a %d %b %H:%M}")
                else:
                    raise RuntimeError("YouTube full on 7 days in a row")
                print(f"  {c['service']}: {p['status']} {p.get('dueAt') or ''}")
                if c["service"] == "youtube":
                    count_yt()
                elif c["service"] in other:
                    other[c["service"]][day] += 1
                rows.append([datetime.now().isoformat(timespec="seconds"), name, c["service"], c["name"],
                             p["id"], p["status"], p.get("dueAt") or "", meta["title"]])
            except RuntimeError as e:
                if "scheduled posts limit" in str(e).lower():          # channel full: skip it, don't retry the video
                    print(f"  {c['service']}: SKIPPED (Buffer queue full)")
                    rows.append([datetime.now().isoformat(timespec="seconds"), name, c["service"], c["name"],
                                 "", "failed: skipped, queue full", "", meta["title"]])
                    continue
                failed = True
                print(f"  {c['service']}: FAILED {e}")
                rows.append([datetime.now().isoformat(timespec="seconds"), name, c["service"], c["name"],
                             "", f"failed: {e}", "", meta["title"]])
                ok = False
        log(rows)
        if ok and not args.file:
            for path in glob.glob(mp4[:-4] + ".*"):
                shutil.move(path, os.path.join(DONE, os.path.basename(path)))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
