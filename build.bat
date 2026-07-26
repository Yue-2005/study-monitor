@echo off
chcp 65001 >nul
echo ========================================
echo  Study Monitor — 打包为 exe
echo ========================================
echo.

REM 检查 PyInstaller
pip show pyinstaller >nul 2>&1
if %errorlevel% neq 0 (
    echo 正在安装 PyInstaller...
    pip install pyinstaller -q
    echo.
)

echo 开始打包...
pyinstaller ^
    --onefile ^
    --windowed ^
    --noconsole ^
    --name "Study Monitor" ^
    --icon=NUL ^
    --add-data "config.json;." ^
    --hidden-import pystray._win32 ^
    --hidden-import plyer.platforms.win.notification ^
    main.py

echo.
echo ========================================
echo  打包完成！
echo  exe 位置: dist\Study Monitor.exe
echo ========================================
pause
