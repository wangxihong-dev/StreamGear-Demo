@echo off
chcp 65001 >nul
title StreamGear-1-MySQL
cd /d "%~dp0..\runtime\mysql"
echo [MySQL] 正在启动数据库，看到 "ready for connections" 即成功，本窗口请勿关闭...
mysql-8.0.29-winx64\bin\mysqld.exe --defaults-file=my.ini --console
echo.
echo [MySQL] 服务已退出，按任意键关闭窗口。
pause >nul
