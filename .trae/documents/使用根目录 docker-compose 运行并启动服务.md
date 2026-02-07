## 忽略的文件
- 仅使用根目录的编排文件: [docker-compose.yml](file:///Users/bytedance/Downloads/codeproject-main%202/docker-compose.yml)
- 明确忽略: [codeproject-main/docker-compose.yml](file:///Users/bytedance/Downloads/codeproject-main%202/codeproject-main/docker-compose.yml)

## 环境检查
- 启动 Docker Desktop 或 OrbStack（确保守护进程运行）
- 验证 Docker 是否可用：
  - docker info
  - docker ps
- 若出现 “unix:///Users/bytedance/.orbstack/run/docker.sock” 相关错误，打开 OrbStack 或切换到 Docker Desktop，待引擎就绪后重试

## 构建与启动
- 在项目根目录执行（/Users/bytedance/Downloads/codeproject-main 2）：
  - 可选更新：docker compose pull
  - 构建镜像：docker compose build
  - 后台启动：docker compose up -d
- 当前编排关键点：
  - backend 映射 8000:8000，挂载 ./backend/app/static 与持久化数据 ./data:/app/data
  - frontend 构建时注入 VITE_API_URL=http://backend:8000，映射 3000:80

## 运行验证
- 查看容器状态：docker compose ps
- 检查日志：docker compose logs -f backend frontend
- 访问：
  - 前端：http://localhost:3000
  - 后端（FastAPI）：http://localhost:8000 与 http://localhost:8000/docs

## 常见问题与处理
- 端口占用：使用 lsof -i :3000 / :8000 或通过 Docker 日志定位占用进程并关闭或改端口
- 镜像源不可用：如拉取 docker.1ms.run 镜像失败，改用官方镜像并重试（node:18-alpine、python:3.11-slim）
- Compose 顶部“version”警告：该字段已废弃，可在确认后移除以消除提示

## 停止与清理
- 停止服务：docker compose down
- 删除数据卷（谨慎）：docker compose down -v（将删除 ./data 挂载对应的命名卷数据，谨慎使用）

请确认上述计划，我将按此步骤运行并启动服务，并在完成后为你提供访问链接与状态报告。