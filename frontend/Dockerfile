# 构建阶段
FROM docker.1ms.run/node:18-alpine AS builder

WORKDIR /app

# 复制依赖文件
COPY package*.json ./

# 安装依赖
RUN npm ci

# 复制源代码
COPY . .

# 设置 API 地址（构建时环境变量）
ARG VITE_API_URL=
ENV VITE_API_URL=$VITE_API_URL

# 构建
RUN npm run build

# 生产阶段 - 使用 nginx 提供静态文件
FROM docker.1ms.run/nginx:alpine

# 复制构建产物
COPY --from=builder /app/dist /usr/share/nginx/html

# 复制 nginx 配置
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]

