@echo off
rem Make today's Shorts and send them to Buffer as drafts (TikTok, Instagram, YouTube).
rem Point Windows Task Scheduler at this file. Output goes to daily.log.
rem Add --queue to buffer_post.py to skip the drafts and post straight into the queue.
rem Old direct-YouTube route (private only until Google audits): python upload.py
cd /d "%~dp0"
echo ===== %date% %time% >> daily.log
python batch.py --count 3 >> daily.log 2>&1
python buffer_post.py >> daily.log 2>&1
