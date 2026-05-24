@echo off
chcp 65001 >nul
echo ========================================
echo  中文期刊论文自动研究与写作系统
echo  启动脚本
echo ========================================
echo.

echo [1/2] 启动后端服务 (端口 8000)...
start "CN-Paper-Backend" cmd /c "cd /d "%~dp0backend" && python main.py"

echo [2/2] 启动前端服务 (端口 3000)...
start "CN-Paper-Frontend" cmd /c "cd /d "%~dp0frontend" && npm run dev"

echo.
echo 服务已启动！
echo 后端: http://localhost:8000
echo 前端: http://localhost:3000
echo 健康检查: http://localhost:8000/health
echo.
pause