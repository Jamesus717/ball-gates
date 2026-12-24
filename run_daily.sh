#!/usr/bin/env bash
# Every morning on the Linux server: make 2 rhythm game videos (rhythm.py), each a different game, then schedule
# them on YouTube and Instagram through Buffer. TikTok is posted by hand (Borty, 2026-12-24): videos and captions
# are copied to manual/. Run by ballgate-daily.timer. Output: daily.log. Drop --queue to send drafts instead.
set -u
cd "$(dirname "$0")" || exit 1
DAILY=2
PY=./.venv/bin/python
[ -x "$PY" ] || PY=python3
{
  echo "===== $(date '+%a %d %b %Y %H:%M:%S')"
  "$PY" rhythm.py --daily "$DAILY"
  # For posting to TikTok by hand: kept 7 days, served on the tailnet.
  mkdir -p manual
  for m in queue/*.mp4; do
    [ -e "$m" ] || continue
    cp "$m" manual/
    "$PY" -c "import json,sys; m=json.load(open(sys.argv[1])); print(m.get('caption') or m['title'])" "${m%.mp4}.meta.json" > "manual/$(basename "${m%.mp4}").txt"
  done
  find manual -type f -mtime +7 -delete
  "$PY" buffer_post.py --queue --slots 12:00,17:00,20:00 --skip tiktok
} >> daily.log 2>&1
