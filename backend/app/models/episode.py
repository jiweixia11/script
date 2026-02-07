from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base


class Episode(Base):
    """情节模型（子章节）"""
    __tablename__ = "episodes"
    
    id = Column(Integer, primary_key=True, index=True)
    chapter_id = Column(Integer, ForeignKey("chapters.id"), nullable=False)
    
    # 情节信息
    episode_number = Column(Integer, nullable=False, comment="情节序号")
    title = Column(String(255), nullable=True, comment="情节标题")
    description = Column(Text, nullable=True, comment="情节描述")
    
    # 情绪和氛围
    mood = Column(String(100), nullable=True, comment="情绪氛围")
    
    # 内心独白
    inner_monologue = Column(Text, nullable=True, comment="主角第一人称的内心独白")
    
    # 台词列表
    dialogues = Column(JSON, nullable=True, comment="台词列表")
    # 格式: [{"character": "角色名", "line": "台词内容"}]
    
    # 排序
    sort_order = Column(Integer, default=0, comment="排序顺序")
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联
    chapter = relationship("Chapter", back_populates="episodes")
    scenes = relationship("Scene", back_populates="episode", cascade="all, delete-orphan", order_by="Scene.sort_order")
    
    def __repr__(self):
        return f"<Episode(id={self.id}, number={self.episode_number}, title='{self.title}')>"

