#!/bin/bash
# Docker 启动脚本 (Bash)
# 用于 Linux/Mac 系统快速启动 Docker 服务

set -e

echo "================================"
echo "剧本生成器 - Docker 启动脚本"
echo "================================"
echo ""

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# 检查 Docker 是否运行
echo -e "${YELLOW}检查 Docker 状态...${NC}"
if ! docker info > /dev/null 2>&1; then
    echo -e "${RED}❌ Docker 未运行！请先启动 Docker。${NC}"
    exit 1
fi
echo -e "${GREEN}✅ Docker 正在运行${NC}"
echo ""

# 检查 .env 文件
echo -e "${YELLOW}检查环境变量配置...${NC}"
if [ ! -f ".env" ]; then
    echo -e "${YELLOW}⚠️  未找到 .env 文件${NC}"
    echo -e "${YELLOW}正在从 env.example 复制...${NC}"
    cp env.example .env
    echo -e "${GREEN}✅ 已创建 .env 文件${NC}"
    echo -e "${YELLOW}⚠️  请编辑 .env 文件，填写你的 API 密钥！${NC}"
    echo ""
    
    read -p "是否继续启动？(y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo -e "${YELLOW}启动已取消${NC}"
        exit 0
    fi
else
    echo -e "${GREEN}✅ .env 文件存在${NC}"
fi
echo ""

# 创建必要的目录
echo -e "${YELLOW}创建必要的目录...${NC}"
directories=(
    "data"
    "static"
    "static/audio"
    "static/images"
    "static/images/scenes"
    "static/images/characters"
    "static/video"
    "static/video/scenes"
)

for dir in "${directories[@]}"; do
    if [ ! -d "$dir" ]; then
        mkdir -p "$dir"
        echo "  创建目录: $dir"
    fi
done
echo -e "${GREEN}✅ 目录检查完成${NC}"
echo ""

# 检查是否需要重新构建
rebuild=false
if [[ "$*" == *"--build"* ]]; then
    rebuild=true
fi

if [ "$rebuild" = true ]; then
    echo -e "${YELLOW}正在重新构建 Docker 镜像...${NC}"
    docker-compose build
    echo -e "${GREEN}✅ 构建完成${NC}"
    echo ""
fi

# 启动服务
echo -e "${YELLOW}启动 Docker 服务...${NC}"
if [ "$rebuild" = true ]; then
    docker-compose up -d --build
else
    docker-compose up -d
fi

echo -e "${GREEN}✅ 服务启动成功！${NC}"
echo ""

# 等待服务就绪
echo -e "${YELLOW}等待服务就绪...${NC}"
sleep 5

# 检查服务状态
echo ""
echo -e "${CYAN}服务状态：${NC}"
docker-compose ps

echo ""
echo "================================"
echo -e "${GREEN}🎉 启动完成！${NC}"
echo "================================"
echo ""
echo -e "${YELLOW}访问地址：${NC}"
echo "  前端界面: http://localhost:8968"
echo "  API 文档: http://localhost:8968/docs"
echo "  健康检查: http://localhost:8968/api/health"
echo ""
echo -e "${YELLOW}常用命令：${NC}"
echo "  查看日志: docker-compose logs -f"
echo "  停止服务: docker-compose down"
echo "  重启服务: docker-compose restart"
echo ""

# 询问是否查看日志
read -p "是否查看服务日志？(y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo ""
    echo -e "${YELLOW}按 Ctrl+C 退出日志查看${NC}"
    sleep 2
    docker-compose logs -f
fi
