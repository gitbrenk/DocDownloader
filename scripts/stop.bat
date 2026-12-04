@echo off
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.ExecutablePath -like '%ROOT%\env\*' -and $_.CommandLine -like '*app.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId; 'Stopped PID ' + $_.ProcessId }"
