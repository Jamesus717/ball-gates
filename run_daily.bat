@echo off
rem Make today's Shorts and upload them. Point Windows Task Scheduler at this file.
rem Change --count for more videos a day. Output goes to daily.log.
cd /d "%~dp0"
echo ===== %date% %time% >> daily.log
python batch.py --count 3 >> daily.log 2>&1
python upload.py >> daily.log 2>&1
