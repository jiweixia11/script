from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base


class Chapter(Base):
    """章节模型"""
    __tablename__ = "chapters"
    
    id = Column(Integer, primary_key=True, index=True)
    script_id = Column(Integer, ForeignKey("scripts.id"), nullable=False)
    
    # 章节信息
    chapter_number = Column(Integer, nullable=False, comment="章节序号")
    title = Column(String(255), nullable=True, comment="章节标题")
    summary = Column(Text, nullable=True, comment="章节摘要")
    
    # 排序
    sort_order = Column(Integer, default=0, comment="排序顺序")
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联
    script = relationship("Script", back_populates="chapters")
    episodes = relationship("Episode", back_populates="chapter", cascade="all, delete-orphan", order_by="Episode.sort_order")
    
    def __repr__(self):
        return f"<Chapter(id={self.id}, number={self.chapter_number}, title='{self.title}')>"

