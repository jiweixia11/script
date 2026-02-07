from typing import List, Dict, Optional, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.app.models.prompt_generator import PromptGenerator
from backend.app.models.scene import Scene


class PromptService:
    """提示词生成服务"""
    
    async def get_or_create_generator(
        self,
        db: AsyncSession,
        name: str,
        model_type: str,
        prompt_type: str,
        target_type: str,
        default_system_prompt: str,
        default_user_template: str,
        default_output_format: Optional[str] = None
    ) -> PromptGenerator:
        """获取或创建提示词生成器"""
        # 查找现有生成器
        result = await db.execute(
            select(PromptGenerator).where(
                PromptGenerator.model_type == model_type,
                PromptGenerator.prompt_type == prompt_type,
                PromptGenerator.target_type == target_type,
                PromptGenerator.is_active == True
            ).order_by(PromptGenerator.is_default.desc())
        )
        generator = result.scalar_one_or_none()
        
        if generator:
            return generator
            
        # 创建新的默认生成器
        generator = PromptGenerator(
            name=name,
            model_type=model_type,
            prompt_type=prompt_type,
            target_type=target_type,
            system_prompt=default_system_prompt,
            user_prompt_template=default_user_template,
            output_format=default_output_format,
            is_default=True,
            is_active=True
        )
        
        db.add(generator)
        await db.flush()
        await db.refresh(generator)
        
        return generator

    async def get_generator_for_model(
        self,
        db: AsyncSession,
        model_type: str,
        prompt_type: str = "text2image",
        target_type: str = "scene"
    ) -> Optional[PromptGenerator]:
        """获取指定模型的提示词生成器"""
        # 首先查找完全匹配的生成器
        result = await db.execute(
            select(PromptGenerator).where(
                PromptGenerator.model_type == model_type,
                PromptGenerator.prompt_type == prompt_type,
                PromptGenerator.target_type == target_type,
                PromptGenerator.is_active == True
            ).order_by(PromptGenerator.is_default.desc())
        )
        generator = result.scalar_one_or_none()
        
        if generator:
            return generator
        
        # 如果没有完全匹配，查找同类型的任意生成器
        result = await db.execute(
            select(PromptGenerator).where(
                PromptGenerator.prompt_type == prompt_type,
                PromptGenerator.target_type == target_type,
                PromptGenerator.is_active == True
            ).order_by(PromptGenerator.is_default.desc())
        )
        generator = result.scalar_one_or_none()
        
        if generator:
            return generator
        
        # 没有生成器，自动创建默认的
        return await self._create_default_generator(db, model_type, prompt_type, target_type)
    
    async def _create_default_generator(
        self,
        db: AsyncSession,
        model_type: str,
        prompt_type: str,
        target_type: str
    ) -> PromptGenerator:
        """创建默认的提示词生成器"""
        
        if target_type == "character":
            system_prompt = f"""你是一位专业的AI绘图提示词专家，擅长为角色生成精准的外貌描述提示词。

你需要根据角色信息，生成适用于 {model_type} 模型的角色外貌提示词。

要求：
1. 使用英文书写提示词
2. 详细描述角色的外貌特征（面部特征、发型发色、体型、服装等）
3. 包含角色的气质和神态
4. 适配 {model_type} 模型的提示词风格
5. 提示词应该具有一致性，便于在多个场景中复用

直接输出英文提示词，不需要其他解释。"""
            user_template = "角色名称：{character_name}\\n外貌：{appearance}\\n性格：{personality}\\n年龄：{age}\\n性别：{gender}\\n请生成角色肖像提示词。"
            name = f"{model_type.upper()} 角色生成器（自动创建）"
        elif target_type == "environment":
            system_prompt = f"""你是专业的环境概念设计专家。请根据环境描述生成适用于 {model_type} 模型的高质量环境概念图提示词。

要求：
1. 使用英文书写提示词
2. 详细描述环境的布局、光影、色彩和材质
3. 突出环境的氛围和情绪
4. 清晰描述关键物品的细节
5. 添加环境设计相关的质量标签（concept art, environmental design, high detail）

直接输出英文提示词，不需要其他解释。"""
            user_template = "地点：{location}\\n时间：{time}\\n天气：{weather}\\n光线：{lighting}\\n氛围：{atmosphere}\\n描述：{description}\\n关键物品：{key_items}\\n请生成环境概念图提示词。"
            name = f"{model_type.upper()} 环境生成器（自动创建）"
        elif prompt_type == "image2video":
            system_prompt = """你是一位专业的AI视频生成提示词专家。请根据首尾帧信息生成视频过渡提示词。

要求：
1. 描述从首帧到尾帧的动态变化过程
2. 包含镜头运动（推、拉、摇、移、跟、升、降等）
3. 描述运动的速度和节奏
4. 保持画面连贯性
5. 使用清晰的动作描述

直接输出英文提示词，不需要其他解释。"""
            user_template = "场景：{scene_content}\n情绪：{mood}\n首帧：{start_frame}\n尾帧：{end_frame}\n请生成视频过渡提示词。"
            name = f"{model_type.upper()} 视频生成器（自动创建）"
        else:
            system_prompt = f"""你是一位专业的 {model_type} 模型提示词专家。请根据场景描述生成高质量的文生图提示词。

要求：
1. 使用英文书写提示词
2. 包含详细的视觉元素描述（构图、光影、色彩、材质）
3. 使用 {model_type} 模型擅长理解的自然语言描述
4. 添加适当的质量标签（如 high quality, detailed, professional）
5. 描述画面的情绪和氛围

直接输出英文提示词，不需要其他解释。"""
            user_template = "场景：{scene_content}\n情绪：{mood}\n请生成{frame_type}提示词。"
            name = f"{model_type.upper()} 分镜生成器（自动创建）"
        
        generator = PromptGenerator(
            name=name,
            model_type=model_type,
            prompt_type=prompt_type,
            target_type=target_type,
            system_prompt=system_prompt,
            user_prompt_template=user_template,
            is_default=True,
            is_active=True
        )
        
        db.add(generator)
        await db.flush()
        await db.refresh(generator)
        print(f"[OK] Auto-created {target_type} generator for {model_type}/{prompt_type}")
        
        return generator
    
    async def get_generator_by_id(
        self,
        db: AsyncSession,
        generator_id: int
    ) -> Optional[PromptGenerator]:
        """根据 ID 获取生成器"""
        result = await db.execute(
            select(PromptGenerator).where(PromptGenerator.id == generator_id)
        )
        return result.scalar_one_or_none()
    
    async def generate_scene_prompts(
        self,
        db: AsyncSession,
        scene: Scene,
        model_types: List[str],
        generate_video: bool = True,
        generator_ids: Optional[Dict[str, int]] = None,
        video_generator_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """为场景生成所有提示词
        
        Args:
            db: 数据库会话
            scene: 场景对象
            model_types: 模型类型列表
            generate_video: 是否生成视频提示词
            generator_ids: 各模型使用的生成器ID映射，如 {'flux': 1, 'midjourney': 2}
            video_generator_id: 视频生成器ID
        """
        from .llm_service import llm_service
        
        image_prompts = {}
        start_frame_prompt = None
        end_frame_prompt = None
        generator_ids = generator_ids or {}
        
        # 为每个模型类型生成图片提示词
        for model_type in model_types:
            # 优先使用指定的生成器 ID
            generator = None
            if model_type in generator_ids:
                generator = await self.get_generator_by_id(db, generator_ids[model_type])
            
            # 如果没有指定或找不到，使用默认逻辑
            if not generator:
                generator = await self.get_generator_for_model(
                    db, model_type, "text2image", target_type="scene"
                )
            
            generator_prompt = generator.system_prompt if generator else None
            few_shot_examples = generator.few_shot_examples if generator else None
            
            # 获取环境信息
            environment_info = scene.environment if hasattr(scene, 'environment') else None
            key_items = scene.key_items if hasattr(scene, 'key_items') else None
            
            # 生成首帧提示词
            start_prompt = await llm_service.generate_image_prompt(
                scene_content=scene.content or "",
                mood=scene.mood or "neutral",
                model_type=model_type,
                generator_prompt=generator_prompt,
                is_end_frame=False,
                few_shot_examples=few_shot_examples,
                environment_info=environment_info,
                key_items=key_items
            )
            
            # 生成尾帧提示词
            end_prompt = await llm_service.generate_image_prompt(
                scene_content=scene.content or "",
                mood=scene.mood or "neutral",
                model_type=model_type,
                generator_prompt=generator_prompt,
                is_end_frame=True,
                few_shot_examples=few_shot_examples,
                environment_info=environment_info,
                key_items=key_items
            )

            # 规范化：若模型把首尾帧混合输出，按标记拆分，仅保留对应段落
            def _filter_frame_prompt(text: str, frame: str) -> str:
                import re
                t = text or ""
                if frame == "start":
                    m = re.search(r"【首帧[^】]*】(.*?)(?:【尾帧[^】]*】|$)", t, re.S)
                    if m:
                        return m.group(1).strip()
                    t = re.sub(r"【尾帧[^】]*】.*$", "", t, flags=re.S).strip()
                    return t
                else:
                    m = re.search(r"【尾帧[^】]*】(.*)$", t, re.S)
                    if m:
                        return m.group(1).strip()
                    t = re.sub(r"^.*?【首帧[^】]*】", "", t, flags=re.S).strip()
                    return t
            start_prompt = _filter_frame_prompt(start_prompt, "start")
            end_prompt = _filter_frame_prompt(end_prompt, "end")
            
            image_prompts[model_type] = {
                "start_frame": start_prompt,
                "end_frame": end_prompt
            }
            
            # 使用第一个模型的提示词作为默认
            if start_frame_prompt is None:
                start_frame_prompt = start_prompt
                end_frame_prompt = end_prompt
        
        result = {
            "start_frame_prompt": start_frame_prompt,
            "end_frame_prompt": end_frame_prompt,
            "image_prompts": image_prompts
        }
        
        # 生成视频提示词
        if generate_video and start_frame_prompt and end_frame_prompt:
            # 优先使用指定的视频生成器 ID
            video_generator = None
            if video_generator_id:
                video_generator = await self.get_generator_by_id(db, video_generator_id)
            
            if not video_generator:
                video_generator = await self.get_generator_for_model(
                    db, "video", "image2video", target_type="scene"
                )
            
            video_prompt = await llm_service.generate_video_prompt(
                scene_content=scene.content or "",
                start_frame_prompt=start_frame_prompt,
                end_frame_prompt=end_frame_prompt,
                mood=scene.mood or "neutral",
                generator_prompt=video_generator.system_prompt if video_generator else None,
                few_shot_examples=video_generator.few_shot_examples if video_generator else None,
                environment_info=environment_info,
                key_items=key_items
            )
            result["video_prompt"] = video_prompt
        
        return result


# 单例实例
prompt_service = PromptService()
