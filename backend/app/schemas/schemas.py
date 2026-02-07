from pydantic import BaseModel, Field, ConfigDict, model_validator, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime


# ==================== Script Schemas ====================

class ScriptBase(BaseModel):
    title: str = Field(..., description="剧本标题")
    description: Optional[str] = Field(None, description="一句话描述")
    genre: Optional[str] = Field(None, description="类型")
    style: Optional[str] = Field(None, description="风格")


class ScriptCreate(ScriptBase):
    pass


class ScriptUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    content: Optional[str] = None
    genre: Optional[str] = None
    style: Optional[str] = None


class DialogueItem(BaseModel):
    """台词项"""
    character: str = Field(..., description="角色名称")
    line: str = Field(..., description="台词内容")
    audio_url: Optional[str] = Field(None, description="音频URL")

    @model_validator(mode='before')
    @classmethod
    def parse_dict_format(cls, data: Any) -> Any:
        # 如果输入是字符串，转换为字典格式
        if isinstance(data, str):
            # 尝试解析格式：角色名（动作）：台词内容
            import re
            match = re.match(r'^([^（(：:]+)(?:[（(][^）)]*[）)])?(?:[：:])(.*)$', data)
            if match:
                character = match.group(1).strip()
                line = match.group(2).strip()
                return {"character": character, "line": data}
            else:
                # 如果无法解析，使用整个字符串作为 line，character 设为 "未知"
                return {"character": "未知", "line": data}
        
        if isinstance(data, dict):
            # Check if it's already in correct format
            if "character" in data and "line" in data:
                return data
            
            # Check if it's in {name: line} format (single key-value pair)
            # e.g. {"王队": "台词内容"}
            if len(data) == 1:
                key = next(iter(data))
                # Ensure the value is a string (the line)
                if isinstance(data[key], str):
                    return {"character": key, "line": data[key]}
        return data


class EnvironmentInfo(BaseModel):
    """环境信息"""
    location: Optional[str] = Field(None, description="地点")
    time: Optional[str] = Field(None, description="时间")
    weather: Optional[str] = Field(None, description="天气")
    lighting: Optional[str] = Field(None, description="光线")
    atmosphere: Optional[str] = Field(None, description="氛围")
    description: Optional[str] = Field(None, description="详细描述")
    image_url: Optional[str] = Field(None, description="环境背景图URL")
    image_source_url: Optional[str] = Field(None, description="环境背景图公网原始URL")


class KeyItemInfo(BaseModel):
    """关键物品"""
    name: str = Field(..., description="物品名称")
    description: Optional[str] = Field(None, description="物品描述")
    significance: Optional[str] = Field(None, description="重要性/作用")
    prompt: Optional[str] = Field(None, description="物品提示词")


class SceneResponse(BaseModel):
    id: int
    script_id: Optional[int]
    episode_id: Optional[int]  # 新增：关联情节
    chapter: Optional[int]  # 兼容旧数据
    scene_number: Optional[int] = None  # 兼容：允许字符串格式的旧数据
    sort_order: int = 0  # 新增：排序
    title: Optional[str]
    content: Optional[str]
    duration: Optional[int]
    mood: Optional[str]
    start_frame_prompt: Optional[str]
    end_frame_prompt: Optional[str]
    # 各模型的首尾帧提示词：{ "flux": { "start_frame": "...", "end_frame": "..." } }
    image_prompts: Optional[Dict[str, Dict[str, str]]]
    video_prompt: Optional[str]
    video_prompts: Optional[Dict[str, str]]
    # 台词列表：[{"character": "角色名", "line": "台词内容"}]
    dialogues: Optional[List[DialogueItem]] = None
    # 环境信息
    environment: Optional[EnvironmentInfo] = None
    # 关键物品列表
    key_items: Optional[List[KeyItemInfo]] = None
    # 环境和物品提示词
    environment_prompt: Optional[str] = None
    items_prompt: Optional[str] = None
    # 翻译缓存：{ "flux-start": "中文...", "video-main": "..." }
    translations: Optional[Dict[str, str]] = None
    start_frame_preview: Optional[str]
    end_frame_preview: Optional[str]
    start_frame_source_url: Optional[str]
    end_frame_source_url: Optional[str]
    video_url: Optional[str] = None
    narration_audio: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    @field_validator('scene_number', mode='before')
    @classmethod
    def parse_scene_number(cls, v: Any) -> Optional[int]:
        """解析 scene_number，兼容字符串格式（如"场1-3"）"""
        if v is None:
            return None
        if isinstance(v, int):
            return v
        if isinstance(v, str):
            # 尝试从字符串中提取数字，如果失败则设为 None
            import re
            match = re.search(r'\d+', v)
            if match:
                try:
                    return int(match.group())
                except (ValueError, AttributeError):
                    return None
            return None
        return None
    
    @model_validator(mode='before')
    @classmethod
    def parse_legacy_format(cls, data: Any) -> Any:
        """兼容旧数据格式（保留用于未来扩展）"""
        return data
    
    class Config:
        from_attributes = True


# ==================== Chapter Schemas ====================

class ChapterBase(BaseModel):
    chapter_number: int = Field(..., description="章节序号")
    title: Optional[str] = Field(None, description="章节标题")
    summary: Optional[str] = Field(None, description="章节摘要")


class ChapterCreate(ChapterBase):
    pass


class ChapterUpdate(BaseModel):
    chapter_number: Optional[int] = None
    title: Optional[str] = None
    summary: Optional[str] = None
    sort_order: Optional[int] = None


class ChapterResponse(ChapterBase):
    id: int
    script_id: int
    sort_order: int
    created_at: datetime
    updated_at: datetime
    episodes: List["EpisodeResponse"] = []
    
    class Config:
        from_attributes = True


# ==================== Episode Schemas ====================

class EpisodeBase(BaseModel):
    episode_number: int = Field(..., description="情节序号")
    title: Optional[str] = Field(None, description="情节标题")
    description: Optional[str] = Field(None, description="情节描述")
    mood: Optional[str] = Field(None, description="情绪氛围")
    inner_monologue: Optional[str] = Field(None, description="主角第一人称的内心独白")
    dialogues: Optional[List[DialogueItem]] = Field(None, description="台词列表")


class EpisodeCreate(EpisodeBase):
    pass


class EpisodeUpdate(BaseModel):
    episode_number: Optional[int] = None
    title: Optional[str] = None
    description: Optional[str] = None
    mood: Optional[str] = None
    inner_monologue: Optional[str] = None
    dialogues: Optional[List[DialogueItem]] = None
    sort_order: Optional[int] = None


class EpisodeResponse(EpisodeBase):
    id: int
    chapter_id: int
    sort_order: int
    created_at: datetime
    updated_at: datetime
    scenes: List[SceneResponse] = []
    
    class Config:
        from_attributes = True


# 解析前向引用
ChapterResponse.model_rebuild()


class ScriptResponse(ScriptBase):
    id: int
    content: Optional[str]
    total_chapters: int
    generation_config: Optional[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    # 新结构：章节列表
    chapters: List[ChapterResponse] = []
    # 保留：直接的分镜列表（兼容）
    scenes: List[SceneResponse] = []
    characters: List["CharacterResponse"] = []
    
    class Config:
        from_attributes = True


class ScriptListResponse(BaseModel):
    id: int
    title: str
    description: Optional[str]
    genre: Optional[str]
    total_chapters: int
    created_at: datetime
    updated_at: datetime
    scene_count: int = 0
    character_count: int = 0
    
    class Config:
        from_attributes = True


# ==================== Character Schemas ====================

class CharacterBase(BaseModel):
    name: str = Field(..., description="角色名称")
    alias: Optional[str] = Field(None, description="角色别名")
    role_type: Optional[str] = Field(None, description="角色类型")
    age: Optional[str] = Field(None, description="年龄")
    gender: Optional[str] = Field(None, description="性别")
    occupation: Optional[str] = Field(None, description="职业")
    appearance: Optional[str] = Field(None, description="外貌描述")
    personality: Optional[str] = Field(None, description="性格特点")
    background: Optional[str] = Field(None, description="背景故事")
    motivation: Optional[str] = Field(None, description="动机/目标")
    relationships: Optional[str] = Field(None, description="与其他角色的关系")
    voice_id: Optional[str] = Field(None, description="配音音色ID")
    voice_name: Optional[str] = Field(None, description="配音音色名称")


class CharacterCreate(CharacterBase):
    pass


class CharacterUpdate(BaseModel):
    name: Optional[str] = None
    alias: Optional[str] = None
    role_type: Optional[str] = None
    age: Optional[str] = None
    gender: Optional[str] = None
    occupation: Optional[str] = None
    appearance: Optional[str] = None
    personality: Optional[str] = None
    background: Optional[str] = None
    motivation: Optional[str] = None
    relationships: Optional[str] = None
    character_prompt: Optional[str] = None
    appearance_prompt: Optional[str] = None
    style_prompt: Optional[str] = None
    reference_image: Optional[str] = None
    generated_image: Optional[str] = None
    voice_id: Optional[str] = None
    voice_name: Optional[str] = None
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None


class CharacterResponse(CharacterBase):
    id: int
    script_id: int
    character_prompt: Optional[str]
    appearance_prompt: Optional[str]
    style_prompt: Optional[str]
    reference_image: Optional[str]
    generated_image: Optional[str]
    generated_image_source_url: Optional[str]
    # 翻译缓存
    translations: Optional[Dict[str, str]] = None
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class GenerateCharacterPromptRequest(BaseModel):
    """生成角色提示词请求"""
    character_id: int = Field(..., description="角色ID")
    model_type: str = Field(default="flux", description="目标模型类型")


# ==================== Scene Schemas ====================

class SceneCreate(BaseModel):
    # 新结构：关联到情节
    episode_id: Optional[int] = Field(None, description="情节ID")
    # 兼容旧结构
    chapter: Optional[int] = Field(None, description="章节号（兼容旧数据）")
    scene_number: Optional[int] = Field(None, description="分镜号")
    title: Optional[str] = None
    content: Optional[str] = None
    duration: Optional[int] = None
    mood: Optional[str] = None


class SceneUpdate(BaseModel):
    episode_id: Optional[int] = None
    title: Optional[str] = None
    content: Optional[str] = None
    duration: Optional[int] = None
    mood: Optional[str] = None
    sort_order: Optional[int] = None
    start_frame_prompt: Optional[str] = None
    end_frame_prompt: Optional[str] = None
    image_prompts: Optional[Dict[str, str]] = None
    video_prompt: Optional[str] = None
    video_prompts: Optional[Dict[str, str]] = None


# ==================== Prompt Generator Schemas ====================

class FewShotExample(BaseModel):
    """Few-shot 示例"""
    input: str = Field(..., description="输入描述")
    output: str = Field(..., description="期望的提示词输出")


class PromptGeneratorBase(BaseModel):
    name: str = Field(..., description="生成器名称")
    model_type: str = Field(..., description="目标模型类型")
    prompt_type: str = Field(..., description="提示词类型: text2image, image2video")
    target_type: str = Field(default="scene", description="应用目标: scene(分镜), character(角色)")
    system_prompt: str = Field(..., description="系统提示词")
    user_prompt_template: str = Field(..., description="用户提示词模板")
    few_shot_examples: Optional[List[FewShotExample]] = Field(None, description="Few-shot 示例列表")
    output_format: Optional[str] = None
    is_active: bool = True
    is_default: bool = False


class PromptGeneratorCreate(PromptGeneratorBase):
    pass


class PromptGeneratorUpdate(BaseModel):
    name: Optional[str] = None
    model_type: Optional[str] = None
    prompt_type: Optional[str] = None
    target_type: Optional[str] = None
    system_prompt: Optional[str] = None
    user_prompt_template: Optional[str] = None
    few_shot_examples: Optional[List[FewShotExample]] = None
    output_format: Optional[str] = None
    is_active: Optional[bool] = None
    is_default: Optional[bool] = None


class PromptGeneratorResponse(PromptGeneratorBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    target_type: str  # 明确声明确保序列化
    few_shot_examples: Optional[List[FewShotExample]] = None  # 明确声明确保序列化
    created_at: datetime
    updated_at: datetime


# ==================== Generation Request Schemas ====================

class GenerateScriptRequest(BaseModel):
    """生成剧本请求"""
    description: str = Field(..., description="一句话描述，用于生成剧本")
    title: Optional[str] = Field(None, description="剧本标题（可选，不填则自动生成）")
    genre: Optional[str] = Field(None, description="类型偏好")
    style: Optional[str] = Field(None, description="风格偏好")
    chapters: Optional[int] = Field(3, description="期望章节数")
    episodes_per_chapter: Optional[int] = Field(3, description="每章节情节数")
    scenes_per_episode: Optional[int] = Field(8, description="每情节分镜数")


class GenerateOutlineRequest(BaseModel):
    """生成大纲请求（分步生成第一步）"""
    description: str = Field(..., description="一句话描述")
    title: Optional[str] = Field(None, description="剧本标题（可选）")
    genre: Optional[str] = Field(None, description="类型偏好")
    style: Optional[str] = Field(None, description="风格偏好")
    chapters: Optional[int] = Field(3, description="期望章节数")


class ParseNovelRequest(BaseModel):
    """小说解析请求"""
    content: str = Field(..., description="小说内容", min_length=100)
    title: Optional[str] = Field(None, description="剧本标题（可选）")
    genre: Optional[str] = Field(None, description="类型偏好")
    style: Optional[str] = Field(None, description="风格偏好")


class ContinueParseNovelRequest(BaseModel):
    """继续解析小说请求"""
    content: str = Field(..., description="小说后续内容", min_length=50)
    start_chapter_number: Optional[int] = Field(None, description="起始章节号")


class ContinueParseNovelResponse(BaseModel):
    """继续解析小说响应"""
    new_chapters: List[dict] = Field(default_factory=list, description="新添加的章节")
    new_characters: List[dict] = Field(default_factory=list, description="新添加的角色")


class GenerateChapterEpisodesRequest(BaseModel):
    """生成章节情节请求（分步生成第二步）"""
    episodes_count: Optional[int] = Field(3, description="期望情节数")


class GenerateEpisodeScenesRequest(BaseModel):
    """生成情节分镜请求（分步生成第三步）"""
    scenes_count: Optional[int] = Field(8, description="期望分镜数")


class GeneratePromptsRequest(BaseModel):
    """生成提示词请求"""
    scene_id: int = Field(..., description="场景ID")
    model_types: List[str] = Field(
        default=["flux", "z-image", "qwen-image", "wan"],
        description="要生成的模型类型列表"
    )
    generate_video_prompt: bool = Field(True, description="是否生成视频提示词")
    # 可选：指定具体的生成器 ID
    generator_ids: Optional[Dict[str, int]] = Field(
        None, 
        description="各模型使用的生成器ID映射，如 {'flux': 1, 'midjourney': 2}"
    )
    video_generator_id: Optional[int] = Field(None, description="视频生成器ID")


class BatchGeneratePromptsRequest(BaseModel):
    """批量生成提示词请求"""
    script_id: int = Field(..., description="剧本ID")
    model_types: List[str] = Field(
        default=["flux"],
        description="要生成的模型类型列表"
    )
    generate_video_prompt: bool = Field(True, description="是否生成视频提示词")


class GenerateImageRequest(BaseModel):
    """生成图片请求"""
    model_type: str = Field(..., description="模型类型: flux, midjourney, kling, jimo")
    frame_type: str = Field(..., description="帧类型: start 或 end")
    prompt: Optional[str] = Field(None, description="提示词（可选，如果不提供则使用scene中已有的提示词）")
    aspect_ratio: Optional[str] = Field("9:16", description="图片宽高比，默认9:16（短视频格式）")


# 解析前向引用
ScriptResponse.model_rebuild()
