"""Upload the videos batch.py made (queue/) to YouTube, then move them to uploaded/.

    python upload.py --dry-run            # show what would go up, upload nothing
    python upload.py                      # upload everything in queue/ as PRIVATE
    python upload.py --limit 2 --privacy unlisted

Needs client_secret.json (from Google Cloud, see README) next to this file.
The first run opens a browser to sign in to the channel; after that the
sign-in is kept in token.json. Neither file goes in git.

New Google API projects can only upload private videos until Google audits
them, so private is the default. Uses the YouTube Data API (free, about 100
uploads a day by default).
"""
import argparse
import csv
import glob
import json
import os
import shutil
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
QUEUE = os.path.join(HERE, "queue")
DONE = os.path.join(HERE, "uploaded")
SECRET = os.path.join(HERE, "client_secret.json")
TOKEN = os.path.join(HERE, "token.json")
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
CATEGORY = "24"   # Entertainment


def youtube():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file(TOKEN, SCOPES) if os.path.exists(TOKEN) else None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(SECRET):
                raise SystemExit("client_secret.json is missing: see 'YouTube setup' in README.md")
            creds = InstalledAppFlow.from_client_secrets_file(SECRET, SCOPES).run_local_server(port=0)
        with open(TOKEN, "w", encoding="utf-8") as f:
            f.write(creds.to_json())
    return build("youtube", "v3", credentials=creds)


def queued():
    """[(mp4, meta.json)] ready to go, oldest first."""
    out = []
    for mp4 in sorted(glob.glob(os.path.join(QUEUE, "*.mp4"))):
        meta = mp4[:-4] + ".meta.json"
        if os.path.exists(meta):
            out.append((mp4, meta))
    return out


def upload(yt, mp4, meta, privacy):
    from googleapiclient.http import MediaFileUpload
    body = {
        "snippet": {"title": meta["title"][:100], "description": meta["description"], "tags": meta["tags"],
                    "categoryId": CATEGORY},
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(mp4, mimetype="video/mp4", chunksize=-1, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    return resp["id"]


def move_done(mp4, video_id, title, privacy):
    os.makedirs(DONE, exist_ok=True)
    stem = mp4[:-4]
    for path in glob.glob(stem + ".*"):                       # .mp4, .json, .meta.json
        shutil.move(path, os.path.join(DONE, os.path.basename(path)))
    log = os.path.join(DONE, "uploads.csv")
    new = not os.path.exists(log)
    with open(log, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["uploaded", "file", "video_id", "url", "privacy", "title"])
        w.writerow([datetime.now().isoformat(timespec="seconds"), os.path.basename(mp4), video_id,
                    f"https://youtube.com/shorts/{video_id}", privacy, title])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=0, help="upload at most this many (default: all)")
    ap.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    ap.add_argument("--dry-run", action="store_true", help="list what would be uploaded, upload nothing")
    args = ap.parse_args()

    todo = queued()
    if args.limit:
        todo = todo[:args.limit]
    if not todo:
        print("queue/ is empty: run batch.py first")
        return
    for mp4, meta_path in todo:
        with open(meta_path, encoding="utf-8") as f:
            print(f"{'would upload' if args.dry_run else 'upload'}: {os.path.basename(mp4)}  {json.load(f)['title']}")
    if args.dry_run:
        return

    from googleapiclient.errors import HttpError
    yt = youtube()
    for mp4, meta_path in todo:
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
        try:
            vid = upload(yt, mp4, meta, args.privacy)
        except HttpError as e:
            if e.resp.status == 403 and b"quota" in e.content.lower():
                print("daily upload quota used up: the rest stay in queue/ for next time")
                sys.exit(1)
            raise
        move_done(mp4, vid, meta["title"], args.privacy)
        print(f"  done: https://youtube.com/shorts/{vid} ({args.privacy})")


if __name__ == "__main__":
    main()
