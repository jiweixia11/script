#!/bin/bash

# FFmpeg 安装脚本
# 支持从Homebrew安装或从源码编译

set -e  # 遇到错误立即退出

echo "=========================================="
echo "FFmpeg 安装脚本"
echo "=========================================="
echo ""

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 检查是否已安装FFmpeg
check_ffmpeg() {
    if command -v ffmpeg &> /dev/null; then
        echo -e "${GREEN}✓ FFmpeg 已安装:${NC}"
        ffmpeg -version | head -1
        return 0
    else
        return 1
    fi
}

# 方法1：使用Homebrew安装
install_via_homebrew() {
    echo -e "${YELLOW}方法1: 使用 Homebrew 安装 FFmpeg${NC}"
    echo ""
    
    # 检查Homebrew
    if ! command -v brew &> /dev/null; then
        echo -e "${RED}✗ Homebrew 未安装${NC}"
        echo "请先安装 Homebrew:"
        echo '/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
        return 1
    fi
    
    echo -e "${GREEN}✓ Homebrew 已安装${NC}"
    echo "开始安装 FFmpeg..."
    
    brew install ffmpeg
    
    if check_ffmpeg; then
        echo -e "${GREEN}✓ FFmpeg 安装成功！${NC}"
        return 0
    else
        echo -e "${RED}✗ FFmpeg 安装失败${NC}"
        return 1
    fi
}

# 方法2：从源码编译安装
install_from_source() {
    echo -e "${YELLOW}方法2: 从源码编译安装 FFmpeg${NC}"
    echo ""
    
    FFMPEG_DIR="$HOME/ffmpeg"
    BUILD_DIR="$HOME/ffmpeg_build"
    
    # 检查Xcode Command Line Tools
    if ! xcode-select -p &> /dev/null; then
        echo -e "${RED}✗ Xcode Command Line Tools 未安装${NC}"
        echo "正在安装 Xcode Command Line Tools..."
        xcode-select --install
        echo "请等待安装完成后重新运行此脚本"
        return 1
    fi
    echo -e "${GREEN}✓ Xcode Command Line Tools 已安装${NC}"
    
    # 安装依赖
    if command -v brew &> /dev/null; then
        echo "安装编译依赖..."
        brew install nasm yasm pkg-config || true
    else
        echo -e "${YELLOW}⚠ 建议安装 Homebrew 以自动处理依赖${NC}"
    fi
    
    # 克隆或更新源码
    if [ -d "$FFMPEG_DIR" ]; then
        echo "FFmpeg 源码目录已存在，更新源码..."
        cd "$FFMPEG_DIR"
        git pull || true
    else
        echo "克隆 FFmpeg 源码..."
        cd "$HOME"
        git clone https://git.ffmpeg.org/ffmpeg.git ffmpeg
        cd "$FFMPEG_DIR"
    fi
    
    # 配置
    echo "配置 FFmpeg..."
    ./configure --prefix="$BUILD_DIR" \
        --enable-shared \
        --enable-pthreads \
        --enable-gpl \
        --enable-version3 \
        --enable-libmp3lame || {
        echo -e "${RED}✗ 配置失败，尝试最小配置...${NC}"
        ./configure --prefix="$BUILD_DIR" --enable-shared --enable-pthreads || {
            echo -e "${RED}✗ 配置失败${NC}"
            return 1
        }
    }
    
    # 编译
    echo "开始编译 FFmpeg（这可能需要30分钟到2小时）..."
    CPU_CORES=$(sysctl -n hw.ncpu)
    make -j"$CPU_CORES" || {
        echo -e "${RED}✗ 编译失败${NC}"
        return 1
    }
    
    # 安装
    echo "安装 FFmpeg..."
    make install || {
        echo -e "${RED}✗ 安装失败${NC}"
        return 1
    }
    
    # 添加到PATH
    FFMPEG_BIN="$BUILD_DIR/bin"
    if [[ ":$PATH:" != *":$FFMPEG_BIN:"* ]]; then
        echo "添加到 PATH..."
        echo "export PATH=\"$FFMPEG_BIN:\$PATH\"" >> ~/.zshrc
        export PATH="$FFMPEG_BIN:$PATH"
        echo -e "${GREEN}✓ 已将 FFmpeg 添加到 PATH${NC}"
        echo "请运行: source ~/.zshrc"
    fi
    
    if check_ffmpeg; then
        echo -e "${GREEN}✓ FFmpeg 安装成功！${NC}"
        echo "安装路径: $BUILD_DIR"
        return 0
    else
        echo -e "${YELLOW}⚠ FFmpeg 已编译但可能不在 PATH 中${NC}"
        echo "尝试运行: $FFMPEG_BIN/ffmpeg -version"
        return 0
    fi
}

# 主函数
main() {
    # 检查是否已安装
    if check_ffmpeg; then
        echo ""
        read -p "FFmpeg 已安装，是否重新安装？(y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            echo "退出安装"
            exit 0
        fi
    fi
    
    echo ""
    echo "请选择安装方法:"
    echo "1) Homebrew 安装（推荐，快速）"
    echo "2) 从源码编译安装（需要30分钟-2小时）"
    echo "3) 退出"
    echo ""
    read -p "请输入选项 (1-3): " choice
    
    case $choice in
        1)
            install_via_homebrew
            ;;
        2)
            install_from_source
            ;;
        3)
            echo "退出安装"
            exit 0
            ;;
        *)
            echo -e "${RED}无效选项${NC}"
            exit 1
            ;;
    esac
    
    echo ""
    echo "=========================================="
    echo "安装完成！"
    echo "=========================================="
    echo ""
    echo "验证安装:"
    ffmpeg -version | head -1 || echo "请检查 PATH 设置"
}

# 运行主函数
main
