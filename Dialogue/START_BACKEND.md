# 启动后端服务指南

## 🚀 快速启动（推荐）

在终端中运行以下命令：

```bash
cd backend
./restart_backend.sh
```

或者使用原有的启动脚本：

```bash
cd backend
./start_backend.sh
```

## 📝 手动启动步骤

如果你想手动启动，按以下步骤操作：

1. **打开终端**

2. **进入后端目录:**
   ```bash
   cd "/Users/wenxuanji/Downloads/codeproject-main 2 11.00.23/backend"
   ```

3. **激活 conda 环境:**
   ```bash
   conda activate script_generator
   ```

4. **激活虚拟环境:**
   ```bash
   source venv_new/bin/activate
   ```

5. **启动后端服务:**
   ```bash
   python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

## ✅ 启动成功的标志

当你看到类似以下输出时，说明服务已成功启动：

```
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
INFO:     Started reloader process [xxxxx] using WatchFiles
INFO:     Started server process [xxxxx]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

## 🔍 验证服务

在另一个终端窗口或浏览器中：

```bash
# 健康检查
curl http://localhost:8000/api/health

# 或者访问 API 文档
open http://localhost:8000/docs
```

## 🛑 停止服务

在运行服务的终端窗口中按 `Ctrl+C` 停止服务。

## ⚠️ 注意事项

1. **服务会运行在前台** - 终端窗口会显示日志输出
2. **不要关闭终端** - 关闭终端会停止服务
3. **查看错误信息** - 如果启动失败，错误信息会显示在终端中
4. **日志输出** - 所有的请求和错误日志都会显示在终端中
