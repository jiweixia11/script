FROM docker.1ms.run/python:3.11-slim

# 设置工作目录为项目根目录
WORKDIR /app

# 安装系统依赖（ffmpeg 用于音频处理）
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt -i https://mirrors.tuna.tsinghua.edu.cn/pypi/web/simple

# 复制整个 backend 目录到 /app/backend
COPY . /app/backend/

# 创建必要的目录
# 注意：这些目录在 docker-compose.yml 中会被挂载为卷
# 这里创建是为了确保目录存在，即使没有挂载卷也能正常运行
RUN mkdir -p /app/data \
    && mkdir -p /app/static/audio \
    && mkdir -p /app/static/images/scenes \
    && mkdir -p /app/static/images/characters \
    && mkdir -p /app/static/video/scenes

# 设置 PYTHONPATH 确保可以导入 backend 模块
ENV PYTHONPATH=/app

# 暴露端口
EXPOSE 8000

# 启动命令（从 backend 目录启动）
CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
