from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, JSON
from datetime import datetime
from .database import Base


class PromptGenerator(Base):
    """提示词生成器模型"""
    __tablename__ = "prompt_generators"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # 基础信息
    name = Column(String(255), nullable=False, comment="生成器名称")
    model_type = Column(String(100), nullable=False, comment="目标模型类型")
    # model_type: flux, midjourney, stable-diffusion, dall-e, runway, pika, kling 等
    
    prompt_type = Column(String(50), nullable=False, comment="提示词类型")
    # prompt_type: text2image, image2video
    
    target_type = Column(String(50), nullable=False, default="scene", comment="应用目标")
    # target_type: scene(分镜场景), character(角色)
    
    # 提示词模板
    system_prompt = Column(Text, nullable=False, comment="系统提示词")
    user_prompt_template = Column(Text, nullable=False, comment="用户提示词模板")
    # 模板中可使用变量: 
    # - 分镜: {scene_content}, {mood}, {style}, {frame_type}
    # - 角色: {character_name}, {appearance}, {personality}, {age}, {gender}
    
    # Few-shot 示例（JSON 数组格式）
    few_shot_examples = Column(JSON, nullable=True, comment="Few-shot 示例列表")
    # 格式: [{"input": "输入描述", "output": "期望的提示词输出"}, ...]
    
    # 配置
    is_active = Column(Boolean, default=True, comment="是否启用")
    is_default = Column(Boolean, default=False, comment="是否为默认生成器")
    
    # 输出格式配置
    output_format = Column(Text, nullable=True, comment="期望的输出格式说明")
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"<PromptGenerator(id={self.id}, name='{self.name}', model='{self.model_type}', target='{self.target_type}')>"

