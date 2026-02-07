import { useState, useEffect, useRef, forwardRef, useImperativeHandle } from 'react';
import { useParams, Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  ArrowLeft, Save, Wand2, Loader2, Image, Video, 
  Copy, Check, Play, ChevronDown, ChevronUp, Languages, Settings2,
  MessageSquareText, MessageSquare, Sparkles, User, Trash2, Plus, RefreshCw, FileText, Clock,
  MapPin, Package, Sun, CloudRain, Lock, Volume2, FileAudio
} from 'lucide-react';
import toast from 'react-hot-toast';
import { sceneApi, generatorApi, audioApi, llmApi } from '../services/api';
import { useGeneration } from '../contexts/GenerationContext';
import VimEditor from '../components/VimEditor';
import VideoPlayer from '../components/VideoPlayer';
import type { Scene, PromptGenerator, DialogueItem, EnvironmentInfo, KeyItemInfo } from '../types';
// EnvironmentInfo 和 KeyItemInfo 在 EnvironmentTab 组件中使用
const API_BASE_URL = (import.meta as any).env?.VITE_API_URL || '';

const getAudioUrl = (url: string | undefined | null) => {
  if (!url) return '';
  if (url.startsWith('http')) return url;
  
  // Clean up URL
  const cleanPath = url.startsWith('/') ? url : `/${url}`;

  // 优先使用配置的 API 基址，无论是静态资源还是 API
  // 直接连接后端可以避免 Vite 代理在处理音频流/大文件时的潜在问题
  if (API_BASE_URL) {
    return `${API_BASE_URL}${cleanPath}`;
  }
  
  // 开发环境保底，如果没有配置 API_BASE_URL
  const isDev = (import.meta as any).env?.DEV;
  if (isDev && cleanPath.startsWith('/static/')) {
    return `http://localhost:8000${cleanPath}`;
  }
  
  // 默认返回相对路径，交由 Vite 代理到后端
  return cleanPath;
};

type TabType = 'info' | 'prompts' | 'dialogues' | 'environment' | 'media';

// 用于显示的颜色映射
const MODEL_COLORS: Record<string, string> = {
  'flux': 'from-purple-500 to-pink-500',
  'midjourney': 'from-blue-500 to-cyan-500',
  'stable-diffusion': 'from-green-500 to-emerald-500',
  'dall-e': 'from-orange-500 to-red-500',
  'video': 'from-violet-500 to-purple-500',
  'runway': 'from-violet-500 to-purple-500',
  'pika': 'from-pink-500 to-rose-500',
  'kling': 'from-cyan-500 to-blue-500',
};

export default function SceneEditPage() {
  const { scriptId, sceneId } = useParams<{ scriptId: string; sceneId: string }>();
  const genCtx = useGeneration();
  const { isScriptLocked } = genCtx;
  const [scene, setScene] = useState<Scene | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [expanding, setExpanding] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);
  const [expandedModels, setExpandedModels] = useState<Set<string>>(new Set(['flux']));
  
  // 图片生成状态
  const [generatingImage, setGeneratingImage] = useState<{ frame: 'start' | 'end' | 'both' | null; model?: string }>({ frame: null });
  const [selectedImageModel, setSelectedImageModel] = useState<string>('flux');
  const [configuredImageModels, setConfiguredImageModels] = useState<Array<{ id: string; name: string }>>([]);
  
  // 检查剧本是否被锁定（自动化处理中）
  const isLocked = scriptId ? isScriptLocked(parseInt(scriptId)) : false;
  
  // Tab 状态
  const [activeTab, setActiveTab] = useState<TabType>('info');
  
  // 翻译状态
  const [translations, setTranslations] = useState<Record<string, string>>({});
  const [translating, setTranslating] = useState<Set<string>>(new Set());
  
  // 生成器列表
  const [imageGenerators, setImageGenerators] = useState<PromptGenerator[]>([]);
  const [videoGenerators, setVideoGenerators] = useState<PromptGenerator[]>([]);
  const [envGenerators, setEnvGenerators] = useState<PromptGenerator[]>([]);
  
  // 生成选项 - 改为选择生成器而非模型
  const [selectedGeneratorIds, setSelectedGeneratorIds] = useState<Record<string, number>>({});
  const [selectedVideoGeneratorId, setSelectedVideoGeneratorId] = useState<number | undefined>();
  const [generateVideo, setGenerateVideo] = useState(true);
  
  // 环境相关状态
  const [selectedEnvGeneratorId, setSelectedEnvGeneratorId] = useState<number | undefined>();
  
  const [formData, setFormData] = useState({
    title: '',
    content: '',
    mood: '',
    duration: 30,
  });

  const emitTask = (id: string, type: 'generate' | 'outline' | 'episodes' | 'scenes' | 'scene_prompts' | 'batch' | 'automate', message: string, title?: string) => {
    try {
      window.dispatchEvent(new CustomEvent('gen:add', { detail: { id, type, message, title } }));
    } catch {}
  };
  const finishTaskEmit = (id: string) => {
    try {
      window.dispatchEvent(new CustomEvent('gen:finish', { detail: { id } }));
    } catch {}
  };

  useEffect(() => {
    loadData();
  }, [sceneId]);
  
  const loadData = async () => {
    if (!sceneId) return;
    
    try {
      // 并行加载场景、生成器列表和已配置的图片模型
      const [sceneData, generators, configuredModels] = await Promise.all([
        sceneApi.get(parseInt(sceneId)),
        generatorApi.list(),
        llmApi.getConfiguredImageModels().catch(() => ({ models: [] }))
      ]);
      
      // 设置已配置的图片模型列表
      setConfiguredImageModels(configuredModels.models);
      
      // 如果有已配置的模型，且当前选中的模型不在已配置列表中，则设置默认选中第一个
      if (configuredModels.models.length > 0) {
        const currentModelExists = configuredModels.models.find(m => m.id === selectedImageModel);
        if (!currentModelExists) {
          setSelectedImageModel(configuredModels.models[0].id);
        }
      }
      
      setScene(sceneData);
      setFormData({
        title: sceneData.title || '',
        content: sceneData.content || '',
        mood: sceneData.mood || '',
        duration: sceneData.duration || 30,
      });
      
      // 加载已保存的翻译
      if (sceneData.translations) {
        setTranslations(sceneData.translations);
      }
      
      // 筛选分镜场景的图像生成器和视频生成器
      const imgGens = generators.filter(
        (g: PromptGenerator) => g.target_type === 'scene' && g.prompt_type === 'text2image' && g.is_active
      );
      const vidGens = generators.filter(
        (g: PromptGenerator) => g.prompt_type === 'image2video' && g.is_active
      );
      // 筛选环境生成器
      const envGens = generators.filter(
        (g: PromptGenerator) => g.target_type === 'environment' && g.prompt_type === 'text2image' && g.is_active
      );
      
      setImageGenerators(imgGens);
      setVideoGenerators(vidGens);
      setEnvGenerators(envGens);
      
      // 默认选择环境生成器
      const defaultEnvGen = envGens.find((g: PromptGenerator) => g.is_default) || envGens[0];
      if (defaultEnvGen) {
        setSelectedEnvGeneratorId(defaultEnvGen.id);
      }
      
      // 默认选择所有默认生成器
      const defaultGenIds: Record<string, number> = {};
      imgGens.filter((g: PromptGenerator) => g.is_default).forEach((g: PromptGenerator) => {
        defaultGenIds[g.model_type] = g.id;
      });
      setSelectedGeneratorIds(defaultGenIds);
      
      // 默认选择视频生成器
      const defaultVidGen = vidGens.find((g: PromptGenerator) => g.is_default);
      if (defaultVidGen) {
        setSelectedVideoGeneratorId(defaultVidGen.id);
      }
      
    } catch (error) {
      console.error('加载失败:', error);
      toast.error('加载数据失败');
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async () => {
    if (!scene) return;
    
    setSaving(true);
    try {
      const updated = await sceneApi.update(scene.id, formData);
      setScene(updated);
      toast.success('保存成功');
    } catch (error) {
      toast.error('保存失败');
    } finally {
      setSaving(false);
    }
  };

  const handleExpand = async () => {
    if (!scene) return;
    if (!formData.content) {
      toast.error('请先填写场景描述');
      return;
    }
    
    // 先保存当前内容
    try {
      await sceneApi.update(scene.id, formData);
    } catch (error) {
      toast.error('保存失败，无法扩写');
      return;
    }
    
    setExpanding(true);
    genCtx.addTask(`scene-${scene.id}-expand-content`, 'batch', '正在扩写场景内容...');
    try {
      const updated = await sceneApi.expandContent(scene.id);
      setScene(updated);
      setFormData(prev => ({
        ...prev,
        content: updated.content || prev.content
      }));
      toast.success('扩写完成');
    } catch (error) {
      console.error('扩写失败:', error);
      toast.error('扩写失败');
    } finally {
      setExpanding(false);
      genCtx.finishTaskById(`scene-${scene.id}-expand-content`);
    }
  };

  const handleGeneratePrompts = async () => {
    if (!scene) return;
    if (Object.keys(selectedGeneratorIds).length === 0) {
      toast.error('请至少选择一个图像生成器');
      return;
    }
    
    setGenerating(true);
    genCtx.addTask(`scene-${scene?.id}-prompts`, 'scene_prompts', '正在生成首尾帧和视频提示词...', scene?.title || '');
    try {
      // 从选中的生成器提取模型类型
      const modelTypes = Object.keys(selectedGeneratorIds);
      
      const updated = await sceneApi.generatePrompts(
        scene.id, 
        modelTypes, 
        generateVideo,
        selectedGeneratorIds,
        selectedVideoGeneratorId
      );
      setScene(updated);
      setTranslations({}); // 清空之前的翻译
      toast.success('提示词生成成功');
    } catch (error) {
      toast.error('生成失败');
    } finally {
      setGenerating(false);
      genCtx.finishTaskById(`scene-${scene?.id}-prompts`);
    }
  };

  const copyToClipboard = async (text: string, key: string) => {
    await navigator.clipboard.writeText(text);
    setCopied(key);
    toast.success('已复制到剪贴板');
    setTimeout(() => setCopied(null), 2000);
  };

  const toggleModel = (modelId: string) => {
    setExpandedModels(prev => {
      const next = new Set(prev);
      if (next.has(modelId)) {
        next.delete(modelId);
      } else {
        next.add(modelId);
      }
      return next;
    });
  };

  const handleTranslate = async (key: string, text: string) => {
    // 如果已经有翻译，切换显示/隐藏
    if (translations[key]) {
      setTranslations(prev => {
        const next = { ...prev };
        delete next[key];
        return next;
      });
      return;
    }
    
    // 开始翻译
    setTranslating(prev => new Set(prev).add(key));
    
    try {
      const result = await sceneApi.translatePrompt(text);
      const translation = result.translation;
      
      // 更新本地状态
      setTranslations(prev => ({
        ...prev,
        [key]: translation
      }));
      
      // 保存到后端
      if (scene) {
        await sceneApi.saveTranslation(scene.id, key, translation);
        toast.success('翻译已保存');
      }
    } catch (error) {
      toast.error('翻译失败');
    } finally {
      setTranslating(prev => {
        const next = new Set(prev);
        next.delete(key);
        return next;
      });
    }
  };

  const toggleGenerator = (generator: PromptGenerator) => {
    setSelectedGeneratorIds(prev => {
      const next = { ...prev };
      if (next[generator.model_type] === generator.id) {
        // 如果已选中该生成器，取消选择
        delete next[generator.model_type];
      } else {
        // 选择该生成器（会替换同模型类型的其他生成器）
        next[generator.model_type] = generator.id;
      }
      return next;
    });
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="w-8 h-8 border-2 border-accent-primary border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!scene) {
    return (
      <div className="text-center py-12">
        <p className="text-gray-400">分镜不存在</p>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto relative">
      {/* 锁定覆盖层 - 阻止所有交互 */}
      {isLocked && (
        <div className="absolute inset-0 bg-dark-900/50 backdrop-blur-sm z-40 rounded-xl" />
      )}
      
      {/* 锁定提示 */}
      {isLocked && (
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-4 p-4 bg-amber-500/20 border border-amber-500/50 rounded-xl flex items-center gap-3 relative z-50"
        >
          <Lock className="w-5 h-5 text-amber-400" />
          <div>
            <p className="text-amber-300 font-medium">自动化处理中</p>
            <p className="text-amber-300/70 text-sm">剧本正在进行自动化扩写与生成，暂时无法编辑</p>
          </div>
        </motion.div>
      )}
      
      {/* 头部 */}
      <div className="flex items-center gap-4 mb-6">
        <Link
          to={`/scripts/${scriptId}`}
          className="p-2 rounded-lg hover:bg-dark-700 text-gray-400 hover:text-white transition-colors"
        >
          <ArrowLeft className="w-5 h-5" />
        </Link>
        <div className="flex-1">
          <div className="text-sm text-gray-500 mb-1">
            第 {scene.chapter} 章 · 分镜 {scene.scene_number}
          </div>
          <h1 className="text-2xl font-display font-bold text-white">
            {scene.title || `场景 ${scene.scene_number}`}
          </h1>
        </div>
        <button
          onClick={handleSave}
          disabled={saving || isLocked}
          className="flex items-center gap-2 px-4 py-2 bg-accent-primary hover:bg-accent-primary/90 text-white rounded-xl font-medium transition-colors disabled:opacity-50"
        >
          {saving ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : isLocked ? (
            <Lock className="w-4 h-4" />
          ) : (
            <Save className="w-4 h-4" />
          )}
          保存
        </button>
      </div>

      {/* Tab 切换器 */}
      <div className="flex gap-2 p-1 bg-dark-800 rounded-xl mb-6">
        <button
          onClick={() => setActiveTab('info')}
          className={`flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium transition-all ${
            activeTab === 'info'
              ? 'bg-gradient-to-r from-accent-primary to-accent-rose text-white shadow-lg'
              : 'text-gray-400 hover:text-white hover:bg-dark-700'
          }`}
        >
          <FileText className="w-4 h-4" />
          场景信息
        </button>
        <button
          onClick={() => setActiveTab('environment')}
          className={`flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium transition-all ${
            activeTab === 'environment'
              ? 'bg-gradient-to-r from-emerald-500 to-teal-500 text-white shadow-lg'
              : 'text-gray-400 hover:text-white hover:bg-dark-700'
          }`}
        >
          <MapPin className="w-4 h-4" />
          环境与物品
        </button>
        <button
          onClick={() => setActiveTab('dialogues')}
          className={`flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium transition-all ${
            activeTab === 'dialogues'
              ? 'bg-accent-secondary text-white shadow-lg'
              : 'text-gray-400 hover:text-white hover:bg-dark-700'
          }`}
        >
          <MessageSquareText className="w-4 h-4" />
          台词提取
        </button>
        <button
          onClick={() => setActiveTab('prompts')}
          className={`flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium transition-all ${
            activeTab === 'prompts'
              ? 'bg-accent-primary text-white shadow-lg'
              : 'text-gray-400 hover:text-white hover:bg-dark-700'
          }`}
        >
          <Sparkles className="w-4 h-4" />
          提示词生成
        </button>
        <button
          onClick={() => setActiveTab('media')}
          className={`flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium transition-all ${
            activeTab === 'media'
              ? 'bg-gradient-to-r from-indigo-500 to-purple-500 text-white shadow-lg'
              : 'text-gray-400 hover:text-white hover:bg-dark-700'
          }`}
        >
          <Image className="w-4 h-4" />
          相关文件
        </button>
      </div>

      {/* Tab 内容 */}
      <AnimatePresence mode="wait">
        {/* 场景信息 Tab */}
        {activeTab === 'info' && (
          <motion.div
            key="info"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
          >
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* 左侧：基本信息（较窄） */}
              <div className="lg:col-span-1 glass rounded-xl p-6">
                <h2 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
                  <FileText className="w-5 h-5 text-accent-primary" />
                  基本信息
                </h2>
                
                <div className="space-y-5">
                  <div>
                    <label className="block text-sm font-medium text-gray-300 mb-2">场景标题</label>
                    <input
                      type="text"
                      value={formData.title}
                      onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                      className="w-full px-4 py-3 bg-dark-800 border border-dark-600 rounded-lg text-white text-base focus:border-accent-primary focus:outline-none transition-colors"
                      placeholder="输入场景标题"
                    />
                  </div>
                  
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm font-medium text-gray-300 mb-2">情绪氛围</label>
                      <select
                        value={formData.mood}
                        onChange={(e) => setFormData({ ...formData, mood: e.target.value })}
                        className="w-full px-4 py-3 bg-dark-800 border border-dark-600 rounded-lg text-white text-base focus:border-accent-primary focus:outline-none transition-colors"
                      >
                        <option value="">选择氛围</option>
                        <option value="紧张">紧张</option>
                        <option value="温馨">温馨</option>
                        <option value="神秘">神秘</option>
                        <option value="欢快">欢快</option>
                        <option value="悲伤">悲伤</option>
                        <option value="浪漫">浪漫</option>
                        <option value="恐怖">恐怖</option>
                        <option value="平静">平静</option>
                        <option value="激动">激动</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-gray-300 mb-2 flex items-center gap-2">
                        <Clock className="w-4 h-4" />
                        时长（秒）
                      </label>
                      <input
                        type="number"
                        value={formData.duration}
                        onChange={(e) => setFormData({ ...formData, duration: parseInt(e.target.value) || 30 })}
                        className="w-full px-4 py-3 bg-dark-800 border border-dark-600 rounded-lg text-white text-base focus:border-accent-primary focus:outline-none transition-colors"
                        min={1}
                      />
                    </div>
                  </div>
                  
                  {/* 元信息展示 */}
                  <div className="pt-4 border-t border-dark-600">
                    <div className="grid grid-cols-2 gap-4 text-sm">
                      <div className="bg-dark-800 rounded-lg p-3">
                        <span className="text-gray-500">章节</span>
                        <p className="text-white font-medium mt-1">第 {scene.chapter || '?'} 章</p>
                      </div>
                      <div className="bg-dark-800 rounded-lg p-3">
                        <span className="text-gray-500">分镜号</span>
                        <p className="text-white font-medium mt-1">分镜 {scene.scene_number || '?'}</p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              {/* 右侧：场景描述 + AI扩写（较宽） */}
              <div className="lg:col-span-2 glass rounded-xl p-6">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-lg font-semibold text-white flex items-center gap-2">
                    <Wand2 className="w-5 h-5 text-accent-rose" />
                    场景描述
                  </h2>
                  <button
                    onClick={handleExpand}
                    disabled={expanding || !formData.content}
                    className="flex items-center gap-2 px-4 py-2 bg-gradient-to-r from-accent-primary to-accent-rose hover:opacity-90 text-white rounded-lg font-medium transition-all disabled:opacity-50 shadow-lg shadow-accent-primary/20"
                    title="AI扩写场景描述，参考整个剧本保持连贯性"
                  >
                    {expanding ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Sparkles className="w-4 h-4" />
                    )}
                    AI 智能扩写
                  </button>
                </div>
                
                <div className="h-96">
                  <VimEditor
                    value={formData.content}
                    onChange={(val) => setFormData({ ...formData, content: val })}
                    placeholder={`详细描述场景内容，包括环境、人物动作、对话等...\n\n💡 提示：使用【角色名】："台词内容" 格式添加对话`}
                    className="h-full"
                  />
                </div>
                
                <div className="mt-4 bg-dark-800/50 rounded-lg p-4">
                  <p className="text-sm text-gray-400 flex items-start gap-2">
                    <Sparkles className="w-4 h-4 text-accent-rose flex-shrink-0 mt-0.5" />
                    <span>
                      <strong className="text-accent-rose">AI 智能扩写</strong> 会参考整个剧本的上下文（包括剧本概要、角色信息、前后分镜内容），
                      自动扩展为详细的场景描述，保持剧情连贯性，并自动提取台词。
                    </span>
                  </p>
                </div>

                {scene.narration_audio && (
                  <div className="mt-4 bg-dark-800/50 rounded-lg p-4 border border-dark-600/50">
                    <h3 className="text-sm font-medium text-gray-300 mb-3 flex items-center gap-2">
                      <Volume2 className="w-4 h-4 text-accent-primary" />
                      旁白配音
                    </h3>
                    <audio 
                      key={scene.narration_audio}
                      controls 
                      src={getAudioUrl(scene.narration_audio)}
                      className="w-full h-10" 
                      preload="metadata"
                      crossOrigin="anonymous"
                      onError={(e) => {
                        const el = e.currentTarget as HTMLAudioElement;
                        el.src = getAudioUrl(scene.narration_audio) + `?t=${Date.now()}`;
                      }}
                    />
                  </div>
                )}
              </div>
            </div>
          </motion.div>
        )}

        {/* 提示词生成 Tab */}
        {activeTab === 'prompts' && (
          <motion.div
            key="prompts"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
          >
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* 左侧：生成设置 */}
              <div className="lg:col-span-1 space-y-4">
                <div className="glass rounded-xl p-6">
                  <h2 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
                    <Settings2 className="w-5 h-5 text-accent-secondary" />
                    生成器设置
                  </h2>
                  
                  <div className="space-y-4">
                    {/* 图像生成器选择 */}
                    <div>
                      <label className="block text-sm text-gray-400 mb-2 flex items-center gap-2">
                        <Image className="w-4 h-4" />
                        选择图像生成器
                      </label>
                      {imageGenerators.length > 0 ? (
                        <div className="space-y-2 max-h-48 overflow-y-auto">
                          {imageGenerators.map(gen => {
                            const isSelected = selectedGeneratorIds[gen.model_type] === gen.id;
                            const color = MODEL_COLORS[gen.model_type] || 'from-gray-500 to-gray-600';
                            
                            return (
                              <button
                                key={gen.id}
                                onClick={() => toggleGenerator(gen)}
                                className={`w-full px-3 py-2 rounded-lg text-sm font-medium transition-all text-left flex items-center gap-3 ${
                                  isSelected
                                    ? `bg-gradient-to-r ${color} text-white`
                                    : 'bg-dark-700 text-gray-400 hover:bg-dark-600'
                                }`}
                              >
                                <div className={`w-8 h-8 rounded-lg flex items-center justify-center text-xs font-bold ${
                                  isSelected ? 'bg-white/20' : `bg-gradient-to-r ${color} text-white`
                                }`}>
                                  {gen.model_type.charAt(0).toUpperCase()}
                                </div>
                                <div className="flex-1 min-w-0">
                                  <div className="truncate">{gen.name}</div>
                                  <div className="text-xs opacity-70">{gen.model_type}</div>
                                </div>
                                {gen.is_default && (
                                  <span className="text-xs px-1.5 py-0.5 rounded bg-white/10">默认</span>
                                )}
                              </button>
                            );
                          })}
                        </div>
                      ) : (
                        <div className="text-sm text-gray-500 text-center py-4">
                          暂无图像生成器，请先在提示词生成器页面创建
                        </div>
                      )}
                    </div>
                    
                    {/* 视频生成器选择 */}
                    <div className="pt-3 border-t border-dark-600">
                      <div className="flex items-center justify-between mb-2">
                        <label className="text-sm text-gray-400 flex items-center gap-2">
                          <Video className="w-4 h-4" />
                          视频生成器
                        </label>
                        <button
                          onClick={() => setGenerateVideo(!generateVideo)}
                          className={`w-10 h-5 rounded-full transition-colors ${
                            generateVideo ? 'bg-accent-primary' : 'bg-dark-600'
                          }`}
                        >
                          <div className={`w-4 h-4 rounded-full bg-white transform transition-transform ${
                            generateVideo ? 'translate-x-5' : 'translate-x-0.5'
                          }`} />
                        </button>
                      </div>
                      
                      {generateVideo && (
                        <div className="space-y-2">
                          {videoGenerators.length > 0 ? (
                            videoGenerators.map(gen => {
                              const isSelected = selectedVideoGeneratorId === gen.id;
                              
                              return (
                                <button
                                  key={gen.id}
                                  onClick={() => setSelectedVideoGeneratorId(gen.id)}
                                  className={`w-full px-3 py-2 rounded-lg text-sm font-medium transition-all text-left flex items-center gap-3 ${
                                    isSelected
                                      ? 'bg-gradient-to-r from-violet-500 to-purple-500 text-white'
                                      : 'bg-dark-700 text-gray-400 hover:bg-dark-600'
                                  }`}
                                >
                                  <Play className="w-4 h-4" />
                                  <div className="flex-1 min-w-0">
                                    <div className="truncate">{gen.name}</div>
                                  </div>
                                  {gen.is_default && (
                                    <span className="text-xs px-1.5 py-0.5 rounded bg-white/10">默认</span>
                                  )}
                                </button>
                              );
                            })
                          ) : (
                            <div className="text-sm text-gray-500 text-center py-2">
                              暂无视频生成器
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                    
                    {/* 已选择的生成器摘要 */}
                    <div className="pt-3 border-t border-dark-600">
                      <div className="text-xs text-gray-500 mb-2">
                        已选择 {Object.keys(selectedGeneratorIds).length} 个图像生成器
                        {generateVideo && selectedVideoGeneratorId && ' + 1 个视频生成器'}
                      </div>
                    </div>
                    
                    <button
                      onClick={handleGeneratePrompts}
                      disabled={generating || Object.keys(selectedGeneratorIds).length === 0}
                      className="w-full flex items-center justify-center gap-2 px-4 py-3 bg-gradient-to-r from-accent-secondary to-accent-primary text-white rounded-xl font-medium transition-all hover:shadow-lg hover:shadow-accent-primary/25 disabled:opacity-50"
                    >
                      {generating ? (
                        <Loader2 className="w-5 h-5 animate-spin" />
                      ) : (
                        <Wand2 className="w-5 h-5" />
                      )}
                      生成提示词
                    </button>
                  </div>
                </div>
              </div>

              {/* 右侧：提示词预览 */}
              <div className="lg:col-span-2 space-y-4">
                {/* 文生图提示词 - 各模型 */}
                <div className="glass rounded-xl p-6">
                  <div className="flex items-center gap-2 mb-4">
                    <Image className="w-5 h-5 text-accent-primary" />
                    <h2 className="text-lg font-semibold text-white">文生图提示词</h2>
                    <span className="text-xs text-gray-500">（首帧 + 尾帧）</span>
                  </div>

                  {scene.image_prompts && Object.keys(scene.image_prompts).length > 0 ? (
              <div className="space-y-3">
                {Object.entries(scene.image_prompts).map(([model, prompts]) => {
                  const color = MODEL_COLORS[model] || 'from-gray-500 to-gray-600';
                  const isExpanded = expandedModels.has(model);
                  
                  return (
                    <div key={model} className="bg-dark-800 rounded-xl overflow-hidden">
                      <button
                        onClick={() => toggleModel(model)}
                        className="w-full flex items-center justify-between p-4 hover:bg-dark-700 transition-colors"
                      >
                        <div className="flex items-center gap-3">
                          <div className={`w-10 h-10 rounded-lg bg-gradient-to-r ${color} flex items-center justify-center text-white font-bold`}>
                            {model.charAt(0).toUpperCase()}
                          </div>
                          <div className="text-left">
                            <span className="font-medium text-white">{model.toUpperCase()}</span>
                            <p className="text-xs text-gray-500">首帧 + 尾帧提示词</p>
                          </div>
                        </div>
                        {isExpanded ? (
                          <ChevronUp className="w-5 h-5 text-gray-400" />
                        ) : (
                          <ChevronDown className="w-5 h-5 text-gray-400" />
                        )}
                      </button>
                      
                      <AnimatePresence>
                        {isExpanded && (
                          <motion.div
                            initial={{ height: 0, opacity: 0 }}
                            animate={{ height: 'auto', opacity: 1 }}
                            exit={{ height: 0, opacity: 0 }}
                            className="border-t border-dark-600"
                          >
                            <div className="p-4 space-y-4">
                              {/* 首帧 */}
                              <div className="bg-dark-900 rounded-lg p-4">
                                <div className="flex items-center justify-between mb-3">
                                  <div className="flex items-center gap-2">
                                    <div className="w-2.5 h-2.5 rounded-full bg-green-500"></div>
                                    <span className="text-sm font-medium text-green-400">首帧 Start Frame</span>
                                  </div>
                                  <div className="flex items-center gap-1">
                                    <button
                                      onClick={() => handleTranslate(`${model}-start`, prompts.start_frame)}
                                      disabled={translating.has(`${model}-start`)}
                                      className={`p-1.5 rounded hover:bg-dark-700 transition-colors ${
                                        translations[`${model}-start`] ? 'text-accent-primary' : 'text-gray-400 hover:text-white'
                                      }`}
                                      title="翻译为中文"
                                    >
                                      {translating.has(`${model}-start`) ? (
                                        <Loader2 className="w-4 h-4 animate-spin" />
                                      ) : (
                                        <Languages className="w-4 h-4" />
                                      )}
                                    </button>
                                    <button
                                      onClick={() => copyToClipboard(prompts.start_frame, `${model}-start`)}
                                      className="p-1.5 rounded hover:bg-dark-700 text-gray-400 hover:text-white transition-colors"
                                    >
                                      {copied === `${model}-start` ? <Check className="w-4 h-4 text-green-500" /> : <Copy className="w-4 h-4" />}
                                    </button>
                                  </div>
                                </div>
                                <div className="text-sm text-gray-300 font-mono leading-relaxed whitespace-pre-wrap">
                                  {prompts.start_frame}
                                </div>
                                {translations[`${model}-start`] && (
                                  <div className="mt-3 pt-3 border-t border-dark-700">
                                    <div className="text-xs text-accent-primary mb-1 flex items-center gap-1">
                                      <Languages className="w-3 h-3" />
                                      中文翻译：
                                    </div>
                                    <div className="text-sm text-gray-400 leading-relaxed">
                                      {translations[`${model}-start`]}
                                    </div>
                                  </div>
                                )}
                              </div>
                              
                              {/* 过渡箭头 */}
                              <div className="flex items-center justify-center">
                                <div className="flex-1 h-px bg-gradient-to-r from-green-500/30 to-transparent"></div>
                                <div className="px-3 text-gray-500 text-xs">过渡</div>
                                <div className="flex-1 h-px bg-gradient-to-l from-red-500/30 to-transparent"></div>
                              </div>
                              
                              {/* 尾帧 */}
                              <div className="bg-dark-900 rounded-lg p-4">
                                <div className="flex items-center justify-between mb-3">
                                  <div className="flex items-center gap-2">
                                    <div className="w-2.5 h-2.5 rounded-full bg-red-500"></div>
                                    <span className="text-sm font-medium text-red-400">尾帧 End Frame</span>
                                  </div>
                                  <div className="flex items-center gap-1">
                                    <button
                                      onClick={() => handleTranslate(`${model}-end`, prompts.end_frame)}
                                      disabled={translating.has(`${model}-end`)}
                                      className={`p-1.5 rounded hover:bg-dark-700 transition-colors ${
                                        translations[`${model}-end`] ? 'text-accent-primary' : 'text-gray-400 hover:text-white'
                                      }`}
                                      title="翻译为中文"
                                    >
                                      {translating.has(`${model}-end`) ? (
                                        <Loader2 className="w-4 h-4 animate-spin" />
                                      ) : (
                                        <Languages className="w-4 h-4" />
                                      )}
                                    </button>
                                    <button
                                      onClick={() => copyToClipboard(prompts.end_frame, `${model}-end`)}
                                      className="p-1.5 rounded hover:bg-dark-700 text-gray-400 hover:text-white transition-colors"
                                    >
                                      {copied === `${model}-end` ? <Check className="w-4 h-4 text-green-500" /> : <Copy className="w-4 h-4" />}
                                    </button>
                                  </div>
                                </div>
                                <div className="text-sm text-gray-300 font-mono leading-relaxed whitespace-pre-wrap">
                                  {prompts.end_frame}
                                </div>
                                {translations[`${model}-end`] && (
                                  <div className="mt-3 pt-3 border-t border-dark-700">
                                    <div className="text-xs text-accent-primary mb-1 flex items-center gap-1">
                                      <Languages className="w-3 h-3" />
                                      中文翻译：
                                    </div>
                                    <div className="text-sm text-gray-400 leading-relaxed">
                                      {translations[`${model}-end`]}
                                    </div>
                                  </div>
                                )}
                              </div>
                            </div>
                          </motion.div>
                        )}
                      </AnimatePresence>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="text-center py-12 text-gray-500">
                <Image className="w-16 h-16 mx-auto mb-3 opacity-30" />
                <p className="text-sm mb-2">尚未生成提示词</p>
                <p className="text-xs text-gray-600">点击左侧「生成提示词」按钮开始生成</p>
              </div>
            )}
          </div>

          {/* 图生视频提示词 */}
          <div className="glass rounded-xl p-6">
            <div className="flex items-center gap-2 mb-4">
              <Video className="w-5 h-5 text-accent-cyan" />
              <h2 className="text-lg font-semibold text-white">图生视频提示词</h2>
              <span className="text-xs text-gray-500">（基于首尾帧生成）</span>
            </div>
            
            {scene.video_prompt ? (
              <div className="space-y-4">
                {/* 视频过渡提示词 */}
                <div className="bg-dark-800 rounded-xl p-4">
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center gap-2">
                      <Play className="w-4 h-4 text-accent-cyan" />
                      <span className="font-medium text-white">视频过渡描述</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <button
                        onClick={() => handleTranslate('video-main', scene.video_prompt!)}
                        disabled={translating.has('video-main')}
                        className={`p-1.5 rounded hover:bg-dark-700 transition-colors ${
                          translations['video-main'] ? 'text-accent-primary' : 'text-gray-400 hover:text-white'
                        }`}
                        title="翻译为中文"
                      >
                        {translating.has('video-main') ? (
                          <Loader2 className="w-4 h-4 animate-spin" />
                        ) : (
                          <Languages className="w-4 h-4" />
                        )}
                      </button>
                      <button
                        onClick={() => copyToClipboard(scene.video_prompt!, 'video')}
                        className="p-1.5 rounded hover:bg-dark-700 text-gray-400 hover:text-white transition-colors"
                      >
                        {copied === 'video' ? <Check className="w-4 h-4 text-green-500" /> : <Copy className="w-4 h-4" />}
                      </button>
                    </div>
                  </div>
                  <div className="text-sm text-gray-300 font-mono leading-relaxed whitespace-pre-wrap">
                    {scene.video_prompt}
                  </div>
                  {translations['video-main'] && (
                    <div className="mt-3 pt-3 border-t border-dark-700">
                      <div className="text-xs text-accent-primary mb-1 flex items-center gap-1">
                        <Languages className="w-3 h-3" />
                        中文翻译：
                      </div>
                      <div className="text-sm text-gray-400 leading-relaxed">
                        {translations['video-main']}
                      </div>
                    </div>
                  )}
                </div>

                {/* 首尾帧流程指示 */}
                <div className="flex items-center gap-3 px-4 py-3 bg-dark-900 rounded-lg">
                  <div className="flex items-center gap-2">
                    <div className="w-3 h-3 rounded-full bg-green-500"></div>
                    <span className="text-xs text-gray-400">首帧</span>
                  </div>
                  <div className="flex-1 h-0.5 bg-gradient-to-r from-green-500/50 via-accent-cyan/50 to-red-500/50 rounded"></div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-gray-400">尾帧</span>
                    <div className="w-3 h-3 rounded-full bg-red-500"></div>
                  </div>
                </div>

                {/* 各模型的视频提示词 */}
                {scene.video_prompts && Object.keys(scene.video_prompts).length > 0 && (
                  <div className="pt-4 border-t border-dark-600">
                    <h3 className="text-sm font-medium text-gray-400 mb-3">各模型视频提示词</h3>
                    <div className="space-y-3">
                      {Object.entries(scene.video_prompts).map(([model, prompt]) => {
                        const color = MODEL_COLORS[model] || 'from-gray-500 to-gray-600';
                        
                        return (
                          <div key={model} className="bg-dark-800 rounded-xl p-4">
                            <div className="flex items-center justify-between mb-3">
                              <div className="flex items-center gap-2">
                                <div className={`w-8 h-8 rounded-lg bg-gradient-to-r ${color} flex items-center justify-center text-white text-xs font-bold`}>
                                  {model.charAt(0).toUpperCase()}
                                </div>
                                <span className="font-medium text-white">{model.toUpperCase()}</span>
                              </div>
                              <div className="flex items-center gap-1">
                                <button
                                  onClick={() => handleTranslate(`video-${model}`, prompt)}
                                  disabled={translating.has(`video-${model}`)}
                                  className={`p-1.5 rounded hover:bg-dark-700 transition-colors ${
                                    translations[`video-${model}`] ? 'text-accent-primary' : 'text-gray-400 hover:text-white'
                                  }`}
                                  title="翻译为中文"
                                >
                                  {translating.has(`video-${model}`) ? (
                                    <Loader2 className="w-4 h-4 animate-spin" />
                                  ) : (
                                    <Languages className="w-4 h-4" />
                                  )}
                                </button>
                                <button
                                  onClick={() => copyToClipboard(prompt, `video-${model}`)}
                                  className="p-1.5 rounded hover:bg-dark-700 text-gray-400 hover:text-white transition-colors"
                                >
                                  {copied === `video-${model}` ? <Check className="w-4 h-4 text-green-500" /> : <Copy className="w-4 h-4" />}
                                </button>
                              </div>
                            </div>
                            <div className="text-sm text-gray-300 font-mono leading-relaxed">
                              {prompt}
                            </div>
                            {translations[`video-${model}`] && (
                              <div className="mt-3 pt-3 border-t border-dark-700">
                                <div className="text-xs text-accent-primary mb-1 flex items-center gap-1">
                                  <Languages className="w-3 h-3" />
                                  中文翻译：
                                </div>
                                <div className="text-sm text-gray-400 leading-relaxed">
                                  {translations[`video-${model}`]}
                                </div>
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="text-center py-12 text-gray-500">
                <Video className="w-16 h-16 mx-auto mb-3 opacity-30" />
                <p className="text-sm mb-2">尚未生成视频提示词</p>
                <p className="text-xs text-gray-600">需要先生成首帧和尾帧的图像提示词</p>
              </div>
            )}
                </div>
              </div>
            </div>
          </motion.div>
        )}
        
        {/* 首尾帧与视频 Tab */}
        {activeTab === 'media' && scene && (
          <motion.div
            key="media"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
          >
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 glass rounded-xl p-6">
                <h2 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
                  <Image className="w-5 h-5 text-accent-primary" />
                  首尾帧图片
                </h2>
                
                {/* 生成图片控制区 */}
                {(() => {
                  // 检查是否有通用提示词（适用于所有模型）
                  const hasGenericPrompts = scene.start_frame_prompt && scene.end_frame_prompt;
                  
                  // 如果有通用提示词，所有已配置的模型都可用
                  // 如果没有通用提示词，检查是否有特定模型的提示词
                  const availableModels = hasGenericPrompts 
                    ? configuredImageModels 
                    : configuredImageModels.filter(model => {
                        if (!scene.image_prompts) return false;
                        const modelPrompts = scene.image_prompts[model.id];
                        return modelPrompts && typeof modelPrompts === 'object' && 
                               (modelPrompts.start_frame || modelPrompts.end_frame);
                      });
                  
                  if (availableModels.length === 0) {
                    if (configuredImageModels.length === 0) {
                      return (
                        <div className="mb-4 p-3 bg-orange-900/20 border border-orange-700/50 rounded-lg">
                          <p className="text-sm text-orange-300">请先在"LLM配置"页面配置图片模型的API Key</p>
                        </div>
                      );
                    }
                    return (
                      <div className="mb-4 p-3 bg-yellow-900/20 border border-yellow-700/50 rounded-lg">
                        <p className="text-sm text-yellow-300">请先在"提示词"标签页生成图片提示词</p>
                      </div>
                    );
                  }
                  
                  // 如果当前选中的模型不在可用列表中，自动选择第一个
                  if (!availableModels.find(m => m.id === selectedImageModel)) {
                    setSelectedImageModel(availableModels[0].id);
                  }
                  
                  return (
                    <div className="mb-4 p-4 bg-dark-800 rounded-lg border border-dark-700">
                      <div className="flex items-center gap-3 flex-wrap">
                        <label className="text-sm text-gray-300 whitespace-nowrap">选择模型:</label>
                        <select
                          value={selectedImageModel}
                          onChange={(e) => setSelectedImageModel(e.target.value)}
                          className="flex-1 min-w-[150px] px-3 py-2 bg-dark-900 border border-dark-600 rounded-lg text-white text-sm focus:outline-none focus:border-accent-primary"
                        >
                          {availableModels.map((model) => (
                            <option key={model.id} value={model.id}>{model.name}</option>
                          ))}
                        </select>
                        <button
                          onClick={async () => {
                            if (!scene.image_prompts || !scene.image_prompts[selectedImageModel]) {
                              toast.error('请先生成提示词');
                              return;
                            }
                            setGeneratingImage({ frame: 'both', model: selectedImageModel });
                            try {
                              const updated = await sceneApi.generateBothImages(scene.id, selectedImageModel);
                              // 追加时间戳避免缓存
                              const ts = Date.now();
                              if (updated.start_frame_preview) {
                                const sep = updated.start_frame_preview.includes('?') ? '&' : '?';
                                updated.start_frame_preview = `${updated.start_frame_preview}${sep}t=${ts}`;
                              }
                              if (updated.end_frame_preview) {
                                const sep = updated.end_frame_preview.includes('?') ? '&' : '?';
                                updated.end_frame_preview = `${updated.end_frame_preview}${sep}t=${ts}`;
                              }
                              setScene(updated);
                              toast.success('首尾帧图片生成成功！');
                            } catch (err: any) {
                              const msg = (err?.response?.data?.detail) || err?.message || '生成失败';
                              toast.error(msg);
                            } finally {
                              setGeneratingImage({ frame: null });
                            }
                          }}
                          disabled={generatingImage.frame !== null}
                          className="px-4 py-2 bg-gradient-to-r from-accent-secondary to-accent-primary text-white rounded-lg text-sm font-medium hover:shadow-lg hover:shadow-accent-primary/25 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
                        >
                          {generatingImage.frame === 'both' ? (
                            <>
                              <Loader2 className="w-4 h-4 animate-spin" />
                              生成中...
                            </>
                          ) : (
                            <>
                              <Wand2 className="w-4 h-4" />
                              生成首尾帧
                            </>
                          )}
                        </button>
                      </div>
                    </div>
                  );
                })()}
                
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="rounded-lg bg-dark-800 p-4 border border-dark-700">
                    <p className="text-sm text-gray-300 mb-2">首帧</p>
                    {scene.start_frame_preview ? (
                      <img src={getAudioUrl(scene.start_frame_preview)} className="w-full h-48 object-cover rounded-md mb-3" />
                    ) : (
                      <div className="w-full h-48 bg-dark-900 rounded-md mb-3 flex items-center justify-center text-gray-600">暂无图片</div>
                    )}
                    <div className="space-y-2">
                      {(() => {
                        // 使用通用的提示词，所有已配置的模型都可用
                        const hasGenericPrompts = scene.start_frame_prompt && scene.end_frame_prompt;
                        const availableModels = hasGenericPrompts 
                          ? configuredImageModels 
                          : configuredImageModels.filter(model => {
                              if (!scene.image_prompts) return false;
                              const modelPrompts = scene.image_prompts[model.id];
                              return modelPrompts && typeof modelPrompts === 'object' && 
                                     (modelPrompts.start_frame || modelPrompts.end_frame);
                            });
                        if (availableModels.length === 0) return null;
                        return (
                          <button
                            onClick={async () => {
                              if (!scene.start_frame_prompt && (!scene.image_prompts || !scene.image_prompts[selectedImageModel])) {
                                toast.error('请先生成提示词');
                                return;
                              }
                              setGeneratingImage({ frame: 'start', model: selectedImageModel });
                              try {
                                const updated = await sceneApi.generateImage(scene.id, selectedImageModel, 'start');
                                const ts = Date.now();
                                if (updated.start_frame_preview) {
                                  const sep = updated.start_frame_preview.includes('?') ? '&' : '?';
                                  updated.start_frame_preview = `${updated.start_frame_preview}${sep}t=${ts}`;
                                }
                                setScene(updated);
                                toast.success('首帧图片生成成功！');
                              } catch (err: any) {
                                const msg = (err?.response?.data?.detail) || err?.message || '生成失败';
                                toast.error(msg);
                              } finally {
                                setGeneratingImage({ frame: null });
                              }
                            }}
                            disabled={generatingImage.frame !== null}
                            className="w-full px-3 py-2 bg-gradient-to-r from-green-600 to-emerald-600 text-white rounded-lg text-sm font-medium hover:shadow-lg disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
                          >
                            {generatingImage.frame === 'start' ? (
                              <>
                                <Loader2 className="w-4 h-4 animate-spin" />
                                生成中...
                              </>
                            ) : (
                              <>
                                <Wand2 className="w-4 h-4" />
                                生成首帧
                              </>
                            )}
                          </button>
                        );
                      })()}
                      <label className="block">
                        <span className="text-xs text-gray-500 mb-1 block">或上传图片:</span>
                        <input
                          type="file"
                          accept="image/*"
                          onChange={async (e) => {
                            const inputEl = e.currentTarget as HTMLInputElement;
                            const file = inputEl.files?.[0];
                            if (!file) return;
                            try {
                              await sceneApi.uploadMedia(scene.id, { start_image: file });
                              const latest = await sceneApi.getMedia(scene.id);
                              setScene(prev => prev ? { ...prev, start_frame_preview: latest.start_frame_preview || prev.start_frame_preview } : prev);
                              toast.success('首帧已上传');
                            } catch (err: any) {
                              const msg = (err?.response?.data?.detail) || err?.message || '上传失败';
                              toast.error(msg);
                            } finally {
                              if (inputEl) inputEl.value = '';
                            }
                          }}
                          className="text-sm text-gray-300 w-full"
                        />
                      </label>
                    </div>
                  </div>
                  <div className="rounded-lg bg-dark-800 p-4 border border-dark-700">
                    <p className="text-sm text-gray-300 mb-2">尾帧</p>
                    {scene.end_frame_preview ? (
                      <img src={getAudioUrl(scene.end_frame_preview)} className="w-full h-48 object-cover rounded-md mb-3" />
                    ) : (
                      <div className="w-full h-48 bg-dark-900 rounded-md mb-3 flex items-center justify-center text-gray-600">暂无图片</div>
                    )}
                    <div className="space-y-2">
                      {(() => {
                        // 使用通用的提示词，所有已配置的模型都可用
                        const hasGenericPrompts = scene.start_frame_prompt && scene.end_frame_prompt;
                        const availableModels = hasGenericPrompts 
                          ? configuredImageModels 
                          : configuredImageModels.filter(model => {
                              if (!scene.image_prompts) return false;
                              const modelPrompts = scene.image_prompts[model.id];
                              return modelPrompts && typeof modelPrompts === 'object' && 
                                     (modelPrompts.start_frame || modelPrompts.end_frame);
                            });
                        if (availableModels.length === 0) return null;
                        return (
                          <button
                            onClick={async () => {
                              if (!scene.end_frame_prompt && (!scene.image_prompts || !scene.image_prompts[selectedImageModel])) {
                                toast.error('请先生成提示词');
                                return;
                              }
                              setGeneratingImage({ frame: 'end', model: selectedImageModel });
                              try {
                                const updated = await sceneApi.generateImage(scene.id, selectedImageModel, 'end');
                                const ts = Date.now();
                                if (updated.end_frame_preview) {
                                  const sep = updated.end_frame_preview.includes('?') ? '&' : '?';
                                  updated.end_frame_preview = `${updated.end_frame_preview}${sep}t=${ts}`;
                                }
                                setScene(updated);
                                toast.success('尾帧图片生成成功！');
                              } catch (err: any) {
                                const msg = (err?.response?.data?.detail) || err?.message || '生成失败';
                                toast.error(msg);
                              } finally {
                                setGeneratingImage({ frame: null });
                              }
                            }}
                            disabled={generatingImage.frame !== null}
                            className="w-full px-3 py-2 bg-gradient-to-r from-red-600 to-pink-600 text-white rounded-lg text-sm font-medium hover:shadow-lg disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
                          >
                            {generatingImage.frame === 'end' ? (
                              <>
                                <Loader2 className="w-4 h-4 animate-spin" />
                                生成中...
                              </>
                            ) : (
                              <>
                                <Wand2 className="w-4 h-4" />
                                生成尾帧
                              </>
                            )}
                          </button>
                        );
                      })()}
                      <label className="block">
                        <span className="text-xs text-gray-500 mb-1 block">或上传图片:</span>
                        <input
                          type="file"
                          accept="image/*"
                          onChange={async (e) => {
                            const inputEl = e.currentTarget as HTMLInputElement;
                            const file = inputEl.files?.[0];
                            if (!file) return;
                            try {
                              await sceneApi.uploadMedia(scene.id, { end_image: file });
                              const latest = await sceneApi.getMedia(scene.id);
                              setScene(prev => prev ? { ...prev, end_frame_preview: latest.end_frame_preview || prev.end_frame_preview } : prev);
                              toast.success('尾帧已上传');
                            } catch (err: any) {
                              const msg = (err?.response?.data?.detail) || err?.message || '上传失败';
                              toast.error(msg);
                            } finally {
                              if (inputEl) inputEl.value = '';
                            }
                          }}
                          className="text-sm text-gray-300 w-full"
                        />
                      </label>
                    </div>
                  </div>
                </div>
                <h2 className="text-lg font-semibold text-white mt-6 mb-3 flex items-center gap-2">
                  <Video className="w-5 h-5 text-accent-primary" />
                  生成视频
                </h2>
                <div className="rounded-lg bg-dark-800 p-4 border border-dark-700">
                    {scene.video_url ? (
                      <VideoPlayer
                        url={getAudioUrl(scene.video_url)}
                        className="w-full h-56 rounded-md"
                        preload="metadata"
                      />
                    ) : (
                    <div className="w-full h-56 bg-dark-900 rounded-md mb-3 flex items-center justify-center text-gray-600">暂无视频</div>
                  )}
                  <input
                    type="file"
                    accept="video/*"
                    onChange={async (e) => {
                      const inputEl = e.currentTarget as HTMLInputElement;
                      const file = inputEl.files?.[0];
                      if (!file) return;
                        try {
                        await sceneApi.uploadMedia(scene.id, { video: file });
                        const latest = await sceneApi.getMedia(scene.id);
                        setScene(prev => prev ? { ...prev, video_url: latest.video_url || prev.video_url } : prev);
                        toast.success('视频已上传');
                      } catch (err: any) {
                        const msg = (err?.response?.data?.detail) || err?.message || '上传失败';
                        toast.error(msg);
                      } finally {
                        if (inputEl) inputEl.value = '';
                      }
                    }}
                    className="text-sm text-gray-300"
                  />
                </div>
              </div>
              <div className="lg:col-span-1 glass rounded-xl p-6">
                <h3 className="text-sm font-medium text-gray-300 mb-3 flex items-center gap-2">
                  <Volume2 className="w-4 h-4 text-accent-primary" />
                  已拼接完整音频
                </h3>
                {scene.narration_audio ? (
                  <audio
                    key={scene.narration_audio}
                    controls
                    src={getAudioUrl(scene.narration_audio)}
                    className="w-full h-10"
                    preload="none"
                    crossOrigin="anonymous"
                    onError={(e) => {
                      const el = e.currentTarget as HTMLAudioElement;
                      el.src = getAudioUrl(scene.narration_audio) + `?t=${Date.now()}`;
                    }}
                  />
                ) : (
                  <p className="text-xs text-gray-500">尚未生成整段音频</p>
                )}
              </div>
            </div>
          </motion.div>
        )}

        {/* 台词提取 Tab */}
        {activeTab === 'dialogues' && (
          <DialoguesTab
            scene={scene}
            formData={formData}
            sceneId={parseInt(sceneId!)}
            copied={copied}
            copyToClipboard={copyToClipboard}
            onDialoguesUpdate={(dialogues) => {
              setScene(prev => prev ? { ...prev, dialogues } : null);
            }}
            onSceneReload={loadData}
          />
        )}
        
        {activeTab === 'environment' && (
          <EnvironmentTab
            scene={scene}
            sceneId={parseInt(sceneId!)}
            copied={copied}
            copyToClipboard={copyToClipboard}
            envGenerators={envGenerators}
            imageGenerators={imageGenerators}
            selectedGeneratorId={selectedEnvGeneratorId}
            onGeneratorChange={setSelectedEnvGeneratorId}
            onSceneUpdate={(updatedScene) => setScene(updatedScene)}
            translations={translations}
            translating={translating}
            onTranslate={handleTranslate}
          />
        )}
      </AnimatePresence>
    </div>
  );
}

// 台词提取 Tab 组件
interface DialoguesTabProps {
  scene: Scene;
  formData: { content: string };
  sceneId: number;
  copied: string | null;
  copyToClipboard: (text: string, id: string) => void;
  onDialoguesUpdate: (dialogues: DialogueItem[] | null) => void;
  onSceneReload?: () => Promise<void>;
}

function DialoguesTab({ scene, formData, sceneId, copied, copyToClipboard, onDialoguesUpdate, onSceneReload }: DialoguesTabProps) {
  const [extracting, setExtracting] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [editDialogues, setEditDialogues] = useState<DialogueItem[]>([]);
  const [savingDialogues, setSavingDialogues] = useState(false);
  const [generatingIndexes, setGeneratingIndexes] = useState<Set<number>>(new Set());
  const [generatingBatch, setGeneratingBatch] = useState(false);
  const [merging, setMerging] = useState(false);
  const [mergedUrl, setMergedUrl] = useState<string | null>(scene.narration_audio || null);
  const [mergedLoading, setMergedLoading] = useState(false);
  const [fallbackUrls, setFallbackUrls] = useState<string[]>([]);

  // 当 scene.narration_audio 变化时，更新 mergedUrl
  useEffect(() => {
    if (scene.narration_audio) {
      setMergedUrl(scene.narration_audio);
    }
  }, [scene.narration_audio]);

  // 懒加载元数据的音频条目
  const AudioItem = ({ 
    url, 
    sceneId, 
    index, 
    line, 
    character,
    dialogues,
    onDialoguesUpdate,
  }: { 
    url: string; 
    sceneId: number; 
    index: number; 
    line: string; 
    character: string;
    dialogues: DialogueItem[];
    onDialoguesUpdate: (dialogues: DialogueItem[] | null) => void;
  }) => {
    const ref = useRef<HTMLAudioElement | null>(null);
    const [audioUrl, setAudioUrl] = useState<string>('');
    const [loadError, setLoadError] = useState(false);
    const errorCountRef = useRef(0);
    const [available, setAvailable] = useState(false);
    const [checking, setChecking] = useState(false);
    
    useEffect(() => {
      if (!url) return;
      const finalUrl = getAudioUrl(url);
      setAudioUrl(finalUrl);
      setLoadError(false);
      errorCountRef.current = 0;
      setChecking(true);
      (async () => {
        try {
          const resp = await audioApi.exists(url);
          setAvailable(!!resp?.exists);
        } catch {
          setAvailable(false);
        } finally {
          setChecking(false);
        }
      })();
    }, [url]);
    
    const handleError = async (e: React.SyntheticEvent<HTMLAudioElement, Event>) => {
      const audioEl = e.currentTarget;
      errorCountRef.current += 1;
      
      if (!loadError) {
        setLoadError(true);
        const retryUrl = audioUrl + (audioUrl.includes('?') ? '&' : '?') + `t=${Date.now()}`;
        setAudioUrl(retryUrl);
      } else if (errorCountRef.current === 2) {
        const isDev = (import.meta as any).env?.DEV;
        if (isDev && url.startsWith('/static/')) {
          const directUrl = `http://localhost:8000${url}`;
          setAudioUrl(directUrl);
        }
      } else if (errorCountRef.current >= 3) {
        try {
          const testUrl = audioUrl || getAudioUrl(url);
          const resp = await fetch(testUrl, { method: 'HEAD' });
          if (!resp.ok) {
            const gen = await audioApi.generateDialogue(sceneId, index, line, character);
            const updated = [...(dialogues || [])];
            (updated[index] as any).audio_url = gen.audio_url;
            onDialoguesUpdate(updated as any);
            const newUrl = getAudioUrl(gen.audio_url);
            setAudioUrl(newUrl);
            setLoadError(false);
            errorCountRef.current = 0;
          } else {
            const retryUrl = testUrl + (testUrl.includes('?') ? '&' : '?') + `t=${Date.now()}`;
            setAudioUrl(retryUrl);
          }
        } catch {
          const retryUrl = audioUrl + (audioUrl.includes('?') ? '&' : '?') + `t=${Date.now()}`;
          setAudioUrl(retryUrl);
        }
      }
    };
    
    if (checking) {
      return (
        <div className="w-full h-10 flex items-center text-xs text-gray-500">
          正在检查音频可用性…
        </div>
      );
    }
    if (!available) {
      return (
        <div className="w-full h-10 flex items-center text-xs text-red-400">
          音频不可用
        </div>
      );
    }
    return (
      <audio
        ref={ref}
        key={url}
        controls
        src={audioUrl}
        className="w-full h-10"
        preload="none"
        onError={handleError}
      />
    );
  };

  function SimplePlayer({ url }: { url: string }) {
    const audioRef = useRef<HTMLAudioElement | null>(null);
    const [src, setSrc] = useState<string | undefined>(undefined);
    const [duration, setDuration] = useState<number>(0);
    const [maxTime, setMaxTime] = useState<number>(1);
    const [current, setCurrent] = useState<number>(0);
    const [playing, setPlaying] = useState<boolean>(false);
    const [dragging, setDragging] = useState<boolean>(false);
    const [wasPlaying, setWasPlaying] = useState<boolean>(false);
    useEffect(() => {
      setSrc(getAudioUrl(url));
    }, [url]);
    useEffect(() => {
      const el = audioRef.current;
      if (!el) return;
      const onLoaded = () => {
        const durRaw = el.duration;
        const dur = Number.isFinite(durRaw) && durRaw > 0 ? durRaw : 0;
        setDuration(dur);
        const seekEnd = el.seekable && el.seekable.length ? el.seekable.end(0) : 0;
        setMaxTime(Math.max(1, dur || seekEnd || 1));
      };
      const onDurationChange = () => {
        const durRaw = el.duration;
        const dur = Number.isFinite(durRaw) && durRaw > 0 ? durRaw : 0;
        setDuration(dur);
        const seekEnd = el.seekable && el.seekable.length ? el.seekable.end(0) : 0;
        setMaxTime(Math.max(1, dur || seekEnd || 1));
      };
      const onProgress = () => {
        const seekEnd = el.seekable && el.seekable.length ? el.seekable.end(0) : 0;
        const durRaw = el.duration;
        const dur = Number.isFinite(durRaw) && durRaw > 0 ? durRaw : 0;
        if (seekEnd || dur) setMaxTime(Math.max(1, dur || seekEnd));
      };
      const onTime = () => {
        if (!dragging) setCurrent(el.currentTime || 0);
      };
      const onEnded = () => { setPlaying(false); setCurrent(0); };
      el.addEventListener('loadedmetadata', onLoaded);
      el.addEventListener('durationchange', onDurationChange);
      el.addEventListener('progress', onProgress);
      el.addEventListener('timeupdate', onTime);
      el.addEventListener('ended', onEnded);
      return () => {
        el.removeEventListener('loadedmetadata', onLoaded);
        el.removeEventListener('durationchange', onDurationChange);
        el.removeEventListener('progress', onProgress);
        el.removeEventListener('timeupdate', onTime);
        el.removeEventListener('ended', onEnded);
      };
    }, [audioRef.current, dragging]);
    const togglePlay = () => {
      const el = audioRef.current;
      if (!el) return;
      if (playing) {
        el.pause();
        setPlaying(false);
      } else {
        el.play().then(() => setPlaying(true)).catch(() => {});
      }
    };
    const onSeekCommit = (v: number) => {
      const el = audioRef.current;
      if (!el) return;
      el.currentTime = v;
      setCurrent(v);
      // 保持原播放状态
      if (playing) {
        el.play().catch(() => {});
      }
    };
    const onSeekChange = (v: number) => {
      setCurrent(v);
    };
    const fmt = (s: number) => {
      const mm = Math.floor(s / 60);
      const ss = Math.floor(s % 60);
      return `${mm}:${ss.toString().padStart(2, '0')}`;
    };
    return (
      <div className="w-full">
        <audio
          ref={audioRef}
          src={src}
          className="hidden"
          preload="metadata"
          crossOrigin="anonymous"
          onError={() => setSrc(getAudioUrl(url) + `?t=${Date.now()}`)}
        />
        <div className="flex items-center gap-3">
          <button
            onClick={togglePlay}
            className="px-2 py-1 rounded bg-dark-700 text-gray-200 hover:bg-dark-600 text-xs"
          >
            {playing ? '暂停' : '播放'}
          </button>
          <input
            type="range"
            min={0}
            max={Math.max(1, maxTime)}
            step={0.1}
            value={Math.min(current, Math.max(1, maxTime))}
            onChange={(e) => onSeekChange(parseFloat(e.target.value))}
            onMouseDown={() => {
              setWasPlaying(playing);
              const el = audioRef.current;
              if (el && playing) {
                el.pause();
                setPlaying(false);
              }
              setDragging(true);
            }}
            onMouseUp={(e) => {
              setDragging(false);
              onSeekCommit(parseFloat((e.target as HTMLInputElement).value));
              const el = audioRef.current;
              if (el && wasPlaying) {
                el.play().then(() => setPlaying(true)).catch(() => {});
              }
            }}
            onTouchStart={() => {
              setWasPlaying(playing);
              const el = audioRef.current;
              if (el && playing) {
                el.pause();
                setPlaying(false);
              }
              setDragging(true);
            }}
            onTouchEnd={(e) => {
              setDragging(false);
              const target = e.target as HTMLInputElement;
              onSeekCommit(parseFloat(target.value));
              const el = audioRef.current;
              if (el && wasPlaying) {
                el.play().then(() => setPlaying(true)).catch(() => {});
              }
            }}
            className="flex-1 accent-accent-primary"
      />
          <span className="text-xs text-gray-400">{fmt(Math.min(current, Math.max(1, maxTime)))} / {fmt(Math.max(1, maxTime))}</span>
        </div>
      </div>
    );
  }

  // 底部整段音频播放器 - 使用与 AudioItem 相同的简单实现
  type MergedPlayerHandle = { play: () => void; pause: () => void; playFromStart: () => void; seek: (t: number) => void };
  const MergedPlayer = forwardRef<MergedPlayerHandle, { url: string; fallbackUrls?: string[]; onLoaded?: () => void }>(
  ({ url, fallbackUrls, onLoaded }, ref) => {
    const audioRef = useRef<HTMLAudioElement | null>(null);
    const [audioUrl, setAudioUrl] = useState<string>('');
    const [loadError, setLoadError] = useState(false);
    const [available, setAvailable] = useState(false);
    const [checking, setChecking] = useState(false);
    const [duration, setDuration] = useState<number>(0);
    const [current, setCurrent] = useState<number>(0);
    const [playing, setPlaying] = useState<boolean>(false);
    const [dragging, setDragging] = useState<boolean>(false);
    const [wasPlaying, setWasPlaying] = useState<boolean>(false);
    const [maxTime, setMaxTime] = useState<number>(1);
    const retryRef = useRef<number>(0);
    const urlTimerRef = useRef<number | null>(null);
    const loadingSourceRef = useRef<boolean>(false);
    const serverDurationRef = useRef<number>(0);
    
    useEffect(() => {
      if (!url) return;
      const el = audioRef.current;
      if (el) {
        try { el.pause(); } catch {}
      }
      setPlaying(false);
      setCurrent(0);
      setLoadError(false);
      setChecking(true);
      setAvailable(true);
      retryRef.current = 0;
      loadingSourceRef.current = false;
      serverDurationRef.current = 0; // Reset server duration
      
      if (urlTimerRef.current) {
        try { clearTimeout(urlTimerRef.current); } catch {}
        urlTimerRef.current = null;
      }
      const base = getAudioUrl(url);
      setAudioUrl(base);
      
      // Always fetch accurate duration from server for MP3s
      audioApi.duration(url).then(resp => {
          const d = resp?.duration ?? 0;
          if (d > 0) {
              serverDurationRef.current = d;
              setDuration(d);
              setMaxTime(prev => Math.max(prev, d));
          }
      }).catch(() => {}).finally(() => {
          setChecking(false);
          if (onLoaded) onLoaded();
      });
      
    }, [url]);
    
    const handleError = (e: React.SyntheticEvent<HTMLAudioElement, Event>) => {
      const audioEl = e.currentTarget;
      const code = (audioEl.error && (audioEl.error as any).code) || 0;
      // 忽略用户中断
      if (code === 1) return;
      // 若已能播放部分内容，则不判定为不可用，尝试一次刷新
      const hasBuffered = (() => {
        try {
          const b = audioEl.buffered;
          return b && b.length > 0 && (b.end(b.length - 1) > 0);
        } catch { return false; }
      })();
      if (!loadError) {
        setLoadError(true);
        if (!hasBuffered && audioEl.currentTime === 0 && retryRef.current < 1) {
          retryRef.current += 1;
          const base = getAudioUrl(url);
          const next = base + (base.includes('?') ? '&' : '?') + `t=${Date.now()}`;
          setAudioUrl(next);
        }
      }
    };
    
    useEffect(() => {
      const el = audioRef.current;
      if (!el) return;
      const handleLoaded = () => {
        const durRaw = el.duration;
        const browserDur = Number.isFinite(durRaw) && durRaw > 0 ? durRaw : 0;
        // Prioritize server duration
        const finalDur = serverDurationRef.current > 0 ? serverDurationRef.current : browserDur;
        
        setDuration(finalDur);
        const seekEnd = el.seekable && el.seekable.length ? el.seekable.end(0) : 0;
        setMaxTime(Math.max(1, finalDur || seekEnd || 1));
        if (onLoaded) onLoaded();
      };
      const handleDurationChange = () => {
        const durRaw = el.duration;
        const browserDur = Number.isFinite(durRaw) && durRaw > 0 ? durRaw : 0;
        // Prioritize server duration
        const finalDur = serverDurationRef.current > 0 ? serverDurationRef.current : browserDur;
        
        setDuration(finalDur);
        const seekEnd = el.seekable && el.seekable.length ? el.seekable.end(0) : 0;
        setMaxTime(Math.max(1, finalDur || seekEnd || 1));
      };
      const handleProgress = () => {
        const seekEnd = el.seekable && el.seekable.length ? el.seekable.end(0) : 0;
        const durRaw = el.duration;
        const browserDur = Number.isFinite(durRaw) && durRaw > 0 ? durRaw : 0;
        // Prioritize server duration
        const finalDur = serverDurationRef.current > 0 ? serverDurationRef.current : browserDur;
        
        if (seekEnd || finalDur) setMaxTime(Math.max(1, finalDur || seekEnd));
      };
      const handleTime = () => {
        if (!dragging) setCurrent(el.currentTime || 0);
      };
      const onEnded = () => { setPlaying(false); setCurrent(0); };
      el.addEventListener('loadedmetadata', handleLoaded);
      el.addEventListener('durationchange', handleDurationChange);
      el.addEventListener('progress', handleProgress);
      el.addEventListener('timeupdate', handleTime);
      el.addEventListener('ended', onEnded);
      return () => {
        el.removeEventListener('loadedmetadata', handleLoaded);
        el.removeEventListener('durationchange', handleDurationChange);
        el.removeEventListener('progress', handleProgress);
        el.removeEventListener('timeupdate', handleTime);
        el.removeEventListener('ended', onEnded);
      };
    }, [audioRef.current, dragging]);
    
    useEffect(() => {
      // 不在 URL 变化时自动 load，改为点击播放时再加载，避免预请求
    }, [audioUrl]);
    
    const ensureSource = async () => {
      if (loadingSourceRef.current) return;
      const el = audioRef.current;
      if (!el) return;
      if (!audioUrl) {
        loadingSourceRef.current = true;
        const base = getAudioUrl(url);
        try {
          const head = await fetch(base, { method: 'HEAD' });
          setAudioUrl(head.ok ? base : (base + (base.includes('?') ? '&' : '?') + `t=${Date.now()}`));
        } catch {
          setAudioUrl(base + (base.includes('?') ? '&' : '?') + `t=${Date.now()}`);
        } finally {
          loadingSourceRef.current = false;
        }
      }
      try { el.load(); } catch {}
    };
    const togglePlay = async () => {
      const el = audioRef.current;
      if (!el) return;
      if (playing) {
        el.pause();
        setPlaying(false);
      } else {
        await ensureSource();
        el.play().then(() => setPlaying(true)).catch(() => {});
      }
    };
    useImperativeHandle(ref, () => ({
      play: async () => {
        const el = audioRef.current;
        if (!el) return;
        await ensureSource();
        el.play().then(() => setPlaying(true)).catch(() => {});
      },
      pause: () => {
        const el = audioRef.current;
        if (!el) return;
        el.pause();
        setPlaying(false);
      },
      playFromStart: async () => {
        const el = audioRef.current;
        if (!el) return;
        await ensureSource();
        el.currentTime = 0;
        el.play().then(() => { setCurrent(0); setPlaying(true); }).catch(() => {});
      },
      seek: (t: number) => {
        const el = audioRef.current;
        if (!el) return;
        el.currentTime = t;
        setCurrent(t);
      }
    }));
    const onSeekCommit = (v: number) => {
      const el = audioRef.current;
      if (!el) return;
      el.currentTime = v;
      setCurrent(v);
      if (playing) {
        el.play().catch(() => {});
      }
    };
    const onSeekChange = (v: number) => {
      setCurrent(v);
    };
    const fmt = (s: number) => {
      const mm = Math.floor(s / 60);
      const ss = Math.floor(s % 60);
      return `${mm}:${ss.toString().padStart(2, '0')}`;
    };
    
    if (!url) return null;
    if (checking) {
      return (
        <div className="w-full h-10 flex items-center text-xs text-gray-500">
          正在检查整段音频…
        </div>
      );
    }
    if (!available) {
      return (
        <div className="w-full h-10 flex items-center text-xs text-red-400">
          整段音频不可用
        </div>
      );
    }
    
    return (
      <div className="w-full">
        <audio
          ref={audioRef}
          src={audioUrl}
          className="hidden"
          preload="none"
          onError={handleError}
        />
        <div className="flex items-center gap-3">
          <button
            onClick={togglePlay}
            className="px-2 py-1 rounded bg-dark-700 text-gray-200 hover:bg-dark-600 text-xs"
          >
            {playing ? '暂停' : '播放'}
          </button>
          <input
            type="range"
            min={0}
            max={Math.max(1, maxTime)}
            step={0.1}
            value={Math.min(current, Math.max(1, maxTime))}
            onChange={(e) => onSeekChange(parseFloat(e.target.value))}
            onInput={(e) => onSeekChange(parseFloat((e.target as HTMLInputElement).value))}
            onMouseDown={() => {
              setWasPlaying(playing);
              const el = audioRef.current;
              if (el && playing) {
                el.pause();
                setPlaying(false);
              }
              setDragging(true);
            }}
            onMouseUp={(e) => {
              setDragging(false);
              onSeekCommit(parseFloat((e.target as HTMLInputElement).value));
              const el = audioRef.current;
              if (el && wasPlaying) {
                el.play().then(() => setPlaying(true)).catch(() => {});
              }
            }}
            onTouchStart={() => {
              setWasPlaying(playing);
              const el = audioRef.current;
              if (el && playing) {
                el.pause();
                setPlaying(false);
              }
              setDragging(true);
            }}
            onTouchEnd={(e) => {
              setDragging(false);
              const target = e.target as HTMLInputElement;
              onSeekCommit(parseFloat(target.value));
              const el = audioRef.current;
              if (el && wasPlaying) {
                el.play().then(() => setPlaying(true)).catch(() => {});
              }
            }}
            className="flex-1 accent-accent-primary"
          />
          <span className="text-xs text-gray-400">{fmt(Math.min(current, Math.max(1, maxTime)))} / {fmt(Math.max(1, maxTime))}</span>
        </div>
      </div>
    );
  });

  const mergedPlayerRef = useRef<MergedPlayerHandle | null>(null);

  // 当进入编辑模式时，复制当前台词到编辑状态
  const startEdit = () => {
    setEditDialogues(scene.dialogues ? [...scene.dialogues] : []);
    setEditMode(true);
  };

  // 取消编辑
  const cancelEdit = () => {
    setEditMode(false);
    setEditDialogues([]);
  };

  // 保存台词
  const saveDialogues = async () => {
    setSavingDialogues(true);
    try {
      const updated = await sceneApi.updateDialogues(sceneId, editDialogues);
      onDialoguesUpdate(updated.dialogues);
      setEditMode(false);
      toast.success('台词已保存');
    } catch (error) {
      console.error('保存台词失败:', error);
      toast.error('保存失败');
    } finally {
      setSavingDialogues(false);
    }
  };

  // 提取台词
  const handleExtract = async () => {
    if (!formData.content) {
      toast.error('场景内容为空');
      return;
    }
    setExtracting(true);
    try {
      const updated = await sceneApi.extractDialogues(sceneId);
      onDialoguesUpdate(updated.dialogues);
      toast.success(`已提取 ${updated.dialogues?.length || 0} 条台词`);
    } catch (error) {
      console.error('提取台词失败:', error);
      toast.error('提取失败');
    } finally {
      setExtracting(false);
    }
  };

  // 清空台词
  const handleClear = async () => {
    try {
      const updated = await sceneApi.clearDialogues(sceneId);
      onDialoguesUpdate(updated.dialogues);
      toast.success('台词已清空');
    } catch (error) {
      console.error('清空台词失败:', error);
      toast.error('清空失败');
    }
  };

  // 添加台词（编辑模式）
  const addDialogue = () => {
    setEditDialogues([...editDialogues, { character: '', line: '' }]);
  };

  // 删除台词（编辑模式）
  const removeDialogue = (index: number) => {
    setEditDialogues(editDialogues.filter((_, i) => i !== index));
  };

  // 更新台词（编辑模式）
  const updateDialogue = (index: number, field: keyof DialogueItem, value: string) => {
    const updated = [...editDialogues];
    updated[index] = { ...updated[index], [field]: value };
    setEditDialogues(updated);
  };

  return (
    <motion.div
      key="dialogues"
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      className="space-y-4"
    >
      <div className="glass rounded-xl p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <MessageSquareText className="w-5 h-5 text-accent-secondary" />
            <h2 className="text-lg font-semibold text-white">台词列表</h2>
            {scene.dialogues && scene.dialogues.length > 0 && (
              <span className="text-xs px-2 py-0.5 rounded-full bg-accent-secondary/20 text-accent-secondary">
                {scene.dialogues.length} 条
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            {!editMode && (
              <>
                <button
                  onClick={handleExtract}
                  disabled={extracting}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-accent-primary hover:bg-accent-primary/90 text-white rounded-lg text-sm font-medium transition-colors disabled:opacity-50"
                >
                  {extracting ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Sparkles className="w-4 h-4" />
                  )}
                  提取台词
                </button>
                <button
                  onClick={startEdit}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-dark-700 hover:bg-dark-600 text-white rounded-lg text-sm font-medium transition-colors"
                >
                  <Wand2 className="w-4 h-4" />
                  编辑
                </button>
              </>
            )}
          </div>
        </div>

        {editMode ? (
          // 编辑模式
          <div className="space-y-4">
            <div className="space-y-3 max-h-[400px] overflow-y-auto">
              {editDialogues.map((dialogue, index) => (
                <div key={index} className="flex items-start gap-3 p-3 bg-dark-800 rounded-lg">
                  <div className="w-6 h-6 rounded-full bg-accent-secondary/20 flex items-center justify-center text-xs text-accent-secondary flex-shrink-0 mt-2">
                    {index + 1}
                  </div>
                  <div className="flex-1 space-y-2">
                    <input
                      type="text"
                      value={dialogue.character}
                      onChange={(e) => updateDialogue(index, 'character', e.target.value)}
                      placeholder="角色名称"
                      className="w-full px-3 py-1.5 bg-dark-900 border border-dark-600 rounded text-white text-sm focus:border-accent-secondary focus:outline-none"
                    />
                    <textarea
                      value={dialogue.line}
                      onChange={(e) => updateDialogue(index, 'line', e.target.value)}
                      placeholder="台词内容"
                      rows={2}
                      className="w-full px-3 py-1.5 bg-dark-900 border border-dark-600 rounded text-white text-sm focus:border-accent-secondary focus:outline-none resize-y"
                    />
                  </div>
                  <button
                    onClick={() => removeDialogue(index)}
                    className="p-1.5 rounded hover:bg-dark-700 text-gray-400 hover:text-red-400 transition-colors"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
            
            <button
              onClick={addDialogue}
              className="w-full flex items-center justify-center gap-2 py-2 border border-dashed border-dark-600 rounded-lg text-gray-400 hover:text-white hover:border-accent-secondary transition-colors"
            >
              <Plus className="w-4 h-4" />
              添加台词
            </button>

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-dark-600">
              <button
                onClick={cancelEdit}
                className="px-4 py-2 bg-dark-700 hover:bg-dark-600 text-gray-300 rounded-lg text-sm font-medium transition-colors"
              >
                取消
              </button>
              <button
                onClick={saveDialogues}
                disabled={savingDialogues}
                className="flex items-center gap-2 px-4 py-2 bg-accent-secondary hover:bg-accent-secondary/90 text-white rounded-lg text-sm font-medium transition-colors disabled:opacity-50"
              >
                {savingDialogues ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Save className="w-4 h-4" />
                )}
                保存
              </button>
            </div>
          </div>
        ) : scene.dialogues && scene.dialogues.length > 0 ? (
          // 显示模式（按时间戳排序）
          <div className="space-y-3">
            {[...scene.dialogues]
              .sort((a, b) => (a.timestamp || 0) - (b.timestamp || 0))
              .map((dialogue, index) => {
                const dialogueType = dialogue.type || 'dialogue';
                const isNarration = dialogueType === 'narration';
                const isInnerMonologue = dialogueType === 'inner_monologue';
                const isDialogue = dialogueType === 'dialogue';
                
                return (
                  <div
                    key={dialogue.audio_url ?? `${index}-${dialogue.character}-${dialogue.line}`}
                    className={`flex items-start gap-3 p-4 rounded-lg group ${
                      isNarration ? 'bg-blue-900/20 border border-blue-800/30' :
                      isInnerMonologue ? 'bg-purple-900/20 border border-purple-800/30' :
                      'bg-dark-800'
                    }`}
                  >
                    <div className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
                      isNarration ? 'bg-gradient-to-br from-blue-600 to-blue-800' :
                      isInnerMonologue ? 'bg-gradient-to-br from-purple-600 to-purple-800' :
                      'bg-gradient-to-br from-accent-primary to-accent-secondary'
                    }`}>
                      {isNarration ? <FileText className="w-4 h-4 text-white" /> :
                       isInnerMonologue ? <MessageSquare className="w-4 h-4 text-white" /> :
                       <User className="w-4 h-4 text-white" />}
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1 flex-wrap">
                        {isNarration && (
                          <span className="text-xs px-2 py-0.5 rounded-full bg-blue-600/30 text-blue-300 font-medium">
                            旁白
                          </span>
                        )}
                        {isInnerMonologue && (
                          <span className="text-xs px-2 py-0.5 rounded-full bg-purple-600/30 text-purple-300 font-medium">
                            内心独白
                          </span>
                        )}
                        {isDialogue && (
                          <span className="text-xs px-2 py-0.5 rounded-full bg-green-600/30 text-green-300 font-medium">
                            台词
                          </span>
                        )}
                        <span className={`text-sm font-medium ${
                          isNarration ? 'text-blue-400' :
                          isInnerMonologue ? 'text-purple-400' :
                          'text-accent-secondary'
                        }`}>
                          {dialogue.character || '未知角色'}
                        </span>
                        {(dialogue as any).voice_used_name && (
                          <span className="text-xs text-gray-500">
                            （音色：{(dialogue as any).voice_used_name}）
                          </span>
                        )}
                        <span className="text-xs text-gray-500">#{index + 1}</span>
                        {dialogue.timestamp !== undefined && (
                          <span className="text-xs text-gray-600">
                            {dialogue.timestamp.toFixed(1)}s
                          </span>
                        )}
                      </div>
                      <p className={`text-sm leading-relaxed mb-2 ${
                        isNarration ? 'text-blue-200' :
                        isInnerMonologue ? 'text-purple-200 italic' :
                        'text-gray-300'
                      }`}>
                        {isDialogue ? '「' : ''}{dialogue.line}{isDialogue ? '」' : ''}
                      </p>
                  {dialogue.audio_url && (
                    <AudioItem 
                      url={dialogue.audio_url} 
                      sceneId={sceneId} 
                      index={index} 
                      line={dialogue.line} 
                      character={dialogue.character} 
                      dialogues={scene.dialogues || []} 
                      onDialoguesUpdate={onDialoguesUpdate}
                    />
                  )}
                </div>
                <div className="flex flex-col items-end gap-2">
                  <div className="flex items-center gap-2">
                    {((dialogue as any).audio_url) ? (
                      <button
                        onClick={async () => {
                          try {
                            setGeneratingIndexes(prev => {
                              const next = new Set(prev);
                              next.add(index);
                              return next;
                            });
                          const resp = await audioApi.generateDialogue(sceneId, index, dialogue.line, dialogue.character);
                          const updated = [...(scene.dialogues || [])];
                          (updated[index] as any).audio_url = resp.audio_url;
                          (updated[index] as any).voice_used_id = resp.voice_id;
                          (updated[index] as any).voice_used_name = resp.voice_name;
                          onDialoguesUpdate(updated as any);
                          toast.success('音频已重新生成');
                          } catch (e) {
                            toast.error('重新生成音频失败');
                          } finally {
                            setGeneratingIndexes(prev => {
                              const next = new Set(prev);
                              next.delete(index);
                              return next;
                            });
                          }
                        }}
                        disabled={generatingIndexes.has(index)}
                        className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs transition-colors disabled:opacity-50 disabled:cursor-not-allowed bg-dark-700 hover:bg-dark-600 text-gray-300"
                        title="重新生成音频"
                      >
                        {generatingIndexes.has(index) ? (
                          <Loader2 className="w-4 h-4 animate-spin" />
                        ) : (
                          <RefreshCw className="w-4 h-4" />
                        )}
                        重新生成
                      </button>
                    ) : (
                      <button
                        onClick={async () => {
                          try {
                            setGeneratingIndexes(prev => {
                              const next = new Set(prev);
                              next.add(index);
                              return next;
                            });
                          const resp = await audioApi.generateDialogue(sceneId, index, dialogue.line, dialogue.character);
                          const updated = [...(scene.dialogues || [])];
                          (updated[index] as any).audio_url = resp.audio_url;
                          (updated[index] as any).voice_used_id = resp.voice_id;
                          (updated[index] as any).voice_used_name = resp.voice_name;
                          onDialoguesUpdate(updated as any);
                          } catch (e) {
                            toast.error('生成音频失败');
                          } finally {
                            setGeneratingIndexes(prev => {
                              const next = new Set(prev);
                              next.delete(index);
                              return next;
                            });
                          }
                        }}
                        disabled={generatingIndexes.has(index)}
                        className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs transition-colors disabled:opacity-50 disabled:cursor-not-allowed bg-dark-700 hover:bg-dark-600 text-white"
                      >
                        {generatingIndexes.has(index) ? (
                          <Loader2 className="w-4 h-4 animate-spin" />
                        ) : (
                          <Volume2 className="w-4 h-4" />
                        )}
                        生成音频
                      </button>
                    )}
                  </div>
                  <button
                    onClick={() => copyToClipboard(`【${dialogue.character}】："${dialogue.line}"`, `dialogue-${index}`)}
                    className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs transition-colors ${
                      copied === `dialogue-${index}` ? 'bg-accent-secondary text-white' : 'bg-dark-700 hover:bg-dark-600 text-gray-300'
                    }`}
                  >
                    <Copy className="w-4 h-4" />
                    {copied === `dialogue-${index}` ? '已复制' : '复制文本'}
                  </button>
                </div>
              </div>
                );
              })}

            <div className="flex items-center justify-between pt-3 border-t border-dark-700">
              <button
                onClick={async () => {
                  let loadingId: string | undefined;
                  try {
                    setGeneratingBatch(true);
                    loadingId = toast.loading('正在生成…');
                    const resp = await audioApi.batchGenerateDialogues(sceneId);
                    const updated = [...(scene.dialogues || [])];
                    resp.items.forEach(it => {
                      const i = parseInt(it.index, 10);
                      if (updated[i]) {
                        (updated[i] as any).audio_url = it.audio_url;
                        (updated[i] as any).voice_used_id = it.voice_id;
                        (updated[i] as any).voice_used_name = it.voice_name;
                      }
                    });
                    onDialoguesUpdate(updated as any);
                    toast.success('已批量生成台词音频');
                  } catch (e) {
                    toast.error('批量生成失败');
                  } finally {
                    setGeneratingBatch(false);
                    if (loadingId) toast.dismiss(loadingId);
                  }
                }}
                disabled={generatingBatch}
                className="inline-flex items-center gap-2 px-4 py-2 bg-accent-secondary hover:bg-accent-secondary/90 text-white rounded-lg text-sm transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {generatingBatch ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Volume2 className="w-4 h-4" />
                )}
                {generatingBatch ? '正在生成…' : '批量生成音频'}
              </button>
              <div className="flex items-center gap-2">
              <button
                onClick={async () => {
                  try {
                    setMerging(true);
                    const urls = (scene.dialogues || [])
                      .map(d => (d as any).audio_url)
                      .filter(Boolean) as string[];
                    if (urls.length === 0) {
                      toast.error('请先生成台词音频');
                    } else {
                      const resp = await audioApi.mergeAudios(urls, Number(sceneId));
                      toast.success('完整音频已生成');
                      setMergedUrl(resp.merged_audio_url);
                      setMergedLoading(true);
                      setFallbackUrls(urls);
                      // 重新加载场景数据以更新 narration_audio
                      if (onSceneReload) {
                        await onSceneReload();
                      }
                    }
                  } catch (e) {
                    toast.error('合并失败');
                  } finally {
                    setMerging(false);
                  }
                }}
                disabled={merging || mergedLoading}
                className="inline-flex items-center gap-2 px-4 py-2 bg-dark-700 hover:bg-dark-600 text-gray-200 rounded-lg text-sm transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {merging ? <Loader2 className="w-4 h-4 animate-spin" /> : <FileAudio className="w-4 h-4" />}
                拼接整段音频
              </button>
              <button
                onClick={async () => {
                  if (mergedUrl) {
                    try {
                      mergedPlayerRef.current?.playFromStart();
                    } catch {}
                  } else {
                    const urls = (scene.dialogues || [])
                      .map(d => (d as any).audio_url)
                      .filter(Boolean) as string[];
                    if (urls.length === 0) {
                      toast.error('请先生成台词音频');
                      return;
                    }
                    let idx = 0;
                    const playNext = () => {
                      if (idx >= urls.length) return;
                      const audio = new Audio(getAudioUrl(urls[idx]));
                      idx += 1;
                      audio.onended = () => {
                        setTimeout(playNext, 500);
                      };
                      audio.play();
                    };
                    playNext();
                  }
                }}
                className="inline-flex items-center gap-2 px-4 py-2 bg-dark-700 hover:bg-dark-600 text-gray-200 rounded-lg text-sm transition-colors"
              >
                <Play className="w-4 h-4" />
                播放整段
              </button>
              </div>
            </div>
            {mergedUrl && (
              <div className="pt-3">
                <MergedPlayer ref={mergedPlayerRef} url={mergedUrl} fallbackUrls={fallbackUrls} onLoaded={() => setMergedLoading(false)} />
              </div>
            )}

            {/* 复制全部 & 清空 */}
            <div className="flex items-center justify-between pt-3 border-t border-dark-700">
              <button
                onClick={handleClear}
                className="text-xs text-gray-500 hover:text-red-400 transition-colors"
              >
                清空台词
              </button>
              <button
                onClick={() => {
                  const all = scene.dialogues!.map(d => `【${d.character}】："${d.line}"`).join('\n');
                  copyToClipboard(all, 'all-dialogues');
                }}
                className="flex items-center gap-1 text-xs text-gray-400 hover:text-white transition-colors"
              >
                {copied === 'all-dialogues' ? (
                  <Check className="w-3.5 h-3.5 text-green-500" />
                ) : (
                  <Copy className="w-3.5 h-3.5" />
                )}
                复制全部
              </button>
            </div>
          </div>
        ) : (
          // 空状态
          <div className="text-center py-12">
            <MessageSquareText className="w-16 h-16 mx-auto mb-3 text-gray-600" />
            <p className="text-gray-400 mb-2">暂无台词</p>
            <p className="text-sm text-gray-500 mb-4">
              {formData.content 
                ? '请在编辑模式中手动添加或调整台词'
                : '请先在左侧填写场景内容'}
            </p>
          </div>
        )}

        {/* 提示信息 */}
        <div className="mt-4 bg-dark-900/50 rounded-lg p-3 text-xs text-gray-500">
          <p className="font-medium mb-1">💡 台词编辑提示：</p>
          <ul className="list-disc list-inside space-y-0.5">
            <li>推荐在场景内容中使用格式：【角色名】："台词内容"</li>
            <li>可在编辑模式中手动添加与调整台词</li>
          </ul>
        </div>
      </div>
    </motion.div>
  );
}

// 环境与物品 Tab 组件
interface EnvironmentTabProps {
  scene: Scene;
  sceneId: number;
  copied: string | null;
  copyToClipboard: (text: string, id: string) => void;
  envGenerators: PromptGenerator[];
  imageGenerators: PromptGenerator[];  // 备用，如果没有环境生成器则使用分镜生成器
  selectedGeneratorId?: number;
  onGeneratorChange: (id: number | undefined) => void;
  onSceneUpdate: (scene: Scene) => void;
  translations: Record<string, string>;
  translating: Set<string>;
  onTranslate: (key: string, text: string) => void;
}

function EnvironmentTab({ 
  scene, 
  sceneId, 
  copied, 
  copyToClipboard,
  translations,
  translating,
  onTranslate, 
  envGenerators,
  imageGenerators,
  selectedGeneratorId,
  onGeneratorChange,
  onSceneUpdate 
}: EnvironmentTabProps) {
  // 优先使用环境生成器，如果没有则使用分镜生成器作为备用
  const availableGenerators = envGenerators.length > 0 ? envGenerators : imageGenerators;
  const [extracting, setExtracting] = useState(false);
  const [expanding, setExpanding] = useState(false);
  const [generatingItemIndex, setGeneratingItemIndex] = useState<number | null>(null);
  const [generatingAll, setGeneratingAll] = useState(false);
  const [generatingEnvPrompt, setGeneratingEnvPrompt] = useState(false);
  const [generatingBackground, setGeneratingBackground] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [editEnvironment, setEditEnvironment] = useState<EnvironmentInfo>({});
  const [editKeyItems, setEditKeyItems] = useState<KeyItemInfo[]>([]);
  
  // 当进入编辑模式时，初始化编辑数据
  useEffect(() => {
    if (editMode) {
      setEditEnvironment(scene.environment || {});
      setEditKeyItems(scene.key_items || []);
    }
  }, [editMode, scene.environment, scene.key_items]);
  
  // 提取环境信息
  const handleExtract = async () => {
    if (extracting) return;
    setExtracting(true);
    try {
      const updated = await sceneApi.extractEnvironment(sceneId);
      onSceneUpdate(updated);
      toast.success('环境信息提取成功');
    } catch (error: any) {
      console.error('提取失败:', error);
      toast.error('环境信息提取失败');
    } finally {
      setExtracting(false);
    }
  };
  
  // 扩写环境描述
  const handleExpand = async () => {
    setExpanding(true);
    try {
      const updated = await sceneApi.expandEnvironment(sceneId);
      onSceneUpdate(updated);
      toast.success('环境描述扩写成功');
    } catch (error) {
      console.error('扩写失败:', error);
      toast.error('环境描述扩写失败');
    } finally {
      setExpanding(false);
    }
  };
  
  // 为单个物品生成提示词
  const handleGenerateItemPrompt = async (itemIndex: number) => {
    setGeneratingItemIndex(itemIndex);
    try {
      const generator = availableGenerators.find(g => g.id === selectedGeneratorId);
      const modelType = generator?.model_type || 'flux';
      const updated = await sceneApi.generateItemPrompt(sceneId, itemIndex, modelType, selectedGeneratorId);
      onSceneUpdate(updated);
      toast.success('物品提示词生成成功');
    } catch (error) {
      console.error('生成失败:', error);
      toast.error('物品提示词生成失败');
    } finally {
      setGeneratingItemIndex(null);
    }
  };
  
  // 单独为环境生成提示词
  const handleGenerateEnvironmentPrompt = async () => {
    setGeneratingEnvPrompt(true);
    try {
      const generator = availableGenerators.find(g => g.id === selectedGeneratorId);
      const modelType = generator?.model_type || 'flux';
      const updated = await sceneApi.generateEnvironmentPrompt(sceneId, modelType, selectedGeneratorId);
      onSceneUpdate(updated);
      toast.success('环境提示词生成成功');
    } catch (error) {
      console.error('生成失败:', error);
      toast.error('环境提示词生成失败');
    } finally {
      setGeneratingEnvPrompt(false);
    }
  };

  // 生成环境背景图
  const handleGenerateBackgroundImage = async () => {
    setGeneratingBackground(true);
    try {
      const generator = availableGenerators.find(g => g.id === selectedGeneratorId);
      const promptModelType = generator?.model_type || 'flux';

      if (!scene.environment_prompt) {
        toast('正在生成环境提示词...', { icon: '✨' });
        await sceneApi.generateEnvironmentPrompt(sceneId, promptModelType, selectedGeneratorId);
      }

      const updated = await sceneApi.generateEnvironmentImage(sceneId, 'jimo');
      
      // Force image refresh by appending a timestamp
      if (updated.environment && updated.environment.image_url) {
        const timestamp = new Date().getTime();
        const separator = updated.environment.image_url.includes('?') ? '&' : '?';
        updated.environment.image_url = `${updated.environment.image_url}${separator}t=${timestamp}`;
      }
      
      onSceneUpdate(updated);
      toast.success('背景图片生成成功');
    } catch (error) {
      console.error('生成失败:', error);
      toast.error('背景图片生成失败');
    } finally {
      setGeneratingBackground(false);
    }
  };
  
  // 批量生成所有提示词（环境+所有物品）
  const handleGenerateAllPrompts = async () => {
    setGeneratingAll(true);
    try {
      const generator = availableGenerators.find(g => g.id === selectedGeneratorId);
      const modelType = generator?.model_type || 'flux';
      
      // 先生成环境提示词
      let updated = await sceneApi.generateEnvironmentPrompt(sceneId, modelType, selectedGeneratorId);
      
      // 再生成所有物品提示词
      if (updated.key_items && updated.key_items.length > 0) {
        updated = await sceneApi.generateAllItemPrompts(sceneId, modelType, selectedGeneratorId);
      }
      
      onSceneUpdate(updated);
      toast.success('所有提示词生成成功');
    } catch (error) {
      console.error('生成失败:', error);
      toast.error('提示词生成失败');
    } finally {
      setGeneratingAll(false);
    }
  };
  
  // 保存编辑
  const handleSave = async () => {
    try {
      const updated = await sceneApi.updateEnvironment(sceneId, editEnvironment, editKeyItems);
      onSceneUpdate(updated);
      setEditMode(false);
      toast.success('保存成功');
    } catch (error) {
      console.error('保存失败:', error);
      toast.error('保存失败');
    }
  };
  
  // 清空环境信息
  const handleClear = async () => {
    if (!confirm('确定要清空环境信息吗？')) return;
    try {
      const updated = await sceneApi.clearEnvironment(sceneId);
      onSceneUpdate(updated);
      toast.success('已清空');
    } catch (error) {
      console.error('清空失败:', error);
      toast.error('清空失败');
    }
  };
  
  // 添加物品
  const addKeyItem = () => {
    setEditKeyItems([...editKeyItems, { name: '', description: '', significance: '' }]);
  };
  
  // 删除物品
  const removeKeyItem = (index: number) => {
    setEditKeyItems(editKeyItems.filter((_, i) => i !== index));
  };
  
  const environment = scene.environment;
  const keyItems = scene.key_items || [];

  return (
    <motion.div
      key="environment"
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
    >
      <div className="glass rounded-xl p-6">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-lg font-semibold text-white flex items-center gap-2">
            <MapPin className="w-5 h-5 text-emerald-400" />
            环境与物品
          </h2>
          <div className="flex items-center gap-2">
            <button
              onClick={handleExtract}
              disabled={extracting}
              className="flex items-center gap-2 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-sm font-medium transition-colors disabled:opacity-50"
            >
              {extracting ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Wand2 className="w-4 h-4" />
              )}
              AI 提取
            </button>
            {(environment || keyItems.length > 0) && (
              <>
                <button
                  onClick={handleExpand}
                  disabled={expanding}
                  className="flex items-center gap-2 px-3 py-1.5 bg-teal-600 hover:bg-teal-700 text-white rounded-lg text-sm font-medium transition-colors disabled:opacity-50"
                >
                  {expanding ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Sparkles className="w-4 h-4" />
                  )}
                  AI 扩写
                </button>
                <button
                  onClick={() => setEditMode(!editMode)}
                  className="px-3 py-1.5 bg-dark-700 hover:bg-dark-600 text-white rounded-lg text-sm font-medium transition-colors"
                >
                  {editMode ? '取消' : '编辑'}
                </button>
                <button
                  onClick={handleClear}
                  className="p-1.5 text-gray-400 hover:text-red-400 transition-colors"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </>
            )}
          </div>
        </div>
        
        {/* AI 生成控制 */}
        {(environment || keyItems.length > 0) && !editMode && (
          <>
            <div className="flex items-center justify-between mb-4 p-3 bg-dark-800 rounded-lg">
              <div className="flex items-center gap-2 text-sm text-gray-400">
                <Wand2 className="w-4 h-4" />
                AI 生成
              </div>
              <div className="flex items-center gap-3">
                <select
                  value={selectedGeneratorId || ''}
                  onChange={(e) => onGeneratorChange(e.target.value ? parseInt(e.target.value) : undefined)}
                  className="px-3 py-1.5 bg-dark-700 border border-dark-600 rounded-lg text-white text-sm"
                >
                  <option value="">选择生成器</option>
                  {availableGenerators.map(g => (
                    <option key={g.id} value={g.id}>{g.name}</option>
                  ))}
                </select>

                <button
                  onClick={handleGenerateBackgroundImage}
                  disabled={generatingBackground}
                  className="flex items-center gap-2 px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-medium transition-colors disabled:opacity-50"
                  title="生成环境参考图（若无提示词将自动生成）"
                >
                  {generatingBackground ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Image className="w-4 h-4" />
                  )}
                  生成参考图
                </button>

                <button
                  onClick={handleGenerateAllPrompts}
                  disabled={generatingAll}
                  className="flex items-center gap-2 px-4 py-1.5 bg-accent-primary hover:bg-accent-primary/90 text-white rounded-lg text-sm font-medium transition-colors disabled:opacity-50"
                >
                  {generatingAll ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Wand2 className="w-4 h-4" />
                  )}
                  批量生成所有提示词
                </button>
              </div>
            </div>

            {/* 环境参考图展示 */}
            {environment && environment.image_url && (
              <div className="mb-6 relative group">
                <img 
                  src={getAudioUrl(environment.image_url)} 
                  className="w-full h-64 object-cover rounded-xl shadow-lg border border-dark-700" 
                  alt="环境参考图"
                />
                <a 
                  href={getAudioUrl(environment.image_url)} 
                  target="_blank"
                  rel="noopener noreferrer"
                  className="absolute inset-0 bg-black/50 opacity-0 group-hover:opacity-100 flex items-center justify-center transition-opacity rounded-xl"
                >
                  <span className="text-white text-sm bg-black/60 px-4 py-2 rounded-lg flex items-center gap-2 backdrop-blur-sm">
                    <Image className="w-4 h-4" />
                    查看大图
                  </span>
                </a>
              </div>
            )}
          </>
        )}
        
        {editMode ? (
          // 编辑模式
          <div className="space-y-6">
            {/* 环境信息编辑 */}
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs text-gray-400 mb-1">地点</label>
                <input
                  type="text"
                  value={editEnvironment.location || ''}
                  onChange={(e) => setEditEnvironment({ ...editEnvironment, location: e.target.value })}
                  className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white text-sm"
                  placeholder="如：室内客厅"
                />
              </div>
              <div>
                <label className="block text-xs text-gray-400 mb-1">时间</label>
                <input
                  type="text"
                  value={editEnvironment.time || ''}
                  onChange={(e) => setEditEnvironment({ ...editEnvironment, time: e.target.value })}
                  className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white text-sm"
                  placeholder="如：黄昏"
                />
              </div>
              <div>
                <label className="block text-xs text-gray-400 mb-1">天气</label>
                <input
                  type="text"
                  value={editEnvironment.weather || ''}
                  onChange={(e) => setEditEnvironment({ ...editEnvironment, weather: e.target.value })}
                  className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white text-sm"
                  placeholder="如：晴天"
                />
              </div>
              <div>
                <label className="block text-xs text-gray-400 mb-1">光线</label>
                <input
                  type="text"
                  value={editEnvironment.lighting || ''}
                  onChange={(e) => setEditEnvironment({ ...editEnvironment, lighting: e.target.value })}
                  className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white text-sm"
                  placeholder="如：柔和自然光"
                />
              </div>
              <div>
                <label className="block text-xs text-gray-400 mb-1">氛围</label>
                <input
                  type="text"
                  value={editEnvironment.atmosphere || ''}
                  onChange={(e) => setEditEnvironment({ ...editEnvironment, atmosphere: e.target.value })}
                  className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white text-sm"
                  placeholder="如：温馨、紧张"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs text-gray-400 mb-1">详细描述</label>
              <textarea
                value={editEnvironment.description || ''}
                onChange={(e) => setEditEnvironment({ ...editEnvironment, description: e.target.value })}
                rows={3}
                className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white text-sm resize-none"
                placeholder="环境的详细描述..."
              />
            </div>
            
            {/* 关键物品编辑 */}
            <div>
              <div className="flex items-center justify-between mb-3">
                <label className="text-sm text-gray-300 font-medium">关键物品</label>
                <button
                  onClick={addKeyItem}
                  className="flex items-center gap-1 text-xs text-emerald-400 hover:text-emerald-300"
                >
                  <Plus className="w-3.5 h-3.5" />
                  添加物品
                </button>
              </div>
              <div className="space-y-3">
                {editKeyItems.map((item, index) => (
                  <div key={index} className="flex gap-3 items-start bg-dark-800 p-3 rounded-lg">
                    <div className="flex-1 grid grid-cols-3 gap-2">
                      <input
                        type="text"
                        value={item.name}
                        onChange={(e) => {
                          const newItems = [...editKeyItems];
                          newItems[index] = { ...item, name: e.target.value };
                          setEditKeyItems(newItems);
                        }}
                        className="px-2 py-1.5 bg-dark-700 border border-dark-600 rounded text-white text-sm"
                        placeholder="物品名称"
                      />
                      <input
                        type="text"
                        value={item.description || ''}
                        onChange={(e) => {
                          const newItems = [...editKeyItems];
                          newItems[index] = { ...item, description: e.target.value };
                          setEditKeyItems(newItems);
                        }}
                        className="px-2 py-1.5 bg-dark-700 border border-dark-600 rounded text-white text-sm"
                        placeholder="物品描述"
                      />
                      <input
                        type="text"
                        value={item.significance || ''}
                        onChange={(e) => {
                          const newItems = [...editKeyItems];
                          newItems[index] = { ...item, significance: e.target.value };
                          setEditKeyItems(newItems);
                        }}
                        className="px-2 py-1.5 bg-dark-700 border border-dark-600 rounded text-white text-sm"
                        placeholder="作用/意义"
                      />
                    </div>
                    <button
                      onClick={() => removeKeyItem(index)}
                      className="p-1 text-gray-500 hover:text-red-400 transition-colors"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ))}
                {editKeyItems.length === 0 && (
                  <p className="text-gray-500 text-sm text-center py-4">暂无物品，点击上方"添加物品"按钮</p>
                )}
              </div>
            </div>
            
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setEditMode(false)}
                className="px-4 py-2 bg-dark-700 hover:bg-dark-600 text-white rounded-lg text-sm font-medium transition-colors"
              >
                取消
              </button>
              <button
                onClick={handleSave}
                className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-sm font-medium transition-colors"
              >
                保存
              </button>
            </div>
          </div>
        ) : environment || keyItems.length > 0 ? (
          // 显示模式
          <div className="space-y-6">
            {/* 环境信息展示 */}
            {environment && (
              <div className="flex flex-wrap gap-4">
                {environment.location && (
                  <div className="flex-1 min-w-[150px] bg-dark-800 rounded-lg p-3">
                    <div className="flex items-center gap-2 text-xs text-gray-400 mb-1">
                      <MapPin className="w-3.5 h-3.5" />
                      地点
                    </div>
                    <p className="text-white text-sm">{environment.location}</p>
                  </div>
                )}
                {environment.time && (
                  <div className="flex-1 min-w-[120px] bg-dark-800 rounded-lg p-3">
                    <div className="flex items-center gap-2 text-xs text-gray-400 mb-1">
                      <Clock className="w-3.5 h-3.5" />
                      时间
                    </div>
                    <p className="text-white text-sm">{environment.time}</p>
                  </div>
                )}
                {environment.weather && (
                  <div className="flex-1 min-w-[100px] bg-dark-800 rounded-lg p-3">
                    <div className="flex items-center gap-2 text-xs text-gray-400 mb-1">
                      <CloudRain className="w-3.5 h-3.5" />
                      天气
                    </div>
                    <p className="text-white text-sm">{environment.weather}</p>
                  </div>
                )}
                {environment.lighting && (
                  <div className="flex-[2] min-w-[200px] bg-dark-800 rounded-lg p-3">
                    <div className="flex items-center gap-2 text-xs text-gray-400 mb-1">
                      <Sun className="w-3.5 h-3.5" />
                      光线
                    </div>
                    <p className="text-white text-sm">{environment.lighting}</p>
                  </div>
                )}
                {environment.atmosphere && (
                  <div className="flex-[2] min-w-[200px] bg-dark-800 rounded-lg p-3">
                    <div className="flex items-center gap-2 text-xs text-gray-400 mb-1">
                      <Sparkles className="w-3.5 h-3.5" />
                      氛围
                    </div>
                    <p className="text-white text-sm">{environment.atmosphere}</p>
                  </div>
                )}
              </div>
            )}
            
            {/* 环境描述与提示词 */}
            {environment && (
              <div className="bg-dark-800 rounded-lg p-4">
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2 text-sm font-medium text-gray-300">
                    <MapPin className="w-4 h-4 text-emerald-400" />
                    环境描述
                  </div>
                  <button
                    onClick={handleGenerateEnvironmentPrompt}
                    disabled={generatingEnvPrompt}
                    className="flex items-center gap-1 px-2 py-1 bg-dark-700 hover:bg-dark-600 text-gray-300 hover:text-white rounded text-xs transition-colors disabled:opacity-50"
                    title="生成环境提示词"
                  >
                    {generatingEnvPrompt ? (
                      <Loader2 className="w-3 h-3 animate-spin" />
                    ) : (
                      <Wand2 className="w-3 h-3" />
                    )}
                    生成提示词
                  </button>
                </div>
                {environment.description && (
                  <p className="text-gray-300 text-sm leading-relaxed mb-3">{environment.description}</p>
                )}
                {scene.environment_prompt && (
                  <div className="mt-3 pt-3 border-t border-dark-700">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-xs text-gray-500">环境提示词</span>
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => onTranslate('env-prompt', scene.environment_prompt!)}
                          disabled={translating.has('env-prompt')}
                          className="text-gray-400 hover:text-blue-400 transition-colors disabled:opacity-50"
                          title="翻译"
                        >
                          {translating.has('env-prompt') ? (
                            <Loader2 className="w-3.5 h-3.5 animate-spin" />
                          ) : (
                            <Languages className="w-3.5 h-3.5" />
                          )}
                        </button>
                        <button
                          onClick={() => copyToClipboard(scene.environment_prompt!, 'env-prompt')}
                          className="text-gray-400 hover:text-white transition-colors"
                        >
                          {copied === 'env-prompt' ? (
                            <Check className="w-3.5 h-3.5 text-green-500" />
                          ) : (
                            <Copy className="w-3.5 h-3.5" />
                          )}
                        </button>
                      </div>
                    </div>
                    <p className="text-gray-300 text-xs font-mono leading-relaxed">{scene.environment_prompt}</p>
                    {translations['env-prompt'] && (
                      <p className="text-blue-400 text-xs mt-2 leading-relaxed border-l-2 border-blue-500 pl-2">
                        {translations['env-prompt']}
                      </p>
                    )}
                  </div>
                )}
              </div>
            )}
            
            {/* 关键物品展示 */}
            {keyItems.length > 0 && (
              <div>
                <h3 className="text-sm font-medium text-gray-300 flex items-center gap-2 mb-3">
                  <Package className="w-4 h-4 text-amber-400" />
                  关键物品
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {keyItems.map((item, index) => (
                    <div key={index} className="bg-dark-800 rounded-lg p-4">
                      <div className="flex items-start justify-between mb-2">
                        <div className="font-medium text-white text-sm">{item.name}</div>
                        <button
                          onClick={() => handleGenerateItemPrompt(index)}
                          disabled={generatingItemIndex === index}
                          className="flex items-center gap-1 px-2 py-1 bg-dark-700 hover:bg-dark-600 text-gray-300 hover:text-white rounded text-xs transition-colors disabled:opacity-50"
                        >
                          {generatingItemIndex === index ? (
                            <Loader2 className="w-3 h-3 animate-spin" />
                          ) : (
                            <Wand2 className="w-3 h-3" />
                          )}
                          生成
                        </button>
                      </div>
                      {item.description && (
                        <p className="text-gray-400 text-xs mb-1">{item.description}</p>
                      )}
                      {item.significance && (
                        <p className="text-amber-400/80 text-xs mb-2">作用：{item.significance}</p>
                      )}
                      {item.prompt && (
                        <div className="mt-3 pt-3 border-t border-dark-700">
                          <div className="flex items-center justify-between mb-1">
                            <span className="text-xs text-gray-500">提示词</span>
                            <div className="flex items-center gap-2">
                              <button
                                onClick={() => onTranslate(`item-${index}-prompt`, item.prompt!)}
                                disabled={translating.has(`item-${index}-prompt`)}
                                className="text-gray-400 hover:text-blue-400 transition-colors disabled:opacity-50"
                                title="翻译"
                              >
                                {translating.has(`item-${index}-prompt`) ? (
                                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                                ) : (
                                  <Languages className="w-3.5 h-3.5" />
                                )}
                              </button>
                              <button
                                onClick={() => copyToClipboard(item.prompt!, `item-${index}`)}
                                className="text-gray-400 hover:text-white transition-colors"
                              >
                                {copied === `item-${index}` ? (
                                  <Check className="w-3.5 h-3.5 text-green-500" />
                                ) : (
                                  <Copy className="w-3.5 h-3.5" />
                                )}
                              </button>
                            </div>
                          </div>
                          <p className="text-gray-300 text-xs font-mono leading-relaxed">{item.prompt}</p>
                          {translations[`item-${index}-prompt`] && (
                            <p className="text-blue-400 text-xs mt-2 leading-relaxed border-l-2 border-blue-500 pl-2">
                              {translations[`item-${index}-prompt`]}
                            </p>
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
            
          </div>
        ) : (
          // 空状态
          <div className="text-center py-12">
            <MapPin className="w-16 h-16 mx-auto mb-3 text-gray-600" />
            <p className="text-gray-400 mb-2">暂无环境信息</p>
            <p className="text-sm text-gray-500 mb-4">
              点击「AI 提取」从场景内容中自动识别环境和关键物品
            </p>
            <button
              onClick={handleExtract}
              disabled={extracting}
              className="inline-flex items-center gap-2 px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-sm font-medium transition-colors disabled:opacity-50"
            >
              {extracting ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Wand2 className="w-4 h-4" />
              )}
              AI 提取环境信息
            </button>
          </div>
        )}
        
        {/* 提示信息 */}
        <div className="mt-6 bg-dark-900/50 rounded-lg p-3 text-xs text-gray-500">
          <p className="font-medium mb-1">💡 环境与物品说明：</p>
          <ul className="list-disc list-inside space-y-0.5">
            <li>AI会从场景内容中自动识别环境信息（地点、时间、光线等）和关键物品</li>
            <li>环境信息会在生成首尾帧和视频提示词时作为参考</li>
            <li>可以手动编辑环境信息和关键物品</li>
            <li>环境提示词可以用于生成更一致的场景画面</li>
          </ul>
        </div>
      </div>
    </motion.div>
  );
}
