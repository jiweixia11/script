from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import flag_modified
from typing import List
import logging

from backend.app.models import get_db, Script, Scene, Character, Chapter, Episode
from backend.app.schemas import (
    ScriptCreate, ScriptUpdate, ScriptResponse, 
    ScriptListResponse, GenerateScriptRequest,
    GenerateOutlineRequest, GenerateChapterEpisodesRequest, GenerateEpisodeScenesRequest,
    ParseNovelRequest, ContinueParseNovelRequest, ContinueParseNovelResponse,
    ChapterResponse, EpisodeResponse
)
from backend.app.services.llm_service import llm_service
from backend.app.services.audio_service import audio_service
from pydantic import BaseModel

router = APIRouter(prefix="/scripts", tags=["剧本管理"])

class GenerateAllEpisodesRequest(BaseModel):
    episodes_count: int = 3


@router.get("/", response_model=List[ScriptListResponse])
async def list_scripts(
    skip: int = 0,
    limit: int = 20,
    db: AsyncSession = Depends(get_db)
):
    """获取剧本列表"""
    result = await db.execute(
        select(Script)
        .options(selectinload(Script.scenes), selectinload(Script.characters))
        .order_by(Script.updated_at.desc())
        .offset(skip)
        .limit(limit)
    )
    scripts = result.scalars().all()
    
    response = []
    for script in scripts:
        response.append(ScriptListResponse(
            id=script.id,
            title=script.title,
            description=script.description,
            genre=script.genre,
            total_chapters=script.total_chapters,
            created_at=script.created_at,
            updated_at=script.updated_at,
            scene_count=len(script.scenes),
            character_count=len(script.characters)
        ))
    return response


@router.get("/{script_id:int}", response_model=ScriptResponse)
async def get_script(script_id: int, db: AsyncSession = Depends(get_db)):
    """获取单个剧本详情"""
    try:
        logging.info(f"开始获取剧本详情: script_id={script_id}")
        
        result = await db.execute(
            select(Script)
            .options(
                # 保留 Script.scenes 预加载以避免序列化时的延迟加载问题
                # 新结构下分镜在情节下，script.scenes 通常为空，但仍需要预加载以避免序列化错误
                selectinload(Script.scenes),
                selectinload(Script.characters),
                selectinload(Script.chapters).selectinload(Chapter.episodes).selectinload(Episode.scenes)
            )
            .where(Script.id == script_id)
        )
        script = result.scalar_one_or_none()
        
        if not script:
            logging.warning(f"剧本不存在: script_id={script_id}")
            raise HTTPException(status_code=404, detail="剧本不存在")
        
        logging.info(f"成功获取剧本详情: script_id={script_id}, chapters_count={len(script.chapters) if script.chapters else 0}, characters_count={len(script.characters) if script.characters else 0}")
        return script
    except HTTPException:
        raise
    except Exception as e:
        # 记录错误并返回更友好的错误信息
        error_detail = str(e)
        error_type = type(e).__name__
        if "ResponseValidationError" in error_type or "ValidationError" in error_type:
            # 如果是验证错误，记录更多详细信息
            if hasattr(e, 'errors') and callable(e.errors):
                errors_list = e.errors()
                logging.error(f"获取剧本详情失败: script_id={script_id}, 验证错误数量: {len(errors_list)}")
                for i, err in enumerate(errors_list[:10]):  # 只记录前10个错误
                    logging.error(f"  验证错误 {i+1}: {err}")
                if len(errors_list) > 10:
                    logging.error(f"  ... 还有 {len(errors_list) - 10} 个验证错误")
            error_detail = "数据验证失败，请检查数据完整性"
        logging.error(f"获取剧本详情失败: script_id={script_id}, error_type={error_type}, error={error_detail}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取剧本详情失败: {error_detail}")


@router.post("/", response_model=ScriptResponse)
async def create_script(
    script_data: ScriptCreate,
    db: AsyncSession = Depends(get_db)
):
    """创建新剧本（手动创建）"""
    script = Script(**script_data.model_dump())
    db.add(script)
    await db.flush()
    
    # 重新加载带有所有关联的对象
    result = await db.execute(
        select(Script)
        .options(
            selectinload(Script.scenes), 
            selectinload(Script.characters),
            selectinload(Script.chapters).selectinload(Chapter.episodes).selectinload(Episode.scenes)
        )
        .where(Script.id == script.id)
    )
    return result.scalar_one()


@router.post("/generate-outline", response_model=ScriptResponse)
async def generate_outline(
    request: GenerateOutlineRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    分步生成 - 第一步：生成剧本大纲
    只生成剧本基本信息、角色和章节概要（不包含情节和分镜）
    """
    
    # 调用大模型生成大纲
    generated = await llm_service.generate_outline(
        description=request.description,
        genre=request.genre,
        style=request.style,
        chapters=request.chapters or 3,
        db=db
    )
    
    # 规范化返回，确保章节与角色结构完整
    requested_chapters = request.chapters or 3
    chapters_list = generated.get("chapters")
    if not isinstance(chapters_list, list) or len(chapters_list) == 0:
        chapters_list = [{"chapter_number": i + 1, "title": f"第 {i + 1} 章", "summary": ""} for i in range(requested_chapters)]
    else:
        # 填充缺失字段并保证长度至少为 requested_chapters
        normalized = []
        for i in range(max(len(chapters_list), requested_chapters)):
            raw = chapters_list[i] if i < len(chapters_list) and isinstance(chapters_list[i], dict) else {}
            normalized.append({
                "chapter_number": raw.get("chapter_number") or (i + 1),
                "title": (raw.get("title") or f"第 {i + 1} 章"),
                "summary": raw.get("summary") or ""
            })
        chapters_list = normalized
    characters_list = generated.get("characters")
    if not isinstance(characters_list, list):
        characters_list = [{"name": "主角", "description": ""}]
    
    # 创建剧本记录
    script = Script(
        title=request.title or generated.get("title", "未命名剧本"),
        description=request.description,
        content=generated.get("synopsis", ""),
        genre=generated.get("genre", request.genre),
        style=request.style,
        total_chapters=len(chapters_list),
        generation_config={
            "chapters": requested_chapters,
            "outline": {**generated, "chapters": chapters_list, "characters": characters_list}
        }
    )
    db.add(script)
    await db.flush()
    
    # 创建章节记录（只有章节，没有情节和分镜）
    chapter_order = 0
    for chapter_data in chapters_list:
        if not isinstance(chapter_data, dict):
            continue
            
        chapter = Chapter(
            script_id=script.id,
            chapter_number=chapter_data.get("chapter_number") or (chapter_order + 1),
            title=chapter_data.get("title") or f"第 {chapter_order + 1} 章",
            summary=chapter_data.get("summary") or "",
            sort_order=chapter_order
        )
        db.add(chapter)
        chapter_order += 1
    
    await db.flush()
    
    # 创建角色记录
    for idx, char_data in enumerate(characters_list):
        if isinstance(char_data, dict):
            name = char_data.get("name", "未命名角色")
            description = char_data.get("description", "")
            age = char_data.get("age")
            gender = char_data.get("gender")
            occupation = char_data.get("occupation")
            appearance = char_data.get("appearance")
            personality = char_data.get("personality")
            role_type = char_data.get("role_type") or ("protagonist" if idx == 0 else "supporting")
        else:
            # 如果是字符串，则将其作为名字
            name = str(char_data)
            description = ""
            age = None
            gender = None
            occupation = None
            appearance = None
            personality = None
            role_type = "protagonist" if idx == 0 else "supporting"
        
        # 选择合适的音色
        voice_id = audio_service.assign_voice(
            role_type=role_type, 
            gender=gender,
            age=age,
            personality=personality or description
        )
        voice_name = audio_service.get_voice_name(voice_id)
        
        character = Character(
            script_id=script.id,
            name=name,
            role_type=role_type,
            age=age,
            gender=gender,
            occupation=occupation,
            appearance=appearance,
            personality=personality,
            background=description,
            voice_id=voice_id,
            voice_name=voice_name
        )
        db.add(character)
    
    await db.flush()
    
    # 重新加载关联数据
    result = await db.execute(
        select(Script)
        .options(
            selectinload(Script.scenes), 
            selectinload(Script.characters),
            selectinload(Script.chapters).selectinload(Chapter.episodes).selectinload(Episode.scenes)
        )
        .where(Script.id == script.id)
    )
    script = result.scalar_one()
    
    return script


@router.post("/parse-novel", response_model=ScriptResponse)
async def parse_novel(
    request: ParseNovelRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    小说解析 - 将小说内容解析为剧本结构
    自动提取角色、章节、情节和分镜
    """
    
    # 调用大模型解析小说
    parsed = await llm_service.parse_novel(
        content=request.content,
        genre=request.genre,
        style=request.style,
        db=db
    )
    
    # 创建剧本记录
    script = Script(
        title=request.title or parsed.get("title", "未命名剧本"),
        description=parsed.get("synopsis", "")[:500] if parsed.get("synopsis") else "",
        content=parsed.get("synopsis", ""),
        genre=parsed.get("genre", request.genre),
        style=request.style,
        total_chapters=len(parsed.get("chapters", [])),
        generation_config={
            "mode": "novel_parse",
            "original_length": len(request.content),
            "parsed": parsed
        }
    )
    db.add(script)
    await db.flush()
    
    # 创建章节 → 情节 → 分镜记录
    chapter_order = 0
    chapters_list = parsed.get("chapters", [])
    if not isinstance(chapters_list, list):
        chapters_list = []
    
    for chapter_data in chapters_list:
        if not isinstance(chapter_data, dict):
            continue
            
        chapter = Chapter(
            script_id=script.id,
            chapter_number=chapter_data.get("chapter_number") or (chapter_order + 1),
            title=chapter_data.get("title") or f"第 {chapter_order + 1} 章",
            summary=chapter_data.get("summary") or "",
            sort_order=chapter_order
        )
        db.add(chapter)
        await db.flush()
        
        episode_order = 0
        episodes_list = chapter_data.get("episodes", [])
        if not isinstance(episodes_list, list):
            episodes_list = []
        
        for episode_data in episodes_list:
            if not isinstance(episode_data, dict):
                continue
                
            episode = Episode(
                chapter_id=chapter.id,
                episode_number=episode_data.get("episode_number") or (episode_order + 1),
                title=episode_data.get("title") or f"情节 {episode_order + 1}",
                description=episode_data.get("description") or "",
                mood=episode_data.get("mood") or "neutral",
                inner_monologue=episode_data.get("inner_monologue"),
                dialogues=episode_data.get("dialogues"),
                sort_order=episode_order
            )
            db.add(episode)
            await db.flush()
            
            scene_order = 0
            scenes_list = episode_data.get("scenes", [])
            if not isinstance(scenes_list, list):
                scenes_list = []
            
            for scene_data in scenes_list:
                if not isinstance(scene_data, dict):
                    continue
                    
                scene_content = scene_data.get("content") or ""
                scene = Scene(
                    script_id=script.id,
                    episode_id=episode.id,
                    scene_number=scene_data.get("scene_number") or (scene_order + 1),
                    title=scene_data.get("title") or f"分镜 {scene_order + 1}",
                    content=scene_content,
                    mood=scene_data.get("mood") or "neutral",
                    duration=scene_data.get("duration") or 30,
                    sort_order=scene_order
                )
                db.add(scene)
                await db.flush()
                
                # 直接使用生成的台词数据
                if scene_data.get("dialogues"):
                    scene.dialogues = scene_data.get("dialogues")
                    flag_modified(scene, "dialogues")
                
                scene_order += 1
            
            episode_order += 1
        
        chapter_order += 1
    
    await db.flush()
    
    # 创建角色记录
    for idx, char_data in enumerate(parsed.get("characters", [])):
        if not isinstance(char_data, dict):
            continue
            
        role_type = char_data.get("role_type", "supporting")
        if role_type not in ["protagonist", "antagonist", "supporting", "extra"]:
            role_type = "supporting"
            
        description = char_data.get("description", "")
        voice_id = audio_service.assign_voice(role_type=role_type, personality=description)
        voice_name = audio_service.get_voice_name(voice_id)
        
        character = Character(
            script_id=script.id,
            name=char_data.get("name", "未命名角色"),
            role_type=role_type,
            background=description,
            voice_id=voice_id,
            voice_name=voice_name
        )
        db.add(character)
    
    await db.flush()
    
    # 重新加载关联数据
    result = await db.execute(
        select(Script)
        .options(
            selectinload(Script.scenes), 
            selectinload(Script.characters),
            selectinload(Script.chapters).selectinload(Chapter.episodes).selectinload(Episode.scenes)
        )
        .where(Script.id == script.id)
    )
    script = result.scalar_one()
    
    print(f"[PARSE_NOVEL] Created script {script.id} with {len(script.chapters)} chapters, {len(script.characters)} characters")
    
    return script


@router.post("/{script_id:int}/continue-parse", response_model=ContinueParseNovelResponse)
async def continue_parse_novel(
    script_id: int,
    request: ContinueParseNovelRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    继续解析小说 - 在现有剧本中添加新章节
    """
    
    # 获取现有剧本信息
    script_result = await db.execute(
        select(Script)
        .options(
            selectinload(Script.characters),
            selectinload(Script.chapters).selectinload(Chapter.episodes)
        )
        .where(Script.id == script_id)
    )
    script = script_result.scalar_one_or_none()
    if not script:
        raise HTTPException(status_code=404, detail="剧本不存在")
    
    # 构建剧本上下文
    script_context = {
        "title": script.title,
        "genre": script.genre or "",
        "synopsis": script.description or script.content or "",
        "characters": [
            {"name": c.name, "description": c.background or ""} 
            for c in script.characters
        ],
        "chapters": [
            {
                "chapter_number": ch.chapter_number,
                "title": ch.title or "",
                "summary": ch.summary or ""
            }
            for ch in sorted(script.chapters, key=lambda x: x.sort_order or x.chapter_number or 0)
        ]
    }
    
    # 计算起始章节号
    start_chapter = request.start_chapter_number or (len(script.chapters) + 1)
    
    # 调用大模型解析
    parsed = await llm_service.continue_parse_novel(
        content=request.content,
        script_context=script_context,
        start_chapter_number=start_chapter,
        db=db
    )
    
    new_chapters_data = []
    new_characters_data = []
    
    # 创建新章节
    chapter_order = len(script.chapters)
    chapters_list = parsed.get("chapters", [])
    
    for chapter_data in chapters_list:
        if not isinstance(chapter_data, dict):
            continue
            
        chapter = Chapter(
            script_id=script.id,
            chapter_number=chapter_data.get("chapter_number") or (chapter_order + 1),
            title=chapter_data.get("title") or f"第 {chapter_order + 1} 章",
            summary=chapter_data.get("summary") or "",
            sort_order=chapter_order
        )
        db.add(chapter)
        await db.flush()
        
        new_chapters_data.append({
            "id": chapter.id,
            "chapter_number": chapter.chapter_number,
            "title": chapter.title
        })
        
        episode_order = 0
        episodes_list = chapter_data.get("episodes", [])
        
        for episode_data in episodes_list:
            if not isinstance(episode_data, dict):
                continue
                
            episode = Episode(
                chapter_id=chapter.id,
                episode_number=episode_data.get("episode_number") or (episode_order + 1),
                title=episode_data.get("title") or f"情节 {episode_order + 1}",
                description=episode_data.get("description") or "",
                mood=episode_data.get("mood") or "neutral",
                inner_monologue=episode_data.get("inner_monologue"),
                dialogues=episode_data.get("dialogues"),
                sort_order=episode_order
            )
            db.add(episode)
            await db.flush()
            
            scene_order = 0
            scenes_list = episode_data.get("scenes", [])
            
            for scene_data in scenes_list:
                if not isinstance(scene_data, dict):
                    continue
                    
                scene_content = scene_data.get("content") or ""
                scene = Scene(
                    script_id=script.id,
                    episode_id=episode.id,
                    scene_number=scene_data.get("scene_number") or (scene_order + 1),
                    title=scene_data.get("title") or f"分镜 {scene_order + 1}",
                    content=scene_content,
                    mood=scene_data.get("mood") or "neutral",
                    duration=scene_data.get("duration") or 30,
                    sort_order=scene_order
                )
                db.add(scene)
                await db.flush()
                
                # 直接使用生成的台词数据
                if scene_data.get("dialogues"):
                    scene.dialogues = scene_data.get("dialogues")
                    flag_modified(scene, "dialogues")
                
                scene_order += 1
            
            episode_order += 1
        
        chapter_order += 1
    
    # 创建新角色
    existing_names = {c.name.lower() for c in script.characters}
    for char_data in parsed.get("new_characters", []):
        if not isinstance(char_data, dict):
            continue
        
        name = char_data.get("name", "")
        if not name or name.lower() in existing_names:
            continue
            
        role_type = char_data.get("role_type", "supporting")
        if role_type not in ["protagonist", "antagonist", "supporting", "extra"]:
            role_type = "supporting"
            
        description = char_data.get("description", "")
        voice_id = audio_service.assign_voice(role_type=role_type, personality=description)
        voice_name = audio_service.get_voice_name(voice_id)
        
        character = Character(
            script_id=script.id,
            name=name,
            role_type=role_type,
            background=description,
            voice_id=voice_id,
            voice_name=voice_name
        )
        db.add(character)
        
        new_characters_data.append({
            "name": name,
            "role_type": role_type
        })
    
    await db.commit()
    
    print(f"[CONTINUE_PARSE] Added {len(new_chapters_data)} chapters, {len(new_characters_data)} characters to script {script_id}")
    
    return ContinueParseNovelResponse(
        new_chapters=new_chapters_data,
        new_characters=new_characters_data
    )


@router.post("/{script_id:int}/chapters/{chapter_id:int}/generate-episodes", response_model=ChapterResponse)
async def generate_chapter_episodes(
    script_id: int,
    chapter_id: int,
    request: GenerateChapterEpisodesRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    分步生成 - 第二步：为指定章节生成情节
    """
    
    # 获取剧本和所有章节（包含情节信息）
    script_result = await db.execute(
        select(Script)
        .options(
            selectinload(Script.characters),
            selectinload(Script.chapters).selectinload(Chapter.episodes)
        )
        .where(Script.id == script_id)
    )
    script = script_result.scalar_one_or_none()
    if not script:
        raise HTTPException(status_code=404, detail="剧本不存在")
    
    chapter_result = await db.execute(
        select(Chapter)
        .options(selectinload(Chapter.episodes).selectinload(Episode.scenes))
        .where(Chapter.id == chapter_id)
    )
    chapter = chapter_result.scalar_one_or_none()
    if not chapter or chapter.script_id != script_id:
        raise HTTPException(status_code=404, detail="章节不存在")
    
    # 如果章节已有情节，先删除
    if chapter.episodes:
        for episode in chapter.episodes:
            await db.delete(episode)
        await db.flush()
    
    # 构建剧本上下文
    script_context = {
        "title": script.title,
        "genre": script.genre or "",
        "synopsis": script.description or script.content or "",
        "characters": [{"name": c.name, "description": c.background or ""} for c in script.characters]
    }
    
    # 收集之前的剧情概要（当前章节之前的所有章节和情节）
    previous_story_parts = []
    sorted_chapters = sorted(script.chapters, key=lambda c: c.sort_order or c.chapter_number or 0)
    
    for prev_chapter in sorted_chapters:
        if prev_chapter.sort_order < chapter.sort_order or \
           (prev_chapter.sort_order == chapter.sort_order and prev_chapter.chapter_number < chapter.chapter_number):
            # 添加章节概要
            chapter_summary = f"第 {prev_chapter.chapter_number} 章：{prev_chapter.title or ''}"
            if prev_chapter.summary:
                chapter_summary += f"\n  概要：{prev_chapter.summary}"
            
            # 添加情节信息
            if prev_chapter.episodes:
                sorted_episodes = sorted(prev_chapter.episodes, key=lambda e: e.sort_order or e.episode_number or 0)
                for ep in sorted_episodes:
                    chapter_summary += f"\n  - 情节 {ep.episode_number}: {ep.title or ''}"
                    if ep.description:
                        chapter_summary += f" - {ep.description[:100]}"
            
            previous_story_parts.append(chapter_summary)
    
    previous_story = "\n\n".join(previous_story_parts) if previous_story_parts else None
    
    # 调用大模型生成情节（传入之前的剧情）
    episodes_data = await llm_service.generate_chapter_episodes(
        chapter_title=chapter.title or f"第 {chapter.chapter_number} 章",
        chapter_summary=chapter.summary or "",
        script_context=script_context,
        episodes_count=request.episodes_count or 3,
        previous_story=previous_story,
        db=db
    )
    
    # 提取所有出现的角色名（从dialogues中）
    all_character_names = set()
    for ep_data in episodes_data:
        if not isinstance(ep_data, dict):
            continue
        dialogues = ep_data.get("dialogues", [])
        if isinstance(dialogues, list):
            for dialogue in dialogues:
                if isinstance(dialogue, dict):
                    char_name = dialogue.get("character")
                    if char_name and isinstance(char_name, str) and char_name.strip():
                        all_character_names.add(char_name.strip())
    
    # 获取现有角色名列表
    existing_character_names = {c.name for c in script.characters}
    
    # 创建新角色
    new_characters_count = 0
    if all_character_names:
        # 获取当前最大排序值
        max_order_result = await db.execute(
            select(func.max(Character.sort_order))
            .where(Character.script_id == script_id)
        )
        max_order = max_order_result.scalar() or 0
        
        for char_name in all_character_names:
            # 如果角色不存在，创建新角色
            if char_name not in existing_character_names:
                # 使用LLM选择音色（尝试）
                llm_voice_id = await audio_service.select_voice_with_llm(
                    name=char_name,
                    gender=None,
                    age=None,
                    role_type="supporting",  # 默认为配角
                    personality=None,
                    appearance=None,
                )
                voice_id = llm_voice_id or audio_service.assign_voice(
                    role_type="supporting"
                )
                voice_name = audio_service.get_voice_name(voice_id)
                
                character = Character(
                    script_id=script_id,
                    name=char_name,
                    role_type="supporting",
                    voice_id=voice_id,
                    voice_name=voice_name,
                    sort_order=max_order + new_characters_count + 1
                )
                db.add(character)
                new_characters_count += 1
                logging.info(f"[GENERATE_EPISODES] 创建新角色: {char_name}")
    
    # 创建情节记录
    for idx, ep_data in enumerate(episodes_data):
        if not isinstance(ep_data, dict):
            continue
        
        episode = Episode(
            chapter_id=chapter.id,
            episode_number=ep_data.get("episode_number") or (idx + 1),
            title=ep_data.get("title") or f"情节 {idx + 1}",
            description=ep_data.get("description") or "",
            mood=ep_data.get("mood") or "neutral",
            inner_monologue=ep_data.get("inner_monologue"),
            dialogues=ep_data.get("dialogues"),
            sort_order=idx
        )
        db.add(episode)
    
    await db.flush()
    
    if new_characters_count > 0:
        logging.info(f"[GENERATE_EPISODES] 已创建 {new_characters_count} 个新角色")
    
    # 重新加载章节数据
    result = await db.execute(
        select(Chapter)
        .options(selectinload(Chapter.episodes).selectinload(Episode.scenes))
        .where(Chapter.id == chapter_id)
    )
    chapter = result.scalar_one()
    
    return chapter

@router.post("/{script_id:int}/generate-episodes", response_model=ScriptResponse)
async def generate_all_episodes(
    script_id: int,
    request: GenerateAllEpisodesRequest,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Script)
        .options(
            selectinload(Script.characters),
            selectinload(Script.chapters).selectinload(Chapter.episodes)
        )
        .where(Script.id == script_id)
    )
    script = result.scalar_one_or_none()
    if not script:
        raise HTTPException(status_code=404, detail="剧本不存在")
    sorted_chapters = sorted(script.chapters, key=lambda c: c.sort_order or c.chapter_number or 0)
    # 用于跟踪已存在的角色名（包括新创建的）
    existing_character_names = {c.name for c in script.characters}
    script_context = {
        "title": script.title,
        "genre": script.genre or "",
        "synopsis": script.description or script.content or "",
        "characters": [{"name": c.name, "description": c.background or ""} for c in script.characters]
    }
    for chapter in sorted_chapters:
        if chapter.episodes:
            for ep in chapter.episodes:
                await db.delete(ep)
            await db.flush()
        previous_story_parts = []
        for prev_chapter in sorted_chapters:
            prev_order = prev_chapter.sort_order if prev_chapter.sort_order is not None else prev_chapter.chapter_number or 0
            cur_order = chapter.sort_order if chapter.sort_order is not None else chapter.chapter_number or 0
            if prev_order < cur_order:
                chapter_summary = f"第 {prev_chapter.chapter_number} 章：{prev_chapter.title or ''}"
                if prev_chapter.summary:
                    chapter_summary += f"\n  概要：{prev_chapter.summary}"
                if prev_chapter.episodes:
                    eps_sorted = sorted(prev_chapter.episodes, key=lambda e: e.sort_order or e.episode_number or 0)
                    for ep in eps_sorted:
                        s = f"\n  - 情节 {ep.episode_number}: {ep.title or ''}"
                        if ep.description:
                            s += f" - {ep.description[:100]}"
                        chapter_summary += s
                previous_story_parts.append(chapter_summary)
        previous_story = "\n\n".join(previous_story_parts) if previous_story_parts else None
        episodes_data = await llm_service.generate_chapter_episodes(
            chapter_title=chapter.title or f"第 {chapter.chapter_number} 章",
            chapter_summary=chapter.summary or "",
            script_context=script_context,
            episodes_count=request.episodes_count or 3,
            previous_story=previous_story,
            db=db
        )
        # 提取所有出现的角色名（从dialogues中）
        all_character_names = set()
        for ep_data in episodes_data:
            if not isinstance(ep_data, dict):
                continue
            dialogues = ep_data.get("dialogues", [])
            if isinstance(dialogues, list):
                for dialogue in dialogues:
                    if isinstance(dialogue, dict):
                        char_name = dialogue.get("character")
                        if char_name and isinstance(char_name, str) and char_name.strip():
                            all_character_names.add(char_name.strip())
        
        # 创建新角色
        new_characters_count = 0
        if all_character_names:
            # 获取当前最大排序值
            max_order_result = await db.execute(
                select(func.max(Character.sort_order))
                .where(Character.script_id == script_id)
            )
            max_order = max_order_result.scalar() or 0
            
            for char_name in all_character_names:
                # 如果角色不存在，创建新角色
                if char_name not in existing_character_names:
                    # 使用LLM选择音色（尝试）
                    llm_voice_id = await audio_service.select_voice_with_llm(
                        name=char_name,
                        gender=None,
                        age=None,
                        role_type="supporting",  # 默认为配角
                        personality=None,
                        appearance=None,
                    )
                    voice_id = llm_voice_id or audio_service.assign_voice(
                        role_type="supporting"
                    )
                    voice_name = audio_service.get_voice_name(voice_id)
                    
                    character = Character(
                        script_id=script_id,
                        name=char_name,
                        role_type="supporting",
                        voice_id=voice_id,
                        voice_name=voice_name,
                        sort_order=max_order + new_characters_count + 1
                    )
                    db.add(character)
                    new_characters_count += 1
                    existing_character_names.add(char_name)  # 更新已存在列表，避免重复创建
                    # 更新script_context中的角色列表
                    script_context["characters"].append({"name": char_name, "description": ""})
                    logging.info(f"[GENERATE_ALL_EPISODES] 创建新角色: {char_name}")
        
        for idx, ep_data in enumerate(episodes_data):
            if not isinstance(ep_data, dict):
                continue
            episode = Episode(
                chapter_id=chapter.id,
                episode_number=ep_data.get("episode_number") or (idx + 1),
                title=ep_data.get("title") or f"情节 {idx + 1}",
                description=ep_data.get("description") or "",
                mood=ep_data.get("mood") or "neutral",
                inner_monologue=ep_data.get("inner_monologue"),
                dialogues=ep_data.get("dialogues"),
                sort_order=idx
            )
            db.add(episode)
        await db.flush()
        
        if new_characters_count > 0:
            logging.info(f"[GENERATE_ALL_EPISODES] 章节 {chapter.chapter_number} 已创建 {new_characters_count} 个新角色")
    result = await db.execute(
        select(Script)
        .options(
            selectinload(Script.scenes),
            selectinload(Script.characters),
            selectinload(Script.chapters).selectinload(Chapter.episodes).selectinload(Episode.scenes)
        )
        .where(Script.id == script_id)
    )
    return result.scalar_one()

@router.post("/{script_id:int}/episodes/{episode_id:int}/generate-scenes", response_model=EpisodeResponse)
async def generate_episode_scenes(
    script_id: int,
    episode_id: int,
    request: GenerateEpisodeScenesRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    分步生成 - 第三步：为指定情节生成分镜
    """
    try:
        logging.info(f"开始生成分镜: script_id={script_id}, episode_id={episode_id}, scenes_count={request.scenes_count or 8}")
        
        # 获取剧本及所有章节、情节和分镜
        script_result = await db.execute(
            select(Script)
            .options(
                selectinload(Script.characters),
                selectinload(Script.chapters).selectinload(Chapter.episodes).selectinload(Episode.scenes)
            )
            .where(Script.id == script_id)
        )
        script = script_result.scalar_one_or_none()
        if not script:
            raise HTTPException(status_code=404, detail="剧本不存在")
        
        # 获取情节及其章节
        episode_result = await db.execute(
            select(Episode)
            .options(
                selectinload(Episode.scenes),
                selectinload(Episode.chapter)
            )
            .where(Episode.id == episode_id)
        )
        episode = episode_result.scalar_one_or_none()
        if not episode:
            raise HTTPException(status_code=404, detail="情节不存在")
        
        chapter = episode.chapter
        if not chapter or chapter.script_id != script_id:
            raise HTTPException(status_code=404, detail="情节不属于该剧本")
        
        # 如果情节已有分镜，先删除
        if episode.scenes:
            logging.info(f"删除已有分镜: episode_id={episode_id}, scenes_count={len(episode.scenes)}")
            for scene in episode.scenes:
                await db.delete(scene)
            await db.flush()
        
        # 构建剧本上下文
        script_context = {
            "title": script.title,
            "genre": script.genre or "",
            "synopsis": script.description or script.content or "",
            "characters": [{"name": c.name, "description": c.background or ""} for c in script.characters],
            "chapter_info": f"第 {chapter.chapter_number} 章：{chapter.title or ''}\n概要：{chapter.summary or ''}"
        }
        
        # 收集之前的剧情概要
        previous_story_parts = []
        sorted_chapters = sorted(script.chapters, key=lambda c: c.sort_order or c.chapter_number or 0)
        
        for prev_chapter in sorted_chapters:
            chapter_order = chapter.sort_order if chapter.sort_order is not None else chapter.chapter_number or 0
            prev_chapter_order = prev_chapter.sort_order if prev_chapter.sort_order is not None else prev_chapter.chapter_number or 0
            
            # 收集之前章节的完整剧情
            if prev_chapter_order < chapter_order:
                chapter_summary = f"第 {prev_chapter.chapter_number} 章：{prev_chapter.title or ''}"
                if prev_chapter.summary:
                    chapter_summary += f"\n  概要：{prev_chapter.summary}"
                
                # 添加情节和分镜摘要
                if prev_chapter.episodes:
                    sorted_episodes = sorted(prev_chapter.episodes, key=lambda e: e.sort_order or e.episode_number or 0)
                    for ep in sorted_episodes:
                        chapter_summary += f"\n  - 情节 {ep.episode_number}: {ep.title or ''}"
                        if ep.description:
                            chapter_summary += f" ({ep.description[:80]})"
                
                previous_story_parts.append(chapter_summary)
            
            # 收集当前章节中之前情节的剧情
            elif prev_chapter_order == chapter_order and prev_chapter.id == chapter.id:
                sorted_episodes = sorted(prev_chapter.episodes, key=lambda e: e.sort_order or e.episode_number or 0)
                
                for ep in sorted_episodes:
                    ep_order = ep.sort_order if ep.sort_order is not None else ep.episode_number or 0
                    current_ep_order = episode.sort_order if episode.sort_order is not None else episode.episode_number or 0
                    
                    if ep_order < current_ep_order:
                        episode_summary = f"本章情节 {ep.episode_number}: {ep.title or ''}"
                        if ep.description:
                            episode_summary += f"\n  描述：{ep.description}"
                        
                        # 添加分镜摘要
                        if ep.scenes:
                            sorted_scenes = sorted(ep.scenes, key=lambda s: s.sort_order or s.scene_number or 0)
                            scene_summaries = []
                            for s in sorted_scenes[:3]:  # 只取前3个分镜的摘要
                                scene_summaries.append(f"{s.title or f'分镜{s.scene_number}'}")
                            if len(sorted_scenes) > 3:
                                scene_summaries.append(f"...共 {len(sorted_scenes)} 个分镜")
                            episode_summary += f"\n  分镜：{', '.join(scene_summaries)}"
                        
                        previous_story_parts.append(episode_summary)
        
        previous_story = "\n\n".join(previous_story_parts) if previous_story_parts else None
        
        # 调用大模型生成分镜（传入之前的剧情）
        logging.info(f"调用LLM服务生成分镜: episode_id={episode_id}, scenes_count={request.scenes_count or 8}")
        scenes_data = await llm_service.generate_episode_scenes(
            episode_title=episode.title or f"情节 {episode.episode_number}",
            episode_description=episode.description or "",
            episode_mood=episode.mood or "",
            script_context=script_context,
            scenes_count=request.scenes_count or 8,
            previous_story=previous_story,
            previous_scenes_in_episode=None,  # 这里暂时为None，因为我们删除了已有分镜
            inner_monologue=episode.inner_monologue,  # 传入情节的内心独白
            dialogues=episode.dialogues,  # 传入情节的台词列表
            db=db
        )
        
        if not isinstance(scenes_data, list):
            logging.error(f"LLM服务返回的数据格式错误: expected list, got {type(scenes_data)}")
            raise HTTPException(status_code=500, detail="生成分镜失败: LLM服务返回数据格式错误")
        
        logging.info(f"LLM服务返回分镜数据: scenes_count={len(scenes_data)}")
        
        all_character_names = set()
        for sc in scenes_data:
            if not isinstance(sc, dict):
                continue
            ds = sc.get("dialogues", [])
            if isinstance(ds, list):
                for d in ds:
                    if isinstance(d, dict):
                        nm = (d.get("character") or "").strip()
                        if nm:
                            all_character_names.add(nm)
        existing_character_names = {c.name for c in script.characters}
        new_characters_count = 0
        if all_character_names:
            max_order_result = await db.execute(
                select(func.max(Character.sort_order))
                .where(Character.script_id == script_id)
            )
            max_order = max_order_result.scalar() or 0
            for char_name in all_character_names:
                if char_name not in existing_character_names:
                    llm_voice_id = await audio_service.select_voice_with_llm(
                        name=char_name,
                        gender=None,
                        age=None,
                        role_type="supporting",
                        personality=None,
                        appearance=None,
                    )
                    voice_id = llm_voice_id or audio_service.assign_voice(
                        role_type="supporting"
                    )
                    voice_name = audio_service.get_voice_name(voice_id)
                    character = Character(
                        script_id=script_id,
                        name=char_name,
                        role_type="supporting",
                        voice_id=voice_id,
                        voice_name=voice_name,
                        sort_order=max_order + new_characters_count + 1
                    )
                    db.add(character)
                    new_characters_count += 1
                    logging.info(f"[GENERATE_EPISODE_SCENES] 创建新角色: {char_name}")
        
        # 创建分镜记录
        import re
        def _strip_dialogue_lines(text: str) -> str:
            if not text:
                return ""
            try:
                lines = text.splitlines()
                kept = []
                p1 = re.compile(r'^\s*【[^】]+】[：:]\s*[“"「][^”"」]+[”"」]\s*$')
                p2 = re.compile(r'^\s*[^：:\s]{1,10}[：:]\s*[“"「][^”"」]+[”"」]\s*$')
                for ln in lines:
                    if p1.match(ln) or p2.match(ln):
                        continue
                    kept.append(ln)
                return "\n".join(kept)
            except Exception as e:
                logging.warning(f"清理台词行失败: {e}")
                return text
        
        scenes_created = 0
        for idx, scene_data in enumerate(scenes_data):
            if not isinstance(scene_data, dict):
                logging.warning(f"跳过非字典类型的分镜数据: index={idx}, type={type(scene_data)}")
                continue
            
            try:
                # 确保 content 是字符串
                raw_content = scene_data.get("content")
                if raw_content is None:
                    raw_content = ""
                else:
                    raw_content = str(raw_content)

                # 清理content中的台词行
                cleaned_content = _strip_dialogue_lines(raw_content)
                
                # 创建场景对象（先不设置dialogues）
                scene = Scene(
                    script_id=script.id,
                    episode_id=episode.id,
                    scene_number=scene_data.get("scene_number") or (idx + 1),
                    title=scene_data.get("title") or f"分镜 {idx + 1}",
                    content=cleaned_content,
                    mood=scene_data.get("mood") or "neutral",
                    duration=scene_data.get("duration") or 30,
                    sort_order=idx
                )
                db.add(scene)
                await db.flush()  # 先flush以获取scene.id
                
                # 直接使用生成的台词数据
                if scene_data.get("dialogues"):
                    scene.dialogues = scene_data.get("dialogues")
                    flag_modified(scene, "dialogues")
                
                scenes_created += 1
            except Exception as e:
                logging.error(f"创建分镜记录失败: index={idx}, error={str(e)}", exc_info=True)
                raise HTTPException(status_code=500, detail=f"创建分镜记录失败: {str(e)}")
        
        logging.info(f"创建分镜记录: scenes_created={scenes_created}")
        await db.flush()
        
        # 重新加载情节数据
        logging.info(f"重新加载情节数据: episode_id={episode_id}")
        result = await db.execute(
            select(Episode)
            .options(selectinload(Episode.scenes))
            .where(Episode.id == episode_id)
        )
        episode = result.scalar_one()
        
        logging.info(f"分镜生成成功: episode_id={episode_id}, scenes_count={len(episode.scenes)}")
        return episode
    
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"生成分镜失败: script_id={script_id}, episode_id={episode_id}, error={str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"生成分镜失败: {str(e)}")


@router.post("/generate", response_model=ScriptResponse)
async def generate_script(
    request: GenerateScriptRequest,
    db: AsyncSession = Depends(get_db)
):
    """通过一句话描述生成完整剧本（新结构：章节 → 情节 → 分镜）【一次性生成，保留兼容】"""
    
    # 调用大模型生成剧本
    generated = await llm_service.generate_script(
        description=request.description,
        genre=request.genre,
        style=request.style,
        chapters=request.chapters or 3,
        episodes_per_chapter=request.episodes_per_chapter or 3,
        scenes_per_episode=request.scenes_per_episode or 8,
        db=db
    )
    
    # 创建剧本记录
    script = Script(
        title=request.title or generated.get("title", "未命名剧本"),
        description=request.description,
        content=generated.get("synopsis", ""),
        genre=generated.get("genre", request.genre),
        style=request.style,
        total_chapters=len(generated.get("chapters", [])),
        generation_config={
            "chapters": request.chapters,
            "episodes_per_chapter": request.episodes_per_chapter,
            "scenes_per_episode": request.scenes_per_episode,
            "full_response": generated
        }
    )
    db.add(script)
    await db.flush()
    
    # 创建章节 → 情节 → 分镜记录
    chapter_order = 0
    chapters_list = generated.get("chapters", [])
    # 确保 chapters_list 是列表
    if not isinstance(chapters_list, list):
        chapters_list = []
    
    for chapter_data in chapters_list:
        # 跳过非字典类型的数据
        if not isinstance(chapter_data, dict):
            print(f"[WARNING] Skipping invalid chapter data: {type(chapter_data)}")
            continue
            
        # 创建章节（使用 or 确保 None 值也会被默认值替换）
        chapter = Chapter(
            script_id=script.id,
            chapter_number=chapter_data.get("chapter_number") or (chapter_order + 1),
            title=chapter_data.get("title") or f"第 {chapter_order + 1} 章",
            summary=chapter_data.get("summary") or "",
            sort_order=chapter_order
        )
        db.add(chapter)
        await db.flush()
        
        episode_order = 0
        episodes_list = chapter_data.get("episodes", [])
        # 确保 episodes_list 是列表
        if not isinstance(episodes_list, list):
            episodes_list = []
        
        for episode_data in episodes_list:
            # 跳过非字典类型的数据
            if not isinstance(episode_data, dict):
                print(f"[WARNING] Skipping invalid episode data: {type(episode_data)}")
                continue
            # 创建情节（使用 or 确保 None 值也会被默认值替换）
            episode = Episode(
                chapter_id=chapter.id,
                episode_number=episode_data.get("episode_number") or (episode_order + 1),
                title=episode_data.get("title") or f"情节 {episode_order + 1}",
                description=episode_data.get("description") or "",
                mood=episode_data.get("mood") or "neutral",
                inner_monologue=episode_data.get("inner_monologue"),
                dialogues=episode_data.get("dialogues"),
                sort_order=episode_order
            )
            db.add(episode)
            await db.flush()
            
            scene_order = 0
            scenes_list = episode_data.get("scenes", [])
            # 确保 scenes_list 是列表
            if not isinstance(scenes_list, list):
                scenes_list = []
            
            for scene_data in scenes_list:
                # 跳过非字典类型的数据
                if not isinstance(scene_data, dict):
                    print(f"[WARNING] Skipping invalid scene data: {type(scene_data)}")
                    continue
                    
                # 创建分镜（先不设置dialogues）
                scene_content = scene_data.get("content") or ""
                scene = Scene(
                    script_id=script.id,
                    episode_id=episode.id,
                    scene_number=scene_data.get("scene_number") or (scene_order + 1),
                    title=scene_data.get("title") or f"分镜 {scene_order + 1}",
                    content=scene_content,
                    mood=scene_data.get("mood") or "neutral",
                    duration=scene_data.get("duration") or 30,
                    sort_order=scene_order
                )
                db.add(scene)
                await db.flush()
                
                # 直接使用生成的台词数据
                if scene_data.get("dialogues"):
                    scene.dialogues = scene_data.get("dialogues")
                    flag_modified(scene, "dialogues")
                
                scene_order += 1
            
            episode_order += 1
        
        chapter_order += 1
    
    await db.flush()
    
    # 创建角色记录
    for idx, char_data in enumerate(generated.get("characters", [])):
        name = char_data.get("name", "未命名角色")
        description = char_data.get("description", "")
        age = char_data.get("age")
        gender = char_data.get("gender")
        occupation = char_data.get("occupation")
        appearance = char_data.get("appearance")
        personality = char_data.get("personality")
        role_type = char_data.get("role_type") or ("protagonist" if idx == 0 else "supporting")
        
        # 选择合适的音色
        voice_id = audio_service.assign_voice(
            role_type=role_type,
            gender=gender,
            age=age,
            personality=personality or description
        )
        voice_name = audio_service.get_voice_name(voice_id)
        
        character = Character(
            script_id=script.id,
            name=name,
            role_type=role_type,
            age=age,
            gender=gender,
            occupation=occupation,
            appearance=appearance,
            personality=personality,
            background=description,
            voice_id=voice_id,
            voice_name=voice_name
        )
        db.add(character)
    
    await db.flush()
    
    # 重新加载关联的 scenes、characters 和 chapters
    result = await db.execute(
        select(Script)
        .options(
            selectinload(Script.scenes), 
            selectinload(Script.characters),
            selectinload(Script.chapters).selectinload(Chapter.episodes).selectinload(Episode.scenes)
        )
        .where(Script.id == script.id)
    )
    script = result.scalar_one()
    
    return script


@router.put("/{script_id:int}", response_model=ScriptResponse)
async def update_script(
    script_id: int,
    script_data: ScriptUpdate,
    db: AsyncSession = Depends(get_db)
):
    """更新剧本信息"""
    result = await db.execute(
        select(Script)
        .options(
            selectinload(Script.scenes), 
            selectinload(Script.characters),
            selectinload(Script.chapters).selectinload(Chapter.episodes).selectinload(Episode.scenes)
        )
        .where(Script.id == script_id)
    )
    script = result.scalar_one_or_none()
    
    if not script:
        raise HTTPException(status_code=404, detail="剧本不存在")
    
    update_data = script_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(script, key, value)
    
    await db.flush()
    await db.refresh(script)
    return script


@router.delete("/{script_id:int}")
async def delete_script(script_id: int, db: AsyncSession = Depends(get_db)):
    """删除剧本"""
    result = await db.execute(select(Script).where(Script.id == script_id))
    script = result.scalar_one_or_none()
    
    if not script:
        raise HTTPException(status_code=404, detail="剧本不存在")
    
    await db.delete(script)
    return {"message": "剧本已删除"}


from typing import Optional
from sqlalchemy.orm.attributes import flag_modified
from backend.app.services.prompt_service import prompt_service
from backend.app.models.prompt_generator import PromptGenerator
from backend.app.models.database import async_session
from fastapi.responses import StreamingResponse
import json
import re
import asyncio


class AutomationResult(BaseModel):
    """自动化结果"""
    success: bool
    message: str
    scenes_processed: int


@router.get("/{script_id:int}/generate-audio")
async def generate_audio_sse(script_id: int):
    """
    生成配音 (SSE 流式响应)
    1. 为角色分配音色
    2. 生成旁白配音
    3. 生成角色台词配音
    """
    print(f"[AUDIO] Starting audio generation for script {script_id}")
    
    async def generate_events():
        def make_event(step: str, message: str, percentage: int, is_complete: bool = False, generated_count: int = 0, total_count: int = 0):
            data = {
                "step": step,
                "message": message,
                "percentage": percentage,
                "is_complete": is_complete,
                "generated_count": generated_count,
                "total_count": total_count
            }
            return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
        
        async with async_session() as db:
            try:
                # 获取剧本及其所有关联数据
                result = await db.execute(
                    select(Script)
                    .options(
                        selectinload(Script.characters),
                        selectinload(Script.scenes)
                    )
                    .where(Script.id == script_id)
                )
                script = result.scalar_one_or_none()
                
                if not script:
                    yield make_event("error", "剧本不存在", 0, is_complete=True, generated_count=0, total_count=0)
                    return
                
                # 先统计总对话数
                total_dialogues = 0
                for scene in script.scenes:
                    if scene.dialogues:
                        total_dialogues += len([d for d in scene.dialogues if d.get("line")])
                
                # 1. 为角色分配音色
                yield make_event("assign_voices", "正在分配角色音色...", 5, generated_count=0, total_count=total_dialogues)
                
                char_map = {}
                used_voice_ids = set()
                
                # 找到主角（用于独白音色）
                protagonist = None
                protagonist_voice_id = None
                
                for char in script.characters:
                    # 检查是否是主角
                    role_type_lower = (char.role_type or "").lower()
                    if "主" in role_type_lower or role_type_lower == "protagonist":
                        protagonist = char
                    
                    desired = audio_service.assign_voice_distinct(
                        gender=char.gender,
                        age=char.age,
                        role_type=char.role_type,
                        personality=char.personality or char.background,
                        exclude=used_voice_ids
                    )
                    if not char.voice_id or char.voice_id in used_voice_ids:
                        char.voice_id = desired
                        char.voice_name = audio_service.get_voice_name(desired)
                    used_voice_ids.add(char.voice_id)
                    
                    char_map[char.name] = char.voice_id
                    # 同时也映射别名
                    if char.alias:
                        char_map[char.alias] = char.voice_id
                
                # 获取主角音色（用于独白）
                if protagonist and protagonist.voice_id:
                    protagonist_voice_id = protagonist.voice_id
                    logger.info(f"主角 '{protagonist.name}' 的音色: {protagonist_voice_id}")
                else:
                    # 如果没有明确标记主角，尝试找第一个角色作为主角
                    if script.characters:
                        first_char = script.characters[0]
                        protagonist_voice_id = first_char.voice_id
                        logger.info(f"未找到明确主角，使用第一个角色 '{first_char.name}' 的音色: {protagonist_voice_id}")
                
                await db.flush()
                
                # 旁白音色（用于场景描述，不是角色独白）
                narrator_voice = "zh-CN-YunyangNeural"
                
                # 3. 生成音频
                total_scenes = len(script.scenes)
                processed_scenes = 0
                generated_count = 0
                
                if total_scenes == 0:
                    yield make_event("complete", "没有场景需要生成音频", 100, is_complete=True, generated_count=0, total_count=0)
                    return
                
                for idx, scene in enumerate(script.scenes):
                    percentage = 10 + int((idx / total_scenes) * 90)
                    yield make_event("generating", f"正在为场景 {scene.scene_number} 生成音频...", percentage, generated_count=generated_count, total_count=total_dialogues)
                    
                    # 生成旁白/场景描述音频
                    if scene.content:
                        audio_path = await audio_service.generate_audio(
                            text=scene.content,
                            voice=narrator_voice
                        )
                        if audio_path:
                            scene.narration_audio = audio_path
                    
                    # 生成台词音频
                    if scene.dialogues:
                        dialogues = scene.dialogues # list of dicts
                        updated_dialogues = []
                        has_updates = False
                        
                        for dialogue in dialogues:
                            char_name = dialogue.get("character")
                            text = dialogue.get("line")
                            
                            if not text:
                                updated_dialogues.append(dialogue)
                                continue
                            
                            # 判断是否是主角的独白
                            # 独白特征：文本以"我"开头，或者是主角的内心独白
                            is_protagonist_monologue = False
                            if protagonist and protagonist_voice_id:
                                # 检查是否是主角的独白
                                if char_name == protagonist.name or (char_name == protagonist.alias if protagonist.alias else False):
                                    # 检查文本是否是独白（以"我"开头，或包含"内心"、"独白"等关键词）
                                    text_trimmed = text.strip()
                                    # 去除开头常见的标点符号（中文引号、英文引号等）
                                    text_clean = re.sub(r'^[「"\'“]', '', text_trimmed).strip()
                                    
                                    if (text_clean.startswith("我") or 
                                        "内心" in text or 
                                        "独白" in text or
                                        "心想" in text or
                                        "想到" in text):
                                        is_protagonist_monologue = True
                                        logger.info(f"识别为主角独白: {text[:30]}...")
                            
                            # 查找角色音色
                            if is_protagonist_monologue and protagonist_voice_id:
                                # 主角独白使用主角音色
                                voice_id = protagonist_voice_id
                            else:
                                # 普通台词或对话，从角色映射中查找
                                voice_id = char_map.get(char_name, narrator_voice)  # 找不到就用旁白音色
                            
                            # 生成音频
                            # 只有当没有 audio_url 时才生成，或者强制重新生成（目前假设总是生成）
                            # 为了避免重复生成，可以检查 audio_url 是否已存在
                            if not dialogue.get("audio_url"):
                                audio_path = await audio_service.generate_audio(
                                    text=text,
                                    voice=voice_id
                                )
                                if audio_path:
                                    dialogue["audio_url"] = audio_path
                                    has_updates = True
                                    generated_count += 1
                            else:
                                # 已存在，计入已生成数量
                                generated_count += 1
                            
                            updated_dialogues.append(dialogue)
                        
                        if has_updates:
                            scene.dialogues = updated_dialogues
                            flag_modified(scene, "dialogues")
                    
                    processed_scenes += 1
                    # 每处理几个场景提交一次，避免事务过大
                    if processed_scenes % 5 == 0:
                        await db.commit()
                
                await db.commit()
                yield make_event("complete", f"音频生成完成，共处理 {processed_scenes} 个场景", 100, is_complete=True, generated_count=generated_count, total_count=total_dialogues)
                
            except Exception as e:
                print(f"[AUDIO] Error: {e}")
                import traceback
                traceback.print_exc()
                yield make_event("error", f"生成失败: {str(e)}", 0, is_complete=True, generated_count=0, total_count=0)

    return StreamingResponse(
        generate_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@router.get("/{script_id:int}/automate")
async def automate_script_sse(script_id: int):
    """
    自动化扩写与生成 (SSE 流式响应)
    对剧本中的每个分镜执行：
    1. 场景描述扩写
    2. 提取环境信息 + 扩写 + 生成提示词
    3. 台词自动提取
    4. 生成文生图和图生视频提示词
    5. 角色提示词批量生成
    """
    print(f"[AUTOMATE] Starting automation for script {script_id}")
    
    async def generate_events():
        """生成 SSE 事件流 - 内部管理数据库会话"""
        
        def make_event(step: str, message: str, percentage: int, scene_idx: int = 0, total_scenes: int = 0, script_title: str = "", is_complete: bool = False):
            data = {
                "step": step,
                "message": message,
                "percentage": percentage,
                "current_scene": scene_idx,
                "total_scenes": total_scenes,
                "script_title": script_title,
                "is_complete": is_complete
            }
            return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
        
        # 在生成器内部创建数据库会话
        async with async_session() as db:
            try:
                # 获取剧本及其所有关联数据
                result = await db.execute(
                    select(Script)
                    .options(
                        selectinload(Script.characters),
                        selectinload(Script.chapters).selectinload(Chapter.episodes).selectinload(Episode.scenes)
                    )
                    .where(Script.id == script_id)
                )
                script = result.scalar_one_or_none()
                
                if not script:
                    yield make_event("error", "剧本不存在", 0, is_complete=True)
                    return
                
                script_title = script.title
                
                # 收集所有分镜和相关信息
                all_scenes = []
                for chapter in script.chapters:
                    for episode in chapter.episodes:
                        for scene in episode.scenes:
                            all_scenes.append({
                                "scene_id": scene.id,
                                "chapter_number": chapter.chapter_number,
                                "chapter_title": chapter.title,
                                "chapter_summary": chapter.summary,
                                "episode_number": episode.episode_number,
                                "episode_title": episode.title,
                                "episode_description": episode.description,
                            })
                
                # 获取角色信息
                characters_info = [{"id": c.id, "name": c.name, "appearance": c.appearance} for c in script.characters]
                
                # 获取默认生成器
                gen_result = await db.execute(
                    select(PromptGenerator)
                    .where(PromptGenerator.target_type == "scene")
                    .where(PromptGenerator.prompt_type == "text2image")
                    .where(PromptGenerator.is_active == True)
                    .order_by(PromptGenerator.is_default.desc())
                    .limit(1)
                )
                image_generator = gen_result.scalar_one_or_none()
                
                video_gen_result = await db.execute(
                    select(PromptGenerator)
                    .where(PromptGenerator.target_type == "scene")
                    .where(PromptGenerator.prompt_type == "image2video")
                    .where(PromptGenerator.is_active == True)
                    .order_by(PromptGenerator.is_default.desc())
                    .limit(1)
                )
                video_generator = video_gen_result.scalar_one_or_none()
                
                char_gen_result = await db.execute(
                    select(PromptGenerator)
                    .where(PromptGenerator.target_type == "character")
                    .where(PromptGenerator.is_active == True)
                    .order_by(PromptGenerator.is_default.desc())
                    .limit(1)
                )
                char_generator = char_gen_result.scalar_one_or_none()
                
                total_scenes = len(all_scenes)
                total_characters = len(characters_info)
                total_steps = total_scenes * 4 + total_characters
                current_step = 0
                scenes_processed = 0
                
                print(f"[AUTOMATE] Total scenes: {total_scenes}, Total characters: {total_characters}")
                
                if total_scenes == 0:
                    print("[AUTOMATE] No scenes to process")
                    yield make_event("complete", "没有分镜需要处理", 100, 0, 0, script_title, is_complete=True)
                    return
                
                print(f"[AUTOMATE] Starting processing...")
                yield make_event("init", f"开始处理剧本: {script_title}", 0, 0, total_scenes, script_title)
                
                # 处理每个分镜
                for idx, scene_info in enumerate(all_scenes):
                    # 重新获取场景对象（避免 detached 问题）
                    scene_result = await db.execute(select(Scene).where(Scene.id == scene_info["scene_id"]))
                    scene = scene_result.scalar_one_or_none()
                    if not scene:
                        continue
                    
                    scene_name = scene.title or f"场景 {scene.scene_number}"
                    
                    try:
                        # 构建剧本上下文
                        script_context = {
                            "title": script_title,
                            "genre": script.genre or "",
                            "synopsis": script.description or "",
                            "characters": [{"name": c["name"], "description": c["appearance"] or ""} for c in characters_info],
                            "chapter_info": f"第 {scene_info['chapter_number']} 章：{scene_info['chapter_title'] or ''}\n概要：{scene_info['chapter_summary'] or ''}",
                            "episode_info": f"第 {scene_info['episode_number']} 情节：{scene_info['episode_title'] or ''}\n描述：{scene_info['episode_description'] or ''}"
                        }
                        
                        # 1. 场景描述扩写
                        current_step += 1
                        percentage = int(current_step / total_steps * 100)
                        yield make_event("expand", f"[{idx+1}/{total_scenes}] 扩写场景: {scene_name}", percentage, idx+1, total_scenes, script_title)
                        
                        if scene.content:
                            expanded = await llm_service.expand_scene_content(
                                scene_content=scene.content,
                                scene_title=scene.title or "",
                                scene_mood=scene.mood or "",
                                script_context=script_context
                            )
                            scene.content = expanded.get("content", scene.content)
                        
                        # 2. 提取环境信息 + 扩写 + 生成提示词
                        current_step += 1
                        percentage = int(current_step / total_steps * 100)
                        yield make_event("environment", f"[{idx+1}/{total_scenes}] 处理环境信息: {scene_name}", percentage, idx+1, total_scenes, script_title)
                        
                        if scene.content:
                            env_result = await llm_service.extract_environment(
                                scene_content=scene.content,
                                scene_title=scene.title or ""
                            )
                            scene.environment = env_result.get("environment", {})
                            scene.key_items = env_result.get("key_items", [])
                            flag_modified(scene, "environment")
                            flag_modified(scene, "key_items")
                            
                            if scene.environment or scene.key_items:
                                expanded_env = await llm_service.expand_environment(
                                    environment=scene.environment or {},
                                    key_items=scene.key_items or [],
                                    script_context={
                                        **script_context,
                                        "scene_title": scene.title or "",
                                        "scene_content": scene.content or ""
                                    }
                                )
                                if expanded_env.get("environment"):
                                    scene.environment = expanded_env["environment"]
                                    flag_modified(scene, "environment")
                                if expanded_env.get("key_items"):
                                    scene.key_items = expanded_env["key_items"]
                                    flag_modified(scene, "key_items")
                                
                                model_type = image_generator.model_type if image_generator else "flux"
                                env_prompts = await llm_service.generate_environment_prompt(
                                    environment=scene.environment or {},
                                    key_items=scene.key_items or [],
                                    model_type=model_type,
                                    generator_prompt=image_generator.system_prompt if image_generator else None
                                )
                                scene.environment_prompt = env_prompts.get("environment_prompt", "")
                                scene.items_prompt = env_prompts.get("items_prompt", "")
                                
                                if scene.key_items:
                                    updated_items = []
                                    for item in scene.key_items:
                                        item_prompt = await llm_service.generate_item_prompt(
                                            item=item,
                                            environment=scene.environment or {},
                                            scene_content=scene.content or "",
                                            model_type=model_type,
                                            generator_prompt=image_generator.system_prompt if image_generator else None
                                        )
                                        updated_items.append({**item, "prompt": item_prompt})
                                    scene.key_items = updated_items
                                    flag_modified(scene, "key_items")
                        
                        # 3. 台词自动提取
                        current_step += 1
                        percentage = int(current_step / total_steps * 100)
                        yield make_event("dialogues", f"[{idx+1}/{total_scenes}] 提取台词: {scene_name}", percentage, idx+1, total_scenes, script_title)
                        
                        if scene.content and not scene.dialogues:
                            dialogues = await llm_service.extract_dialogues(scene.content)
                            if dialogues:
                                scene.dialogues = dialogues
                                flag_modified(scene, "dialogues")
                        
                        # 4. 生成提示词
                        current_step += 1
                        percentage = int(current_step / total_steps * 100)
                        yield make_event("prompts", f"[{idx+1}/{total_scenes}] 生成提示词: {scene_name}", percentage, idx+1, total_scenes, script_title)
                        
                        if scene.content:
                            prompts_result = await prompt_service.generate_scene_prompts(
                                db=db,
                                scene=scene,
                                model_types=[image_generator.model_type if image_generator else "flux"],
                                generate_video=True,
                                video_generator_id=video_generator.id if video_generator else None
                            )
                            
                            scene.start_frame_prompt = prompts_result.get("start_frame_prompt")
                            scene.end_frame_prompt = prompts_result.get("end_frame_prompt")
                            scene.image_prompts = prompts_result.get("image_prompts")
                            scene.video_prompt = prompts_result.get("video_prompt")
                            flag_modified(scene, "image_prompts")
                        
                        await db.flush()
                        scenes_processed += 1
                        
                    except Exception as e:
                        print(f"[AUTOMATE] Error processing scene {scene.id}: {e}")
                        import traceback
                        traceback.print_exc()
                        yield make_event("error", f"处理场景 {scene_name} 出错: {str(e)}", percentage, idx+1, total_scenes, script_title)
                        continue
                
                # 5. 角色提示词批量生成
                for char_idx, char_info in enumerate(characters_info):
                    current_step += 1
                    percentage = int(current_step / total_steps * 100)
                    yield make_event("character", f"生成角色提示词: {char_info['name']}", percentage, total_scenes, total_scenes, script_title)
                    
                    try:
                        # 重新获取角色对象
                        char_result = await db.execute(select(Character).where(Character.id == char_info["id"]))
                        character = char_result.scalar_one_or_none()
                        if not character:
                            continue
                        
                        if not character.appearance_prompt:
                            char_desc = f"""角色名称：{character.name}
外貌：{character.appearance or '未描述'}
性格：{character.personality or '未描述'}
年龄：{character.age or '未知'}
性别：{character.gender or '未知'}
职业：{character.occupation or '未知'}"""
                            
                            model_type = char_generator.model_type if char_generator else "flux"
                            prompt = await llm_service.generate_character_prompt(
                                character_info=char_desc,
                                model_type=model_type,
                                generator_prompt=char_generator.system_prompt if char_generator else None
                            )
                            character.appearance_prompt = prompt
                            await db.flush()
                    except Exception as e:
                        print(f"[AUTOMATE] Error generating character prompt for {char_info['name']}: {e}")
                        continue
                
                await db.commit()
                print(f"[AUTOMATE] Completed! Processed {scenes_processed} scenes")
                
                yield make_event("complete", f"自动化处理完成，处理了 {scenes_processed} 个分镜", 100, total_scenes, total_scenes, script_title, is_complete=True)
                
            except Exception as e:
                print(f"[AUTOMATE] Fatal error: {e}")
                import traceback
                traceback.print_exc()
                await db.rollback()
                yield make_event("error", f"处理失败: {str(e)}", 0, is_complete=True)
    
    return StreamingResponse(
        generate_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )
