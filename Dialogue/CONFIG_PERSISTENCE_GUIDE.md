# 配置持久化功能说明

## 概述
LLM、图片模型和视频模型的配置现在会自动持久化到数据库中，重启服务后配置不会丢失。

## 实现的功能

### 1. 数据库持久化
- 新增 `configs` 表用于存储所有系统配置
- 配置按类别分类：`llm`（大语言模型）、`image_model`（图片生成模型）、`video_model`（视频生成模型）

### 2. 自动加载
- 应用启动时自动从数据库加载配置到内存
- 优先使用数据库配置，如果数据库中没有则使用 `.env` 文件中的默认配置

### 3. 双重保存
- 保存配置时同时写入数据库和 `.env` 文件
- `.env` 文件作为备份，可用于容器部署等场景

## 使用方法

### 首次启动或更新后
1. **重启后端服务**
   ```bash
   # 停止现有服务（如果正在运行）
   # 然后重新启动
   cd backend
   python -m uvicorn app.main:app --reload
   ```

2. **配置 LLM 提供商**
   - 访问前端的 "LLM 配置" 页面
   - 选择提供商并填写 API Key、Base URL、模型名称
   - 点击"保存并启用"

3. **配置完成**
   - 配置会自动保存到数据库
   - 重启服务后配置会自动恢复

## 技术细节

### 新增文件
1. `backend/app/models/config.py` - 配置模型
2. `backend/app/services/config_service.py` - 配置服务

### 修改文件
1. `backend/app/models/__init__.py` - 导入 Config 模型
2. `backend/app/models/database.py` - 在初始化时创建 configs 表
3. `backend/app/routers/llm.py` - 所有配置保存接口添加数据库持久化
4. `backend/app/main.py` - 启动时加载数据库配置

### 数据库表结构
```sql
CREATE TABLE configs (
    key VARCHAR PRIMARY KEY,          -- 配置键
    value TEXT,                       -- 配置值
    category VARCHAR NOT NULL,        -- 配置分类（llm/image_model/video_model）
    description VARCHAR,              -- 配置描述
    created_at DATETIME DEFAULT NOW,  -- 创建时间
    updated_at DATETIME DEFAULT NOW   -- 更新时间
);
```

### 配置类别
- `llm`: LLM 提供商配置（OpenAI、火山引擎、通义千问、智谱 AI、OpenRouter、MiniMax）
- `image_model`: 图片生成模型配置（Flux、Midjourney、可灵、即梦）
- `video_model`: 视频生成模型配置（Runway、Pika、可灵视频）

## 数据迁移

### 从 .env 迁移到数据库
如果您之前在 `.env` 文件中配置了模型信息：
1. 启动服务后，首次会使用 `.env` 中的配置
2. 在前端配置页面中重新保存一次配置
3. 配置会自动写入数据库
4. 下次启动时会优先使用数据库中的配置

### 清空配置
如果需要清空所有配置：
```python
# 在 Python 环境中执行
from backend.app.models import async_session, Config
from sqlalchemy import delete

async def clear_configs():
    async with async_session() as db:
        await db.execute(delete(Config))
        await db.commit()
        print("所有配置已清空")

# 运行
import asyncio
asyncio.run(clear_configs())
```

## 注意事项

1. **首次使用**：升级后首次启动时，数据库中没有配置，会使用 `.env` 文件中的默认值
2. **配置优先级**：数据库配置 > .env 文件配置
3. **备份建议**：虽然配置会持久化，但建议定期备份 `data/script_generator.db` 文件
4. **多实例部署**：如果运行多个实例，请确保它们共享同一个数据库文件

## 故障排除

### 配置未生效
1. 检查数据库文件是否存在：`data/script_generator.db`
2. 查看启动日志中的配置加载信息
3. 尝试在前端重新保存一次配置

### 配置丢失
1. 检查数据库文件权限
2. 查看日志中是否有数据库错误
3. 作为临时方案，可以在 `.env` 文件中配置（会在下次保存时写入数据库）

## 支持

如遇问题，请查看服务启动日志：
- `[CONFIG]` 开头的日志记录配置相关操作
- `[OK]` 表示成功
- `[WARN]` 表示警告（通常使用降级方案）
- `[ERROR]` 表示错误
