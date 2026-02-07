from sqlalchemy import Column, Integer, String, Text, DateTime, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base


class Script(Base):
    """剧本模型"""
    __tablename__ = "scripts"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False, comment="剧本标题")
    description = Column(Text, nullable=True, comment="一句话描述")
    content = Column(Text, nullable=True, comment="完整剧本内容")
    
    # 剧本元数据
    genre = Column(String(100), nullable=True, comment="类型（悬疑、爱情、科幻等）")
    style = Column(String(100), nullable=True, comment="风格")
    total_chapters = Column(Integer, default=0, comment="总章节数")
    
    # 生成配置
    generation_config = Column(JSON, nullable=True, comment="生成时使用的配置")
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联章节（新结构）
    chapters = relationship("Chapter", back_populates="script", cascade="all, delete-orphan", order_by="Chapter.sort_order")
    
    # 关联场景/分镜（保留用于兼容和直接查询）
    scenes = relationship("Scene", back_populates="script", cascade="all, delete-orphan")
    
    # 关联角色
    characters = relationship("Character", back_populates="script", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Script(id={self.id}, title='{self.title}')>"

