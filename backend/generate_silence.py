import asyncio
import edge_tts
import base64

async def generate_silence():
    # SSML generating 500ms silence
    ssml = '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="zh-CN"><break time="500ms"/></speak>'
    communicate = edge_tts.Communicate(ssml, "zh-CN-XiaoxiaoNeural")
    await communicate.save("backend/silence_500ms.mp3")
    
    with open("backend/silence_500ms.mp3", "rb") as f:
        data = f.read()
        b64 = base64.b64encode(data).decode('utf-8')
        print(f"Base64 length: {len(b64)}")
        print("BASE64_START")
        print(b64)
        print("BASE64_END")

if __name__ == "__main__":
    asyncio.run(generate_silence())
