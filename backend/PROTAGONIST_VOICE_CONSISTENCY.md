# 主角独白音色一致性保证

## 问题描述

需要保证同一部小说下主角每个独白的音色是一致的。

## 解决方案

### 1. 识别主角

系统会通过以下方式识别主角：
- 优先查找 `role_type` 包含"主"或等于 "protagonist" 的角色
- 如果没有明确标记主角，则使用第一个角色作为主角

### 2. 主角音色分配

在生成音频时：
1. 为所有角色分配音色（包括主角）
2. 保存主角的音色ID，用于后续的独白生成

### 3. 独白识别

系统通过以下特征识别主角的独白：
- **角色名匹配**：台词中的 `character` 字段是主角的名字或别名
- **文本特征**：
  - 文本以"我"开头
  - 包含"内心"、"独白"、"心想"、"想到"等关键词

### 4. 音色使用规则

- **主角独白**：使用主角的音色（`protagonist.voice_id`）
- **主角对话**：使用主角的音色（`protagonist.voice_id`）
- **其他角色台词**：使用对应角色的音色
- **场景描述/旁白**：使用旁白音色（`narrator_voice`）

## 代码实现

### 批量生成音频（`generate_audio_sse`）

```python
# 1. 识别主角
protagonist = None
for char in script.characters:
    role_type_lower = (char.role_type or "").lower()
    if "主" in role_type_lower or role_type_lower == "protagonist":
        protagonist = char

# 2. 获取主角音色
if protagonist and protagonist.voice_id:
    protagonist_voice_id = protagonist.voice_id

# 3. 生成台词音频时判断
for dialogue in dialogues:
    char_name = dialogue.get("character")
    text = dialogue.get("line")
    
    # 判断是否是主角的独白
    is_protagonist_monologue = False
    if protagonist and protagonist_voice_id:
        if char_name == protagonist.name:
            text_trimmed = text.strip()
            if (text_trimmed.startswith("我") or 
                "内心" in text or 
                "独白" in text):
                is_protagonist_monologue = True
    
    # 使用主角音色
    if is_protagonist_monologue:
        voice_id = protagonist_voice_id
    else:
        voice_id = char_map.get(char_name, narrator_voice)
```

### 单独生成台词音频（`/audio/dialogue`）

```python
# 1. 查找主角
protagonist_result = await db.execute(
    select(Character).where(
        Character.script_id == scene.script_id,
        (Character.role_type.contains("主")) | (Character.role_type == "protagonist")
    )
)
protagonist = protagonist_result.scalar_one_or_none()

# 2. 检查是否是主角的独白
if protagonist and protagonist.voice_id:
    text_trimmed = request.text.strip()
    if (text_trimmed.startswith("我") or 
        "内心" in request.text or 
        "独白" in request.text):
        voice_id = protagonist.voice_id
```

## 使用建议

### 1. 确保角色正确标记

在创建角色时，确保主角的 `role_type` 字段设置为：
- "主角"
- "protagonist"
- 或包含"主"的字符串

### 2. 独白格式

主角的独白建议使用以下格式：
- 以"我"开头：`"我心想..."`、`"我想到..."`、`"我感到..."`
- 明确标注：`"（内心独白）..."`
- 角色名匹配：确保 `character` 字段是主角的名字

### 3. 验证音色一致性

生成音频后，可以：
1. 检查主角角色的 `voice_id` 是否已设置
2. 检查所有主角独白的音频是否使用相同的音色
3. 如果发现不一致，可以重新生成音频

## 注意事项

1. **主角识别**：如果剧本中没有明确标记主角，系统会使用第一个角色作为主角
2. **独白识别**：系统通过文本特征识别独白，如果独白格式不标准，可能无法正确识别
3. **音色分配**：主角的音色在角色创建或批量生成音频时分配，确保在整个剧本中保持一致
4. **兼容性**：对于已存在的音频，如果主角音色发生变化，需要重新生成音频才能生效

## 测试建议

1. **创建角色**：创建一个标记为"主角"的角色
2. **生成独白**：生成包含主角独白的场景
3. **生成音频**：批量生成音频，检查主角独白是否使用主角音色
4. **验证一致性**：检查所有主角独白的音频文件，确认音色一致
