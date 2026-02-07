from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.app.services.audio_service import audio_service
from backend.app.services.llm_service import llm_service
from backend.app.models import get_db, Scene, Character
import os
import uuid
import logging
import json
import re
import shutil
import subprocess

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/audio", tags=["音频服务"])

class VoiceInfo(BaseModel):
    id: str
    name: str
    gender: str
    style: str

class PreviewRequest(BaseModel):
    text: str
    voice_id: str

class PreviewResponse(BaseModel):
    audio_url: str

@router.get("/voices", response_model=List[VoiceInfo])
async def list_voices():
    """获取所有可用音色"""
    return audio_service.get_recommended_voices()

@router.get("/exists")
async def audio_exists(url: str):
    """
    检查静态音频文件是否存在，避免前端直接请求静态资源产生控制台报错。
    入参示例：/static/audio/dialogue_5_1_xxxxx.mp3
    """
    try:
        from backend.app.utils.paths import get_static_dir
        # 移除 URL 前缀 "/static/"
        rel = url.lstrip("/")
        if rel.startswith("static/"):
            rel = rel[7:]  # 移除 "static/" 前缀
        
        # 使用统一的静态目录路径
        static_dir = get_static_dir()
        abs_path = static_dir / rel
        exists = abs_path.exists()
        return {"exists": exists}
    except Exception:
        return {"exists": False}

class DurationResponse(BaseModel):
    duration: float

@router.get("/duration", response_model=DurationResponse)
async def audio_duration(url: str):
    """
    获取静态音频文件的持续时间（秒）
    优先使用 ffprobe；若不可用则尝试 pydub；都失败时返回 0
    入参示例：/static/audio/dialogue_5_1_xxxxx.mp3 或 /static/audio/merged_xxx.mp3
    """
    try:
        from backend.app.utils.paths import get_static_dir
        # 移除 URL 前缀 "/static/"
        rel = url.lstrip("/")
        if rel.startswith("static/"):
            rel = rel[7:]  # 移除 "static/" 前缀
        
        # 使用统一的静态目录路径
        static_dir = get_static_dir()
        abs_path = static_dir / rel
        if not abs_path.exists():
            logger.warning(f"Audio file not found for duration: {abs_path}")
            raise HTTPException(status_code=404, detail="音频文件不存在")
        abs_path = str(abs_path)
            
        # locate ffprobe
        ffprobe_candidates = [
            os.path.abspath("bin/ffprobe"),
            os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../bin/ffprobe")),
            shutil.which("ffprobe"), 
            "/opt/homebrew/bin/ffprobe", 
            "/usr/local/bin/ffprobe"
        ]
        ffprobe_path = next((p for p in ffprobe_candidates if p and os.path.exists(p)), None)
        
        if ffprobe_path:
            try:
                result = subprocess.run(
                    [ffprobe_path, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", abs_path],
                    check=False,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                if result.returncode == 0:
                    try:
                        dur = float(result.stdout.strip())
                        if dur > 0 and dur != float("inf"):
                            return DurationResponse(duration=dur)
                    except ValueError:
                        pass
            except Exception:
                pass
                
        # fallback: ffmpeg parse
        ffmpeg_candidates = [
            os.path.abspath("bin/ffmpeg"),
            os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../bin/ffmpeg")),
            shutil.which("ffmpeg"), 
            "/opt/homebrew/bin/ffmpeg", 
            "/usr/local/bin/ffmpeg"
        ]
        ffmpeg_path = next((p for p in ffmpeg_candidates if p and os.path.exists(p)), None)
        
        if ffmpeg_path:
            try:
                result = subprocess.run(
                    [ffmpeg_path, "-i", abs_path],
                    check=False,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                # ffmpeg prints "Duration: hh:mm:ss.xx" in stderr
                m = re.search(r"Duration:\s*(\d{2}):(\d{2}):(\d{2}\.\d+)", result.stderr or "")
                if m:
                    hh = float(m.group(1)); mm = float(m.group(2)); ss = float(m.group(3))
                    dur = hh * 3600 + mm * 60 + ss
                    if dur > 0 and dur != float("inf"):
                        return DurationResponse(duration=dur)
            except Exception as e:
                logger.error(f"ffmpeg duration parse failed: {e}")
                pass
        
        # fallback: mutagen (High priority for MP3 without ffmpeg)
        try:
            if abs_path.lower().endswith('.mp3'):
                from mutagen.mp3 import MP3
                mf = MP3(abs_path)
                dur = float(getattr(getattr(mf, "info", None), "length", 0.0) or 0.0)
                if dur > 0:
                    return DurationResponse(duration=dur)
        except Exception:
            pass

        # fallback: pydub
        try:
            from pydub import AudioSegment
            seg = AudioSegment.from_file(abs_path)
            dur = float(getattr(seg, "duration_seconds", 0.0) or 0.0)
            if dur > 0:
                return DurationResponse(duration=dur)
        except Exception:
            pass
            
        try:
            # General mutagen fallback for other formats
            from mutagen import File
            mf = File(abs_path)
            if mf and mf.info and hasattr(mf.info, "length"):
                 dur = float(mf.info.length)
                 if dur > 0:
                     return DurationResponse(duration=dur)
        except Exception:
            pass
        return DurationResponse(duration=0.0)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"audio_duration failed: {e}")
        return DurationResponse(duration=0.0)
@router.post("/preview", response_model=PreviewResponse)
async def preview_voice(request: PreviewRequest):
    """生成试听音频"""
    if not request.text:
        raise HTTPException(status_code=400, detail="Text cannot be empty")
        
    audio_path = await audio_service.generate_audio(
        text=request.text, 
        voice=request.voice_id
    )
    
    if not audio_path:
        raise HTTPException(status_code=500, detail="Failed to generate audio")
        
    # Convert file path to URL path (assuming mounted at /static)
    # audio_service returns relative path like "static/audio/xxx.mp3"
    # We need to ensure it's accessible via /static endpoint
    # The output_dir is now "static/audio", so the path is "static/audio/xxx.mp3"
    # The URL should be "/static/audio/xxx.mp3"
    
    # Convert to URL path: static/audio/xxx.mp3 -> /static/audio/xxx.mp3
    url_path = audio_path.replace("\\", "/")
    if not url_path.startswith("/"):
        url_path = "/" + url_path
    
    if "static/" in audio_path:
        # Extract part after static/
        relative_part = audio_path.split("static/", 1)[1]
        url_path = f"/static/{relative_part}"
    else:
        # Fallback
        url_path = f"/static/audio/{os.path.basename(audio_path)}"

    return {"audio_url": url_path}


class DialogueRequest(BaseModel):
    scene_id: int
    index: Optional[int] = None
    text: str
    character: Optional[str] = None
    voice_id: Optional[str] = None

class DialogueResponse(BaseModel):
    audio_url: str
    speed: float
    pitch: int
    vol: float
    voice_id: str | None = None
    voice_name: str | None = None

# 增强的情感映射，参数差异更明显，情感表达更丰富
EMOTION_MAP = {
    # 强烈负面情感
    "愤怒": (1.15, +2, 1.1),  # 降低激进程度
    "暴怒": (1.20, +3, 1.15),
    "生气": (1.12, +2, 1.05),
    "气愤": (1.15, +2, 1.1),
    "恼火": (1.12, +2, 1.05),
    
    # 强烈正面情感
    "兴奋": (1.15, +2, 1.1),
    "激动": (1.12, +2, 1.05),
    "开心": (1.10, +1, 1.05),
    "快乐": (1.10, +1, 1.05),
    "狂喜": (1.18, +3, 1.15),
    "欢呼": (1.15, +2, 1.1),
    
    # 负面情感
    "悲伤": (0.90, -2, 0.95),  # 缓和参数
    "难过": (0.90, -2, 0.95),
    "痛苦": (0.88, -2, 0.9),
    "绝望": (0.85, -3, 0.85),
    "沮丧": (0.92, -2, 0.95),
    
    # 恐惧/紧张
    "害怕": (1.10, +1, 0.95),
    "恐惧": (1.12, +2, 0.95),
    "紧张": (1.15, +2, 1.0),
    "焦虑": (1.12, +1, 0.95),
    "恐慌": (1.18, +3, 0.9),
    "急促": (1.20, +2, 1.0),
    
    # 温柔/平静
    "温柔": (1.02, +1, 1.0),
    "亲切": (1.02, +1, 1.0),
    "平静": (1.0, 0, 1.0),
    "安详": (0.98, -1, 1.0),
    "沉稳": (0.98, -1, 1.0),
    "低沉": (0.95, -2, 0.95),
    
    # 其他情感
    "严肃": (0.98, -1, 1.0),
    "抒情": (0.98, +1, 1.0),
    "不满": (1.05, +1, 1.05),
    "抱怨": (1.05, +1, 1.05),
    "惊讶": (1.10, +2, 1.05),
    "震惊": (1.12, +3, 1.1),
    "疑惑": (1.02, +1, 1.0),
    "嘲讽": (1.05, +2, 1.0),
    "撒娇": (1.08, +2, 1.05),
    "害羞": (0.98, +1, 0.95),
    "低语": (0.90, -1, 0.85),
    "耳语": (0.85, -2, 0.8),
}

# Edge TTS 支持的情感风格（根据不同的语音可能有不同的支持）
# 常见支持：affectionate, angry, calm, cheerful, disgruntled, fearful, gentle, lyrical, sad, serious
SEMANTIC_STYLE_MAP = {
    "angry": ["怒", "恼", "滚", "闭嘴", "放肆", "生气", "气愤", "火大", "暴怒", "恼火", "愤怒"],
    "cheerful": ["开心", "高兴", "太好了", "好耶", "棒", "快乐", "兴奋", "愉快", "欢乐", "喜悦", "狂喜", "欢呼"],
    "sad": ["悲伤", "难过", "哭", "心碎", "唉", "失落", "沮丧", "痛苦", "哀伤", "绝望", "悲痛"],
    "fearful": ["害怕", "恐惧", "紧张", "不安", "颤抖", "惊恐", "恐慌", "担心", "忧虑", "焦虑", "急促"],
    "serious": ["严肃", "认真", "冷静", "镇定", "庄重", "正式", "沉稳"],
    "gentle": ["温柔", "轻声", "抚慰", "安慰", "柔和", "温和", "体贴", "亲切"],
    "affectionate": ["亲切", "亲昵", "亲密", "关爱", "疼爱", "宠溺", "温柔"],
    "lyrical": ["抒情", "诗意", "浪漫", "优美", "深情", "悠扬"],
    "calm": ["平静", "宁静", "安详", "平和", "淡定", "从容", "沉稳"],
    "disgruntled": ["不满", "抱怨", "牢骚", "埋怨", "不爽", "烦躁"],
    "excited": ["激动", "兴奋", "激昂", "热烈", "热情", "狂喜"],
    "surprised": ["惊讶", "惊奇", "诧异", "震惊", "意外", "震撼"],
    "questioning": ["疑惑", "疑问", "不解", "困惑", "纳闷", "怀疑"],
}

async def analyze_emotion_with_llm(text: str) -> Optional[Dict[str, any]]:
    """
    使用 LLM 分析文本情感（可选，如果 LLM 服务可用）
    返回: {"emotion": "情感名称", "intensity": "强度", "style": "风格"} 或 None
    """
    if not llm_service.client:
        return None
    
    try:
        system_prompt = """你是一个情感分析专家。分析给定文本的情感，返回 JSON 格式：
{
  "emotion": "主要情感（如：愤怒、开心、悲伤、恐惧、温柔、惊讶等）",
  "intensity": "强度（low/moderate/high）",
  "style": "Edge TTS 风格（angry/cheerful/sad/fearful/gentle/affectionate/lyrical/calm/disgruntled/excited/surprised/questioning/serious）"
}
只返回 JSON，不要其他内容。"""
        
        user_prompt = f"分析以下文本的情感：\n{text}"
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        response = await llm_service.client.chat.completions.create(
            model=llm_service.model,
            messages=messages,
            temperature=0.3,
            max_tokens=200
        )
        
        content = response.choices[0].message.content.strip()
        # 尝试解析 JSON
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()
        
        result = json.loads(content)
        return result
    except Exception as e:
        logger.debug(f"LLM emotion analysis failed: {e}")
        return None

def infer_prosody(text: str) -> Dict[str, float]:
    """
    推断文本的情感参数和风格（基础版本，使用关键词匹配）
    返回: speed, pitch, vol, cleaned_text, style
    """
    import re
    # Match content inside half-width or full-width parentheses, and brackets
    matches = re.findall(r"[\(（\[【]([^\)）\]】]+)[\)）\]】]", text)
    # 默认语速从 1.0 提高到 1.1，整体加快约 10%
    speed, pitch, vol = 1.1, 0, 1.0
    style: Optional[str] = None
    
    # 首先从括号中提取情绪
    for m in matches:
        for k, (s, p, v) in EMOTION_MAP.items():
            if k in m:
                speed, pitch, vol = s, p, v
                # 根据情绪关键词推断风格
                if k in ["愤怒", "生气", "气愤"]:
                    style = "angry"
                elif k in ["开心", "快乐", "兴奋", "激动"]:
                    style = "cheerful"
                elif k in ["悲伤", "难过"]:
                    style = "sad"
                elif k in ["害怕", "恐惧", "紧张"]:
                    style = "fearful"
                elif k in ["温柔", "亲切"]:
                    style = "gentle" if k == "温柔" else "affectionate"
                elif k in ["抒情"]:
                    style = "lyrical"
                elif k in ["不满", "抱怨"]:
                    style = "disgruntled"
                elif k in ["平静", "沉稳"]:
                    style = "calm"
                break
    
    # 从文本内容推断情感（包括括号外的文本）
    full_text = text
    
    # 增强的标点符号分析
    exclamation_count = len(re.findall(r"[!！]", full_text))
    question_count = len(re.findall(r"[?？]", full_text))
    
    if exclamation_count >= 3:  # 多个感叹号表示非常强烈的情感
        speed = max(speed, 1.25)
        pitch = max(pitch, +5)
        vol = max(vol, 1.15)
        style = style or "excited"
    elif exclamation_count >= 2:
        speed = max(speed, 1.18)
        pitch = max(pitch, +4)
        vol = max(vol, 1.1)
        style = style or "excited"
    elif exclamation_count >= 1:
        speed = max(speed, 1.12)
        pitch = max(pitch, +3)
        vol = max(vol, 1.05)
        style = style or "cheerful"
    
    if question_count >= 3:  # 多个问号表示强烈疑问
        pitch = max(pitch, +3)
        style = style or "questioning"
    elif question_count >= 2:
        pitch = max(pitch, +2)
        style = style or "questioning"
    elif question_count >= 1:
        pitch = max(pitch, +1)
        if not style:
            style = "questioning"
    
    # 省略号表示思考、犹豫、平静
    if re.search(r"(…|\.\.\.|……)", full_text):
        speed = min(speed, 0.95)
        pitch = min(pitch, -2)
        if not style:
            style = "calm"
    
    # 增强的关键词匹配（更细致的分类）
    if not style:
        # 按优先级匹配，更强烈的情感优先
        emotion_priority = [
            ("angry", ["暴怒", "愤怒", "生气", "气愤", "恼火", "滚", "闭嘴"]),
            ("excited", ["狂喜", "兴奋", "激动", "欢呼"]),
            ("fearful", ["恐慌", "恐惧", "害怕", "紧张", "焦虑"]),
            ("sad", ["绝望", "痛苦", "悲伤", "难过", "沮丧"]),
            ("surprised", ["震惊", "惊讶", "震撼"]),
            ("cheerful", ["开心", "快乐", "高兴", "愉快", "欢乐"]),
            ("disgruntled", ["不满", "抱怨", "牢骚", "埋怨"]),
            ("gentle", ["温柔", "轻声", "抚慰", "安慰"]),
            ("affectionate", ["亲切", "亲昵", "关爱", "疼爱"]),
            ("lyrical", ["抒情", "诗意", "浪漫", "深情"]),
            ("calm", ["平静", "宁静", "安详", "淡定"]),
            ("serious", ["严肃", "认真", "冷静", "沉稳"]),
        ]
        
        for sty, kws in emotion_priority:
            if any(kw in full_text for kw in kws):
                style = sty
                # 根据匹配到的情感调整参数
                if sty == "angry":
                    speed = max(speed, 1.18)
                    pitch = max(pitch, +4)
                    vol = max(vol, 1.12)
                elif sty == "excited":
                    speed = max(speed, 1.15)
                    pitch = max(pitch, +4)
                    vol = max(vol, 1.1)
                elif sty == "fearful":
                    speed = max(speed, 1.18)
                    pitch = max(pitch, +3)
                    vol = min(vol, 0.95)  # 恐惧时音量降低
                elif sty == "sad":
                    speed = min(speed, 0.90)
                    pitch = min(pitch, -3)
                    vol = min(vol, 0.92)
                break
    
    # 如果没有匹配到风格，根据语速和音调推断
    if not style:
        if speed >= 1.20 and pitch >= 4:
            style = "excited"
        elif speed >= 1.15 and pitch >= 3:
            style = "angry"
        elif speed <= 0.88 and pitch <= -3:
            style = "sad"
        elif speed >= 1.15 and pitch >= 2:
            style = "fearful"
        elif pitch >= 3:
            style = "cheerful"
        elif pitch <= -2:
            style = "calm"
        else:
            style = "serious"  # 默认严肃风格
    
    # 确保参数在合理范围内
    speed = max(0.5, min(2.0, speed))  # 语速范围：0.5-2.0
    pitch = max(-10, min(10, pitch))   # 音调范围：-10 到 +10
    vol = max(0.5, min(1.5, vol))      # 音量范围：0.5-1.5
    
    # 确保参数在合理范围内
    speed = max(0.5, min(2.0, speed))  # 语速范围：0.5-2.0
    pitch = max(-10, min(10, pitch))   # 音调范围：-10 到 +10
    vol = max(0.5, min(1.5, vol))      # 音量范围：0.5-1.5
    
    # Remove parentheses and their content (both half-width and full-width) and brackets
    cleaned = re.sub(r"[\(（\[【][^\)）\]】]*[\)）\]】]", "", text).strip()
    return {"speed": speed, "pitch": pitch, "vol": vol, "cleaned": cleaned, "style": style}


@router.post("/dialogue", response_model=DialogueResponse)
async def generate_dialogue_audio(request: DialogueRequest, db: AsyncSession = Depends(get_db)):
    # 查找场景与角色音色
    result = await db.execute(select(Scene).where(Scene.id == request.scene_id))
    scene = result.scalar_one_or_none()
    if not scene:
        raise HTTPException(status_code=404, detail="分镜不存在")
    
    # 查找主角（用于独白音色）
    protagonist_result = await db.execute(
        select(Character).where(
            Character.script_id == scene.script_id,
            (Character.role_type.contains("主")) | (Character.role_type == "protagonist")
        ).order_by(Character.id.asc())
    )
    protagonist = protagonist_result.scalar_one_or_none()
    
    # 如果没有明确标记主角，尝试找第一个角色
    if not protagonist:
        first_char_result = await db.execute(
            select(Character).where(Character.script_id == scene.script_id).order_by(Character.id.asc()).limit(1)
        )
        protagonist = first_char_result.scalar_one_or_none()
    
    # 角色音色
    voice_id = request.voice_id
    resolved_char = None
    if not voice_id:
        all_chars_result = await db.execute(select(Character).where(Character.script_id == scene.script_id))
        all_chars = all_chars_result.scalars().all()
        def norm(s: str) -> str:
            t = (s or "").strip()
            # 优先去除括号及内容，避免括号内容干扰后续处理
            t = re.sub(r"[\(（\[【][^\)）\]】]*[\)）\]】]", "", t)
            # 去除数字后缀，如 " #1", "#2" 等
            t = re.sub(r"\s*#\d+$", "", t)
            t = re.sub(r"\s+", "", t)
            return t.lower()
        
        logger.info(f"Generating dialogue audio. Request char: '{request.character}', Voice ID: '{request.voice_id}'")
        
        name_map = {}
        for c in all_chars:
            if c.name:
                name_map[norm(c.name)] = c
            if c.alias:
                name_map[norm(c.alias)] = c
                
        req_name = norm(request.character or "")
        logger.info(f"Normalized request char: '{req_name}'")
        
        # 特殊角色名处理：内心独白、旁白等 -> 映射到主角
        if req_name in ["内心独白", "独白", "旁白", "画外音", "我", "me", "monologue", "narrator", "narration"]:
            if protagonist and protagonist.voice_id:
                voice_id = protagonist.voice_id
                logger.info(f"Special character '{req_name}' mapped to protagonist voice: {voice_id}")

        if not voice_id and req_name:
            resolved_char = name_map.get(req_name)
            if resolved_char:
                logger.info(f"Resolved character: {resolved_char.name} (ID: {resolved_char.id}), Voice: {resolved_char.voice_id}")
            else:
                logger.warning(f"Character not found in map. Available keys: {list(name_map.keys())}")
                
        if not voice_id and resolved_char and resolved_char.voice_id:
            voice_id = resolved_char.voice_id
        elif not voice_id and protagonist and resolved_char and (resolved_char.id == getattr(protagonist, "id", None) or norm(resolved_char.name or "") == norm(protagonist.name or "")):
            if protagonist.voice_id:
                voice_id = protagonist.voice_id
    
    # 检查是否是主角的独白（文本特征：以"我"开头或包含独白关键词）
    if not voice_id and protagonist and protagonist.voice_id:
        text_trimmed = request.text.strip()
        # 去除开头常见的标点符号（中文引号、英文引号等）
        text_clean = re.sub(r'^[「"\'“]', '', text_trimmed).strip()
        # Remove leading brackets content like [内心独白]
        text_clean = re.sub(r"^[\(（\[【][^\)）\]】]*[\)）\]】]", "", text_clean).strip()
        
        # Check for first-person pronouns
        has_first_person = "我" in text_clean
        
        if (text_clean.startswith("我") or 
            has_first_person or
            "内心" in request.text or 
            "独白" in request.text or
            "心想" in request.text or
            "想到" in request.text):
            voice_id = protagonist.voice_id
            logger.info(f"识别为主角独白(含'我'或独白关键词)，使用主角音色: {protagonist.voice_id}")
    
    if not voice_id:
        voice_id = "male-qn-qingse"
    
    # 使用 LLM 分析情感（如果可用），否则使用基础推断
    llm_emotion = await analyze_emotion_with_llm(request.text)
    if llm_emotion:
        # 使用 LLM 分析结果
        emotion_name = llm_emotion.get("emotion", "")
        intensity = llm_emotion.get("intensity", "moderate")
        llm_style = llm_emotion.get("style")
        
        # 根据 LLM 分析结果调整参数
        params = infer_prosody(request.text)  # 先获取基础参数
        
        # 如果 LLM 识别到情感，增强参数
        if emotion_name in EMOTION_MAP:
            base_speed, base_pitch, base_vol = EMOTION_MAP[emotion_name]
            # 根据强度调整
            if intensity == "high":
                params["speed"] = base_speed * 1.1
                params["pitch"] = int(base_pitch * 1.2)
                params["vol"] = base_vol * 1.1
            elif intensity == "low":
                params["speed"] = base_speed * 0.9
                params["pitch"] = int(base_pitch * 0.8)
                params["vol"] = base_vol * 0.9
            else:
                params["speed"] = base_speed
                params["pitch"] = base_pitch
                params["vol"] = base_vol
        
        if llm_style:
            params["style"] = llm_style
    else:
        # 使用基础推断
        params = infer_prosody(request.text)
    
    # 注意：不再使用幂等检查，确保每次都使用最新的角色音色重新生成
    # 文件名基于 voice_id 生成，如果音色改变，文件名会改变，从而生成新文件
    
    # 确定性命名：sceneId_index_hash(text+voice+params)
    import hashlib
    key = f"{scene.id}|{request.index}|{params['cleaned']}|{voice_id}|{params['speed']}|{params['pitch']}|{params['vol']}|{params.get('style','')}"
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]
    filename = f"dialogue_{scene.id}_{request.index if request.index is not None else 'x'}_{digest}"
    # 若文件已存在，复用并写回
    out_path = audio_service.output_dir / f"{filename}.mp3"
    if out_path.exists():
        url_path = f"/static/audio/{filename}.mp3" if str(out_path).replace("\\", "/").endswith(f"/{filename}.mp3") else f"/static/audio/{out_path.name}"
        if scene.dialogues and request.index is not None and 0 <= request.index < len(scene.dialogues):
            dlist = list(scene.dialogues)
            item = dict(dlist[request.index])
            item["audio_url"] = url_path
            dlist[request.index] = item
            scene.dialogues = dlist
            await db.flush()
        return DialogueResponse(
            audio_url=url_path,
            speed=params["speed"],
            pitch=int(params["pitch"]),
            vol=params["vol"],
            voice_id=voice_id,
            voice_name=audio_service.get_voice_name(voice_id) if voice_id else None
        )
    audio_path = await audio_service.generate_audio(
        text=params["cleaned"],
        voice=voice_id,
        filename=filename,
        speed=params["speed"],
        vol=params["vol"],
        pitch=params["pitch"],
        style=params.get("style")
    )
    if not audio_path:
        raise HTTPException(status_code=500, detail="生成音频失败")
    # 写回 dialogues 的 audio_url
    if scene.dialogues and request.index is not None and 0 <= request.index < len(scene.dialogues):
        dlist = list(scene.dialogues)
        item = dict(dlist[request.index])
        # 转换为 /static 路径
        if "static/" in audio_path:
            relative_part = audio_path.split("static/", 1)[1]
            url_path = f"/static/{relative_part}"
        else:
            url_path = f"/{audio_path}"
        item["audio_url"] = url_path
        dlist[request.index] = item
        scene.dialogues = dlist
        await db.flush()
    # 返回参数
    if "static/" in audio_path:
        relative_part = audio_path.split("static/", 1)[1]
        url_path = f"/static/{relative_part}"
    else:
        url_path = f"/{audio_path}"
    return DialogueResponse(
        audio_url=url_path,
        speed=params["speed"],
        pitch=int(params["pitch"]),
        vol=params["vol"],
        voice_id=voice_id,
        voice_name=audio_service.get_voice_name(voice_id) if voice_id else None
    )


class BatchRequest(BaseModel):
    scene_id: int

class BatchItem(BaseModel):
    index: str
    audio_url: str
    voice_id: Optional[str] = None
    voice_name: Optional[str] = None

class BatchResponse(BaseModel):
    items: List[BatchItem]

@router.post("/dialogues/batch", response_model=BatchResponse)
async def batch_generate_dialogues_audio(request: BatchRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Scene).where(Scene.id == request.scene_id))
    scene = result.scalar_one_or_none()
    if not scene or not scene.dialogues:
        raise HTTPException(status_code=404, detail="分镜不存在或没有台词")
    items: List[BatchItem] = []
    for idx, d in enumerate(scene.dialogues):
        text = d.get("line", "")
        character = d.get("character")
        # 跳过已有音频
        if d.get("audio_url"):
            items.append(BatchItem(index=str(idx), audio_url=d.get("audio_url") or "", voice_id=None, voice_name=None))
            continue
        resp = await generate_dialogue_audio(DialogueRequest(scene_id=scene.id, index=idx, text=text, character=character), db)
        items.append(BatchItem(index=str(idx), audio_url=resp.audio_url, voice_id=resp.voice_id, voice_name=resp.voice_name))
    await db.flush()
    return BatchResponse(items=items)


class MergeRequest(BaseModel):
    audio_urls: List[str]
    scene_id: Optional[int] = None

class MergeResponse(BaseModel):
    merged_audio_url: str

@router.post("/merge", response_model=MergeResponse)
async def merge_audio(request: MergeRequest, db: AsyncSession = Depends(get_db)):
    # 优先使用 FFmpeg 命令行进行拼接，以确保采样率一致和最佳兼容性
    if not request.audio_urls:
        raise HTTPException(status_code=400, detail="音频列表为空")
    
    import sys
    import shutil
    import subprocess
    import base64
    
    # 查找 ffmpeg 路径
    ffmpeg_candidates = [
        os.path.abspath("bin/ffmpeg"), # Local bin
        os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../bin/ffmpeg")), # Project root bin
        shutil.which("ffmpeg"),        # System path
        "/opt/homebrew/bin/ffmpeg",    # Homebrew default
        "/usr/local/bin/ffmpeg"        # Intel Mac / Linux default
    ]
    ffmpeg_path = next((p for p in ffmpeg_candidates if p and os.path.exists(p)), None)
    
    out_name = f"merged_{uuid.uuid4().hex}.mp3"
    out_path = audio_service.output_dir / out_name
    
    from backend.app.utils.paths import get_static_dir
    static_root = get_static_dir()

    # 1. 尝试使用 ffmpeg-python 进行拼接 (最高优先级)
    if ffmpeg_path:
        import ffmpeg
        try:
            logger.info(f"Using ffmpeg-python with executable at {ffmpeg_path}...")
            
            # Prepare silence stream generator
            def get_silence_stream():
                return (
                    ffmpeg
                    .input('anullsrc=r=44100:cl=stereo', f='lavfi')
                    .filter('atrim', duration=0.5)
                    .filter('asetpts', 'PTS-STARTPTS')
                )

            # Collect valid files
            valid_files = []
            for url in request.audio_urls:
                rel = url.lstrip("/")
                if rel.startswith("static/"):
                    rel = rel[7:]
                abs_path = static_root / rel
                
                if abs_path.exists():
                    valid_files.append(str(abs_path))
                else:
                    logger.warning(f"Audio file missing: {abs_path}, skipping.")
            
            if not valid_files:
                raise HTTPException(status_code=400, detail="没有有效的音频文件可合并")
            
            # Build filter graph
            streams = []
            for i, file_path in enumerate(valid_files):
                # Input stream
                inp = ffmpeg.input(file_path)
                # Normalize audio: PCM s16le, 44100Hz, Stereo
                # We use aresample and aformat filters to ensure consistency
                inp = inp.filter('aresample', 44100).filter('aformat', sample_fmts='s16', channel_layouts='stereo').filter('asetpts', 'PTS-STARTPTS')
                streams.append(inp)
                
                # Add silence between clips
                if i < len(valid_files) - 1:
                    streams.append(get_silence_stream())
            
            # Concat all streams
            # v=0 means no video, a=1 means audio output
            joined = ffmpeg.concat(*streams, v=0, a=1)
            
            # Output settings
            out = joined.output(
                str(out_path),
                acodec='libmp3lame',
                audio_bitrate='128k',
                ar=44100,
                ac=2,
                **{'id3v2_version': 3}
            )
            
            # Run ffmpeg command
            # cmd argument specifies the binary path
            try:
                args = out.compile(cmd=ffmpeg_path, overwrite_output=True)
                logger.info(f"Running ffmpeg-python command: {' '.join(args)}")
            except:
                pass
                
            out.run(cmd=ffmpeg_path, overwrite_output=True, capture_stdout=True, capture_stderr=True)
            
            if out_path.exists() and out_path.stat().st_size > 0:
                merged_url = f"/static/audio/{out_name}"
                logger.info(f"Audio merged successfully (ffmpeg-python): {merged_url}")
                
                # Update scene data
                if request.scene_id:
                    result = await db.execute(select(Scene).where(Scene.id == request.scene_id))
                    sc = result.scalar_one_or_none()
                    if sc:
                        sc.narration_audio = merged_url
                        await db.flush()
                        
                return MergeResponse(merged_audio_url=merged_url)

        except ffmpeg.Error as e:
            error_message = e.stderr.decode() if e.stderr else str(e)
            logger.error(f"ffmpeg-python merge failed: {error_message}")
            # Fall through to other methods
        except Exception as e:
            logger.error(f"General error in ffmpeg-python merge: {e}")
            # Fall through
    else:
        logger.warning("FFmpeg binary not found, falling back to pydub/pure python")

    # 2. 降级方案: pydub (如果可用)
    try:
        from pydub import AudioSegment
        if ffmpeg_path:
            AudioSegment.converter = ffmpeg_path
            
        combined = AudioSegment.empty()
        silence = AudioSegment.silent(duration=500)
        
        # 预加载并统一格式
        segments = []
        for url in request.audio_urls:
            rel = url.lstrip("/")
            if rel.startswith("static/"):
                rel = rel[7:]
            abs_path = static_root / rel
            
            if not abs_path.exists():
                continue
            
            seg = AudioSegment.from_file(str(abs_path))
            # 强制统一采样率
            if seg.frame_rate != 44100:
                seg = seg.set_frame_rate(44100)
            if seg.channels != 2:
                seg = seg.set_channels(2)
            segments.append(seg)
            
        for i, seg in enumerate(segments):
            combined += seg
            if i < len(segments) - 1:
                combined += silence
                
        combined.export(out_path, format="mp3", bitrate="128k", parameters=["-ar","44100","-ac","2","-write_xing","0","-map_metadata","-1"])
        
        if out_path.exists() and out_path.stat().st_size > 0:
            merged_url = f"/static/audio/{out_name}"
            logger.info(f"Audio merged successfully (pydub): {merged_url}")
            if request.scene_id:
                result = await db.execute(select(Scene).where(Scene.id == request.scene_id))
                sc = result.scalar_one_or_none()
                if sc:
                    sc.narration_audio = merged_url
                    await db.flush()
            return MergeResponse(merged_audio_url=merged_url)
            
    except Exception as e:
        logger.error(f"Pydub merge failed: {e}")
        
    # 3. 最终降级方案: 纯 Python 拼接
    try:
        from backend.app.utils.pure_python_audio import merge_mp3_pure_python
        
        file_paths = []
        for url in request.audio_urls:
            rel = url.lstrip("/")
            if rel.startswith("static/"):
                rel = rel[7:]
            abs_path = static_root / rel
            
            if abs_path.exists():
                file_paths.append(str(abs_path))
                
        silence_path = audio_service.output_dir / "silence_500ms.mp3"
        if not silence_path.exists():
            from backend.app.utils.silence_data import SILENCE_500MS_BASE64
            with open(silence_path, "wb") as f:
                f.write(base64.b64decode(SILENCE_500MS_BASE64))
                
        success = merge_mp3_pure_python(file_paths, str(silence_path), str(out_path))
        
        if success and out_path.exists() and out_path.stat().st_size > 0:
            merged_url = f"/static/audio/{out_name}"
            logger.info(f"Audio merged successfully (pure Python): {merged_url}")
            if request.scene_id:
                result = await db.execute(select(Scene).where(Scene.id == request.scene_id))
                sc = result.scalar_one_or_none()
                if sc:
                    sc.narration_audio = merged_url
                    await db.flush()
            return MergeResponse(merged_audio_url=merged_url)
            
    except Exception as e3:
        logger.error(f"All merge methods failed: {e3}")
        raise HTTPException(status_code=500, detail=f"音频合并失败: {e3}")
