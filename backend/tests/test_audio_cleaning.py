import unittest
import re

EMOTION_MAP = {
    "急促": (1.15, +2, 1.0),
    "焦虑": (1.15, +2, 1.0),
    "紧张": (1.12, +2, 1.0),
    "愤怒": (1.10, +3, 1.1),
    "激动": (1.08, +2, 1.05),
    "沉稳": (0.95, -2, 1.0),
    "低沉": (0.92, -2, 1.0),
    "严肃": (0.95, -1, 1.0),
    "悲伤": (0.90, -2, 0.95),
    "低语": (0.90, -1, 0.9),
    "温柔": (1.0, +1, 1.0),
    "平静": (1.0, 0, 1.0),
}

def parse_emotion(text: str):
    # Support both half-width and full-width parentheses
    # 匹配括号内容：\(([^)]+)\) | \（([^）]+)\）
    # 使用非贪婪匹配以支持多个括号
    matches = re.findall(r"[\(（]([^\)）]+)[\)）]", text)
    
    speed, pitch, vol = 1.0, 0, 1.0
    for m in matches:
        for k, (s, p, v) in EMOTION_MAP.items():
            if k in m:
                speed, pitch, vol = s, p, v
                break
    
    # 清理括号及其内容
    cleaned = re.sub(r"[\(（][^\)）]*[\)）]", "", text).strip()
    return {"speed": speed, "pitch": pitch, "vol": vol, "cleaned": cleaned}

class TestAudioCleaning(unittest.TestCase):
    def test_basic_cleaning(self):
        text = "（内心独白）你好世界"
        result = parse_emotion(text)
        self.assertEqual(result["cleaned"], "你好世界")
        
    def test_full_width_brackets(self):
        text = "（内心独白，声音沙哑颤抖）头……要炸了……这哪？"
        result = parse_emotion(text)
        self.assertEqual(result["cleaned"], "头……要炸了……这哪？")
        
    def test_mixed_brackets(self):
        text = "(低语)快跑！（大声）别回头！"
        result = parse_emotion(text)
        self.assertEqual(result["cleaned"], "快跑！别回头！")
        
    def test_emotion_extraction(self):
        text = "（愤怒）给我滚出去！"
        result = parse_emotion(text)
        self.assertEqual(result["speed"], 1.10)
        self.assertEqual(result["pitch"], 3)
        self.assertEqual(result["cleaned"], "给我滚出去！")

if __name__ == '__main__':
    unittest.main()
