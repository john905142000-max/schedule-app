
$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut("C:\Users\user\Desktop\施智凱老師-課表與津貼系統.lnk")
$Shortcut.TargetPath = "C:\Users\user\.gemini\antigravity\scratch\teacher_schedule_app\run_app.bat"
$Shortcut.WorkingDirectory = "C:\Users\user\.gemini\antigravity\scratch\teacher_schedule_app"
$Shortcut.Description = "施智凱老師 課表管理與每月津貼計算系統"
$Shortcut.IconLocation = "shell32.dll, 43"
$Shortcut.Save()
