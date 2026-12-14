@echo off
chcp 65001 >nul 2>&1
setlocal
cd /d "%~dp0"
set "PY=python -X utf8"
if not defined S9LANG set "S9LANG=zh"
title LUMIX DC-S9 Verified Module Activator

:menu
cls
if "%S9LANG%"=="en" goto menu_en
echo ============================================================
echo   LUMIX DC-S9  FW 0210  ·  已过实拍模块激活器（批处理 / CLI）
echo   功能激活 11 项  +  视频制式 14 项  ·  纯 RAM，断电复原
echo ============================================================
echo.
echo   1. 列出功能激活模块        ProRes 菜单 / 0%% NR / 静态画质 / 蓝牙闪光灯
echo   2. 列出视频制式模块        3K Open Gate / HFR / CinemaScope / H.264 4:2:2
echo   3. 查看并安装指定模块      先离线预演，确认后直连注入并回读校验
echo   4. 查询相机 / 串口状态
echo   5. 离线自检
echo   L. Switch to ENGLISH
echo   Q. 退出
echo.
set "ch="
set /p ch=请选择: 
goto dispatch

:menu_en
echo ============================================================
echo   LUMIX DC-S9  FW 0210  ·  Verified Module Activator (batch / CLI)
echo   11 feature activations  +  14 video formats  ·  RAM only, battery pull reverts
echo ============================================================
echo.
echo   1. List feature activations   ProRes menu / 0%% NR / still IQ / Bluetooth flash
echo   2. List video formats         3K Open Gate / HFR / CinemaScope / H.264 4:2:2
echo   3. Plan and install a module  offline dry-run first, then inject + readback
echo   4. Camera / serial port status
echo   5. Offline self-test
echo   L. 切换到中文
echo   Q. Quit
echo.
set "ch="
set /p ch=Select: 
goto dispatch

:dispatch
if /i "%ch%"=="1" goto listfn
if /i "%ch%"=="2" goto listvd
if /i "%ch%"=="3" goto install
if /i "%ch%"=="4" goto status
if /i "%ch%"=="5" goto selftest
if /i "%ch%"=="l" goto toggle
if /i "%ch%"=="q" exit /b 0
goto menu

:toggle
if "%S9LANG%"=="zh" (set "S9LANG=en") else (set "S9LANG=zh")
goto menu

:listfn
cls
if "%S9LANG%"=="en" (%PY% tools\archive_cli.py list --en) else (%PY% tools\archive_cli.py list)
echo.
pause
goto menu

:listvd
cls
if "%S9LANG%"=="en" (%PY% tools\archive_cli.py list --en) else (%PY% tools\archive_cli.py list)
echo.
pause
goto menu

:install
cls
if "%S9LANG%"=="en" (
  echo Enter a module ID from the list. Example: S6_3kog_2880 or S14_raw14bit_photo
) else (
  echo 输入列表中的模块 ID，例如 S6_3kog_2880 或 S14_raw14bit_photo
)
set "mk="
set /p mk=ID: 
if "%mk%"=="" goto menu
cls
if "%S9LANG%"=="en" (%PY% tools\archive_cli.py install "%mk%" --dry-run --en) else (%PY% tools\archive_cli.py install "%mk%" --dry-run)
echo.
if "%S9LANG%"=="en" (
  set "ok="
  set /p ok=Send these writes to the camera now? [y/N]: 
) else (
  set "ok="
  set /p ok=确认现在直连相机并下发？[y/N]: 
)
if /i not "%ok%"=="y" goto menu
if "%S9LANG%"=="en" (%PY% tools\archive_cli.py install "%mk%" --en) else (%PY% tools\archive_cli.py install "%mk%")
echo.
pause
goto menu

:status
cls
%PY% tools\s9direct.py status
echo.
pause
goto menu

:selftest
cls
%PY% tools\s9direct.py selftest
echo.
pause
goto menu
