#!/bin/bash
# Docker 停止脚本 (Bash)
# 用于 Linux/Mac 系统停止 Docker 服务

set -e

echo "================================"
echo "剧本生成器 - Docker 停止脚本"
echo "================================"
echo ""

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# 检查是否包含 -v 参数（删除卷）
remove_volumes=false
if [[ "$*" == *"-v"* ]]; then
    remove_volumes=true
fi

if [ "$remove_volumes" = true ]; then
    echo -e "${RED}⚠️  警告：将删除所有数据（包括数据库和静态文件）！${NC}"
    read -p "确定要继续吗？(yes/no) " -r
    echo
    if [[ ! $REPLY == "yes" ]]; then
        echo -e "${YELLOW}操作已取消${NC}"
        exit 0
    fi
fi

echo -e "${YELLOW}正在停止 Docker 服务...${NC}"

if [ "$remove_volumes" = true ]; then
    docker-compose down -v
    echo -e "${GREEN}✅ 服务已停止，数据已删除${NC}"
else
    docker-compose down
    echo -e "${GREEN}✅ 服务已停止，数据已保留${NC}"
fi

echo ""
echo -e "${YELLOW}提示：${NC}"
echo "  重新启动: ./docker-start.sh"
echo "  删除数据: ./docker-stop.sh -v"
echo ""
