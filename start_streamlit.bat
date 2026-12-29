@echo off
setlocal

cd /d "%~dp0" || exit /b 1

where uv.exe >nul 2>&1
if errorlevel 1 (
    echo uv was not found on PATH. Install uv and reopen this window.
    pause
    exit /b 1
)

uv run --no-project --with-requirements "support_app\requirements.txt" streamlit run "support_app\app.py" --server.address 127.0.0.1
set "streamlit_exit=%errorlevel%"
if not "%streamlit_exit%"=="0" (
    echo Streamlit exited with code %streamlit_exit%.
    pause
)
exit /b %streamlit_exit%
