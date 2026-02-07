# 台词提取功能说明

## 概述

台词提取功能已经重构，现在支持自动识别和分类三种类型的内容：
1. **旁白**（narration）：场景描述、环境描写、动作描写等非对话内容
2. **内心独白**（inner_monologue）：主角的第一人称内心活动
3. **角色台词**（dialogue）：角色之间的对话

所有内容会按照**时间戳顺序**在前端页面展示。

## 数据结构

### DialogueItem 扩展字段

```typescript
interface DialogueItem {
  type?: string;         // 类型：narration / inner_monologue / dialogue
  character: string;     // 角色名
  line: string;          // 内容文本
  timestamp?: number;    // 时间戳（秒），用于排序
  audio_url?: string;    // 音频URL
}
```

## 后端实现

### 1. LLM 提取逻辑 (`llm_service.py`)

`extract_dialogues()` 方法支持两种提取模式：

#### 模式 1：LLM 智能提取
使用 LLM 分析场景内容，自动识别和分类三种类型：
- 通过系统提示词指导 LLM 准确分类
- 自动分配时间戳（从0开始，每项递增0.1秒）
- 返回包含 type、character、line、timestamp 的结构化数据

#### 模式 2：正则表达式降级方案
当 LLM 不可用时，使用正则表达式提取：
- 识别 `【角色名】："台词"` 格式
- 识别以"我"开头的内心独白
- 其他内容作为旁白处理

### 2. API 路由 (`scenes.py`)

#### POST `/scenes/{scene_id}/extract-dialogues`
从场景内容中提取台词：
```python
# 1. 调用 LLM 提取所有内容
dialogues = await llm_service.extract_dialogues(scene.content)

# 2. 按时间戳排序
dialogues.sort(key=lambda x: x.get("timestamp", 0))

# 3. 保存到数据库
scene.dialogues = dialogues

# 4. 为旁白生成音频（只处理 type=narration 的内容）
narrations = [d for d in dialogues if d.get("type") == "narration"]
if narrations:
    narration_text = " ".join([d.get("line", "") for d in narrations])
    audio_path = await audio_service.generate_audio(narration_text, narrator_voice)
```

#### PUT `/scenes/{scene_id}/dialogues`
更新场景的台词列表（支持手动编辑）

#### DELETE `/scenes/{scene_id}/dialogues`
清空场景的台词列表

## 前端展示

### 视觉区分

前端使用不同的颜色和图标区分三种类型：

1. **旁白**（蓝色）
   - 背景：`bg-blue-900/20 border border-blue-800/30`
   - 图标：`FileText`（文档图标）
   - 标签：蓝色圆角标签显示"旁白"

2. **内心独白**（紫色）
   - 背景：`bg-purple-900/20 border border-purple-800/30`
   - 图标：`MessageSquare`（对话框图标）
   - 标签：紫色圆角标签显示"内心独白"
   - 文本：斜体显示

3. **角色台词**（绿色标签）
   - 背景：`bg-dark-800`（深色背景）
   - 图标：`User`（用户图标）
   - 标签：绿色圆角标签显示"台词"
   - 文本：用「」包裹

### 排序展示

所有内容按时间戳升序排列：
```typescript
[...scene.dialogues]
  .sort((a, b) => (a.timestamp || 0) - (b.timestamp || 0))
  .map((dialogue, index) => {
    // 渲染逻辑
  })
```

### 时间戳显示

每项内容右上角显示时间戳（如果存在）：
```typescript
{dialogue.timestamp !== undefined && (
  <span className="text-xs text-gray-600">
    {dialogue.timestamp.toFixed(1)}s
  </span>
)}
```

## 使用方法

### 1. 在场景编辑页面

1. 进入"台词提取"标签页
2. 确保场景内容已填写
3. 点击"提取台词"按钮
4. 系统自动分析并分类内容
5. 查看按时间顺序排列的旁白、内心独白和台词

### 2. 手动编辑

1. 点击"编辑模式"按钮
2. 添加/删除/修改台词项
3. 每个台词项可以设置：
   - 类型（narration/inner_monologue/dialogue）
   - 角色名
   - 内容文本
   - 时间戳（可选）
4. 点击"保存"按钮保存修改

### 3. 音频生成

- **旁白**：自动在提取时生成，使用旁白音色
- **内心独白**：使用主角音色生成
- **角色台词**：根据角色映射表选择对应音色生成

## 场景内容格式建议

为了获得最佳的提取效果，建议场景内容使用以下格式：

```text
深夜的街道空无一人，路灯投下昏黄的光影。

我走在回家的路上，心里想着今天发生的一切。这座城市总是这样，繁华与冷清只在一瞬之间。

突然，一个熟悉的身影出现在前方。

【陈伶】："是你？这么晚还在外面？"

我停下脚步，看着她惊讶的表情。

【主角】："是啊，刚加完班。你呢？"

【陈伶】："我也是，公司最近很忙。"

我们相视一笑，这座城市似乎不再那么冷清了。
```

这段内容会被自动识别为：
1. 旁白：`深夜的街道空无一人...`
2. 内心独白：`我走在回家的路上...`
3. 旁白：`突然，一个熟悉的身影...`
4. 角色台词：陈伶的对话
5. 旁白：`我停下脚步...`
6. 角色台词：主角的对话
7. 角色台词：陈伶的对话
8. 内心独白：`我们相视一笑...`

## 注意事项

1. **向后兼容**：旧数据中的 dialogues 字段如果没有 type 字段，会被默认为 "dialogue" 类型
2. **时间戳**：如果没有时间戳，默认为 0，按数组顺序排列
3. **音频生成**：只有带文本的项目才能生成音频
4. **字段验证**：后端 Pydantic 模型会验证数据格式

## 扩展建议

未来可以考虑以下扩展：
1. 支持更多内容类型（如画外音、特效音等）
2. 支持手动调整时间戳（拖拽排序）
3. 支持批量导入/导出台词
4. 支持台词翻译和多语言版本
5. 支持音频时长自动计算时间戳
