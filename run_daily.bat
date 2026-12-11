@echo off
rem Every morning: make 2 Shorts + 2 1v1 maths duels and schedule them on TikTok, Instagram and YouTube through Buffer
rem at the next free slots (12:00, 15:00, 17:00, 20:00). Task Scheduler runs this at 09:00. Output: daily.log.
rem Drop --queue to send drafts for approval instead. Old direct-YouTube route: python upload.py
cd /d "%~dp0"
echo ===== %date% %time% >> daily.log
python batch.py --count 2 >> daily.log 2>&1
python batch.py --count 2 --format duel >> daily.log 2>&1
python buffer_post.py --queue --slots 12:00,15:00,17:00,20:00 >> daily.log 2>&1
