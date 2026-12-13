# 매일 07:00 전체 브리핑 + 09:15 시청률/화제성 갱신 + 10:00 카카오톡 모바일 요약본 발송
# pythonw.exe(무음 백그라운드 실행)를 사용하여 검은 CMD 창 팝업 방지
$ProjectDir = "C:\Users\chois\.gemini\antigravity\scratch\daily-intelligence-dashboard"
$PythonwExe = "C:\Users\chois\AppData\Local\Python\pythoncore-3.14-64\pythonw.exe"
if (-not (Test-Path $PythonwExe)) {
    $PythonwExe = (Get-Command python).Source
}
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew

# 1) 매일 07:00 AM 전체 브리핑 수집·빌드 (발송은 10:00에 시청률 포함 완성본으로 1회 전송)
$Action0700 = New-ScheduledTaskAction -Execute $PythonwExe -Argument "`"$ProjectDir\run_daily.py`" --no-send" -WorkingDirectory $ProjectDir
$Trigger0700 = New-ScheduledTaskTrigger -Daily -At 07:00AM
Register-ScheduledTask -TaskName "DailyIntelligenceBriefing0700" -Action $Action0700 -Trigger $Trigger0700 -Settings $Settings -Force | Out-Null

# 2) 매일 09:15 AM 전일 드라마·예능 시청률 및 화제성 노티 갱신
$Action0915 = New-ScheduledTaskAction -Execute $PythonwExe -Argument "`"$ProjectDir\run_daily.py`" --ratings-only" -WorkingDirectory $ProjectDir
$Trigger0915 = New-ScheduledTaskTrigger -Daily -At 09:15AM
Register-ScheduledTask -TaskName "DailyRatingsUpdate0915" -Action $Action0915 -Trigger $Trigger0915 -Settings $Settings -Force | Out-Null

# 3) 매일 10:00 AM 완성된 브리핑 요약본 카카오톡(모바일) 자동 전송
$Action1000 = New-ScheduledTaskAction -Execute $PythonwExe -Argument "`"$ProjectDir\run_daily.py`" --send-only" -WorkingDirectory $ProjectDir
$Trigger1000 = New-ScheduledTaskTrigger -Daily -At 10:00AM
Register-ScheduledTask -TaskName "DailyKakaoSend1000" -Action $Action1000 -Trigger $Trigger1000 -Settings $Settings -Force | Out-Null

# 4) Windows 로그인 시 대시보드 내부 '지금 업데이트' 버튼용 경량 로컬 서버 자동 기동
$ActionSrv = New-ScheduledTaskAction -Execute $PythonwExe -Argument "`"$ProjectDir\scripts\local_update_server.py`"" -WorkingDirectory $ProjectDir
$TriggerSrv = New-ScheduledTaskTrigger -AtLogOn
$SettingsSrv = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Days 365) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "DailyIntelligenceUpdateServer" -Action $ActionSrv -Trigger $TriggerSrv -Settings $SettingsSrv -Force | Out-Null

Write-Output "✅ Windows 스케줄러 4건 등록 완료: 07:00 전체수집 · 09:15 시청률갱신 · 10:00 카톡발송 · 로그인시 업데이트버튼 서버"
