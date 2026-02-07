"""配置服务 - 管理系统配置的持久化"""
from typing import Optional, Dict, Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.models.config import Config
from backend.config import settings
import logging

logger = logging.getLogger(__name__)


class ConfigService:
    """配置服务类"""
    
    @staticmethod
    async def get_config(db: AsyncSession, key: str) -> Optional[str]:
        """
        获取配置值
        
        Args:
            db: 数据库会话
            key: 配置键
            
        Returns:
            配置值，如果不存在返回 None
        """
        stmt = select(Config).where(Config.key == key)
        result = await db.execute(stmt)
        config = result.scalar_one_or_none()
        return config.value if config else None
    
    @staticmethod
    async def set_config(
        db: AsyncSession,
        key: str,
        value: Optional[str],
        category: str = "general",
        description: Optional[str] = None
    ):
        """
        设置配置值（如果存在则更新，否则创建）
        
        Args:
            db: 数据库会话
            key: 配置键
            value: 配置值
            category: 配置分类
            description: 配置描述
        """
        stmt = select(Config).where(Config.key == key)
        result = await db.execute(stmt)
        config = result.scalar_one_or_none()
        
        if config:
            # 更新现有配置
            config.value = value
            if description:
                config.description = description
        else:
            # 创建新配置
            config = Config(
                key=key,
                value=value,
                category=category,
                description=description
            )
            db.add(config)
        
        await db.commit()
        logger.info(f"[CONFIG] Set {key} = {value[:20] if value and len(value) > 20 else value}...")
    
    @staticmethod
    async def get_all_configs(db: AsyncSession, category: Optional[str] = None) -> Dict[str, str]:
        """
        获取所有配置
        
        Args:
            db: 数据库会话
            category: 可选的分类筛选
            
        Returns:
            配置字典 {key: value}
        """
        if category:
            stmt = select(Config).where(Config.category == category)
        else:
            stmt = select(Config)
        
        result = await db.execute(stmt)
        configs = result.scalars().all()
        
        return {config.key: config.value for config in configs if config.value is not None}
    
    @staticmethod
    async def delete_config(db: AsyncSession, key: str):
        """
        删除配置
        
        Args:
            db: 数据库会话
            key: 配置键
        """
        stmt = select(Config).where(Config.key == key)
        result = await db.execute(stmt)
        config = result.scalar_one_or_none()
        
        if config:
            await db.delete(config)
            await db.commit()
            logger.info(f"[CONFIG] Deleted {key}")
    
    @staticmethod
    async def load_llm_configs_to_settings(db: AsyncSession):
        """
        从数据库加载 LLM 配置到 settings 对象
        
        Args:
            db: 数据库会话
        """
        try:
            # 获取所有 LLM 相关配置
            configs = await ConfigService.get_all_configs(db, category="llm")
            
            # 映射配置键到 settings 属性
            config_mapping = {
                "LLM_PROVIDER": "LLM_PROVIDER",
                "OPENAI_API_KEY": "OPENAI_API_KEY",
                "OPENAI_BASE_URL": "OPENAI_BASE_URL",
                "OPENAI_MODEL": "OPENAI_MODEL",
                "VOLCENGINE_API_KEY": "VOLCENGINE_API_KEY",
                "VOLCENGINE_BASE_URL": "VOLCENGINE_BASE_URL",
                "VOLCENGINE_MODEL": "VOLCENGINE_MODEL",
                "QWEN_API_KEY": "QWEN_API_KEY",
                "QWEN_BASE_URL": "QWEN_BASE_URL",
                "QWEN_MODEL": "QWEN_MODEL",
                "ZHIPU_API_KEY": "ZHIPU_API_KEY",
                "ZHIPU_BASE_URL": "ZHIPU_BASE_URL",
                "ZHIPU_MODEL": "ZHIPU_MODEL",
                "OPENROUTER_API_KEY": "OPENROUTER_API_KEY",
                "OPENROUTER_BASE_URL": "OPENROUTER_BASE_URL",
                "OPENROUTER_MODEL": "OPENROUTER_MODEL",
                "MINIMAX_API_KEY": "MINIMAX_API_KEY",
                "MINIMAX_GROUP_ID": "MINIMAX_GROUP_ID",
            }
            
            # 更新 settings 对象
            loaded_count = 0
            for db_key, setting_key in config_mapping.items():
                if db_key in configs:
                    setattr(settings, setting_key, configs[db_key])
                    loaded_count += 1
            
            if loaded_count > 0:
                logger.info(f"[CONFIG] Loaded {loaded_count} LLM configs from database")
            
            return loaded_count > 0
        except Exception as e:
            logger.error(f"[CONFIG] Error loading LLM configs: {e}", exc_info=True)
            return False
    
    @staticmethod
    async def load_image_model_configs_to_settings(db: AsyncSession):
        """
        从数据库加载图片模型配置到 settings 对象
        
        Args:
            db: 数据库会话
        """
        try:
            # 获取所有图片模型相关配置
            configs = await ConfigService.get_all_configs(db, category="image_model")
            
            # 映射配置键到 settings 属性
            config_mapping = {
                "FLUX_API_KEY": "FLUX_API_KEY",
                "FLUX_API_URL": "FLUX_API_URL",
                "MIDJOURNEY_API_KEY": "MIDJOURNEY_API_KEY",
                "MIDJOURNEY_API_URL": "MIDJOURNEY_API_URL",
                "KLING_API_KEY": "KLING_API_KEY",
                "KLING_API_URL": "KLING_API_URL",
                "JIMO_API_KEY": "JIMO_API_KEY",
                "JIMO_ACCESS_KEY": "JIMO_ACCESS_KEY",
                "JIMO_SECRET_KEY": "JIMO_SECRET_KEY",
                "JIMO_API_URL": "JIMO_API_URL",
                "JIMO_MODEL": "JIMO_MODEL",
            }
            
            # 更新 settings 对象
            loaded_count = 0
            for db_key, setting_key in config_mapping.items():
                if db_key in configs:
                    setattr(settings, setting_key, configs[db_key])
                    loaded_count += 1
            
            if loaded_count > 0:
                logger.info(f"[CONFIG] Loaded {loaded_count} image model configs from database")
            
            return loaded_count > 0
        except Exception as e:
            logger.error(f"[CONFIG] Error loading image model configs: {e}", exc_info=True)
            return False
    
    @staticmethod
    async def load_video_model_configs_to_settings(db: AsyncSession):
        """
        从数据库加载视频模型配置到 settings 对象
        
        Args:
            db: 数据库会话
        """
        try:
            # 获取所有视频模型相关配置
            configs = await ConfigService.get_all_configs(db, category="video_model")
            
            # 映射配置键到 settings 属性
            config_mapping = {
                "RUNWAY_API_KEY": "RUNWAY_API_KEY",
                "RUNWAY_API_URL": "RUNWAY_API_URL",
                "PIKA_API_KEY": "PIKA_API_KEY",
                "PIKA_API_URL": "PIKA_API_URL",
                "KLING_VIDEO_API_KEY": "KLING_VIDEO_API_KEY",
                "KLING_VIDEO_API_URL": "KLING_VIDEO_API_URL",
            }
            
            # 更新 settings 对象
            loaded_count = 0
            for db_key, setting_key in config_mapping.items():
                if db_key in configs:
                    setattr(settings, setting_key, configs[db_key])
                    loaded_count += 1
            
            if loaded_count > 0:
                logger.info(f"[CONFIG] Loaded {loaded_count} video model configs from database")
            
            return loaded_count > 0
        except Exception as e:
            logger.error(f"[CONFIG] Error loading video model configs: {e}", exc_info=True)
            return False
    
    @staticmethod
    async def load_all_configs_to_settings(db: AsyncSession):
        """
        从数据库加载所有配置到 settings 对象
        
        Args:
            db: 数据库会话
        """
        llm_loaded = await ConfigService.load_llm_configs_to_settings(db)
        image_loaded = await ConfigService.load_image_model_configs_to_settings(db)
        video_loaded = await ConfigService.load_video_model_configs_to_settings(db)
        
        if llm_loaded or image_loaded or video_loaded:
            logger.info("[CONFIG] Successfully loaded configs from database to settings")
        else:
            logger.info("[CONFIG] No configs found in database, using .env defaults")


# 创建单例实例
config_service = ConfigService()
