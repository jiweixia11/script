import os
import edge_tts
import logging
import uuid
import requests
import binascii
import json
from typing import List, Dict, Optional
from pathlib import Path
from xml.sax.saxutils import escape
from backend.config import settings
from backend.app.services.llm_service import llm_service

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AudioService:
    """音频生成服务 - 支持 Edge TTS 和 MiniMax"""
    
    # Edge TTS 推荐音色
    EDGE_TTS_VOICES = [
        {"id": "zh-CN-XiaoxiaoNeural", "name": "晓晓 (女声-温柔)", "gender": "Female", "style": "Warm"},
        {"id": "zh-CN-YunxiNeural", "name": "云希 (男声-阳光)", "gender": "Male", "style": "Cheerful"},
        {"id": "zh-CN-XiaoyiNeural", "name": "晓伊 (女声-知性)", "gender": "Female", "style": "Professional"},
        {"id": "zh-CN-YunjianNeural", "name": "云健 (男声-稳重)", "gender": "Male", "style": "Stable"},
        {"id": "zh-CN-YunyangNeural", "name": "云扬 (男声-新闻)", "gender": "Male", "style": "News"},
        {"id": "zh-CN-XiaomengNeural", "name": "晓梦 (女声-可爱)", "gender": "Female", "style": "Cute"},
        {"id": "zh-CN-YunzeNeural", "name": "云泽 (男声-年长)", "gender": "Male", "style": "Mature"},
    ]

    def __init__(self, output_dir: str = "static/audio"):
        # 确保输出目录存在
        # 使用绝对路径，确保 Docker 和本地环境路径一致
        from backend.app.utils.paths import get_static_dir
        static_dir = get_static_dir()
        # 如果传入的是相对路径，转换为绝对路径
        if output_dir.startswith("static/"):
            self.output_dir = static_dir / output_dir.replace("static/", "")
        else:
            self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 加载 MiniMax 音色
        self.minimax_voices = self._load_minimax_voices()
        
    def _load_minimax_voices(self) -> Dict[str, str]:
        """从 JSON 文件加载 MiniMax 音色"""
        try:
            # 从统一的 data 目录加载
            json_path = Path("data/minimax_voices.json")
            if json_path.exists():
                with open(json_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            return {}
        except Exception as e:
            logger.error(f"Failed to load minimax voices: {e}")
            return {}
        
    def get_recommended_voices(self) -> List[Dict[str, str]]:
        """获取推荐的音色列表"""
        voices = self.EDGE_TTS_VOICES.copy()
        
        # 添加 MiniMax 音色
        for vid, name in self.minimax_voices.items():
            gender = "Unknown"
            # 增强的性别判断逻辑
            male_keywords = ["male", "boy", "man", "男", "弟", "哥", "叔", "伯", "公", "爷", "少", "父", "汉", "郎", "竹马"]
            female_keywords = ["female", "girl", "woman", "lady", "miss", "女", "姐", "妹", "妈", "姨", "婆", "娘", "奶", "嫂", "姬", "妇", "婶", "闺蜜"]
            
            lower_vid = vid.lower()
            lower_name = name.lower()
            
            # 1. 先判断名称 (中文名称通常更准确)
            if any(k in name for k in female_keywords):
                gender = "Female"
            elif any(k in name for k in male_keywords):
                gender = "Male"
            
            # 2. 如果名称没判断出来，判断 ID
            if gender == "Unknown":
                # 预处理 ID：移除干扰词
                clean_vid = lower_vid.replace("mandarin", "").replace("woman", "") # remove woman to avoid man match? No, handle order.
                
                # Check Female first (to handle female containing male, woman containing man)
                if any(k in lower_vid for k in ["female", "girl", "woman", "lady", "miss", "sister", "mother", "aunt"]):
                    gender = "Female"
                elif any(k in clean_vid for k in ["male", "boy", "man", "brother", "father", "uncle"]):
                    gender = "Male"
                
            voices.append({
                "id": vid,
                "name": f"{name} (MiniMax)",
                "gender": gender,
                "style": "MiniMax"
            })
            
        return voices
    
    def get_voice_name(self, voice_id: str) -> str:
        """根据 ID 获取音色名称"""
        all_voices = self.get_recommended_voices()
        for v in all_voices:
            if v["id"] == voice_id:
                return v["name"]
        return voice_id

    async def select_voice_with_llm(
        self,
        name: Optional[str] = None,
        gender: Optional[str] = None,
        age: Optional[str] = None,
        role_type: Optional[str] = None,
        personality: Optional[str] = None,
        appearance: Optional[str] = None,
    ) -> Optional[str]:
        """使用大模型从可用音色列表中选择最适合的 voice_id"""
        try:
            if not getattr(llm_service, "client", None):
                return None

            voices = self.get_recommended_voices()
            if not voices:
                return None

            # 控制列表长度，避免提示词过长
            voices = voices[:80]
            options = [{"id": v["id"], "name": v["name"], "gender": v.get("gender", "Unknown")} for v in voices]

            character_info = (
                f"角色名称：{name or '未指定'}\n"
                f"性别：{gender or '未指定'}\n"
                f"年龄：{age or '未指定'}\n"
                f"角色类型：{role_type or '未指定'}\n"
                f"性格：{personality or '未指定'}\n"
                f"外貌：{appearance or '未指定'}"
            )

            system_prompt = (
                "你是配音导演，需要为给定角色从候选音色列表中选出最合适的一种。\n"
                "只从提供的列表中选择，返回 JSON：{\"voice_id\": \"<候选id>\"}，不要输出其他内容。"
            )
            user_prompt = (
                "【角色信息】\n" + character_info + "\n\n" +
                "【候选音色】（id/name/gender）\n" + json.dumps(options, ensure_ascii=False)
            )

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]

            resp = await llm_service.client.chat.completions.create(
                model=llm_service.model,
                messages=messages,
                temperature=0.2
            )
            content = resp.choices[0].message.content.strip()

            voice_id: Optional[str] = None
            try:
                data = json.loads(content)
                if isinstance(data, dict) and isinstance(data.get("voice_id"), str):
                    voice_id = data["voice_id"].strip()
            except Exception:
                # 兼容纯文本直接返回 id 的情况
                voice_id = content.strip().strip('"')

            if not voice_id:
                return None

            valid_ids = {v["id"] for v in voices}
            if voice_id not in valid_ids:
                return None

            return voice_id
        except Exception:
            return None

    def assign_voice(self, gender: str = None, age: str = None, role_type: str = None, personality: str = None) -> str:
        """根据角色属性分配最合适的音色"""
        gender = gender.lower() if gender else "unknown"
        age = str(age).lower() if age else "unknown"
        role_type = role_type.lower() if role_type else "unknown"
        personality = personality.lower() if personality else ""
        
        # 收集所有可用音色
        all_voices = self.get_recommended_voices()
        candidates = []
        target_gender = "Unknown"
        if any(k in gender for k in ["女", "female", "girl", "woman", "lady", "sister", "mother", "aunt"]):
            target_gender = "Female"
        elif any(k in gender for k in ["男", "male", "boy", "man", "brother", "father", "uncle"]):
            target_gender = "Male"
        candidates = [v for v in all_voices if v["gender"] == target_gender or v["gender"] == "Unknown"]
        if not candidates:
            candidates = all_voices
        scored_candidates = []
        for voice in candidates:
            score = 0
            v_name = voice["name"]
            if any(k in age for k in ["童", "child", "kid", "young", "小", "儿"]):
                if any(k in v_name for k in ["童", "boy", "girl", "child", "kid", "cute", "萌"]):
                    score += 5
            elif any(k in age for k in ["老", "old", "elder", "grand"]):
                if any(k in v_name for k in ["老", "elder", "grand", "mature", "年长"]):
                    score += 5
            elif any(k in age for k in ["青", "young", "teen", "student"]):
                if any(k in v_name for k in ["青", "young", "teen", "student", "学", "少"]):
                    score += 3
            if role_type == "protagonist" or "主" in role_type:
                if any(k in v_name for k in ["hero", "main", "正", "稳", "warm"]):
                    score += 2
            elif role_type == "antagonist" or "反" in role_type:
                if any(k in v_name for k in ["boss", "villain", "冷", "evil"]):
                    score += 3
            if any(k in personality for k in ["温柔", "gentle", "warm", "kind"]):
                if any(k in v_name for k in ["温", "gentle", "warm", "暖"]):
                    score += 3
            if any(k in personality for k in ["冷", "cool", "cold", "aloof"]):
                if any(k in v_name for k in ["冷", "cool", "cold", "御"]):
                    score += 3
            if any(k in personality for k in ["活泼", "lively", "active", "cute"]):
                if any(k in v_name for k in ["活", "lively", "active", "cute", "萌", "甜"]):
                    score += 3
            if any(k in personality for k in ["稳重", "stable", "calm"]):
                if any(k in v_name for k in ["稳", "stable", "calm"]):
                    score += 3
            if voice["style"] == "MiniMax":
                score += 1
            scored_candidates.append((score, voice["id"]))
        scored_candidates.sort(key=lambda x: x[0], reverse=True)
        if scored_candidates:
            return scored_candidates[0][1]
        if target_gender == "Female":
            return "zh-CN-XiaoxiaoNeural"
        else:
            return "zh-CN-YunxiNeural"

    def assign_voice_distinct(self, gender: str = None, age: str = None, role_type: str = None, personality: str = None, exclude: Optional[set] = None) -> str:
        exclude = exclude or set()
        gender = gender.lower() if gender else "unknown"
        age = str(age).lower() if age else "unknown"
        role_type = role_type.lower() if role_type else "unknown"
        personality = personality.lower() if personality else ""
        all_voices = self.get_recommended_voices()
        target_gender = "Unknown"
        if any(k in gender for k in ["女", "female", "girl", "woman", "lady", "sister", "mother", "aunt"]):
            target_gender = "Female"
        elif any(k in gender for k in ["男", "male", "boy", "man", "brother", "father", "uncle"]):
            target_gender = "Male"
        candidates = [v for v in all_voices if v["gender"] == target_gender or v["gender"] == "Unknown"]
        if not candidates:
            candidates = all_voices
        scored = []
        for voice in candidates:
            score = 0
            v_name = voice["name"]
            if any(k in age for k in ["童", "child", "kid", "young", "小", "儿"]):
                if any(k in v_name for k in ["童", "boy", "girl", "child", "kid", "cute", "萌"]):
                    score += 5
            elif any(k in age for k in ["老", "old", "elder", "grand"]):
                if any(k in v_name for k in ["老", "elder", "grand", "mature", "年长"]):
                    score += 5
            elif any(k in age for k in ["青", "young", "teen", "student"]):
                if any(k in v_name for k in ["青", "young", "teen", "student", "学", "少"]):
                    score += 3
            if role_type == "protagonist" or "主" in role_type:
                if any(k in v_name for k in ["hero", "main", "正", "稳", "warm"]):
                    score += 2
            elif role_type == "antagonist" or "反" in role_type:
                if any(k in v_name for k in ["boss", "villain", "冷", "evil"]):
                    score += 3
            if any(k in personality for k in ["温柔", "gentle", "warm", "kind"]):
                if any(k in v_name for k in ["温", "gentle", "warm", "暖"]):
                    score += 3
            if any(k in personality for k in ["冷", "cool", "cold", "aloof"]):
                if any(k in v_name for k in ["冷", "cool", "cold", "御"]):
                    score += 3
            if any(k in personality for k in ["活泼", "lively", "active", "cute"]):
                if any(k in v_name for k in ["活", "lively", "active", "cute", "萌", "甜"]):
                    score += 3
            if any(k in personality for k in ["稳重", "stable", "calm"]):
                if any(k in v_name for k in ["稳", "stable", "calm"]):
                    score += 3
            if voice["style"] == "MiniMax":
                score += 1
            scored.append((score, voice["id"]))
        scored.sort(key=lambda x: x[0], reverse=True)
        for _, vid in scored:
            if vid not in exclude:
                return vid
        defaults_f = ["zh-CN-XiaoxiaoNeural", "zh-CN-XiaomengNeural", "zh-CN-XiaoyiNeural"]
        defaults_m = ["zh-CN-YunxiNeural", "zh-CN-YunjianNeural", "zh-CN-YunzeNeural", "zh-CN-YunyangNeural"]
        defaults = defaults_f if any(k in gender for k in ["女", "female"]) else defaults_m
        for vid in defaults:
            if vid not in exclude:
                return vid
        for v in self.EDGE_TTS_VOICES:
            if v["id"] not in exclude:
                return v["id"]
        return "zh-CN-YunxiNeural"

    async def _generate_minimax(self, text: str, voice_id: str, output_path: Path) -> bool:
        """调用 MiniMax API 生成音频"""
        if not settings.MINIMAX_API_KEY:
            logger.error("MiniMax API key not configured")
            return False
            
        url = "https://api.minimaxi.com/v1/t2a_v2"
        headers = {
            "Authorization": f"Bearer {settings.MINIMAX_API_KEY}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": "speech-2.6-hd", # 保持与示例一致
            "text": text,
            "stream": False,
            "voice_setting": {
                "voice_id": voice_id,
                "speed": 1.0,
                "vol": 1.0,
                "pitch": 0,
            },
            "audio_setting": {
                "sample_rate": 32000,
                "bitrate": 128000,
                "format": "mp3",
                "channel": 1
            }
        }
        
        # 如果配置了 Group ID，添加到 header 中 (有些 API 版本需要)
        # 示例脚本中 Group ID 在 token payload 中，不需要额外 header
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            if response.status_code != 200:
                logger.error(f"MiniMax API Error: {response.text}")
                return False
                
            data = response.json()
            if "data" not in data or "audio" not in data["data"]:
                logger.error(f"MiniMax API Unexpected Response: {data}")
                return False
                
            hex_audio = data["data"]["audio"]
            audio_data = binascii.unhexlify(hex_audio)
            
            with open(output_path, "wb") as f:
                f.write(audio_data)
                
            return True
            
        except Exception as e:
            logger.error(f"MiniMax generation failed: {e}")
            return False

    async def _generate_baidu_tts(
        self, 
        text: str, 
        voice_id: str, 
        output_path: Path, 
        speed: float, 
        vol: float, 
        pitch: int,
        emotion: Optional[str] = None
    ) -> bool:
        """
        调用百度 TTS API 生成音频（支持情感参数）
        
        百度 TTS 情感参数说明：
        - per: 0-正常女声, 1-正常男声, 2-情感男声, 3-情感女声, 4-情感儿童声
        - spd: 语速，取值0-15，默认为5
        - pit: 音调，取值0-15，默认为5
        - vol: 音量，取值0-15，默认为5
        """
        if not settings.BAIDU_TTS_API_KEY or not settings.BAIDU_TTS_SECRET_KEY:
            logger.error("百度 TTS API key 未配置")
            return False
        
        try:
            # 获取 access_token
            token_url = "https://aip.baidubce.com/oauth/2.0/token"
            token_params = {
                "grant_type": "client_credentials",
                "client_id": settings.BAIDU_TTS_API_KEY,
                "client_secret": settings.BAIDU_TTS_SECRET_KEY
            }
            
            token_resp = requests.post(token_url, params=token_params, timeout=10)
            token_data = token_resp.json()
            access_token = token_data.get("access_token")
            
            if not access_token:
                logger.error(f"获取百度 access_token 失败: {token_data}")
                return False
            
            # 调用 TTS API
            tts_url = "https://tsn.baidu.com/text2audio"
            
            # 情感映射：根据 emotion 风格选择音色类型
            # 如果 voice_id 包含性别信息，优先使用
            per = "1"  # 默认正常男声
            if "female" in voice_id.lower() or "女" in voice_id.lower():
                per = "0"  # 正常女声
            elif "male" in voice_id.lower() or "男" in voice_id.lower():
                per = "1"  # 正常男声
            
            # 如果有情感风格，使用情感音色
            if emotion:
                emotion_map = {
                    "angry": "3",      # 情感女声（愤怒）
                    "cheerful": "3",    # 情感女声（欢快）
                    "sad": "3",         # 情感女声（悲伤）
                    "fearful": "3",     # 情感女声（恐惧）
                    "excited": "3",     # 情感女声（兴奋）
                }
                if emotion in emotion_map:
                    per = emotion_map[emotion]
            
            # 语速映射 (0.5-2.0 -> 0-15，默认5)
            spd = int((speed - 0.5) * 10)
            spd = max(0, min(15, spd))
            
            # 音调映射 (-10~10 -> 0-15，默认5)
            # pitch: -10~10 映射到 0~15，0 对应 5
            pit = int(5 + pitch * 0.5)
            pit = max(0, min(15, pit))
            
            # 音量映射 (0.5-1.5 -> 0-15，默认5)
            vol_param = int((vol - 0.5) * 10)
            vol_param = max(0, min(15, vol_param))
            
            tts_params = {
                "tex": text,
                "tok": access_token,
                "cuid": "script_generator",
                "ctp": "1",  # 客户端类型，1表示web
                "lan": "zh",  # 语言
                "per": per,
                "spd": str(spd),
                "pit": str(pit),
                "vol": str(vol_param),
            }
            
            response = requests.post(tts_url, params=tts_params, timeout=30)
            
            # 检查响应类型
            content_type = response.headers.get("Content-Type", "")
            if "application/json" in content_type:
                error_data = response.json()
                logger.error(f"百度 TTS API 错误: {error_data}")
                return False
            
            # 保存音频文件
            with open(output_path, "wb") as f:
                f.write(response.content)
            
            logger.info(f"百度 TTS 生成成功: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"百度 TTS 生成失败: {e}")
            return False

    async def _generate_minimax_with_params(self, text: str, voice_id: str, output_path: Path, speed: float, vol: float, pitch: int) -> bool:
        if not settings.MINIMAX_API_KEY:
            return False
        url = "https://api.minimaxi.com/v1/t2a_v2"
        headers = {
            "Authorization": f"Bearer {settings.MINIMAX_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": "speech-2.6-hd",
            "text": text,
            "stream": False,
            "voice_setting": {
                "voice_id": voice_id,
                "speed": speed,
                "vol": vol,
                "pitch": pitch,
            },
            "audio_setting": {
                "sample_rate": 32000,
                "bitrate": 128000,
                "format": "mp3",
                "channel": 1
            }
        }
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            if response.status_code != 200:
                logger.error(f"MiniMax API Error: {response.text}")
                return False
            data = response.json()
            if "data" not in data or "audio" not in data["data"]:
                logger.error(f"MiniMax API Unexpected Response: {data}")
                return False
            hex_audio = data["data"]["audio"]
            audio_data = binascii.unhexlify(hex_audio)
            with open(output_path, "wb") as f:
                f.write(audio_data)
            return True
        except Exception as e:
            logger.error(f"MiniMax generation failed: {e}")
            return False

    async def generate_audio(self, text: str, voice: str, filename: str = None, speed: Optional[float] = None, vol: Optional[float] = None, pitch: Optional[int] = None, style: Optional[str] = None) -> Optional[str]:
        """
        生成音频文件
        
        Args:
            text: 要转换的文本
            voice: 音色 ID
            filename: 输出文件名（不含扩展名），如果为空则自动生成 UUID
            
        Returns:
            生成的音频文件相对路径 (例如: static/audio/xxx.mp3)
        """
        if not text:
            return None
            
        if not filename:
            filename = str(uuid.uuid4())
            
        output_path = self.output_dir / f"{filename}.mp3"
        
        try:
            # 根据 TTS_PROVIDER 配置选择服务
            tts_provider = getattr(settings, "TTS_PROVIDER", "edge").lower()
            
            # 尝试使用百度 TTS
            if tts_provider == "baidu" and settings.BAIDU_TTS_API_KEY:
                s = float(speed) if speed is not None else 1.0
                v = float(vol) if vol is not None else 1.0
                p = int(pitch) if pitch is not None else 0
                s = max(0.5, min(2.0, s))
                v = max(0.5, min(1.5, v))
                p = max(-10, min(10, p))
                success = await self._generate_baidu_tts(text, voice, output_path, s, v, p, style)
                if success:
                    return str(output_path)
                else:
                    logger.warning("百度 TTS 失败，回退到 Edge TTS")
            
            # 判断是否使用 MiniMax
            # 如果 voice ID 在 self.minimax_voices 中，或者不包含 zh-CN- (EdgeTTS 特征)
            is_minimax = voice in self.minimax_voices or (not voice.startswith("zh-CN-") and not voice.startswith("en-"))
            
            if is_minimax and settings.MINIMAX_API_KEY:
                # Clamp params
                s = float(speed) if speed is not None else 1.0
                v = float(vol) if vol is not None else 1.0
                p = int(pitch) if pitch is not None else 0
                # Bounds
                s = max(0.5, min(2.0, s))
                v = max(0.5, min(1.5, v))
                p = max(-10, min(10, p))
                success = await self._generate_minimax_with_params(text, voice, output_path, s, v, p)
                if success:
                    return str(output_path)
                else:
                    logger.warning(f"MiniMax failed for voice {voice}, falling back to EdgeTTS if possible or failing")
                    # 如果 MiniMax 失败，如果 ID 是 EdgeTTS 格式则回退，否则失败
                    if not voice.startswith("zh-CN-"):
                         return None

            # Edge TTS (Default or Fallback)
            # 如果是 MiniMax ID 但没有 Key 或失败，这里会报错，因为 EdgeTTS 不支持 MiniMax ID
            # 所以需要检查 ID 格式
            if voice in self.minimax_voices and not settings.MINIMAX_API_KEY:
                logger.error("MiniMax voice selected but API key missing")
                return None
                
            # EdgeTTS: 使用 Communicate 的参数设置语速、音调和音量
            # 注意：edge_tts.Communicate 不接受完整的 SSML，只接受纯文本，然后自己构建 SSML
            # 格式说明：
            # - rate: "+0%" 格式，表示相对于默认语速的百分比变化
            # - pitch: "+0Hz" 格式，表示音调变化（以 Hz 为单位）
            # - volume: "+0%" 格式，表示音量变化
            
            # 转换语速：speed (0.5-2.0) -> rate ("+0%" 格式)
            # speed=1.0 -> rate="+0%", speed=1.5 -> rate="+50%", speed=0.8 -> rate="-20%"
            rate_param = "+0%"
            if speed is not None:
                s = float(speed)
                rate_change = int((s - 1.0) * 100)
                rate_param = f"{rate_change:+d}%" if rate_change != 0 else "+0%"
            
            # 转换音调：pitch (-10~10) -> pitch ("+0Hz" 格式)
            # Edge TTS 的 pitch 参数使用 Hz 单位，通常范围是 -163.84Hz 到 +163.83Hz
            # 我们简化处理：1 个单位 = 10Hz
            pitch_param = "+0Hz"
            if pitch is not None:
                p = int(pitch)
                pitch_hz = p * 10
                pitch_param = f"{pitch_hz:+d}Hz" if pitch_hz != 0 else "+0Hz"
            
            # 转换音量：vol (0.5-1.5) -> volume ("+0%" 格式)
            # vol=1.0 -> volume="+0%", vol=1.5 -> volume="+50%", vol=0.8 -> volume="-20%"
            volume_param = "+0%"
            if vol is not None:
                v = float(vol)
                volume_change = int((v - 1.0) * 100)
                volume_param = f"{volume_change:+d}%" if volume_change != 0 else "+0%"
            
            # 注意：edge_tts 的 Communicate 类不支持情感风格（mstts:express-as）
            # 情感风格功能需要通过其他方式实现，或者使用其他 TTS 服务
            
            # 直接使用纯文本，让 Communicate 自己构建 SSML
            communicate = edge_tts.Communicate(
                text=text,
                voice=voice,
                rate=rate_param,
                pitch=pitch_param,
                volume=volume_param
            )
            await communicate.save(str(output_path))
            logger.debug(f"Generated audio for text: {text[:50]}..., rate: {rate_param}, pitch: {pitch_param}, volume: {volume_param}")
            
            # Add silence
            self._add_trailing_silence(output_path)
            
            # 返回相对路径，用于前端访问
            # 假设静态文件挂载在 /static 下
            return str(output_path)
            
        except Exception as e:
            logger.error(f"Error generating audio for text '{text[:20]}...': {e}")
            return None

    def _add_trailing_silence(self, file_path: Path, duration_ms: int = 1000):
        """Add silence to the end of audio file to prevent truncation"""
        try:
            from pydub import AudioSegment
            import shutil
            
            # 自动查找并设置 ffmpeg 路径（如果尚未设置）
            if not shutil.which("ffmpeg") and not shutil.which("avconv"):
                ffmpeg_candidates = [
                    os.path.abspath("bin/ffmpeg"),
                    os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../bin/ffmpeg")),
                ]
                ffmpeg_path = next((p for p in ffmpeg_candidates if p and os.path.exists(p)), None)
                if ffmpeg_path:
                    AudioSegment.converter = ffmpeg_path
            
            audio = AudioSegment.from_file(str(file_path))
            silence = AudioSegment.silent(duration=duration_ms)
            final_audio = audio + silence
            final_audio.export(str(file_path), format="mp3", bitrate="192k")
            logger.debug(f"Added {duration_ms}ms silence to {file_path}")
        except Exception as e:
            logger.warning(f"Failed to add trailing silence: {e}")

# 单例实例
audio_service = AudioService(output_dir="static/audio")
