from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, List
import os
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.services.llm_service import llm_service
from backend.app.services.config_service import config_service
from backend.app.models import get_db
from backend.config import settings

router = APIRouter(prefix="/llm", tags=["LLM 配置"])

# .env 文件路径
ENV_FILE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")


class LLMProviderInfo(BaseModel):
    """LLM 提供商信息"""
    id: str
    name: str
    description: str
    base_url: str
    configured: bool
    is_current: bool


class SwitchProviderRequest(BaseModel):
    """切换提供商请求"""
    provider: str


class LLMConfigRequest(BaseModel):
    """LLM 配置请求"""
    provider: str
    api_key: str
    base_url: Optional[str] = None
    model: Optional[str] = None


class LLMConfigResponse(BaseModel):
    """LLM 配置响应"""
    provider: str
    api_key_masked: str
    base_url: str
    model: str


class MiniMaxConfigRequest(BaseModel):
    """MiniMax 配置请求"""
    api_key: str
    group_id: Optional[str] = None


class MiniMaxConfigResponse(BaseModel):
    """MiniMax 配置响应"""
    api_key_masked: str
    has_api_key: bool
    group_id: str


class ImageModelConfigRequest(BaseModel):
    """图片模型配置请求"""
    api_key: Optional[str] = None
    access_key: Optional[str] = None
    secret_key: Optional[str] = None
    api_url: Optional[str] = None
    model_name: Optional[str] = None


class ImageModelConfigResponse(BaseModel):
    """图片模型配置响应"""
    model: str
    api_key_masked: Optional[str] = None
    access_key_masked: Optional[str] = None
    has_api_key: bool
    has_credentials: bool
    api_url: Optional[str] = None
    model_name: Optional[str] = None


@router.get("/providers")
async def list_providers() -> List[LLMProviderInfo]:
    """获取支持的 LLM 提供商列表"""
    providers = [
        {
            "id": "openai",
            "name": "OpenAI",
            "description": "OpenAI GPT 系列模型 (GPT-4o, GPT-4, GPT-3.5)",
            "base_url": settings.OPENAI_BASE_URL or "https://api.openai.com/v1",
            "configured": bool(settings.OPENAI_API_KEY),
            "is_current": settings.LLM_PROVIDER == "openai"
        },
        {
            "id": "volcengine",
            "name": "火山引擎（豆包）",
            "description": "字节跳动豆包大模型，支持 Doubao-pro 等",
            "base_url": settings.VOLCENGINE_BASE_URL,
            "configured": bool(settings.VOLCENGINE_API_KEY),
            "is_current": settings.LLM_PROVIDER == "volcengine"
        },
        {
            "id": "qwen",
            "name": "通义千问",
            "description": "阿里云通义千问大模型 (Qwen-Max, Qwen-Plus)",
            "base_url": settings.QWEN_BASE_URL,
            "configured": bool(settings.QWEN_API_KEY),
            "is_current": settings.LLM_PROVIDER == "qwen"
        },
        {
            "id": "zhipu",
            "name": "智谱 AI",
            "description": "智谱 GLM 系列模型 (GLM-4-Plus, GLM-4)",
            "base_url": settings.ZHIPU_BASE_URL,
            "configured": bool(settings.ZHIPU_API_KEY),
            "is_current": settings.LLM_PROVIDER == "zhipu"
        },
        {
            "id": "openrouter",
            "name": "OpenRouter",
            "description": "OpenRouter 统一 API - 支持 Claude, Gemini, Llama 等多种模型",
            "base_url": settings.OPENROUTER_BASE_URL,
            "configured": bool(settings.OPENROUTER_API_KEY),
            "is_current": settings.LLM_PROVIDER == "openrouter"
        },
    ]
    return providers


@router.get("/current")
async def get_current_provider():
    """获取当前使用的 LLM 提供商"""
    return llm_service.get_current_provider()


@router.post("/switch")
async def switch_provider(request: SwitchProviderRequest):
    """切换 LLM 提供商"""
    provider = request.provider.lower()
    
    if provider not in llm_service.SUPPORTED_PROVIDERS:
        raise HTTPException(
            status_code=400, 
            detail=f"不支持的提供商: {provider}。支持: {llm_service.SUPPORTED_PROVIDERS}"
        )
    
    # 检查是否已配置
    llm_config = {
        "openai": settings.OPENAI_API_KEY,
        "volcengine": settings.VOLCENGINE_API_KEY,
        "qwen": settings.QWEN_API_KEY,
        "zhipu": settings.ZHIPU_API_KEY,
        "openrouter": settings.OPENROUTER_API_KEY,
    }
    
    if not llm_config.get(provider):
        raise HTTPException(
            status_code=400,
            detail=f"{provider} 未配置 API Key，请在 .env 文件中配置"
        )
    
    success = llm_service.switch_provider(provider)
    if not success:
        raise HTTPException(status_code=500, detail="切换失败")
    
    return {
        "message": f"已切换到 {provider}",
        "current": llm_service.get_current_provider()
    }


@router.post("/test")
async def test_connection():
    """测试当前 LLM 连接"""
    if not llm_service.client:
        return {
            "success": False,
            "message": "LLM 客户端未初始化，请检查 API Key 配置"
        }
    
    try:
        response = await llm_service.client.chat.completions.create(
            model=llm_service.model,
            messages=[
                {"role": "user", "content": "你好，请回复'连接成功'"}
            ],
            max_tokens=50
        )
        return {
            "success": True,
            "message": "连接测试成功",
            "provider": llm_service.provider,
            "model": llm_service.model,
            "response": response.choices[0].message.content
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"连接测试失败: {str(e)}",
            "provider": llm_service.provider,
            "model": llm_service.model
        }




def _read_env_file() -> dict:
    """读取 .env 文件"""
    env_vars = {}
    if os.path.exists(ENV_FILE_PATH):
        with open(ENV_FILE_PATH, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    env_vars[key.strip()] = value.strip()
    return env_vars


def _write_env_file(env_vars: dict):
    """写入 .env 文件"""
    lines = []
    for key, value in env_vars.items():
        lines.append(f"{key}={value}")
    with open(ENV_FILE_PATH, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')


def _mask_api_key(api_key: str) -> str:
    """隐藏 API Key 中间部分"""
    if not api_key or len(api_key) < 8:
        return "***"
    return api_key[:4] + "*" * (len(api_key) - 8) + api_key[-4:]


@router.get("/config/{provider}")
async def get_provider_config(provider: str):
    """获取指定提供商的配置"""
    provider = provider.lower()
    
    provider_configs = {
        "openai": {
            "api_key": settings.OPENAI_API_KEY,
            "base_url": settings.OPENAI_BASE_URL,
            "model": settings.OPENAI_MODEL,
        },
        "volcengine": {
            "api_key": settings.VOLCENGINE_API_KEY,
            "base_url": settings.VOLCENGINE_BASE_URL,
            "model": settings.VOLCENGINE_MODEL,
        },
        "qwen": {
            "api_key": settings.QWEN_API_KEY,
            "base_url": settings.QWEN_BASE_URL,
            "model": settings.QWEN_MODEL,
        },
        "zhipu": {
            "api_key": settings.ZHIPU_API_KEY,
            "base_url": settings.ZHIPU_BASE_URL,
            "model": settings.ZHIPU_MODEL,
        },
        "openrouter": {
            "api_key": settings.OPENROUTER_API_KEY,
            "base_url": settings.OPENROUTER_BASE_URL,
            "model": settings.OPENROUTER_MODEL,
        },
    }
    
    if provider not in provider_configs:
        raise HTTPException(status_code=400, detail=f"不支持的提供商: {provider}")
    
    config = provider_configs[provider]
    return {
        "provider": provider,
        "api_key_masked": _mask_api_key(config["api_key"] or ""),
        "has_api_key": bool(config["api_key"]),
        "base_url": config["base_url"] or "",
        "model": config["model"] or "",
    }


@router.post("/config")
async def save_provider_config(request: LLMConfigRequest, db: AsyncSession = Depends(get_db)):
    """保存提供商配置"""
    provider = request.provider.lower()
    
    if provider not in llm_service.SUPPORTED_PROVIDERS:
        raise HTTPException(status_code=400, detail=f"不支持的提供商: {provider}")
    
    # 读取现有的 .env 文件
    env_vars = _read_env_file()
    
    # 配置映射
    config_mapping = {
        "openai": {
            "api_key": "OPENAI_API_KEY",
            "base_url": "OPENAI_BASE_URL",
            "model": "OPENAI_MODEL",
            "default_base_url": "https://api.openai.com/v1",
            "default_model": "gpt-4o",
        },
        "volcengine": {
            "api_key": "VOLCENGINE_API_KEY",
            "base_url": "VOLCENGINE_BASE_URL",
            "model": "VOLCENGINE_MODEL",
            "default_base_url": "https://ark.cn-beijing.volces.com/api/v3",
            "default_model": "ep-xxxxxxxx-xxxxx",
        },
        "qwen": {
            "api_key": "QWEN_API_KEY",
            "base_url": "QWEN_BASE_URL",
            "model": "QWEN_MODEL",
            "default_base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "default_model": "qwen-max",
        },
        "zhipu": {
            "api_key": "ZHIPU_API_KEY",
            "base_url": "ZHIPU_BASE_URL",
            "model": "ZHIPU_MODEL",
            "default_base_url": "https://open.bigmodel.cn/api/paas/v4",
            "default_model": "glm-4-plus",
        },
        "openrouter": {
            "api_key": "OPENROUTER_API_KEY",
            "base_url": "OPENROUTER_BASE_URL",
            "model": "OPENROUTER_MODEL",
            "default_base_url": "https://openrouter.ai/api/v1",
            "default_model": "anthropic/claude-3.5-sonnet",
        },
    }
    
    mapping = config_mapping[provider]
    
    # 更新配置
    env_vars[mapping["api_key"]] = request.api_key
    env_vars[mapping["base_url"]] = request.base_url or mapping["default_base_url"]
    env_vars[mapping["model"]] = request.model or mapping["default_model"]
    env_vars["LLM_PROVIDER"] = provider
    
    # 写入 .env 文件
    _write_env_file(env_vars)
    
    # 同时保存到数据库
    await config_service.set_config(db, mapping["api_key"], request.api_key, category="llm", description=f"{provider} API Key")
    await config_service.set_config(db, mapping["base_url"], request.base_url or mapping["default_base_url"], category="llm", description=f"{provider} Base URL")
    await config_service.set_config(db, mapping["model"], request.model or mapping["default_model"], category="llm", description=f"{provider} Model")
    await config_service.set_config(db, "LLM_PROVIDER", provider, category="llm", description="当前使用的 LLM 提供商")
    
    # 更新运行时设置
    setattr(settings, mapping["api_key"], request.api_key)
    setattr(settings, mapping["base_url"], request.base_url or mapping["default_base_url"])
    setattr(settings, mapping["model"], request.model or mapping["default_model"])
    settings.LLM_PROVIDER = provider
    
    # 重新初始化 LLM 客户端
    llm_service._init_client()
    
    return {
        "success": True,
        "message": f"{provider} 配置已保存并生效",
        "provider": provider,
        "current": llm_service.get_current_provider()
    }


@router.get("/config-all")
async def get_all_configs():
    """获取所有提供商的配置状态"""
    configs = {}
    for provider in llm_service.SUPPORTED_PROVIDERS:
        provider_configs = {
            "openai": {
                "api_key": settings.OPENAI_API_KEY,
                "base_url": settings.OPENAI_BASE_URL,
                "model": settings.OPENAI_MODEL,
            },
            "volcengine": {
                "api_key": settings.VOLCENGINE_API_KEY,
                "base_url": settings.VOLCENGINE_BASE_URL,
                "model": settings.VOLCENGINE_MODEL,
            },
            "qwen": {
                "api_key": settings.QWEN_API_KEY,
                "base_url": settings.QWEN_BASE_URL,
                "model": settings.QWEN_MODEL,
            },
            "zhipu": {
                "api_key": settings.ZHIPU_API_KEY,
                "base_url": settings.ZHIPU_BASE_URL,
                "model": settings.ZHIPU_MODEL,
            },
            "openrouter": {
                "api_key": settings.OPENROUTER_API_KEY,
                "base_url": settings.OPENROUTER_BASE_URL,
                "model": settings.OPENROUTER_MODEL,
            },
        }
        
        config = provider_configs.get(provider, {})
        configs[provider] = {
            "has_api_key": bool(config.get("api_key")),
            "api_key_masked": _mask_api_key(config.get("api_key") or ""),
            "base_url": config.get("base_url") or "",
            "model": config.get("model") or "",
        }
    
    return {
        "current_provider": settings.LLM_PROVIDER,
        "configs": configs
    }


@router.get("/minimax/config", response_model=MiniMaxConfigResponse)
async def get_minimax_config():
    """获取 MiniMax 配置（用于语音生成）"""
    return {
        "api_key_masked": _mask_api_key(settings.MINIMAX_API_KEY or ""),
        "has_api_key": bool(settings.MINIMAX_API_KEY),
        "group_id": settings.MINIMAX_GROUP_ID or "",
    }


@router.post("/minimax/config")
async def save_minimax_config(request: MiniMaxConfigRequest, db: AsyncSession = Depends(get_db)):
    """保存 MiniMax 配置（用于语音生成）"""
    # 读取现有的 .env 文件
    env_vars = _read_env_file()
    
    # 更新配置
    env_vars["MINIMAX_API_KEY"] = request.api_key
    # group_id: 如果提供了就使用，如果为None则保留原有值，如果为空字符串则清空
    if request.group_id is not None:
        env_vars["MINIMAX_GROUP_ID"] = request.group_id
    elif "MINIMAX_GROUP_ID" not in env_vars:
        env_vars["MINIMAX_GROUP_ID"] = ""
    
    # 写入 .env 文件
    _write_env_file(env_vars)
    
    # 同时保存到数据库
    await config_service.set_config(db, "MINIMAX_API_KEY", request.api_key, category="llm", description="MiniMax API Key")
    if request.group_id is not None:
        await config_service.set_config(db, "MINIMAX_GROUP_ID", request.group_id, category="llm", description="MiniMax Group ID")
    
    # 更新运行时设置
    settings.MINIMAX_API_KEY = request.api_key
    if request.group_id is not None:
        settings.MINIMAX_GROUP_ID = request.group_id if request.group_id else None
    
    return {
        "success": True,
        "message": "MiniMax 配置已保存",
    }


class ImageModelConfigRequest(BaseModel):
    """图片模型配置请求"""
    api_key: Optional[str] = None  # API Key（用于其他模型）
    access_key: Optional[str] = None  # Access Key (AK)（用于即梦）
    secret_key: Optional[str] = None  # Secret Key (SK)（用于即梦）
    api_url: Optional[str] = None
    model_name: Optional[str] = None  # 模型名称（仅即梦需要）


class ImageModelConfigResponse(BaseModel):
    """图片模型配置响应"""
    model: str
    api_key_masked: Optional[str] = None  # API Key（用于其他模型）
    access_key_masked: Optional[str] = None  # Access Key (AK)（用于即梦）
    has_api_key: bool
    has_credentials: bool  # 是否有认证信息（API Key 或 AK/SK）
    api_url: str
    model_name: Optional[str] = None  # 模型名称（仅即梦需要）


class VideoModelConfigRequest(BaseModel):
    """视频模型配置请求"""
    api_key: str
    api_url: Optional[str] = None


class VideoModelConfigResponse(BaseModel):
    """视频模型配置响应"""
    model: str
    api_key_masked: str
    has_api_key: bool
    api_url: str


@router.get("/image-model/{model}", response_model=ImageModelConfigResponse)
async def get_image_model_config(model: str):
    """获取图片模型配置"""
    model = model.lower()
    
    model_configs = {
        "flux": {
            "api_key": settings.FLUX_API_KEY,
            "api_url": settings.FLUX_API_URL or "https://api.flux.com/v1/images/generations",
        },
        "midjourney": {
            "api_key": settings.MIDJOURNEY_API_KEY,
            "api_url": settings.MIDJOURNEY_API_URL or "",
        },
        "kling": {
            "api_key": settings.KLING_API_KEY,
            "api_url": settings.KLING_API_URL or "https://api.klingai.com/v1/images/generate",
        },
        "jimo": {
            "api_key": settings.JIMO_API_KEY,
            "access_key": settings.JIMO_ACCESS_KEY,
            "secret_key": settings.JIMO_SECRET_KEY,
            "api_url": settings.JIMO_API_URL or "",
            "model_name": settings.JIMO_MODEL or "",
        },
    }
    
    if model not in model_configs:
        raise HTTPException(status_code=400, detail=f"不支持的图片模型: {model}")
    
    config = model_configs[model]
    
    # 即梦可以使用API Key (Bearer Token) 或 AK/SK
    if model == "jimo":
        has_ak_sk = bool(config.get("access_key") and config.get("secret_key"))
        has_api_key = bool(config.get("api_key"))
        return {
            "model": model,
            "api_key_masked": _mask_api_key(config.get("api_key") or ""),
            "access_key_masked": _mask_api_key(config.get("access_key") or ""),
            "has_api_key": has_api_key,
            "has_credentials": has_api_key or has_ak_sk,
            "api_url": config["api_url"] or "",
            "model_name": config.get("model_name") or "",
        }
    else:
        return {
            "model": model,
            "api_key_masked": _mask_api_key(config["api_key"] or ""),
            "has_api_key": bool(config["api_key"]),
            "has_credentials": bool(config["api_key"]),
            "api_url": config["api_url"] or "",
            "model_name": config.get("model_name") or "",
        }


@router.post("/image-model/{model}")
async def save_image_model_config(model: str, request: ImageModelConfigRequest, db: AsyncSession = Depends(get_db)):
    """保存图片模型配置"""
    model = model.lower()
    
    model_mapping = {
        "flux": {
            "api_key": "FLUX_API_KEY",
            "api_url": "FLUX_API_URL",
            "default_api_url": "https://api.flux.com/v1/images/generations",
            "require_api_url": False,
        },
        "midjourney": {
            "api_key": "MIDJOURNEY_API_KEY",
            "api_url": "MIDJOURNEY_API_URL",
            "default_api_url": "",
            "require_api_url": False,
        },
        "kling": {
            "api_key": "KLING_API_KEY",
            "api_url": "KLING_API_URL",
            "default_api_url": "https://api.klingai.com/v1/images/generate",
            "require_api_url": False,
        },
        "jimo": {
            "api_key": "JIMO_API_KEY",
            "access_key": "JIMO_ACCESS_KEY",
            "secret_key": "JIMO_SECRET_KEY",
            "api_url": "JIMO_API_URL",
            "model": "JIMO_MODEL",
            "default_api_url": "",
            "require_api_url": True,  # 即梦需要配置API URL（接入点）
            "require_model": True,  # 即梦需要配置模型名称
            "require_ak_sk": False,  # 不强制要求AK/SK，也可以用API Key
        },
    }
    
    if model not in model_mapping:
        raise HTTPException(status_code=400, detail=f"不支持的图片模型: {model}")
    
    mapping = model_mapping[model]
    
    # 即梦配置处理 (支持 API Key 或 AK/SK)
    if model == "jimo":
        api_key = request.api_key.strip() if request.api_key else ""
        access_key = request.access_key.strip() if request.access_key else ""
        secret_key = request.secret_key.strip() if request.secret_key else ""
        api_url = request.api_url.strip() if request.api_url else ""
        model_name = request.model_name.strip() if request.model_name else ""
        
        # 验证必填项
        if not api_url:
            raise HTTPException(status_code=400, detail="即梦需要配置API URL（接入点）")
        if not model_name:
            raise HTTPException(status_code=400, detail="即梦需要配置模型名称")
            
        # 验证认证信息 (API Key 或 AK/SK 至少有一个)
        if not api_key and not (access_key and secret_key):
             raise HTTPException(status_code=400, detail="即梦需要配置 API Key 或 Access Key/Secret Key")

        # 读取现有的 .env 文件
        env_vars = _read_env_file()
        
        # 更新配置
        if api_key:
            env_vars[mapping["api_key"]] = api_key
            setattr(settings, mapping["api_key"], api_key)
            await config_service.set_config(db, mapping["api_key"], api_key, category="image_model", description=f"{model} API Key")
            
        if access_key:
            env_vars[mapping["access_key"]] = access_key
            setattr(settings, mapping["access_key"], access_key)
            await config_service.set_config(db, mapping["access_key"], access_key, category="image_model", description=f"{model} Access Key")
            
        if secret_key:
            env_vars[mapping["secret_key"]] = secret_key
            setattr(settings, mapping["secret_key"], secret_key)
            await config_service.set_config(db, mapping["secret_key"], secret_key, category="image_model", description=f"{model} Secret Key")
            
        env_vars[mapping["api_url"]] = api_url
        env_vars[mapping["model"]] = model_name
        
        # 写入 .env 文件
        _write_env_file(env_vars)
        
        # 保存到数据库
        await config_service.set_config(db, mapping["api_url"], api_url, category="image_model", description=f"{model} API URL")
        await config_service.set_config(db, mapping["model"], model_name, category="image_model", description=f"{model} Model")
        
        # 更新运行时设置
        setattr(settings, mapping["api_url"], api_url)
        setattr(settings, mapping["model"], model_name)
    else:
        # 其他模型使用API Key
        if not request.api_key:
            raise HTTPException(status_code=400, detail="需要配置API Key")
        
        # 读取现有的 .env 文件
        env_vars = _read_env_file()
        
        # 更新配置
        env_vars[mapping["api_key"]] = request.api_key
        env_vars[mapping["api_url"]] = request.api_url or mapping["default_api_url"]
        
        # 写入 .env 文件
        _write_env_file(env_vars)
        
        # 保存到数据库
        await config_service.set_config(db, mapping["api_key"], request.api_key, category="image_model", description=f"{model} API Key")
        await config_service.set_config(db, mapping["api_url"], request.api_url or mapping["default_api_url"], category="image_model", description=f"{model} API URL")
        
        # 更新运行时设置
        setattr(settings, mapping["api_key"], request.api_key)
        setattr(settings, mapping["api_url"], request.api_url or mapping["default_api_url"])
    
    return {
        "success": True,
        "message": f"{model.upper()} 图片模型配置已保存",
    }


@router.get("/video-model/{model}", response_model=VideoModelConfigResponse)
async def get_video_model_config(model: str):
    """获取视频模型配置"""
    model = model.lower()
    
    model_configs = {
        "runway": {
            "api_key": settings.RUNWAY_API_KEY,
            "api_url": settings.RUNWAY_API_URL or "https://api.runwayml.com/v1",
        },
        "pika": {
            "api_key": settings.PIKA_API_KEY,
            "api_url": settings.PIKA_API_URL or "",
        },
        "kling-video": {
            "api_key": settings.KLING_VIDEO_API_KEY,
            "api_url": settings.KLING_VIDEO_API_URL or "https://api.klingai.com/v1/videos/generate",
        },
    }
    
    if model not in model_configs:
        raise HTTPException(status_code=400, detail=f"不支持的视频模型: {model}")
    
    config = model_configs[model]
    return {
        "model": model,
        "api_key_masked": _mask_api_key(config["api_key"] or ""),
        "has_api_key": bool(config["api_key"]),
        "api_url": config["api_url"] or "",
    }


@router.post("/video-model/{model}")
async def save_video_model_config(model: str, request: VideoModelConfigRequest, db: AsyncSession = Depends(get_db)):
    """保存视频模型配置"""
    model = model.lower()
    
    model_mapping = {
        "runway": {
            "api_key": "RUNWAY_API_KEY",
            "api_url": "RUNWAY_API_URL",
            "default_api_url": "https://api.runwayml.com/v1",
        },
        "pika": {
            "api_key": "PIKA_API_KEY",
            "api_url": "PIKA_API_URL",
            "default_api_url": "",
        },
        "kling-video": {
            "api_key": "KLING_VIDEO_API_KEY",
            "api_url": "KLING_VIDEO_API_URL",
            "default_api_url": "https://api.klingai.com/v1/videos/generate",
        },
    }
    
    if model not in model_mapping:
        raise HTTPException(status_code=400, detail=f"不支持的视频模型: {model}")
    
    mapping = model_mapping[model]
    
    # 读取现有的 .env 文件
    env_vars = _read_env_file()
    
    # 更新配置
    env_vars[mapping["api_key"]] = request.api_key
    env_vars[mapping["api_url"]] = request.api_url or mapping["default_api_url"]
    
    # 写入 .env 文件
    _write_env_file(env_vars)
    
    # 保存到数据库
    await config_service.set_config(db, mapping["api_key"], request.api_key, category="video_model", description=f"{model} API Key")
    await config_service.set_config(db, mapping["api_url"], request.api_url or mapping["default_api_url"], category="video_model", description=f"{model} API URL")
    
    # 更新运行时设置
    setattr(settings, mapping["api_key"], request.api_key)
    setattr(settings, mapping["api_url"], request.api_url or mapping["default_api_url"])
    
    return {
        "success": True,
        "message": f"{model.upper()} 视频模型配置已保存",
    }


@router.get("/configured-image-models")
async def get_configured_image_models():
    """获取已配置的图片模型列表"""
    image_models = {
        "flux": {
            "name": "Flux",
            "api_key": settings.FLUX_API_KEY,
        },
        "midjourney": {
            "name": "Midjourney",
            "api_key": settings.MIDJOURNEY_API_KEY,
        },
        "kling": {
            "name": "可灵 (Kling)",
            "api_key": settings.KLING_API_KEY,
        },
        "jimo": {
            "name": "即梦 (Jimo)",
            "api_key": settings.JIMO_API_KEY,
            "access_key": settings.JIMO_ACCESS_KEY,
            "secret_key": settings.JIMO_SECRET_KEY,
        },
    }
    
    configured_models = []
    for model_id, model_info in image_models.items():
        # 即梦支持两种认证方式：API Key 或 AK/SK
        if model_id == "jimo":
            has_api_key = bool(model_info.get("api_key"))
            has_ak_sk = bool(model_info.get("access_key") and model_info.get("secret_key"))
            if has_api_key or has_ak_sk:
                configured_models.append({
                    "id": model_id,
                    "name": model_info["name"],
                })
        else:
            if model_info.get("api_key"):
                configured_models.append({
                    "id": model_id,
                    "name": model_info["name"],
                })
    
    return {
        "models": configured_models
    }


@router.get("/configured-video-models")
async def get_configured_video_models():
    """获取已配置的视频模型列表"""
    video_models = {
        "runway": {
            "name": "Runway",
            "api_key": settings.RUNWAY_API_KEY,
        },
        "pika": {
            "name": "Pika",
            "api_key": settings.PIKA_API_KEY,
        },
        "kling-video": {
            "name": "可灵视频 (Kling Video)",
            "api_key": settings.KLING_VIDEO_API_KEY,
        },
    }
    
    configured_models = []
    for model_id, model_info in video_models.items():
        if model_info["api_key"]:
            configured_models.append({
                "id": model_id,
                "name": model_info["name"],
            })
    
    return {
        "models": configured_models
    }

