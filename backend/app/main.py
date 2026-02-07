from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import ResponseValidationError
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import asyncio
import os
from pathlib import Path

from backend.config import settings
from backend.app.models.database import init_db
from backend.app.models import async_session
from backend.app.services.config_service import config_service
from backend.app.utils.paths import ensure_static_dirs
from backend.app.routers import (
    scripts_router, chapters_router, episodes_router, 
    scenes_router, prompt_generators_router, characters_router, llm_router,
    audio_router
)
import logging
logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时初始化数据库
    await init_db()
    logging.info("[OK] Database initialized")
    
    # 从数据库加载配置到 settings
    try:
        async with async_session() as db:
            await config_service.load_all_configs_to_settings(db)
    except Exception as e:
        logging.warning(f"[WARN] Failed to load configs from database: {e}")
        logging.info("[INFO] Using .env configurations")
    
    # 重新初始化 LLM 客户端（使用加载的配置）
    try:
        from backend.app.services.llm_service import llm_service
        llm_service._init_client()
        logging.info("[OK] LLM service initialized with loaded configs")
    except Exception as e:
        logging.warning(f"[WARN] Failed to initialize LLM service: {e}")
    
    try:
        yield
    except asyncio.CancelledError:
        # 正常处理取消信号，避免显示错误堆栈
        logging.info("[INFO] Application shutdown requested")
    finally:
        # 关闭时清理资源
        logging.info("[INFO] Application shutdown complete")


app = FastAPI(
    title=settings.APP_NAME,
    description="""
## 剧本生成器 API

一个强大的剧本生成和管理系统，支持：
- 🎬 一句话生成完整剧本
- 🎞️ 自动划分分镜场景
- 👤 角色管理和角色提示词
- 🎨 生成多模型文生图提示词
- 🎥 生成图生视频提示词

### 支持的 LLM 提供商
- **OpenAI**: GPT-4o, GPT-4, GPT-3.5
- **火山引擎**: 豆包大模型 (Doubao-pro)
- **通义千问**: Qwen-Max, Qwen-Plus
- **智谱 AI**: GLM-4-Plus, GLM-4

### 支持的生图/视频模型
- **文生图**: Flux, Z-Image, Qwen-Image, Wan, Midjourney, Stable Diffusion
- **图生视频**: Runway, Pika, Kling, Wan Video
    """,
    version="1.0.0",
    lifespan=lifespan
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 添加 ResponseValidationError 异常处理器
@app.exception_handler(ResponseValidationError)
async def response_validation_exception_handler(request: Request, exc: ResponseValidationError):
    """处理响应验证错误"""
    errors = exc.errors()
    error_count = len(errors)
    logging.error(f"响应验证错误: {error_count} 个验证错误")
    
    # 记录前10个错误
    for i, err in enumerate(errors[:10]):
        logging.error(f"  验证错误 {i+1}: {err}")
    if error_count > 10:
        logging.error(f"  ... 还有 {error_count - 10} 个验证错误")
    
    # 返回错误信息
    return JSONResponse(
        status_code=500,
        content={
            "detail": f"响应数据验证失败: {error_count} 个验证错误",
            "errors": errors[:10]  # 只返回前10个错误
        }
    )

# 注册路由
app.include_router(scripts_router, prefix="/api")
app.include_router(chapters_router, prefix="/api")
app.include_router(episodes_router, prefix="/api")
app.include_router(scenes_router, prefix="/api")
app.include_router(prompt_generators_router, prefix="/api")
app.include_router(characters_router, prefix="/api")
app.include_router(llm_router, prefix="/api")
app.include_router(audio_router, prefix="/api")

# 挂载静态文件
# 使用统一的路径工具函数，确保 Docker 和本地环境路径一致
STATIC_DIR = ensure_static_dirs()
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def root():
    """API 根路径"""
    return {
        "name": settings.APP_NAME,
        "version": "1.0.0",
        "docs": "/docs",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}

@app.get("/api/health")
async def health_check_api():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG
    )
