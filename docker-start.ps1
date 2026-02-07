# Docker 启动脚本 (PowerShell)
# 用于 Windows 系统快速启动 Docker 服务

Write-Host "================================" -ForegroundColor Cyan
Write-Host "剧本生成器 - Docker 启动脚本" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""

# 检查 Docker 是否运行
Write-Host "检查 Docker 状态..." -ForegroundColor Yellow
$dockerStatus = docker info 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Docker 未运行！请先启动 Docker Desktop。" -ForegroundColor Red
    exit 1
}
Write-Host "✅ Docker 正在运行" -ForegroundColor Green
Write-Host ""

# 检查 .env 文件
Write-Host "检查环境变量配置..." -ForegroundColor Yellow
if (-not (Test-Path ".env")) {
    Write-Host "⚠️  未找到 .env 文件" -ForegroundColor Yellow
    Write-Host "正在从 env.example 复制..." -ForegroundColor Yellow
    Copy-Item "env.example" ".env"
    Write-Host "✅ 已创建 .env 文件" -ForegroundColor Green
    Write-Host "⚠️  请编辑 .env 文件，填写你的 API 密钥！" -ForegroundColor Yellow
    Write-Host ""
    
    $continue = Read-Host "是否继续启动？(y/n)"
    if ($continue -ne "y") {
        Write-Host "启动已取消" -ForegroundColor Yellow
        exit 0
    }
} else {
    Write-Host "✅ .env 文件存在" -ForegroundColor Green
}
Write-Host ""

# 创建必要的目录
Write-Host "创建必要的目录..." -ForegroundColor Yellow
$directories = @(
    "data",
    "static",
    "static\audio",
    "static\images",
    "static\images\scenes",
    "static\images\characters",
    "static\video",
    "static\video\scenes"
)

foreach ($dir in $directories) {
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
        Write-Host "  创建目录: $dir" -ForegroundColor Gray
    }
}
Write-Host "✅ 目录检查完成" -ForegroundColor Green
Write-Host ""

# 检查是否需要重新构建
$rebuild = $args -contains "--build"
if ($rebuild) {
    Write-Host "正在重新构建 Docker 镜像..." -ForegroundColor Yellow
    docker-compose build
    if ($LASTEXITCODE -ne 0) {
        Write-Host "❌ 构建失败！" -ForegroundColor Red
        exit 1
    }
    Write-Host "✅ 构建完成" -ForegroundColor Green
    Write-Host ""
}

# 启动服务
Write-Host "启动 Docker 服务..." -ForegroundColor Yellow
if ($rebuild) {
    docker-compose up -d --build
} else {
    docker-compose up -d
}

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ 启动失败！" -ForegroundColor Red
    exit 1
}

Write-Host "✅ 服务启动成功！" -ForegroundColor Green
Write-Host ""

# 等待服务就绪
Write-Host "等待服务就绪..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

# 检查服务状态
Write-Host ""
Write-Host "服务状态：" -ForegroundColor Cyan
docker-compose ps

Write-Host ""
Write-Host "================================" -ForegroundColor Cyan
Write-Host "🎉 启动完成！" -ForegroundColor Green
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "访问地址：" -ForegroundColor Yellow
Write-Host "  前端界面: http://localhost:8968" -ForegroundColor White
Write-Host "  API 文档: http://localhost:8968/docs" -ForegroundColor White
Write-Host "  健康检查: http://localhost:8968/api/health" -ForegroundColor White
Write-Host ""
Write-Host "常用命令：" -ForegroundColor Yellow
Write-Host "  查看日志: docker-compose logs -f" -ForegroundColor White
Write-Host "  停止服务: docker-compose down" -ForegroundColor White
Write-Host "  重启服务: docker-compose restart" -ForegroundColor White
Write-Host ""

# 询问是否查看日志
$viewLogs = Read-Host "是否查看服务日志？(y/n)"
if ($viewLogs -eq "y") {
    Write-Host ""
    Write-Host "按 Ctrl+C 退出日志查看" -ForegroundColor Yellow
    Start-Sleep -Seconds 2
    docker-compose logs -f
}
