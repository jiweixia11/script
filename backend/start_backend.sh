#!/bin/bash
# 后端启动脚本

cd "$(dirname "$0")"

echo "🚀 启动后端服务..."
echo ""

# 激活 conda 环境
eval "$(conda shell.bash hook)"
conda activate script_generator

# 激活虚拟环境
source venv_new/bin/activate

# 启动服务
echo "✅ Python 版本: $(python --version)"
echo "✅ 后端服务启动在: http://localhost:8000"
echo "✅ API 文档: http://localhost:8000/docs"
echo ""
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
