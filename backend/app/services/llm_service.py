import json
import re
from typing import Optional, Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession
from openai import AsyncOpenAI
from backend.config import settings
import logging
from backend.app.services.prompt_service import prompt_service
from backend.app.core.prompt_constants import (
    SCRIPT_INSTRUCTION, SCRIPT_USER_TEMPLATE, SCRIPT_FORMAT,
    OUTLINE_INSTRUCTION, OUTLINE_USER_TEMPLATE, OUTLINE_FORMAT,
    EPISODE_INSTRUCTION, EPISODE_USER_TEMPLATE, EPISODE_FORMAT,
    SCENE_INSTRUCTION, SCENE_USER_TEMPLATE, SCENE_FORMAT,
    NOVEL_PARSE_INSTRUCTION, NOVEL_PARSE_FORMAT,
    NOVEL_CONTINUE_INSTRUCTION, NOVEL_CONTINUE_FORMAT
)

logger = logging.getLogger(__name__)


class LLMService:
    """大模型调用服务 - 支持多种 LLM 提供商"""
    
    # 支持的提供商列表
    SUPPORTED_PROVIDERS = ["openai", "volcengine", "qwen", "zhipu", "openrouter"]
    
    def __init__(self):
        self._init_client()
    
    def _init_client(self):
        """初始化 LLM 客户端"""
        llm_config = settings.get_llm_config()
        
        self.provider = settings.LLM_PROVIDER
        self.model = llm_config["model"]
        
        if llm_config["api_key"]:
            # OpenRouter 需要额外的请求头
            extra_headers = {}
            timeout_seconds = 60.0  # 默认超时60秒
            
            if self.provider == "openrouter":
                extra_headers = {
                    "HTTP-Referer": "https://github.com/script-generator",
                    "X-Title": "AI Script Generator"
                }
                # OpenRouter 可能需要更长的超时时间
                timeout_seconds = 300.0  # 5分钟超时
            
            self.client = AsyncOpenAI(
                api_key=llm_config["api_key"],
                base_url=llm_config["base_url"],
                default_headers=extra_headers if extra_headers else None,
                timeout=timeout_seconds
            )
            logging.info(f"[OK] LLM service initialized: {self.provider} ({self.model}), timeout={timeout_seconds}s")
        else:
            self.client = None
            logging.info(f"[WARN] LLM API Key not configured, using mock data")
    
    def _get_content_from_response(self, response) -> str:
        """安全地从 LLM 响应中提取内容"""
        if not response:
            raise ValueError("Response is None")
        
        if not hasattr(response, "choices") or not response.choices:
            # 记录异常响应以便调试
            logging.error(f"Invalid response structure: {response}")
            raise ValueError("Response has no choices")
            
        if not response.choices[0].message:
            raise ValueError("Response choice has no message")
            
        content = response.choices[0].message.content
        if content is None:
            logging.warning("Response content is None")
            return ""
            
        return content

    def switch_provider(self, provider: str) -> bool:
        """切换 LLM 提供商"""
        if provider.lower() not in self.SUPPORTED_PROVIDERS:
            return False
        
        settings.LLM_PROVIDER = provider.lower()
        self._init_client()
        return True
    
    def get_current_provider(self) -> Dict[str, str]:
        """获取当前提供商信息"""
        return {
            "provider": self.provider,
            "model": self.model,
            "available": self.client is not None
        }
    
    async def optimize_character_prompt(
        self,
        prompt: str,
        model_type: str
    ) -> str:
        """优化角色提示词"""
        system_prompt = f"""你是一位专业的AI绘图提示词专家。你需要根据用户的描述优化角色提示词，使其更适合 {model_type} 模型生成高质量图片。
        
        要求：
        1. 保持角色的核心特征不变
        2. 增加细节描述（光影、质感、构图等）
        3. 使用英文输出
        4. 直接输出提示词，不要包含其他解释
        5. 必须确保是人物正面全身或半身像 (Front view, looking at camera)"""
        
        user_prompt = f"请优化以下角色提示词：\n{prompt}"
        
        print(f"--------------------------------------------------", flush=True)
        print(f"[LLM Input] Prompt Optimization for {model_type}:", flush=True)
        print(user_prompt, flush=True)
        print(f"--------------------------------------------------", flush=True)
        
        if not self.client:
            print(f"[LLM Output] (Mock): {prompt}", flush=True)
            return prompt
            
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7
            )
            result = response.choices[0].message.content.strip()
            
            print(f"--------------------------------------------------", flush=True)
            print(f"[LLM Output] Optimized Prompt:", flush=True)
            print(result, flush=True)
            print(f"--------------------------------------------------", flush=True)
            
            return result
        except Exception as e:
            logger.error(f"Error optimizing character prompt: {e}")
            return prompt

    async def generate_script(
        self,
        description: str,
        genre: Optional[str] = None,
        style: Optional[str] = None,
        chapters: int = 5,
        episodes_per_chapter: int = 2,
        scenes_per_episode: int = 2,
        db: Optional[AsyncSession] = None
    ) -> Dict[str, Any]:
        """根据一句话描述生成完整剧本"""
        
        # 准备变量
        genre_part = f"类型偏好：{genre}\n" if genre else ""
        style_part = f"风格偏好：{style}\n" if style else ""

        if db:
            generator = await prompt_service.get_or_create_generator(
                db,
                name="一键生成剧本",
                model_type="llm",
                prompt_type="full_script",
                target_type="script_generator",
                default_system_prompt=SCRIPT_INSTRUCTION,
                default_user_template=SCRIPT_USER_TEMPLATE,
                default_output_format=SCRIPT_FORMAT
            )
            
            system_prompt = generator.system_prompt
            if generator.output_format:
                system_prompt += "\n\n" + generator.output_format
            elif not generator.system_prompt.strip().endswith("}"): # Fallback if not in system_prompt and output_format is empty
                 system_prompt += "\n\n" + SCRIPT_FORMAT
            
            # 使用模板生成用户提示词
            try:
                user_prompt = generator.user_prompt_template.format(
                    description=description,
                    genre_part=genre_part,
                    style_part=style_part,
                    chapters=chapters,
                    episodes_per_chapter=episodes_per_chapter,
                    scenes_per_episode=scenes_per_episode
                )
            except Exception as e:
                logging.error(f"Error formatting user prompt: {e}")
                # Fallback to default template logic if custom template fails
                user_prompt = SCRIPT_USER_TEMPLATE.format(
                    description=description,
                    genre_part=genre_part,
                    style_part=style_part,
                    chapters=chapters,
                    episodes_per_chapter=episodes_per_chapter,
                    scenes_per_episode=scenes_per_episode
                )
        else:
            system_prompt = SCRIPT_INSTRUCTION + "\n\n" + SCRIPT_FORMAT
            user_prompt = SCRIPT_USER_TEMPLATE.format(
                description=description,
                genre_part=genre_part,
                style_part=style_part,
                chapters=chapters,
                episodes_per_chapter=episodes_per_chapter,
                scenes_per_episode=scenes_per_episode
            )
        
        if not self.client:
            # 返回模拟数据用于测试
            # return self._get_mock_script(description, chapters, episodes_per_chapter, scenes_per_episode)
            raise ValueError("LLM client not initialized. Please check your API key configuration.")
        
        # 根据请求的内容量计算需要的 token 数
        # 每个场景大约需要 200-300 tokens
        total_scenes = chapters * episodes_per_chapter * scenes_per_episode
        estimated_tokens = max(4000, total_scenes * 400 + 2000)
        # 限制最大 token 数，避免超出模型限制
        max_tokens = 1024*32
        
        logging.info(f"[GENERATE_SCRIPT] Generating {chapters} chapters x {episodes_per_chapter} episodes x {scenes_per_episode} scenes = {total_scenes} scenes, max_tokens={max_tokens}")
        logging.info(f"[GENERATE_SCRIPT] Provider: {self.provider}, Model: {self.model}")
        
        try:
            logging.info(f"[GENERATE_SCRIPT] Sending request to LLM API...")
            # 构建请求参数
            request_params = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "temperature": 0.8,
                "max_tokens": max_tokens,
                "response_format": {"type": "json_object"}
            }
            
            response = await self.client.chat.completions.create(**request_params)
            logging.info(f"[GENERATE_SCRIPT] Received response from LLM API")
            
            content = self._get_content_from_response(response)
            logging.info(f"[GENERATE_SCRIPT] Response length: {len(content)} chars")
            
            # 预处理 JSON 字符串，清理可能导致解析失败的格式问题
            content = self._preprocess_json_string(content)
            logging.info(f"[GENERATE_SCRIPT] JSON preprocessed, ready to parse")
            
            # 检查响应是否被截断（通常表现为 JSON 不完整）
            try:
                result = json.loads(content)
            except Exception as fix_error:
                logging.error(f"[GENERATE_SCRIPT] Failed to fix JSON with LLM: {fix_error}")
                fixed_content = await self._fix_json_with_llm(content, str(e))
                result = json.loads(fixed_content)
                logging.info(f"[GENERATE_SCRIPT] Successfully fixed JSON with LLM")
                return result
            
            # 验证结构完整性
            actual_chapters = len(result.get("chapters", []))
            actual_scenes = 0
            for ch in result.get("chapters", []):
                for ep in ch.get("episodes", []):
                    actual_scenes += len(ep.get("scenes", []))
            
            logging.info(f"[GENERATE_SCRIPT] Generated {actual_chapters} chapters, {actual_scenes} scenes (requested {total_scenes})")
            
            if actual_scenes < total_scenes * 0.5:
                logging.info(f"[GENERATE_SCRIPT] Warning: Generated content seems incomplete")
                # return self._get_mock_script(description, chapters, episodes_per_chapter, scenes_per_episode)
                # 不降级处理，直接返回结果，让前端或用户决定是否接受
                return result
            
            return result
        except json.JSONDecodeError as e:
            logging.info(f"[GENERATE_SCRIPT] JSON parse error: {e}")
            logging.info(f"[GENERATE_SCRIPT] Raw content (first 500 chars): {content[:500] if content else 'None'}")
            raise e
        except Exception as e:
            logging.error(f"[GENERATE_SCRIPT] Error: {e}", exc_info=True)
            # return self._get_mock_script(description, chapters, episodes_per_chapter, scenes_per_episode)
            raise e
    
    async def generate_image_prompt(
        self,
        scene_content: str,
        mood: str,
        model_type: str,
        generator_prompt: Optional[str] = None,
        is_end_frame: bool = False,
        few_shot_examples: Optional[List[Dict[str, str]]] = None,
        environment_info: Optional[Dict[str, Any]] = None,
        key_items: Optional[List[Dict[str, str]]] = None
    ) -> str:
        """生成文生图提示词"""
        
        frame_type = "结尾帧" if is_end_frame else "开始帧"
        
        # 构建环境参考信息
        env_reference = ""
        if environment_info:
            env_reference = f"""
【环境参考】
- 地点：{environment_info.get('location', '未知')}
- 时间：{environment_info.get('time', '未知')}
- 天气：{environment_info.get('weather', '未知')}
- 光线：{environment_info.get('lighting', '未知')}
- 氛围：{environment_info.get('atmosphere', '未知')}
"""
        
        items_reference = ""
        if key_items:
            items_list = ", ".join([item.get('name', '') for item in key_items if item.get('name')])
            if items_list:
                items_reference = f"\n【关键物品】{items_list}"
        
        default_system_prompt = f"""你是一位专业的AI绘图提示词专家。你需要根据场景描述生成适用于 {model_type} 模型的文生图提示词。

要求：
1. 提示词需要精准描述画面内容
2. 包含画面构图、光影、色彩等视觉元素
3. 适配 {model_type} 模型的提示词风格
4. 当前需要生成的是场景的{frame_type}
5. 如果提供了环境参考信息，请融入到提示词中

直接输出提示词，不需要其他解释。"""

        system_prompt = generator_prompt if generator_prompt else default_system_prompt
        
        user_prompt = f"""场景描述：{scene_content}
情绪氛围：{mood}{env_reference}{items_reference}
生成{frame_type}的提示词。"""
        
        if not self.client:
            return self._get_mock_image_prompt(scene_content, model_type, is_end_frame)
        
        try:
            # 构建消息列表
            messages = [{"role": "system", "content": system_prompt}]
            
            # 添加 few-shot 示例
            if few_shot_examples:
                for example in few_shot_examples:
                    if example.get("input") and example.get("output"):
                        messages.append({"role": "user", "content": example["input"]})
                        messages.append({"role": "assistant", "content": example["output"]})
            
            # 添加用户请求
            messages.append({"role": "user", "content": user_prompt})
            
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.7
            )
            result_text = response.choices[0].message.content.strip()
            
            # 尝试解析 JSON 格式的响应
            return self._parse_prompt_response(result_text)
        except Exception as e:
            logging.info(f"Error generating image prompt: {e}")
            return self._get_mock_image_prompt(scene_content, model_type, is_end_frame)
    
    async def generate_video_prompt(
        self,
        scene_content: str,
        start_frame_prompt: str,
        end_frame_prompt: str,
        mood: str,
        generator_prompt: Optional[str] = None,
        few_shot_examples: Optional[List[Dict[str, str]]] = None,
        environment_info: Optional[Dict[str, Any]] = None,
        key_items: Optional[List[Dict[str, str]]] = None
    ) -> str:
        """生成图生视频提示词"""
        
        # 构建环境参考信息
        env_reference = ""
        if environment_info:
            env_reference = f"""
【环境参考】
- 地点：{environment_info.get('location', '未知')}
- 时间：{environment_info.get('time', '未知')}
- 光线：{environment_info.get('lighting', '未知')}
- 氛围：{environment_info.get('atmosphere', '未知')}
"""
        
        items_reference = ""
        if key_items:
            items_list = ", ".join([item.get('name', '') for item in key_items if item.get('name')])
            if items_list:
                items_reference = f"\n【关键物品】{items_list}"
        
        default_system_prompt = """你是一位专业的AI视频生成提示词专家。你需要根据场景描述和首尾帧信息，生成图生视频的提示词。

要求：
1. 描述从首帧到尾帧的动态变化
2. 包含镜头运动（推拉摇移等）
3. 描述动作和变化的节奏
4. 适合AI视频生成模型理解
5. 如果提供了环境参考信息，请融入到提示词中

直接输出提示词，不需要其他解释。"""

        system_prompt = generator_prompt if generator_prompt else default_system_prompt
        
        user_prompt = f"""场景描述：{scene_content}
情绪氛围：{mood}
首帧提示词：{start_frame_prompt}
尾帧提示词：{end_frame_prompt}{env_reference}{items_reference}

请生成连接首尾帧的视频过渡提示词。"""
        
        if not self.client:
            return self._get_mock_video_prompt(scene_content)
        
        try:
            # 构建消息列表
            messages = [{"role": "system", "content": system_prompt}]
            
            # 添加 few-shot 示例
            if few_shot_examples:
                for example in few_shot_examples:
                    if example.get("input") and example.get("output"):
                        messages.append({"role": "user", "content": example["input"]})
                        messages.append({"role": "assistant", "content": example["output"]})
            
            # 添加用户请求
            messages.append({"role": "user", "content": user_prompt})
            
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.7
            )
            result_text = response.choices[0].message.content.strip()
            
            # 尝试解析 JSON 格式的响应
            return self._parse_prompt_response(result_text)
        except Exception as e:
            logging.info(f"Error generating video prompt: {e}")
            return self._get_mock_video_prompt(scene_content)
    
    def _preprocess_json_string(self, json_str: str) -> str:
        """预处理 JSON 字符串，修复常见的格式问题
        
        Args:
            json_str: 原始 JSON 字符串
            
        Returns:
            清理后的 JSON 字符串
        """
        if not json_str:
            return json_str
        
        # 移除可能的 markdown 代码块标记
        if json_str.startswith("```json"):
            json_str = json_str[7:]
        elif json_str.startswith("```"):
            json_str = json_str[3:]
        
        if json_str.endswith("```"):
            json_str = json_str[:-3]
        
        # 去除首尾空白
        json_str = json_str.strip()
        
        # 记录原始内容的一部分用于调试
        logging.debug(f"[PREPROCESS_JSON] Original (first 200 chars): {json_str[:200]}")
        
        try:
            # 尝试直接解析，如果成功则说明不需要预处理
            json.loads(json_str)
            logging.info(f"[PREPROCESS_JSON] JSON is valid, no preprocessing needed")
            return json_str
        except json.JSONDecodeError as e:
            logging.info(f"[PREPROCESS_JSON] JSON needs preprocessing, error: {e}")
            
            # 如果解析失败，进行一些基本的清理
            # 注意：这里只做简单的清理，复杂的修复交给 _fix_json_with_llm
            
            # 处理常见的转义问题（但要小心不要破坏正确的转义）
            # 移除 BOM 标记
            if json_str.startswith('\ufeff'):
                json_str = json_str[1:]
            
            # 移除控制字符（但保留 \n, \r, \t）
            # 替换不可见的控制字符（除了换行、回车、制表符）
            json_str = re.sub(r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]', '', json_str)
            
            logging.debug(f"[PREPROCESS_JSON] After cleanup (first 200 chars): {json_str[:200]}")
            
            return json_str
    
    async def _fix_json_with_llm(self, broken_json: str, error_message: str) -> str:
        """使用大模型修复格式错误的 JSON
        
        Args:
            broken_json: 格式错误的 JSON 字符串
            error_message: JSON 解析错误信息
            
        Returns:
            修复后的 JSON 字符串
        """
        if not self.client:
            raise Exception("LLM client not available")
        
        system_prompt = """你是一个专业的 JSON 修复专家。用户会给你一个格式错误的 JSON 字符串和错误信息，你需要：
1. 分析错误原因（如缺少引号、括号不匹配、逗号错误等）
2. 修复 JSON 格式错误
3. 保持原有数据内容不变，只修复格式问题
4. 直接返回修复后的完整 JSON，不要添加任何解释或其他文本
5. 确保返回的是有效的 JSON 格式"""

        user_prompt = f"""请修复以下 JSON 格式错误：

错误信息：{error_message}

需要修复的 JSON（可能不完整或有格式错误）：
{broken_json}

请直接返回修复后的完整 JSON，不要添加任何其他内容。"""

        logging.info(f"[FIX_JSON] Sending to LLM for repair, original length: {len(broken_json)} chars")
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,  # 使用较低的温度以保持一致性
                max_tokens=8000   # 给足够的 token 来修复完整的 JSON
            )
            
            fixed_content = response.choices[0].message.content.strip()
            
            # 移除可能的 markdown 代码块标记
            if fixed_content.startswith("```json"):
                fixed_content = fixed_content[7:]
            elif fixed_content.startswith("```"):
                fixed_content = fixed_content[3:]
            
            if fixed_content.endswith("```"):
                fixed_content = fixed_content[:-3]
            
            fixed_content = fixed_content.strip()
            
            logging.info(f"[FIX_JSON] LLM returned fixed JSON, length: {len(fixed_content)} chars")
            
            return fixed_content
            
        except Exception as e:
            logging.error(f"[FIX_JSON] Error calling LLM: {e}")
            raise
    
    def _get_mock_script(self, description: str, chapters: int, episodes_per_chapter: int, scenes_per_episode: int) -> Dict:
        """返回模拟剧本数据（新结构：章节 → 情节 → 分镜）"""
        mock_chapters = []
        for c in range(chapters):
            mock_episodes = []
            for e in range(episodes_per_chapter):
                mock_scenes = []
                for s in range(scenes_per_episode):
                    # 生成带有台词格式的场景内容
                    scene_content = f"""这是第 {c + 1} 章第 {e + 1} 情节的第 {s + 1} 个分镜。
                    
画面展现了故事的关键时刻。林晓站在窗前，望着远方。

【林晓】："我一定会找到答案的。"

陈默走进房间，轻声说道。

【陈默】："我会一直支持你的。"

林晓转身，微微一笑。"""
                    
                    mock_scenes.append({
                        "scene_number": s + 1,
                        "title": f"分镜 {s + 1}",
                        "content": scene_content,
                        "dialogues": [
                            {"character": "林晓", "line": "我一定会找到答案的。"},
                            {"character": "陈默", "line": "我会一直支持你的。"}
                        ],
                        "mood": ["紧张", "温馨", "神秘", "欢快"][(c + e + s) % 4],
                        "duration": 30
                    })
                mock_episodes.append({
                    "episode_number": e + 1,
                    "title": f"情节 {e + 1}",
                    "description": f"这是第 {c + 1} 章的第 {e + 1} 个情节",
                    "mood": ["紧张", "温馨", "神秘", "欢快"][(c + e) % 4],
                    "scenes": mock_scenes
                })
            mock_chapters.append({
                "chapter_number": c + 1,
                "title": f"第{c + 1}章",
                "summary": f"这是第 {c + 1} 章的概要内容",
                "episodes": mock_episodes
            })
        
        return {
            "title": f"基于「{description}」的剧本",
            "genre": "剧情",
            "synopsis": f"这是一个关于「{description}」的精彩故事...",
            "characters": [
                {
                    "name": "林晓",
                    "description": "故事的主人公，一个充满正义感的年轻人",
                    "age": "25",
                    "gender": "male",
                    "occupation": "侦探",
                    "appearance": "身材修长，眼神锐利，短发干练，穿着简约的黑色风衣",
                    "personality": "聪明睿智，冷静沉着，内心正义，对朋友忠诚，有时略显固执",
                    "role_type": "protagonist"
                },
                {
                    "name": "陈默",
                    "description": "协助主角的重要角色，主角的好友兼搭档",
                    "age": "27",
                    "gender": "male",
                    "occupation": "技术专家",
                    "appearance": "中等身材，戴眼镜，留着短发，穿着休闲的衬衫和牛仔裤",
                    "personality": "温和友善，思维缜密，技术能力强，善于分析问题，有时过于谨慎",
                    "role_type": "supporting"
                }
            ],
            "chapters": mock_chapters
        }
    
    def _parse_prompt_response(self, response_text: str) -> str:
        """解析 LLM 响应，提取纯文本提示词（处理可能的 JSON 包装）"""
        import json
        
        text = response_text.strip()
        
        # 如果响应被 markdown 代码块包裹，先移除
        if text.startswith("```"):
            lines = text.split("\n")
            # 移除第一行（```json 或 ```）和最后一行（```）
            if lines[-1].strip() == "```":
                lines = lines[1:-1]
            else:
                lines = lines[1:]
            text = "\n".join(lines).strip()
        
        # 尝试解析为 JSON
        try:
            data = json.loads(text)
            
            # 处理各种可能的 JSON 结构
            if isinstance(data, dict):
                # {"prompt": "..."} 或 {"prompts": [...]}
                if "prompt" in data:
                    return str(data["prompt"])
                elif "prompts" in data:
                    prompts = data["prompts"]
                    if isinstance(prompts, list) and len(prompts) > 0:
                        # 如果是列表，取第一个或拼接
                        if isinstance(prompts[0], str):
                            return prompts[0]
                        elif isinstance(prompts[0], dict) and "prompt" in prompts[0]:
                            return prompts[0]["prompt"]
                        else:
                            return str(prompts[0])
                    return str(prompts)
                elif "video_prompt" in data:
                    return str(data["video_prompt"])
                elif "content" in data:
                    return str(data["content"])
                elif "text" in data:
                    return str(data["text"])
                else:
                    # 尝试获取第一个字符串值
                    for value in data.values():
                        if isinstance(value, str) and len(value) > 20:
                            return value
            elif isinstance(data, list) and len(data) > 0:
                # 如果直接是数组
                if isinstance(data[0], str):
                    return data[0]
                elif isinstance(data[0], dict) and "prompt" in data[0]:
                    return data[0]["prompt"]
        except json.JSONDecodeError:
            # 不是 JSON，直接返回原文本
            pass
        
        return text

    def _get_mock_image_prompt(self, scene_content: str, model_type: str, is_end_frame: bool) -> str:
        """返回模拟图片提示词"""
        frame_desc = "ending" if is_end_frame else "beginning"
        return f"A cinematic {frame_desc} shot, {scene_content[:100]}, professional lighting, high quality, 8k resolution, {model_type} style"
    
    def _get_mock_video_prompt(self, scene_content: str) -> str:
        """返回模拟视频提示词"""
        return f"Smooth camera movement, cinematic transition, {scene_content[:100]}, dynamic motion, professional filmmaking"
    
    async def generate_character_prompt(
        self,
        character_info: str,
        model_type: str = "flux",
        generator_prompt: Optional[str] = None,
        few_shot_examples: Optional[List[Dict[str, str]]] = None
    ) -> str:
        """生成角色提示词"""
        
        default_system_prompt = f"""你是一位专业的AI绘图提示词专家，擅长为角色生成精准的外貌描述提示词。

你需要根据角色信息，生成适用于 {model_type} 模型的角色外貌提示词。

要求：
1. 使用英文书写提示词
2. 详细描述角色的外貌特征（面部特征、发型发色、体型、服装等）
3. 包含角色的气质和神态
4. 适配 {model_type} 模型的提示词风格
5. 提示词应该具有一致性，便于在多个场景中复用

直接输出英文提示词，不需要其他解释。"""

        system_prompt = generator_prompt if generator_prompt else default_system_prompt

        user_prompt = f"""请根据以下角色信息生成角色外貌提示词：

{character_info}

请生成一个详细的角色外貌描述提示词。"""
        
        if not self.client:
            return self._get_mock_character_prompt(character_info)
        
        try:
            # 构建消息列表
            messages = [{"role": "system", "content": system_prompt}]
            
            # 添加 few-shot 示例
            if few_shot_examples:
                for example in few_shot_examples:
                    if example.get("input") and example.get("output"):
                        messages.append({"role": "user", "content": example["input"]})
                        messages.append({"role": "assistant", "content": example["output"]})
            
            # 添加用户请求
            messages.append({"role": "user", "content": user_prompt})
            
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.7
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logging.info(f"Error generating character prompt: {e}")
            return self._get_mock_character_prompt(character_info)
    
    def _get_mock_character_prompt(self, character_info: str) -> str:
        """返回模拟角色提示词"""
        # 从角色信息中提取名称
        name = "character"
        if "角色名称：" in character_info:
            name = character_info.split("角色名称：")[1].split("\n")[0].strip()
        
        return f"A detailed portrait of {name}, professional photography, studio lighting, high quality, 8k resolution, detailed facial features, elegant appearance, cinematic style"
    
    async def expand_scene_content(
        self,
        scene_content: str,
        scene_title: str,
        scene_mood: str,
        script_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """扩写场景描述，参考整个剧本保持连贯性"""
        
        system_prompt = """你是一位专业的剧本创作大师，擅长扩写和丰富场景描述。

你需要根据当前场景的简要描述和整个剧本的上下文，扩写出更加详细、生动的场景内容。

【重要】扩写原则：
1. 必须保留原有内容：原有的台词、对话、动作描述等必须完整保留，不能删除或大幅修改
2. 不得更改提供的台词/独白文本，任何扩写只作为场景内容的补充
3. 在原有基础上扩展：只是在原有内容的基础上添加更多细节，而不是重写

【对话标注规则】：
1. 所有对话的说话人必须使用具体的角色名称，来源于提供的角色列表（characters）。
2. 严禁使用“主角”“配角”“路人”等泛化代称。
3. 若原文中出现泛化代称，请根据上下文将其映射到最合理的已有角色名称；确实无法判断时可以新增一个明确称谓（如“咖啡店店员”），但不要使用“配角”等代称，并在本次输出中保持该称谓一致。

扩写要求：
1. 保持与整体剧情的连贯性
2. 在原有内容前后添加环境描写（时间、地点、氛围、光线等）
3. 细化人物动作和表情（补充原有动作的细节）
4. 保留原有的所有台词，可以在台词前后添加动作描写
5. 如果原文没有台词，可以适当添加符合情节的对话（使用格式：【角色名】："台词内容"）
6. 体现场景的情绪氛围
7. 内容要有画面感，适合后续生成视频

请以 JSON 格式输出，格式如下：
{
    "content": "扩写后的详细场景描述（必须保留原有台词和关键内容）",
    "dialogues": [
        {"character": "角色名", "line": "台词内容"}
    ]
}

注意：dialogues 中应包含原有的所有台词以及新添加的台词，且角色名必须为具体名称而非代称。

只输出 JSON，不需要其他解释。"""

        # 构建剧本上下文
        context_text = f"""【剧本信息】
标题：{script_context.get('title', '未命名')}
类型：{script_context.get('genre', '未知')}
概要：{script_context.get('synopsis', '')}

【角色列表】
"""
        for char in script_context.get('characters', []):
            context_text += f"- {char.get('name', '')}: {char.get('description', '')}\n"
        dialogues_ctx = script_context.get('dialogues', [])
        if dialogues_ctx:
            context_text += "\n【现有台词/独白（仅参考，不修改原文本）】\n"
            for d in dialogues_ctx:
                name = d.get('character') or d.get('speaker') or ''
                line = d.get('line') or d.get('content') or ''
                context_text += f"- {name}: {line}\n"
        
        # 添加章节和情节上下文
        if script_context.get('chapter_info'):
            context_text += f"\n【当前章节】\n{script_context['chapter_info']}\n"
        
        if script_context.get('episode_info'):
            context_text += f"\n【当前情节】\n{script_context['episode_info']}\n"
        
        # 添加前后场景上下文
        if script_context.get('prev_scene'):
            context_text += f"\n【前一个分镜】\n{script_context['prev_scene']}\n"
        
        if script_context.get('next_scene'):
            context_text += f"\n【后一个分镜】\n{script_context['next_scene']}\n"

        user_prompt = f"""{context_text}

【当前分镜】
标题：{scene_title or '未命名'}
情绪氛围：{scene_mood or '未指定'}

【原始内容（必须保留）】
{scene_content}

请在保留上述原始内容的基础上进行扩写，使其更加详细、生动、有画面感。
特别注意：原有的台词和关键动作描述必须完整保留！"""

        if not self.client:
            return self._get_mock_expanded_content(scene_content)
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.8
            )
            
            result_text = response.choices[0].message.content.strip()
            
            # 尝试解析 JSON
            import json
            
            # 清理可能的 markdown 代码块
            if result_text.startswith("```"):
                lines = result_text.split("\n")
                result_text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
            
            result = json.loads(result_text)
            return result
            
        except Exception as e:
            logging.info(f"Error expanding scene content: {e}")
            return self._get_mock_expanded_content(scene_content)
    
    def _get_mock_expanded_content(self, original_content: str) -> Dict[str, Any]:
        """返回模拟扩写内容"""
        expanded = f"""【扩写后的场景】

{original_content}

（场景扩写）
阳光透过落地窗洒入房间，在地板上投下斑驳的光影。空气中弥漫着淡淡的咖啡香气。

主角缓缓走到窗前，目光望向远处的天际线，眉头微微皱起，似乎在思考着什么重要的事情。

【主角】："时间不多了，我必须做出选择。"

身后传来脚步声，配角推门而入，手中端着两杯热腾腾的咖啡。

【配角】："我给你带了杯咖啡，别太担心，我们会一起想办法的。"

主角转过身，接过咖啡，嘴角微微上扬。

【主角】："谢谢你一直陪在我身边。"

两人相视而笑，温暖的阳光洒在他们身上，仿佛预示着希望的到来。"""
        
        return {
            "content": expanded,
            "dialogues": [
                {"character": "主角", "line": "时间不多了，我必须做出选择。"},
                {"character": "配角", "line": "我给你带了杯咖啡，别太担心，我们会一起想办法的。"},
                {"character": "主角", "line": "谢谢你一直陪在我身边。"}
            ]
        }

    async def extract_environment(self, scene_content: str, scene_title: str = "") -> Dict[str, Any]:
        """从场景内容中提取环境信息和关键物品"""
        
        system_prompt = """你是一位专业的场景分析师。你需要从场景描述中提取环境信息和关键物品。

请以 JSON 格式输出，格式如下：
{
    "environment": {
        "location": "地点（如：室内客厅、户外公园、城市街道等）",
        "time": "时间（如：清晨、黄昏、深夜等）",
        "weather": "天气/季节（如：晴天、雨天、雪天、春天等，室内可以是"室内"）",
        "lighting": "光线（如：自然光、柔和灯光、昏暗、明亮等）",
        "atmosphere": "整体氛围（如：温馨、紧张、神秘、浪漫等）",
        "description": "环境的详细描述（50-100字）"
    },
    "key_items": [
        {
            "name": "物品名称",
            "description": "物品的外观描述",
            "significance": "物品在场景中的作用或象征意义"
        }
    ]
}

注意：
1. 如果场景中没有明确提到某项信息，请根据上下文合理推断
2. 关键物品只提取对场景重要的物品（最多5个）
3. 只输出 JSON，不需要其他解释"""

        user_prompt = f"""请分析以下场景，提取环境信息和关键物品：

场景标题：{scene_title or '未命名'}
场景内容：{scene_content}"""

        if not self.client:
            return self._get_mock_environment()
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.5
            )
            
            result_text = response.choices[0].message.content.strip()
            
            # 清理可能的 markdown 代码块
            if result_text.startswith("```"):
                lines = result_text.split("\n")
                result_text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
            
            import json
            result = json.loads(result_text)
            return result
            
        except Exception as e:
            logging.info(f"Error extracting environment: {e}")
            return self._get_mock_environment()
    
    def _get_mock_environment(self) -> Dict[str, Any]:
        """返回模拟环境信息"""
        return {
            "environment": {
                "location": "室内",
                "time": "白天",
                "weather": "室内",
                "lighting": "自然光",
                "atmosphere": "平静",
                "description": "一个普通的室内场景，光线柔和，氛围平静。"
            },
            "key_items": [
                {
                    "name": "桌子",
                    "description": "一张木质桌子",
                    "significance": "场景中的主要家具"
                }
            ]
        }

    async def generate_environment_prompt(
        self,
        environment: Dict[str, Any],
        key_items: List[Dict[str, str]],
        model_type: str = "flux",
        generator_prompt: Optional[str] = None
    ) -> Dict[str, str]:
        """生成环境和物品的提示词"""
        
        default_system_prompt = f"""你是一位专业的AI绘图提示词专家，擅长生成场景环境的提示词。

你需要根据环境信息和关键物品，生成适用于 {model_type} 模型的场景环境提示词。

要求：
1. 使用英文书写提示词
2. 详细描述环境的视觉特征（地点、光线、氛围、色调等）
3. 包含关键物品的描述
4. 适配 {model_type} 模型的提示词风格
5. 提示词应该可以作为背景/场景参考

请输出两个提示词：
1. environment_prompt: 描述整体环境的提示词
2. items_prompt: 描述关键物品的提示词

请以 JSON 格式输出：
{{"environment_prompt": "...", "items_prompt": "..."}}

只输出 JSON，不需要其他解释。"""

        system_prompt = generator_prompt if generator_prompt else default_system_prompt

        env_desc = f"""地点：{environment.get('location', '未知')}
时间：{environment.get('time', '未知')}
天气：{environment.get('weather', '未知')}
光线：{environment.get('lighting', '未知')}
氛围：{environment.get('atmosphere', '未知')}
描述：{environment.get('description', '')}"""

        items_desc = ""
        for item in key_items:
            items_desc += f"\n- {item.get('name', '')}: {item.get('description', '')} ({item.get('significance', '')})"

        user_prompt = f"""请根据以下环境和物品信息生成提示词：

【环境信息】
{env_desc}

【关键物品】{items_desc if items_desc else '无'}

请生成环境提示词和物品提示词。"""

        if not self.client:
            return {
                "environment_prompt": f"A {environment.get('atmosphere', 'calm')} scene at {environment.get('location', 'indoor')}, {environment.get('lighting', 'natural light')}, {environment.get('time', 'daytime')}, cinematic lighting, high quality, 8k resolution",
                "items_prompt": ", ".join([item.get('name', '') for item in key_items]) + ", detailed, realistic, high quality"
            }
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7
            )
            
            result_text = response.choices[0].message.content.strip()
            result_text = self._parse_prompt_response(result_text)
            
            # 尝试解析为 JSON
            import json
            try:
                if result_text.startswith("```"):
                    lines = result_text.split("\n")
                    result_text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
                result = json.loads(result_text)
                return {
                    "environment_prompt": result.get("environment_prompt", ""),
                    "items_prompt": result.get("items_prompt", "")
                }
            except json.JSONDecodeError:
                # 如果不是 JSON，把整个响应作为环境提示词
                return {
                    "environment_prompt": result_text,
                    "items_prompt": ""
                }
                
        except Exception as e:
            logging.info(f"Error generating environment prompt: {e}")
            return {
                "environment_prompt": f"A {environment.get('atmosphere', 'calm')} scene",
                "items_prompt": ""
            }

    async def generate_item_prompt(
        self,
        item: Dict[str, str],
        environment: Dict[str, Any],
        scene_content: str,
        model_type: str = "flux",
        generator_prompt: Optional[str] = None
    ) -> str:
        """为单个关键物品生成提示词"""
        
        default_system_prompt = f"""你是一位专业的AI绘图提示词专家，擅长生成物品的提示词。

你需要根据物品信息和场景环境，生成适用于 {model_type} 模型的物品提示词。

要求：
1. 使用英文书写提示词
2. 详细描述物品的外观特征（形状、颜色、材质、纹理等）
3. 考虑物品在场景中的状态和光照效果
4. 适配 {model_type} 模型的提示词风格
5. 提示词应该可以独立用于生成物品图像

直接输出英文提示词，不需要其他解释。"""

        system_prompt = generator_prompt if generator_prompt else default_system_prompt

        env_context = ""
        if environment:
            env_context = f"""
场景环境：
- 地点：{environment.get('location', '未知')}
- 光线：{environment.get('lighting', '自然光')}
- 氛围：{environment.get('atmosphere', '平静')}"""

        user_prompt = f"""请为以下物品生成提示词：

物品名称：{item.get('name', '')}
物品描述：{item.get('description', '')}
物品作用：{item.get('significance', '')}
{env_context}
场景内容：{scene_content[:200] if scene_content else '无'}

请生成该物品的详细提示词。"""

        if not self.client:
            return f"A detailed {item.get('name', 'object')}, {item.get('description', '')}, high quality, detailed texture, realistic, 8k resolution"
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7
            )
            
            result_text = response.choices[0].message.content.strip()
            return self._parse_prompt_response(result_text)
            
        except Exception as e:
            logging.info(f"Error generating item prompt: {e}")
            return f"A detailed {item.get('name', 'object')}, high quality, realistic"

    async def expand_environment(
        self,
        environment: Dict[str, Any],
        key_items: List[Dict[str, str]],
        script_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """扩写环境描述和关键物品描述，保持与剧本逻辑一致"""
        
        system_prompt = """你是一位专业的场景设计师，擅长丰富和扩写环境描述。

你需要根据当前的环境信息和剧本上下文，扩写出更加详细、生动的环境描述和物品描述。

【重要】扩写原则：
1. **必须保留原有信息**：原有的环境描述和物品描述必须完整保留
2. **保持剧本一致性**：扩写内容必须与整体剧情逻辑一致
3. **增加视觉细节**：补充更多视觉细节，使画面更加丰富

扩写要求：
1. 环境描述要有画面感，包含色彩、材质、纹理等细节
2. 物品描述要具体，包含外观、状态、材质等
3. 描述要适合用于生成图像提示词

请以 JSON 格式输出：
{
    "environment": {
        "location": "原有地点",
        "time": "原有时间",
        "weather": "原有天气",
        "lighting": "扩写后的光线描述",
        "atmosphere": "扩写后的氛围描述",
        "description": "扩写后的详细环境描述（100-200字）"
    },
    "key_items": [
        {
            "name": "物品名",
            "description": "扩写后的物品描述（30-50字）",
            "significance": "物品的作用"
        }
    ]
}

只输出 JSON，不需要其他解释。"""

        # 构建剧本上下文
        context_text = f"""【剧本信息】
标题：{script_context.get('title', '未命名')}
类型：{script_context.get('genre', '未知')}
概要：{script_context.get('synopsis', '')}

【场景信息】
场景标题：{script_context.get('scene_title', '未命名')}
场景内容：{script_context.get('scene_content', '')}
"""
        if script_context.get('chapter_info'):
            context_text += f"\n【当前章节】\n{script_context['chapter_info']}\n"
        
        if script_context.get('episode_info'):
            context_text += f"\n【当前情节】\n{script_context['episode_info']}\n"

        env_text = f"""【当前环境信息】
地点：{environment.get('location', '未知')}
时间：{environment.get('time', '未知')}
天气：{environment.get('weather', '未知')}
光线：{environment.get('lighting', '未知')}
氛围：{environment.get('atmosphere', '未知')}
描述：{environment.get('description', '无')}"""

        items_text = "【关键物品】\n"
        for item in key_items:
            items_text += f"- {item.get('name', '')}: {item.get('description', '')} (作用：{item.get('significance', '')})\n"

        user_prompt = f"""{context_text}

{env_text}

{items_text}

请在保持剧本逻辑一致的前提下，扩写上述环境信息和物品描述，使其更加详细、生动、有画面感。"""

        if not self.client:
            return self._get_mock_expanded_environment(environment, key_items)
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7
            )
            
            result_text = response.choices[0].message.content.strip()
            
            # 清理可能的 markdown 代码块
            if result_text.startswith("```"):
                lines = result_text.split("\n")
                result_text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
            
            import json
            result = json.loads(result_text)
            return result
            
        except Exception as e:
            logging.info(f"Error expanding environment: {e}")
            return self._get_mock_expanded_environment(environment, key_items)
    
    def _get_mock_expanded_environment(
        self, 
        environment: Dict[str, Any], 
        key_items: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """返回模拟扩写环境信息"""
        expanded_env = {
            "location": environment.get('location', '室内'),
            "time": environment.get('time', '白天'),
            "weather": environment.get('weather', '晴天'),
            "lighting": f"{environment.get('lighting', '自然光')}，光线柔和地洒落，在地面形成斑驳的光影",
            "atmosphere": f"{environment.get('atmosphere', '平静')}，空气中弥漫着淡淡的气息",
            "description": f"{environment.get('description', '')} 这是一个充满细节的场景。墙壁上可以看到岁月留下的痕迹，角落里的装饰品静静地诉说着主人的品味。空气中似乎还残留着某种情绪的余韵，整个空间呈现出独特的质感。"
        }
        
        expanded_items = []
        for item in key_items:
            expanded_items.append({
                "name": item.get('name', ''),
                "description": f"{item.get('description', '')} 它的表面呈现出独特的质感，在光线下显得格外引人注目。每一处细节都透露着精心的设计。",
                "significance": item.get('significance', '')
            })
        
        return {
            "environment": expanded_env,
            "key_items": expanded_items
        }

    async def translate_prompt(self, prompt: str, target_lang: str = "zh") -> str:
        """将提示词翻译为目标语言"""
        
        system_prompt = """你是一位专业的翻译专家，擅长将AI绘图/视频提示词翻译成中文。

要求：
1. 保持专业术语的准确性
2. 翻译要流畅自然
3. 保留关键的技术词汇（如有必要可在括号中保留英文原文）
4. 直接输出翻译结果，不需要其他解释"""

        user_prompt = f"请将以下AI提示词翻译成中文：\n\n{prompt}"
        
        if not self.client:
            return self._get_mock_translation(prompt)
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logging.info(f"Error translating prompt: {e}")
            return self._get_mock_translation(prompt)
    
    def _get_mock_translation(self, prompt: str) -> str:
        """返回模拟翻译"""
        # 简单的关键词翻译映射
        translations = {
            'cinematic': '电影感的',
            'dramatic lighting': '戏剧性光影',
            'high quality': '高质量',
            '8k resolution': '8K分辨率',
            'photorealistic': '照片级真实感',
            'hyper-detailed': '超精细',
            'atmosphere': '氛围',
            'composition': '构图',
            'portrait': '肖像',
            'landscape': '风景',
            'camera movement': '镜头运动',
            'transition': '过渡',
            'smooth': '流畅的',
            'dynamic': '动态的',
            'motion': '运动',
            'professional': '专业的',
            'scene': '场景',
            'shot': '镜头',
            'lighting': '光影',
            'color': '色彩',
            'mood': '情绪',
            'tense': '紧张的',
            'mysterious': '神秘的',
            'warm': '温暖的',
            'cold': '冷色调的',
        }
        
        result = prompt
        for en, zh in translations.items():
            result = result.replace(en, zh)
        
        return f"[模拟翻译] {result}"

    # ==================== 分步生成方法 ====================
    
    async def generate_outline(
        self,
        description: str,
        genre: Optional[str] = None,
        style: Optional[str] = None,
        chapters: int = 5,
        db: Optional[AsyncSession] = None
    ) -> Dict[str, Any]:
        """
        第一步：生成剧本大纲
        包含剧本基本信息、角色列表和章节概要（不包含具体情节和分镜）
        """
        
        # 准备变量
        genre_part = f"类型偏好：{genre}\n" if genre else ""
        style_part = f"风格偏好：{style}\n" if style else ""

        if db:
            generator = await prompt_service.get_or_create_generator(
                db,
                name="生成大纲",
                model_type="llm",
                prompt_type="outline",
                target_type="script_generator",
                default_system_prompt=OUTLINE_INSTRUCTION,
                default_user_template=OUTLINE_USER_TEMPLATE,
                default_output_format=OUTLINE_FORMAT
            )
            system_prompt = generator.system_prompt
            if generator.output_format:
                system_prompt += "\n\n" + generator.output_format
            elif not generator.system_prompt.strip().endswith("}"):
                 system_prompt += "\n\n" + OUTLINE_FORMAT
            
            try:
                user_prompt = generator.user_prompt_template.format(
                    description=description,
                    genre_part=genre_part,
                    style_part=style_part,
                    chapters=chapters
                )
            except Exception as e:
                logging.error(f"Error formatting outline user prompt: {e}")
                user_prompt = OUTLINE_USER_TEMPLATE.format(
                    description=description,
                    genre_part=genre_part,
                    style_part=style_part,
                    chapters=chapters
                )
        else:
            system_prompt = OUTLINE_INSTRUCTION + "\n\n" + OUTLINE_FORMAT
            user_prompt = OUTLINE_USER_TEMPLATE.format(
                description=description,
                genre_part=genre_part,
                style_part=style_part,
                chapters=chapters
            )

        if not self.client:
            # return self._get_mock_outline(description, chapters)
            raise ValueError("LLM client not initialized. Please check your API key configuration.")
        
        try:
            logging.info(f"[GENERATE_OUTLINE] Sending request to LLM API... Provider: {self.provider}, Model: {self.model}")
            
            # 构建请求参数
            request_params = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "temperature": 0.8,
                "max_tokens": 1024*32,
                "response_format": {"type": "json_object"}
            }
            
            response = await self.client.chat.completions.create(**request_params)
            logging.info(f"[GENERATE_OUTLINE] Received response from LLM API")
            
            content = self._get_content_from_response(response)
            logging.info(f"[GENERATE_OUTLINE] Response length: {len(content)} chars")
            
            result = json.loads(content)
            return result
        except json.JSONDecodeError as e:
            logging.error(f"[GENERATE_OUTLINE] JSON parse error: {e}")
            logging.error(f"[GENERATE_OUTLINE] Raw content (first 500 chars): {content[:500] if 'content' in locals() else 'N/A'}")
            # return self._get_mock_outline(description, chapters)
            raise e
        except Exception as e:
            logging.error(f"[GENERATE_OUTLINE] Error: {e}", exc_info=True)
            # return self._get_mock_outline(description, chapters)
            raise e
    
    def _get_mock_outline(self, description: str, chapters: int) -> Dict:
        """返回模拟大纲数据"""
        mock_chapters = []
        for c in range(chapters):
            mock_chapters.append({
                "chapter_number": c + 1,
                "title": f"第{c + 1}章",
                "summary": f"这是第 {c + 1} 章的概要内容，描述本章的主要事件。"
            })
        
        return {
            "title": f"基于「{description}」的剧本",
            "genre": "剧情",
            "synopsis": f"这是一个关于「{description}」的精彩故事...",
            "characters": [
                {
                    "name": "林晓",
                    "description": "故事的主人公，一个充满正义感的年轻人",
                    "age": "25",
                    "gender": "male",
                    "occupation": "侦探",
                    "appearance": "身材修长，眼神锐利，短发干练，穿着简约的黑色风衣",
                    "personality": "聪明睿智，冷静沉着，内心正义，对朋友忠诚，有时略显固执",
                    "role_type": "protagonist"
                },
                {
                    "name": "陈默",
                    "description": "协助主角的重要角色，主角的好友兼搭档",
                    "age": "27",
                    "gender": "male",
                    "occupation": "技术专家",
                    "appearance": "中等身材，戴眼镜，留着短发，穿着休闲的衬衫和牛仔裤",
                    "personality": "温和友善，思维缜密，技术能力强，善于分析问题，有时过于谨慎",
                    "role_type": "supporting"
                }
            ],
            "chapters": mock_chapters
        }
    
    async def generate_chapter_episodes(
        self,
        chapter_title: str,
        chapter_summary: str,
        script_context: Dict[str, Any],
        episodes_count: int = 2,
        previous_story: Optional[str] = None,  # 新增：之前的剧情概要
        db: Optional[AsyncSession] = None
    ) -> List[Dict[str, Any]]:
        """
        第二步：为指定章节生成情节列表
        
        Args:
            previous_story: 之前章节的剧情概要，用于保持连贯性
        """
        
        # 构建剧本上下文
        context_text = f"""【剧本信息】
标题：{script_context.get('title', '未命名')}
类型：{script_context.get('genre', '未知')}
概要：{script_context.get('synopsis', '')}

【角色列表】
"""
        for char in script_context.get('characters', []):
            context_text += f"- {char.get('name', '')}: {char.get('description', '')}\n"
        
        # 添加之前的剧情概要
        if previous_story:
            context_text += f"\n【之前的剧情发展】\n{previous_story}\n"

        if db:
            generator = await prompt_service.get_or_create_generator(
                db,
                name="生成情节",
                model_type="llm",
                prompt_type="episode",
                target_type="script_generator",
                default_system_prompt=EPISODE_INSTRUCTION,
                default_user_template=EPISODE_USER_TEMPLATE,
                default_output_format=EPISODE_FORMAT
            )
            system_prompt = generator.system_prompt
            if generator.output_format:
                system_prompt += "\n\n" + generator.output_format
            elif not generator.system_prompt.strip().endswith("}"):
                 system_prompt += "\n\n" + EPISODE_FORMAT
            
            try:
                user_prompt = generator.user_prompt_template.format(
                    context_text=context_text,
                    chapter_title=chapter_title,
                    chapter_summary=chapter_summary,
                    episodes_count=episodes_count
                )
            except Exception as e:
                logging.error(f"Error formatting episode user prompt: {e}")
                user_prompt = EPISODE_USER_TEMPLATE.format(
                    context_text=context_text,
                    chapter_title=chapter_title,
                    chapter_summary=chapter_summary,
                    episodes_count=episodes_count
                )
        else:
            system_prompt = EPISODE_INSTRUCTION + "\n\n" + EPISODE_FORMAT
            user_prompt = EPISODE_USER_TEMPLATE.format(
                context_text=context_text,
                chapter_title=chapter_title,
                chapter_summary=chapter_summary,
                episodes_count=episodes_count
            )
        
        # 日志输出
        if previous_story:
            logging.info(f"[GENERATE_EPISODES] 传入剧情概要 ({len(previous_story)} 字符)")
        else:
            logging.info(f"[GENERATE_EPISODES] 无之前剧情概要（第一个章节）")
        
        if not self.client:
            # return self._get_mock_episodes(episodes_count)
            raise ValueError("LLM client not initialized. Please check your API key configuration.")
        
        try:
            logging.info(f"[GENERATE_EPISODES] Sending request to LLM API... Provider: {self.provider}, Model: {self.model}")
            
            # 构建请求参数
            request_params = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "temperature": 0.8,
                "max_tokens": 1024*32,
                "response_format": {"type": "json_object"}
            }
            
            response = await self.client.chat.completions.create(**request_params)
            logging.info(f"[GENERATE_EPISODES] Received response from LLM API")
            
            content = self._get_content_from_response(response)
            logging.info(f"[GENERATE_EPISODES] Response length: {len(content)} chars")
            
            # 预处理 JSON 字符串
            content = self._preprocess_json_string(content)
            
            try:
                result = json.loads(content)
            except json.JSONDecodeError as fix_error:
                logging.warning(f"[GENERATE_EPISODES] JSON parse error: {fix_error}. Attempting to fix with LLM...")
                try:
                    fixed_content = await self._fix_json_with_llm(content, str(fix_error))
                    result = json.loads(fixed_content)
                    logging.info(f"[GENERATE_EPISODES] Successfully fixed JSON with LLM")
                except Exception as e:
                    logging.error(f"[GENERATE_EPISODES] Failed to fix JSON with LLM: {e}")
                    raise fix_error

            return result.get("episodes", [])
        except json.JSONDecodeError as e:
            logging.error(f"[GENERATE_EPISODES] JSON parse error: {e}")
            logging.error(f"[GENERATE_EPISODES] Raw content (first 500 chars): {content[:500] if 'content' in locals() else 'N/A'}")
            # return self._get_mock_episodes(episodes_count)
            raise e
        except Exception as e:
            logging.error(f"[GENERATE_EPISODES] Error: {e}", exc_info=True)
            # return self._get_mock_episodes(episodes_count)
            raise e
    
    def _get_mock_episodes(self, count: int) -> List[Dict]:
        """返回模拟情节数据"""
        episodes = []
        moods = ["紧张", "温馨", "神秘", "欢快"]
        for i in range(count):
            episodes.append({
                "episode_number": i + 1,
                "title": f"情节 {i + 1}",
                "description": f"这是第 {i + 1} 个情节的描述内容。",
                "mood": moods[i % len(moods)]
            })
        return episodes
    
    async def generate_episode_scenes(
        self,
        episode_title: str,
        episode_description: str,
        episode_mood: str,
        script_context: Dict[str, Any],
        scenes_count: int = 2,
        previous_story: Optional[str] = None,  # 新增：之前的剧情概要
        previous_scenes_in_episode: Optional[List[Dict]] = None,  # 新增：本情节中已生成的分镜
        inner_monologue: Optional[str] = None,  # 新增：主角第一人称的内心独白
        dialogues: Optional[List[Dict[str, str]]] = None,  # 新增：台词列表
        db: Optional[AsyncSession] = None
    ) -> List[Dict[str, Any]]:
        """
        第三步：为指定情节生成分镜列表
        
        Args:
            previous_story: 之前的剧情概要（包括之前章节和情节的内容）
            previous_scenes_in_episode: 本情节中已生成的分镜列表
            inner_monologue: 主角第一人称的内心独白
            dialogues: 台词列表
        """
        
        # 构建剧本上下文
        context_text = f"""【剧本信息】
标题：{script_context.get('title', '未命名')}
类型：{script_context.get('genre', '未知')}
概要：{script_context.get('synopsis', '')}

【角色列表】
"""
        for char in script_context.get('characters', []):
            context_text += f"- {char.get('name', '')}: {char.get('description', '')}\n"
        
        if script_context.get('chapter_info'):
            context_text += f"\n【当前章节】\n{script_context['chapter_info']}\n"
        
        # 添加之前的剧情概要
        if previous_story:
            context_text += f"\n【之前的剧情发展】\n{previous_story}\n"
        
        # 添加本情节中已生成的分镜
        if previous_scenes_in_episode:
            context_text += "\n【本情节中已生成的分镜】\n"
            for scene in previous_scenes_in_episode:
                context_text += f"分镜 {scene.get('scene_number', '?')}: {scene.get('title', '')}\n"
                context_text += f"  内容: {scene.get('content', '')[:200]}...\n" if len(scene.get('content', '')) > 200 else f"  内容: {scene.get('content', '')}\n"

        # 构建对话文本
        dialogues_text = ""
        if dialogues and len(dialogues) > 0:
            for dialogue in dialogues:
                if isinstance(dialogue, dict):
                    character = dialogue.get("character", "")
                    line = dialogue.get("line", "")
                    if character and line:
                        dialogues_text += f"\n{character}：{line}"
                elif isinstance(dialogue, str):
                    dialogues_text += f"\n{dialogue}"
        else:
            dialogues_text = "（无）"

        if db:
            generator = await prompt_service.get_or_create_generator(
                db,
                name="生成分镜",
                model_type="llm",
                prompt_type="scene",
                target_type="script_generator",
                default_system_prompt=SCENE_INSTRUCTION,
                default_user_template=SCENE_USER_TEMPLATE,
                default_output_format=SCENE_FORMAT
            )
            system_prompt = generator.system_prompt
            if generator.output_format:
                system_prompt += "\n\n" + generator.output_format
            elif not generator.system_prompt.strip().endswith("}"):
                 system_prompt += "\n\n" + SCENE_FORMAT
            
            try:
                user_prompt = generator.user_prompt_template.format(
                    context_text=context_text,
                    episode_title=episode_title,
                    episode_mood=episode_mood,
                    episode_description=episode_description,
                    inner_monologue=inner_monologue if inner_monologue else "（无）",
                    dialogues_text=dialogues_text,
                    scenes_count=scenes_count
                )
            except Exception as e:
                logging.error(f"Error formatting scene user prompt: {e}")
                user_prompt = SCENE_USER_TEMPLATE.format(
                    context_text=context_text,
                    episode_title=episode_title,
                    episode_mood=episode_mood,
                    episode_description=episode_description,
                    inner_monologue=inner_monologue if inner_monologue else "（无）",
                    dialogues_text=dialogues_text,
                    scenes_count=scenes_count
                )
        else:
            system_prompt = SCENE_INSTRUCTION + "\n\n" + SCENE_FORMAT
            user_prompt = SCENE_USER_TEMPLATE.format(
                context_text=context_text,
                episode_title=episode_title,
                episode_mood=episode_mood,
                episode_description=episode_description,
                inner_monologue=inner_monologue if inner_monologue else "（无）",
                dialogues_text=dialogues_text,
                scenes_count=scenes_count
            )
        
        # 日志输出
        if previous_story:
            logging.info(f"[GENERATE_SCENES] 传入剧情概要 ({len(previous_story)} 字符)")
        else:
            logging.info(f"[GENERATE_SCENES] 无之前剧情概要（第一个情节）")
        if previous_scenes_in_episode:
            logging.info(f"[GENERATE_SCENES] 本情节已有 {len(previous_scenes_in_episode)} 个分镜作为参考")
        
        if not self.client:
            # return self._get_mock_scenes(scenes_count)
            raise ValueError("LLM client not initialized. Please check your API key configuration.")
        
        try:
            logging.info(f"[GENERATE_SCENES] Sending request to LLM API... Provider: {self.provider}, Model: {self.model}")
            
            # 构建请求参数
            request_params = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "temperature": 0.8,
                "max_tokens": 1024*32,
                "response_format": {"type": "json_object"}
            }
            
            response = await self.client.chat.completions.create(**request_params)
            logging.info(f"[GENERATE_SCENES] Received response from LLM API")
            
            content = self._get_content_from_response(response)
            logging.info(f"[GENERATE_SCENES] Response length: {len(content)} chars")
            
            # 预处理 JSON 字符串
            content = self._preprocess_json_string(content)
            
            try:
                result = json.loads(content)
            except json.JSONDecodeError as fix_error:
                logging.warning(f"[GENERATE_SCENES] JSON parse error: {fix_error}. Attempting to fix with LLM...")
                try:
                    fixed_content = await self._fix_json_with_llm(content, str(fix_error))
                    result = json.loads(fixed_content)
                    logging.info(f"[GENERATE_SCENES] Successfully fixed JSON with LLM")
                except Exception as e:
                    logging.error(f"[GENERATE_SCENES] Failed to fix JSON with LLM: {e}")
                    raise fix_error

            if isinstance(result, list):
                return result
            if isinstance(result, dict):
                return result.get("scenes", [])
            return []
        except json.JSONDecodeError as e:
            logging.error(f"[GENERATE_SCENES] JSON parse error: {e}")
            logging.error(f"[GENERATE_SCENES] Raw content (first 500 chars): {content[:500] if 'content' in locals() else 'N/A'}")
            # return self._get_mock_scenes(scenes_count)
            raise e
        except Exception as e:
            logging.error(f"[GENERATE_SCENES] Error: {e}", exc_info=True)
            # return self._get_mock_scenes(scenes_count)
            raise e
    
    # ==================== 小说解析方法 ====================
    
    async def parse_novel(
        self,
        content: str,
        genre: Optional[str] = None,
        style: Optional[str] = None,
        db: Optional[AsyncSession] = None
    ) -> Dict[str, Any]:
        """
        解析小说内容，提取角色、章节、情节和分镜
        
        Args:
            content: 小说内容
            genre: 类型偏好
            style: 风格偏好
        
        Returns:
            包含 title, synopsis, genre, characters, chapters 的字典
        """
        
        if db:
            generator = await prompt_service.get_or_create_generator(
                db,
                name="小说解析生成器 (Novel Parse)",
                model_type="gpt-4o",
                prompt_type="text2text",
                target_type="novel_parse",
                default_system_prompt=NOVEL_PARSE_INSTRUCTION,
                default_user_template="{content}",
                default_output_format=NOVEL_PARSE_FORMAT
            )
            system_prompt = generator.system_prompt
            if generator.output_format:
                system_prompt += "\n\n" + generator.output_format
            elif not generator.system_prompt.strip().endswith("}"):
                 system_prompt += "\n\n" + NOVEL_PARSE_FORMAT
        else:
            system_prompt = NOVEL_PARSE_INSTRUCTION + "\n\n" + NOVEL_PARSE_FORMAT

        genre_hint = f"\n类型偏好：{genre}" if genre else ""
        style_hint = f"\n风格偏好：{style}" if style else ""
        
        # 限制内容长度，避免超出 token 限制
        max_content_length = 15000
        if len(content) > max_content_length:
            content = content[:max_content_length] + "\n\n[内容过长，已截断...]"
        
        user_prompt = f"""请分析以下小说内容，将其改编为短剧剧本：
{genre_hint}{style_hint}

【小说内容】
{content}

请按照指定的 JSON 格式输出改编结果。"""

        logging.info(f"[PARSE_NOVEL] Starting parse, content length: {len(content)} chars")
        
        if not self.client:
            # return self._get_mock_novel_parse()
            raise ValueError("LLM client not initialized. Please check your API key configuration.")
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7,
                max_tokens=1024*32,
                response_format={"type": "json_object"}
            )
            
            content = self._get_content_from_response(response)
            logging.info(f"[PARSE_NOVEL] Response length: {len(content)} chars")
            
            # 预处理 JSON 字符串
            content = self._preprocess_json_string(content)
            
            try:
                result = json.loads(content)
            except json.JSONDecodeError as fix_error:
                logging.warning(f"[PARSE_NOVEL] JSON parse error: {fix_error}. Attempting to fix with LLM...")
                try:
                    fixed_content = await self._fix_json_with_llm(content, str(fix_error))
                    result = json.loads(fixed_content)
                    logging.info(f"[PARSE_NOVEL] Successfully fixed JSON with LLM")
                except Exception as e:
                    logging.error(f"[PARSE_NOVEL] Failed to fix JSON with LLM: {e}")
                    raise fix_error

            return result
        except Exception as e:
            logging.error(f"[PARSE_NOVEL] Error: {e}", exc_info=True)
            # return self._get_mock_novel_parse()
            raise e
    
    def _get_mock_novel_parse(self) -> Dict[str, Any]:
        """返回模拟的小说解析结果"""
        return {
            "title": "模拟解析结果",
            "synopsis": "这是一个模拟的小说解析结果，用于测试。",
            "genre": "科幻",
            "characters": [
                {
                    "name": "林晓",
                    "description": "故事的主要人物，一个普通的上班族",
                    "age": "28",
                    "gender": "male",
                    "occupation": "程序员",
                    "appearance": "中等身材，戴着黑框眼镜，穿着休闲衬衫和牛仔裤，神情略显疲惫",
                    "personality": "内向但执着，善于思考，面对困难不轻易放弃，有时过于追求完美",
                    "role_type": "protagonist"
                }
            ],
            "chapters": [
                {
                    "chapter_number": 1,
                    "title": "开篇",
                    "summary": "故事的开始",
                    "episodes": [
                        {
                            "episode_number": 1,
                            "title": "序幕",
                            "description": "场1-1 日/外 街道\n\n我是林晓，是一个普通的上班族。今天的天气异常沉闷，仿佛预示着什么。\n\n【林晓】：\"这鬼天气，真让人不舒服。\"\n\n突然，一道闪电划破长空。",
                            "inner_monologue": "我是林晓，是一个普通的上班族。今天的天气异常沉闷，仿佛预示着什么。",
                            "dialogues": [
                                {"character": "林晓", "line": "这鬼天气，真让人不舒服。"}
                            ],
                            "mood": "神秘"
                        }
                    ]
                }
            ]
        }
    
    async def continue_parse_novel(
        self,
        content: str,
        script_context: Dict[str, Any],
        start_chapter_number: int = 1,
        db: Optional[AsyncSession] = None
    ) -> Dict[str, Any]:
        """
        继续解析小说内容，在现有剧本基础上添加新章节
        
        Args:
            content: 小说后续内容
            script_context: 现有剧本上下文（标题、类型、已有角色、已有章节概要等）
            start_chapter_number: 起始章节号
        
        Returns:
            包含 new_characters 和 chapters 的字典
        """
        
        if db:
            generator = await prompt_service.get_or_create_generator(
                db,
                name="小说续写解析生成器 (Novel Continue)",
                model_type="gpt-4o",
                prompt_type="text2text",
                target_type="novel_continue",
                default_system_prompt=NOVEL_CONTINUE_INSTRUCTION,
                default_user_template="{content}",
                default_output_format=NOVEL_CONTINUE_FORMAT
            )
            system_prompt = generator.system_prompt
            if generator.output_format:
                system_prompt += "\n\n" + generator.output_format
            elif not generator.system_prompt.strip().endswith("}"):
                 system_prompt += "\n\n" + NOVEL_CONTINUE_FORMAT
        else:
            system_prompt = NOVEL_CONTINUE_INSTRUCTION + "\n\n" + NOVEL_CONTINUE_FORMAT

        # 构建现有剧本上下文
        context_text = f"""【现有剧本信息】
标题：{script_context.get('title', '未命名')}
类型：{script_context.get('genre', '未知')}
概要：{script_context.get('synopsis', '')}

【已有角色】
"""
        for char in script_context.get('characters', []):
            context_text += f"- {char.get('name', '')}: {char.get('description', '')}\n"
        
        context_text += "\n【已有章节概要】\n"
        for ch in script_context.get('chapters', []):
            context_text += f"第 {ch.get('chapter_number', '?')} 章：{ch.get('title', '')} - {ch.get('summary', '')[:100]}\n"
        
        # 限制内容长度
        max_content_length = 12000
        if len(content) > max_content_length:
            content = content[:max_content_length] + "\n\n[内容过长，已截断...]"
        
        user_prompt = f"""{context_text}

【新的小说内容】（请从第 {start_chapter_number} 章开始编号）
{content}

请解析以上新内容，提取新角色和新章节信息，并将其改编为短剧剧本。注意保持与已有剧情的连贯性。"""

        logging.info(f"[CONTINUE_PARSE] Starting, content length: {len(content)} chars, start_chapter: {start_chapter_number}")
        
        if not self.client:
            # return self._get_mock_continue_parse(start_chapter_number)
            raise ValueError("LLM client not initialized. Please check your API key configuration.")
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7,
                max_tokens=1024*32,
                response_format={"type": "json_object"}
            )
            
            result_content = self._get_content_from_response(response)
            logging.info(f"[CONTINUE_PARSE] Response length: {len(result_content)} chars")
            
            # 预处理 JSON 字符串
            result_content = self._preprocess_json_string(result_content)
            
            try:
                result = json.loads(result_content)
            except json.JSONDecodeError as fix_error:
                logging.warning(f"[CONTINUE_PARSE] JSON parse error: {fix_error}. Attempting to fix with LLM...")
                try:
                    fixed_content = await self._fix_json_with_llm(result_content, str(fix_error))
                    result = json.loads(fixed_content)
                    logging.info(f"[CONTINUE_PARSE] Successfully fixed JSON with LLM")
                except Exception as e:
                    logging.error(f"[CONTINUE_PARSE] Failed to fix JSON with LLM: {e}")
                    raise fix_error

            return result
        except Exception as e:
            logging.error(f"[CONTINUE_PARSE] Error: {e}", exc_info=True)
            # return self._get_mock_continue_parse(start_chapter_number)
            raise e
    
    def _get_mock_continue_parse(self, start_chapter: int) -> Dict[str, Any]:
        """返回模拟的继续解析结果"""
        return {
            "new_characters": [],
            "chapters": [
                {
                    "chapter_number": start_chapter,
                    "title": f"第 {start_chapter} 章",
                    "summary": "模拟章节概要",
                    "episodes": [
                        {
                            "episode_number": 1,
                            "title": "情节 1",
                            "description": "场1-1 日/内 房间\n\n我是主角，正在思考下一步的计划。\n\n【主角】：\"必须得行动了。\"",
                            "inner_monologue": "我是主角，正在思考下一步的计划。",
                            "dialogues": [
                                {"character": "主角", "line": "必须得行动了。"}
                            ],
                            "mood": "neutral"
                        }
                    ]
                }
            ]
        }
    
    def _get_mock_scenes(self, count: int) -> List[Dict]:
        """返回模拟分镜数据"""
        scenes = []
        moods = ["紧张", "温馨", "神秘", "欢快"]
        for i in range(count):
            content = f"""这是第 {i + 1} 个分镜的场景描述。

画面展现了故事的关键时刻。主角站在窗前，望着远方。

【主角】："我一定会找到答案的。"

配角走进房间，轻声说道。

【配角】："我会一直支持你的。"

主角转身，微微一笑。"""
            
            scenes.append({
                "scene_number": i + 1,
                "title": f"分镜 {i + 1}",
                "content": content,
                "dialogues": [
                    {"character": "主角", "line": "我一定会找到答案的。"},
                    {"character": "配角", "line": "我会一直支持你的。"}
                ],
                "mood": moods[i % len(moods)],
                "duration": 30
            })
        return scenes

    async def extract_dialogues(self, content: str) -> List[Dict[str, Any]]:
        """从场景内容中提取台词（扩展版）
        
        返回格式：[{
            "type": "narration" | "inner_monologue" | "dialogue",
            "character": "角色名",
            "line": "内容",
            "timestamp": 时间戳（秒）
        }]
        """
        
        system_prompt = """你是一位专业的剧本分析师。你需要从场景描述中提取并分类所有内容，包括：
1. **旁白**（narration）：场景描述、环境描写、动作描写等非对话内容
2. **内心独白**（inner_monologue）：主角的第一人称内心活动，通常以"我"开头
3. **角色台词**（dialogue）：角色之间的对话

要求：
1. 准确识别三种类型，按照在原文中的出现顺序排列
2. 旁白的 character 字段设为 "旁白"
3. 内心独白的 character 字段设为 "主角"或实际主角名
4. 角色台词需要正确识别角色名称
5. 为每项内容分配按顺序的时间戳（从0开始，每项递增0.1秒）

输出 JSON 数组格式：
[
    {"type": "narration", "character": "旁白", "line": "场景描述内容", "timestamp": 0.0},
    {"type": "inner_monologue", "character": "主角", "line": "我的内心想法", "timestamp": 0.1},
    {"type": "dialogue", "character": "角色名", "line": "台词内容", "timestamp": 0.2}
]

只输出 JSON 数组，不需要其他解释。"""

        user_prompt = f"""请从以下场景内容中提取并分类所有内容（旁白、内心独白、角色台词）：

{content}"""

        if not self.client:
            return self._extract_dialogues_by_regex(content)
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3
            )
            
            result_text = response.choices[0].message.content.strip()
            
            # 尝试解析 JSON
            import json
            
            # 清理可能的 markdown 代码块
            if result_text.startswith("```"):
                lines = result_text.split("\n")
                result_text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
            
            dialogues = json.loads(result_text)
            if isinstance(dialogues, list):
                # 确保每项都有必需的字段
                for i, item in enumerate(dialogues):
                    if "type" not in item:
                        item["type"] = "dialogue"
                    if "timestamp" not in item:
                        item["timestamp"] = i * 0.1
                    if "character" not in item:
                        item["character"] = ""
                return dialogues
            return []
            
        except Exception as e:
            logging.info(f"Error extracting dialogues with LLM: {e}")
            # 降级为正则提取
            return self._extract_dialogues_by_regex(content)
    
    def _extract_dialogues_by_regex(self, content: str) -> List[Dict[str, Any]]:
        """使用正则表达式从内容中提取台词（降级方案，支持扩展格式）"""
        import re
        
        dialogues = []
        timestamp = 0.0
        
        # 按行处理内容
        lines = content.split('\n')
        current_narration = []  # 累积旁白内容
        
        # 角色台词格式：【角色名】："台词内容" 或 角色名："台词"
        pattern1 = r'^【([^】]+)】[：:]\s*["\u201c\u300c]([^"\u201d\u300d]+)["\u201d\u300d]'
        pattern2 = r'^([^：:\s]{1,10})[：:]\s*["\u201c\u300c]([^"\u201d\u300d]+)["\u201d\u300d]'
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # 尝试匹配角色台词
            match1 = re.match(pattern1, line)
            match2 = re.match(pattern2, line) if not match1 else None
            
            if match1 or match2:
                # 先保存累积的旁白
                if current_narration:
                    narration_text = ' '.join(current_narration)
                    dialogues.append({
                        "type": "narration",
                        "character": "旁白",
                        "line": narration_text,
                        "timestamp": timestamp
                    })
                    timestamp += 0.1
                    current_narration = []
                
                # 保存角色台词
                match = match1 if match1 else match2
                character = match.group(1)
                line_text = match.group(2)
                
                # 判断是否是内心独白（以"我"开头或包含内心关键词）
                is_inner = (
                    line_text.startswith("我") or 
                    "内心" in line_text or 
                    "独白" in line_text or
                    "心想" in line_text or
                    "暗自" in line_text
                )
                
                dialogues.append({
                    "type": "inner_monologue" if is_inner else "dialogue",
                    "character": character if not is_inner else "主角",
                    "line": line_text,
                    "timestamp": timestamp
                })
                timestamp += 0.1
            else:
                # 判断是否是内心独白（非对话格式但以"我"开头）
                if line.startswith("我"):
                    # 先保存累积的旁白
                    if current_narration:
                        narration_text = ' '.join(current_narration)
                        dialogues.append({
                            "type": "narration",
                            "character": "旁白",
                            "line": narration_text,
                            "timestamp": timestamp
                        })
                        timestamp += 0.1
                        current_narration = []
                    
                    # 保存内心独白
                    dialogues.append({
                        "type": "inner_monologue",
                        "character": "主角",
                        "line": line,
                        "timestamp": timestamp
                    })
                    timestamp += 0.1
                else:
                    # 累积旁白内容
                    current_narration.append(line)
        
        # 保存最后累积的旁白
        if current_narration:
            narration_text = ' '.join(current_narration)
            dialogues.append({
                "type": "narration",
                "character": "旁白",
                "line": narration_text,
                "timestamp": timestamp
            })
        
        return dialogues


# 单例实例
llm_service = LLMService()
