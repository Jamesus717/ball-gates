#!/usr/bin/env bash
# Every morning on the Linux server: make 3 videos, each a DIFFERENT format picked at random from formats/
# (not repeating yesterday's where possible), then schedule them on TikTok, Instagram and YouTube through
# Buffer at 12:00, 17:00 and 20:00. Run it from cron or a systemd timer. Output: daily.log.
# Drop --queue to send drafts for approval instead. To change how many, edit DAILY below.
set -u
cd "$(dirname "$0")" || exit 1
DAILY=3
PY=./.venv/bin/python
[ -x "$PY" ] || PY=python3
{
  echo "===== $(date '+%a %d %b %Y %H:%M:%S')"
  "$PY" batch.py --daily "$DAILY"
  # TikTok is posted by hand for now (2026-12-13): copy today's videos + captions to manual/ (kept 7 days),
  # served on the tailnet; remove --skip tiktok to let Buffer post it again.
  mkdir -p manual
  for m in queue/*.mp4; do
    [ -e "$m" ] || continue
    cp "$m" manual/
    "$PY" -c "import json,sys; print(json.load(open(sys.argv[1]))['title'])" "${m%.mp4}.meta.json" > "manual/$(basename "${m%.mp4}").txt"
  done
  find manual -type f -mtime +7 -delete
  "$PY" buffer_post.py --queue --slots 12:00,17:00,20:00 --skip tiktok
} >> daily.log 2>&1
