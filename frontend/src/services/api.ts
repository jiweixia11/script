import axios from 'axios';
import type { 
  Script, 
  ScriptListItem, 
  Chapter,
  Episode,
  Scene, 
  Character,
  PromptGenerator, 
  GenerateScriptRequest,
  GenerateOutlineRequest,
  GenerateChapterEpisodesRequest,
  GenerateEpisodeScenesRequest,
  ModelTypesResponse 
} from '../types';

const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

// 轻量重试：GET 请求遭遇网络中断时重试一次
api.interceptors.response.use(
  (res) => {
    const h = (res.headers || {}) as Record<string, string>;
    const raw = h['x-missing-character-images'] || h['X-Missing-Character-Images'];
    if (raw && raw.trim()) {
      const names = raw.split(',').map(s => s.trim()).filter(Boolean);
      if (names.length > 0) {
        const msg = `台词提及的角色缺少参考图：${names.join('、')}。\n请到“角色”页面生成或上传参考图后再试。`;
        try {
          if (typeof window !== 'undefined') {
            window.alert(msg);
          } else {
            console.warn(msg);
          }
        } catch {
          console.warn(msg);
        }
        (res.data as any).__missing_character_images = names;
      }
    }
    return res;
  },
  async (error) => {
    const cfg = error?.config || {};
    const isGet = (cfg.method || 'get').toLowerCase() === 'get';
    const tried = cfg.__retried === true;
    const code = error?.code || '';
    const abortLike = code.includes('ERR_ABORTED') || code.includes('ERR_CANCELED');
    const emptyResp = code.includes('ERR_EMPTY_RESPONSE');
    const refused = code.includes('ECONNREFUSED');
    if (isGet && !tried && (abortLike || emptyResp || refused)) {
      cfg.__retried = true;
      await new Promise((r) => setTimeout(r, 400));
      return api.request(cfg);
    }
    return Promise.reject(error);
  }
);

// ==================== 剧本 API ====================

export const scriptApi = {
  // 获取剧本列表
  list: async (skip = 0, limit = 20): Promise<ScriptListItem[]> => {
    const response = await api.get(`/scripts/?skip=${skip}&limit=${limit}`);
    return response.data;
  },

  // 获取单个剧本
  get: async (id: number): Promise<Script> => {
    const response = await api.get(`/scripts/${id}`);
    return response.data;
  },

  // 创建剧本
  create: async (data: { title: string; description?: string }): Promise<Script> => {
    const response = await api.post('/scripts/', data);
    return response.data;
  },

  // 生成剧本（一次性生成所有内容）
  generate: async (data: GenerateScriptRequest): Promise<Script> => {
    const response = await api.post('/scripts/generate', data);
    try {
      const script = response.data as any;
      if (script?.id) {
        const characters = await characterApi.listByScript(script.id);
        script.__characters = characters;
        if (typeof window !== 'undefined') {
          window.dispatchEvent(new CustomEvent('characters:updated', { detail: { scriptId: script.id, characters } }));
        }
      }
    } catch {}
    return response.data;
  },

  // 分步生成 - 第一步：生成大纲
  generateOutline: async (data: GenerateOutlineRequest): Promise<Script> => {
    const response = await api.post('/scripts/generate-outline', data);
    return response.data;
  },

  // 小说解析 - 将小说内容解析为剧本结构
  parseNovel: async (data: { content: string; title?: string; genre?: string; style?: string }): Promise<Script> => {
    const response = await api.post('/scripts/parse-novel', data);
    try {
      const script = response.data as any;
      if (script?.id) {
        const characters = await characterApi.listByScript(script.id);
        script.__characters = characters;
        if (typeof window !== 'undefined') {
          window.dispatchEvent(new CustomEvent('characters:updated', { detail: { scriptId: script.id, characters } }));
        }
      }
    } catch {}
    return response.data;
  },

  // 继续解析小说 - 在现有剧本中添加新章节
  continueParseNovel: async (scriptId: number, data: { content: string; start_chapter_number?: number }): Promise<{ new_chapters: any[]; new_characters: any[] }> => {
    const response = await api.post(`/scripts/${scriptId}/continue-parse`, data);
    try {
      const characters = await characterApi.listByScript(scriptId);
      const payload = response.data as any;
      payload.__characters = characters;
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('characters:updated', { detail: { scriptId, characters } }));
      }
    } catch {}
    return response.data;
  },

  // 分步生成 - 第二步：为章节生成情节
  generateChapterEpisodes: async (
    scriptId: number, 
    chapterId: number, 
    data: GenerateChapterEpisodesRequest = {}
  ): Promise<Chapter> => {
    const response = await api.post(
      `/scripts/${scriptId}/chapters/${chapterId}/generate-episodes`, 
      data
    );
    try {
      const characters = await characterApi.listByScript(scriptId);
      const chapter = response.data as any;
      chapter.__characters = characters;
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('characters:updated', { detail: { scriptId, characters } }));
      }
    } catch {}
    return response.data;
  },

  // 分步生成 - 第三步：为情节生成分镜
  generateEpisodeScenes: async (
    scriptId: number, 
    episodeId: number, 
    data: GenerateEpisodeScenesRequest = {}
  ): Promise<Episode> => {
    const response = await api.post(
      `/scripts/${scriptId}/episodes/${episodeId}/generate-scenes`, 
      data
    );
    try {
      const characters = await characterApi.listByScript(scriptId);
      const episode = response.data as any;
      episode.__characters = characters;
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('characters:updated', { detail: { scriptId, characters } }));
      }
    } catch {}
    return response.data;
  },

  // 更新剧本
  update: async (id: number, data: Partial<Script>): Promise<Script> => {
    const response = await api.put(`/scripts/${id}`, data);
    return response.data;
  },

  // 删除剧本
  delete: async (id: number): Promise<void> => {
    await api.delete(`/scripts/${id}`);
  },

  // 自动化扩写与生成
  automate: async (id: number): Promise<{ success: boolean; message: string; scenes_processed: number }> => {
    const response = await api.post(`/scripts/${id}/automate`);
    return response.data;
  },
};

// ==================== 章节 API ====================

export const chapterApi = {
  // 获取剧本的章节列表
  listByScript: async (scriptId: number): Promise<Chapter[]> => {
    const response = await api.get(`/chapters/script/${scriptId}`);
    return response.data;
  },

  // 获取单个章节
  get: async (id: number): Promise<Chapter> => {
    const response = await api.get(`/chapters/${id}`);
    return response.data;
  },

  // 创建章节
  create: async (scriptId: number, data: Partial<Chapter>): Promise<Chapter> => {
    const response = await api.post(`/chapters/script/${scriptId}`, data);
    return response.data;
  },

  // 更新章节
  update: async (id: number, data: Partial<Chapter>): Promise<Chapter> => {
    const response = await api.put(`/chapters/${id}`, data);
    return response.data;
  },

  // 删除章节
  delete: async (id: number): Promise<void> => {
    await api.delete(`/chapters/${id}`);
  },

  // 重新排序章节
  reorder: async (scriptId: number, chapterIds: number[]): Promise<void> => {
    await api.put(`/chapters/script/${scriptId}/reorder`, chapterIds);
  },
};

// ==================== 情节 API ====================

export const episodeApi = {
  // 获取章节的情节列表
  listByChapter: async (chapterId: number): Promise<Episode[]> => {
    const response = await api.get(`/episodes/chapter/${chapterId}`);
    return response.data;
  },

  // 获取单个情节
  get: async (id: number): Promise<Episode> => {
    const response = await api.get(`/episodes/${id}`);
    return response.data;
  },

  // 创建情节
  create: async (chapterId: number, data: Partial<Episode>): Promise<Episode> => {
    const response = await api.post(`/episodes/chapter/${chapterId}`, data);
    return response.data;
  },

  // 更新情节
  update: async (id: number, data: Partial<Episode>): Promise<Episode> => {
    const response = await api.put(`/episodes/${id}`, data);
    return response.data;
  },

  // 删除情节
  delete: async (id: number): Promise<void> => {
    await api.delete(`/episodes/${id}`);
  },

  // 重新排序情节
  reorder: async (chapterId: number, episodeIds: number[]): Promise<void> => {
    await api.put(`/episodes/chapter/${chapterId}/reorder`, episodeIds);
  },
};

// ==================== 分镜 API ====================

export const sceneApi = {
  // 获取剧本的分镜列表（兼容旧结构）
  listByScript: async (scriptId: number, chapter?: number): Promise<Scene[]> => {
    let url = `/scenes/script/${scriptId}`;
    if (chapter) {
      url += `?chapter=${chapter}`;
    }
    const response = await api.get(url);
    return response.data;
  },

  // 获取情节的分镜列表
  listByEpisode: async (episodeId: number): Promise<Scene[]> => {
    const response = await api.get(`/scenes/episode/${episodeId}`);
    return response.data;
  },

  // 获取单个分镜
  get: async (id: number): Promise<Scene> => {
    const response = await api.get(`/scenes/${id}`);
    return response.data;
  },

  // 创建分镜（在剧本下，兼容旧结构）
  create: async (scriptId: number, data: Partial<Scene>): Promise<Scene> => {
    const response = await api.post(`/scenes/script/${scriptId}`, data);
    return response.data;
  },

  // 在情节中创建分镜
  createInEpisode: async (episodeId: number, data: Partial<Scene>): Promise<Scene> => {
    const response = await api.post(`/scenes/episode/${episodeId}`, data);
    return response.data;
  },

  // 更新分镜
  update: async (id: number, data: Partial<Scene>): Promise<Scene> => {
    const response = await api.put(`/scenes/${id}`, data);
    return response.data;
  },

  // 删除分镜
  delete: async (id: number): Promise<void> => {
    await api.delete(`/scenes/${id}`);
  },

  // 生成分镜提示词
  generatePrompts: async (
    sceneId: number, 
    modelTypes: string[] = ['flux'],
    generateVideo = true,
    generatorIds?: Record<string, number>,
    videoGeneratorId?: number
  ): Promise<Scene> => {
    const response = await api.post(`/scenes/${sceneId}/generate-prompts`, {
      scene_id: sceneId,
      model_types: modelTypes,
      generate_video_prompt: generateVideo,
      generator_ids: generatorIds,
      video_generator_id: videoGeneratorId,
    });
    return response.data;
  },

  // 批量生成提示词
  generateAllPrompts: async (
    scriptId: number,
    modelTypes: string[] = ['flux'],
    generateVideo = true
  ): Promise<{ message: string; updated_count: number }> => {
    const response = await api.post(
      `/scenes/script/${scriptId}/generate-all-prompts`,
      null,
      { params: { model_types: modelTypes, generate_video: generateVideo } }
    );
    return response.data;
  },

  // 翻译提示词
  translatePrompt: async (text: string): Promise<{ original: string; translation: string }> => {
    const response = await api.post('/scenes/translate', { text, target_lang: 'zh' });
    return response.data;
  },

  // 保存翻译结果
  saveTranslation: async (sceneId: number, key: string, translation: string): Promise<Scene> => {
    const response = await api.post(`/scenes/${sceneId}/translations`, { key, translation });
    return response.data;
  },

  // 删除翻译
  deleteTranslation: async (sceneId: number, key: string): Promise<Scene> => {
    const response = await api.delete(`/scenes/${sceneId}/translations/${key}`);
    return response.data;
  },

  // 提取台词
  extractDialogues: async (sceneId: number): Promise<Scene> => {
    const response = await api.post(`/scenes/${sceneId}/extract-dialogues`);
    return response.data;
  },

  // 更新台词列表
  updateDialogues: async (sceneId: number, dialogues: Array<{character: string; line: string}>): Promise<Scene> => {
    const response = await api.put(`/scenes/${sceneId}/dialogues`, { dialogues });
    return response.data;
  },

  // 清空台词
  clearDialogues: async (sceneId: number): Promise<Scene> => {
    const response = await api.delete(`/scenes/${sceneId}/dialogues`);
    return response.data;
  },

  // 扩写场景内容
  expandContent: async (sceneId: number): Promise<Scene> => {
    const response = await api.post(`/scenes/${sceneId}/expand`);
    return response.data;
  },

  // 提取环境信息
  extractEnvironment: async (sceneId: number, signal?: AbortSignal): Promise<Scene> => {
    const response = await api.post(`/scenes/${sceneId}/extract-environment`, null, { signal });
    return response.data;
  },

  // 更新环境信息
  updateEnvironment: async (sceneId: number, environment: Record<string, any>, keyItems: Array<{name: string; description?: string; significance?: string}>): Promise<Scene> => {
    const response = await api.patch(`/scenes/${sceneId}/environment`, { environment, key_items: keyItems });
    return response.data;
  },

  // 生成环境提示词
  generateEnvironmentPrompt: async (sceneId: number, modelType: string = 'flux', generatorId?: number): Promise<Scene> => {
    const response = await api.post(`/scenes/${sceneId}/generate-environment-prompt`, {
      model_type: modelType,
      generator_id: generatorId
    });
    return response.data;
  },

  // 生成环境背景图
  generateEnvironmentImage: async (sceneId: number, modelType: string = 'jimo'): Promise<Scene> => {
    const response = await api.post(`/scenes/${sceneId}/generate-environment-image`, {
      model_type: modelType
    });
    return response.data;
  },

  // 清空环境信息
  clearEnvironment: async (sceneId: number): Promise<Scene> => {
    const response = await api.delete(`/scenes/${sceneId}/environment`);
    return response.data;
  },
  
  // 媒体：获取与上传首尾帧与视频
  getMedia: async (sceneId: number): Promise<{ start_frame_preview?: string; end_frame_preview?: string; video_url?: string; narration_audio?: string }> => {
    const response = await api.get(`/scenes/${sceneId}/media`);
    return response.data;
  },
  uploadMedia: async (sceneId: number, payload: { start_image?: File; end_image?: File; video?: File }): Promise<{ start_frame_preview?: string; end_frame_preview?: string; video_url?: string; narration_audio?: string }> => {
    const fd = new FormData();
    if (payload.start_image) fd.append('start_image', payload.start_image);
    if (payload.end_image) fd.append('end_image', payload.end_image);
    if (payload.video) fd.append('video', payload.video);
    const response = await api.post(`/scenes/${sceneId}/media`, fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  },

  // 扩写环境描述
  expandEnvironment: async (sceneId: number): Promise<Scene> => {
    const response = await api.post(`/scenes/${sceneId}/expand-environment`);
    return response.data;
  },

  // 为单个物品生成提示词
  generateItemPrompt: async (sceneId: number, itemIndex: number, modelType: string = 'flux', generatorId?: number): Promise<Scene> => {
    const response = await api.post(`/scenes/${sceneId}/generate-item-prompt`, {
      item_index: itemIndex,
      model_type: modelType,
      generator_id: generatorId
    });
    return response.data;
  },

  // 为所有物品生成提示词
  generateAllItemPrompts: async (sceneId: number, modelType: string = 'flux', generatorId?: number): Promise<Scene> => {
    const response = await api.post(`/scenes/${sceneId}/generate-all-item-prompts`, {
      model_type: modelType,
      generator_id: generatorId
    });
    return response.data;
  },

  // 生成图片
  generateImage: async (sceneId: number, modelType: string, frameType: 'start' | 'end', prompt?: string, aspectRatio?: string): Promise<Scene> => {
    try {
      const sceneResp = await api.get(`/scenes/${sceneId}`);
      const sceneData = sceneResp.data as any;
      const scriptId = sceneData?.script_id;
      const ds = (sceneData?.dialogues || []) as Array<{ character: string; line: string }>;
      const mentioned = Array.from(new Set(ds.map(d => (d.character || '').trim()).filter(Boolean)));
      if (scriptId && mentioned.length > 0) {
        const chars = await characterApi.listByScript(scriptId);
        const norm = (s: string) => (s || '').trim().toLowerCase();
        const map = new Map<string, Character>();
        chars.forEach(c => {
          map.set(norm(c.name || ''), c);
          if (c.alias) map.set(norm(c.alias), c);
        });
        const missing: string[] = [];
        mentioned.forEach(n => {
          const c = map.get(norm(n));
          if (c && !c.reference_image && !c.generated_image) {
            missing.push(c.name || n);
          }
        });
        if (missing.length > 0) {
          const msg = `台词提及的角色缺少参考图：${missing.join('、')}。\n仅剧本角色需要补图。是否前往“角色”页面？`;
          if (typeof window !== 'undefined') {
            const go = window.confirm(msg);
            if (go) {
              try {
                const target = `/characters${scriptId ? `?scriptId=${scriptId}` : ''}`;
                window.location.assign(target);
              } catch {}
            }
          }
          throw new Error('缺少角色参考图，已阻止首/尾帧生成');
        }
      }
    } catch {}
    const response = await api.post(`/scenes/${sceneId}/generate-image`, {
      model_type: modelType,
      frame_type: frameType,
      prompt: prompt,
      aspect_ratio: aspectRatio || '9:16'
    });
    return response.data;
  },

  // 生成首尾帧图片
  generateBothImages: async (sceneId: number, modelType: string): Promise<Scene> => {
    try {
      const sceneResp = await api.get(`/scenes/${sceneId}`);
      const sceneData = sceneResp.data as any;
      const scriptId = sceneData?.script_id;
      const ds = (sceneData?.dialogues || []) as Array<{ character: string; line: string }>;
      const mentioned = Array.from(new Set(ds.map(d => (d.character || '').trim()).filter(Boolean)));
      if (scriptId && mentioned.length > 0) {
        const chars = await characterApi.listByScript(scriptId);
        const norm = (s: string) => (s || '').trim().toLowerCase();
        const map = new Map<string, Character>();
        chars.forEach(c => {
          map.set(norm(c.name || ''), c);
          if (c.alias) map.set(norm(c.alias), c);
        });
        const missing: string[] = [];
        mentioned.forEach(n => {
          const c = map.get(norm(n));
          if (c && !c.reference_image && !c.generated_image) {
            missing.push(c.name || n);
          }
        });
        if (missing.length > 0) {
          const msg = `台词提及的角色缺少参考图：${missing.join('、')}。\n仅剧本角色需要补图。是否前往“角色”页面？`;
          if (typeof window !== 'undefined') {
            const go = window.confirm(msg);
            if (go) {
              try {
                const target = `/characters${scriptId ? `?scriptId=${scriptId}` : ''}`;
                window.location.assign(target);
              } catch {}
            }
          }
          throw new Error('缺少角色参考图，已阻止首/尾帧生成');
        }
      }
    } catch {}
    const response = await api.post(`/scenes/${sceneId}/generate-both-images?model_type=${modelType}`);
    return response.data;
  },
};

// ==================== 角色 API ====================

export const characterApi = {
  // 获取剧本的角色列表
  listByScript: async (scriptId: number, roleType?: string): Promise<Character[]> => {
    let url = `/characters/script/${scriptId}`;
    if (roleType) {
      url += `?role_type=${roleType}`;
    }
    const response = await api.get(url);
    return response.data;
  },

  // 获取角色类型列表
  getRoleTypes: async () => {
    const response = await api.get('/characters/role-types');
    return response.data;
  },

  // 获取单个角色
  get: async (id: number): Promise<Character> => {
    const response = await api.get(`/characters/${id}`);
    return response.data;
  },

  // 创建角色
  create: async (scriptId: number, data: Partial<Character>): Promise<Character> => {
    const response = await api.post(`/characters/script/${scriptId}`, data);
    return response.data;
  },

  // 更新角色
  update: async (id: number, data: Partial<Character>): Promise<Character> => {
    const response = await api.put(`/characters/${id}`, data);
    return response.data;
  },

  // 删除角色
  delete: async (id: number): Promise<void> => {
    await api.delete(`/characters/${id}`);
  },

  // 生成角色提示词
  generatePrompt: async (characterId: number, modelType: string = 'flux'): Promise<Character> => {
    const response = await api.post(`/characters/${characterId}/generate-prompt?model_type=${modelType}`);
    return response.data;
  },

  // 批量生成角色提示词（所有角色）
  batchGeneratePrompts: async (
    scriptId: number,
    modelType: string = 'flux'
  ): Promise<{ message: string; updated_count: number }> => {
    const response = await api.post(
      `/characters/script/${scriptId}/batch-generate-prompts?model_type=${modelType}`
    );
    return response.data;
  },

  // 批量生成选中角色的提示词和音色
  batchGenerateSelected: async (
    characterIds: number[],
    modelType: string = 'flux'
  ): Promise<{ message: string; updated_count: number }> => {
    const response = await api.post('/characters/batch-generate-selected', {
      character_ids: characterIds,
      model_type: modelType,
    });
    return response.data;
  },

  // 保存翻译结果
  saveTranslation: async (characterId: number, key: string, translation: string): Promise<Character> => {
    const response = await api.post(`/characters/${characterId}/translations`, { key, translation });
    return response.data;
  },

  // 删除翻译
  deleteTranslation: async (characterId: number, key: string): Promise<Character> => {
    const response = await api.delete(`/characters/${characterId}/translations/${key}`);
    return response.data;
  },

  // 上传角色图片
  uploadImage: async (characterId: number, file: File, imageType: 'reference' | 'generated' = 'reference'): Promise<Character> => {
    const fd = new FormData();
    fd.append('file', file);
    const response = await api.post(`/characters/${characterId}/upload-image?image_type=${imageType}`, fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  },

  // 生成角色图片
  generateImage: async (characterId: number, modelType: string = 'jimo', prompt?: string): Promise<Character> => {
    const params = new URLSearchParams();
    params.append('model_type', modelType);
    if (prompt) params.append('prompt', prompt);
    
    const response = await api.post(`/characters/${characterId}/generate-image?${params.toString()}`);
    return response.data;
  },
  
  // 删除角色图片（默认删除生成图）
  deleteImage: async (characterId: number, imageType: 'generated' | 'reference' = 'generated'): Promise<Character> => {
    const response = await api.delete(`/characters/${characterId}/image?image_type=${imageType}`);
    return response.data;
  },
};

// ==================== 提示词生成器 API ====================

export const generatorApi = {
  // 获取生成器列表
  list: async (modelType?: string, promptType?: string): Promise<PromptGenerator[]> => {
    const params = new URLSearchParams();
    if (modelType) params.append('model_type', modelType);
    if (promptType) params.append('prompt_type', promptType);
    const response = await api.get(`/prompt-generators/?${params}`);
    return response.data;
  },

  // 获取支持的模型类型
  getModelTypes: async (): Promise<ModelTypesResponse> => {
    const response = await api.get('/prompt-generators/model-types');
    return response.data;
  },

  // 获取单个生成器
  get: async (id: number): Promise<PromptGenerator> => {
    const response = await api.get(`/prompt-generators/${id}`);
    return response.data;
  },

  // 创建生成器
  create: async (data: Omit<PromptGenerator, 'id' | 'created_at' | 'updated_at'>): Promise<PromptGenerator> => {
    const response = await api.post('/prompt-generators/', data);
    return response.data;
  },

  // 更新生成器
  update: async (id: number, data: Partial<PromptGenerator>): Promise<PromptGenerator> => {
    const response = await api.put(`/prompt-generators/${id}`, data);
    return response.data;
  },

  // 删除生成器
  delete: async (id: number): Promise<void> => {
    await api.delete(`/prompt-generators/${id}`);
  },

  // 初始化默认生成器
  initDefaults: async (): Promise<{ message: string; created_count: number }> => {
    const response = await api.post('/prompt-generators/init-defaults');
    return response.data;
  },
};

// ==================== LLM 配置 API ====================

export interface LLMProvider {
  id: string;
  name: string;
  description: string;
  base_url: string;
  configured: boolean;
  is_current: boolean;
}

export interface LLMCurrentInfo {
  provider: string;
  model: string;
  available: boolean;
}

export interface LLMProviderConfig {
  provider: string;
  has_api_key: boolean;
  api_key_masked: string;
  base_url: string;
  model: string;
}

export interface LLMConfigRequest {
  provider: string;
  api_key: string;
  base_url?: string;
  model?: string;
}

export interface MiniMaxConfigRequest {
  api_key: string;
  group_id?: string;
}

export interface MiniMaxConfigResponse {
  api_key_masked: string;
  has_api_key: boolean;
  group_id: string;
}

export interface ImageModelConfigRequest {
  api_key?: string;  // API Key（用于其他模型）
  access_key?: string;  // Access Key (AK)（用于即梦）
  secret_key?: string;  // Secret Key (SK)（用于即梦）
  api_url?: string;
  model_name?: string;  // 模型名称（仅即梦需要）
}

export interface ImageModelConfigResponse {
  model: string;
  api_key_masked?: string;  // API Key（用于其他模型）
  access_key_masked?: string;  // Access Key (AK)（用于即梦）
  has_api_key: boolean;
  has_credentials: boolean;  // 是否有认证信息
  api_url: string;
  model_name?: string;  // 模型名称（仅即梦需要）
}

export interface VideoModelConfigRequest {
  api_key: string;
  api_url?: string;
}

export interface VideoModelConfigResponse {
  model: string;
  api_key_masked: string;
  has_api_key: boolean;
  api_url: string;
}

export const llmApi = {
  // 获取支持的提供商列表
  listProviders: async (): Promise<LLMProvider[]> => {
    const response = await api.get('/llm/providers');
    return response.data;
  },

  // 获取当前提供商
  getCurrent: async (): Promise<LLMCurrentInfo> => {
    const response = await api.get('/llm/current');
    return response.data;
  },

  // 切换提供商
  switchProvider: async (provider: string): Promise<{ message: string; current: LLMCurrentInfo }> => {
    const response = await api.post('/llm/switch', { provider });
    return response.data;
  },

  // 测试连接
  testConnection: async (): Promise<{
    success: boolean;
    message: string;
    provider?: string;
    model?: string;
    response?: string;
  }> => {
    const response = await api.post('/llm/test');
    return response.data;
  },

  // 获取提供商配置
  getConfig: async (provider: string): Promise<LLMProviderConfig> => {
    const response = await api.get(`/llm/config/${provider}`);
    return response.data;
  },

  // 保存提供商配置
  saveConfig: async (config: LLMConfigRequest): Promise<{
    success: boolean;
    message: string;
    provider: string;
    current: LLMCurrentInfo;
  }> => {
    const response = await api.post('/llm/config', config);
    return response.data;
  },

  // 获取所有配置
  getAllConfigs: async (): Promise<{
    current_provider: string;
    configs: Record<string, LLMProviderConfig>;
  }> => {
    const response = await api.get('/llm/config-all');
    return response.data;
  },

  // 获取 MiniMax 配置
  getMiniMaxConfig: async (): Promise<MiniMaxConfigResponse> => {
    const response = await api.get('/llm/minimax/config');
    return response.data;
  },

  // 保存 MiniMax 配置
  saveMiniMaxConfig: async (config: MiniMaxConfigRequest): Promise<{
    success: boolean;
    message: string;
  }> => {
    const response = await api.post('/llm/minimax/config', config);
    return response.data;
  },

  // 获取图片模型配置
  getImageModelConfig: async (model: string): Promise<ImageModelConfigResponse> => {
    const response = await api.get(`/llm/image-model/${model}`);
    return response.data;
  },

  // 保存图片模型配置
  saveImageModelConfig: async (model: string, config: ImageModelConfigRequest): Promise<{
    success: boolean;
    message: string;
  }> => {
    const response = await api.post(`/llm/image-model/${model}`, config);
    return response.data;
  },

  // 获取视频模型配置
  getVideoModelConfig: async (model: string): Promise<VideoModelConfigResponse> => {
    const response = await api.get(`/llm/video-model/${model}`);
    return response.data;
  },

  // 保存视频模型配置
  saveVideoModelConfig: async (model: string, config: VideoModelConfigRequest): Promise<{
    success: boolean;
    message: string;
  }> => {
    const response = await api.post(`/llm/video-model/${model}`, config);
    return response.data;
  },

  // 获取已配置的图片模型列表
  getConfiguredImageModels: async (): Promise<{ models: Array<{ id: string; name: string }> }> => {
    const response = await api.get('/llm/configured-image-models');
    return response.data;
  },

  // 获取已配置的视频模型列表
  getConfiguredVideoModels: async (): Promise<{ models: Array<{ id: string; name: string }> }> => {
    const response = await api.get('/llm/configured-video-models');
    return response.data;
  },
};

// ==================== 音频 API ====================

export const audioApi = {
  // 获取所有可用音色
  listVoices: async (): Promise<Array<{ id: string; name: string; gender: string; style: string }>> => {
    const response = await api.get('/audio/voices');
    return response.data;
  },

  // 生成试听音频
  preview: async (text: string, voiceId: string): Promise<{ audio_url: string }> => {
    const response = await api.post('/audio/preview', { text, voice_id: voiceId });
    return response.data;
  },

  // 为单条台词生成音频
  generateDialogue: async (
    sceneId: number,
    index: number,
    text: string,
    character: string,
    voiceId?: string
  ): Promise<{ audio_url: string; speed: number; pitch: number; vol: number; voice_id?: string; voice_name?: string }> => {
    const response = await api.post('/audio/dialogue', {
      scene_id: sceneId,
      index,
      text,
      character,
      voice_id: voiceId,
    });
    return response.data;
  },

  // 批量生成台词音频
  batchGenerateDialogues: async (
    sceneId: number
  ): Promise<{ items: Array<{ index: string; audio_url: string; voice_id?: string; voice_name?: string }> }> => {
    const response = await api.post('/audio/dialogues/batch', { scene_id: sceneId });
    return response.data;
  },

  // 合并音频
  mergeAudios: async (
    audioUrls: string[],
    sceneId?: number
  ): Promise<{ merged_audio_url: string }> => {
    const response = await api.post('/audio/merge', { audio_urls: audioUrls, scene_id: sceneId });
    return response.data;
  },
  
  // 获取音频时长（秒）
  duration: async (url: string): Promise<{ duration: number }> => {
    const params = new URLSearchParams();
    params.append('url', url);
    const response = await api.get(`/audio/duration?${params.toString()}`);
    return response.data;
  },
  
  // 检查音频是否存在
  exists: async (url: string): Promise<{ exists: boolean }> => {
    const params = new URLSearchParams();
    params.append('url', url);
    const response = await api.get(`/audio/exists?${params.toString()}`);
    return response.data;
  },
};

export default api;
