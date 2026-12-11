@echo off
chcp 65001 >nul
cd /d "%~dp0"
python sync_flashcards.py %*
if errorlevel 1 (
    echo.
    echo [錯誤] 同步失敗，請確認已安裝 Python 3。
)
echo.
pause
