# 快速安装FFmpeg

## 方法一：使用Homebrew（最快，推荐）

```bash
# 1. 安装Homebrew（如果还没有）
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# 2. 安装FFmpeg
brew install ffmpeg

# 3. 验证安装
ffmpeg -version
```

**预计时间**：10-20分钟

---

## 方法二：从您已克隆的源码编译安装

如果您已经执行了 `git clone https://git.ffmpeg.org/ffmpeg.git ffmpeg`，按照以下步骤：

```bash
# 1. 进入FFmpeg源码目录（根据您克隆的位置调整路径）
cd ~/ffmpeg  # 或者您克隆到的其他路径

# 2. 安装编译依赖（如果有Homebrew）
brew install nasm yasm pkg-config

# 3. 配置编译选项
./configure --prefix=/usr/local --enable-shared --enable-pthreads

# 4. 编译（使用所有CPU核心）
make -j$(sysctl -n hw.ncpu)

# 5. 安装（需要sudo权限）
sudo make install

# 6. 验证安装
ffmpeg -version
```

**预计时间**：30分钟 - 2小时（取决于机器性能）

---

## 方法三：安装到用户目录（不需要sudo）

```bash
# 1. 进入FFmpeg源码目录
cd ~/ffmpeg

# 2. 配置（安装到用户目录）
./configure --prefix=$HOME/ffmpeg_build --enable-shared --enable-pthreads

# 3. 编译
make -j$(sysctl -n hw.ncpu)

# 4. 安装（不需要sudo）
make install

# 5. 添加到PATH
echo 'export PATH=$HOME/ffmpeg_build/bin:$PATH' >> ~/.zshrc
echo 'export DYLD_LIBRARY_PATH=$HOME/ffmpeg_build/lib:$DYLD_LIBRARY_PATH' >> ~/.zshrc

# 6. 重新加载配置
source ~/.zshrc

# 7. 验证安装
ffmpeg -version
```

---

## 如果遇到问题

### 找不到configure脚本
```bash
cd ~/ffmpeg
ls -la configure  # 检查文件是否存在
./configure --help  # 查看配置选项
```

### 编译错误
- 确保安装了Xcode Command Line Tools: `xcode-select --install`
- 安装必要的依赖: `brew install nasm yasm`

### FFmpeg命令找不到
```bash
# 检查PATH
echo $PATH

# 如果安装在/usr/local，确保它在PATH中
export PATH=/usr/local/bin:$PATH

# 永久添加到~/.zshrc
echo 'export PATH=/usr/local/bin:$PATH' >> ~/.zshrc
source ~/.zshrc
```

---

## 验证安装成功

```bash
# 检查版本
ffmpeg -version

# 检查位置
which ffmpeg

# 测试功能
ffmpeg -f lavfi -i testsrc=duration=1:size=320x240:rate=1 test.mp4
```

---

## 推荐

**对于大多数用户，强烈推荐使用方法一（Homebrew）**，因为：
- ✅ 最快（10-20分钟）
- ✅ 自动处理所有依赖
- ✅ 易于更新和维护
- ✅ 兼容性好

**只有在需要自定义配置时才从源码编译**。
