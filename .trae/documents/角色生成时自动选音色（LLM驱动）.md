## 背景与问题
- 需求：在生成角色描述（调用 Flux 角色生成器）时，同时自动为角色选择最合适的音色并保存，用户可后续手动修改。
- 现状：创建角色时会分配音色，但部分工作流在生成角色提示词时没有确保音色同步生成；且当前选择策略为启发式（规则），未显式调用大模型进行选择。

## 方案概述
- 将“自动选音色”明确纳入生成角色提示词的流程：在生成完角色提示词后，如果角色没有音色，则调用一次大模型根据角色信息从可用音色列表中选择最合适的音色，并保存到角色。
- 选择策略：优先使用 LLM 智能选择，失败时回退到现有启发式 `assign_voice`。

## 后端改动
- 在 [audio_service.py](file:///Users/bytedance/Downloads/codeproject-main%202/backend/app/services/audio_service.py) 增加方法：`select_voice_with_llm(gender, age, role_type, personality, name) -> Optional[str]`
  - 构造角色信息摘要（名称/性别/年龄/类型/外貌/性格）。
  - 从 `get_recommended_voices()` 获取完整音色列表（EdgeTTS + MiniMax），仅提供 `id`、`name`、`gender` 给 LLM 参考。
  - 交给 `llm_service`，明确要求只返回其中一个 `voice_id`（可用 JSON 或纯文本）。
  - 返回选中的 `voice_id`，若解析失败返回 `None`。
- 更新 [characters.py](file:///Users/bytedance/Downloads/codeproject-main%202/backend/app/routers/characters.py#L211-L256) 中 `generate_character_prompt`：
  - 在生成提示词后，若 `character.voice_id` 为空：先尝试 `select_voice_with_llm(...)`；若为空再回退 `assign_voice(...)`。
  - 同步写入 `voice_id`、`voice_name`。
- 更新 [characters.py](file:///Users/bytedance/Downloads/codeproject-main%202/backend/app/routers/characters.py#L259-L309) 中批量生成端点，沿用同样逻辑。
- 可选：在 `create_character` 保持现有启发式，若角色信息较完整也可先尝试 LLM 选择，失败时回退。

## 前端改动
- 在 [CharactersPage.tsx](file:///Users/bytedance/Downloads/codeproject-main%202/frontend/src/pages/CharactersPage.tsx#L168-L199) 的 `handleGeneratePrompt`：
  - 无需额外参数；后端返回的 `voice_id`/`voice_name` 将被合并到角色对象，前端按现有逻辑显示。
- 确认页面卡片已显示音色（已存在：音色徽标/下拉/试听按钮），批量生成后调用 `loadData` 刷新即可。

## 验证与回归
- 单个角色：点击“生成提示词”，检查角色卡片出现 `音色: {voice_name}`；点击“试听”能播放（MiniMax 需 API Key）。
- 批量生成：对整部剧本批量生成提示词后，角色列表刷新应均带有音色。
- 回退验证：移除/缺失 LLM 时，启发式仍能分配合理音色（默认男女声）。

## 兼容与回退
- 若 `MINIMAX_API_KEY` 未配置：仍可选择 EdgeTTS 音色；MiniMax 仅在试听/生成音频时需要 Key。
- LLM 选择失败（解析异常或超时）：自动回退到启发式以保证成功率。

## 风险与注意事项
- 明确提示 LLM 只能从提供的 `voice_id` 列表中选择，避免返回无效值。
- 解析返回格式需稳健；建议优先 JSON（如 `{"voice_id":"xxx"}`），并兼容纯文本返回。
- 不在日志中泄露任何密钥；仅记录选择结果（角色名/voice_id）。

## 交付项
- 新增 LLM 选音色方法、集成到生成提示词的流程（单个与批量）。
- 保持现有前端交互不变，自动展示选中的音色。
- 完整自测与日志验证。