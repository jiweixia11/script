# 🎬 剧本生成器 (Script Generator)

一个强大的 AI 驱动剧本生成和管理系统，仅需一句话即可生成完整剧本，并自动生成文生图和图生视频的提示词。

![Tech Stack](https://img.shields.io/badge/React-18-blue?style=flat-square&logo=react)
![Tech Stack](https://img.shields.io/badge/FastAPI-0.109-green?style=flat-square&logo=fastapi)
![Tech Stack](https://img.shields.io/badge/TypeScript-5.3-blue?style=flat-square&logo=typescript)
![Tech Stack](https://img.shields.io/badge/TailwindCSS-3.4-38bdf8?style=flat-square&logo=tailwindcss)
![Tech Stack](https://img.shields.io/badge/Docker-Ready-2496ED?style=flat-square&logo=docker)

## ✨ 功能特性

### 🎯 核心功能

- **一句话生成剧本** - 输入简短描述，AI 自动生成完整的章节化剧本
- **三层剧本结构** - 章节 → 情节 → 分镜，层级分明
- **智能分镜划分** - 自动将剧本划分为分镜场景，每个场景包含详细描述
- **角色管理** - 创建和管理剧本角色，包含详细设定和角色提示词
- **自动化扩写与生成** - 一键完成场景扩写、环境提取、台词提取、提示词生成
- **多模型提示词生成** - 为每个分镜生成适配不同模型的提示词
  - 文生图：Flux, Midjourney, Stable Diffusion, Z-Image, Qwen-Image, Wan
  - 图生视频：Runway, Pika, Kling, Wan Video

### 📋 管理功能

- **剧本管理** - 创建、编辑、删除剧本，支持多剧本管理
- **结构管理** - 管理章节、情节、分镜的层级结构
- **角色管理** - 管理角色设定（外貌、性格、背景等）和角色提示词
- **分镜编辑** - 四大功能模块：
  - **场景信息** - 编辑场景描述、AI 智能扩写
  - **环境与物品** - 提取环境信息和关键物品，生成对应提示词
  - **台词提取** - 自动从场景中提取角色对话
  - **提示词生成** - 生成首帧/尾帧提示词和视频提示词
- **提示词生成器管理** - 自定义不同模型的提示词生成策略，支持 Few-shot 示例
- **LLM 配置** - 支持多种大模型提供商，可动态切换
- **批量操作** - 一键自动化处理所有分镜
- **中文翻译** - 所有英文提示词支持一键翻译为中文，并持久化保存

### 🚀 自动化扩写与生成

点击剧本详情页的"自动化扩写与生成"按钮，系统将按顺序自动执行：

1. **场景描述扩写** - 丰富场景内容，保持剧情连贯
2. **环境信息提取** - 提取地点、时间、天气、光线、氛围等
3. **环境信息扩写** - 丰富环境和物品描述
4. **环境/物品提示词生成** - 生成对应的图像提示词
5. **台词自动提取** - 识别场景中的角色对话
6. **文生图提示词生成** - 生成首帧和尾帧提示词
7. **图生视频提示词生成** - 基于首尾帧生成视频提示词
8. **角色提示词批量生成** - 为所有角色生成外貌提示词

处理过程中显示实时进度，剧本自动锁定防止编辑冲突。

### 🤖 支持的 LLM 提供商

| 提供商 | 模型示例 | 说明 |
|--------|----------|------|
| 🤖 OpenAI | gpt-4o, gpt-4, gpt-3.5-turbo | OpenAI 官方 API |
| 🌋 火山引擎 | ep-xxx (endpoint_id) | 豆包大模型，需创建推理接入点 |
| 🔮 通义千问 | qwen-max, qwen-plus | 阿里云通义千问 |
| 💎 智谱 AI | glm-4-plus, glm-4 | 智谱 GLM 系列 |

## 🏗️ 技术架构

```
┌─────────────────────────────────────────────────────────┐
│                       Frontend                          │
│  React + TypeScript + Vite + TailwindCSS + Framer      │
└─────────────────────────┬───────────────────────────────┘
                          │ HTTP/REST + SSE
┌─────────────────────────▼───────────────────────────────┐
│                       Backend                           │
│            FastAPI + SQLAlchemy + Async                │
└─────────────────────────┬───────────────────────────────┘
                          │
        ┌─────────────────┴─────────────────┐
        ▼                                   ▼
┌───────────────┐                 ┌─────────────────┐
│   SQLite DB   │                 │   LLM API       │
│   (本地存储)   │                 │ (多提供商支持)   │
└───────────────┘                 └─────────────────┘
```

## 🚀 快速开始

### 方式一：本地开发

#### 环境要求

- Python 3.10+
- Node.js 18+
- pnpm / npm / yarn

#### 1. 克隆项目

```bash
git clone <repository-url>
cd CodeProject
```

#### 2. 启动后端

```bash
# 进入后端目录
cd backend

# 创建虚拟环境
python -m venv venv

# 激活虚拟环境 (Windows)
.\venv\Scripts\activate

# 激活虚拟环境 (Linux/Mac)
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量（创建 .env 文件）
# 参考下方配置说明

# 启动服务
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

后端服务将在 http://localhost:8000 运行，API 文档在 http://localhost:8000/docs

#### 3. 启动前端

```bash
# 进入前端目录
cd frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

前端将在 http://localhost:3000 运行

### 方式二：Docker 部署 ⭐ 推荐

Docker 部署方式更简单，无需手动配置 Python 和 Node.js 环境，一键启动。

#### 快速开始

**Windows (PowerShell)**:
```powershell
# 1. 验证配置
.\docker-verify.ps1

# 2. 一键启动
.\docker-start.ps1
```

**Linux/Mac (Bash)**:
```bash
# 1. 添加执行权限（首次运行）
chmod +x docker-start.sh docker-verify.sh

# 2. 验证配置
./docker-verify.sh

# 3. 一键启动
./docker-start.sh
```

#### 访问服务

- 前端界面: http://localhost:8968
- API 文档: http://localhost:8968/docs
- 健康检查: http://localhost:8968/api/health

#### 数据持久化

Docker 部署会自动将数据持久化到本地：
- `./data/` - 数据库文件
- `./static/` - 静态文件（音频、图片、视频）

停止容器后数据不会丢失，重新启动即可恢复。

#### 常用命令

```bash
# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
# 或使用脚本
.\docker-stop.ps1    # Windows
./docker-stop.sh     # Linux/Mac

# 重新构建并启动
.\docker-start.ps1 --build    # Windows
./docker-start.sh --build     # Linux/Mac
```

#### 详细文档

- [Docker 部署完整指南](./DOCKER_DEPLOY_GUIDE.md) - 8000+ 字详细文档
- [Docker 快速参考](./DOCKER_README.md) - 快速查阅
- [部署更新总结](./DOCKER_DEPLOYMENT_SUMMARY.md) - 技术细节

## 📁 项目结构

```
CodeProject/
├── backend/                    # 后端代码
│   ├── app/
│   │   ├── main.py            # FastAPI 应用入口
│   │   ├── models/            # 数据库模型
│   │   │   ├── database.py    # 数据库连接
│   │   │   ├── script.py      # 剧本模型
│   │   │   ├── chapter.py     # 章节模型
│   │   │   ├── episode.py     # 情节模型
│   │   │   ├── scene.py       # 分镜模型
│   │   │   ├── character.py   # 角色模型
│   │   │   └── prompt_generator.py  # 提示词生成器模型
│   │   ├── routers/           # API 路由
│   │   │   ├── scripts.py     # 剧本 API（含自动化）
│   │   │   ├── chapters.py    # 章节 API
│   │   │   ├── episodes.py    # 情节 API
│   │   │   ├── scenes.py      # 分镜 API
│   │   │   ├── characters.py  # 角色 API
│   │   │   ├── prompt_generators.py  # 生成器 API
│   │   │   └── llm.py         # LLM 配置 API
│   │   ├── schemas/           # Pydantic 模式
│   │   └── services/          # 业务服务
│   │       ├── llm_service.py # 大模型调用（多提供商）
│   │       └── prompt_service.py  # 提示词生成
│   ├── config.py              # 配置文件
│   ├── requirements.txt       # Python 依赖
│   ├── Dockerfile             # 后端 Docker 配置
│   └── .dockerignore
│
├── frontend/                   # 前端代码
│   ├── src/
│   │   ├── components/        # 通用组件
│   │   │   └── Layout.tsx     # 布局组件
│   │   ├── contexts/          # React 上下文
│   │   │   └── GenerationContext.tsx  # 生成状态管理
│   │   ├── pages/             # 页面组件
│   │   │   ├── HomePage.tsx   # 首页（生成剧本）
│   │   │   ├── ScriptListPage.tsx   # 剧本列表
│   │   │   ├── ScriptDetailPage.tsx # 剧本详情
│   │   │   ├── ScriptStructurePage.tsx # 结构管理
│   │   │   ├── SceneEditPage.tsx    # 分镜编辑
│   │   │   ├── CharactersPage.tsx   # 角色管理
│   │   │   ├── GeneratorsPage.tsx   # 生成器管理
│   │   │   └── LLMConfigPage.tsx    # LLM 配置
│   │   ├── services/          # API 服务
│   │   ├── types/             # TypeScript 类型
│   │   ├── App.tsx            # 应用入口
│   │   └── main.tsx           # 渲染入口
│   ├── package.json
│   ├── tailwind.config.js
│   ├── Dockerfile             # 前端 Docker 配置
│   ├── nginx.conf             # Nginx 配置
│   └── .dockerignore
│
├── docker-compose.yml         # Docker Compose 编排
├── env.example                # 环境变量示例
└── README.md
```

## 🔧 配置说明

### 后端配置 (.env)

在 `backend/.env` 中配置后端环境变量（Docker 与本地均使用此路径）：

```env
# 选择使用的 LLM 提供商: openai, volcengine, qwen, zhipu
LLM_PROVIDER=volcengine

# ===== 火山引擎（豆包）配置 =====
VOLCENGINE_API_KEY=your_volcengine_api_key
VOLCENGINE_MODEL=ep-xxxxxxxx-xxxxx
VOLCENGINE_BASE_URL=https://ark.cn-beijing.volces.com/api/v3

# ===== OpenAI 配置 =====
OPENAI_API_KEY=sk-xxx
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o

# ===== 通义千问配置 =====
QWEN_API_KEY=sk-xxx
QWEN_MODEL=qwen-max

# ===== 智谱 AI 配置 =====
ZHIPU_API_KEY=xxx
ZHIPU_MODEL=glm-4-plus
```

#### 通用与数据库

```env
# 应用名称（用于 FastAPI 标题/展示）
APP_NAME=剧本生成器
# 是否开启调试（开发环境建议 true）
DEBUG=true
# 数据库连接（推荐写入 data 目录以持久化）
# 默认：sqlite+aiosqlite:///./script_generator.db
# 推荐：sqlite+aiosqlite:///./data/script_generator.db
DATABASE_URL=sqlite+aiosqlite:///./data/script_generator.db
```

> 若使用 Docker Compose，仓库已挂载 `./data:/app/data`，将数据库置于 `./data` 可持久化。

#### 语音生成（MiniMax，可选）

```env
# 留空则禁用相关语音功能
MINIMAX_API_KEY=
MINIMAX_GROUP_ID=
```

## 🎯 提示词生成器

提示词生成器支持两种应用目标，系统会自动为缺失的生成器创建默认配置：

### 分镜场景模式 (target_type: scene)

用于生成分镜画面的文生图/图生视频提示词。

| 变量 | 含义 |
|------|------|
| `{scene_content}` | 场景内容描述，包含环境、人物动作、对话等 |
| `{mood}` | 情绪氛围（如：紧张、温馨、悲伤、欢快） |
| `{style}` | 画面风格（如：写实、动漫、油画） |
| `{frame_type}` | 帧类型（开始帧/结尾帧） |
| `{start_frame}` | 首帧的图像提示词（仅图生视频） |
| `{end_frame}` | 尾帧的图像提示词（仅图生视频） |
| `{environment}` | 环境信息（地点、时间、天气、光线、氛围） |
| `{key_items}` | 关键物品信息 |

### 角色外貌模式 (target_type: character)

用于生成角色外貌参考图的提示词。

| 变量 | 含义 |
|------|------|
| `{character_name}` | 角色名称 |
| `{appearance}` | 外貌描述（五官、发型、体型等） |
| `{personality}` | 性格特点（影响神态和气质） |
| `{age}` | 年龄（影响外貌特征） |
| `{gender}` | 性别 |
| `{occupation}` | 职业（影响服装和气质） |
| `{role_type}` | 角色类型（主角、反派、配角等） |

### Few-shot 示例

支持上传 TXT 文件作为 Few-shot 示例，帮助模型学习你期望的提示词风格：

**TXT 文件格式：**
- 格式1：每行 `输入描述|||期望的提示词输出`
- 格式2：整个文件作为一个示例（文件名作为输入描述）

## 📖 API 文档

启动后端后，访问 http://localhost:8000/docs 查看完整的 API 文档（Swagger UI）。

### 主要 API 端点

#### 剧本管理
| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/scripts/` | GET | 获取剧本列表 |
| `/api/scripts/generate` | POST | 一句话生成剧本 |
| `/api/scripts/{id}` | GET | 获取剧本详情 |
| `/api/scripts/{id}` | PUT | 更新剧本 |
| `/api/scripts/{id}` | DELETE | 删除剧本 |
| `/api/scripts/{id}/automate` | GET | **自动化扩写与生成 (SSE)** |

#### 分镜管理
| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/scenes/{id}` | GET | 获取分镜详情 |
| `/api/scenes/{id}` | PUT | 更新分镜 |
| `/api/scenes/{id}/generate-prompts` | POST | 生成分镜提示词 |
| `/api/scenes/{id}/expand` | POST | AI 扩写场景内容 |
| `/api/scenes/{id}/extract-dialogues` | POST | 提取台词 |
| `/api/scenes/{id}/extract-environment` | POST | 提取环境信息 |
| `/api/scenes/{id}/generate-environment-prompt` | POST | 生成环境提示词 |

#### 角色管理
| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/characters/script/{id}` | GET | 获取角色列表 |
| `/api/characters/script/{id}` | POST | 创建角色 |
| `/api/characters/{id}` | PUT | 更新角色 |
| `/api/characters/{id}` | DELETE | 删除角色 |
| `/api/characters/{id}/generate-prompt` | POST | 生成角色提示词 |

#### LLM 配置
| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/llm/providers` | GET | 获取支持的提供商 |
| `/api/llm/current` | GET | 获取当前提供商 |
| `/api/llm/switch` | POST | 切换提供商 |
| `/api/llm/test` | POST | 测试连接 |

## 🎨 界面预览

- **首页** - 一句话生成剧本的主界面，支持高级选项（章节数、情节数、分镜数）
- **剧本列表** - 管理所有剧本，显示章节、分镜、角色数量
- **剧本详情** - 查看章节结构，一键自动化扩写与生成
- **结构管理** - 管理章节、情节、分镜的层级结构
- **分镜编辑** - 四大 Tab 模块：场景信息、环境与物品、台词提取、提示词生成
- **角色管理** - 创建编辑角色设定，生成角色提示词，支持中文翻译
- **生成器管理** - 配置不同模型的提示词生成策略
- **LLM 配置** - 查看和切换大模型提供商

## 🔮 未来计划

- [x] 支持多种大模型 API（火山引擎、通义千问、智谱AI）
- [x] 角色管理和角色提示词
- [x] 提示词生成器区分分镜/角色模式
- [x] Few-shot 示例支持（TXT 文件上传）
- [x] 首帧/尾帧分别生成提示词
- [x] 提示词中文翻译功能（持久化保存）
- [x] 三层剧本结构（章节 → 情节 → 分镜）
- [x] 场景描述 AI 扩写
- [x] 环境与物品信息提取和提示词生成
- [x] 台词自动提取
- [x] 自动化扩写与生成（一键完成）
- [x] Docker 部署支持
- [ ] 图片预览功能
- [ ] 剧本导出（PDF/Markdown）
- [ ] 用户认证系统
- [ ] 多语言支持

## 📄 License

MIT License

---

**Made with ❤️ by AI**
