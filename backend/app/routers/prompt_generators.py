from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from backend.app.models import get_db, PromptGenerator
from backend.app.schemas import (
    PromptGeneratorCreate, 
    PromptGeneratorUpdate, 
    PromptGeneratorResponse
)

from backend.app.core.prompt_constants import (
    SCRIPT_INSTRUCTION, SCRIPT_USER_TEMPLATE, SCRIPT_FORMAT,
    OUTLINE_INSTRUCTION, OUTLINE_USER_TEMPLATE, OUTLINE_FORMAT,
    EROTIC_OUTLINE_INSTRUCTION,
    EPISODE_INSTRUCTION, EPISODE_USER_TEMPLATE, EPISODE_FORMAT,
    EROTIC_EPISODE_INSTRUCTION,
    SCENE_INSTRUCTION, SCENE_USER_TEMPLATE, SCENE_FORMAT,
    NOVEL_PARSE_INSTRUCTION, NOVEL_PARSE_FORMAT,
    NOVEL_CONTINUE_INSTRUCTION, NOVEL_CONTINUE_FORMAT
)

router = APIRouter(prefix="/prompt-generators", tags=["提示词生成器"])


@router.get("/", response_model=List[PromptGeneratorResponse])
async def list_generators(
    model_type: str = None,
    prompt_type: str = None,
    target_type: str = None,
    db: AsyncSession = Depends(get_db)
):
    """获取提示词生成器列表"""
    query = select(PromptGenerator)
    
    if model_type:
        query = query.where(PromptGenerator.model_type == model_type)
    if prompt_type:
        query = query.where(PromptGenerator.prompt_type == prompt_type)
    if target_type:
        query = query.where(PromptGenerator.target_type == target_type)
    
    query = query.order_by(PromptGenerator.target_type, PromptGenerator.model_type, PromptGenerator.is_default.desc())
    result = await db.execute(query)
    
    return result.scalars().all()


@router.get("/model-types")
async def get_model_types():
    """获取支持的模型类型列表"""
    return {
        "image_models": [
            {"id": "flux", "name": "Flux", "description": "Flux 图像生成模型"},
            {"id": "z-image", "name": "Z-Image", "description": "Z-Image 图像生成模型"},
            {"id": "qwen-image", "name": "Qwen-Image", "description": "通义万相图像模型"},
            {"id": "wan", "name": "Wan", "description": "Wan 图像生成模型"},
            {"id": "midjourney", "name": "Midjourney", "description": "Midjourney 风格"},
            {"id": "stable-diffusion", "name": "Stable Diffusion", "description": "SD 系列模型"}
        ],
        "video_models": [
            {"id": "runway", "name": "Runway Gen-3", "description": "Runway 视频生成"},
            {"id": "pika", "name": "Pika Labs", "description": "Pika 视频生成"},
            {"id": "kling", "name": "Kling", "description": "快手可灵视频生成"},
            {"id": "wan-video", "name": "Wan Video", "description": "Wan 视频生成"}
        ],
        "text_models": [
            {"id": "gpt-4o", "name": "GPT-4o", "description": "OpenAI GPT-4o"},
            {"id": "claude-3-5-sonnet", "name": "Claude 3.5 Sonnet", "description": "Anthropic Claude 3.5 Sonnet"}
        ],
        "prompt_types": [
            {"id": "text2image", "name": "文生图", "description": "文本生成图像提示词"},
            {"id": "image2video", "name": "图生视频", "description": "图像生成视频提示词"},
            {"id": "text2text", "name": "文本生成", "description": "文本生成文本内容"}
        ],
        "target_types": [
            {"id": "scene", "name": "分镜场景", "description": "用于生成分镜画面的提示词"},
            {"id": "character", "name": "角色外貌", "description": "用于生成角色外貌的提示词"},
            {"id": "environment", "name": "环境物品", "description": "用于生成环境概念图的提示词"},
            {"id": "script_generator", "name": "剧本生成 (旧)", "description": "用于生成剧本、大纲、情节等 (兼容旧版)"},
            {"id": "script", "name": "完整剧本", "description": "用于生成完整剧本"},
            {"id": "outline", "name": "大纲生成", "description": "用于生成剧本大纲"},
            {"id": "episode", "name": "情节生成", "description": "用于生成分集情节"},
            {"id": "scene_text", "name": "分镜文本", "description": "用于生成分镜文本描述"}
        ]
    }


@router.get("/{generator_id:int}", response_model=PromptGeneratorResponse)
async def get_generator(generator_id: int, db: AsyncSession = Depends(get_db)):
    """获取单个提示词生成器"""
    result = await db.execute(
        select(PromptGenerator).where(PromptGenerator.id == generator_id)
    )
    generator = result.scalar_one_or_none()
    
    if not generator:
        raise HTTPException(status_code=404, detail="生成器不存在")
    
    return generator


@router.post("/", response_model=PromptGeneratorResponse)
async def create_generator(
    generator_data: PromptGeneratorCreate,
    db: AsyncSession = Depends(get_db)
):
    """创建新的提示词生成器"""
    # 如果设为默认，先取消其他同类型的默认设置
    if generator_data.is_default:
        result = await db.execute(
            select(PromptGenerator).where(
                PromptGenerator.model_type == generator_data.model_type,
                PromptGenerator.prompt_type == generator_data.prompt_type,
                PromptGenerator.target_type == generator_data.target_type,
                PromptGenerator.is_default == True
            )
        )
        existing_defaults = result.scalars().all()
        for gen in existing_defaults:
            gen.is_default = False
    
    generator = PromptGenerator(**generator_data.model_dump())
    db.add(generator)
    await db.flush()
    await db.refresh(generator)
    return generator


@router.put("/{generator_id:int}", response_model=PromptGeneratorResponse)
async def update_generator(
    generator_id: int,
    generator_data: PromptGeneratorUpdate,
    db: AsyncSession = Depends(get_db)
):
    """更新提示词生成器"""
    result = await db.execute(
        select(PromptGenerator).where(PromptGenerator.id == generator_id)
    )
    generator = result.scalar_one_or_none()
    
    if not generator:
        raise HTTPException(status_code=404, detail="生成器不存在")
    
    update_data = generator_data.model_dump(exclude_unset=True)
    
    # 如果设为默认，先取消其他同类型的默认设置
    if update_data.get("is_default"):
        model_type = update_data.get("model_type", generator.model_type)
        prompt_type = update_data.get("prompt_type", generator.prompt_type)
        target_type = update_data.get("target_type", generator.target_type)
        
        result = await db.execute(
            select(PromptGenerator).where(
                PromptGenerator.model_type == model_type,
                PromptGenerator.prompt_type == prompt_type,
                PromptGenerator.target_type == target_type,
                PromptGenerator.is_default == True,
                PromptGenerator.id != generator_id
            )
        )
        existing_defaults = result.scalars().all()
        for gen in existing_defaults:
            gen.is_default = False
    
    for key, value in update_data.items():
        setattr(generator, key, value)
    
    await db.flush()
    await db.refresh(generator)
    return generator


@router.delete("/{generator_id:int}")
async def delete_generator(generator_id: int, db: AsyncSession = Depends(get_db)):
    """删除提示词生成器"""
    result = await db.execute(
        select(PromptGenerator).where(PromptGenerator.id == generator_id)
    )
    generator = result.scalar_one_or_none()
    
    if not generator:
        raise HTTPException(status_code=404, detail="生成器不存在")
    
    await db.delete(generator)
    return {"message": "生成器已删除"}


@router.post("/init-defaults")
async def init_default_generators(db: AsyncSession = Depends(get_db)):
    """初始化默认提示词生成器"""
    
    # 所有支持的图像模型
    image_models = ["flux", "midjourney", "stable-diffusion", "z-image", "qwen-image", "wan"]
    
    default_generators = []
    
    # 为每个模型创建分镜生成器
    for model in image_models:
        default_generators.append({
            "name": f"{model.upper()} 分镜生成器",
            "model_type": model,
            "prompt_type": "text2image",
            "target_type": "scene",
            "system_prompt": f"""你是专业的 {model} 模型提示词专家。请根据场景描述生成适用于 {model} 模型的高质量提示词。

要求：
1. 使用英文书写提示词
2. 包含详细的视觉元素描述（构图、光影、色彩、材质）
3. 使用 {model} 模型擅长理解的自然语言描述
4. 添加适当的质量标签（如 high quality, detailed, professional）
5. 描述画面的情绪和氛围

直接输出英文提示词，不需要其他解释。""",
            "user_prompt_template": "场景：{scene_content}\n情绪：{mood}\n请生成{frame_type}提示词。",
            "is_default": model == "flux",
            "is_active": True
        })
        
        # 为每个模型创建角色生成器
        default_generators.append({
            "name": f"{model.upper()} 角色生成器",
            "model_type": model,
            "prompt_type": "text2image",
            "target_type": "character",
            "system_prompt": f"""你是专业的角色外貌提示词专家。请根据角色设定生成适用于 {model} 模型的角色肖像提示词。

要求：
1. 使用英文书写提示词
2. 详细描述角色的外貌特征（五官、发型、体型等）
3. 描述服装、配饰等视觉元素
4. 体现角色的性格和气质
5. 添加肖像相关的质量标签（portrait, high detail, character design）

直接输出英文提示词，不需要其他解释。""",
            "user_prompt_template": "角色名称：{character_name}\\n外貌：{appearance}\\n性格：{personality}\\n年龄：{age}\\n性别：{gender}\\n请生成角色肖像提示词。",
            "is_default": model == "flux",
            "is_active": True
        })

        # 为每个模型创建环境生成器
        default_generators.append({
            "name": f"{model.upper()} 环境生成器",
            "model_type": model,
            "prompt_type": "text2image",
            "target_type": "environment",
            "system_prompt": f"""你是专业的环境概念设计专家。请根据环境描述生成适用于 {model} 模型的高质量环境概念图提示词。

要求：
1. 使用英文书写提示词
2. 详细描述环境的布局、光影、色彩和材质
3. 突出环境的氛围和情绪
4. 清晰描述关键物品的细节
5. 添加环境设计相关的质量标签（concept art, environmental design, high detail）

直接输出英文提示词，不需要其他解释。""",
            "user_prompt_template": "地点：{location}\\n时间：{time}\\n天气：{weather}\\n光线：{lighting}\\n氛围：{atmosphere}\\n描述：{description}\\n关键物品：{key_items}\\n请生成环境概念图提示词。",
            "is_default": model == "flux",
            "is_active": True
        })
    
    # 视频生成器
    default_generators.append({
        "name": "通用视频生成提示词",
        "model_type": "video",
        "prompt_type": "image2video",
        "target_type": "scene",
        "system_prompt": """你是专业的 AI 视频生成提示词专家。请根据首尾帧信息生成视频过渡提示词。

要求：
1. 描述从首帧到尾帧的动态变化过程
2. 包含镜头运动（推、拉、摇、移、跟、升、降等）
3. 描述运动的速度和节奏
4. 保持画面连贯性
5. 使用清晰的动作描述

直接输出英文提示词，不需要其他解释。""",
        "user_prompt_template": "场景：{scene_content}\n情绪：{mood}\n首帧：{start_frame}\n尾帧：{end_frame}\n请生成视频过渡提示词。",
        "is_default": True,
        "is_active": True
    })

    # 剧本生成器
    script_generators = [
        {
            "name": "剧本生成器 (Script)",
            "model_type": "gpt-4o",
            "prompt_type": "text2text",
            "target_type": "script",
            "system_prompt": SCRIPT_INSTRUCTION,
            "user_prompt_template": SCRIPT_USER_TEMPLATE,
            "output_format": SCRIPT_FORMAT,
            "is_default": True,
            "is_active": True
        },
        {
            "name": "大纲生成器 (Outline)",
            "model_type": "gpt-4o",
            "prompt_type": "text2text",
            "target_type": "outline",
            "system_prompt": OUTLINE_INSTRUCTION,
            "user_prompt_template": OUTLINE_USER_TEMPLATE,
            "output_format": OUTLINE_FORMAT,
            "is_default": True,
            "is_active": True
        },
        {
            "name": "色情大纲生成器 (Erotic Outline)",
            "model_type": "gpt-4o",
            "prompt_type": "text2text",
            "target_type": "outline",
            "system_prompt": EROTIC_OUTLINE_INSTRUCTION,
            "user_prompt_template": OUTLINE_USER_TEMPLATE,
            "output_format": OUTLINE_FORMAT,
            "is_default": False,
            "is_active": True
        },
        {
            "name": "情节生成器 (Episodes)",
            "model_type": "gpt-4o",
            "prompt_type": "text2text",
            "target_type": "episode",
            "system_prompt": EPISODE_INSTRUCTION,
            "user_prompt_template": EPISODE_USER_TEMPLATE,
            "output_format": EPISODE_FORMAT,
            "is_default": True,
            "is_active": True
        },
        {
            "name": "色情情节生成器 (Erotic Episodes)",
            "model_type": "gpt-4o",
            "prompt_type": "text2text",
            "target_type": "episode",
            "system_prompt": EROTIC_EPISODE_INSTRUCTION,
            "user_prompt_template": EPISODE_USER_TEMPLATE,
            "output_format": EPISODE_FORMAT,
            "is_default": False,
            "is_active": True
        },
        {
            "name": "分镜文本生成器 (Scenes)",
            "model_type": "gpt-4o",
            "prompt_type": "text2text",
            "target_type": "scene_text",
            "system_prompt": SCENE_INSTRUCTION,
            "user_prompt_template": SCENE_USER_TEMPLATE,
            "output_format": SCENE_FORMAT,
            "is_default": True,
            "is_active": True
        },
        {
            "name": "小说解析生成器 (Novel Parse)",
            "model_type": "gpt-4o",
            "prompt_type": "text2text",
            "target_type": "novel_parse",
            "system_prompt": NOVEL_PARSE_INSTRUCTION,
            "user_prompt_template": "{content}",
            "output_format": NOVEL_PARSE_FORMAT,
            "is_default": True,
            "is_active": True
        },
        {
            "name": "小说续写解析生成器 (Novel Continue)",
            "model_type": "gpt-4o",
            "prompt_type": "text2text",
            "target_type": "novel_continue",
            "system_prompt": NOVEL_CONTINUE_INSTRUCTION,
            "user_prompt_template": "{content}",
            "output_format": NOVEL_CONTINUE_FORMAT,
            "is_default": True,
            "is_active": True
        }
    ]
    default_generators.extend(script_generators)
    
    created_count = 0
    updated_count = 0
    for gen_data in default_generators:
        # 检查是否已存在
        result = await db.execute(
            select(PromptGenerator).where(
                PromptGenerator.name == gen_data["name"]
            )
        )
        existing = result.scalar_one_or_none()
        
        if existing:
            # 更新现有记录
            for key, value in gen_data.items():
                setattr(existing, key, value)
            updated_count += 1
        else:
            # 创建新记录
            generator = PromptGenerator(**gen_data)
            db.add(generator)
            created_count += 1
    
    await db.flush()
    
    return {
        "message": f"已处理默认生成器: 创建 {created_count} 个, 更新 {updated_count} 个",
        "created_count": created_count,
        "updated_count": updated_count
    }

