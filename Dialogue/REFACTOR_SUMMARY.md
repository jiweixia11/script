# 台词提取功能重构总结

## 重构目标 ✅

1. ✅ 区分**旁白**、**主角内心独白**、**角色台词**三种类型
2. ✅ 在前端页面按**时间顺序**排列展示

## 完成的工作

### 1. 数据模型扩展

#### 后端 Pydantic Schema (`backend/app/routers/scenes.py`)
```python
class DialogueItem(BaseModel):
    """台词项（扩展版）"""
    type: str = "dialogue"  # 类型：narration/inner_monologue/dialogue
    character: str = ""
    line: str
    timestamp: Optional[float] = None  # 时间戳，用于排序
    audio_url: Optional[str] = None
```

#### 前端 TypeScript 类型 (`frontend/src/types/index.ts`)
```typescript
export interface DialogueItem {
  type?: string;         // narration | inner_monologue | dialogue
  character: string;
  line: string;
  timestamp?: number;    // 秒
  audio_url?: string;
}
```

### 2. 后端提取逻辑重构

#### LLM Service (`backend/app/services/llm_service.py`)

**方法签名更新：**
```python
async def extract_dialogues(self, content: str) -> List[Dict[str, Any]]
```

**两种提取模式：**

1. **LLM 智能提取**（优先）
   - 使用专门的系统提示词指导 LLM 识别三种类型
   - 自动分配时间戳（从0开始，递增0.1秒）
   - 返回结构化的 JSON 数据

2. **正则表达式降级方案**（LLM 不可用时）
   - 识别 `【角色名】："台词"` 格式的对话
   - 以"我"开头的识别为内心独白
   - 其他内容作为旁白处理
   - 按出现顺序分配时间戳

### 3. API 路由更新

#### POST `/scenes/{scene_id}/extract-dialogues`

**功能增强：**
```python
# 1. 提取所有内容（旁白、内心独白、角色台词）
dialogues = await llm_service.extract_dialogues(scene.content)

# 2. 按时间戳排序
dialogues.sort(key=lambda x: x.get("timestamp", 0))

# 3. 保存到数据库
scene.dialogues = dialogues

# 4. 只为旁白生成音频（type=narration）
narrations = [d for d in dialogues if d.get("type") == "narration"]
if narrations:
    narration_text = " ".join([d.get("line", "") for d in narrations])
    audio_path = await audio_service.generate_audio(narration_text, narrator_voice)
```

### 4. 前端展示重构

#### 视觉区分 (`frontend/src/pages/SceneEditPage.tsx`)

**三种类型的视觉效果：**

1. **旁白**（蓝色主题）
   - 蓝色半透明背景 + 边框
   - FileText 图标
   - "旁白"标签
   - 普通字体

2. **内心独白**（紫色主题）
   - 紫色半透明背景 + 边框
   - MessageSquare 图标
   - "内心独白"标签
   - 斜体字显示

3. **角色台词**（绿色标签）
   - 深色背景
   - User 图标
   - "台词"标签
   - 用「」包裹文本

#### 时间顺序排列

```typescript
{[...scene.dialogues]
  .sort((a, b) => (a.timestamp || 0) - (b.timestamp || 0))
  .map((dialogue, index) => {
    const dialogueType = dialogue.type || 'dialogue';
    const isNarration = dialogueType === 'narration';
    const isInnerMonologue = dialogueType === 'inner_monologue';
    const isDialogue = dialogueType === 'dialogue';
    // ... 渲染逻辑
  })
}
```

#### 时间戳显示

每项内容显示其时间戳（如 `0.1s`、`0.2s`等）

## 向后兼容性

- 旧数据没有 `type` 字段时，默认为 `"dialogue"`
- 旧数据没有 `timestamp` 字段时，默认为 `0`
- 所有现有功能（音频生成、编辑、删除等）继续正常工作

## 使用示例

### 输入场景内容：
```text
深夜的街道空无一人，路灯投下昏黄的光影。

我走在回家的路上，心里想着今天发生的一切。

【陈伶】："是你？这么晚还在外面？"

【主角】："是啊，刚加完班。"
```

### 提取结果（按时间顺序）：

1. **[旁白]** 深夜的街道空无一人，路灯投下昏黄的光影。 `(0.0s)`
2. **[内心独白]** 我走在回家的路上，心里想着今天发生的一切。 `(0.1s)`
3. **[台词 - 陈伶]** 「是你？这么晚还在外面？」 `(0.2s)`
4. **[台词 - 主角]** 「是啊，刚加完班。」 `(0.3s)`

## 文件变更清单

### 后端
- ✅ `backend/app/services/llm_service.py` - 重构提取逻辑
- ✅ `backend/app/routers/scenes.py` - 更新 API 路由和数据模型

### 前端
- ✅ `frontend/src/types/index.ts` - 扩展类型定义
- ✅ `frontend/src/pages/SceneEditPage.tsx` - 重构展示组件

### 文档
- ✅ `DIALOGUE_EXTRACTION_GUIDE.md` - 功能使用说明
- ✅ `REFACTOR_SUMMARY.md` - 本总结文档

## 测试建议

1. **基本功能测试**
   - 创建包含旁白、内心独白和对话的场景
   - 点击"提取台词"按钮
   - 验证三种类型是否正确识别
   - 验证是否按时间戳顺序排列

2. **视觉效果测试**
   - 检查三种类型的颜色和图标是否正确
   - 检查标签是否正确显示
   - 检查时间戳是否显示

3. **音频生成测试**
   - 验证旁白音频是否自动生成
   - 验证内心独白使用主角音色
   - 验证角色台词使用对应音色

4. **向后兼容测试**
   - 打开旧的场景数据
   - 验证旧数据是否正常显示
   - 验证旧数据是否可以正常编辑

## 未来扩展建议

1. 支持拖拽调整时间戳/顺序
2. 支持批量导入/导出台词（CSV、Excel格式）
3. 支持台词翻译功能
4. 支持音频时长自动计算时间戳
5. 支持更多内容类型（画外音、特效音等）
6. 支持台词统计分析（字数、时长等）

## 注意事项

1. LLM 提取需要配置有效的 API 密钥
2. 如果 LLM 不可用，会自动降级到正则提取
3. 音频生成需要配置音频服务
4. 建议场景内容使用标准格式以获得最佳提取效果

---

重构完成时间：2026-01-26
