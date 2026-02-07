from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base


class Scene(Base):
    """场景/分镜模型"""
    __tablename__ = "scenes"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # 关联关系（新结构：Scene -> Episode -> Chapter -> Script）
    episode_id = Column(Integer, ForeignKey("episodes.id"), nullable=True)  # 新增：关联情节
    script_id = Column(Integer, ForeignKey("scripts.id"), nullable=True)  # 保留：方便直接查询
    
    # 场景信息（保留 chapter 和 scene_number 用于兼容旧数据）
    chapter = Column(Integer, nullable=True, comment="章节号（兼容旧数据）")
    scene_number = Column(Integer, nullable=True, comment="分镜号")
    title = Column(String(255), nullable=True, comment="场景标题")
    content = Column(Text, nullable=True, comment="场景内容描述")
    
    # 排序
    sort_order = Column(Integer, default=0, comment="排序顺序")
    
    # 时长和节奏
    duration = Column(Integer, nullable=True, comment="预计时长（秒）")
    mood = Column(String(100), nullable=True, comment="情绪氛围")
    
    # 生图提示词
    start_frame_prompt = Column(Text, nullable=True, comment="首帧生图提示词")
    end_frame_prompt = Column(Text, nullable=True, comment="尾帧生图提示词")
    
    # 不同模型的提示词
    image_prompts = Column(JSON, nullable=True, comment="各模型的文生图提示词")
    # 格式: {"flux": "...", "z-image": "...", "qwen-image": "...", "wan": "..."}
    
    # 图生视频提示词
    video_prompt = Column(Text, nullable=True, comment="图生视频提示词")
    video_prompts = Column(JSON, nullable=True, comment="各模型的图生视频提示词")
    
    # 台词列表
    dialogues = Column(JSON, nullable=True, comment="台词列表")
    # 格式: [{"character": "角色名", "line": "台词内容"}]
    
    # 环境与物品信息
    environment = Column(JSON, nullable=True, comment="环境信息")
    # 格式: {"location": "地点", "time": "时间", "weather": "天气", "lighting": "光线", "atmosphere": "氛围", "description": "详细描述"}
    
    key_items = Column(JSON, nullable=True, comment="关键物品列表")
    # 格式: [{"name": "物品名", "description": "描述", "significance": "重要性/作用"}]
    
    # 环境和物品的提示词
    environment_prompt = Column(Text, nullable=True, comment="环境提示词")
    items_prompt = Column(Text, nullable=True, comment="物品提示词")
    
    # 翻译结果缓存
    translations = Column(JSON, nullable=True, comment="提示词翻译缓存")
    # 格式: {"flux-start": "中文翻译...", "flux-end": "...", "video-main": "..."}
    
    # 预览图 URL
    start_frame_preview = Column(String(500), nullable=True, comment="首帧预览图URL")
    end_frame_preview = Column(String(500), nullable=True, comment="尾帧预览图URL")
    # 公网原始URL（供后续调用）
    start_frame_source_url = Column(String(500), nullable=True, comment="首帧公网原始URL")
    end_frame_source_url = Column(String(500), nullable=True, comment="尾帧公网原始URL")
    
    # 配音 URL
    narration_audio = Column(String(500), nullable=True, comment="旁白/场景描述配音URL")
    
    # 分镜生成视频 URL
    video_url = Column(String(500), nullable=True, comment="分镜生成视频URL")
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联
    script = relationship("Script", back_populates="scenes")
    episode = relationship("Episode", back_populates="scenes")
    
    def __repr__(self):
        return f"<Scene(id={self.id}, episode_id={self.episode_id}, title='{self.title}')>"
