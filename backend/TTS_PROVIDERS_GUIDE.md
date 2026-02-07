# TTS 服务提供商集成指南

本文档说明如何添加其他支持情感表达的 TTS 服务，以生成更具感情色彩的音频。

## 当前支持的 TTS 服务

1. **Edge TTS** (默认) - 微软免费 TTS，支持 SSML 情感风格
2. **MiniMax TTS** - 支持情感参数（speed, vol, pitch）

## 推荐的支持情感的 TTS 服务

### 1. 百度语音合成 (推荐)

**优势：**
- 支持情感参数（per, spd, pit, vol）
- 情感类型：0-正常女声, 1-正常男声, 2-情感男声, 3-情感女声, 4-情感儿童声
- 音色丰富，质量较高
- 有免费额度

**集成步骤：**
1. 在百度智能云注册账号并创建应用
2. 获取 API Key 和 Secret Key
3. 在 `.env` 文件中配置：
   ```
   TTS_PROVIDER=baidu
   BAIDU_TTS_API_KEY=your_api_key
   BAIDU_TTS_SECRET_KEY=your_secret_key
   BAIDU_TTS_APP_ID=your_app_id
   ```

### 2. 阿里云语音合成

**优势：**
- 支持情感参数（emotion）
- 情感类型：happy, sad, angry, fearful, surprised, disgusted
- 音色多样，质量高

**集成步骤：**
1. 在阿里云注册账号并开通语音合成服务
2. 获取 AccessKey ID 和 AccessKey Secret
3. 在 `.env` 文件中配置：
   ```
   TTS_PROVIDER=aliyun
   ALIYUN_TTS_ACCESS_KEY_ID=your_access_key_id
   ALIYUN_TTS_ACCESS_KEY_SECRET=your_access_key_secret
   ALIYUN_TTS_APP_KEY=your_app_key
   ```

### 3. 腾讯云语音合成

**优势：**
- 支持情感参数（emotion）
- 情感类型：happy, sad, angry, fearful
- 音色丰富

**集成步骤：**
1. 在腾讯云注册账号并开通语音合成服务
2. 获取 SecretId 和 SecretKey
3. 在 `.env` 文件中配置：
   ```
   TTS_PROVIDER=tencent
   TENCENT_TTS_SECRET_ID=your_secret_id
   TENCENT_TTS_SECRET_KEY=your_secret_key
   TENCENT_TTS_APP_ID=your_app_id
   ```

### 4. 讯飞语音合成

**优势：**
- 支持情感参数（emotion）
- 情感类型丰富
- 音色质量高

## 如何添加新的 TTS 服务

### 步骤 1: 在 `audio_service.py` 中添加新的生成方法

```python
async def _generate_baidu_tts(
    self, 
    text: str, 
    voice_id: str, 
    output_path: Path, 
    speed: float, 
    vol: float, 
    pitch: int,
    emotion: str = "normal"
) -> bool:
    """调用百度 TTS API 生成音频"""
    if not settings.BAIDU_TTS_API_KEY or not settings.BAIDU_TTS_SECRET_KEY:
        logger.error("百度 TTS API key 未配置")
        return False
    
    # 获取 access_token
    token_url = "https://aip.baidubce.com/oauth/2.0/token"
    token_params = {
        "grant_type": "client_credentials",
        "client_id": settings.BAIDU_TTS_API_KEY,
        "client_secret": settings.BAIDU_TTS_SECRET_KEY
    }
    
    try:
        token_resp = requests.post(token_url, params=token_params)
        token_data = token_resp.json()
        access_token = token_data.get("access_token")
        
        if not access_token:
            logger.error(f"获取百度 access_token 失败: {token_data}")
            return False
        
        # 调用 TTS API
        tts_url = "https://tsn.baidu.com/text2audio"
        
        # 情感映射
        emotion_map = {
            "angry": "3",  # 情感女声
            "cheerful": "3",
            "sad": "3",
            "fearful": "3",
            "serious": "1",  # 正常男声
            "gentle": "0",  # 正常女声
        }
        per = emotion_map.get(emotion, "1")
        
        # 语速映射 (0.5-2.0 -> 0-15)
        spd = int((speed - 0.5) * 10)
        spd = max(0, min(15, spd))
        
        # 音调映射 (-10~10 -> -15~15)
        pit = int(pitch * 1.5)
        pit = max(-15, min(15, pit))
        
        # 音量映射 (0.5-1.5 -> 0-15)
        vol_param = int((vol - 0.5) * 15)
        vol_param = max(0, min(15, vol_param))
        
        tts_params = {
            "tex": text,
            "tok": access_token,
            "cuid": "script_generator",
            "ctp": "1",
            "lan": "zh",
            "per": per,
            "spd": spd,
            "pit": pit,
            "vol": vol_param,
        }
        
        response = requests.post(tts_url, params=tts_params)
        
        if response.headers.get("Content-Type") == "application/json":
            error_data = response.json()
            logger.error(f"百度 TTS API 错误: {error_data}")
            return False
        
        # 保存音频文件
        with open(output_path, "wb") as f:
            f.write(response.content)
        
        return True
        
    except Exception as e:
        logger.error(f"百度 TTS 生成失败: {e}")
        return False
```

### 步骤 2: 在 `generate_audio` 方法中添加新服务的调用逻辑

```python
async def generate_audio(self, text: str, voice: str, ...):
    # ... 现有代码 ...
    
    # 根据 TTS_PROVIDER 选择服务
    if settings.TTS_PROVIDER == "baidu" and settings.BAIDU_TTS_API_KEY:
        success = await self._generate_baidu_tts(
            text, voice, output_path, speed, vol, pitch, style
        )
        if success:
            return str(output_path)
        # 失败时回退到 Edge TTS
        logger.warning("百度 TTS 失败，回退到 Edge TTS")
    
    # Edge TTS 作为默认或回退方案
    # ... 现有 Edge TTS 代码 ...
```

### 步骤 3: 更新配置文件

在 `config.py` 中添加新服务的配置项。

### 步骤 4: 更新依赖

如果新服务需要额外的 Python 包，在 `requirements.txt` 中添加。

## 情感参数映射表

不同 TTS 服务的情感参数名称和取值范围不同，需要统一映射：

| 内部风格 | Edge TTS | 百度 TTS | 阿里云 TTS | 腾讯云 TTS |
|---------|----------|----------|------------|------------|
| angry | angry | per=3 | emotion=angry | emotion=angry |
| cheerful | cheerful | per=3 | emotion=happy | emotion=happy |
| sad | sad | per=3 | emotion=sad | emotion=sad |
| fearful | fearful | per=3 | emotion=fearful | emotion=fearful |
| gentle | gentle | per=0 | emotion=gentle | emotion=gentle |
| serious | serious | per=1 | emotion=serious | emotion=serious |

## 测试新服务

添加新服务后，建议：
1. 测试各种情感风格的生成效果
2. 测试语速、音调、音量的调节
3. 对比不同服务的音质和情感表达效果
4. 根据实际效果调整参数映射

## 注意事项

1. **API 密钥安全**：不要在代码中硬编码 API 密钥，使用环境变量
2. **错误处理**：新服务失败时应有回退机制（如回退到 Edge TTS）
3. **成本控制**：注意各服务的计费方式，避免产生意外费用
4. **速率限制**：注意各服务的 API 调用频率限制
5. **音质对比**：不同服务的音质和情感表达效果可能不同，需要实际测试
