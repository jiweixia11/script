# 🚀 Windows 本地启动指南

## 📋 前置要求

### 1. Python 环境
- **Python 版本**: 3.10 或更高
- **检查命令**: 
  ```powershell
  python --version
  ```

### 2. Node.js 环境
- **Node.js 版本**: 18.0 或更高
- **检查命令**:
  ```powershell
  node --version
  npm --version
  ```

---

## 🎯 快速启动

### 方式一：使用启动脚本（推荐）

#### 1. 启动后端服务
打开 PowerShell 或 CMD：
```powershell
cd backend
.\start_backend.ps1
```

如果遇到"无法加载脚本"的错误，先执行：
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

#### 2. 启动前端服务
打开新的 PowerShell 或 CMD 窗口：
```powershell
cd frontend
npm run dev
```

---

### 方式二：手动启动

#### 1. 启动后端服务

```powershell
# 进入后端目录
cd backend

# 安装依赖（首次运行或依赖更新时）
python -m pip install -r requirements.txt

# 启动服务
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

#### 2. 启动前端服务

```powershell
# 进入前端目录
cd frontend

# 安装依赖（首次运行）
npm install

# 启动服务
npm run dev
```

---

## 🔍 验证服务状态

### 检查后端服务
打开浏览器访问：
- **健康检查**: http://localhost:8000/health
- **API 文档**: http://localhost:8000/docs

或使用 PowerShell：
```powershell
Invoke-WebRequest -Uri http://localhost:8000/health
```

### 检查前端服务
打开浏览器访问：
- **前端应用**: http://localhost:3000

---

## 🌐 访问地址

- **前端应用**: http://localhost:3000
- **后端 API**: http://localhost:8000
- **API 文档 (Swagger)**: http://localhost:8000/docs
- **健康检查**: http://localhost:8000/health

---

## 🛑 停止服务

### 方式一：使用键盘
在运行服务的命令行窗口中按 `Ctrl+C`

### 方式二：使用任务管理器
1. 打开任务管理器 (Ctrl+Shift+Esc)
2. 找到 `python.exe` 和 `node.exe` 进程
3. 右键选择"结束任务"

### 方式三：使用命令行
```powershell
# 停止占用 8000 端口的进程（后端）
$process = Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess
if ($process) { Stop-Process -Id $process -Force }

# 停止占用 3000 端口的进程（前端）
$process = Get-NetTCPConnection -LocalPort 3000 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess
if ($process) { Stop-Process -Id $process -Force }
```

---

## ⚙️ 环境配置

### 1. 配置后端环境变量

复制 `env.example` 为 `.env`：
```powershell
cd backend
Copy-Item env.example .env
```

编辑 `.env` 文件，配置你的 API Keys：
```env
# LLM Provider 配置
LLM_PROVIDER=openrouter

# OpenRouter 配置（推荐）
OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_MODEL=anthropic/claude-3.5-sonnet
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1

# 或者使用其他提供商
# OPENAI_API_KEY=your_openai_api_key
# VOLCENGINE_API_KEY=your_volcengine_api_key
# QWEN_API_KEY=your_qwen_api_key
# ZHIPU_API_KEY=your_zhipu_api_key
```

### 2. 获取 API Key

#### OpenRouter（推荐）
1. 访问 https://openrouter.ai
2. 注册账号并登录
3. 在 Keys 页面创建新的 API Key
4. 支持多种模型：Claude、GPT、Gemini、Llama 等

#### 其他提供商
- **OpenAI**: https://platform.openai.com/api-keys
- **火山引擎**: https://console.volcengine.com/ark
- **通义千问**: https://dashscope.console.aliyun.com
- **智谱 AI**: https://open.bigmodel.cn

---

## 🔧 常见问题

### 问题 1: "无法加载脚本"错误
**错误信息**:
```
无法加载文件 start_backend.ps1，因为在此系统上禁止运行脚本
```

**解决方法**:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

---

### 问题 2: 端口被占用
**错误信息**:
```
Error: [Errno 10048] Only one usage of each socket address
```

**解决方法**:
```powershell
# 查看占用端口的进程
netstat -ano | findstr :8000
netstat -ano | findstr :3000

# 停止进程（替换 PID 为实际的进程ID）
taskkill /PID <PID> /F
```

---

### 问题 3: Python 模块未找到
**错误信息**:
```
ModuleNotFoundError: No module named 'xxx'
```

**解决方法**:
```powershell
cd backend
python -m pip install -r requirements.txt
```

---

### 问题 4: Node.js 依赖安装失败
**错误信息**:
```
npm ERR! code ELIFECYCLE
```

**解决方法**:
```powershell
cd frontend
# 清除缓存和 node_modules
Remove-Item -Recurse -Force node_modules
Remove-Item package-lock.json
# 重新安装
npm install
```

---

### 问题 5: 前后端连接失败
**症状**: 前端无法调用后端 API

**解决方法**:
1. 确认后端服务正在运行（访问 http://localhost:8000/health）
2. 检查防火墙是否阻止了端口访问
3. 检查前端的 `vite.config.ts` 代理配置

---

## 📝 开发建议

### 1. 使用两个终端窗口
- **终端 1**: 运行后端服务
- **终端 2**: 运行前端服务

### 2. 查看日志
服务日志会直接输出到终端，方便调试

### 3. 热重载
- **后端**: 修改代码后自动重载（uvicorn --reload）
- **前端**: 修改代码后自动刷新（Vite HMR）

### 4. 使用 API 文档
访问 http://localhost:8000/docs 测试 API

---

## 🎓 推荐开发工具

### 终端工具
- **Windows Terminal**: 微软官方终端，支持多标签
- **PowerShell 7**: 功能更强大的 PowerShell

### 编辑器
- **VS Code**: 推荐安装插件
  - Python
  - Pylance
  - ESLint
  - Prettier
  - Tailwind CSS IntelliSense

---

## 🆘 获取帮助

如果遇到问题：
1. 检查终端的错误信息
2. 确认配置文件正确
3. 查看本文档的"常见问题"部分
4. 检查端口是否被占用

---

**最后更新**: 2026-01-23
**适用系统**: Windows 10/11
