from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from typing import List

from backend.app.models import get_db, Chapter, Script, Episode
from backend.app.schemas import ChapterCreate, ChapterUpdate, ChapterResponse

router = APIRouter(prefix="/chapters", tags=["章节管理"])


@router.get("/script/{script_id}", response_model=List[ChapterResponse])
async def list_chapters(script_id: int, db: AsyncSession = Depends(get_db)):
    """获取剧本的所有章节"""
    result = await db.execute(
        select(Chapter)
        .where(Chapter.script_id == script_id)
        .options(
            selectinload(Chapter.episodes).selectinload(Episode.scenes)
        )
        .order_by(Chapter.sort_order)
    )
    return result.scalars().all()


@router.get("/{chapter_id:int}", response_model=ChapterResponse)
async def get_chapter(chapter_id: int, db: AsyncSession = Depends(get_db)):
    """获取单个章节"""
    result = await db.execute(
        select(Chapter)
        .where(Chapter.id == chapter_id)
        .options(
            selectinload(Chapter.episodes).selectinload(Episode.scenes)
        )
    )
    chapter = result.scalar_one_or_none()
    
    if not chapter:
        raise HTTPException(status_code=404, detail="章节不存在")
    
    return chapter


@router.post("/script/{script_id}", response_model=ChapterResponse)
async def create_chapter(
    script_id: int,
    chapter_data: ChapterCreate,
    db: AsyncSession = Depends(get_db)
):
    """创建新章节"""
    # 验证剧本存在
    script_result = await db.execute(select(Script).where(Script.id == script_id))
    if not script_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="剧本不存在")
    
    # 获取最大排序值
    max_order_result = await db.execute(
        select(Chapter.sort_order)
        .where(Chapter.script_id == script_id)
        .order_by(Chapter.sort_order.desc())
        .limit(1)
    )
    max_order = max_order_result.scalar() or 0
    
    chapter = Chapter(
        script_id=script_id,
        sort_order=max_order + 1,
        **chapter_data.model_dump()
    )
    db.add(chapter)
    await db.flush()
    # 重新加载带有关联的章节对象，避免异步惰性加载导致序列化错误
    result = await db.execute(
        select(Chapter)
        .options(
            selectinload(Chapter.episodes).selectinload(Episode.scenes)
        )
        .where(Chapter.id == chapter.id)
    )
    return result.scalar_one()


@router.put("/{chapter_id:int}", response_model=ChapterResponse)
async def update_chapter(
    chapter_id: int,
    chapter_data: ChapterUpdate,
    db: AsyncSession = Depends(get_db)
):
    """更新章节"""
    result = await db.execute(select(Chapter).where(Chapter.id == chapter_id))
    chapter = result.scalar_one_or_none()
    
    if not chapter:
        raise HTTPException(status_code=404, detail="章节不存在")
    
    update_data = chapter_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(chapter, key, value)
    
    await db.flush()
    await db.refresh(chapter)
    return chapter


@router.delete("/{chapter_id:int}")
async def delete_chapter(chapter_id: int, db: AsyncSession = Depends(get_db)):
    """删除章节（同时删除其下的所有情节和分镜）"""
    result = await db.execute(select(Chapter).where(Chapter.id == chapter_id))
    chapter = result.scalar_one_or_none()
    
    if not chapter:
        raise HTTPException(status_code=404, detail="章节不存在")
    
    await db.delete(chapter)
    return {"message": "章节已删除"}


@router.put("/script/{script_id}/reorder")
async def reorder_chapters(
    script_id: int,
    chapter_ids: List[int],
    db: AsyncSession = Depends(get_db)
):
    """重新排序章节"""
    for index, chapter_id in enumerate(chapter_ids):
        result = await db.execute(
            select(Chapter).where(
                Chapter.id == chapter_id,
                Chapter.script_id == script_id
            )
        )
        chapter = result.scalar_one_or_none()
        if chapter:
            chapter.sort_order = index
    
    await db.flush()
    return {"message": "排序已更新"}
