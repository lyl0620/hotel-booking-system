@echo off
chcp 936 >nul
cd /d "%~dp0"

echo ============================================
echo   酒店客房预订管理系统
echo   访问地址：http://127.0.0.1:8000
echo   停止服务：在本窗口按 Ctrl+C，或直接关闭窗口
echo ============================================
echo.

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

start "" http://127.0.0.1:8000/
%PYTHON% -u manage.py runserver 127.0.0.1:8000

echo.
echo 服务已停止。按任意键关闭窗口。
pause >nul
