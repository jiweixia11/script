from pydantic_settings import BaseSettings
from typing import Optional, Literal
import os
from pathlib import Path

# 获取项目根目录（backend 的父目录）
# 在 Docker 中：__file__ = /app/backend/config.py, parent = /app/backend, parent.parent = /app
# 在本地：__file__ = .../ScriptProject/backend/config.py, parent = backend/, parent.parent = ScriptProject/
PROJECT_ROOT = Path(__file__).parent.parent.resolve()

# 数据目录路径逻辑：
# 1. 优先使用环境变量 DATA_DIR
# 2. 否则使用项目根目录的 data 子目录
_DATA_DIR_ENV = os.getenv("DATA_DIR")
if _DATA_DIR_ENV:
    DATA_DIR = Path(_DATA_DIR_ENV)
else:
    DATA_DIR = PROJECT_ROOT / "data"

# 确保数据目录存在
DATA_DIR.mkdir(parents=True, exist_ok=True)

# 构建数据库URL - 使用绝对路径
_DB_PATH = (DATA_DIR / "script_generator.db").as_posix()
_DATABASE_URL = f"sqlite+aiosqlite:///{_DB_PATH}"


class Settings(BaseSettings):
    """应用配置"""
    
    # 数据库配置
    # 使用项目根目录的绝对路径，避免在不同目录运行时创建不同的数据库
    DATABASE_URL: str = _DATABASE_URL
    
    # 当前使用的 LLM 提供商: openai, volcengine, qwen, zhipu, openrouter
    LLM_PROVIDER: str = "openai"
    
    # OpenAI 配置
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_BASE_URL: Optional[str] = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o"
    
    # 火山引擎（豆包）配置
    VOLCENGINE_API_KEY: Optional[str] = None
    VOLCENGINE_BASE_URL: str = "https://ark.cn-beijing.volces.com/api/v3"
    VOLCENGINE_MODEL: str = "ep-xxxxxxxx-xxxxx"  # 替换为你的 endpoint_id
    
    # 通义千问配置
    QWEN_API_KEY: Optional[str] = None
    QWEN_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    QWEN_MODEL: str = "qwen-max"
    
    # 智谱 AI 配置
    ZHIPU_API_KEY: Optional[str] = None
    ZHIPU_BASE_URL: str = "https://open.bigmodel.cn/api/paas/v4"
    ZHIPU_MODEL: str = "glm-4-plus"
    
    # OpenRouter 配置
    OPENROUTER_API_KEY: Optional[str] = None
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_MODEL: str = "anthropic/claude-3.5-sonnet"

    # MiniMax 配置 (语音生成)
    MINIMAX_API_KEY: Optional[str] = None
    MINIMAX_GROUP_ID: Optional[str] = None
    
    # TTS 提供商选择: "edge", "minimax", "baidu", "aliyun", "tencent"
    TTS_PROVIDER: str = "edge"
    
    # 百度语音合成配置 (支持情感参数)
    BAIDU_TTS_API_KEY: Optional[str] = None
    BAIDU_TTS_SECRET_KEY: Optional[str] = None
    BAIDU_TTS_APP_ID: Optional[str] = None
    
    # 阿里云语音合成配置 (支持情感参数)
    ALIYUN_TTS_ACCESS_KEY_ID: Optional[str] = None
    ALIYUN_TTS_ACCESS_KEY_SECRET: Optional[str] = None
    ALIYUN_TTS_APP_KEY: Optional[str] = None
    
    # 腾讯云语音合成配置 (支持情感参数)
    TENCENT_TTS_SECRET_ID: Optional[str] = None
    TENCENT_TTS_SECRET_KEY: Optional[str] = None
    TENCENT_TTS_APP_ID: Optional[str] = None  # 改为字符串类型，避免验证错误
    
    # 图片生成 API 配置
    # Flux 配置
    FLUX_API_KEY: Optional[str] = None
    FLUX_API_URL: Optional[str] = "https://api.flux.com/v1/images/generations"
    
    # Midjourney 配置
    MIDJOURNEY_API_KEY: Optional[str] = None
    MIDJOURNEY_API_URL: Optional[str] = None
    
    # 可灵 (Kling) 配置
    KLING_API_KEY: Optional[str] = None
    KLING_API_URL: Optional[str] = "https://api.klingai.com/v1/images/generate"
    
    # 即梦 (Jimo) 配置
    JIMO_API_KEY: Optional[str] = None  # 即梦 API Key (Bearer Token)
    JIMO_ACCESS_KEY: Optional[str] = None  # 即梦 Access Key (AK)
    JIMO_SECRET_KEY: Optional[str] = None  # 即梦 Secret Key (SK)
    JIMO_API_URL: Optional[str] = "https://ark-cn-beijing.bytedance.net/api/v3/images/generations"  # 即梦 API 接入点
    JIMO_MODEL: Optional[str] = None  # 即梦模型名称
    
    # 视频生成 API 配置
    # Runway 配置
    RUNWAY_API_KEY: Optional[str] = None
    RUNWAY_API_URL: Optional[str] = "https://api.runwayml.com/v1"
    
    # Pika 配置
    PIKA_API_KEY: Optional[str] = None
    PIKA_API_URL: Optional[str] = None
    
    # 可灵视频 (Kling Video) 配置
    KLING_VIDEO_API_KEY: Optional[str] = None
    KLING_VIDEO_API_URL: Optional[str] = "https://api.klingai.com/v1/videos/generate"
    
    # 应用配置
    APP_NAME: str = "剧本生成器"
    DEBUG: bool = True
    
    # 对外可访问的后端基础地址，用于将 /static/... 相对路径转换为绝对URL
    # 例如: https://your-domain.com 或 http://localhost:8000
    PUBLIC_BASE_URL: Optional[str] = None
    
    class Config:
        env_file = ".env"
        extra = "allow"
    
    def get_llm_config(self) -> dict:
        """获取当前 LLM 提供商的配置"""
        provider = self.LLM_PROVIDER.lower()
        
        configs = {
            "openai": {
                "api_key": self.OPENAI_API_KEY,
                "base_url": self.OPENAI_BASE_URL,
                "model": self.OPENAI_MODEL,
            },
            "volcengine": {
                "api_key": self.VOLCENGINE_API_KEY,
                "base_url": self.VOLCENGINE_BASE_URL,
                "model": self.VOLCENGINE_MODEL,
            },
            "qwen": {
                "api_key": self.QWEN_API_KEY,
                "base_url": self.QWEN_BASE_URL,
                "model": self.QWEN_MODEL,
            },
            "zhipu": {
                "api_key": self.ZHIPU_API_KEY,
                "base_url": self.ZHIPU_BASE_URL,
                "model": self.ZHIPU_MODEL,
            },
            "openrouter": {
                "api_key": self.OPENROUTER_API_KEY,
                "base_url": self.OPENROUTER_BASE_URL,
                "model": self.OPENROUTER_MODEL,
            },
        }
        
        return configs.get(provider, configs["openai"])


settings = Settings()
