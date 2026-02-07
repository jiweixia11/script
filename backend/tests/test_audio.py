import asyncio
from backend.app.services.audio_service import audio_service
import os

async def test():
    print("Testing AudioService...")
    text = "这是一个测试音频，用于验证语音合成功能是否正常工作。"
    voice = "zh-CN-XiaoxiaoNeural"
    
    output_path = await audio_service.generate_audio(text, voice, filename="test_audio")
    
    if output_path:
        print(f"Success! Audio generated at: {output_path}")
        # Verify file exists
        full_path = os.path.join(os.getcwd(), output_path) # output_path is relative like "static/audio/..."
        # Actually my service returns "static/audio/..." relative to where? 
        # In service: self.output_dir = Path("static/audio")
        # return str(output_path) -> "static/audio/uuid.mp3"
        
        if os.path.exists(output_path):
             print(f"File verified at {output_path}")
        else:
             print(f"File NOT found at {output_path}")
    else:
        print("Failed to generate audio.")

if __name__ == "__main__":
    asyncio.run(test())
