Set oWS = WScript.CreateObject("WScript.Shell")
sLinkFile = "C:\Users\user\Desktop\施智凱老師-課表與津貼系統.lnk"
Set oLink = oWS.CreateShortcut(sLinkFile)
oLink.TargetPath = "C:\Users\user\.gemini\antigravity\scratch\teacher_schedule_app\run_app.bat"
oLink.WorkingDirectory = "C:\Users\user\.gemini\antigravity\scratch\teacher_schedule_app"
oLink.Description = "施智凱老師 課表管理與每月津貼計算系統"
oLink.IconLocation = "shell32.dll, 43"
oLink.Save
