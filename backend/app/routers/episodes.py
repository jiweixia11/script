from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from typing import List

from backend.app.models import get_db, Episode, Chapter, Scene
from backend.app.schemas import EpisodeCreate, EpisodeUpdate, EpisodeResponse

router = APIRouter(prefix="/episodes", tags=["情节管理"])


@router.get("/chapter/{chapter_id}", response_model=List[EpisodeResponse])
async def list_episodes(chapter_id: int, db: AsyncSession = Depends(get_db)):
    """获取章节的所有情节"""
    result = await db.execute(
        select(Episode)
        .where(Episode.chapter_id == chapter_id)
        .options(
            selectinload(Episode.scenes)
        )
        .order_by(Episode.sort_order)
    )
    return result.scalars().all()


@router.get("/{episode_id:int}", response_model=EpisodeResponse)
async def get_episode(episode_id: int, db: AsyncSession = Depends(get_db)):
    """获取单个情节"""
    result = await db.execute(
        select(Episode)
        .where(Episode.id == episode_id)
        .options(
            selectinload(Episode.scenes)
        )
    )
    episode = result.scalar_one_or_none()
    
    if not episode:
        raise HTTPException(status_code=404, detail="情节不存在")
    
    return episode


@router.post("/chapter/{chapter_id}", response_model=EpisodeResponse)
async def create_episode(
    chapter_id: int,
    episode_data: EpisodeCreate,
    db: AsyncSession = Depends(get_db)
):
    """创建新情节"""
    # 验证章节存在
    chapter_result = await db.execute(select(Chapter).where(Chapter.id == chapter_id))
    if not chapter_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="章节不存在")
    
    # 获取最大排序值
    max_order_result = await db.execute(
        select(Episode.sort_order)
        .where(Episode.chapter_id == chapter_id)
        .order_by(Episode.sort_order.desc())
        .limit(1)
    )
    max_order = max_order_result.scalar() or 0
    
    episode = Episode(
        chapter_id=chapter_id,
        sort_order=max_order + 1,
        **episode_data.model_dump()
    )
    db.add(episode)
    await db.flush()
    await db.refresh(episode)
    return episode


@router.put("/{episode_id:int}", response_model=EpisodeResponse)
async def update_episode(
    episode_id: int,
    episode_data: EpisodeUpdate,
    db: AsyncSession = Depends(get_db)
):
    """更新情节"""
    result = await db.execute(select(Episode).where(Episode.id == episode_id))
    episode = result.scalar_one_or_none()
    
    if not episode:
        raise HTTPException(status_code=404, detail="情节不存在")
    
    update_data = episode_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(episode, key, value)
    
    await db.flush()
    await db.refresh(episode)
    return episode


@router.delete("/{episode_id:int}")
async def delete_episode(episode_id: int, db: AsyncSession = Depends(get_db)):
    """删除情节（同时删除其下的所有分镜）"""
    result = await db.execute(select(Episode).where(Episode.id == episode_id))
    episode = result.scalar_one_or_none()
    
    if not episode:
        raise HTTPException(status_code=404, detail="情节不存在")
    
    await db.delete(episode)
    return {"message": "情节已删除"}


@router.put("/chapter/{chapter_id}/reorder")
async def reorder_episodes(
    chapter_id: int,
    episode_ids: List[int],
    db: AsyncSession = Depends(get_db)
):
    """重新排序情节"""
    for index, episode_id in enumerate(episode_ids):
        result = await db.execute(
            select(Episode).where(
                Episode.id == episode_id,
                Episode.chapter_id == chapter_id
            )
        )
        episode = result.scalar_one_or_none()
        if episode:
            episode.sort_order = index
    
    await db.flush()
    return {"message": "排序已更新"}


@router.post("/{episode_id}/scenes", response_model=EpisodeResponse)
async def add_scene_to_episode(
    episode_id: int,
    scene_id: int,
    db: AsyncSession = Depends(get_db)
):
    """将分镜添加到情节"""
    episode_result = await db.execute(select(Episode).where(Episode.id == episode_id))
    episode = episode_result.scalar_one_or_none()
    
    if not episode:
        raise HTTPException(status_code=404, detail="情节不存在")
    
    scene_result = await db.execute(select(Scene).where(Scene.id == scene_id))
    scene = scene_result.scalar_one_or_none()
    
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    # 获取最大排序值
    max_order_result = await db.execute(
        select(Scene.sort_order)
        .where(Scene.episode_id == episode_id)
        .order_by(Scene.sort_order.desc())
        .limit(1)
    )
    max_order = max_order_result.scalar() or 0
    
    scene.episode_id = episode_id
    scene.sort_order = max_order + 1
    
    await db.flush()
    await db.refresh(episode)
    return episode

