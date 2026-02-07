#!/bin/bash
# 重启后端服务脚本

cd "$(dirname "$0")"

echo "🛑 停止现有的后端服务..."

# 停止占用端口 8000 的进程
if lsof -ti:8000 > /dev/null 2>&1; then
    kill $(lsof -ti:8000) 2>/dev/null
    sleep 2
    echo "✅ 已停止现有服务"
else
    echo "ℹ️  没有运行中的服务"
fi

echo ""
echo "🚀 启动后端服务..."
echo ""

# 激活 conda 环境
eval "$(conda shell.bash hook)"
conda activate script_generator

# 激活虚拟环境
source venv_new/bin/activate

# 显示环境信息
echo "✅ Python 版本: $(python --version)"
echo "✅ 工作目录: $(pwd)"
echo "✅ 后端服务将启动在: http://localhost:8000"
echo "✅ API 文档: http://localhost:8000/docs"
echo ""
echo "⚠️  服务将运行在前台，按 Ctrl+C 停止服务"
echo ""

# 启动服务
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
