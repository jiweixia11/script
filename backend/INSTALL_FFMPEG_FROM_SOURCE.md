# 从源码安装FFmpeg指南

## 方法一：使用Homebrew安装（推荐，最简单）

如果您只是想快速安装FFmpeg，推荐使用Homebrew：

```bash
# 安装Homebrew（如果还没有）
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# 安装FFmpeg
brew install ffmpeg

# 验证安装
ffmpeg -version
```

**优点**：
- 安装快速（10-20分钟）
- 自动处理依赖
- 易于更新和维护

## 方法二：从源码编译安装（适合自定义配置）

### 前置要求

1. **安装Xcode Command Line Tools**：
```bash
xcode-select --install
```

2. **安装依赖库（推荐）**：
```bash
brew install nasm yasm
brew install pkg-config
```

3. **可选依赖（用于更多编码支持）**：
```bash
brew install x264 x265 libvpx libfdk-aac
```

### 编译和安装步骤

#### 步骤1：克隆FFmpeg源码（如果还没有）

```bash
# 进入您的工作目录
cd ~
git clone https://git.ffmpeg.org/ffmpeg.git ffmpeg
cd ffmpeg
```

#### 步骤2：配置编译选项

```bash
# 基本配置（快速编译，支持常见格式）
./configure --prefix=/usr/local --enable-gpl --enable-version3 \
  --enable-libmp3lame --enable-libx264 --enable-libx265 \
  --enable-libvpx --enable-libfdk-aac --enable-libvorbis \
  --enable-shared --enable-pthreads

# 或者最小配置（更快，功能较少）
./configure --prefix=/usr/local --enable-shared --enable-pthreads
```

#### 步骤3：编译

```bash
# 使用所有CPU核心加速编译
make -j$(sysctl -n hw.ncpu)
```

**注意**：编译可能需要30分钟到2小时，取决于您的机器性能。

#### 步骤4：安装

```bash
# 需要管理员权限
sudo make install

# 更新动态库链接
sudo ldconfig
```

#### 步骤5：验证安装

```bash
ffmpeg -version
which ffmpeg
```

### 如果安装到自定义路径

如果想安装到用户目录（不需要sudo）：

```bash
# 配置时指定路径
./configure --prefix=$HOME/ffmpeg_build

# 编译
make -j$(sysctl -n hw.ncpu)

# 安装到用户目录
make install

# 添加到PATH
echo 'export PATH=$HOME/ffmpeg_build/bin:$PATH' >> ~/.zshrc
echo 'export LD_LIBRARY_PATH=$HOME/ffmpeg_build/lib:$LD_LIBRARY_PATH' >> ~/.zshrc

# 重新加载配置
source ~/.zshrc
```

### 故障排除

1. **找不到configure脚本**：
```bash
# 确保在FFmpeg源码目录
cd ~/ffmpeg

# 运行autogen脚本（如果需要）
./autogen.sh
```

2. **编译错误**：
   - 确保安装了所有依赖
   - 检查Xcode Command Line Tools是否正确安装
   - 查看错误信息，可能需要安装特定库

3. **运行时找不到库**：
```bash
# macOS使用DYLD_LIBRARY_PATH而不是LD_LIBRARY_PATH
export DYLD_LIBRARY_PATH=/usr/local/lib:$DYLD_LIBRARY_PATH
```

4. **权限问题**：
   - 使用`sudo make install`安装到系统目录
   - 或安装到用户目录（不需要sudo）

## 验证安装

安装完成后，运行以下命令验证：

```bash
# 检查版本
ffmpeg -version

# 检查支持的编码器
ffmpeg -encoders | grep mp3

# 测试基本功能
ffmpeg -f lavfi -i testsrc=duration=1:size=320x240:rate=1 test.mp4
```

## 卸载

### 如果使用Homebrew安装：
```bash
brew uninstall ffmpeg
```

### 如果从源码安装：
```bash
# 进入FFmpeg源码目录
cd ~/ffmpeg

# 卸载
sudo make uninstall

# 手动删除（如果make uninstall不可用）
sudo rm -rf /usr/local/bin/ffmpeg /usr/local/bin/ffprobe /usr/local/bin/ffplay
sudo rm -rf /usr/local/lib/libav* /usr/local/include/libav*
```

## 推荐方案

**对于大多数用户，推荐使用Homebrew安装**：
- 更快速
- 自动处理依赖
- 易于更新

**只有在需要自定义配置或特定功能时才从源码编译**。
