# Docker 部署快速参考

## 🚀 快速启动

### Windows (PowerShell)

```powershell
# 一键启动
.\docker-start.ps1

# 重新构建并启动
.\docker-start.ps1 --build

# 停止服务
.\docker-stop.ps1

# 停止并删除数据
.\docker-stop.ps1 -v
```

### Linux/Mac (Bash)

```bash
# 添加执行权限（首次运行）
chmod +x docker-start.sh docker-stop.sh

# 一键启动
./docker-start.sh

# 重新构建并启动
./docker-start.sh --build

# 停止服务
./docker-stop.sh

# 停止并删除数据
./docker-stop.sh -v
```

## 📋 目录说明

```
ScriptProject/
├── docker-compose.yml          # Docker Compose 配置
├── docker-start.ps1/.sh        # 启动脚本
├── docker-stop.ps1/.sh         # 停止脚本
├── .env                         # 环境变量（需手动创建）
├── data/                        # 数据库目录（自动持久化）
│   └── script_generator.db
└── static/                      # 静态文件目录（自动持久化）
    ├── audio/                   # 音频文件
    ├── images/                  # 图片文件
    └── video/                   # 视频文件
```

## ⚙️ 配置步骤

### 1. 创建环境变量文件

```bash
# 复制模板
cp env.example .env

# 编辑配置
# Windows: notepad .env
# Linux/Mac: nano .env
```

### 2. 填写必要的配置

最少需要配置 LLM 提供商：

```env
LLM_PROVIDER=volcengine
VOLCENGINE_API_KEY=your_api_key_here
VOLCENGINE_MODEL=ep-xxxxxxxxxxxx
```

或使用 OpenAI：

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-your-api-key
OPENAI_MODEL=gpt-4o
```

### 3. 启动服务

```bash
# Windows
.\docker-start.ps1

# Linux/Mac
./docker-start.sh
```

### 4. 访问应用

- 前端: http://localhost:8968
- API 文档: http://localhost:8968/docs

## 🔧 常用命令

```bash
# 查看服务状态
docker-compose ps

# 查看实时日志
docker-compose logs -f

# 只查看后端日志
docker-compose logs -f backend

# 重启服务
docker-compose restart

# 进入后端容器
docker-compose exec backend bash

# 查看数据库文件
docker-compose exec backend ls -lh /app/data

# 查看静态文件
docker-compose exec backend ls -lh /app/static
```

## 🔍 故障排查

### 端口被占用

修改 `docker-compose.yml` 中的端口：

```yaml
frontend:
  ports:
    - "8080:80"  # 改为其他端口
```

### 无法访问静态文件

检查目录权限和挂载：

```bash
# 检查本地目录
ls -la data/ static/

# 检查容器内目录
docker-compose exec backend ls -la /app/data
docker-compose exec backend ls -la /app/static
```

### 数据库锁定

```bash
# 停止服务
docker-compose down

# 删除 WAL 文件
rm -f data/script_generator.db-wal data/script_generator.db-shm

# 重新启动
docker-compose up -d
```

## 📦 数据备份

```bash
# 停止服务
docker-compose down

# 备份数据
tar -czf backup-$(date +%Y%m%d).tar.gz data/ static/

# 恢复数据
tar -xzf backup-20250127.tar.gz

# 重新启动
docker-compose up -d
```

## 📚 完整文档

详细的部署指南请参考：[DOCKER_DEPLOY_GUIDE.md](./DOCKER_DEPLOY_GUIDE.md)

## 🆘 获取帮助

遇到问题？

1. 查看日志：`docker-compose logs -f`
2. 检查状态：`docker-compose ps`
3. 进入容器：`docker-compose exec backend bash`
4. 查看网络：`docker network inspect scriptproject_app-network`
