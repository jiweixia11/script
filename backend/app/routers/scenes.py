from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Response
from urllib.parse import quote
import json
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified
from typing import List, Optional
from pydantic import BaseModel

from backend.app.models import get_db, Scene, Script, Episode, Chapter, Character
from backend.app.schemas import SceneCreate, SceneUpdate, SceneResponse, GeneratePromptsRequest, GenerateImageRequest
from backend.app.services.prompt_service import prompt_service
from backend.app.services.llm_service import llm_service
from backend.app.services.image_service import image_service


class TranslateRequest(BaseModel):
    """翻译请求"""
    text: str
    target_lang: str = "zh"

router = APIRouter(prefix="/scenes", tags=["分镜管理"])

@router.get("/{scene_id:int}/media")
async def get_scene_media(scene_id: int, db: AsyncSession = Depends(get_db)):
    """获取分镜的媒体资源URL"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    return {
        "start_frame_preview": scene.start_frame_preview,
        "end_frame_preview": scene.end_frame_preview,
        "video_url": scene.video_url,
        "narration_audio": scene.narration_audio,
    }

@router.post("/{scene_id:int}/media")
async def upload_scene_media(
    scene_id: int,
    start_image: UploadFile | None = File(default=None),
    end_image: UploadFile | None = File(default=None),
    video: UploadFile | None = File(default=None),
    db: AsyncSession = Depends(get_db)
):
    """上传分镜首尾帧图片与视频"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    # 使用统一的静态目录路径
    from backend.app.utils.paths import get_static_dir
    import os
    from pathlib import Path
    
    base_dir = get_static_dir()
    base_dir.mkdir(parents=True, exist_ok=True)
    
    async def save_upload(u: UploadFile, out_dir: Path, name: str) -> str:
        out_dir.mkdir(parents=True, exist_ok=True)
        ext = ""
        if u.filename and "." in u.filename:
            ext = "." + u.filename.split(".")[-1].lower()
        else:
            ct = (u.content_type or "").lower()
            if "jpeg" in ct:
                ext = ".jpg"
            elif "png" in ct:
                ext = ".png"
            elif "webp" in ct:
                ext = ".webp"
            elif "mp4" in ct:
                ext = ".mp4"
            elif "quicktime" in ct or "mov" in ct:
                ext = ".mov"
            else:
                ext = ".bin"
        out_path = out_dir / f"{name}{ext}"
        data = await u.read()
        with open(out_path, "wb") as f:
            f.write(data)
        # 生成 URL 路径（相对于 static 目录）
        rel_path = out_path.relative_to(base_dir)
        url = f"/static/{rel_path.as_posix()}"
        return url
    
    updated = {}
    if start_image:
        img_dir = base_dir / "images" / "scenes" / str(scene_id)
        url = await save_upload(start_image, img_dir, "start")
        scene.start_frame_preview = url
        updated["start_frame_preview"] = url
    if end_image:
        img_dir = base_dir / "images" / "scenes" / str(scene_id)
        url = await save_upload(end_image, img_dir, "end")
        scene.end_frame_preview = url
        updated["end_frame_preview"] = url
    if video:
        vid_dir = base_dir / "video" / "scenes" / str(scene_id)
        url = await save_upload(video, vid_dir, "main")
        scene.video_url = url
        updated["video_url"] = url
    await db.flush()
    return {
        **updated,
        "narration_audio": scene.narration_audio,
    }

@router.get("/script/{script_id}", response_model=List[SceneResponse])
async def list_scenes_by_script(
    script_id: int,
    chapter: int = None,
    db: AsyncSession = Depends(get_db)
):
    """获取剧本的所有分镜（兼容旧结构）"""
    query = select(Scene).where(Scene.script_id == script_id)
    
    if chapter:
        query = query.where(Scene.chapter == chapter)
    
    query = query.order_by(Scene.sort_order, Scene.chapter, Scene.scene_number)
    result = await db.execute(query)
    
    return result.scalars().all()


@router.get("/episode/{episode_id}", response_model=List[SceneResponse])
async def list_scenes_by_episode(
    episode_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取情节的所有分镜"""
    query = select(Scene).where(Scene.episode_id == episode_id).order_by(Scene.sort_order)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/{scene_id:int}", response_model=SceneResponse)
async def get_scene(scene_id: int, db: AsyncSession = Depends(get_db)):
    """获取单个分镜详情"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    return scene


@router.post("/script/{script_id}", response_model=SceneResponse)
async def create_scene(
    script_id: int,
    scene_data: SceneCreate,
    db: AsyncSession = Depends(get_db)
):
    """为剧本添加新分镜（兼容旧结构）"""
    # 检查剧本是否存在
    result = await db.execute(select(Script).where(Script.id == script_id))
    script = result.scalar_one_or_none()
    if not script:
        raise HTTPException(status_code=404, detail="剧本不存在")
    
    # 获取最大排序值
    max_order_result = await db.execute(
        select(Scene.sort_order)
        .where(Scene.script_id == script_id)
        .order_by(Scene.sort_order.desc())
        .limit(1)
    )
    max_order = max_order_result.scalar() or 0
    
    scene = Scene(
        script_id=script_id, 
        sort_order=max_order + 1,
        **scene_data.model_dump()
    )
    db.add(scene)
    await db.flush()
    await db.refresh(scene)
    return scene


class GenerateEnvImageRequest(BaseModel):
    model_type: str = "jimo"


@router.post("/{scene_id:int}/generate-environment-image", response_model=SceneResponse)
async def generate_environment_image(
    scene_id: int,
    request: GenerateEnvImageRequest,
    db: AsyncSession = Depends(get_db)
):
    """生成场景背景图片"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
        
    # 构建环境提示词 - 直接使用环境字段
    env = scene.environment or {}
    items = scene.key_items or []
    
    prompt_parts = []
    
    # 按顺序添加环境信息
    if env.get("location"):
        prompt_parts.append(f"地点: {env['location']}")
    if env.get("time"):
        prompt_parts.append(f"时间: {env['time']}")
    if env.get("weather"):
        prompt_parts.append(f"天气: {env['weather']}")
    if env.get("lighting"):
        prompt_parts.append(f"光线: {env['lighting']}")
    if env.get("atmosphere"):
        prompt_parts.append(f"氛围: {env['atmosphere']}")
    if env.get("description"):
        prompt_parts.append(f"环境描述: {env['description']}")
        
    # 添加关键物品信息
    if items:
        item_descs = []
        for item in items:
            name = item.get("name", "")
            desc = item.get("description", "")
            if name and desc:
                item_descs.append(f"{name}({desc})")
            elif name:
                item_descs.append(name)
        if item_descs:
            prompt_parts.append(f"关键物品: {', '.join(item_descs)}")
            
    prompt = scene.environment_prompt or " ".join(prompt_parts)
    
    if not prompt:
        raise HTTPException(status_code=400, detail="场景环境信息为空，无法生成背景图")
        
    print(f"--------------------------------------------------", flush=True)
    print(f"[Environment Image Input] Prompt:", flush=True)
    print(prompt, flush=True)
    print(f"--------------------------------------------------", flush=True)
        
    # 准备保存参数
    output_dir = f"scenes/{scene_id}/environment"
    filename = f"background_{request.model_type}.jpg"
    
    # 调用生图服务
    res = await image_service.generate_image_with_source(
        prompt=prompt,
        model_type=request.model_type,
        scene_id=scene_id,
        frame_type="environment",
        output_dir=output_dir,
        filename=filename,
        aspect_ratio="16:9"
    )
    image_url = res[0] if res else None
    source_url = res[1] if res else None
    
    print(f"--------------------------------------------------", flush=True)
    print(f"[Environment Image Output] Saved", flush=True)
    print(f"--------------------------------------------------", flush=True)
    
    if not image_url:
        raise HTTPException(status_code=500, detail="背景图片生成失败")
        
    # 更新场景背景图URL
    environment = dict(scene.environment or {})
    environment["image_url"] = image_url
    environment["image_source_url"] = source_url
    scene.environment = environment
    flag_modified(scene, "environment")
    
    await db.flush()
    await db.refresh(scene)
    return scene


@router.post("/episode/{episode_id}", response_model=SceneResponse)
async def create_scene_in_episode(
    episode_id: int,
    scene_data: SceneCreate,
    db: AsyncSession = Depends(get_db)
):
    """在情节中添加新分镜"""
    # 检查情节是否存在
    result = await db.execute(select(Episode).where(Episode.id == episode_id))
    episode = result.scalar_one_or_none()
    if not episode:
        raise HTTPException(status_code=404, detail="情节不存在")
    
    # 获取情节所属的章节和剧本
    from backend.app.models import Chapter
    chapter_result = await db.execute(select(Chapter).where(Chapter.id == episode.chapter_id))
    chapter = chapter_result.scalar_one_or_none()
    
    # 获取最大排序值
    max_order_result = await db.execute(
        select(Scene.sort_order)
        .where(Scene.episode_id == episode_id)
        .order_by(Scene.sort_order.desc())
        .limit(1)
    )
    max_order = max_order_result.scalar() or 0
    
    scene_dict = scene_data.model_dump()
    scene_dict['episode_id'] = episode_id
    scene_dict['script_id'] = chapter.script_id if chapter else None
    
    scene = Scene(
        sort_order=max_order + 1,
        **scene_dict
    )
    db.add(scene)
    await db.flush()
    await db.refresh(scene)
    return scene


@router.put("/{scene_id:int}", response_model=SceneResponse)
async def update_scene(
    scene_id: int,
    scene_data: SceneUpdate,
    db: AsyncSession = Depends(get_db)
):
    """更新分镜信息"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    update_data = scene_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(scene, key, value)
    
    await db.flush()
    await db.refresh(scene)
    return scene


@router.delete("/{scene_id:int}")
async def delete_scene(scene_id: int, db: AsyncSession = Depends(get_db)):
    """删除分镜"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    await db.delete(scene)
    return {"message": "分镜已删除"}


@router.post("/{scene_id:int}/generate-prompts", response_model=SceneResponse)
async def generate_scene_prompts(
    scene_id: int,
    request: GeneratePromptsRequest,
    db: AsyncSession = Depends(get_db)
):
    """为分镜生成提示词"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    # 生成提示词（支持指定生成器 ID）
    prompts = await prompt_service.generate_scene_prompts(
        db=db,
        scene=scene,
        model_types=request.model_types,
        generate_video=request.generate_video_prompt,
        generator_ids=request.generator_ids,
        video_generator_id=request.video_generator_id
    )
    
    # 更新场景
    scene.start_frame_prompt = prompts.get("start_frame_prompt")
    scene.end_frame_prompt = prompts.get("end_frame_prompt")
    scene.image_prompts = prompts.get("image_prompts")
    if "video_prompt" in prompts:
        scene.video_prompt = prompts.get("video_prompt")
    
    await db.flush()
    await db.refresh(scene)
    return scene


@router.post("/script/{script_id}/generate-all-prompts")
async def generate_all_prompts(
    script_id: int,
    model_types: List[str] = ["flux"],
    generate_video: bool = True,
    db: AsyncSession = Depends(get_db)
):
    """为剧本的所有分镜批量生成提示词"""
    result = await db.execute(
        select(Scene)
        .where(Scene.script_id == script_id)
        .order_by(Scene.chapter, Scene.scene_number)
    )
    scenes = result.scalars().all()
    
    if not scenes:
        raise HTTPException(status_code=404, detail="剧本没有分镜")
    
    updated_count = 0
    for scene in scenes:
        prompts = await prompt_service.generate_scene_prompts(
            db=db,
            scene=scene,
            model_types=model_types,
            generate_video=generate_video
        )
        
        scene.start_frame_prompt = prompts.get("start_frame_prompt")
        scene.end_frame_prompt = prompts.get("end_frame_prompt")
        scene.image_prompts = prompts.get("image_prompts")
        if "video_prompt" in prompts:
            scene.video_prompt = prompts.get("video_prompt")
        
        updated_count += 1
    
    await db.flush()
    
    return {
        "message": f"已为 {updated_count} 个分镜生成提示词",
        "updated_count": updated_count
    }


@router.post("/translate")
async def translate_prompt(request: TranslateRequest):
    """翻译提示词为中文"""
    if not request.text:
        raise HTTPException(status_code=400, detail="文本不能为空")
    
    translation = await llm_service.translate_prompt(
        prompt=request.text,
        target_lang=request.target_lang
    )
    
    return {
        "original": request.text,
        "translation": translation,
        "target_lang": request.target_lang
    }


class SaveTranslationRequest(BaseModel):
    """保存翻译请求"""
    key: str  # 翻译键，如 "flux-start", "video-main"
    translation: str  # 翻译内容


@router.post("/{scene_id:int}/translations", response_model=SceneResponse)
async def save_translation(
    scene_id: int,
    request: SaveTranslationRequest,
    db: AsyncSession = Depends(get_db)
):
    """保存分镜的翻译结果"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    # 更新翻译缓存 - 创建新字典确保 SQLAlchemy 检测到变化
    translations = dict(scene.translations) if scene.translations else {}
    translations[request.key] = request.translation
    scene.translations = translations
    flag_modified(scene, "translations")
    
    await db.flush()
    await db.refresh(scene)
    return scene


@router.delete("/{scene_id:int}/translations/{key}", response_model=SceneResponse)
async def delete_translation(
    scene_id: int,
    key: str,
    db: AsyncSession = Depends(get_db)
):
    """删除分镜的某个翻译"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    if scene.translations and key in scene.translations:
        translations = dict(scene.translations)
        del translations[key]
        scene.translations = translations if translations else None
        
        await db.flush()
        await db.refresh(scene)
    
    return scene


# ==================== 台词管理 ====================

class DialogueItem(BaseModel):
    """台词项（扩展版）"""
    type: str = "dialogue"  # 类型：narration（旁白）、inner_monologue（内心独白）、dialogue（角色台词）
    character: str = ""  # 角色名（旁白和内心独白可为空或特殊标记）
    line: str  # 台词内容
    timestamp: Optional[float] = None  # 时间戳（秒），用于排序
    audio_url: Optional[str] = None  # 音频URL


class UpdateDialoguesRequest(BaseModel):
    """更新台词请求"""
    dialogues: List[DialogueItem]


@router.post("/{scene_id:int}/extract-dialogues", response_model=SceneResponse)
async def extract_dialogues(
    scene_id: int,
    db: AsyncSession = Depends(get_db)
):
    """从场景内容中提取台词（扩展版：旁白、内心独白、角色台词）"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    if not scene.content:
        raise HTTPException(status_code=400, detail="场景内容为空，无法提取台词")
    
    # 提取所有内容（旁白、内心独白、角色台词）
    dialogues = await llm_service.extract_dialogues(scene.content)
    
    # 按时间戳排序
    dialogues.sort(key=lambda x: x.get("timestamp", 0))
    
    # 保存到数据库
    scene.dialogues = dialogues
    
    # 为旁白生成音频（只处理 type=narration 的内容）
    narrations = [d for d in dialogues if d.get("type") == "narration"]
    if narrations:
        from backend.app.services.audio_service import audio_service
        # 合并所有旁白文本
        narration_text = " ".join([d.get("line", "") for d in narrations])
        # 旁白音色
        narrator_voice = "zh-CN-YunyangNeural"
        audio_path = await audio_service.generate_audio(
            text=narration_text,
            voice=narrator_voice
        )
        if audio_path:
            scene.narration_audio = audio_path
    
    await db.flush()
    await db.refresh(scene)
    return scene


@router.put("/{scene_id:int}/dialogues", response_model=SceneResponse)
async def update_dialogues(
    scene_id: int,
    request: UpdateDialoguesRequest,
    db: AsyncSession = Depends(get_db)
):
    """更新场景的台词列表"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    # 更新台词列表
    scene.dialogues = [d.model_dump() for d in request.dialogues]
    
    await db.flush()
    await db.refresh(scene)
    return scene


@router.delete("/{scene_id:int}/dialogues", response_model=SceneResponse)
async def clear_dialogues(
    scene_id: int,
    db: AsyncSession = Depends(get_db)
):
    """清空场景的台词列表"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    scene.dialogues = None
    
    await db.flush()
    await db.refresh(scene)
    return scene


# ==================== 场景扩写 ====================

@router.post("/{scene_id:int}/expand", response_model=SceneResponse)
async def expand_scene_content(
    scene_id: int,
    db: AsyncSession = Depends(get_db)
):
    """扩写场景描述，参考整个剧本保持剧情连贯性"""
    # 获取当前场景
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    if not scene.content:
        raise HTTPException(status_code=400, detail="场景内容为空，无法扩写")
    
    # 获取剧本信息
    script = None
    if scene.script_id:
        script_result = await db.execute(select(Script).where(Script.id == scene.script_id))
        script = script_result.scalar_one_or_none()
    
    # 获取角色列表
    characters = []
    if scene.script_id:
        char_result = await db.execute(
            select(Character).where(Character.script_id == scene.script_id)
        )
        characters = char_result.scalars().all()
    
    # 构建剧本上下文
    script_context = {
        "title": script.title if script else "未命名",
        "genre": script.genre if script else "未知",
        "synopsis": script.description if script else "",
        "characters": [
            {
                "name": char.name,
                "role_type": char.role_type or "",
                "description": char.appearance or char.personality or ""
            }
            for char in characters
        ],
        "dialogues": scene.dialogues or []
    }
    
    # 获取章节和情节信息
    if scene.episode_id:
        episode_result = await db.execute(select(Episode).where(Episode.id == scene.episode_id))
        episode = episode_result.scalar_one_or_none()
        if episode:
            script_context["episode_info"] = f"情节 {episode.episode_number}：{episode.title or ''}\n描述：{episode.description or ''}"
            
            # 获取章节信息
            chapter_result = await db.execute(select(Chapter).where(Chapter.id == episode.chapter_id))
            chapter = chapter_result.scalar_one_or_none()
            if chapter:
                script_context["chapter_info"] = f"第 {chapter.chapter_number} 章：{chapter.title or ''}\n概要：{chapter.summary or ''}"
            
            # 获取前后场景
            prev_scene_result = await db.execute(
                select(Scene)
                .where(Scene.episode_id == scene.episode_id)
                .where(Scene.sort_order < scene.sort_order)
                .order_by(Scene.sort_order.desc())
                .limit(1)
            )
            prev_scene = prev_scene_result.scalar_one_or_none()
            if prev_scene:
                script_context["prev_scene"] = f"标题：{prev_scene.title or ''}\n内容：{prev_scene.content or ''}"
            
            next_scene_result = await db.execute(
                select(Scene)
                .where(Scene.episode_id == scene.episode_id)
                .where(Scene.sort_order > scene.sort_order)
                .order_by(Scene.sort_order.asc())
                .limit(1)
            )
            next_scene = next_scene_result.scalar_one_or_none()
            if next_scene:
                script_context["next_scene"] = f"标题：{next_scene.title or ''}\n内容：{next_scene.content or ''}"
    
    # 调用 LLM 扩写
    expanded = await llm_service.expand_scene_content(
        scene_content=scene.content,
        scene_title=scene.title or "",
        scene_mood=scene.mood or "",
        script_context=script_context
    )
    
    # 更新场景内容和台词
    import re
    def _strip_dialogue_lines(text: str) -> str:
        lines = text.splitlines()
        kept = []
        p1 = re.compile(r'^\s*【[^】]+】[：:]\s*[“"「][^”"」]+[”"」]\s*$')
        p2 = re.compile(r'^\s*[^：:\s]{1,10}[：:]\s*[“"「][^”"」]+[”"」]\s*$')
        for ln in lines:
            if p1.match(ln) or p2.match(ln):
                continue
            kept.append(ln)
        return "\n".join(kept)
    scene.content = _strip_dialogue_lines(expanded.get("content", scene.content))
    
    await db.flush()
    await db.refresh(scene)
    return scene


# ==================== 环境与物品 ====================

@router.post("/{scene_id:int}/extract-environment", response_model=SceneResponse)
async def extract_scene_environment(
    scene_id: int,
    db: AsyncSession = Depends(get_db)
):
    """从场景内容中提取环境信息和关键物品"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    if not scene.content:
        raise HTTPException(status_code=400, detail="场景内容为空，无法提取")
    
    # 调用 LLM 提取环境信息
    extracted = await llm_service.extract_environment(
        scene_content=scene.content,
        scene_title=scene.title or ""
    )
    
    # 更新场景
    scene.environment = extracted.get("environment", {})
    scene.key_items = extracted.get("key_items", [])
    
    await db.flush()
    await db.refresh(scene)
    return scene


@router.put("/{scene_id:int}/environment", response_model=SceneResponse)
async def update_scene_environment(
    scene_id: int,
    environment: dict,
    key_items: list,
    db: AsyncSession = Depends(get_db)
):
    """更新场景的环境信息和关键物品"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    scene.environment = environment
    scene.key_items = key_items
    
    await db.flush()
    await db.refresh(scene)
    return scene


class EnvironmentUpdateRequest(BaseModel):
    environment: Optional[dict] = None
    key_items: Optional[list] = None


@router.patch("/{scene_id:int}/environment", response_model=SceneResponse)
async def patch_scene_environment(
    scene_id: int,
    request: EnvironmentUpdateRequest,
    db: AsyncSession = Depends(get_db)
):
    """部分更新场景的环境信息和关键物品"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    if request.environment is not None:
        scene.environment = request.environment
    if request.key_items is not None:
        scene.key_items = request.key_items
    
    await db.flush()
    await db.refresh(scene)
    return scene


class GenerateEnvPromptRequest(BaseModel):
    model_type: str = "flux"
    generator_id: Optional[int] = None


@router.post("/{scene_id:int}/generate-environment-prompt", response_model=SceneResponse)
async def generate_environment_prompt(
    scene_id: int,
    request: GenerateEnvPromptRequest,
    db: AsyncSession = Depends(get_db)
):
    """生成环境和物品的提示词"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    environment = scene.environment or {}
    key_items = scene.key_items or []
    
    if not environment and not key_items:
        raise HTTPException(status_code=400, detail="请先提取环境信息")
    
    # 获取生成器的系统提示词
    generator_prompt = None
    if request.generator_id:
        from ..models.prompt_generator import PromptGenerator
        gen_result = await db.execute(
            select(PromptGenerator).where(PromptGenerator.id == request.generator_id)
        )
        generator = gen_result.scalar_one_or_none()
        if generator:
            generator_prompt = generator.system_prompt
    
    # 调用 LLM 生成提示词
    prompts = await llm_service.generate_environment_prompt(
        environment=environment,
        key_items=key_items,
        model_type=request.model_type,
        generator_prompt=generator_prompt
    )
    
    # 更新场景
    scene.environment_prompt = prompts.get("environment_prompt", "")
    scene.items_prompt = prompts.get("items_prompt", "")
    
    await db.flush()
    await db.refresh(scene)
    return scene


@router.delete("/{scene_id:int}/environment", response_model=SceneResponse)
async def clear_scene_environment(
    scene_id: int,
    db: AsyncSession = Depends(get_db)
):
    """清空场景的环境信息"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    scene.environment = None
    scene.key_items = None
    scene.environment_prompt = None
    scene.items_prompt = None
    
    await db.flush()
    await db.refresh(scene)
    return scene


@router.post("/{scene_id:int}/expand-environment", response_model=SceneResponse)
async def expand_environment(
    scene_id: int,
    db: AsyncSession = Depends(get_db)
):
    """扩写环境描述和关键物品描述，保持与剧本逻辑一致"""
    from sqlalchemy.orm import selectinload
    
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    environment = scene.environment or {}
    key_items = scene.key_items or []
    
    if not environment and not key_items:
        raise HTTPException(status_code=400, detail="请先提取环境信息")
    
    # 构建剧本上下文
    script_context = {
        "scene_title": scene.title or "",
        "scene_content": scene.content or ""
    }
    
    # 获取剧本信息
    if scene.script_id:
        script_result = await db.execute(
            select(Script)
            .options(selectinload(Script.characters))
            .where(Script.id == scene.script_id)
        )
        script = script_result.scalar_one_or_none()
        if script:
            script_context["title"] = script.title
            script_context["genre"] = script.genre or ""
            script_context["synopsis"] = script.description or ""
    
    # 获取章节和情节信息
    if scene.episode_id:
        episode_result = await db.execute(select(Episode).where(Episode.id == scene.episode_id))
        episode = episode_result.scalar_one_or_none()
        if episode:
            script_context["episode_info"] = f"第 {episode.episode_number} 情节：{episode.title or ''}\n描述：{episode.description or ''}"
            
            chapter_result = await db.execute(select(Chapter).where(Chapter.id == episode.chapter_id))
            chapter = chapter_result.scalar_one_or_none()
            if chapter:
                script_context["chapter_info"] = f"第 {chapter.chapter_number} 章：{chapter.title or ''}\n概要：{chapter.summary or ''}"
    
    # 调用 LLM 扩写
    expanded = await llm_service.expand_environment(
        environment=environment,
        key_items=key_items,
        script_context=script_context
    )
    
    # 更新场景
    if expanded.get("environment"):
        scene.environment = expanded["environment"]
    if expanded.get("key_items"):
        scene.key_items = expanded["key_items"]
    
    await db.flush()
    await db.refresh(scene)
    return scene


class GenerateItemPromptRequest(BaseModel):
    item_index: int
    model_type: str = "flux"
    generator_id: Optional[int] = None


@router.post("/{scene_id:int}/generate-item-prompt", response_model=SceneResponse)
async def generate_item_prompt(
    scene_id: int,
    request: GenerateItemPromptRequest,
    db: AsyncSession = Depends(get_db)
):
    """为单个关键物品生成提示词"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    key_items = scene.key_items or []
    
    if request.item_index < 0 or request.item_index >= len(key_items):
        raise HTTPException(status_code=400, detail="物品索引无效")
    
    item = key_items[request.item_index]
    environment = scene.environment or {}
    
    # 获取生成器的系统提示词
    generator_prompt = None
    if request.generator_id:
        from ..models.prompt_generator import PromptGenerator
        gen_result = await db.execute(
            select(PromptGenerator).where(PromptGenerator.id == request.generator_id)
        )
        generator = gen_result.scalar_one_or_none()
        if generator:
            generator_prompt = generator.system_prompt
    
    # 调用 LLM 生成单个物品提示词
    prompt = await llm_service.generate_item_prompt(
        item=item,
        environment=environment,
        scene_content=scene.content or "",
        model_type=request.model_type,
        generator_prompt=generator_prompt
    )
    
    # 更新物品的提示词 - 需要创建新列表以确保 SQLAlchemy 检测到变化
    updated_items = list(key_items)
    updated_items[request.item_index] = {**updated_items[request.item_index], "prompt": prompt}
    scene.key_items = updated_items
    flag_modified(scene, "key_items")
    
    await db.flush()
    await db.refresh(scene)
    return scene


@router.post("/{scene_id:int}/generate-all-item-prompts", response_model=SceneResponse)
async def generate_all_item_prompts(
    scene_id: int,
    request: GenerateEnvPromptRequest,
    db: AsyncSession = Depends(get_db)
):
    """为所有关键物品生成提示词"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    key_items = scene.key_items or []
    
    if not key_items:
        raise HTTPException(status_code=400, detail="没有关键物品")
    
    environment = scene.environment or {}
    
    # 获取生成器的系统提示词
    generator_prompt = None
    if request.generator_id:
        from ..models.prompt_generator import PromptGenerator
        gen_result = await db.execute(
            select(PromptGenerator).where(PromptGenerator.id == request.generator_id)
        )
        generator = gen_result.scalar_one_or_none()
        if generator:
            generator_prompt = generator.system_prompt
    
    # 为每个物品生成提示词 - 创建新列表以确保 SQLAlchemy 检测到变化
    updated_items = []
    for item in key_items:
        prompt = await llm_service.generate_item_prompt(
            item=item,
            environment=environment,
            scene_content=scene.content or "",
            model_type=request.model_type,
            generator_prompt=generator_prompt
        )
        updated_items.append({**item, "prompt": prompt})
    
    scene.key_items = updated_items
    flag_modified(scene, "key_items")
    
    await db.flush()
    await db.refresh(scene)
    return scene


# ==================== 图片生成 ====================

@router.post("/{scene_id:int}/generate-image", response_model=SceneResponse)
async def generate_scene_image(
    scene_id: int,
    request: GenerateImageRequest,
    db: AsyncSession = Depends(get_db),
    response: Response = None
):
    """为分镜生成图片（使用已生成的提示词）
    
    根据scene的image_prompts字段中对应模型的提示词生成图片
    """
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    prompt = request.prompt
    if not prompt:
        if request.frame_type == "start":
            prompt = scene.start_frame_prompt
        elif request.frame_type == "end":
            prompt = scene.end_frame_prompt
        if not prompt:
            image_prompts = scene.image_prompts or {}
            model_type = request.model_type.lower()
            
            if model_type in image_prompts:
                model_prompts = image_prompts[model_type]
                if isinstance(model_prompts, dict):
                    frame_key = f"{request.frame_type}_frame"
                    prompt = model_prompts.get(frame_key)
                else:
                    prompt = str(model_prompts)
        
        if not prompt:
            raise HTTPException(
                status_code=400,
                detail=f"分镜中未找到 {request.frame_type}_frame 提示词，请先在'提示词'标签页生成图片提示词"
            )
    def _filter_frame_prompt(text: str, frame: str) -> str:
        import re
        t = text or ""
        if frame == "start":
            m = re.search(r"【首帧[^】]*】(.*?)(?:【尾帧[^】]*】|$)", t, re.S)
            if m:
                return m.group(1).strip()
            # 若无标记，移除尾帧段
            t = re.sub(r"【尾帧[^】]*】.*$", "", t, flags=re.S).strip()
            return t
        else:
            m = re.search(r"【尾帧[^】]*】(.*)$", t, re.S)
            if m:
                return m.group(1).strip()
            # 若无标记，移除首帧段
            t = re.sub(r"^.*?【首帧[^】]*】", "", t, flags=re.S).strip()
            return t
    prompt = _filter_frame_prompt(prompt, request.frame_type)
    
    image_urls: list[str] = []
    image_labels: list[str] = []
    annotations: list[str] = []
    try:
        from ..models.character import Character
        char_images = []
        missing_names: list[str] = []
        missing_ids: list[str] = []
        if scene.script_id:
            char_result = await db.execute(
                select(Character).where(Character.script_id == scene.script_id)
            )
            characters = char_result.scalars().all()
            def priority(role: str | None) -> int:
                r = (role or "").lower()
                if r == "protagonist":
                    return 0
                if r == "supporting":
                    return 1
                if r == "antagonist":
                    return 2
                return 3
            dialogues = scene.dialogues or []
            mentioned = []
            for d in dialogues:
                name = (d.get("character") or "").strip()
                if name and name not in mentioned:
                    mentioned.append(name)
            # 补充：从当前帧提示词中检测出现的人物名称或别名（不补位，仅限出现者）
            detect_text = prompt or ""
            def norm(s: str) -> str:
                return s.strip().lower()
            name_map = {}
            for c in characters:
                name_map[norm(c.name or "")] = c
                if c.alias:
                    name_map[norm(c.alias)] = c
            for c in characters:
                nm = (c.name or "").strip()
                al = (c.alias or "").strip()
                if nm and nm in detect_text and nm not in mentioned:
                    mentioned.append(nm)
                elif al and al in detect_text and al not in mentioned:
                    mentioned.append(al)
            chosen = []
            chosen_keys = set()
            for n in mentioned:
                key = norm(n)
                c = name_map.get(key)
                if c:
                    url = c.reference_image or c.generated_image
                    if url and key not in chosen_keys:
                        chosen.append(c)
                        chosen_keys.add(key)
                    elif not url and c.name not in missing_names:
                        missing_names.append(c.name)
                        if c.id is not None:
                            missing_ids.append(str(c.id))
                if len(chosen) >= 3:
                    break
            for c in chosen:
                url = c.reference_image or c.generated_image
                char_images.append((c.name, url, c.role_type or ""))
        for idx, (name, url, role) in enumerate(char_images, start=1):
            image_urls.append(url)
            role_cn = {"protagonist": "主角", "supporting": "配角", "antagonist": "反派"}.get((role or "").lower(), "角色")
            annotations.append(f"图{idx}：人物（{role_cn}）{name}的正面参考图")
            image_labels.append(f"{name}人物图像")
        current_index = len(image_urls)

        env = scene.environment or {}
        env_url = env.get("image_url")
        if env_url:
            image_urls.append(env_url)
            annotations.append(f"图{current_index + 1}：场景背景参考图（{env.get('location') or ''}，{env.get('time') or ''}）")
            current_index += 1
            image_labels.append(f"{env.get('location') or ''}环境")

        async def is_first_scene_in_episode() -> bool:
            if not scene.episode_id:
                return False
            q = await db.execute(
                select(Scene)
                .where(Scene.episode_id == scene.episode_id)
                .order_by(Scene.sort_order.asc())
                .limit(1)
            )
            first = q.scalar_one_or_none()
            return first is not None and first.id == scene.id

        prev_frame_url = None
        if request.frame_type == "end":
            if scene.start_frame_prompt and scene.start_frame_preview:
                prev_frame_url = scene.start_frame_preview
                image_urls.append(prev_frame_url)
                annotations.append(f"图{current_index + 1}：当前场景的首帧参考图")
                current_index += 1
                image_labels.append("当前场首帧图片")
        elif request.frame_type == "start":
            if not (await is_first_scene_in_episode()):
                prev_scene_q = await db.execute(
                    select(Scene)
                    .where(Scene.episode_id == scene.episode_id)
                    .where(Scene.sort_order < scene.sort_order)
                    .order_by(Scene.sort_order.desc())
                    .limit(1)
                )
                prev_scene = prev_scene_q.scalar_one_or_none()
                if prev_scene and prev_scene.end_frame_preview:
                    prev_frame_url = prev_scene.end_frame_preview
                    image_urls.append(prev_frame_url)
                    annotations.append(f"图{current_index + 1}：上一场景的尾帧参考图")
                    current_index += 1
                    image_labels.append("上一场尾帧图片")

        annotated_header = "\n".join(annotations) if annotations else ""
        task_instruction = "请保持人物外观一致性与场景连续性，基于参考图生成当前帧。"
        composed_prompt = f"{annotated_header}\n{task_instruction}\n{prompt}".strip()

        print("--------------------------------------------------", flush=True)
        print("[Scene Image Gen Input]", flush=True)
        print(f"scene_id={scene_id} frame_type={request.frame_type} model_type={request.model_type}", flush=True)
        print("prompt:", flush=True)
        print(composed_prompt, flush=True)
        print("image_refs:", flush=True)
        print(image_labels or ["无参考图"], flush=True)
        print("--------------------------------------------------", flush=True)

        res = await image_service.generate_image_with_source(
            prompt=composed_prompt,
            model_type=request.model_type,
            scene_id=scene_id,
            frame_type=request.frame_type,
            aspect_ratio=request.aspect_ratio or "9:16",
            image_urls=image_urls,
            image_labels=image_labels
        )
        image_url = res[0] if res else None
        source_url = res[1] if res else None
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"图片生成失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"图片生成失败: {str(e)}")
    
    if missing_names:
        translations = dict(scene.translations or {})
        translations["missing_character_images"] = ",".join(missing_names)
        scene.translations = translations
    
    if not image_url:
        raise HTTPException(status_code=500, detail="图片生成失败，请检查API配置")
    
    print("--------------------------------------------------", flush=True)
    print("[Scene Image Gen Output]", flush=True)
    print(f"scene_id={scene_id} frame_type={request.frame_type}", flush=True)
    print("image_saved:", flush=True)
    print("[start frame]" if request.frame_type == "start" else "[end frame]", flush=True)
    print("--------------------------------------------------", flush=True)

    # 更新scene的预览图字段
    if request.frame_type == "start":
        scene.start_frame_preview = image_url
        scene.start_frame_source_url = source_url
    elif request.frame_type == "end":
        scene.end_frame_preview = image_url
        scene.end_frame_source_url = source_url
    else:
        raise HTTPException(status_code=400, detail="frame_type必须是'start'或'end'")
    
    await db.flush()
    await db.refresh(scene)
    return scene


@router.post("/{scene_id:int}/generate-both-images", response_model=SceneResponse)
async def generate_scene_both_images(
    scene_id: int,
    model_type: str,
    db: AsyncSession = Depends(get_db),
    response: Response = None
):
    """为分镜同时生成首帧和尾帧图片"""
    result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    # 获取提示词 - 优先使用通用的提示词字段
    start_prompt = scene.start_frame_prompt
    end_prompt = scene.end_frame_prompt
    
    # 如果没有通用提示词，尝试从特定模型的提示词中获取
    if not start_prompt or not end_prompt:
        image_prompts = scene.image_prompts or {}
        model_type_lower = model_type.lower()
        
        if model_type_lower in image_prompts:
            model_prompts = image_prompts[model_type_lower]
            if isinstance(model_prompts, dict):
                start_prompt = start_prompt or model_prompts.get("start_frame")
                end_prompt = end_prompt or model_prompts.get("end_frame")

    if not start_prompt or not end_prompt:
        raise HTTPException(
            status_code=400,
            detail="分镜中未找到首尾帧提示词，请先在'提示词'标签页生成图片提示词"
        )
    
    start_image_urls: list[str] = []
    start_image_labels: list[str] = []
    start_annotations: list[str] = []
    from ..models.character import Character
    char_images = []
    missing_names_start: list[str] = []
    missing_ids_start: list[str] = []
    if scene.script_id:
        char_result = await db.execute(
            select(Character).where(Character.script_id == scene.script_id)
        )
        characters = char_result.scalars().all()
        def priority(role: str | None) -> int:
            r = (role or "").lower()
            if r == "protagonist":
                return 0
            if r == "supporting":
                return 1
            if r == "antagonist":
                return 2
            return 3
        dialogues = scene.dialogues or []
        mentioned = []
        for d in dialogues:
            name = (d.get("character") or "").strip()
            if name and name not in mentioned:
                mentioned.append(name)
        def norm(s: str) -> str:
            return s.strip().lower()
        name_map = {}
        for c in characters:
            name_map[norm(c.name or "")] = c
            if c.alias:
                name_map[norm(c.alias)] = c
        chosen = []
        chosen_keys = set()
    for n in mentioned:
        key = norm(n)
        c = name_map.get(key)
        if c:
            url = c.reference_image or c.generated_image
            if url and key not in chosen_keys:
                chosen.append(c)
                chosen_keys.add(key)
            elif not url and c.name not in missing_names_start:
                missing_names_start.append(c.name)
                if c.id is not None:
                    missing_ids_start.append(str(c.id))
        if len(chosen) >= 3:
            break
        for c in chosen:
            url = c.reference_image or c.generated_image
            char_images.append((c.name, url, c.role_type or ""))
    for idx, (name, url, role) in enumerate(char_images, start=1):
        start_image_urls.append(url)
        start_image_labels.append(f"{name}人物图像")
        role_cn = {"protagonist": "主角", "supporting": "配角", "antagonist": "反派"}.get((role or "").lower(), "角色")
        start_annotations.append(f"图{idx}：人物（{role_cn}）{name}的正面参考图")
    start_current_index = len(start_image_urls)
    env = scene.environment or {}
    env_url = env.get("image_url")
    if env_url:
        start_image_urls.append(env_url)
        start_image_labels.append(f"{env.get('location') or ''}环境")
        start_annotations.append(f"图{start_current_index + 1}：场景背景参考图（{env.get('location') or ''}，{env.get('time') or ''}）")
        start_current_index += 1
    async def is_first_scene_in_episode() -> bool:
        if not scene.episode_id:
            return False
        q = await db.execute(
            select(Scene)
            .where(Scene.episode_id == scene.episode_id)
            .order_by(Scene.sort_order.asc())
            .limit(1)
        )
        first = q.scalar_one_or_none()
        return first is not None and first.id == scene.id
    if not (await is_first_scene_in_episode()):
        prev_scene_q = await db.execute(
            select(Scene)
            .where(Scene.episode_id == scene.episode_id)
            .where(Scene.sort_order < scene.sort_order)
            .order_by(Scene.sort_order.desc())
            .limit(1)
        )
        prev_scene = prev_scene_q.scalar_one_or_none()
        if prev_scene and prev_scene.end_frame_preview:
            start_image_urls.append(prev_scene.end_frame_preview)
            start_image_labels.append("上一场尾帧图片")
            start_annotations.append(f"图{start_current_index + 1}：上一场景的尾帧参考图")
            start_current_index += 1
    start_annotated_header = "\n".join(start_annotations) if start_annotations else ""
    start_instruction = "请保持人物外观一致性与场景连续性，基于参考图生成当前帧。"
    start_prompt = _filter_frame_prompt(start_prompt, "start")
    start_composed_prompt = f"{start_annotated_header}\n{start_instruction}\n{start_prompt}".strip()
    print("--------------------------------------------------", flush=True)
    print("[Scene Both Gen Input - START]", flush=True)
    print(f"scene_id={scene_id} model_type={model_type}", flush=True)
    print("prompt:", flush=True)
    print(start_composed_prompt, flush=True)
    print("image_refs:", flush=True)
    print(start_image_labels or ["无参考图"], flush=True)
    print("--------------------------------------------------", flush=True)
    start_res = await image_service.generate_image_with_source(
        prompt=start_composed_prompt,
        model_type=model_type,
        scene_id=scene_id,
        frame_type="start",
        aspect_ratio="9:16",
        image_urls=start_image_urls,
        image_labels=start_image_labels
    )
    start_image_url = start_res[0] if start_res else None
    start_source_url = start_res[1] if start_res else None
    
    end_image_urls: list[str] = []
    end_image_labels: list[str] = []
    end_annotations: list[str] = []
    char_images_end = []
    missing_names_end: list[str] = []
    missing_ids_end: list[str] = []
    if scene.script_id:
        char_result_end = await db.execute(
            select(Character).where(Character.script_id == scene.script_id)
        )
        characters_end = char_result_end.scalars().all()
        def priority_end(role: str | None) -> int:
            r = (role or "").lower()
            if r == "protagonist":
                return 0
            if r == "supporting":
                return 1
            if r == "antagonist":
                return 2
            return 3
        dialogues = scene.dialogues or []
        mentioned = []
        for d in dialogues:
            name = (d.get("character") or "").strip()
            if name and name not in mentioned:
                mentioned.append(name)
        def norm(s: str) -> str:
            return s.strip().lower()
        name_map = {}
        for c in characters_end:
            name_map[norm(c.name or "")] = c
            if c.alias:
                name_map[norm(c.alias)] = c
        chosen = []
        chosen_keys = set()
    for n in mentioned:
        key = norm(n)
        c = name_map.get(key)
        if c:
            url = c.reference_image or c.generated_image
            if url and key not in chosen_keys:
                chosen.append(c)
                chosen_keys.add(key)
            elif not url and c.name not in missing_names_end:
                missing_names_end.append(c.name)
                if c.id is not None:
                    missing_ids_end.append(str(c.id))
        if len(chosen) >= 3:
            break
        for c in chosen:
            url = c.reference_image or c.generated_image
            char_images_end.append((c.name, url, c.role_type or ""))
    for idx, (name, url, role) in enumerate(char_images_end, start=1):
        end_image_urls.append(url)
        end_image_labels.append(f"{name}人物图像")
        role_cn = {"protagonist": "主角", "supporting": "配角", "antagonist": "反派"}.get((role or "").lower(), "角色")
        end_annotations.append(f"图{idx}：人物（{role_cn}）{name}的正面参考图")
    end_current_index = len(end_image_urls)
    if env_url:
        end_image_urls.append(env_url)
        end_image_labels.append(f"{env.get('location') or ''}环境")
        end_annotations.append(f"图{end_current_index + 1}：场景背景参考图（{env.get('location') or ''}，{env.get('time') or ''}）")
        end_current_index += 1
    if scene.start_frame_prompt and scene.start_frame_preview:
        end_image_urls.append(scene.start_frame_preview)
        end_image_labels.append("当前场首帧图片")
        end_annotations.append(f"图{end_current_index + 1}：当前场景的首帧参考图")
        end_current_index += 1
    end_annotated_header = "\n".join(end_annotations) if end_annotations else ""
    end_instruction = "请保持人物外观一致性与场景连续性，基于参考图生成当前帧。"
    end_prompt = _filter_frame_prompt(end_prompt, "end")
    end_composed_prompt = f"{end_annotated_header}\n{end_instruction}\n{end_prompt}".strip()
    print("--------------------------------------------------", flush=True)
    print("[Scene Both Gen Input - END]", flush=True)
    print(f"scene_id={scene_id} model_type={model_type}", flush=True)
    print("prompt:", flush=True)
    print(end_composed_prompt, flush=True)
    print("image_refs:", flush=True)
    print(end_image_labels or ["无参考图"], flush=True)
    print("--------------------------------------------------", flush=True)
    end_res = await image_service.generate_image_with_source(
        prompt=end_composed_prompt,
        model_type=model_type,
        scene_id=scene_id,
        frame_type="end",
        aspect_ratio="9:16",
        image_urls=end_image_urls,
        image_labels=end_image_labels
    )
    end_image_url = end_res[0] if end_res else None
    end_source_url = end_res[1] if end_res else None
    
    if not start_image_url or not end_image_url:
        raise HTTPException(status_code=500, detail="图片生成失败，请检查API配置")
    
    print("--------------------------------------------------", flush=True)
    print("[Scene Both Gen Output]", flush=True)
    print(f"scene_id={scene_id}", flush=True)
    print("images_saved:", flush=True)
    print(["start frame", "end frame"], flush=True)
    print("--------------------------------------------------", flush=True)

    scene.start_frame_preview = start_image_url
    scene.start_frame_source_url = start_source_url
    scene.end_frame_preview = end_image_url
    scene.end_frame_source_url = end_source_url
    
    await db.flush()
    await db.refresh(scene)
    names = list({*missing_names_start, *missing_names_end})
    ids = list({*missing_ids_start, *missing_ids_end})
    if names:
        translations = dict(scene.translations or {})
        translations["missing_character_images"] = ",".join(names)
        scene.translations = translations
    return scene
