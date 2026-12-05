"""Post the videos batch.py made (queue/) to TikTok, Instagram Reels and YouTube Shorts through Buffer.

    python buffer_post.py --dry-run        # show what would go out, send nothing
    python buffer_post.py                  # DRAFTS on every channel: approve them in Buffer
    python buffer_post.py --queue          # straight into each channel's Buffer queue (goes public)
    python buffer_post.py --file uploaded/short_x.mp4 --only youtube

Needs BUFFER_API_KEY in .env (Buffer > Settings > API; the key needs the
assets:write and assets:read scopes for uploads). The video is uploaded to
Buffer once, then one post is made per channel. Done videos move to posted/
and every post is logged in posted/posts.csv.

Buffer free plan: 3 channels, 10 scheduled posts per channel at a time.
Drafts don't count towards that limit; --queue posts do.
"""
import argparse
import base64
import csv
import glob
import json
import os
import shutil
import sys
from datetime import datetime

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
QUEUE = os.path.join(HERE, "queue")
DONE = os.path.join(HERE, "posted")
API = "https://api.buffer.com"
UPLOADS = "https://uploads.buffer.com/uploads"
YT_CATEGORY = "24"   # Entertainment
SERVICES = ("tiktok", "instagram", "youtube")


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

    def post(self, chan, asset, meta, draft):
        title = meta["title"]
        caption = f"{title.replace(' #shorts', '')}\n\nComment your guess before the end!\n\n" \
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
               "mode": "addToQueue", "saveToDraft": draft,
               "assets": [{"video": {"id": asset, "metadata": {"thumbnailOffset": 1000}}}]}
        if md:
            inp["metadata"] = md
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
    ap.add_argument("--queue", action="store_true", help="schedule into the Buffer queue (public) instead of drafts")
    ap.add_argument("--limit", type=int, default=0, help="post at most this many videos (default: all)")
    ap.add_argument("--only", choices=SERVICES, help="post to just this service")
    ap.add_argument("--file", help="post this mp4 (needs its .meta.json) instead of queue/; it isn't moved")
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
    if not chans:
        raise SystemExit("no connected TikTok / Instagram / YouTube channels in Buffer")
    how = "queue" if args.queue else "draft"
    print("channels: " + ", ".join(f"{c['service']} ({c['name']})" for c in chans))

    failed = False
    for mp4, meta_path in todo:
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
        name = os.path.basename(mp4)
        print(f"{'would post' if args.dry_run else 'post'} as {how}: {name}  {meta['title']}")
        if args.dry_run:
            continue
        asset = bf.upload(org, mp4)
        rows, ok = [], True
        for c in chans:
            try:
                p = bf.post(c, asset, meta, draft=not args.queue)
                print(f"  {c['service']}: {p['status']} {p.get('dueAt') or ''}")
                rows.append([datetime.now().isoformat(timespec="seconds"), name, c["service"], c["name"],
                             p["id"], p["status"], p.get("dueAt") or "", meta["title"]])
            except RuntimeError as e:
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
