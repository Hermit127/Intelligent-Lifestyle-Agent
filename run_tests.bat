@echo off
REM 后端API测试自动化脚本 (Windows版本)
REM 用法: run_tests.bat [quick|full]

setlocal enabledelayedexpansion

REM 设置颜色（Windows 10+）
set "GREEN=[92m"
set "YELLOW=[93m"
set "RED=[91m"
set "NC=[0m"

echo ========================================
echo   后端API测试自动化
echo ========================================
echo.

REM 检查Python
echo [INFO] 检查Python环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python未安装
    pause
    exit /b 1
)
echo [SUCCESS] Python已安装

REM 检查依赖
echo [INFO] 检查依赖库...
python -c "import requests" >nul 2>&1
if errorlevel 1 (
    echo [INFO] 安装requests库...
    pip install requests
)
echo [SUCCESS] 依赖库已就绪

REM 检查后端服务
echo [INFO] 检查后端服务...
curl -s http://localhost:8000/health >nul 2>&1
if errorlevel 1 (
    echo [ERROR] 后端服务未运行
    echo 请先启动后端服务:
    echo   cd backend
    echo   uvicorn app.main:app --reload
    pause
    exit /b 1
)
echo [SUCCESS] 后端服务正在运行
echo.

REM 选择测试类型
set TEST_TYPE=%1
if "%TEST_TYPE%"=="" set TEST_TYPE=full

if "%TEST_TYPE%"=="quick" (
    echo ========================================
    echo   快速健康检查
    echo ========================================
    python quick_health_check.py
    if errorlevel 1 (
        echo [ERROR] 快速检查失败
        pause
        exit /b 1
    )
    echo [SUCCESS] 快速检查通过
) else if "%TEST_TYPE%"=="full" (
    echo ========================================
    echo   快速健康检查
    echo ========================================
    python quick_health_check.py
    if errorlevel 1 (
        echo [ERROR] 快速检查失败
        pause
        exit /b 1
    )
    echo.
    
    echo ========================================
    echo   运行完整API测试
    echo ========================================
    
    REM 创建测试结果目录
    if not exist test_results mkdir test_results
    
    REM 生成时间戳
    for /f "tokens=1-4 delims=/ " %%a in ('date /t') do (set mydate=%%a%%b%%c)
    for /f "tokens=1-2 delims=: " %%a in ('time /t') do (set mytime=%%a%%b)
    set TIMESTAMP=%mydate%_%mytime%
    set LOG_FILE=test_results\test_%TIMESTAMP%.log
    
    echo [INFO] 测试结果将保存到: %LOG_FILE%
    
    REM 运行测试
    python test_backend_api.py > "%LOG_FILE%" 2>&1
    type "%LOG_FILE%"
    
    echo [SUCCESS] 完整测试完成
    echo [INFO] 测试日志: %LOG_FILE%
) else (
    echo [ERROR] 未知参数: %TEST_TYPE%
    echo 用法: %~nx0 [quick^|full]
    echo   quick - 快速健康检查
    echo   full  - 完整测试（默认）
    pause
    exit /b 1
)

echo.
echo ========================================
echo   测试完成
echo ========================================
echo [INFO] 查看API文档: http://localhost:8000/docs
echo.
pause
