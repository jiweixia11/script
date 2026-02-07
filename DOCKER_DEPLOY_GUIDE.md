# Docker 部署指南

本文档详细说明如何使用 Docker 和 Docker Compose 部署剧本生成器系统。

## 📋 目录结构

部署后的目录结构如下：

```
ScriptProject/
├── docker-compose.yml          # Docker Compose 配置文件
├── .env                         # 环境变量配置（需要手动创建）
├── data/                        # 数据库文件目录（自动持久化）
│   ├── script_generator.db
│   ├── script_generator.db-shm
│   ├── script_generator.db-wal
│   └── minimax_voices.json
├── static/                      # 静态文件目录（自动持久化）
│   ├── audio/                   # 音频文件
│   ├── images/                  # 图片文件
│   │   ├── scenes/              # 场景图片
│   │   └── characters/          # 角色图片
│   └── video/                   # 视频文件
│       └── scenes/              # 场景视频
├── backend/
│   ├── Dockerfile               # 后端 Docker 镜像配置
│   └── ...
└── frontend/
    ├── Dockerfile               # 前端 Docker 镜像配置
    └── ...
```

## 🚀 快速开始

### 1. 准备环境变量

复制环境变量模板并填写配置：

```bash
# Windows PowerShell
Copy-Item env.example .env

# Linux/Mac
cp env.example .env
```

编辑 `.env` 文件，填写你的 API 密钥和配置：

```env
# LLM 配置
LLM_PROVIDER=volcengine
VOLCENGINE_API_KEY=your_api_key_here
VOLCENGINE_MODEL=ep-20250519210544-xxxxx

# 或使用 OpenAI
# LLM_PROVIDER=openai
# OPENAI_API_KEY=sk-your-api-key
# OPENAI_MODEL=gpt-4o

# TTS 配置（可选）
TTS_PROVIDER=edge
# 如果使用 MiniMax，需要配置：
# MINIMAX_API_KEY=your_minimax_key
# MINIMAX_GROUP_ID=your_group_id

# 图片生成配置（可选）
# JIMO_API_KEY=your_jimo_key
# JIMO_ACCESS_KEY=your_access_key
# JIMO_SECRET_KEY=your_secret_key
```

### 2. 创建必要的目录

```bash
# 创建数据目录和静态文件目录
mkdir -p data static/audio static/images/scenes static/images/characters static/video/scenes
```

### 3. 启动服务

```bash
# 构建并启动所有服务
docker-compose up -d

# 查看日志
docker-compose logs -f

# 只查看后端日志
docker-compose logs -f backend

# 只查看前端日志
docker-compose logs -f frontend
```

### 4. 访问应用

- **前端界面**: http://localhost:8968
- **后端 API 文档**: http://localhost:8968/api/ (通过前端代理访问)
- **健康检查**: http://localhost:8968/api/health

## 🔧 常用命令

### 服务管理

```bash
# 启动服务
docker-compose up -d

# 停止服务
docker-compose down

# 重启服务
docker-compose restart

# 重新构建并启动
docker-compose up -d --build

# 查看服务状态
docker-compose ps
```

### 日志查看

```bash
# 查看所有服务日志
docker-compose logs -f

# 查看最近 100 行日志
docker-compose logs --tail=100

# 查看指定服务日志
docker-compose logs -f backend
docker-compose logs -f frontend
```

### 数据管理

```bash
# 进入后端容器
docker-compose exec backend bash

# 查看数据库文件
docker-compose exec backend ls -lh /app/data

# 查看静态文件
docker-compose exec backend ls -lh /app/static
```

### 清理操作

```bash
# 停止并删除容器（保留数据）
docker-compose down

# 停止并删除容器和卷（会删除数据库数据！）
docker-compose down -v

# 清理未使用的镜像
docker image prune -a
```

## 📁 数据持久化说明

### 1. 数据库持久化

数据库文件存储在 `./data` 目录：

```yaml
volumes:
  - ./data:/app/data
```

**包含的文件：**
- `script_generator.db` - SQLite 数据库主文件
- `script_generator.db-shm` - 共享内存文件（WAL 模式）
- `script_generator.db-wal` - 预写日志文件（WAL 模式）
- `minimax_voices.json` - MiniMax 音色配置

### 2. 静态文件持久化

静态文件（音频、图片、视频）存储在 `./static` 目录：

```yaml
volumes:
  - ./static:/app/static
```

**目录结构：**
- `static/audio/` - 生成的音频文件（TTS 输出、合成音频）
- `static/images/scenes/{scene_id}/` - 场景图片（开始帧、结束帧、背景等）
- `static/images/characters/{character_id}/` - 角色图片（生成的角色图、参考图）
- `static/video/scenes/{scene_id}/` - 场景视频文件

### 3. 数据备份

**备份方法：**

```bash
# 停止服务
docker-compose down

# 备份数据库和静态文件
tar -czf backup-$(date +%Y%m%d-%H%M%S).tar.gz data/ static/

# 重新启动服务
docker-compose up -d
```

**恢复方法：**

```bash
# 停止服务
docker-compose down

# 解压备份
tar -xzf backup-20250127-120000.tar.gz

# 重新启动服务
docker-compose up -d
```

## 🔍 故障排查

### 1. 服务无法启动

**检查端口占用：**

```bash
# Windows
netstat -ano | findstr "8968"

# Linux/Mac
lsof -i :8968
```

**修改端口：**

编辑 `docker-compose.yml`：

```yaml
frontend:
  ports:
    - "8080:80"  # 改为其他端口
```

### 2. 无法访问静态文件

**检查目录权限：**

```bash
# 确保目录存在
ls -la data/ static/

# 如果在 Linux 上，可能需要调整权限
chmod -R 755 data/ static/
```

**检查容器内挂载：**

```bash
# 进入容器查看
docker-compose exec backend ls -la /app/data
docker-compose exec backend ls -la /app/static
```

### 3. 数据库锁定问题

如果遇到 "database is locked" 错误：

```bash
# 停止所有服务
docker-compose down

# 删除 WAL 文件
rm -f data/script_generator.db-wal data/script_generator.db-shm

# 重新启动
docker-compose up -d
```

### 4. 查看详细日志

```bash
# 查看后端启动日志
docker-compose logs backend | grep -i "error\|warning\|database\|static"

# 查看前端 Nginx 日志
docker-compose exec frontend cat /var/log/nginx/error.log
```

## 🌐 生产环境部署建议

### 1. 使用环境变量文件

不要将 `.env` 文件提交到 Git，使用不同的环境配置：

```bash
# 开发环境
docker-compose --env-file .env.dev up -d

# 生产环境
docker-compose --env-file .env.prod up -d
```

### 2. 配置反向代理

建议在生产环境使用 Nginx 或 Caddy 作为反向代理：

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://localhost:8968;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### 3. 启用 HTTPS

```bash
# 使用 Let's Encrypt
certbot --nginx -d your-domain.com
```

### 4. 资源限制

编辑 `docker-compose.yml` 添加资源限制：

```yaml
services:
  backend:
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 2G
        reservations:
          cpus: '1'
          memory: 1G
```

### 5. 定期备份

设置定时任务自动备份：

```bash
# 编辑 crontab
crontab -e

# 添加每天凌晨 2 点备份
0 2 * * * cd /path/to/ScriptProject && tar -czf /backup/script-$(date +\%Y\%m\%d).tar.gz data/ static/
```

## 📝 与本地启动的区别

Docker 部署与本地直接启动相比的主要区别：

| 方面 | Docker 部署 | 本地启动 |
|------|------------|----------|
| **环境隔离** | ✅ 完全隔离，不影响宿主机 | ❌ 依赖宿主机环境 |
| **依赖管理** | ✅ 自动安装所有依赖 | ❌ 需手动安装 Python、Node.js 等 |
| **端口管理** | ✅ 统一端口（8968） | ❌ 前后端分别占用端口 |
| **数据持久化** | ✅ 自动挂载卷 | ✅ 直接使用文件系统 |
| **启动方式** | `docker-compose up` | 分别启动前后端 |
| **更新方式** | `docker-compose up --build` | `git pull` + 重启服务 |
| **日志查看** | `docker-compose logs` | 查看进程输出 |

**功能一致性保证：**

✅ 所有功能在 Docker 部署后与本地启动完全一致：
- 数据库操作
- 静态文件访问
- API 接口调用
- LLM 调用
- TTS 语音合成
- 图片/视频生成
- 前后端代理

## 🆘 获取帮助

如果遇到问题：

1. 查看日志：`docker-compose logs -f`
2. 检查容器状态：`docker-compose ps`
3. 进入容器调试：`docker-compose exec backend bash`
4. 查看网络连接：`docker network inspect scriptproject_app-network`

---

**最后更新**: 2025-01-27
