@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ========================================
echo  cn-paper-agent V1.1.2 全量测试套件
echo ========================================
echo.

set BASE=%cd%
set BACKEND=%BASE%\backend
set FRONTEND=%BASE%\frontend

:: ---- Step 1: Environment Check ----
echo [1/5] 检查环境...
python --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [FAIL] Python 未安装或未加入 PATH
    echo 请安装 Python 3.10+ 并确保加入 PATH 环境变量
    pause
    exit /b 1
)
echo [ OK ] Python

node --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [WARN] Node 未安装，跳过前端构建
    set SKIP_FRONTEND=1
) else (
    echo [ OK ] Node
)

:: ---- Step 2: Install Dependencies ----
echo.
echo [2/5] 安装依赖...
cd /d "%BACKEND%"
python -m pip install -r requirements.txt -q 2>nul
python -m pip install pytest pytest-asyncio httpx -q 2>nul
echo [ OK ] 后端依赖就绪

:: ---- Step 3: Run Backend Tests ----
echo.
echo [3/5] 运行后端测试...
cd /d "%BACKEND%"
set PYTHONPATH=%BACKEND%
python -m pytest tests -v --tb=short --timeout=60 2>&1
set TEST_RESULT=%ERRORLEVEL%

:: ---- Step 4: Frontend Build ----
if "%SKIP_FRONTEND%"=="1" (
    echo.
    echo [4/5] 跳过前端构建 (Node未安装)
    goto SUMMARY
)

echo.
echo [4/5] 构建前端...
cd /d "%FRONTEND%"
call npm install -q 2>nul
call npm run build 2>&1
set BUILD_RESULT=%ERRORLEVEL%
if %BUILD_RESULT% EQU 0 (
    echo [ OK ] 前端构建通过
) else (
    echo [WARN] 前端构建有错误
)

:: ---- Step 5: Summary ----
:SUMMARY
echo.
echo ========================================
echo  测试汇总
echo ========================================
if %TEST_RESULT% EQU 0 (
    echo  后端测试: 全部通过
) else (
    echo  后端测试: 存在失败项 (exit code %TEST_RESULT%)
)
if "%SKIP_FRONTEND%"=="1" (
    echo  前端构建: 已跳过
) else if %BUILD_RESULT% EQU 0 (
    echo  前端构建: 通过
) else (
    echo  前端构建: 失败
)
echo ========================================
echo.
echo 详细结果请查看上方 pytest 输出。
echo 项目路径: %BASE%
echo.

cd /d "%BASE%"
pause