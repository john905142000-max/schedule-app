@echo off
chcp 65001 >nul
echo ========================================================
echo   設定 Windows 每日自動同步課表排程
echo ========================================================
echo.
echo 正在向 Windows 工作排程器註冊每日早上 07:00 自動執行...
echo.

set SCRIPT_PATH=%~dp0scheduler.py

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$Action = New-ScheduledTaskAction -Execute 'python.exe' -Argument '\"%SCRIPT_PATH%\"'; " ^
  "$Trigger = New-ScheduledTaskTrigger -Daily -At 7am; " ^
  "$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable; " ^
  "Register-ScheduledTask -TaskName 'UpdateTeacherSchedule_Shi' -Action $Action -Trigger $Trigger -Settings $Settings -Description '每日自動同步施智凱老師校網課表' -Force;"

if %errorlevel% equ 0 (
    echo.
    echo [OK] 成功設定！每天早上 07:00 將自動同步最新校網課表。
) else (
    echo.
    echo [提示] 若權限不足，請右鍵選擇「以系統管理員身分執行」。
)

echo.
pause
