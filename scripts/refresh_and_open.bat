@echo off
chcp 65001 >nul
cd /d "C:\Users\chois\.gemini\antigravity\scratch\daily-intelligence-dashboard"
echo [오늘의 인텔리전스] 최신 뉴스·유튜브·입찰 데이터를 수집하고 있습니다...
python run_daily.py
start "" "C:\Users\chois\.gemini\antigravity\scratch\daily-intelligence-dashboard\docs\index.html"
