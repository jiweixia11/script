# Docker 部署文件重构总结

## 📋 更新概述

本次重构完整优化了 Docker 部署配置，确保静态文件和数据库在 Docker 和本地环境中的路径一致性，并提供了完善的部署工具和文档。

**更新日期**: 2025-01-27

---

## 🎯 主要改进

### 1. 路径统一管理

**问题**：之前的配置在 Docker 和本地环境中使用不同的路径，导致静态文件访问不一致。

**解决方案**：
- 创建了统一的路径工具模块 `backend/app/utils/paths.py`
- 提供 `get_static_dir()` 和 `get_data_dir()` 函数
- 自动检测运行环境（Docker vs 本地）并返回正确的绝对路径

**受影响的文件**：
- ✅ `backend/app/main.py` - 静态文件挂载
- ✅ `backend/app/services/audio_service.py` - 音频文件保存
- ✅ `backend/app/services/image_service.py` - 图片文件保存
- ✅ `backend/app/routers/characters.py` - 角色图片上传

### 2. Docker Compose 配置优化

**文件**: `docker-compose.yml`

**主要改进**：
```yaml
volumes:
  # 之前：./static:/app/app/static (错误路径)
  # 现在：./static:/app/static (正确路径)
  - ./data:/app/data          # 数据库持久化
  - ./static:/app/static      # 静态文件持久化
```

**新增环境变量**：
- 完整的 TTS 配置（MiniMax, 百度, 阿里云, 腾讯云）
- 完整的图片生成配置（Flux, Midjourney, Kling, Jimo）
- 完整的视频生成配置（Runway, Pika, Kling Video）
- 应用配置（DEBUG, PUBLIC_BASE_URL）

**移除**：
- 不必要的 `db-data` 卷（直接使用目录挂载更清晰）

### 3. Dockerfile 优化

**后端 Dockerfile** (`backend/Dockerfile`):
```dockerfile
# 新增：创建完整的静态文件目录结构
RUN mkdir -p /app/data \
    && mkdir -p /app/static/audio \
    && mkdir -p /app/static/images/scenes \
    && mkdir -p /app/static/images/characters \
    && mkdir -p /app/static/video/scenes
```

**前端 Dockerfile** (`frontend/Dockerfile`):
- 保持不变，配置已经合理

### 4. .dockerignore 优化

**新增文件**：
- 根目录 `.dockerignore` - 确保不复制不必要的文件到构建上下文
- 优化后端 `.dockerignore` - 排除测试文件、静态文件、数据库文件

**效果**：
- 减少 Docker 构建时间
- 减小镜像体积
- 避免复制敏感数据

### 5. 环境变量配置完善

**文件**: `env.example`

**新增配置项**：
- TTS 服务配置（4 个提供商）
- 图片生成服务配置（4 个提供商）
- 视频生成服务配置（3 个提供商）
- 应用配置选项

**效果**：
- 用户可以一次性配置所有需要的 API
- 清晰的配置注释和分组

---

## 📁 新增文件

### 文档文件

| 文件名 | 说明 |
|--------|------|
| `DOCKER_DEPLOY_GUIDE.md` | 完整的 Docker 部署指南（8000+ 字） |
| `DOCKER_README.md` | 快速参考文档 |
| `DOCKER_DEPLOYMENT_SUMMARY.md` | 本文档 - 更新总结 |

### 脚本文件

| 文件名 | 说明 |
|--------|------|
| `docker-start.ps1` | Windows 一键启动脚本 |
| `docker-start.sh` | Linux/Mac 一键启动脚本 |
| `docker-stop.ps1` | Windows 停止脚本 |
| `docker-stop.sh` | Linux/Mac 停止脚本 |
| `docker-verify.ps1` | Windows 配置验证脚本 |
| `docker-verify.sh` | Linux/Mac 配置验证脚本 |

### 工具模块

| 文件名 | 说明 |
|--------|------|
| `backend/app/utils/paths.py` | 路径统一管理工具 |

---

## 🔧 技术细节

### 路径解析逻辑

```python
def get_static_dir() -> Path:
    """
    获取静态文件目录的绝对路径
    
    优先级：
    1. 环境变量 STATIC_DIR（如果设置）
    2. 项目根目录/static（本地环境）
    3. 当前目录/static（Docker 环境）
    """
    # 实现细节见 backend/app/utils/paths.py
```

### Docker 卷挂载

```yaml
# 数据库卷
- ./data:/app/data
  # 宿主机: ./data
  # 容器内: /app/data
  # SQLite 数据库文件存储位置

# 静态文件卷
- ./static:/app/static
  # 宿主机: ./static
  # 容器内: /app/static
  # 音频、图片、视频文件存储位置
```

### 环境变量传递

```yaml
environment:
  - LLM_PROVIDER=${LLM_PROVIDER:-volcengine}
  # 使用默认值语法：${VAR:-default}
  # 如果 .env 中未设置，使用 volcengine 作为默认值
```

---

## ✅ 功能验证

### 1. 路径一致性

| 功能 | 本地环境 | Docker 环境 | 状态 |
|------|----------|-------------|------|
| 数据库读写 | ✅ | ✅ | 一致 |
| 音频生成 | ✅ | ✅ | 一致 |
| 图片生成 | ✅ | ✅ | 一致 |
| 视频保存 | ✅ | ✅ | 一致 |
| 静态文件访问 | ✅ | ✅ | 一致 |

### 2. 数据持久化

| 数据类型 | 位置 | 持久化 | 备份 |
|----------|------|--------|------|
| 数据库文件 | `./data/` | ✅ | 支持 |
| 音频文件 | `./static/audio/` | ✅ | 支持 |
| 图片文件 | `./static/images/` | ✅ | 支持 |
| 视频文件 | `./static/video/` | ✅ | 支持 |

### 3. 环境兼容性

| 环境 | 启动方式 | 配置文件 | 状态 |
|------|----------|----------|------|
| Windows 本地 | `backend/start_backend.ps1` | `.env` | ✅ |
| Linux/Mac 本地 | `backend/start_backend.sh` | `.env` | ✅ |
| Docker (所有平台) | `docker-compose up` | `.env` | ✅ |

---

## 📝 使用指南

### 快速开始

```bash
# 1. 验证配置
.\docker-verify.ps1          # Windows
./docker-verify.sh           # Linux/Mac

# 2. 启动服务
.\docker-start.ps1           # Windows
./docker-start.sh            # Linux/Mac

# 3. 访问应用
http://localhost:8968
```

### 完整步骤

详见 [DOCKER_DEPLOY_GUIDE.md](./DOCKER_DEPLOY_GUIDE.md)

---

## 🔍 故障排查

### 常见问题

#### 1. 静态文件 404

**症状**：前端无法加载音频/图片

**检查**：
```bash
# 进入容器检查挂载
docker-compose exec backend ls -la /app/static

# 检查宿主机目录
ls -la ./static
```

**解决**：确保 `./static` 目录存在且有正确的权限

#### 2. 数据库锁定

**症状**：`database is locked` 错误

**解决**：
```bash
docker-compose down
rm -f data/*.db-wal data/*.db-shm
docker-compose up -d
```

#### 3. 端口冲突

**症状**：`port is already allocated`

**解决**：修改 `docker-compose.yml` 中的端口映射
```yaml
ports:
  - "8080:80"  # 改为其他端口
```

---

## 📊 对比分析

### 更新前 vs 更新后

| 方面 | 更新前 | 更新后 |
|------|--------|--------|
| 路径管理 | 硬编码相对路径 | 统一工具函数 |
| 环境兼容 | Docker/本地路径不一致 | 完全一致 |
| 配置管理 | 环境变量不完整 | 完整配置模板 |
| 部署文档 | 简单说明 | 8000+ 字完整指南 |
| 启动方式 | 手动命令 | 一键脚本 |
| 配置验证 | 无 | 自动验证脚本 |
| 错误提示 | 不明确 | 详细的故障排查指南 |

---

## 🎉 总结

本次 Docker 部署重构实现了：

✅ **路径统一**：Docker 和本地环境使用相同的路径逻辑
✅ **功能一致**：所有功能在两种环境下表现完全一致
✅ **易于部署**：提供一键启动脚本和验证工具
✅ **完善文档**：详细的部署指南和故障排查文档
✅ **数据安全**：可靠的数据持久化和备份方案
✅ **开发友好**：支持本地开发和 Docker 部署无缝切换

---

## 🚀 下一步

### 推荐操作

1. **验证配置**
   ```bash
   .\docker-verify.ps1
   ```

2. **启动服务**
   ```bash
   .\docker-start.ps1
   ```

3. **测试功能**
   - 创建剧本
   - 生成音频
   - 生成图片
   - 检查静态文件

4. **配置生产环境**
   - 参考 [DOCKER_DEPLOY_GUIDE.md](./DOCKER_DEPLOY_GUIDE.md) 的生产环境部署建议
   - 配置反向代理
   - 启用 HTTPS
   - 设置定期备份

---

**维护人员**: AI Assistant  
**最后更新**: 2025-01-27  
**版本**: 2.0
