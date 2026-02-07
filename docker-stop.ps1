# Docker 停止脚本 (PowerShell)
# 用于 Windows 系统停止 Docker 服务

Write-Host "================================" -ForegroundColor Cyan
Write-Host "剧本生成器 - Docker 停止脚本" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""

# 检查是否包含 -v 参数（删除卷）
$removeVolumes = $args -contains "-v"

if ($removeVolumes) {
    Write-Host "⚠️  警告：将删除所有数据（包括数据库和静态文件）！" -ForegroundColor Red
    $confirm = Read-Host "确定要继续吗？(yes/no)"
    if ($confirm -ne "yes") {
        Write-Host "操作已取消" -ForegroundColor Yellow
        exit 0
    }
}

Write-Host "正在停止 Docker 服务..." -ForegroundColor Yellow

if ($removeVolumes) {
    docker-compose down -v
    Write-Host "✅ 服务已停止，数据已删除" -ForegroundColor Green
} else {
    docker-compose down
    Write-Host "✅ 服务已停止，数据已保留" -ForegroundColor Green
}

Write-Host ""
Write-Host "提示：" -ForegroundColor Yellow
Write-Host "  重新启动: .\docker-start.ps1" -ForegroundColor White
Write-Host "  删除数据: .\docker-stop.ps1 -v" -ForegroundColor White
Write-Host ""
