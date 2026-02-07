# 音频合并功能修复指南

## 🔧 已完成的修复

1. ✅ 移除了不正确的 byte concatenation fallback
   - 直接拼接 MP3 字节流会破坏文件格式，导致无法播放

2. ✅ 统一使用 `AudioSegment.from_file()` 方法
   - 替换了 `AudioSegment.from_mp3()`，更通用且可靠

3. ✅ 添加了 pydub 到 requirements.txt
   - 音频合并功能必需的依赖

4. ✅ 改进了 FFmpeg concat 的文件路径处理
   - 添加了 UTF-8 编码和路径转义

## 📋 常见错误和解决方案

### 错误 1: pydub 未安装

**错误信息示例:**
```
ModuleNotFoundError: No module named 'pydub'
```

**解决方案:**
```bash
cd backend
# 激活您的虚拟环境
conda activate script_generator
source venv_new/bin/activate

# 安装 pydub
pip install pydub
```

### 错误 2: FFmpeg 未安装（pydub 需要 FFmpeg）

**错误信息示例:**
```
FileNotFoundError: [Errno 2] No such file or directory: 'ffmpeg'
```

**解决方案:**

macOS:
```bash
brew install ffmpeg
```

Linux (Ubuntu/Debian):
```bash
sudo apt-get update
sudo apt-get install ffmpeg
```

Linux (CentOS/RHEL):
```bash
sudo yum install ffmpeg
```

Windows:
- 从 https://ffmpeg.org/download.html 下载
- 解压并添加到 PATH 环境变量

### 错误 3: 音频文件不存在

**错误信息示例:**
```
HTTPException: 音频文件不存在: /static/audio/xxx.mp3
```

**解决方案:**
- 检查音频文件是否真的存在
- 检查文件路径是否正确
- 确保文件有读取权限

### 错误 4: 输出文件创建失败

**错误信息示例:**
```
HTTPException: 音频合并失败: 输出文件未创建
```

**解决方案:**
- 检查 `app/static/audio` 目录是否存在
- 检查目录是否有写入权限
- 检查磁盘空间是否充足

## 🔍 如何查看详细错误信息

### 方法 1: 查看后端服务日志（推荐）

后端服务日志会直接输出到运行服务的终端窗口。查看运行 `uvicorn` 的终端，错误信息会显示在那里。

### 方法 2: 使用 API 文档测试

1. 访问 http://localhost:8000/docs
2. 找到 `/api/audio/merge` 接口
3. 点击 "Try it out"
4. 输入测试数据
5. 查看返回的错误信息

### 方法 3: 使用诊断脚本

```bash
cd backend
python3 test_merge_error.py
```

这个脚本会：
- 检查所有依赖
- 执行合并测试
- 显示详细的错误信息
- 提供解决方案建议

## ✅ 测试步骤

1. **安装依赖:**
   ```bash
   cd backend
   conda activate script_generator
   source venv_new/bin/activate
   pip install pydub
   ```

2. **安装 FFmpeg (如果还没有):**
   ```bash
   brew install ffmpeg  # macOS
   ```

3. **重启后端服务:**
   ```bash
   # 停止当前服务 (Ctrl+C)
   # 重新启动
   python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

4. **测试合并功能:**
   - 在前端选择一个有多个台词音频的场景
   - 点击"拼接整段音频"按钮
   - 检查是否成功

## 📝 如果仍然失败

如果按照上述步骤操作后仍然失败，请：

1. **复制完整的错误信息**
   - 从后端服务运行的终端窗口复制错误信息
   - 包括错误类型、错误消息和堆栈跟踪

2. **运行诊断脚本:**
   ```bash
   cd backend
   python3 test_merge_error.py
   ```
   复制完整的输出

3. **检查环境:**
   ```bash
   # Python 版本
   python --version
   
   # 检查 pydub
   python -c "import pydub; print('pydub OK')"
   
   # 检查 FFmpeg
   ffmpeg -version
   ```

4. **提供以下信息:**
   - Python 版本
   - pydub 是否安装
   - FFmpeg 是否安装
   - 完整的错误信息
   - 诊断脚本的输出

## 🎯 快速检查清单

- [ ] pydub 已安装 (`pip install pydub`)
- [ ] FFmpeg 已安装 (`ffmpeg -version`)
- [ ] 后端服务正在运行
- [ ] 有至少 2 个音频文件可以测试
- [ ] `app/static/audio` 目录存在且有写入权限
