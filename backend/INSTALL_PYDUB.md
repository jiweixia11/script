# 安装 pydub 依赖

## 错误信息

```
ERROR:app.routers.audio:Pydub merge failed (<3.13): No module named 'pydub'
```

## 解决方案

错误很明显：**pydub 模块没有安装**。需要在后端服务的虚拟环境中安装 pydub。

## 📋 安装步骤

### 1. 打开终端

### 2. 进入后端目录并激活环境

```bash
cd "/Users/wenxuanji/Downloads/codeproject-main 2 11.00.23/backend"

# 激活 conda 环境
conda activate script_generator

# 激活虚拟环境
source venv_new/bin/activate
```

### 3. 安装 pydub

```bash
pip install pydub
```

### 4. 验证安装

```bash
python -c "import pydub; print('pydub 安装成功')"
```

如果输出 `pydub 安装成功`，说明安装成功。

### 5. 重启后端服务

安装完成后，需要重启后端服务才能生效。

如果后端服务正在运行：
1. 在运行服务的终端窗口按 `Ctrl+C` 停止服务
2. 然后重新启动：

```bash
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## ⚠️ 重要提示

1. **必须在正确的环境中安装** - 确保激活了 `conda activate script_generator` 和 `source venv_new/bin/activate`
2. **pydub 需要 FFmpeg** - pydub 本身只是一个 Python 包装器，实际需要 FFmpeg 来处理音频

## 🔍 检查是否还需要 FFmpeg

安装 pydub 后，如果音频合并仍然失败，可能需要安装 FFmpeg：

**macOS:**
```bash
brew install ffmpeg
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get install ffmpeg
```

**验证 FFmpeg 安装:**
```bash
ffmpeg -version
```

## ✅ 完成后的验证

1. pydub 已安装 ✓
2. FFmpeg 已安装（如果系统没有的话）✓
3. 后端服务已重启 ✓
4. 测试音频合并功能 ✓
