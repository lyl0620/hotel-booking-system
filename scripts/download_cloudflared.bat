@echo off
chcp 936 >nul
cd /d "%~dp0.."
title 下载隧道客户端 cloudflared

if not exist "scripts\bin" mkdir "scripts\bin"

echo ================================================================
echo   正在下载 cloudflared 隧道客户端（约 53 MB），请耐心等待 ...
echo ================================================================
echo.

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; try { Invoke-WebRequest -UseBasicParsing -Uri 'https://gh-proxy.com/https://github.com/cloudflare/cloudflared/releases/download/2026.10.7/cloudflared-windows-amd64.exe' -OutFile 'scripts\bin\cloudflared.exe' } catch { exit 1 }"

if not exist "scripts\bin\cloudflared.exe" (
    echo.
    echo [失败] 自动下载未成功，请手动下载后放到 scripts\bin\ 目录：
    echo        https://github.com/cloudflare/cloudflared/releases/latest
    echo        文件名选择 cloudflared-windows-amd64.exe，重命名为 cloudflared.exe
    echo.
    pause
    exit /b 1
)

echo.
echo [完成] 已保存到 scripts\bin\cloudflared.exe
echo        现在可以双击「启动系统-公网链接.bat」对外分享。
echo.
pause >nul
