import os
import subprocess

desktop = os.path.join(os.path.expanduser('~'), 'Desktop')
target = r'C:\Users\user\.gemini\antigravity\scratch\teacher_schedule_app\run_app.bat'
workdir = r'C:\Users\user\.gemini\antigravity\scratch\teacher_schedule_app'
shortcut = os.path.join(desktop, '施智凱老師-課表與津貼系統.lnk')

ps_script = f'''
$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut("{shortcut}")
$Shortcut.TargetPath = "{target}"
$Shortcut.WorkingDirectory = "{workdir}"
$Shortcut.Description = "施智凱老師 課表管理與每月津貼計算系統"
$Shortcut.IconLocation = "shell32.dll, 43"
$Shortcut.Save()
'''

ps_file = os.path.join(workdir, 'make_shortcut.ps1')
with open(ps_file, 'w', encoding='utf-8-sig') as f:
    f.write(ps_script)

result = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ps_file], capture_output=True, text=True)
if result.returncode == 0:
    print(f"✅ 捷徑已成功建立在桌面：{shortcut}")
else:
    print("Error:", result.stderr)
