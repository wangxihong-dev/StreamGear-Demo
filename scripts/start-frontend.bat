@echo off
chcp 65001 >nul
title StreamGear-3-Frontend
set "NODE_HOME=%~dp0..\runtime\node"
set "PATH=%NODE_HOME%;%PATH%"
set "VITE_USE_MOCK=false"
cd /d "%~dp0..\frontend"
echo [Frontend] 正在启动 Vite 前端（v0.4，真实后端模式），看到 "Local: http://localhost:5173/" 即成功，本窗口请勿关闭...
"%NODE_HOME%\npm.cmd" run dev
echo.
echo [Frontend] 服务已退出，按任意键关闭窗口。
pause >nul
