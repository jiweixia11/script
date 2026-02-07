# Docker 部署验证脚本 (PowerShell)
# 用于验证 Docker 部署的配置是否正确

Write-Host "================================" -ForegroundColor Cyan
Write-Host "Docker 部署配置验证" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""

$errors = 0
$warnings = 0

# 检查 Docker
Write-Host "1. 检查 Docker..." -ForegroundColor Yellow
try {
    $dockerVersion = docker --version
    Write-Host "   ✓ Docker: $dockerVersion" -ForegroundColor Green
} catch {
    Write-Host "   × Docker 未安装或未运行" -ForegroundColor Red
    $errors++
}

# 检查 Docker Compose
Write-Host ""
Write-Host "2. 检查 Docker Compose..." -ForegroundColor Yellow
try {
    $composeVersion = docker-compose --version
    Write-Host "   ✓ Docker Compose: $composeVersion" -ForegroundColor Green
} catch {
    Write-Host "   × Docker Compose 未安装" -ForegroundColor Red
    $errors++
}

# 检查必要文件
Write-Host ""
Write-Host "3. 检查必要文件..." -ForegroundColor Yellow

$requiredFiles = @(
    "docker-compose.yml",
    "backend/Dockerfile",
    "frontend/Dockerfile",
    "backend/requirements.txt",
    "frontend/package.json",
    "env.example"
)

foreach ($file in $requiredFiles) {
    if (Test-Path $file) {
        Write-Host "   ✓ $file" -ForegroundColor Green
    } else {
        Write-Host "   × $file 缺失" -ForegroundColor Red
        $errors++
    }
}

# 检查 .env 文件
Write-Host ""
Write-Host "4. 检查环境变量配置..." -ForegroundColor Yellow
if (Test-Path ".env") {
    Write-Host "   ✓ .env 文件存在" -ForegroundColor Green
    
    # 检查必要的环境变量
    $envContent = Get-Content ".env" -Raw
    $requiredVars = @("LLM_PROVIDER")
    
    foreach ($var in $requiredVars) {
        if ($envContent -match "$var=") {
            Write-Host "   ✓ $var 已配置" -ForegroundColor Green
        } else {
            Write-Host "   ⚠ $var 未配置" -ForegroundColor Yellow
            $warnings++
        }
    }
} else {
    Write-Host "   ⚠ .env 文件不存在（将使用默认配置）" -ForegroundColor Yellow
    $warnings++
}

# 检查目录结构
Write-Host ""
Write-Host "5. 检查目录结构..." -ForegroundColor Yellow

$requiredDirs = @(
    "backend",
    "frontend",
    "backend/app"
)

foreach ($dir in $requiredDirs) {
    if (Test-Path $dir) {
        Write-Host "   ✓ $dir/" -ForegroundColor Green
    } else {
        Write-Host "   × $dir/ 缺失" -ForegroundColor Red
        $errors++
    }
}

# 检查数据目录（可选）
Write-Host ""
Write-Host "6. 检查数据目录（可选）..." -ForegroundColor Yellow

$dataDirs = @(
    "data",
    "static"
)

foreach ($dir in $dataDirs) {
    if (Test-Path $dir) {
        Write-Host "   ✓ $dir/ 存在" -ForegroundColor Green
    } else {
        Write-Host "   ⚠ $dir/ 不存在（将自动创建）" -ForegroundColor Yellow
    }
}

# 检查端口占用
Write-Host ""
Write-Host "7. 检查端口占用..." -ForegroundColor Yellow
$usedPorts = netstat -ano | Select-String ":8968"
if ($usedPorts) {
    Write-Host "   ⚠ 端口 8968 已被占用" -ForegroundColor Yellow
    Write-Host "     请修改 docker-compose.yml 中的端口映射" -ForegroundColor Yellow
    $warnings++
} else {
    Write-Host "   ✓ 端口 8968 可用" -ForegroundColor Green
}

# 检查 Docker 镜像（如果已构建）
Write-Host ""
Write-Host "8. 检查 Docker 镜像..." -ForegroundColor Yellow
$backendImage = docker images -q script-generator-backend
$frontendImage = docker images -q script-generator-frontend

if ($backendImage) {
    Write-Host "   ✓ 后端镜像已存在" -ForegroundColor Green
} else {
    Write-Host "   ⚠ 后端镜像未构建（首次运行将自动构建）" -ForegroundColor Yellow
}

if ($frontendImage) {
    Write-Host "   ✓ 前端镜像已存在" -ForegroundColor Green
} else {
    Write-Host "   ⚠ 前端镜像未构建（首次运行将自动构建）" -ForegroundColor Yellow
}

# 总结
Write-Host ""
Write-Host "================================" -ForegroundColor Cyan
Write-Host "验证结果" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""

if ($errors -eq 0 -and $warnings -eq 0) {
    Write-Host "✅ 所有检查通过！可以开始部署。" -ForegroundColor Green
    Write-Host ""
    Write-Host "下一步：" -ForegroundColor Yellow
    Write-Host "  1. 运行 .\docker-start.ps1 启动服务" -ForegroundColor White
    Write-Host "  2. 访问 http://localhost:8968" -ForegroundColor White
} elseif ($errors -eq 0) {
    Write-Host "⚠️  验证通过，但有 $warnings 个警告。" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "建议：" -ForegroundColor Yellow
    Write-Host "  1. 检查上述警告项" -ForegroundColor White
    Write-Host "  2. 如果确认无问题，可以运行 .\docker-start.ps1" -ForegroundColor White
} else {
    Write-Host "❌ 验证失败！发现 $errors 个错误，$warnings 个警告。" -ForegroundColor Red
    Write-Host ""
    Write-Host "请修复上述错误后再试。" -ForegroundColor Yellow
}

Write-Host ""
