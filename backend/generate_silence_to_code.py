import asyncio
import edge_tts
import base64
import os

async def generate_silence():
    # SSML generating 500ms silence
    ssml = '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="zh-CN"><break time="500ms"/></speak>'
    communicate = edge_tts.Communicate(ssml, "zh-CN-XiaoxiaoNeural")
    mp3_path = "backend/silence_500ms.mp3"
    await communicate.save(mp3_path)
    
    with open(mp3_path, "rb") as f:
        data = f.read()
        b64 = base64.b64encode(data).decode('utf-8')
    
    # Write to a python file
    with open("backend/app/utils/silence_data.py", "w") as f:
        f.write(f'SILENCE_500MS_BASE64 = "{b64}"\n')
    
    print(f"Silence data written to backend/app/utils/silence_data.py, length: {len(b64)}")
    
    # Clean up mp3
    if os.path.exists(mp3_path):
        os.remove(mp3_path)

if __name__ == "__main__":
    asyncio.run(generate_silence())
