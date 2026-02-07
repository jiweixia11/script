# Windows PowerShell 启动脚本 - 后端服务
# 使用方法: .\start_backend.ps1

Write-Host "===================================" -ForegroundColor Cyan
Write-Host "启动后端服务" -ForegroundColor Cyan
Write-Host "===================================" -ForegroundColor Cyan
Write-Host ""

# 检查是否在 backend 目录
if (-not (Test-Path "app\main.py")) {
    Write-Host "错误: 请在 backend 目录下运行此脚本" -ForegroundColor Red
    Write-Host ""
    Write-Host "推荐：使用项目根目录的启动脚本" -ForegroundColor Yellow
    Write-Host "  cd .." -ForegroundColor Cyan
    Write-Host "  .\start_backend.ps1" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "或者继续在 backend 目录运行（需要手动创建 ../static/）:" -ForegroundColor Yellow
    Write-Host "  cd backend" -ForegroundColor Cyan
    Write-Host "  .\start_backend.ps1" -ForegroundColor Cyan
    exit 1
}

# 检查 .env 文件
if (-not (Test-Path ".env")) {
    Write-Host "警告: 未找到 .env 文件" -ForegroundColor Yellow
    Write-Host "请确保已配置环境变量" -ForegroundColor Yellow
    Write-Host ""
}

# 检查 Python
try {
    $pythonVersion = python --version 2>&1
    Write-Host "✓ Python: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "× 未找到 Python，请先安装 Python 3.10+" -ForegroundColor Red
    exit 1
}

# 检查并安装依赖
Write-Host ""
Write-Host "检查依赖..." -ForegroundColor Cyan
if (Test-Path "requirements.txt") {
    Write-Host "安装/更新依赖包..." -ForegroundColor Yellow
    python -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        Write-Host "× 依赖安装失败" -ForegroundColor Red
        exit 1
    }
    Write-Host "✓ 依赖安装完成" -ForegroundColor Green
}

# 启动服务
Write-Host ""
Write-Host "===================================" -ForegroundColor Cyan
Write-Host "正在启动后端服务..." -ForegroundColor Cyan
Write-Host "===================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "服务地址:" -ForegroundColor Green
Write-Host "  - API:       http://localhost:8000" -ForegroundColor White
Write-Host "  - 文档:      http://localhost:8000/docs" -ForegroundColor White
Write-Host "  - 健康检查:  http://localhost:8000/health" -ForegroundColor White
Write-Host ""
Write-Host "按 Ctrl+C 停止服务" -ForegroundColor Yellow
Write-Host ""

# 启动 uvicorn
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
