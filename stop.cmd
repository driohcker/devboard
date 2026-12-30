@echo off
setlocal
curl.exe --noproxy "*" -sS --max-time 3 -X POST http://127.0.0.1:8765/api/shutdown >nul 2>nul
if errorlevel 1 (
  echo DevBoard is not running.
) else (
  echo DevBoard stopped.
)
endlocal
