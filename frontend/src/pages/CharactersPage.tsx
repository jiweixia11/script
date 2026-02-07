import { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  ArrowLeft, Plus, Edit3, Trash2, Save, X, Loader2, 
  Wand2, User, Copy, Check, Users, Languages, ChevronDown, ChevronUp, Mic, Play, Square, Volume2, CheckSquare, Square as SquareIcon,
  Upload, Image as ImageIcon
} from 'lucide-react';
import toast from 'react-hot-toast';
import { characterApi, scriptApi, sceneApi, generatorApi, audioApi } from '../services/api';
import { useGeneration } from '../contexts/GenerationContext';
import type { Character, Script, PromptGenerator } from '../types';

const roleTypeLabels: Record<string, string> = {
  protagonist: '主角',
  antagonist: '反派',
  supporting: '配角',
  minor: '龙套',
  narrator: '旁白',
};

const roleTypeColors: Record<string, string> = {
  protagonist: 'bg-accent-primary/10 text-accent-primary border-accent-primary/20',
  antagonist: 'bg-accent-rose/10 text-accent-rose border-accent-rose/20',
  supporting: 'bg-accent-secondary/10 text-accent-secondary border-accent-secondary/20',
  minor: 'bg-gray-500/10 text-gray-400 border-gray-500/20',
  narrator: 'bg-accent-cyan/10 text-accent-cyan border-accent-cyan/20',
};

export default function CharactersPage() {
  const { scriptId } = useParams<{ scriptId: string }>();
  const { addTask, finishTaskById } = useGeneration();
  const [script, setScript] = useState<Script | null>(null);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [loading, setLoading] = useState(true);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [generating, setGenerating] = useState<Set<number>>(new Set());
  const [batchGenerating, setBatchGenerating] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);
  const [deletingCharacter, setDeletingCharacter] = useState<Set<number>>(new Set());
  const [confirmingDeleteId, setConfirmingDeleteId] = useState<number | null>(null);
  
  // 角色提示词生成器列表
  const [characterGenerators, setCharacterGenerators] = useState<PromptGenerator[]>([]);
  const [selectedGeneratorId, setSelectedGeneratorId] = useState<number | null>(null);
  
  // 多选状态
  const [selectedCharacterIds, setSelectedCharacterIds] = useState<Set<number>>(new Set());
  
  // 翻译状态
  const [translations, setTranslations] = useState<Record<string, string>>({});
  const [translating, setTranslating] = useState<Set<string>>(new Set());
  
  // 展开状态
  const [expandedPrompts, setExpandedPrompts] = useState<Set<number>>(new Set());

  // 图片处理状态
  const [imageGenerating, setImageGenerating] = useState<Set<number>>(new Set());
  const [uploadingImage, setUploadingImage] = useState<Set<number>>(new Set());
  const [deletingImage, setDeletingImage] = useState<Set<number>>(new Set());
  const [imageModel, setImageModel] = useState<string>('jimo'); // 图片生成模型

  // 配音相关
  const [voices, setVoices] = useState<Array<{ id: string; name: string; gender: string; style: string }>>([]);
  const [playingAudio, setPlayingAudio] = useState<HTMLAudioElement | null>(null);
  const [loadingVoices, setLoadingVoices] = useState(false);
  const [previewingVoice, setPreviewingVoice] = useState(false);

  const emptyForm = {
    name: '',
    alias: '',
    role_type: 'supporting',
    age: '',
    gender: '',
    occupation: '',
    appearance: '',
    personality: '',
    background: '',
    motivation: '',
    relationships: '',
    voice_id: '',
    voice_name: '',
  };

  const [formData, setFormData] = useState(emptyForm);

  useEffect(() => {
    if (scriptId) {
      loadData(parseInt(scriptId));
    }
  }, [scriptId]);

  const loadData = async (id: number) => {
    try {
      const [scriptData, charactersData, generators, voicesData] = await Promise.all([
        scriptApi.get(id),
        characterApi.listByScript(id),
        generatorApi.list(),  // 获取所有生成器
        audioApi.listVoices(), // 获取所有音色
      ]);
      setScript(scriptData);
      setCharacters(charactersData);
      setVoices(voicesData);
      
      // 加载已保存的翻译
      const savedTranslations: Record<string, string> = {};
      charactersData.forEach((char: Character) => {
        if (char.translations) {
          Object.entries(char.translations).forEach(([key, value]) => {
            savedTranslations[`char-${char.id}-${key}`] = value;
          });
          // 兼容旧格式
          if (char.translations['appearance_prompt']) {
            savedTranslations[`char-${char.id}`] = char.translations['appearance_prompt'];
          }
        }
      });
      setTranslations(savedTranslations);
      
      // 筛选出角色类型的生成器
      const charGens = generators.filter(
        (g: PromptGenerator) => g.target_type === 'character' && g.is_active
      );
      setCharacterGenerators(charGens);
      
      // 设置默认选中的生成器
      if (charGens.length > 0) {
        const defaultGen = charGens.find((g: PromptGenerator) => g.is_default) || charGens[0];
        setSelectedGeneratorId(defaultGen.id);
      }
    } catch (error) {
      console.error('加载失败:', error);
      toast.error('加载数据失败');
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async () => {
    if (!formData.name || !scriptId) {
      toast.error('请填写角色名称');
      return;
    }

    try {
      const newChar = await characterApi.create(parseInt(scriptId), formData);
      setCharacters([...characters, newChar]);
      toast.success('角色创建成功');
      setShowCreate(false);
      setFormData(emptyForm);
    } catch (error) {
      toast.error('创建失败');
    }
  };

  const handleUpdate = async () => {
    if (!editingId) return;

    try {
      const updated = await characterApi.update(editingId, formData);
      setCharacters(characters.map(c => c.id === editingId ? updated : c));
      toast.success('更新成功');
      setEditingId(null);
    } catch (error) {
      toast.error('更新失败');
    }
  };

  const handleDelete = async (id: number) => {
    try {
      setDeletingCharacter(prev => {
        const next = new Set(prev);
        next.add(id);
        return next;
      });
      await characterApi.delete(id);
      setCharacters(characters.filter(c => c.id !== id));
      toast.success('删除成功');
    } catch (error) {
      toast.error('删除失败');
    } finally {
      setConfirmingDeleteId(null);
      setDeletingCharacter(prev => {
        const next = new Set(prev);
        next.delete(id);
        return next;
      });
    }
  };

  const handleGeneratePrompt = async (characterId: number) => {
    if (!selectedGeneratorId) {
      toast.error('请先选择提示词生成器');
      return;
    }
    
    const generator = characterGenerators.find(g => g.id === selectedGeneratorId);
    if (!generator) {
      toast.error('未找到选中的生成器');
      return;
    }
    
    // 添加当前角色到生成中集合
    setGenerating(prev => {
      const next = new Set(prev);
      next.add(characterId);
      return next;
    });
    const ch = characters.find(c => c.id === characterId);
    addTask(`character-${characterId}`, 'batch', `正在为角色「${ch?.name || characterId}」生成提示词...`, script?.title);
    
    try {
      const updated = await characterApi.generatePrompt(characterId, generator.model_type);
      setCharacters(characters.map(c => c.id === characterId ? updated : c));
      // 清除该角色的翻译缓存
      setTranslations(prev => {
        const next = { ...prev };
        delete next[`char-${characterId}`];
        return next;
      });
      toast.success(`使用「${generator.name}」生成提示词成功`);
    } catch (error) {
      toast.error('生成失败');
    } finally {
      finishTaskById(`character-${characterId}`);
      // 从生成中集合移除当前角色
      setGenerating(prev => {
        const next = new Set(prev);
        next.delete(characterId);
        return next;
      });
    }
  };

  const handleBatchGenerate = async () => {
    if (!scriptId) return;
    if (!selectedGeneratorId) {
      toast.error('请先选择提示词生成器');
      return;
    }
    
    const generator = characterGenerators.find(g => g.id === selectedGeneratorId);
    if (!generator) {
      toast.error('未找到选中的生成器');
      return;
    }
    
    setBatchGenerating(true);
    addTask(`characters-${scriptId}-all`, 'batch', '正在为全部角色生成提示词...', script?.title);
    try {
      const result = await characterApi.batchGeneratePrompts(parseInt(scriptId), generator.model_type);
      toast.success(result.message);
      setTranslations({}); // 清空所有翻译缓存
      loadData(parseInt(scriptId));
    } catch (error) {
      toast.error('批量生成失败');
    } finally {
      setBatchGenerating(false);
      finishTaskById(`characters-${scriptId}-all`);
    }
  };

  const handleSelectedBatchGenerate = async () => {
    if (selectedCharacterIds.size === 0) {
      toast.error('请至少选择一个角色');
      return;
    }
    if (!selectedGeneratorId) {
      toast.error('请先选择提示词生成器');
      return;
    }
    
    const generator = characterGenerators.find(g => g.id === selectedGeneratorId);
    if (!generator) {
      toast.error('未找到选中的生成器');
      return;
    }
    
    setBatchGenerating(true);
    addTask(`characters-${scriptId}-selected`, 'batch', '正在为选中角色生成提示词...', script?.title);
    try {
      const result = await characterApi.batchGenerateSelected(
        Array.from(selectedCharacterIds),
        generator.model_type
      );
      toast.success(result.message);
      setSelectedCharacterIds(new Set()); // 清空选中状态
      setTranslations({}); // 清空所有翻译缓存
      loadData(parseInt(scriptId!));
    } catch (error) {
      toast.error('批量生成失败');
    } finally {
      setBatchGenerating(false);
      finishTaskById(`characters-${scriptId}-selected`);
    }
  };

  const toggleCharacterSelection = (characterId: number) => {
    setSelectedCharacterIds(prev => {
      const next = new Set(prev);
      if (next.has(characterId)) {
        next.delete(characterId);
      } else {
        next.add(characterId);
      }
      return next;
    });
  };

  const toggleSelectAll = () => {
    if (selectedCharacterIds.size === characters.length) {
      setSelectedCharacterIds(new Set());
    } else {
      setSelectedCharacterIds(new Set(characters.map(c => c.id)));
    }
  };

  const handleTranslate = async (key: string, text: string, characterId: number) => {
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
      await characterApi.saveTranslation(characterId, 'appearance_prompt', translation);
      toast.success('翻译已保存');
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

  const handleUploadImage = async (characterId: number, file: File) => {
    setUploadingImage(prev => new Set(prev).add(characterId));
    try {
      const updated = await characterApi.uploadImage(characterId, file, 'reference');
      setCharacters(characters.map(c => c.id === characterId ? updated : c));
      toast.success('上传参考图成功');
    } catch (error) {
      toast.error('上传失败');
    } finally {
      setUploadingImage(prev => {
        const next = new Set(prev);
        next.delete(characterId);
        return next;
      });
    }
  };

  const handleGenerateCharacterImage = async (characterId: number) => {
    setImageGenerating(prev => new Set(prev).add(characterId));
    try {
      // 目前默认使用 jimo 模型生成图片
      const modelType = 'jimo';
      
      const updated = await characterApi.generateImage(characterId, modelType);
      
      // Force image refresh by appending a timestamp
      if (updated.generated_image) {
        const timestamp = new Date().getTime();
        const separator = updated.generated_image.includes('?') ? '&' : '?';
        updated.generated_image = `${updated.generated_image}${separator}t=${timestamp}`;
      }

      setCharacters(characters.map(c => c.id === characterId ? updated : c));
      toast.success('生成角色图成功');
    } catch (error) {
      console.error(error);
      toast.error('生成失败');
    } finally {
      setImageGenerating(prev => {
        const next = new Set(prev);
        next.delete(characterId);
        return next;
      });
    }
  };
  
  const handleDeleteGeneratedImage = async (characterId: number) => {
    setDeletingImage(prev => new Set(prev).add(characterId));
    try {
      const updated = await characterApi.deleteImage(characterId, 'generated');
      setCharacters(characters.map(c => c.id === characterId ? updated : c));
      toast.success('已删除生成图');
    } catch (error) {
      toast.error('删除失败');
    } finally {
      setDeletingImage(prev => {
        const next = new Set(prev);
        next.delete(characterId);
        return next;
      });
    }
  };

  const togglePromptExpand = (characterId: number) => {
    setExpandedPrompts(prev => {
      const next = new Set(prev);
      if (next.has(characterId)) {
        next.delete(characterId);
      } else {
        next.add(characterId);
      }
      return next;
    });
  };

  const startEdit = (character: Character) => {
    setEditingId(character.id);
    setFormData({
      name: character.name,
      alias: character.alias || '',
      role_type: character.role_type || 'supporting',
      age: character.age || '',
      gender: character.gender || '',
      occupation: character.occupation || '',
      appearance: character.appearance || '',
      personality: character.personality || '',
      background: character.background || '',
      motivation: character.motivation || '',
      relationships: character.relationships || '',
      voice_id: character.voice_id || '',
      voice_name: character.voice_name || '',
    });
    setShowCreate(false);
  };

  const handlePreviewVoice = async () => {
    if (!formData.voice_id) {
      toast.error('请先选择音色');
      return;
    }

    if (playingAudio) {
      playingAudio.pause();
      setPlayingAudio(null);
      return;
    }

    setPreviewingVoice(true);
    try {
      const text = formData.appearance || formData.personality || `你好，我是${formData.name}。`;
      // 截取前50个字符作为试听文本
      const previewText = text.substring(0, 50);
      
      const result = await audioApi.preview(previewText, formData.voice_id);
      
      const audio = new Audio(result.audio_url);
      audio.onended = () => setPlayingAudio(null);
      audio.onerror = (e) => {
        console.error('Audio playback error:', e);
        setPlayingAudio(null);
        toast.error('播放失败: 无法加载音频');
      };
      
      try {
        await audio.play();
        setPlayingAudio(audio);
      } catch (playError) {
        console.error('Play failed:', playError);
        setPlayingAudio(null);
        toast.error('播放失败');
      }
    } catch (error) {
      console.error('试听失败:', error);
      toast.error('试听失败');
    } finally {
      setPreviewingVoice(false);
    }
  };

  const cancelEdit = () => {
    setEditingId(null);
    setShowCreate(false);
    setFormData(emptyForm);
  };

  const copyToClipboard = async (text: string, key: string) => {
    await navigator.clipboard.writeText(text);
    setCopied(key);
    toast.success('已复制到剪贴板');
    setTimeout(() => setCopied(null), 2000);
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="w-8 h-8 border-2 border-accent-primary border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  return (
    <div>
      {/* 页面标题 */}
      <div className="flex items-center gap-4 mb-6">
        <Link
          to={`/scripts/${scriptId}`}
          className="p-2 rounded-lg hover:bg-dark-700 text-gray-400 hover:text-white transition-colors"
        >
          <ArrowLeft className="w-5 h-5" />
        </Link>
        <div className="flex-1">
          <h1 className="text-3xl font-display font-bold text-white mb-1">角色管理</h1>
          <p className="text-gray-400">{script?.title}</p>
        </div>
        <div className="flex items-start gap-4">
          {/* 图片生成模型选择 */}
          <div className="flex flex-col gap-1">
            <label className="text-xs text-gray-400">生成图片的基座模型</label>
            <div className="relative">
              <select
                value={imageModel}
                onChange={(e) => setImageModel(e.target.value)}
                className="appearance-none px-3 py-2 pr-8 bg-dark-700 border border-dark-600 rounded-lg text-white text-sm min-w-[120px]"
                title="选择图片生成模型"
              >
                <option value="jimo">即梦 (Jimo)</option>
                <option value="kling">可灵 (Kling)</option>
                <option value="flux">Flux</option>
                <option value="midjourney">Midjourney</option>
              </select>
              <ChevronDown className="absolute right-2 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400 pointer-events-none" />
            </div>
          </div>

          {/* 批量生成模型选择 */}
          <div className="flex flex-col gap-1">
            <label className="text-xs text-gray-400">生成提示词的生成器</label>
            <div className="relative">
              <select
                value={selectedGeneratorId || ''}
                onChange={(e) => setSelectedGeneratorId(parseInt(e.target.value))}
                className="appearance-none px-3 py-2 pr-8 bg-dark-700 border border-dark-600 rounded-lg text-white text-sm min-w-[180px]"
                title="选择提示词生成器"
              >
                {characterGenerators.length === 0 ? (
                  <option value="">暂无角色生成器</option>
                ) : (
                  characterGenerators.map(gen => (
                    <option key={gen.id} value={gen.id}>
                      {gen.name} ({gen.model_type})
                    </option>
                  ))
                )}
              </select>
              <ChevronDown className="absolute right-2 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400 pointer-events-none" />
            </div>
          </div>
          {selectedCharacterIds.size > 0 && (
            <button
              onClick={handleSelectedBatchGenerate}
              disabled={batchGenerating}
              className="flex items-center gap-2 px-4 py-2 bg-accent-primary hover:bg-accent-primary/90 text-white rounded-xl font-medium transition-colors disabled:opacity-50"
            >
              {batchGenerating ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Wand2 className="w-4 h-4" />
              )}
              生成选中 ({selectedCharacterIds.size})
            </button>
          )}
          <button
            onClick={handleBatchGenerate}
            disabled={batchGenerating || characters.length === 0}
            className="flex items-center gap-2 px-4 py-2 bg-accent-secondary hover:bg-accent-secondary/90 text-white rounded-xl font-medium transition-colors disabled:opacity-50"
          >
            {batchGenerating ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Wand2 className="w-4 h-4" />
            )}
            批量生成全部
          </button>
          <button
            onClick={() => {
              setShowCreate(true);
              setEditingId(null);
              setFormData(emptyForm);
            }}
            className="flex items-center gap-2 px-5 py-2.5 bg-accent-primary hover:bg-accent-primary/90 text-white rounded-xl font-medium transition-colors btn-glow"
          >
            <Plus className="w-5 h-5" />
            添加角色
          </button>
        </div>
      </div>

      {/* 创建/编辑表单 */}
      <AnimatePresence>
        {(showCreate || editingId) && (
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            className="glass rounded-xl p-6 mb-6"
          >
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold text-white">
                {editingId ? '编辑角色' : '添加新角色'}
              </h2>
              <button
                onClick={cancelEdit}
                className="p-2 rounded-lg hover:bg-dark-700 text-gray-400 hover:text-white transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
              <div>
                <label className="block text-sm text-gray-400 mb-1">角色名称 *</label>
                <input
                  type="text"
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  className="w-full px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white"
                  placeholder="角色名称"
                />
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">别名</label>
                <input
                  type="text"
                  value={formData.alias}
                  onChange={(e) => setFormData({ ...formData, alias: e.target.value })}
                  className="w-full px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white"
                  placeholder="昵称或别名"
                />
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">角色类型</label>
                <select
                  value={formData.role_type}
                  onChange={(e) => setFormData({ ...formData, role_type: e.target.value })}
                  className="w-full px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white"
                >
                  <option value="protagonist">主角</option>
                  <option value="antagonist">反派</option>
                  <option value="supporting">配角</option>
                  <option value="minor">龙套</option>
                  <option value="narrator">旁白</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-4">
              <div>
                <label className="block text-sm text-gray-400 mb-1">年龄</label>
                <input
                  type="text"
                  value={formData.age}
                  onChange={(e) => setFormData({ ...formData, age: e.target.value })}
                  className="w-full px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white"
                  placeholder="如：25岁"
                />
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">性别</label>
                <select
                  value={formData.gender}
                  onChange={(e) => setFormData({ ...formData, gender: e.target.value })}
                  className="w-full px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white"
                >
                  <option value="">未指定</option>
                  <option value="male">男</option>
                  <option value="female">女</option>
                  <option value="other">其他</option>
                </select>
              </div>
              <div className="md:col-span-2">
                <label className="block text-sm text-gray-400 mb-1">职业</label>
                <input
                  type="text"
                  value={formData.occupation}
                  onChange={(e) => setFormData({ ...formData, occupation: e.target.value })}
                  className="w-full px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white"
                  placeholder="角色的职业"
                />
              </div>
            </div>

            <div className="mb-4">
              <label className="block text-sm text-gray-400 mb-1">角色音色</label>
              <div className="flex gap-2">
                <div className="relative flex-1">
                  <select
                    value={formData.voice_id}
                    onChange={(e) => {
                      const voice = voices.find(v => v.id === e.target.value);
                      setFormData({ 
                        ...formData, 
                        voice_id: e.target.value,
                        voice_name: voice ? voice.name : ''
                      });
                    }}
                    className="w-full px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white appearance-none"
                  >
                    <option value="">选择音色...</option>
                    {voices.map(voice => (
                      <option key={voice.id} value={voice.id}>
                        {voice.name} ({voice.gender === 'Male' ? '男' : '女'}) - {voice.style}
                      </option>
                    ))}
                  </select>
                  <ChevronDown className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400 pointer-events-none" />
                </div>
                <button
                  type="button"
                  onClick={handlePreviewVoice}
                  disabled={!formData.voice_id || previewingVoice}
                  className={`px-4 py-2 rounded-lg flex items-center gap-2 transition-colors min-w-[100px] justify-center ${
                    playingAudio 
                      ? 'bg-red-500/10 text-red-500 hover:bg-red-500/20' 
                      : 'bg-accent-primary/10 text-accent-primary hover:bg-accent-primary/20'
                  } disabled:opacity-50 disabled:cursor-not-allowed`}
                  title="试听音色"
                >
                  {previewingVoice ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : playingAudio ? (
                    <>
                      <Square className="w-4 h-4 fill-current" />
                      停止
                    </>
                  ) : (
                    <>
                      <Volume2 className="w-4 h-4" />
                      试听
                    </>
                  )}
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
              <div>
                <label className="block text-sm text-gray-400 mb-1">外貌描述</label>
                <textarea
                  value={formData.appearance}
                  onChange={(e) => setFormData({ ...formData, appearance: e.target.value })}
                  className="w-full h-24 px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white resize-none"
                  placeholder="详细描述角色的外貌特征..."
                />
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">性格特点</label>
                <textarea
                  value={formData.personality}
                  onChange={(e) => setFormData({ ...formData, personality: e.target.value })}
                  className="w-full h-24 px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white resize-none"
                  placeholder="描述角色的性格..."
                />
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
              <div>
                <label className="block text-sm text-gray-400 mb-1">背景故事</label>
                <textarea
                  value={formData.background}
                  onChange={(e) => setFormData({ ...formData, background: e.target.value })}
                  className="w-full h-24 px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white resize-none"
                  placeholder="角色的背景故事..."
                />
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">动机/目标</label>
                <textarea
                  value={formData.motivation}
                  onChange={(e) => setFormData({ ...formData, motivation: e.target.value })}
                  className="w-full h-24 px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white resize-none"
                  placeholder="角色的动机和目标..."
                />
              </div>
            </div>

            <div className="mb-4">
              <label className="block text-sm text-gray-400 mb-1">与其他角色的关系</label>
              <textarea
                value={formData.relationships}
                onChange={(e) => setFormData({ ...formData, relationships: e.target.value })}
                className="w-full h-20 px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white resize-none"
                placeholder="描述与其他角色的关系..."
              />
            </div>

            <div className="flex justify-end gap-2">
              <button
                onClick={cancelEdit}
                className="px-4 py-2 text-gray-400 hover:text-white transition-colors"
              >
                取消
              </button>
              <button
                onClick={editingId ? handleUpdate : handleCreate}
                className="flex items-center gap-2 px-5 py-2 bg-accent-primary text-white rounded-lg font-medium"
              >
                <Save className="w-4 h-4" />
                {editingId ? '更新' : '创建'}
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 角色列表 */}
      {characters.length === 0 ? (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass rounded-2xl p-12 text-center"
        >
          <Users className="w-16 h-16 text-gray-600 mx-auto mb-4" />
          <h3 className="text-xl font-semibold text-white mb-2">还没有角色</h3>
          <p className="text-gray-400 mb-6">为剧本添加角色来丰富故事</p>
          <button
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-2 px-6 py-3 bg-accent-primary text-white rounded-xl font-medium btn-glow"
          >
            <Plus className="w-5 h-5" />
            添加第一个角色
          </button>
        </motion.div>
      ) : (
        <div className="grid gap-4">
          {/* 全选控制 */}
          {characters.length > 0 && (
            <div className="glass rounded-xl p-4 mb-2">
              <button
                onClick={toggleSelectAll}
                className="flex items-center gap-2 text-gray-400 hover:text-white transition-colors"
              >
                {selectedCharacterIds.size === characters.length ? (
                  <CheckSquare className="w-5 h-5 text-accent-primary" />
                ) : (
                  <SquareIcon className="w-5 h-5" />
                )}
                <span className="text-sm">
                  {selectedCharacterIds.size === characters.length ? '取消全选' : '全选'}
                  {selectedCharacterIds.size > 0 && ` (已选择 ${selectedCharacterIds.size})`}
                </span>
              </button>
            </div>
          )}
          {characters.map((character, index) => (
            <motion.div
              key={character.id}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.05 }}
              className="glass rounded-xl p-6"
            >
              <div className="flex items-start gap-4">
                {/* 多选复选框 */}
                <button
                  onClick={() => toggleCharacterSelection(character.id)}
                  className="mt-1 flex-shrink-0 text-gray-400 hover:text-accent-primary transition-colors"
                  title={selectedCharacterIds.has(character.id) ? '取消选择' : '选择'}
                >
                  {selectedCharacterIds.has(character.id) ? (
                    <CheckSquare className="w-5 h-5 text-accent-primary" />
                  ) : (
                    <SquareIcon className="w-5 h-5" />
                  )}
                </button>
                {/* 角色头像占位 */}
                <div className="w-16 h-16 rounded-xl bg-dark-700 flex items-center justify-center flex-shrink-0">
                  <User className="w-8 h-8 text-gray-500" />
                </div>

                {/* 角色信息 */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-3 mb-2">
                    <h3 className="text-xl font-semibold text-white">{character.name}</h3>
                    {character.alias && (
                      <span className="text-gray-500">({character.alias})</span>
                    )}
                    {character.role_type && (
                      <span className={`px-2 py-0.5 text-xs rounded-full border ${roleTypeColors[character.role_type] || roleTypeColors.minor}`}>
                        {roleTypeLabels[character.role_type] || character.role_type}
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-4 text-sm text-gray-400 mb-3">
                    {character.age && <span>年龄: {character.age}</span>}
                    {character.gender && <span>性别: {character.gender === 'male' ? '男' : character.gender === 'female' ? '女' : '其他'}</span>}
                    {character.occupation && <span>职业: {character.occupation}</span>}
                    {character.voice_name && (
                      <span className="flex items-center gap-1 text-accent-cyan">
                        <Mic className="w-3.5 h-3.5" />
                        音色: {character.voice_name}
                      </span>
                    )}
                  </div>

                  {/* 角色图片管理 */}
                  <div className="flex gap-4 mb-4">
                    {/* 参考图 */}
                    <div className="relative group">
                      <div className="w-24 h-32 bg-dark-800 rounded-lg overflow-hidden border border-dark-600 flex items-center justify-center">
                        {character.reference_image ? (
                          <img 
                            src={character.reference_image} 
                            alt="Reference" 
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <div className="text-center p-2">
                            <User className="w-8 h-8 text-gray-600 mx-auto mb-1" />
                            <span className="text-xs text-gray-500">参考图</span>
                          </div>
                        )}
                        
                        {/* 上传遮罩 */}
                        <label className="absolute inset-0 bg-black/50 opacity-0 group-hover:opacity-100 flex items-center justify-center cursor-pointer transition-opacity">
                          <input 
                            type="file" 
                            className="hidden" 
                            accept="image/*"
                            onChange={(e) => {
                              const file = e.target.files?.[0];
                              if (file) handleUploadImage(character.id, file);
                            }}
                            disabled={uploadingImage.has(character.id)}
                          />
                          {uploadingImage.has(character.id) ? (
                            <Loader2 className="w-6 h-6 text-white animate-spin" />
                          ) : (
                            <div className="text-center text-white">
                              <Upload className="w-6 h-6 mx-auto mb-1" />
                              <span className="text-xs">上传</span>
                            </div>
                          )}
                        </label>
                      </div>
                    </div>

                    {/* 生成图 */}
                    <div className="relative group">
                      <div className="w-24 h-32 bg-dark-800 rounded-lg overflow-hidden border border-dark-600 flex items-center justify-center">
                        {character.generated_image ? (
                          <img 
                            src={character.generated_image} 
                            alt="Generated" 
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <div className="text-center p-2">
                            <ImageIcon className="w-8 h-8 text-gray-600 mx-auto mb-1" />
                            <span className="text-xs text-gray-500">生成图</span>
                          </div>
                        )}
                        
                        {/* 生成按钮遮罩 */}
                        <div className={`absolute inset-0 bg-black/50 flex items-center justify-center transition-opacity ${character.generated_image ? 'opacity-0 group-hover:opacity-100' : 'opacity-100'}`}>
                          <button 
                            onClick={() => handleGenerateCharacterImage(character.id)}
                            disabled={imageGenerating.has(character.id)}
                            className="text-white hover:text-accent-primary transition-colors"
                          >
                            {imageGenerating.has(character.id) ? (
                              <Loader2 className="w-6 h-6 animate-spin" />
                            ) : (
                              <div className="text-center">
                                <Wand2 className="w-6 h-6 mx-auto mb-1" />
                                <span className="text-xs">{character.generated_image ? '重新生成' : '生成'}</span>
                              </div>
                            )}
                          </button>
                        </div>
                        {character.generated_image && (
                          <button
                            onClick={() => handleDeleteGeneratedImage(character.id)}
                            disabled={deletingImage.has(character.id)}
                            className="absolute top-1 right-1 p-1 rounded bg-black/40 hover:bg-black/60 text-gray-200 hover:text-red-400 transition-colors"
                            title="删除生成图"
                          >
                            {deletingImage.has(character.id) ? (
                              <Loader2 className="w-4 h-4 animate-spin" />
                            ) : (
                              <Trash2 className="w-4 h-4" />
                            )}
                          </button>
                        )}
                      </div>
                    </div>
                  </div>

                  {character.appearance && (
                    <p className="text-sm text-gray-400 mb-2 line-clamp-2">
                      <span className="text-gray-500">外貌：</span>
                      {character.appearance}
                    </p>
                  )}

                  {character.personality && (
                    <p className="text-sm text-gray-400 mb-2 line-clamp-2">
                      <span className="text-gray-500">性格：</span>
                      {character.personality}
                    </p>
                  )}

                  {/* 角色提示词 */}
                  {character.appearance_prompt && (
                    <div className="mt-3 bg-dark-800 rounded-lg overflow-hidden">
                      {/* 提示词头部 */}
                      <button
                        onClick={() => togglePromptExpand(character.id)}
                        className="w-full flex items-center justify-between p-3 hover:bg-dark-700 transition-colors"
                      >
                        <span className="text-xs text-accent-primary font-medium flex items-center gap-2">
                          <Wand2 className="w-3 h-3" />
                          角色提示词 (Character Prompt)
                        </span>
                        {expandedPrompts.has(character.id) ? (
                          <ChevronUp className="w-4 h-4 text-gray-400" />
                        ) : (
                          <ChevronDown className="w-4 h-4 text-gray-400" />
                        )}
                      </button>
                      
                      {/* 展开的提示词内容 */}
                      <AnimatePresence>
                        {expandedPrompts.has(character.id) && (
                          <motion.div
                            initial={{ height: 0, opacity: 0 }}
                            animate={{ height: 'auto', opacity: 1 }}
                            exit={{ height: 0, opacity: 0 }}
                            className="border-t border-dark-600"
                          >
                            <div className="p-4">
                              {/* 英文提示词 */}
                              <div className="mb-3">
                                <div className="flex items-center justify-between mb-2">
                                  <span className="text-xs text-gray-500">English Prompt</span>
                                  <div className="flex items-center gap-1">
                                    <button
                                      onClick={() => handleTranslate(`char-${character.id}`, character.appearance_prompt!, character.id)}
                                      disabled={translating.has(`char-${character.id}`)}
                                      className={`p-1.5 rounded hover:bg-dark-600 transition-colors ${
                                        translations[`char-${character.id}`] ? 'text-accent-primary' : 'text-gray-400 hover:text-white'
                                      }`}
                                      title="翻译为中文"
                                    >
                                      {translating.has(`char-${character.id}`) ? (
                                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                                      ) : (
                                        <Languages className="w-3.5 h-3.5" />
                                      )}
                                    </button>
                                    <button
                                      onClick={() => copyToClipboard(character.appearance_prompt!, `char-${character.id}`)}
                                      className="p-1.5 rounded hover:bg-dark-600 text-gray-400 hover:text-white transition-colors"
                                      title="复制"
                                    >
                                      {copied === `char-${character.id}` ? (
                                        <Check className="w-3.5 h-3.5 text-green-500" />
                                      ) : (
                                        <Copy className="w-3.5 h-3.5" />
                                      )}
                                    </button>
                                  </div>
                                </div>
                                <p className="text-sm text-gray-300 font-mono leading-relaxed whitespace-pre-wrap">
                                  {character.appearance_prompt}
                                </p>
                              </div>
                              
                              {/* 中文翻译 */}
                              {translations[`char-${character.id}`] && (
                                <div className="pt-3 border-t border-dark-600">
                                  <div className="flex items-center gap-1 mb-2">
                                    <Languages className="w-3 h-3 text-accent-primary" />
                                    <span className="text-xs text-accent-primary">中文翻译</span>
                                  </div>
                                  <p className="text-sm text-gray-400 leading-relaxed">
                                    {translations[`char-${character.id}`]}
                                  </p>
                                </div>
                              )}
                            </div>
                          </motion.div>
                        )}
                      </AnimatePresence>
                      
                      {/* 折叠时显示预览 */}
                      {!expandedPrompts.has(character.id) && (
                        <div className="px-3 pb-3">
                          <p className="text-xs text-gray-500 line-clamp-1 font-mono">
                            {character.appearance_prompt}
                          </p>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {/* 操作按钮 */}
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleGeneratePrompt(character.id)}
                    disabled={generating.has(character.id) || !selectedGeneratorId}
                    className="p-2 rounded-lg hover:bg-accent-secondary/10 text-gray-400 hover:text-accent-secondary transition-colors disabled:opacity-50"
                    title={selectedGeneratorId 
                      ? `使用「${characterGenerators.find(g => g.id === selectedGeneratorId)?.name || '生成器'}」生成提示词` 
                      : '请先选择生成器'
                    }
                  >
                    {generating.has(character.id) ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Wand2 className="w-4 h-4" />
                    )}
                  </button>
                  <button
                    onClick={() => startEdit(character)}
                    className="p-2 rounded-lg hover:bg-dark-700 text-gray-400 hover:text-white transition-colors"
                    title="编辑"
                  >
                    <Edit3 className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => setConfirmingDeleteId(character.id)}
                    disabled={deletingCharacter.has(character.id)}
                    className="p-2 rounded-lg hover:bg-red-500/10 text-gray-400 hover:text-red-500 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                    title="删除"
                  >
                    {deletingCharacter.has(character.id) ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Trash2 className="w-4 h-4" />
                    )}
                  </button>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      )}
      {confirmingDeleteId !== null && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60">
          <div className="glass rounded-xl p-6 w-[360px]">
            <h3 className="text-lg font-semibold text-white mb-2">确认删除角色</h3>
            <p className="text-sm text-gray-400 mb-4">删除后不可恢复，是否继续？</p>
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setConfirmingDeleteId(null)}
                disabled={deletingCharacter.has(confirmingDeleteId!)}
                className="px-4 py-2 text-gray-400 hover:text-white transition-colors disabled:opacity-50"
              >
                取消
              </button>
              <button
                onClick={() => handleDelete(confirmingDeleteId!)}
                disabled={deletingCharacter.has(confirmingDeleteId!)}
                className="flex items-center gap-2 px-5 py-2 bg-red-500/80 hover:bg-red-500 text-white rounded-lg font-medium disabled:opacity-50"
              >
                {deletingCharacter.has(confirmingDeleteId!) ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Trash2 className="w-4 h-4" />
                )}
                删除
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
