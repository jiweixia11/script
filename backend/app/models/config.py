"""配置模型 - 用于持久化系统配置"""
from sqlalchemy import Column, String, Text, DateTime
from sqlalchemy.sql import func
from backend.app.models.database import Base


class Config(Base):
    """系统配置表"""
    __tablename__ = "configs"
    
    # 配置键（主键）
    key = Column(String, primary_key=True, index=True)
    
    # 配置值
    value = Column(Text, nullable=True)
    
    # 配置分类（如：llm, audio, image, video）
    category = Column(String, nullable=False, default="general", index=True)
    
    # 配置描述
    description = Column(String, nullable=True)
    
    # 创建时间
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # 更新时间
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    def __repr__(self):
        return f"<Config(key={self.key}, category={self.category})>"
