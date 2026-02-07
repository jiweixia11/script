# 安装 FFmpeg 指南

## 当前错误

```
RuntimeWarning: Couldn't find ffmpeg or avconv - defaulting to ffmpeg, but may not work
RuntimeWarning: Couldn't find ffprobe or avprobe - defaulting to ffprobe, but may not work
ERROR: [Errno 2] No such file or directory: 'ffprobe'
```

## 问题说明

pydub 已经安装成功，但是 **FFmpeg 没有安装**。pydub 是一个 Python 包装器，实际需要 FFmpeg 来处理音频文件。

## 解决方案

### macOS 安装 FFmpeg（推荐使用 Homebrew）

#### 1. 检查是否已安装 Homebrew

```bash
brew --version
```

如果显示版本号，说明已安装。如果没有，先安装 Homebrew：

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

#### 2. 安装 FFmpeg

```bash
brew install ffmpeg
```

#### 3. 验证安装

```bash
ffmpeg -version
ffprobe -version
```

如果两个命令都显示版本信息，说明安装成功。

### 如果没有 Homebrew

#### 方式一：安装 Homebrew（推荐）

Homebrew 是 macOS 上最常用的包管理器，安装后可以方便地安装各种软件。

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

然后按照提示操作。安装完成后运行：

```bash
brew install ffmpeg
```

#### 方式二：从 FFmpeg 官网下载

1. 访问 https://ffmpeg.org/download.html
2. 选择 macOS 版本
3. 下载并安装
4. 将 FFmpeg 添加到 PATH 环境变量

## 安装完成后的步骤

1. **验证安装：**
   ```bash
   ffmpeg -version
   ffprobe -version
   ```

2. **重启后端服务：**
   - 在运行后端服务的终端窗口按 `Ctrl+C` 停止服务
   - 重新启动：
   ```bash
   cd "/Users/wenxuanji/Downloads/codeproject-main 2 11.00.23/backend"
   conda activate script_generator
   source venv_new/bin/activate
   python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

3. **测试音频合并功能：**
   - 在前端选择一个有多个台词音频的场景
   - 点击"拼接整段音频"按钮
   - 应该可以正常工作了

## ✅ 完整的依赖安装清单

- [x] pydub 已安装
- [ ] FFmpeg 需要安装 ← 当前步骤
- [ ] 后端服务重启
- [ ] 测试音频合并功能

## 常见问题

### Q: 安装 FFmpeg 需要多长时间？
A: 使用 Homebrew 安装通常需要 5-15 分钟，取决于网络速度和需要下载的依赖。

### Q: 安装 FFmpeg 会占用多少空间？
A: 大约 100-200MB。

### Q: 如果 Homebrew 安装失败怎么办？
A: 可以尝试：
1. 更新 Homebrew: `brew update`
2. 清理缓存: `brew cleanup`
3. 或者从 FFmpeg 官网直接下载二进制文件
