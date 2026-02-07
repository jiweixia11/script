from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from backend.config import settings


class Base(DeclarativeBase):
    """SQLAlchemy 基类"""
    pass


# 创建异步引擎
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
)

# 创建异步会话工厂
async_session = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)


async def get_db():
    """获取数据库会话"""
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """初始化数据库"""
    async with engine.begin() as conn:
        from backend.app.models import Script, Chapter, Episode, Scene, Character, PromptGenerator, Config
        # 提升 SQLite 并发能力，减少 database is locked
        try:
            await conn.exec_driver_sql("PRAGMA journal_mode=WAL;")
            await conn.exec_driver_sql("PRAGMA synchronous=NORMAL;")
            await conn.exec_driver_sql("PRAGMA busy_timeout=3000;")
        except Exception:
            pass
        await conn.run_sync(Base.metadata.create_all)
        # 注意：以下字段已在模型中定义，不需要再通过ALTER TABLE添加
        # - scenes.video_url, start_frame_source_url, end_frame_source_url
        # - characters.generated_image_source_url
        # - episodes.dialogues, inner_monologue
        # - configs 表用于持久化系统配置
        # 如果是旧数据库需要迁移，请使用专门的迁移脚本
