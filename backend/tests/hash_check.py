import hashlib
import re

# Mocking the dependencies
def infer_prosody(text: str):
    EMOTION_MAP = {
        "紧张": (1.20, +3, 1.0),
        # ... (full map not needed if we test assumptions)
    }
    
    speed, pitch, vol = 1.1, 0, 1.0
    style = None
    
    # Simplified logic from backend
    cleaned = re.sub(r"[\(（\[【][^\)）\]】]*[\)）\]】]", "", text).strip()
    return {"speed": speed, "pitch": pitch, "vol": vol, "cleaned": cleaned, "style": style}

def calculate_hash(scene_id, index, text, voice_id, speed, pitch, vol, style=""):
    cleaned = re.sub(r"[\(（\[【][^\)）\]】]*[\)）\]】]", "", text).strip()
    key = f"{scene_id}|{index}|{cleaned}|{voice_id}|{speed}|{pitch}|{vol}|{style}"
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]
    return digest, key

# Scene 33 Data
scene_id_33 = 33
index_33 = 0
text_33 = "我是陈伶，28岁实习编导，剧院地震里被砸中时，我以为一切都结束了。可醒来时，浑身裹着猩红的戏袍，在雷雨夜里深一脚浅一脚地跑，泥泞糊满裤腿，雨水顺着发梢流进眼睛，视线模糊得像蒙了层雾。我只记得要回家，这个身体的本能驱使着我推开那扇熟悉的木门。门推开时，我扶着门框喘着粗气，冰冷的雨水顺着戏袍下摆滴在地板上，晕开一个个深色的圆点。"
target_hash_33 = "4e6ab14e"

# Scene 32 Data
scene_id_32 = 32
index_32 = 2
text_32 = "【内心独白】陈母的声音带着哭腔几乎哀求，陈父打断她，声音里满是恐慌和狠戾。我听出了那股血腥的味道，昨晚他们杀了谁？我明明已经什么？浑身血液仿佛瞬间凝固，猩红戏袍的布料贴在皮肤上，像一层冰冷的血痂。原来他们通红的眼圈不是因为担心我，而是因为……他们手上沾了人命？而我的突然出现，让他们的秘密随时可能暴露？我攥紧拳头，指甲深深掐进掌心，恐惧像藤蔓一样缠上我的喉咙——接下来，他们会对我做什么？"
target_hash_32 = "76f694d3"

# Voices to test
voices = [
    "female-chengshu",
    "zh-CN-XiaoxiaoNeural",
    "zh-CN-XiaoyiNeural",
    "zh-CN-XiaomengNeural",
    "male-qn-qingse"
]

# Params to test
# We don't know exact params because LLM might have analyzed emotion
# But we can try default (speed=1.1, pitch=0, vol=1.0) 
# Or "紧张" (speed=1.2, pitch=3, vol=1.0)
param_sets = [
    {"speed": 1.1, "pitch": 0, "vol": 1.0, "style": None}, # Default infer_prosody
    {"speed": 1.2, "pitch": 3, "vol": 1.0, "style": "fearful"}, # 紧张/Fearful
    {"speed": 1.2, "pitch": 3, "vol": 1.0, "style": None}, # 紧张 without style
    {"speed": 1.18, "pitch": 3, "vol": 0.9, "style": "fearful"}, # 恐惧
]

print("--- Scene 33 Matches ---")
for voice in voices:
    for params in param_sets:
        h, key = calculate_hash(scene_id_33, index_33, text_33, voice, params["speed"], params["pitch"], params["vol"], params["style"] or "")
        if h == target_hash_33:
            print(f"MATCH! Voice: {voice}, Params: {params}")

print("\n--- Scene 32 Matches ---")
for voice in voices:
    for params in param_sets:
        h, key = calculate_hash(scene_id_32, index_32, text_32, voice, params["speed"], params["pitch"], params["vol"], params["style"] or "")
        if h == target_hash_32:
            print(f"MATCH! Voice: {voice}, Params: {params}")
