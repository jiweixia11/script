# 网络连接故障排查指南

## 问题描述

当Docker容器中的应用尝试调用外部API（如即梦图片生成API）时，出现 `httpcore.ConnectError` 错误。

## 常见错误信息

```
httpcore.ConnectError
httpx.ConnectError
```

## 快速诊断步骤

### 1. 运行网络诊断脚本

在Docker容器中运行诊断脚本：

```bash
# 进入后端容器
docker exec -it script-generator-backend bash

# 运行诊断脚本
python test_network.py
```

### 2. 检查环境变量配置

确认 `.env` 文件中的配置正确：

```bash
# 检查即梦API配置
docker exec -it script-generator-backend printenv | grep JIMO
```

必需的环境变量：
- `JIMO_API_KEY` 或 `VOLCENGINE_API_KEY`
- `JIMO_MODEL`
- `JIMO_API_URL`

### 3. 测试基本网络连接

```bash
# 进入容器
docker exec -it script-generator-backend bash

# 测试DNS解析
nslookup ark-cn-beijing.bytedance.net
# 或
ping ark-cn-beijing.bytedance.net

# 测试HTTP连接
curl -v https://ark-cn-beijing.bytedance.net

# 测试基本互联网连接
curl -I https://www.baidu.com
```

## 常见问题及解决方案

### 问题1: DNS解析失败

**症状**: `nslookup` 或 `ping` 无法解析域名

**解决方案**:

1. 检查 `docker-compose.yml` 中的DNS配置：

```yaml
services:
  backend:
    dns:
      - 8.8.8.8      # Google DNS
      - 8.8.4.4      # Google DNS备用
      - 223.5.5.5    # 阿里云DNS
      - 223.6.6.6    # 阿里云DNS备用
```

2. 重启Docker服务：

```bash
docker-compose down
docker-compose up -d
```

### 问题2: 网络不可达

**症状**: DNS可以解析，但无法连接到服务器

**解决方案**:

1. 检查宿主机防火墙设置
2. 检查Docker网络配置：

```bash
# 查看Docker网络
docker network ls
docker network inspect scriptproject_app-network
```

3. 确认宿主机可以访问目标API：

```bash
# 在宿主机上测试
curl -v https://ark-cn-beijing.bytedance.net
```

### 问题3: SSL/TLS证书验证失败

**症状**: TCP连接成功，但SSL握手失败

**解决方案**:

1. 确保Docker镜像包含CA证书。检查 `Dockerfile`：

```dockerfile
# 确保安装了 ca-certificates
RUN apt-get update && apt-get install -y ca-certificates
```

2. 临时禁用SSL验证（仅用于诊断，不推荐生产环境）：

在 `image_service.py` 中：

```python
async with httpx.AsyncClient(
    timeout=timeout_config,
    limits=limits,
    verify=False,  # 临时禁用SSL验证
    follow_redirects=True
) as client:
```

3. 检查系统时间是否正确：

```bash
docker exec -it script-generator-backend date
```

### 问题4: 需要代理服务器

**症状**: 在企业网络中，直接访问外网被阻止

**解决方案**:

在 `docker-compose.yml` 中添加代理配置：

```yaml
services:
  backend:
    environment:
      - HTTP_PROXY=http://proxy.company.com:8080
      - HTTPS_PROXY=http://proxy.company.com:8080
      - NO_PROXY=localhost,127.0.0.1
```

### 问题5: API端点配置错误

**症状**: 网络正常，但API返回404或其他错误

**解决方案**:

1. 确认API端点URL正确：

```bash
# 检查环境变量
echo $JIMO_API_URL
```

2. 参考API文档，确认正确的端点：
   - 即梦API: `https://ark-cn-beijing.bytedance.net/api/v3/images/generations`
   - 其他端点可能因区域或服务类型不同

3. 测试API可达性：

```bash
curl -X OPTIONS https://ark-cn-beijing.bytedance.net/api/v3/images/generations
```

### 问题6: 超时设置过短

**症状**: 偶尔成功，但经常超时

**解决方案**:

在 `image_service.py` 中调整超时配置：

```python
timeout_config = httpx.Timeout(
    connect=60.0,  # 增加连接超时到60秒
    read=180.0,    # 增加读取超时到180秒
    write=60.0,
    pool=60.0
)
```

## 代码修改摘要

本次修复包含以下改进：

### 1. `image_service.py` - 改进错误处理

```python
# 添加了详细的超时配置
timeout_config = httpx.Timeout(
    connect=30.0,
    read=120.0,
    write=30.0,
    pool=30.0
)

# 添加了连接限制配置
limits = httpx.Limits(
    max_connections=100,
    max_keepalive_connections=20
)

# 添加了详细的异常捕获
try:
    response = await client.post(...)
except httpx.ConnectError as e:
    logger.error(f"连接失败: {str(e)}")
    # 返回模拟图片作为降级方案
except httpx.TimeoutException as e:
    logger.error(f"请求超时: {str(e)}")
```

### 2. `docker-compose.yml` - 添加DNS配置

```yaml
backend:
  dns:
    - 8.8.8.8
    - 8.8.4.4
    - 223.5.5.5
    - 223.6.6.6
```

### 3. `env.example` - 添加配置说明

添加了关于网络连接的注释和故障排查提示。

## 验证修复

### 1. 重新构建和启动容器

```bash
# 停止现有容器
docker-compose down

# 重新构建（如果修改了Dockerfile）
docker-compose build --no-cache

# 启动容器
docker-compose up -d

# 查看日志
docker-compose logs -f backend
```

### 2. 测试API调用

通过前端界面或API直接测试图片生成功能：

```bash
# 使用curl测试
curl -X POST "http://localhost:8968/api/characters/1/generate-image?model_type=jimo" \
  -H "Content-Type: application/json"
```

### 3. 检查日志

如果仍然失败，查看详细错误日志：

```bash
docker-compose logs backend | grep -A 20 "ConnectError"
```

## 降级方案

如果外部API暂时无法访问，系统会自动使用模拟图片生成：

```python
# 代码中已实现自动降级
if not api_key or not model:
    logger.warning("API配置未完成，使用模拟生成")
    return await self._mock_generate_image(...)
```

## 联系支持

如果以上步骤都无法解决问题，请提供以下信息：

1. 诊断脚本输出 (`python test_network.py`)
2. Docker日志 (`docker-compose logs backend`)
3. 环境配置（隐藏敏感信息）
4. 网络环境描述（是否在企业网络、是否需要代理等）

## 相关文档

- [Docker网络配置文档](https://docs.docker.com/network/)
- [httpx文档](https://www.python-httpx.org/)
- 即梦API文档（需要登录火山引擎）
