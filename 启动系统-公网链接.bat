@echo off
chcp 936 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"
title 酒店客房预订管理系统 - 公网临时链接

rem ---------- 定位可用的 Python：优先带 Django 的解释器 ----------
set "PYTHON=%HOTEL_PYTHON%"
if defined PYTHON goto :py_ready
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import django" >nul 2>&1
    if not errorlevel 1 set "PYTHON=py -3"
)
if defined PYTHON goto :py_ready
where python >nul 2>nul
if not errorlevel 1 (
    python -c "import django" >nul 2>&1
    if not errorlevel 1 set "PYTHON=python"
)
if not defined PYTHON (
    echo [错误] 没有找到已安装 Django 的 Python，请先执行：
    echo        py -3 -m pip install -r requirements.txt
    pause
    exit /b 1
)
:py_ready

%PYTHON% -c "import django" 2>nul
if errorlevel 1 (
    echo [错误] 当前解释器没有安装 Django，请先执行：
    echo        %PYTHON% -m pip install -r requirements.txt
    pause
    exit /b 1
)

if not exist "scripts\bin\cloudflared.exe" (
    echo [错误] 缺少隧道客户端 scripts\bin\cloudflared.exe
    echo        请先双击运行： scripts\download_cloudflared.bat
    echo.
    pause
    exit /b 1
)

echo ================================================================
echo    酒店客房预订管理系统  -  公网临时链接
echo ================================================================
echo.

netstat -ano | findstr ":8000" | findstr "LISTENING" >nul 2>&1
if not errorlevel 1 (
    echo [提示] 检测到 8000 端口已有服务在运行，直接复用，不再重复启动。
) else (
    echo [1/2] 正在启动本机服务 ...
    start "HotelServer" /min %PYTHON% -u manage.py runserver 127.0.0.1:8000
    echo        等待服务就绪 ...
    rem 用 ping 做延时，避免 PATH 中存在 Git 自带的 timeout 命令导致报错
    ping -n 7 127.0.0.1 >nul 2>&1
)
echo.

echo [2/2] 正在建立公网隧道，首次连接约需 10 - 20 秒 ...
echo.
echo ----------------------------------------------------------------
echo   下面出现 https://xxxx-xxxx.trycloudflare.com 这样的地址，
echo   就是公网链接。复制发给任何人，对方浏览器直接打开即可。
echo.
echo   * 本窗口必须保持打开，关掉窗口链接立即失效
echo   * 每次启动链接都会变，重新运行本脚本会生成新链接
echo   * 演示结束后随手关闭窗口，不要长期对外暴露
echo ----------------------------------------------------------------
echo.

scripts\bin\cloudflared.exe tunnel --url http://127.0.0.1:8000

echo.
echo 隧道已关闭，公网链接已失效。
echo 提示：最小化的 HotelServer 窗口还开着，不需要时可以直接关闭。
echo.
pause >nul
