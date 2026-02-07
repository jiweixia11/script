# 台词格式统一修复说明

## 问题描述

在剧本创建时，分镜中的台词格式与点击"提取台词"按钮后的格式不一致：

- **点击提取台词按钮**：返回包含 `type`、`character`、`line`、`timestamp` 的完整结构
- **剧本创建时生成的台词**：只包含 `character`、`line`、`speed`、`tone`，缺少 `type` 和 `timestamp`

这导致前端无法正确识别旁白、内心独白和角色台词的类型。

## 解决方案

统一所有剧本创建流程中的台词提取逻辑，确保都使用 `llm_service.extract_dialogues()` 方法，返回一致的数据格式：

```json
[
  {
    "type": "narration | inner_monologue | dialogue",
    "character": "角色名",
    "line": "内容文本",
    "timestamp": 0.0
  }
]
```

## 修改的文件

### `backend/app/routers/scripts.py`

#### 1. 添加必要的导入
```python
from sqlalchemy.orm.attributes import flag_modified
```

#### 2. 修改 `generate_episode_scenes()`（为情节生成分镜）
- 在创建 Scene 对象后立即 `flush`
- 使用 `extract_dialogues()` 重新提取台词
- 如果提取失败，回退到使用原始台词

#### 3. 修改 `generate_script()`（一次性生成完整剧本）
- 在创建每个 Scene 后调用 `extract_dialogues()`
- 确保台词格式统一

#### 4. 修改 `parse_novel()`（小说解析）
- 在创建每个 Scene 后调用 `extract_dialogues()`
- 确保台词格式统一

#### 5. 修改 `continue_parse_novel()`（继续解析小说）
- 在创建每个 Scene 后调用 `extract_dialogues()`
- 确保台词格式统一

## 实现逻辑

所有修改都遵循以下模式：

```python
# 创建场景对象（先不设置dialogues）
scene_content = scene_data.get("content") or ""
scene = Scene(
    script_id=script.id,
    episode_id=episode.id,
    scene_number=scene_data.get("scene_number") or (scene_order + 1),
    title=scene_data.get("title") or f"分镜 {scene_order + 1}",
    content=scene_content,
    mood=scene_data.get("mood") or "neutral",
    duration=scene_data.get("duration") or 30,
    sort_order=scene_order
)
db.add(scene)
await db.flush()  # 先flush以获取scene.id

# 使用extract_dialogues提取台词，确保格式一致
if scene_content:
    try:
        dialogues = await llm_service.extract_dialogues(scene_content)
        if dialogues:
            scene.dialogues = dialogues
            flag_modified(scene, "dialogues")
    except Exception as e:
        logging.warning(f"提取分镜台词失败，使用原始台词: {str(e)}")
        # 如果提取失败，使用原始dialogues（如果有）
        if scene_data.get("dialogues"):
            scene.dialogues = scene_data.get("dialogues")
            flag_modified(scene, "dialogues")

scene_order += 1
```

## 优点

1. **格式统一**：所有场景的台词都包含 `type`、`character`、`line`、`timestamp` 字段
2. **类型识别**：前端可以正确识别和显示旁白、内心独白、角色台词
3. **降级支持**：如果 LLM 提取失败，会自动回退到使用原始台词
4. **时间戳支持**：所有台词都有时间戳，支持按时间排序

## 台词类型说明

- **narration（旁白）**：场景描述、环境描写、动作描写
  - `character` 字段为 "旁白"
  - 前端用蓝色背景显示
  
- **inner_monologue（内心独白）**：主角的第一人称内心活动
  - `character` 字段为 "主角" 或实际主角名
  - 前端用紫色背景、斜体显示
  
- **dialogue（角色台词）**：角色之间的对话
  - `character` 字段为具体角色名
  - 前端用深色背景、绿色标签显示

## 测试验证

### 测试步骤

1. **创建新剧本**（任意方式）：
   - 生成大纲 → 生成情节 → 生成分镜
   - 一次性生成完整剧本
   - 小说解析

2. **检查台词格式**：
   - 进入任意分镜的"台词提取"标签页
   - 查看台词列表是否包含类型标识（旁白/内心独白/台词）
   - 查看是否有时间戳显示

3. **对比验证**：
   - 点击"提取台词"按钮重新提取
   - 确认格式保持一致，没有重复或缺失

### 预期结果

- 所有台词都应该有类型标识
- 所有台词都应该有时间戳
- 旁白、内心独白、角色台词应该用不同颜色区分
- 按时间戳顺序排列

## 注意事项

1. **性能影响**：每个场景创建时都会调用一次 LLM 提取台词，可能会增加创建时间
2. **API 调用**：如果场景数量多，会产生更多的 LLM API 调用
3. **错误处理**：如果 LLM 服务不可用，会回退到正则表达式提取或使用原始台词
4. **兼容性**：旧数据中的 dialogues 如果没有 `type` 字段，会被默认为 "dialogue" 类型

## 后续优化建议

1. **批量提取**：考虑将多个场景的台词提取合并为一次 LLM 调用，减少 API 请求
2. **缓存机制**：如果场景内容未变化，可以跳过重新提取
3. **异步处理**：在剧本创建完成后，在后台异步提取台词
4. **配置开关**：添加配置项，允许用户选择是否在创建时自动提取台词

## 相关文档

- `DIALOGUE_EXTRACTION_GUIDE.md` - 台词提取功能完整说明
- `backend/app/services/llm_service.py:2196` - `extract_dialogues()` 实现
- `backend/app/routers/scenes.py:513` - 手动提取台词接口
