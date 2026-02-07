from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
from pydantic import BaseModel
import shutil
import os
from pathlib import Path
from urllib.parse import urlparse

from backend.app.models import get_db, Character, Script, PromptGenerator
from backend.app.schemas import (
    CharacterCreate, 
    CharacterUpdate, 
    CharacterResponse,
    GenerateCharacterPromptRequest
)
from backend.app.services.llm_service import llm_service
from backend.app.services.audio_service import audio_service
from backend.app.services.image_service import image_service

import logging


router = APIRouter(prefix="/characters", tags=["角色管理"])


async def get_or_create_character_generator(
    db: AsyncSession,
    model_type: str
) -> Optional[PromptGenerator]:
    """获取角色提示词生成器，如果不存在则创建默认的"""
    # 先查找匹配的角色生成器
    result = await db.execute(
        select(PromptGenerator).where(
            PromptGenerator.model_type == model_type,
            PromptGenerator.target_type == "character",
            PromptGenerator.is_active == True
        ).order_by(PromptGenerator.is_default.desc())
    )
    generator = result.scalar_one_or_none()
    
    if generator:
        return generator
    
    # 查找任意角色生成器
    result = await db.execute(
        select(PromptGenerator).where(
            PromptGenerator.target_type == "character",
            PromptGenerator.is_active == True
        ).order_by(PromptGenerator.is_default.desc())
    )
    generator = result.scalar_one_or_none()
    
    if generator:
        return generator
    
    # 没有角色生成器，创建默认的
    default_generator = PromptGenerator(
        name=f"{model_type.upper()} 角色生成器（自动创建）",
        model_type=model_type,
        prompt_type="text2image",
        target_type="character",
        system_prompt=f"""你是一位专业的AI绘图提示词专家，擅长为角色生成精准的外貌描述提示词。

你需要根据角色信息，生成适用于 {model_type} 模型的角色外貌提示词。

要求：
1. 使用英文书写提示词
2. 详细描述角色的外貌特征（面部特征、发型发色、体型、服装等）
3. 包含角色的气质和神态
4. 适配 {model_type} 模型的提示词风格
5. 提示词应该具有一致性，便于在多个场景中复用

直接输出英文提示词，不需要其他解释。""",
        user_prompt_template="角色名称：{character_name}\n外貌：{appearance}\n性格：{personality}\n年龄：{age}\n性别：{gender}\n请生成角色肖像提示词。",
        is_default=True,
        is_active=True
    )
    
    db.add(default_generator)
    await db.flush()
    await db.refresh(default_generator)
    logging.info(f"[OK] Auto-created character generator for {model_type}")
    
    return default_generator


@router.get("/script/{script_id}", response_model=List[CharacterResponse])
async def list_characters_by_script(
    script_id: int,
    role_type: str = None,
    db: AsyncSession = Depends(get_db)
):
    """获取剧本的所有角色"""
    query = select(Character).where(Character.script_id == script_id)
    
    if role_type:
        query = query.where(Character.role_type == role_type)
    
    query = query.order_by(Character.sort_order, Character.id)
    result = await db.execute(query)
    
    return result.scalars().all()


@router.get("/role-types")
async def get_role_types():
    """获取角色类型列表"""
    return {
        "role_types": [
            {"id": "protagonist", "name": "主角", "description": "故事的主要人物"},
            {"id": "antagonist", "name": "反派", "description": "与主角对立的角色"},
            {"id": "supporting", "name": "配角", "description": "重要的辅助角色"},
            {"id": "minor", "name": "龙套", "description": "次要角色"},
            {"id": "narrator", "name": "旁白", "description": "叙述者"},
        ],
        "genders": [
            {"id": "male", "name": "男"},
            {"id": "female", "name": "女"},
            {"id": "other", "name": "其他"},
        ]
    }


@router.get("/{character_id:int}", response_model=CharacterResponse)
async def get_character(character_id: int, db: AsyncSession = Depends(get_db)):
    """获取单个角色详情"""
    result = await db.execute(select(Character).where(Character.id == character_id))
    character = result.scalar_one_or_none()
    
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    return character


@router.post("/script/{script_id}", response_model=CharacterResponse)
async def create_character(
    script_id: int,
    character_data: CharacterCreate,
    db: AsyncSession = Depends(get_db)
):
    """为剧本添加新角色"""
    # 检查剧本是否存在
    result = await db.execute(select(Script).where(Script.id == script_id))
    script = result.scalar_one_or_none()
    if not script:
        raise HTTPException(status_code=404, detail="剧本不存在")
    
    # 获取当前最大排序值
    max_order_result = await db.execute(
        select(Character.sort_order)
        .where(Character.script_id == script_id)
        .order_by(Character.sort_order.desc())
        .limit(1)
    )
    max_order = max_order_result.scalar() or 0
    
    character_dict = character_data.model_dump()
    
    if not character_dict.get("voice_id"):
        llm_voice_id = await audio_service.select_voice_with_llm(
            name=character_dict.get("name"),
            gender=character_dict.get("gender"),
            age=character_dict.get("age"),
            role_type=character_dict.get("role_type"),
            personality=character_dict.get("personality"),
            appearance=character_dict.get("appearance"),
        )
        voice_id = llm_voice_id or audio_service.assign_voice(
            gender=character_dict.get("gender"),
            age=character_dict.get("age"),
            role_type=character_dict.get("role_type"),
            personality=character_dict.get("personality") or character_dict.get("appearance")
        )
        character_dict["voice_id"] = voice_id
        character_dict["voice_name"] = audio_service.get_voice_name(voice_id)
    
    character = Character(
        script_id=script_id, 
        sort_order=max_order + 1,
        **character_dict
    )
    db.add(character)
    await db.flush()
    await db.refresh(character)
    return character


@router.put("/{character_id:int}", response_model=CharacterResponse)
async def update_character(
    character_id: int,
    character_data: CharacterUpdate,
    db: AsyncSession = Depends(get_db)
):
    """更新角色信息"""
    result = await db.execute(select(Character).where(Character.id == character_id))
    character = result.scalar_one_or_none()
    
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    update_data = character_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(character, key, value)
    
    await db.flush()
    await db.refresh(character)
    return character


@router.delete("/{character_id:int}")
async def delete_character(character_id: int, db: AsyncSession = Depends(get_db)):
    """删除角色"""
    result = await db.execute(select(Character).where(Character.id == character_id))
    character = result.scalar_one_or_none()
    
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    await db.delete(character)
    return {"message": "角色已删除"}


@router.post("/{character_id:int}/generate-prompt", response_model=CharacterResponse)
async def generate_character_prompt(
    character_id: int,
    model_type: str = "flux",
    db: AsyncSession = Depends(get_db)
):
    """为角色生成提示词"""
    result = await db.execute(select(Character).where(Character.id == character_id))
    character = result.scalar_one_or_none()
    
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    # 获取或创建角色提示词生成器
    generator = await get_or_create_character_generator(db, model_type)
    
    # 构建角色描述
    character_info = f"""
角色名称：{character.name}
角色类型：{character.role_type or '未指定'}
年龄：{character.age or '未指定'}
性别：{character.gender or '未指定'}
职业：{character.occupation or '未指定'}
外貌描述：{character.appearance or '未指定'}
性格特点：{character.personality or '未指定'}
    """.strip()
    
    # 使用生成器的系统提示词（如果有）
    generator_prompt = generator.system_prompt if generator else None
    few_shot_examples = generator.few_shot_examples if generator else None
    
    # 调用大模型生成提示词
    prompt = await llm_service.generate_character_prompt(
        character_info=character_info,
        model_type=model_type,
        generator_prompt=generator_prompt,
        few_shot_examples=few_shot_examples
    )
    
    # 更新角色
    character.appearance_prompt = prompt
    character.character_prompt = f"[{character.name}] {prompt}"
    
    # 始终选择合适的音色（如果角色没有音色或需要重新选择）
    llm_voice_id = await audio_service.select_voice_with_llm(
        name=character.name,
        gender=character.gender,
        age=character.age,
        role_type=character.role_type,
        personality=character.personality,
        appearance=character.appearance,
    )
    voice_id = llm_voice_id or audio_service.assign_voice(
        gender=character.gender,
        age=character.age,
        role_type=character.role_type,
        personality=character.personality or character.appearance
    )
    character.voice_id = voice_id
    character.voice_name = audio_service.get_voice_name(voice_id)
    
    await db.flush()
    await db.refresh(character)
    return character


class BatchGenerateSelectedRequest(BaseModel):
    """批量生成选中角色的请求"""
    character_ids: List[int]
    model_type: str = "flux"


@router.post("/batch-generate-selected")
async def batch_generate_selected_characters(
    request: BatchGenerateSelectedRequest,
    db: AsyncSession = Depends(get_db)
):
    """批量生成指定角色的提示词和音色"""
    if not request.character_ids:
        raise HTTPException(status_code=400, detail="请至少选择一个角色")
    
    # 查询选中的角色
    result = await db.execute(
        select(Character)
        .where(Character.id.in_(request.character_ids))
        .order_by(Character.sort_order)
    )
    characters = result.scalars().all()
    
    if not characters:
        raise HTTPException(status_code=404, detail="未找到选中的角色")
    
    # 验证所有角色都属于同一个剧本（可选，但为了安全）
    script_ids = {char.script_id for char in characters}
    if len(script_ids) > 1:
        raise HTTPException(status_code=400, detail="选中的角色必须属于同一个剧本")
    
    # 获取或创建角色提示词生成器（只获取一次）
    generator = await get_or_create_character_generator(db, request.model_type)
    generator_prompt = generator.system_prompt if generator else None
    few_shot_examples = generator.few_shot_examples if generator else None
    
    updated_count = 0
    used_block: set[str] = set()
    for idx, character in enumerate(characters):
        if idx % 10 == 0:
            used_block = set()
        character_info = f"""
角色名称：{character.name}
角色类型：{character.role_type or '未指定'}
年龄：{character.age or '未指定'}
性别：{character.gender or '未指定'}
职业：{character.occupation or '未指定'}
外貌描述：{character.appearance or '未指定'}
性格特点：{character.personality or '未指定'}
        """.strip()
        
        prompt = await llm_service.generate_character_prompt(
            character_info=character_info,
            model_type=request.model_type,
            generator_prompt=generator_prompt,
            few_shot_examples=few_shot_examples
        )
        
        character.appearance_prompt = prompt
        character.character_prompt = f"[{character.name}] {prompt}"
        
        # 选择音色
        llm_voice_id = await audio_service.select_voice_with_llm(
            name=character.name,
            gender=character.gender,
            age=character.age,
            role_type=character.role_type,
            personality=character.personality,
            appearance=character.appearance,
        )
        if character.voice_id and character.voice_id not in used_block:
            chosen = character.voice_id
        else:
            if llm_voice_id and llm_voice_id not in used_block:
                chosen = llm_voice_id
            else:
                chosen = audio_service.assign_voice_distinct(
                    gender=character.gender,
                    age=character.age,
                    role_type=character.role_type,
                    personality=character.personality or character.appearance,
                    exclude=used_block
                )
        character.voice_id = chosen
        character.voice_name = audio_service.get_voice_name(chosen)
        used_block.add(chosen)
        
        updated_count += 1
    
    await db.flush()
    
    return {
        "message": f"已为 {updated_count} 个角色生成提示词和音色",
        "updated_count": updated_count
    }


@router.post("/script/{script_id}/batch-generate-prompts")
async def batch_generate_character_prompts(
    script_id: int,
    model_type: str = "flux",
    db: AsyncSession = Depends(get_db)
):
    """批量为剧本所有角色生成提示词"""
    result = await db.execute(
        select(Character)
        .where(Character.script_id == script_id, Character.is_active == True)
        .order_by(Character.sort_order)
    )
    characters = result.scalars().all()
    
    if not characters:
        raise HTTPException(status_code=404, detail="剧本没有角色")
    
    # 获取或创建角色提示词生成器（只获取一次）
    generator = await get_or_create_character_generator(db, model_type)
    generator_prompt = generator.system_prompt if generator else None
    few_shot_examples = generator.few_shot_examples if generator else None
    
    updated_count = 0
    used_block: set[str] = set()
    for idx, character in enumerate(characters):
        if idx % 10 == 0:
            used_block = set()
        character_info = f"""
角色名称：{character.name}
角色类型：{character.role_type or '未指定'}
年龄：{character.age or '未指定'}
性别：{character.gender or '未指定'}
职业：{character.occupation or '未指定'}
外貌描述：{character.appearance or '未指定'}
性格特点：{character.personality or '未指定'}
        """.strip()
        
        prompt = await llm_service.generate_character_prompt(
            character_info=character_info,
            model_type=model_type,
            generator_prompt=generator_prompt,
            few_shot_examples=few_shot_examples
        )
        
        character.appearance_prompt = prompt
        character.character_prompt = f"[{character.name}] {prompt}"
        
        llm_voice_id = await audio_service.select_voice_with_llm(
            name=character.name,
            gender=character.gender,
            age=character.age,
            role_type=character.role_type,
            personality=character.personality,
            appearance=character.appearance,
        )
        if character.voice_id and character.voice_id not in used_block:
            chosen = character.voice_id
        else:
            if llm_voice_id and llm_voice_id not in used_block:
                chosen = llm_voice_id
            else:
                chosen = audio_service.assign_voice_distinct(
                    gender=character.gender,
                    age=character.age,
                    role_type=character.role_type,
                    personality=character.personality or character.appearance,
                    exclude=used_block
                )
        character.voice_id = chosen
        character.voice_name = audio_service.get_voice_name(chosen)
        used_block.add(chosen)
        
        updated_count += 1
    
    await db.flush()
    
    return {
        "message": f"已为 {updated_count} 个角色生成提示词",
        "updated_count": updated_count
    }


@router.put("/script/{script_id}/reorder")
async def reorder_characters(
    script_id: int,
    character_ids: List[int],
    db: AsyncSession = Depends(get_db)
):
    """重新排序角色"""
    for index, char_id in enumerate(character_ids):
        result = await db.execute(
            select(Character).where(
                Character.id == char_id,
                Character.script_id == script_id
            )
        )
        character = result.scalar_one_or_none()
        if character:
            character.sort_order = index
    
    await db.flush()
    return {"message": "排序已更新"}


class SaveTranslationRequest(BaseModel):
    """保存翻译请求"""
    key: str  # 翻译键，如 "appearance_prompt"
    translation: str  # 翻译内容


@router.post("/{character_id:int}/translations", response_model=CharacterResponse)
async def save_character_translation(
    character_id: int,
    request: SaveTranslationRequest,
    db: AsyncSession = Depends(get_db)
):
    """保存角色的翻译结果"""
    result = await db.execute(select(Character).where(Character.id == character_id))
    character = result.scalar_one_or_none()
    
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    # 更新翻译缓存
    translations = character.translations or {}
    translations[request.key] = request.translation
    character.translations = translations
    
    await db.flush()
    await db.refresh(character)
    return character


@router.delete("/{character_id:int}/translations/{key}", response_model=CharacterResponse)
async def delete_character_translation(
    character_id: int,
    key: str,
    db: AsyncSession = Depends(get_db)
):
    """删除角色的某个翻译"""
    result = await db.execute(select(Character).where(Character.id == character_id))
    character = result.scalar_one_or_none()
    
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    if character.translations and key in character.translations:
        translations = dict(character.translations)
        del translations[key]
        character.translations = translations if translations else None
        
        await db.flush()
        await db.refresh(character)
    
    return character


@router.post("/{character_id:int}/upload-image", response_model=CharacterResponse)
async def upload_character_image(
    character_id: int,
    file: UploadFile = File(...),
    image_type: str = "reference",  # reference or generated
    db: AsyncSession = Depends(get_db)
):
    """上传角色图片"""
    result = await db.execute(select(Character).where(Character.id == character_id))
    character = result.scalar_one_or_none()
    
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    # 确定保存路径
    # 保存到 static/images/characters/{id}/
    from backend.app.utils.paths import get_static_dir
    static_dir = get_static_dir()
    output_dir = static_dir / "images" / "characters" / str(character_id)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 生成文件名
    extension = os.path.splitext(file.filename)[1]
    if not extension:
        extension = ".jpg"
        
    filename = f"{image_type}_{int(os.path.getmtime(output_dir) if output_dir.exists() else 0)}{extension}"
    filepath = output_dir / filename
    
    # 保存文件
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    # 更新数据库
    image_url = f"/static/images/characters/{character_id}/{filename}"
    
    if image_type == "reference":
        character.reference_image = image_url
    else:
        character.generated_image = image_url
        
    await db.flush()
    await db.refresh(character)
    return character


@router.delete("/{character_id:int}/image", response_model=CharacterResponse)
async def delete_character_image(
    character_id: int,
    image_type: str = "generated",
    db: AsyncSession = Depends(get_db)
):
    """删除角色当前图片（默认删除生成图），并清理本地文件"""
    result = await db.execute(select(Character).where(Character.id == character_id))
    character = result.scalar_one_or_none()
    
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    # 确定删除字段
    if image_type == "reference":
        url = character.reference_image
        source_field = None
        set_null = lambda c: setattr(c, "reference_image", None)
    else:
        url = character.generated_image
        source_field = "generated_image_source_url"
        set_null = lambda c: setattr(c, "generated_image", None)
    
    # 删除本地文件
    if url and url.startswith("/static/"):
        from backend.app.utils.paths import get_static_dir
        rel = url[len("/static/"):]
        static_dir = get_static_dir()
        fp = static_dir / rel
        try:
            if fp.exists():
                fp.unlink()
        except Exception:
            pass
    
    # 清空数据库字段
    set_null(character)
    if source_field:
        setattr(character, source_field, None)
    
    await db.flush()
    await db.refresh(character)
    return character

@router.post("/{character_id:int}/generate-image", response_model=CharacterResponse)
async def generate_character_image(
    character_id: int,
    model_type: str = "jimo",
    prompt: str = None,
    db: AsyncSession = Depends(get_db)
):
    """生成角色图片"""
    result = await db.execute(select(Character).where(Character.id == character_id))
    character = result.scalar_one_or_none()
    
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
        
    # 如果没有提供prompt，使用角色的 appearance_prompt 或 appearance
    if not prompt:
        prompt = character.appearance_prompt or character.appearance
        
    if not prompt:
        raise HTTPException(status_code=400, detail="角色没有外貌描述或提示词")
        
    # 确保生成正面人物图像
    if "front view" not in prompt.lower() and "正面" not in prompt:
        prompt = f"Front view, looking at camera, {prompt}"
        
    logging.info(f"--------------------------------------------------", flush=True)
    logging.info(f"[Image Gen Input] Prompt:", flush=True)
    logging.info(prompt, flush=True)
    logging.info(f"--------------------------------------------------", flush=True)
        
    # 准备保存参数
    output_dir = f"characters/{character_id}"
    filename = f"generated_{model_type}.jpg"
    
    # 调用生图服务
    res = await image_service.generate_image_with_source(
        prompt=prompt,
        model_type=model_type,
        scene_id=None,
        frame_type=None,
        output_dir=output_dir,
        filename=filename,
        aspect_ratio="9:16" # 角色图通常是竖构图
    )
    image_url = res[0] if res else None
    source_url = res[1] if res else None
    
    logging.info(f"--------------------------------------------------", flush=True)
    logging.info(f"[Image Gen Output] Saved", flush=True)
    logging.info(f"--------------------------------------------------", flush=True)
    
    if not image_url:
        raise HTTPException(status_code=500, detail="图片生成失败")
        
    # 更新数据库
    character.generated_image = image_url
    character.generated_image_source_url = source_url
    
    await db.flush()
    await db.refresh(character)
    return character
