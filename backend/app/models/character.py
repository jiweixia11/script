from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base


class Character(Base):
    """角色模型"""
    __tablename__ = "characters"
    
    id = Column(Integer, primary_key=True, index=True)
    script_id = Column(Integer, ForeignKey("scripts.id"), nullable=False)
    
    # 基础信息
    name = Column(String(100), nullable=False, comment="角色名称")
    alias = Column(String(100), nullable=True, comment="角色别名/昵称")
    role_type = Column(String(50), nullable=True, comment="角色类型（主角/配角/反派/龙套等）")
    
    # 角色设定
    age = Column(String(50), nullable=True, comment="年龄")
    gender = Column(String(20), nullable=True, comment="性别")
    occupation = Column(String(100), nullable=True, comment="职业")
    
    # 详细描述
    appearance = Column(Text, nullable=True, comment="外貌描述")
    personality = Column(Text, nullable=True, comment="性格特点")
    background = Column(Text, nullable=True, comment="背景故事")
    motivation = Column(Text, nullable=True, comment="动机/目标")
    relationships = Column(Text, nullable=True, comment="与其他角色的关系")
    
    # 角色提示词（用于生成图片）
    character_prompt = Column(Text, nullable=True, comment="角色通用提示词")
    appearance_prompt = Column(Text, nullable=True, comment="外貌提示词（英文，用于生图）")
    style_prompt = Column(Text, nullable=True, comment="风格提示词")
    
    # 参考图片
    reference_image = Column(String(500), nullable=True, comment="参考图片URL")
    generated_image = Column(String(500), nullable=True, comment="生成的角色图URL")
    generated_image_source_url = Column(String(500), nullable=True, comment="生成的角色图公网原始URL")
    
    # 配音设置
    voice_id = Column(String(100), nullable=True, comment="配音音色ID")
    voice_name = Column(String(100), nullable=True, comment="配音音色名称")
    
    # 翻译缓存
    translations = Column(JSON, nullable=True, comment="提示词翻译缓存")
    # 格式: {"appearance_prompt": "中文翻译..."}
    
    # 排序和状态
    sort_order = Column(Integer, default=0, comment="排序顺序")
    is_active = Column(Boolean, default=True, comment="是否启用")
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联剧本
    script = relationship("Script", back_populates="characters")
    
    def __repr__(self):
        return f"<Character(id={self.id}, name='{self.name}', role='{self.role_type}')>"
