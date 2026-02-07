export interface Character {
  id: number;
  script_id: number;
  name: string;
  alias: string | null;
  role_type: string | null;
  age: string | null;
  gender: string | null;
  occupation: string | null;
  appearance: string | null;
  personality: string | null;
  background: string | null;
  motivation: string | null;
  relationships: string | null;
  character_prompt: string | null;
  appearance_prompt: string | null;
  style_prompt: string | null;
  reference_image: string | null;
  generated_image: string | null;
  voice_id?: string;
  voice_name?: string;
  // 翻译缓存
  translations: Record<string, string> | null;
  sort_order: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Script {
  id: number;
  title: string;
  description: string | null;
  content: string | null;
  genre: string | null;
  style: string | null;
  total_chapters: number;
  generation_config: Record<string, any> | null;
  created_at: string;
  updated_at: string;
  // 新结构：章节列表
  chapters: Chapter[];
  // 保留：直接的分镜列表（兼容）
  scenes: Scene[];
  characters: Character[];
}

export interface ScriptListItem {
  id: number;
  title: string;
  description: string | null;
  genre: string | null;
  total_chapters: number;
  created_at: string;
  updated_at: string;
  scene_count: number;
  character_count: number;
}

export interface FramePrompts {
  start_frame: string;
  end_frame: string;
}

export interface DialogueItem {
  type?: string;  // 类型：narration（旁白）、inner_monologue（内心独白）、dialogue（角色台词）
  character: string;
  line: string;
  timestamp?: number;  // 时间戳（秒），用于排序
  audio_url?: string;
}

export interface EnvironmentInfo {
  location?: string;
  time?: string;
  weather?: string;
  lighting?: string;
  atmosphere?: string;
  description?: string;
  image_url?: string;
}

export interface KeyItemInfo {
  name: string;
  description?: string;
  significance?: string;
  prompt?: string;
}

export interface Scene {
  id: number;
  script_id: number | null;
  episode_id: number | null;  // 新增：关联情节
  chapter: number | null;  // 兼容旧数据
  scene_number: number | null;
  sort_order: number;  // 新增：排序
  title: string | null;
  content: string | null;
  duration: number | null;
  mood: string | null;
  start_frame_prompt: string | null;
  end_frame_prompt: string | null;
  // 各模型的首尾帧提示词：{ "flux": { "start_frame": "...", "end_frame": "..." } }
  image_prompts: Record<string, FramePrompts> | null;
  video_prompt: string | null;
  video_prompts: Record<string, string> | null;
  // 台词列表：[{character: "角色名", line: "台词内容"}]
  dialogues: DialogueItem[] | null;
  // 环境信息
  environment: EnvironmentInfo | null;
  // 关键物品
  key_items: KeyItemInfo[] | null;
  // 环境和物品提示词
  environment_prompt: string | null;
  items_prompt: string | null;
  // 翻译缓存：{ "flux-start": "中文...", "video-main": "..." }
  translations: Record<string, string> | null;
  start_frame_preview: string | null;
  end_frame_preview: string | null;
  video_url?: string | null;
  // 配音 URL
  narration_audio: string | null;
  created_at: string;
  updated_at: string;
}

// ==================== 章节和情节 ====================

export interface Episode {
  id: number;
  chapter_id: number;
  episode_number: number;
  title: string | null;
  description: string | null;
  mood: string | null;
  inner_monologue: string | null;
  dialogues: DialogueItem[] | null;
  sort_order: number;
  created_at: string;
  updated_at: string;
  scenes: Scene[];
}

export interface Chapter {
  id: number;
  script_id: number;
  chapter_number: number;
  title: string | null;
  summary: string | null;
  sort_order: number;
  created_at: string;
  updated_at: string;
  episodes: Episode[];
}

export interface FewShotExample {
  input: string;
  output: string;
}

export interface PromptGenerator {
  id: number;
  name: string;
  model_type: string;
  prompt_type: string;
  target_type: string;  // scene(分镜) | character(角色)
  system_prompt: string;
  user_prompt_template: string;
  few_shot_examples: FewShotExample[] | null;
  output_format: string | null;
  is_active: boolean;
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

export interface GenerateScriptRequest {
  description: string;
  title?: string;
  genre?: string;
  style?: string;
  chapters?: number;
  episodes_per_chapter?: number;
  scenes_per_episode?: number;
}

// 分步生成请求类型
export interface GenerateOutlineRequest {
  description: string;
  title?: string;
  genre?: string;
  style?: string;
  chapters?: number;
}

export interface GenerateChapterEpisodesRequest {
  episodes_count?: number;
}

export interface GenerateEpisodeScenesRequest {
  scenes_count?: number;
}

export interface ParseNovelRequest {
  content: string;
  title?: string;
  genre?: string;
  style?: string;
}

export interface ModelType {
  id: string;
  name: string;
  description: string;
}

export interface ModelTypesResponse {
  image_models: ModelType[];
  video_models: ModelType[];
  text_models: ModelType[];
  prompt_types: ModelType[];
  target_types: ModelType[];
}
