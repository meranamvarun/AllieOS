@echo off
setlocal
if defined ALLIEOS_PYTHON goto run
where py.exe >nul 2>&1 && (
  py -3 -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1 && goto launcher
)
for %%P in (python.exe python3.exe) do (
  for /f "delims=" %%F in ('where %%P 2^>nul ^| findstr /i /v "WindowsApps"') do (
    "%%F" -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1 && (
      set "ALLIEOS_PYTHON=%%F"
      goto run
    )
  )
)
for /d %%D in ("%ProgramFiles%\PostgreSQL\*") do (
  if exist "%%D\pgAdmin 4\python\python.exe" (
    "%%D\pgAdmin 4\python\python.exe" -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1 && (
      set "ALLIEOS_PYTHON=%%D\pgAdmin 4\python\python.exe"
      goto run
    )
  )
)
echo Set ALLIEOS_PYTHON to a Python 3.11+ executable. 1>&2
exit /b 1
:launcher
py -3 -B -X utf8 "%~dp0harness.py" %*
exit /b %errorlevel%
:run
"%ALLIEOS_PYTHON%" -B -X utf8 "%~dp0harness.py" %*
exit /b %errorlevel%
