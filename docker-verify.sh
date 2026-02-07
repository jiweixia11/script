#!/bin/bash
# Docker 部署验证脚本 (Bash)
# 用于验证 Docker 部署的配置是否正确

set -e

echo "================================"
echo "Docker 部署配置验证"
echo "================================"
echo ""

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

errors=0
warnings=0

# 检查 Docker
echo -e "${YELLOW}1. 检查 Docker...${NC}"
if command -v docker &> /dev/null; then
    docker_version=$(docker --version)
    echo -e "   ${GREEN}✓ Docker: $docker_version${NC}"
else
    echo -e "   ${RED}× Docker 未安装或未运行${NC}"
    ((errors++))
fi

# 检查 Docker Compose
echo ""
echo -e "${YELLOW}2. 检查 Docker Compose...${NC}"
if command -v docker-compose &> /dev/null; then
    compose_version=$(docker-compose --version)
    echo -e "   ${GREEN}✓ Docker Compose: $compose_version${NC}"
else
    echo -e "   ${RED}× Docker Compose 未安装${NC}"
    ((errors++))
fi

# 检查必要文件
echo ""
echo -e "${YELLOW}3. 检查必要文件...${NC}"

required_files=(
    "docker-compose.yml"
    "backend/Dockerfile"
    "frontend/Dockerfile"
    "backend/requirements.txt"
    "frontend/package.json"
    "env.example"
)

for file in "${required_files[@]}"; do
    if [ -f "$file" ]; then
        echo -e "   ${GREEN}✓ $file${NC}"
    else
        echo -e "   ${RED}× $file 缺失${NC}"
        ((errors++))
    fi
done

# 检查 .env 文件
echo ""
echo -e "${YELLOW}4. 检查环境变量配置...${NC}"
if [ -f ".env" ]; then
    echo -e "   ${GREEN}✓ .env 文件存在${NC}"
    
    # 检查必要的环境变量
    required_vars=("LLM_PROVIDER")
    
    for var in "${required_vars[@]}"; do
        if grep -q "^${var}=" .env; then
            echo -e "   ${GREEN}✓ $var 已配置${NC}"
        else
            echo -e "   ${YELLOW}⚠ $var 未配置${NC}"
            ((warnings++))
        fi
    done
else
    echo -e "   ${YELLOW}⚠ .env 文件不存在（将使用默认配置）${NC}"
    ((warnings++))
fi

# 检查目录结构
echo ""
echo -e "${YELLOW}5. 检查目录结构...${NC}"

required_dirs=(
    "backend"
    "frontend"
    "backend/app"
)

for dir in "${required_dirs[@]}"; do
    if [ -d "$dir" ]; then
        echo -e "   ${GREEN}✓ $dir/${NC}"
    else
        echo -e "   ${RED}× $dir/ 缺失${NC}"
        ((errors++))
    fi
done

# 检查数据目录（可选）
echo ""
echo -e "${YELLOW}6. 检查数据目录（可选）...${NC}"

data_dirs=(
    "data"
    "static"
)

for dir in "${data_dirs[@]}"; do
    if [ -d "$dir" ]; then
        echo -e "   ${GREEN}✓ $dir/ 存在${NC}"
    else
        echo -e "   ${YELLOW}⚠ $dir/ 不存在（将自动创建）${NC}"
    fi
done

# 检查端口占用
echo ""
echo -e "${YELLOW}7. 检查端口占用...${NC}"
if command -v lsof &> /dev/null; then
    if lsof -Pi :8968 -sTCP:LISTEN -t >/dev/null 2>&1; then
        echo -e "   ${YELLOW}⚠ 端口 8968 已被占用${NC}"
        echo -e "     请修改 docker-compose.yml 中的端口映射"
        ((warnings++))
    else
        echo -e "   ${GREEN}✓ 端口 8968 可用${NC}"
    fi
else
    echo -e "   ${YELLOW}⚠ 无法检查端口（lsof 未安装）${NC}"
fi

# 检查 Docker 镜像（如果已构建）
echo ""
echo -e "${YELLOW}8. 检查 Docker 镜像...${NC}"
if docker images | grep -q "script-generator-backend"; then
    echo -e "   ${GREEN}✓ 后端镜像已存在${NC}"
else
    echo -e "   ${YELLOW}⚠ 后端镜像未构建（首次运行将自动构建）${NC}"
fi

if docker images | grep -q "script-generator-frontend"; then
    echo -e "   ${GREEN}✓ 前端镜像已存在${NC}"
else
    echo -e "   ${YELLOW}⚠ 前端镜像未构建（首次运行将自动构建）${NC}"
fi

# 总结
echo ""
echo "================================"
echo "验证结果"
echo "================================"
echo ""

if [ $errors -eq 0 ] && [ $warnings -eq 0 ]; then
    echo -e "${GREEN}✅ 所有检查通过！可以开始部署。${NC}"
    echo ""
    echo -e "${YELLOW}下一步：${NC}"
    echo "  1. 运行 ./docker-start.sh 启动服务"
    echo "  2. 访问 http://localhost:8968"
elif [ $errors -eq 0 ]; then
    echo -e "${YELLOW}⚠️  验证通过，但有 $warnings 个警告。${NC}"
    echo ""
    echo -e "${YELLOW}建议：${NC}"
    echo "  1. 检查上述警告项"
    echo "  2. 如果确认无问题，可以运行 ./docker-start.sh"
else
    echo -e "${RED}❌ 验证失败！发现 $errors 个错误，$warnings 个警告。${NC}"
    echo ""
    echo -e "${YELLOW}请修复上述错误后再试。${NC}"
fi

echo ""
