@echo off
chcp 65001 >nul
echo ========================================
echo  cn-paper-agent 全量测试套件
echo  V1.1 工程加固版
echo ========================================
echo.

set BASE_DIR=%~dp0backend
cd /d "%BASE_DIR%"

set PASSED=0
set FAILED=0
set TOTAL=0

echo [1/10] test_agent_contracts.py
python -m pytest tests\test_agent_contracts.py -v --tb=short 2>nul
if %ERRORLEVEL% EQU 0 (set /a PASSED+=1) else (set /a FAILED+=1)
set /a TOTAL+=1
echo.

echo [2/10] test_data_fabrication_guard.py
python -m pytest tests\test_data_fabrication_guard.py -v --tb=short 2>nul
if %ERRORLEVEL% EQU 0 (set /a PASSED+=1) else (set /a FAILED+=1)
set /a TOTAL+=1
echo.

echo [3/10] test_reference_no_fake.py
python -m pytest tests\test_reference_no_fake.py -v --tb=short 2>nul
if %ERRORLEVEL% EQU 0 (set /a PASSED+=1) else (set /a FAILED+=1)
set /a TOTAL+=1
echo.

echo [4/10] test_chart_guard.py
python -m pytest tests\test_chart_guard.py -v --tb=short 2>nul
if %ERRORLEVEL% EQU 0 (set /a PASSED+=1) else (set /a FAILED+=1)
set /a TOTAL+=1
echo.

echo [5/10] test_workflow_resume.py
python -m pytest tests\test_workflow_resume.py -v --tb=short 2>nul
if %ERRORLEVEL% EQU 0 (set /a PASSED+=1) else (set /a FAILED+=1)
set /a TOTAL+=1
echo.

echo [6/10] test_mock_isolation.py
python -m pytest tests\test_mock_isolation.py -v --tb=short 2>nul
if %ERRORLEVEL% EQU 0 (set /a PASSED+=1) else (set /a FAILED+=1)
set /a TOTAL+=1
echo.

echo [7/10] test_evidence_store.py
python -m pytest tests\test_evidence_store.py -v --tb=short 2>nul
if %ERRORLEVEL% EQU 0 (set /a PASSED+=1) else (set /a FAILED+=1)
set /a TOTAL+=1
echo.

echo [8/10] test_quality_gate.py
python -m pytest tests\test_quality_gate.py -v --tb=short 2>nul
if %ERRORLEVEL% EQU 0 (set /a PASSED+=1) else (set /a FAILED+=1)
set /a TOTAL+=1
echo.

echo [9/10] test_artifact_versioning.py
python -m pytest tests\test_artifact_versioning.py -v --tb=short 2>nul
if %ERRORLEVEL% EQU 0 (set /a PASSED+=1) else (set /a FAILED+=1)
set /a TOTAL+=1
echo.

echo [10/10] test_e2e_regression.py
python -m pytest tests\test_e2e_regression.py -v --tb=short 2>nul
if %ERRORLEVEL% EQU 0 (set /a PASSED+=1) else (set /a FAILED+=1)
set /a TOTAL+=1
echo.

echo ========================================
echo  测试汇总
echo ========================================
echo  通过: %PASSED%/%TOTAL%
echo  失败: %FAILED%/%TOTAL%
echo ========================================
pause