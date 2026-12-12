@echo off
chcp 65001 >nul
title StreamGear-2-Backend
cd /d "%~dp0..\backend"
echo [Backend] 正在启动 FastAPI 后端（v0.4），看到 "Uvicorn running on http://0.0.0.0:8000" 即成功，本窗口请勿关闭...
"%~dp0..\.venv\Scripts\python.exe" -m alembic upgrade head
if errorlevel 1 (
  echo [Backend] 数据库升级失败，请查看上方提示。
  pause
  exit /b 1
)
"%~dp0..\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
echo.
echo [Backend] 服务已退出，按任意键关闭窗口。
pause >nul
