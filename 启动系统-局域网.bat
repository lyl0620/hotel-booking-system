@echo off
chcp 936 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"
title 酒店客房预订管理系统 - 局域网共享模式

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

rem ---------- 识别本机内网 IP ----------
set "LANIP="
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
    set "_IPLINE=%%a"
    for /f "tokens=* delims= " %%b in ("!_IPLINE!") do set "_IPCAND=%%b"
    rem 跳过 169.254.x.x 这类自动分配的无效地址
    echo !_IPCAND! | findstr /b /c:"169.254." >nul || set "LANIP=!_IPCAND!"
)

rem ---------- 放行防火墙 8000 端口（需要管理员权限，失败不影响本机访问） ----------
set "FWMSG=已存在防火墙放行规则"
netsh advfirewall firewall show rule name="HotelSystem-8000" >nul 2>&1
if errorlevel 1 (
    netsh advfirewall firewall add rule name="HotelSystem-8000" dir=in action=allow protocol=TCP localport=8000 >nul 2>&1
    if errorlevel 1 (
        set "FWMSG=未放行（需要管理员权限，见下方提示）"
    ) else (
        set "FWMSG=已自动放行 TCP 8000"
    )
)

echo ================================================================
echo    酒店客房预订管理系统  -  局域网共享模式
echo ----------------------------------------------------------------
echo    本机访问       : http://127.0.0.1:8000
if defined LANIP (
    echo    同网络他人访问 : http://!LANIP!:8000
) else (
    echo    同网络他人访问 : 未识别到内网 IP，请手动执行 ipconfig 查看
)
echo    防火墙         : !FWMSG!
echo ----------------------------------------------------------------
echo    把上面「同网络他人访问」的地址发给同一 WiFi / 同一路由器
echo    下的人，对方用浏览器打开即可（无需安装任何东西）。
echo ----------------------------------------------------------------
echo    停止服务：Ctrl+C，或直接关闭本窗口
echo ================================================================
echo.
if defined LANIP (
    if not "!FWMSG!"=="已自动放行 TCP 8000" if not "!FWMSG!"=="已存在防火墙放行规则" (
        echo [提示] 他人打不开时，请右键本文件 -^> 「以管理员身份运行」，
        echo        或者手动放行端口：控制面板 - 系统和安全 - Windows Defender
        echo        防火墙 - 高级设置 - 入站规则 - 新建规则 - 端口 8000。
        echo.
    )
)

start "" http://127.0.0.1:8000/
%PYTHON% -u manage.py runserver 0.0.0.0:8000

echo.
echo 服务已停止。按任意键关闭窗口。
pause >nul
