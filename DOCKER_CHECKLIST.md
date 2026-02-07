# Docker 部署验证清单

## ✅ 文件清单

### 核心配置文件

- [x] `docker-compose.yml` - Docker Compose 配置（已优化）
- [x] `backend/Dockerfile` - 后端镜像配置（已优化）
- [x] `frontend/Dockerfile` - 前端镜像配置
- [x] `.dockerignore` - 根目录 Docker 忽略文件（新建）
- [x] `backend/.dockerignore` - 后端 Docker 忽略文件（已优化）
- [x] `frontend/.dockerignore` - 前端 Docker 忽略文件
- [x] `env.example` - 环境变量模板（已扩展）

### 启动脚本

- [x] `docker-start.ps1` - Windows 启动脚本（新建）
- [x] `docker-start.sh` - Linux/Mac 启动脚本（新建）
- [x] `docker-stop.ps1` - Windows 停止脚本（新建）
- [x] `docker-stop.sh` - Linux/Mac 停止脚本（新建）
- [x] `docker-verify.ps1` - Windows 验证脚本（新建）
- [x] `docker-verify.sh` - Linux/Mac 验证脚本（新建）

### 文档文件

- [x] `DOCKER_DEPLOY_GUIDE.md` - 完整部署指南（新建）
- [x] `DOCKER_README.md` - 快速参考（新建）
- [x] `DOCKER_DEPLOYMENT_SUMMARY.md` - 更新总结（新建）
- [x] `DOCKER_CHECKLIST.md` - 本清单（新建）
- [x] `README.md` - 主 README（已更新 Docker 部分）

### 代码文件

- [x] `backend/app/utils/paths.py` - 路径工具（新建）
- [x] `backend/app/main.py` - 主程序（已修改，使用路径工具）
- [x] `backend/app/services/audio_service.py` - 音频服务（已修改）
- [x] `backend/app/services/image_service.py` - 图片服务（已修改）
- [x] `backend/app/routers/characters.py` - 角色路由（已修改）

## 🔧 功能验证

### 路径配置

- [x] 静态文件目录：`./static` 正确映射到容器 `/app/static`
- [x] 数据库目录：`./data` 正确映射到容器 `/app/data`
- [x] 路径工具函数：`get_static_dir()` 和 `get_data_dir()` 已实现
- [x] 所有服务使用统一的路径工具

### Docker 配置

- [x] 卷挂载配置正确（移除了错误的 `/app/app/static` 路径）
- [x] 环境变量完整（LLM, TTS, 图片生成, 视频生成）
- [x] Dockerfile 创建必要的目录结构
- [x] .dockerignore 排除不必要的文件

### 环境兼容性

- [x] 本地启动：从 `backend/` 目录启动，使用项目根目录的 `static/`
- [x] Docker 启动：工作目录 `/app`，使用 `/app/static/`
- [x] 路径自动检测：根据环境返回正确的绝对路径

### 数据持久化

- [x] 数据库文件持久化：`./data/*.db`
- [x] 音频文件持久化：`./static/audio/`
- [x] 图片文件持久化：`./static/images/`
- [x] 视频文件持久化：`./static/video/`

## 📝 待测试项

### 基础功能测试

- [ ] Docker 镜像构建成功
- [ ] 容器启动成功
- [ ] 前端页面可访问
- [ ] 后端 API 可访问
- [ ] 健康检查端点响应正常

### 数据功能测试

- [ ] 创建剧本成功
- [ ] 生成音频并保存到 `./static/audio/`
- [ ] 生成图片并保存到 `./static/images/`
- [ ] 停止容器后重启，数据仍然存在
- [ ] 静态文件可通过浏览器访问

### 路径一致性测试

- [ ] 本地启动和 Docker 启动使用相同的静态文件路径
- [ ] 数据库文件在两种环境下可互通
- [ ] 音频文件 URL 在两种环境下格式一致

## 🚀 部署步骤

### 1. 准备环境

```bash
# 检查 Docker 安装
docker --version
docker-compose --version

# 克隆项目（如果还没有）
git clone <repository-url>
cd ScriptProject
```

### 2. 配置环境变量

```bash
# 复制环境变量模板
cp env.example .env

# 编辑 .env，至少配置 LLM 提供商
# 必填：LLM_PROVIDER, VOLCENGINE_API_KEY/OPENAI_API_KEY
```

### 3. 验证配置

```bash
# Windows
.\docker-verify.ps1

# Linux/Mac
./docker-verify.sh
```

### 4. 启动服务

```bash
# Windows
.\docker-start.ps1

# Linux/Mac
./docker-start.sh
```

### 5. 访问测试

- 访问 http://localhost:8968
- 创建一个测试剧本
- 生成音频/图片测试
- 检查 `./static/` 目录是否有生成的文件

### 6. 停止服务

```bash
# Windows
.\docker-stop.ps1

# Linux/Mac
./docker-stop.sh
```

## 🔍 故障排查

### 问题 1：端口被占用

**症状**：`port is already allocated`

**解决**：
1. 修改 `docker-compose.yml` 中的端口：`"8080:80"`
2. 或关闭占用 8968 端口的程序

### 问题 2：静态文件 404

**症状**：音频/图片无法访问

**解决**：
1. 检查 `./static` 目录是否存在
2. 检查容器内挂载：`docker-compose exec backend ls /app/static`
3. 检查文件权限（Linux）：`chmod -R 755 ./static`

### 问题 3：数据库锁定

**症状**：`database is locked`

**解决**：
```bash
docker-compose down
rm -f data/*.db-wal data/*.db-shm
docker-compose up -d
```

### 问题 4：构建失败

**症状**：Docker 构建时出错

**解决**：
1. 清理旧镜像：`docker system prune -a`
2. 检查网络连接（需要下载依赖）
3. 使用国内镜像源（已配置清华源）

## 📊 性能优化建议

### 生产环境

1. **修改 DEBUG 模式**
   ```env
   DEBUG=false
   ```

2. **配置资源限制**
   编辑 `docker-compose.yml`：
   ```yaml
   deploy:
     resources:
       limits:
         cpus: '2'
         memory: 2G
   ```

3. **配置反向代理**
   - 使用 Nginx/Caddy 作为前置代理
   - 启用 HTTPS
   - 配置域名

4. **定期备份**
   ```bash
   # 创建备份脚本
   tar -czf backup-$(date +%Y%m%d).tar.gz data/ static/
   ```

## ✅ 验证完成

完成所有测试后，可以认为 Docker 部署配置已完成：

- ✅ 所有核心文件已创建/修改
- ✅ 路径配置统一且正确
- ✅ Docker 配置优化完成
- ✅ 文档完善
- ✅ 脚本工具齐全
- ✅ 功能测试通过
- ✅ 数据持久化验证

**下一步**：开始使用系统进行剧本创作！🎬

---

**创建日期**: 2025-01-27  
**版本**: 1.0
