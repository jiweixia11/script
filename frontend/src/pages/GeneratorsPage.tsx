import { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Plus, Edit3, Trash2, Save, X, Loader2, Wand2, Check, Settings, Upload, FileText, ChevronDown, ChevronUp, Users, Film, MapPin } from 'lucide-react';
import toast from 'react-hot-toast';
import { generatorApi } from '../services/api';
import type { PromptGenerator, ModelTypesResponse, FewShotExample } from '../types';

// Tab 类型
type GeneratorTabType = 'scene' | 'character' | 'environment' | 'script_generator';

export default function GeneratorsPage() {
  const [generators, setGenerators] = useState<PromptGenerator[]>([]);
  const [modelTypes, setModelTypes] = useState<ModelTypesResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null);
  
  // 当前选中的 tab
  const [activeTab, setActiveTab] = useState<GeneratorTabType>('scene');
  
  const emptyForm = {
    name: '',
    model_type: 'flux',
    prompt_type: 'text2image',
    target_type: 'scene',  // scene | character | environment | script_generator
    system_prompt: '',
    user_prompt_template: '',
    few_shot_examples: [] as FewShotExample[],
    output_format: '',
    is_active: true,
    is_default: false,
  };
  
  const [formData, setFormData] = useState(emptyForm);
  const [showExamples, setShowExamples] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // 目标类型选项
  const targetTypes = [
    { id: 'scene', name: '分镜场景', icon: Film, description: '用于生成分镜画面的提示词', color: 'accent-cyan' },
    { id: 'character', name: '角色外貌', icon: Users, description: '用于生成角色外貌的提示词', color: 'accent-secondary' },
    { id: 'environment', name: '环境物品', icon: MapPin, description: '用于生成环境和物品的提示词', color: 'emerald-400' },
    { id: 'script', name: '完整剧本', icon: FileText, description: '用于生成完整剧本', color: 'purple-400' },
    { id: 'outline', name: '大纲生成', icon: FileText, description: '用于生成剧本大纲', color: 'purple-400' },
    { id: 'episode', name: '情节生成', icon: FileText, description: '用于生成分集情节', color: 'purple-400' },
    { id: 'scene_text', name: '分镜文本', icon: FileText, description: '用于生成分镜文本描述', color: 'purple-400' },
    { id: 'script_generator', name: '剧本生成 (旧)', icon: FileText, description: '兼容旧版生成器', color: 'gray-400' },
  ];
  
  // Tab 配置
  const tabs = [
    { id: 'scene' as GeneratorTabType, name: '分镜生成器', icon: Film, color: 'from-blue-500 to-cyan-500' },
    { id: 'character' as GeneratorTabType, name: '角色生成器', icon: Users, color: 'from-pink-500 to-rose-500' },
    { id: 'environment' as GeneratorTabType, name: '环境生成器', icon: MapPin, color: 'from-emerald-500 to-teal-500' },
    { id: 'script_generator' as GeneratorTabType, name: '剧本生成器', icon: FileText, color: 'from-purple-500 to-violet-500' },
  ];
  
  // 根据当前 tab 过滤生成器
  const scriptTypes = ['script_generator', 'script', 'outline', 'episode', 'scene_text'];
  const filteredGenerators = generators.filter(g => {
    if (activeTab === 'script_generator') {
      return scriptTypes.includes(g.target_type);
    }
    return g.target_type === activeTab;
  });

  useEffect(() => {
    checkHealthThenLoad();
  }, []);

  const checkHealthThenLoad = async () => {
    try {
      await fetch('/api/health').then((r) => { if (!r.ok) throw new Error('health failed'); });
      const [gens, types] = await Promise.all([
        generatorApi.list(),
        generatorApi.getModelTypes(),
      ]);
      setGenerators(gens);
      setModelTypes(types);
    } catch (error) {
      console.error('加载失败:', error);
      toast.error('加载数据失败');
    } finally {
      setLoading(false);
    }
  };
  
  const loadData = () => checkHealthThenLoad();

  const handleInitDefaults = async () => {
    try {
      const result = await generatorApi.initDefaults();
      toast.success(result.message);
      loadData();
    } catch (error) {
      toast.error('初始化失败');
    }
  };

  const handleCreate = async () => {
    if (!formData.name || !formData.system_prompt) {
      toast.error('请填写必要信息');
      return;
    }
    
    try {
      await generatorApi.create(formData as any);
      toast.success('创建成功');
      setShowCreate(false);
      setFormData(emptyForm);
      loadData();
    } catch (error) {
      toast.error('创建失败');
    }
  };

  const handleUpdate = async () => {
    if (!editingId) return;
    
    try {
      await generatorApi.update(editingId, formData);
      toast.success('更新成功');
      setEditingId(null);
      loadData();
    } catch (error) {
      toast.error('更新失败');
    }
  };

  const handleDeleteClick = (id: number) => {
    setDeleteConfirmId(id);
  };

  const executeDelete = async () => {
    if (!deleteConfirmId) return;
    
    try {
      await generatorApi.delete(deleteConfirmId);
      toast.success('删除成功');
      setGenerators(generators.filter(g => g.id !== deleteConfirmId));
      setDeleteConfirmId(null);
    } catch (error) {
      toast.error('删除失败');
    }
  };

  const startEdit = (generator: PromptGenerator) => {
    setEditingId(generator.id);
    setFormData({
      name: generator.name,
      model_type: generator.model_type,
      prompt_type: generator.prompt_type,
      target_type: generator.target_type || 'scene',
      system_prompt: generator.system_prompt,
      user_prompt_template: generator.user_prompt_template,
      few_shot_examples: generator.few_shot_examples || [],
      output_format: generator.output_format || '',
      is_active: generator.is_active,
      is_default: generator.is_default,
    });
    setShowExamples(!!generator.few_shot_examples?.length);
    setShowCreate(false);
  };

  // 处理文件上传（支持 txt 文件）
  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;

    const newExamples: FewShotExample[] = [...formData.few_shot_examples];

    for (let i = 0; i < files.length; i++) {
      const file = files[i];
      if (!file.name.endsWith('.txt')) {
        toast.error(`${file.name} 不是 txt 文件`);
        continue;
      }

      try {
        const text = await file.text();
        // 解析文件内容，支持两种格式：
        // 格式1: 每行一个示例，用 "|||" 分隔 input 和 output
        // 格式2: 整个文件作为一个 output 示例，文件名作为 input
        if (text.includes('|||')) {
          const lines = text.split('\n').filter(line => line.trim());
          for (const line of lines) {
            const [input, output] = line.split('|||').map(s => s.trim());
            if (input && output) {
              newExamples.push({ input, output });
            }
          }
        } else {
          // 整个文件作为一个示例
          newExamples.push({
            input: file.name.replace('.txt', ''),
            output: text.trim()
          });
        }
      } catch (error) {
        toast.error(`读取 ${file.name} 失败`);
      }
    }

    setFormData({ ...formData, few_shot_examples: newExamples });
    setShowExamples(true);
    toast.success(`已导入 ${newExamples.length - formData.few_shot_examples.length} 个示例`);
    
    // 清空 input
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  // 添加单个示例
  const addExample = () => {
    setFormData({
      ...formData,
      few_shot_examples: [...formData.few_shot_examples, { input: '', output: '' }]
    });
  };

  // 更新单个示例
  const updateExample = (index: number, field: 'input' | 'output', value: string) => {
    const examples = [...formData.few_shot_examples];
    examples[index] = { ...examples[index], [field]: value };
    setFormData({ ...formData, few_shot_examples: examples });
  };

  // 删除单个示例
  const removeExample = (index: number) => {
    const examples = formData.few_shot_examples.filter((_, i) => i !== index);
    setFormData({ ...formData, few_shot_examples: examples });
  };

  const cancelEdit = () => {
    setEditingId(null);
    setShowCreate(false);
    setFormData(emptyForm);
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
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-3xl font-display font-bold text-white mb-2">提示词生成器</h1>
          <p className="text-gray-400">管理不同模型的提示词生成器</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleInitDefaults}
            className="flex items-center gap-2 px-4 py-2 bg-dark-700 hover:bg-dark-600 text-gray-300 rounded-xl transition-colors"
          >
            <Settings className="w-4 h-4" />
            初始化默认
          </button>
          <button
            onClick={() => {
              setShowCreate(true);
              setEditingId(null);
              setFormData({ ...emptyForm, target_type: activeTab });
            }}
            className="flex items-center gap-2 px-5 py-2.5 bg-accent-primary hover:bg-accent-primary/90 text-white rounded-xl font-medium transition-colors btn-glow"
          >
            <Plus className="w-5 h-5" />
            创建生成器
          </button>
        </div>
      </div>
      
      {/* Tab 切换器 */}
      <div className="flex gap-2 p-1 bg-dark-800 rounded-xl mb-6">
        {tabs.map(tab => {
          const TabIcon = tab.icon;
          const count = generators.filter(g => g.target_type === tab.id).length;
          return (
            <button
              key={tab.id}
              onClick={() => {
                setActiveTab(tab.id);
                setShowCreate(false);
                setEditingId(null);
              }}
              className={`flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium transition-all ${
                activeTab === tab.id
                  ? `bg-gradient-to-r ${tab.color} text-white shadow-lg`
                  : 'text-gray-400 hover:text-white hover:bg-dark-700'
              }`}
            >
              <TabIcon className="w-4 h-4" />
              {tab.name}
              {count > 0 && (
                <span className={`text-xs px-1.5 py-0.5 rounded-full ${
                  activeTab === tab.id ? 'bg-white/20' : 'bg-dark-600'
                }`}>
                  {count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* 创建表单（仅新建时在顶部显示） */}
      {showCreate && (
        <motion.div
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass rounded-xl p-6 mb-6"
        >
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-white">创建新生成器</h2>
            <button
              onClick={cancelEdit}
              className="p-2 rounded-lg hover:bg-dark-700 text-gray-400 hover:text-white transition-colors"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
            <div>
              <label className="block text-sm text-gray-400 mb-1">生成器名称 *</label>
              <input
                type="text"
                value={formData.name}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                className="w-full px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white"
                placeholder="如：Flux 文生图生成器"
              />
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="block text-sm text-gray-400 mb-1">目标模型</label>
                <select
                  value={formData.model_type}
                  onChange={(e) => setFormData({ ...formData, model_type: e.target.value })}
                  className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white text-sm"
                >
                  <optgroup label="图像模型">
                    {modelTypes?.image_models.map(m => (
                      <option key={m.id} value={m.id}>{m.name}</option>
                    ))}
                  </optgroup>
                  <optgroup label="视频模型">
                    {modelTypes?.video_models.map(m => (
                      <option key={m.id} value={m.id}>{m.name}</option>
                    ))}
                  </optgroup>
                  <optgroup label="文本模型">
                    {modelTypes?.text_models?.map(m => (
                      <option key={m.id} value={m.id}>{m.name}</option>
                    ))}
                  </optgroup>
                </select>
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">提示词类型</label>
                <select
                  value={formData.prompt_type}
                  onChange={(e) => setFormData({ ...formData, prompt_type: e.target.value })}
                  className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white text-sm"
                >
                  {modelTypes?.prompt_types.map(t => (
                    <option key={t.id} value={t.id}>{t.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">应用目标</label>
                <select
                  value={formData.target_type}
                  onChange={(e) => setFormData({ ...formData, target_type: e.target.value })}
                  className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white text-sm"
                >
                  {targetTypes.map(t => (
                    <option key={t.id} value={t.id}>{t.name}</option>
                  ))}
                </select>
              </div>
            </div>
          </div>
          
          {/* 应用目标说明与变量含义 */}
          <div className="mb-4 p-4 bg-dark-800/50 rounded-lg border border-dark-600">
            {formData.target_type === 'scene' ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2">
                  <Film className="w-5 h-5 text-accent-cyan" />
                  <span className="font-semibold text-accent-cyan">分镜场景模式</span>
                  <span className="text-gray-400 text-sm">- 用于生成分镜画面的文生图/图生视频提示词</span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{scene_content}'}</code>
                    <span className="text-gray-400">场景内容描述，包含环境、人物动作、对话等</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{mood}'}</code>
                    <span className="text-gray-400">情绪氛围（如：紧张、温馨、悲伤、欢快）</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{style}'}</code>
                    <span className="text-gray-400">画面风格（如：写实、动漫、油画）</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{frame_type}'}</code>
                    <span className="text-gray-400">帧类型（开始帧/结尾帧）</span>
                  </div>
                  {formData.prompt_type === 'image2video' && (
                    <>
                      <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                        <code className="text-accent-primary shrink-0">{'{start_frame}'}</code>
                        <span className="text-gray-400">首帧的图像提示词</span>
                      </div>
                      <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                        <code className="text-accent-primary shrink-0">{'{end_frame}'}</code>
                        <span className="text-gray-400">尾帧的图像提示词</span>
                      </div>
                    </>
                  )}
                </div>
              </div>
            ) : formData.target_type === 'character' ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2">
                  <Users className="w-5 h-5 text-accent-secondary" />
                  <span className="font-semibold text-accent-secondary">角色外貌模式</span>
                  <span className="text-gray-400 text-sm">- 用于生成角色外貌参考图的提示词</span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{character_name}'}</code>
                    <span className="text-gray-400">角色名称</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{appearance}'}</code>
                    <span className="text-gray-400">外貌描述（五官、发型、体型等）</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{personality}'}</code>
                    <span className="text-gray-400">性格特点（影响神态和气质）</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{age}'}</code>
                    <span className="text-gray-400">年龄（影响外貌特征）</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{gender}'}</code>
                    <span className="text-gray-400">性别</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{occupation}'}</code>
                    <span className="text-gray-400">职业（影响服装和气质）</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{role_type}'}</code>
                    <span className="text-gray-400">角色类型（主角、反派、配角等）</span>
                  </div>
                </div>
              </div>
            ) : formData.target_type === 'environment' ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2">
                  <MapPin className="w-5 h-5 text-emerald-400" />
                  <span className="font-semibold text-emerald-400">环境物品模式</span>
                  <span className="text-gray-400 text-sm">- 用于生成环境场景和关键物品的提示词</span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{location}'}</code>
                    <span className="text-gray-400">地点（如：室内客厅、森林、城市街道）</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{time}'}</code>
                    <span className="text-gray-400">时间（如：黄昏、深夜、清晨）</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{weather}'}</code>
                    <span className="text-gray-400">天气（如：晴天、下雨、雪天）</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{lighting}'}</code>
                    <span className="text-gray-400">光线（如：柔和自然光、昏暗）</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{atmosphere}'}</code>
                    <span className="text-gray-400">氛围（如：温馨、紧张、神秘）</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{description}'}</code>
                    <span className="text-gray-400">环境详细描述</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{key_items}'}</code>
                    <span className="text-gray-400">关键物品列表及其描述</span>
                  </div>
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                <div className="flex items-center gap-2">
                  <FileText className="w-5 h-5 text-purple-400" />
                  <span className="font-semibold text-purple-400">剧本生成模式</span>
                  <span className="text-gray-400 text-sm">- 用于生成剧本、大纲、情节等</span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{description}'}</code>
                    <span className="text-gray-400">一句话描述</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{genre_part}'}</code>
                    <span className="text-gray-400">类型偏好</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{style_part}'}</code>
                    <span className="text-gray-400">风格偏好</span>
                  </div>
                  <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                    <code className="text-accent-primary shrink-0">{'{chapters}'}</code>
                    <span className="text-gray-400">章节数量</span>
                  </div>
                </div>
              </div>
            )}
          </div>
          
          <div className="mb-4">
            <label className="block text-sm text-gray-400 mb-1">系统提示词 *</label>
            <textarea
              value={formData.system_prompt}
              onChange={(e) => setFormData({ ...formData, system_prompt: e.target.value })}
              className="w-full h-32 px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white font-mono text-sm resize-none"
              placeholder="定义 AI 如何生成提示词..."
            />
          </div>

          <div className="mb-4">
            <label className="block text-sm text-gray-400 mb-1">输出格式 (可选)</label>
            <textarea
              value={formData.output_format || ''}
              onChange={(e) => setFormData({ ...formData, output_format: e.target.value })}
              className="w-full h-32 px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white font-mono text-sm resize-none"
              placeholder="定义 JSON 输出格式或其他格式要求..."
            />
          </div>
          
          <div className="mb-4">
            <label className="block text-sm text-gray-400 mb-1">用户提示词模板</label>
            <textarea
              value={formData.user_prompt_template}
              onChange={(e) => setFormData({ ...formData, user_prompt_template: e.target.value })}
              className="w-full h-20 px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white font-mono text-sm resize-none"
              placeholder="可使用变量：{scene_content}, {mood}, {style}, {frame_type}..."
            />
          </div>

          {/* Few-shot 示例管理 */}
          <div className="mb-4">
            <div className="flex items-center justify-between mb-2">
              <button
                type="button"
                onClick={() => setShowExamples(!showExamples)}
                className="flex items-center gap-2 text-sm text-gray-400 hover:text-white transition-colors"
              >
                {showExamples ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                <FileText className="w-4 h-4" />
                Few-shot 示例 ({formData.few_shot_examples.length})
              </button>
              <div className="flex items-center gap-2">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".txt"
                  multiple
                  onChange={handleFileUpload}
                  className="hidden"
                />
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="flex items-center gap-1 px-3 py-1.5 text-xs bg-dark-700 hover:bg-dark-600 text-gray-300 rounded-lg transition-colors"
                >
                  <Upload className="w-3 h-3" />
                  上传 TXT
                </button>
                <button
                  type="button"
                  onClick={addExample}
                  className="flex items-center gap-1 px-3 py-1.5 text-xs bg-accent-primary/10 hover:bg-accent-primary/20 text-accent-primary rounded-lg transition-colors"
                >
                  <Plus className="w-3 h-3" />
                  添加示例
                </button>
              </div>
            </div>
            
            <AnimatePresence>
              {showExamples && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: 'auto', opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  className="overflow-hidden"
                >
                  <div className="p-3 bg-dark-800/50 rounded-lg border border-dark-600 space-y-3">
                    <p className="text-xs text-gray-500">
                      提供输入输出示例，帮助模型学习生成风格。TXT 文件格式：每行 "输入|||输出" 或整个文件作为一个输出示例。
                    </p>
                    
                    {formData.few_shot_examples.length === 0 ? (
                      <div className="text-center py-4 text-gray-500 text-sm">
                        暂无示例，点击「添加示例」或「上传 TXT」
                      </div>
                    ) : (
                      <div className="space-y-2 max-h-64 overflow-y-auto">
                        {formData.few_shot_examples.map((example, index) => (
                          <div key={index} className="flex gap-2 items-start p-2 bg-dark-700/50 rounded-lg">
                            <div className="flex-1 space-y-1">
                              <input
                                type="text"
                                value={example.input}
                                onChange={(e) => updateExample(index, 'input', e.target.value)}
                                className="w-full px-2 py-1 text-sm bg-dark-800 border border-dark-600 rounded text-white"
                                placeholder="输入描述（如：一个年轻女子站在海边）"
                              />
                              <textarea
                                value={example.output}
                                onChange={(e) => updateExample(index, 'output', e.target.value)}
                                className="w-full px-2 py-1 text-xs bg-dark-800 border border-dark-600 rounded text-gray-300 resize-none h-16 font-mono"
                                placeholder="期望的提示词输出..."
                              />
                            </div>
                            <button
                              type="button"
                              onClick={() => removeExample(index)}
                              className="p-1 text-gray-500 hover:text-red-500 transition-colors"
                            >
                              <X className="w-4 h-4" />
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
          
          <div className="flex items-center gap-6 mb-4">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={formData.is_active}
                onChange={(e) => setFormData({ ...formData, is_active: e.target.checked })}
                className="w-4 h-4 rounded border-dark-600 text-accent-primary focus:ring-accent-primary"
              />
              <span className="text-sm text-gray-300">启用</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={formData.is_default}
                onChange={(e) => setFormData({ ...formData, is_default: e.target.checked })}
                className="w-4 h-4 rounded border-dark-600 text-accent-primary focus:ring-accent-primary"
              />
              <span className="text-sm text-gray-300">设为默认</span>
            </label>
          </div>
          
          <div className="flex justify-end gap-2">
            <button
              onClick={cancelEdit}
              className="px-4 py-2 text-gray-400 hover:text-white transition-colors"
            >
              取消
            </button>
            <button
              onClick={handleCreate}
              className="flex items-center gap-2 px-5 py-2 bg-accent-primary text-white rounded-lg font-medium"
            >
              <Save className="w-4 h-4" />
              创建
            </button>
          </div>
        </motion.div>
      )}

      {/* 生成器列表 */}
      {filteredGenerators.length === 0 ? (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass rounded-2xl p-12 text-center"
        >
          {activeTab === 'scene' && <Film className="w-16 h-16 text-gray-600 mx-auto mb-4" />}
          {activeTab === 'character' && <Users className="w-16 h-16 text-gray-600 mx-auto mb-4" />}
          {activeTab === 'environment' && <MapPin className="w-16 h-16 text-gray-600 mx-auto mb-4" />}
          {activeTab === 'script_generator' && <FileText className="w-16 h-16 text-gray-600 mx-auto mb-4" />}
          <h3 className="text-xl font-semibold text-white mb-2">
            还没有{tabs.find(t => t.id === activeTab)?.name}
          </h3>
          <p className="text-gray-400 mb-6">
            {activeTab === 'scene' && '创建分镜生成器来为分镜场景生成文生图/图生视频提示词'}
            {activeTab === 'character' && '创建角色生成器来为角色外貌生成参考图提示词'}
            {activeTab === 'environment' && '创建环境生成器来为环境与物品生成参考图提示词'}
            {activeTab === 'script_generator' && '创建剧本生成器来生成剧本、大纲或情节'}
          </p>
          <div className="flex items-center justify-center gap-3">
            <button
              onClick={handleInitDefaults}
              className="inline-flex items-center gap-2 px-6 py-3 bg-dark-700 hover:bg-dark-600 text-white rounded-xl font-medium transition-colors"
            >
              <Settings className="w-5 h-5" />
              初始化默认生成器
            </button>
            <button
              onClick={() => {
                setShowCreate(true);
                setEditingId(null);
                setFormData({ ...emptyForm, target_type: activeTab });
              }}
              className="inline-flex items-center gap-2 px-6 py-3 bg-accent-primary text-white rounded-xl font-medium btn-glow"
            >
              <Plus className="w-5 h-5" />
              创建{tabs.find(t => t.id === activeTab)?.name}
            </button>
          </div>
        </motion.div>
      ) : (
        <div className="grid gap-4">
          {filteredGenerators.map((generator, index) => (
            <motion.div
              key={generator.id}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.05 }}
              className="glass rounded-xl p-6"
            >
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center gap-3 mb-2 flex-wrap">
                    <h3 className="text-lg font-semibold text-white">{generator.name}</h3>
                    <span className="tag">{generator.model_type}</span>
                    <span className="px-2 py-0.5 text-xs rounded-full bg-accent-cyan/10 text-accent-cyan border border-accent-cyan/20">
                      {generator.prompt_type === 'text2image' ? '文生图' : '图生视频'}
                    </span>
                    <span className={`px-2 py-0.5 text-xs rounded-full flex items-center gap-1 ${
                      generator.target_type === 'character' 
                        ? 'bg-accent-secondary/10 text-accent-secondary border border-accent-secondary/20'
                        : generator.target_type === 'environment'
                          ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-400/20'
                          : generator.target_type === 'script_generator'
                            ? 'bg-purple-500/10 text-purple-400 border border-purple-400/20'
                            : 'bg-blue-500/10 text-blue-400 border border-blue-400/20'
                    }`}>
                      {generator.target_type === 'character' ? (
                        <><Users className="w-3 h-3" /> 角色</>
                      ) : generator.target_type === 'environment' ? (
                        <><MapPin className="w-3 h-3" /> 环境</>
                      ) : generator.target_type === 'script_generator' ? (
                        <><FileText className="w-3 h-3" /> 剧本</>
                      ) : (
                        <><Film className="w-3 h-3" /> 分镜</>
                      )}
                    </span>
                    {generator.few_shot_examples && generator.few_shot_examples.length > 0 && (
                      <span className="px-2 py-0.5 text-xs rounded-full bg-amber-500/10 text-amber-400 border border-amber-400/20 flex items-center gap-1">
                        <FileText className="w-3 h-3" />
                        {generator.few_shot_examples.length} 示例
                      </span>
                    )}
                    {generator.is_default && (
                      <span className="px-2 py-0.5 text-xs rounded-full bg-green-500/10 text-green-500 border border-green-500/20 flex items-center gap-1">
                        <Check className="w-3 h-3" />
                        默认
                      </span>
                    )}
                    {!generator.is_active && (
                      <span className="px-2 py-0.5 text-xs rounded-full bg-gray-500/10 text-gray-500 border border-gray-500/20">
                        已禁用
                      </span>
                    )}
                  </div>
                  
                  <p className="text-sm text-gray-400 line-clamp-2 mb-2">
                    {generator.system_prompt.slice(0, 200)}...
                  </p>
                  
                  <div className="text-xs text-gray-500">
                    更新于 {new Date(generator.updated_at).toLocaleDateString('zh-CN')}
                  </div>
                </div>
                
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => editingId === generator.id ? cancelEdit() : startEdit(generator)}
                    className={`p-2 rounded-lg transition-colors ${
                      editingId === generator.id 
                        ? 'bg-accent-primary/20 text-accent-primary' 
                        : 'hover:bg-dark-700 text-gray-400 hover:text-white'
                    }`}
                  >
                    {editingId === generator.id ? <X className="w-4 h-4" /> : <Edit3 className="w-4 h-4" />}
                  </button>
                  <button
                    onClick={() => handleDeleteClick(generator.id)}
                    className="p-2 rounded-lg hover:bg-red-500/10 text-gray-400 hover:text-red-500 transition-colors"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
              
              {/* 内联编辑表单 */}
              <AnimatePresence>
                {editingId === generator.id && (
                  <motion.div
                    initial={{ opacity: 0, height: 0 }}
                    animate={{ opacity: 1, height: 'auto' }}
                    exit={{ opacity: 0, height: 0 }}
                    className="overflow-hidden"
                  >
                    <div className="mt-6 pt-6 border-t border-dark-600">
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
                        <div>
                          <label className="block text-sm text-gray-400 mb-1">生成器名称 *</label>
                          <input
                            type="text"
                            value={formData.name}
                            onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                            className="w-full px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white"
                            placeholder="如：Flux 文生图生成器"
                          />
                        </div>
                        <div className="grid grid-cols-3 gap-3">
                          <div>
                            <label className="block text-sm text-gray-400 mb-1">目标模型</label>
                            <select
                              value={formData.model_type}
                              onChange={(e) => setFormData({ ...formData, model_type: e.target.value })}
                              className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white text-sm"
                            >
                              <optgroup label="图像模型">
                                {modelTypes?.image_models.map(m => (
                                  <option key={m.id} value={m.id}>{m.name}</option>
                                ))}
                              </optgroup>
                              <optgroup label="视频模型">
                                {modelTypes?.video_models.map(m => (
                                  <option key={m.id} value={m.id}>{m.name}</option>
                                ))}
                              </optgroup>
                              <optgroup label="文本模型">
                                {modelTypes?.text_models?.map(m => (
                                  <option key={m.id} value={m.id}>{m.name}</option>
                                ))}
                              </optgroup>
                            </select>
                          </div>
                          <div>
                            <label className="block text-sm text-gray-400 mb-1">提示词类型</label>
                            <select
                              value={formData.prompt_type}
                              onChange={(e) => setFormData({ ...formData, prompt_type: e.target.value })}
                              className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white text-sm"
                            >
                              {modelTypes?.prompt_types.map(t => (
                                <option key={t.id} value={t.id}>{t.name}</option>
                              ))}
                            </select>
                          </div>
                          <div>
                            <label className="block text-sm text-gray-400 mb-1">应用目标</label>
                            <select
                              value={formData.target_type}
                              onChange={(e) => setFormData({ ...formData, target_type: e.target.value })}
                              className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white text-sm"
                            >
                              {targetTypes.map(t => (
                                <option key={t.id} value={t.id}>{t.name}</option>
                              ))}
                            </select>
                          </div>
                        </div>
                      </div>

                      {/* 应用目标说明与变量含义 */}
                      <div className="mb-4 p-4 bg-dark-800/50 rounded-lg border border-dark-600">
                        {formData.target_type === 'scene' ? (
                          <div className="space-y-3">
                            <div className="flex items-center gap-2">
                              <Film className="w-5 h-5 text-accent-cyan" />
                              <span className="font-semibold text-accent-cyan">分镜场景模式</span>
                              <span className="text-gray-400 text-sm">- 用于生成分镜画面的文生图/图生视频提示词</span>
                            </div>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{scene_content}'}</code>
                                <span className="text-gray-400">场景内容描述</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{mood}'}</code>
                                <span className="text-gray-400">情绪氛围</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{style}'}</code>
                                <span className="text-gray-400">画面风格</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{frame_type}'}</code>
                                <span className="text-gray-400">帧类型（开始帧/结尾帧）</span>
                              </div>
                            </div>
                          </div>
                        ) : formData.target_type === 'character' ? (
                          <div className="space-y-3">
                            <div className="flex items-center gap-2">
                              <Users className="w-5 h-5 text-accent-secondary" />
                              <span className="font-semibold text-accent-secondary">角色外貌模式</span>
                              <span className="text-gray-400 text-sm">- 用于生成角色外貌参考图的提示词</span>
                            </div>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{character_name}'}</code>
                                <span className="text-gray-400">角色名称</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{appearance}'}</code>
                                <span className="text-gray-400">外貌描述</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{personality}'}</code>
                                <span className="text-gray-400">性格特点</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{age}'}</code>
                                <span className="text-gray-400">年龄</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{gender}'}</code>
                                <span className="text-gray-400">性别</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{occupation}'}</code>
                                <span className="text-gray-400">职业</span>
                              </div>
                            </div>
                          </div>
                        ) : formData.target_type === 'environment' ? (
                          <div className="space-y-3">
                            <div className="flex items-center gap-2">
                              <MapPin className="w-5 h-5 text-emerald-400" />
                              <span className="font-semibold text-emerald-400">环境物品模式</span>
                              <span className="text-gray-400 text-sm">- 用于生成环境场景和关键物品的提示词</span>
                            </div>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{location}'}</code>
                                <span className="text-gray-400">地点</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{time}'}</code>
                                <span className="text-gray-400">时间</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{weather}'}</code>
                                <span className="text-gray-400">天气</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{lighting}'}</code>
                                <span className="text-gray-400">光线</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{atmosphere}'}</code>
                                <span className="text-gray-400">氛围</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{key_items}'}</code>
                                <span className="text-gray-400">关键物品</span>
                              </div>
                            </div>
                          </div>
                        ) : formData.target_type === 'episode' ? (
                          <div className="space-y-3">
                            <div className="flex items-center gap-2">
                              <FileText className="w-5 h-5 text-purple-400" />
                              <span className="font-semibold text-purple-400">情节生成模式</span>
                              <span className="text-gray-400 text-sm">- 用于生成分集情节</span>
                            </div>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{context_text}'}</code>
                                <span className="text-gray-400">上下文/前情提要</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{chapter_title}'}</code>
                                <span className="text-gray-400">章节标题</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{chapter_summary}'}</code>
                                <span className="text-gray-400">章节概要</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{episodes_count}'}</code>
                                <span className="text-gray-400">生成情节数量</span>
                              </div>
                            </div>
                          </div>
                        ) : formData.target_type === 'scene_text' ? (
                          <div className="space-y-3">
                            <div className="flex items-center gap-2">
                              <FileText className="w-5 h-5 text-purple-400" />
                              <span className="font-semibold text-purple-400">分镜文本模式</span>
                              <span className="text-gray-400 text-sm">- 用于生成分镜文本描述</span>
                            </div>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{episode_title}'}</code>
                                <span className="text-gray-400">情节标题</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{episode_description}'}</code>
                                <span className="text-gray-400">情节描述</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{inner_monologue}'}</code>
                                <span className="text-gray-400">主角独白</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{dialogues_text}'}</code>
                                <span className="text-gray-400">台词列表</span>
                              </div>
                            </div>
                          </div>
                        ) : (
                          <div className="space-y-3">
                            <div className="flex items-center gap-2">
                              <FileText className="w-5 h-5 text-purple-400" />
                              <span className="font-semibold text-purple-400">剧本/大纲生成模式</span>
                              <span className="text-gray-400 text-sm">- 用于生成完整剧本或大纲</span>
                            </div>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{description}'}</code>
                                <span className="text-gray-400">一句话描述</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{genre_part}'}</code>
                                <span className="text-gray-400">类型偏好</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{style_part}'}</code>
                                <span className="text-gray-400">风格偏好</span>
                              </div>
                              <div className="flex items-start gap-2 p-2 bg-dark-700/50 rounded">
                                <code className="text-accent-primary shrink-0">{'{chapters}'}</code>
                                <span className="text-gray-400">章节数量</span>
                              </div>
                            </div>
                          </div>
                        )}
                      </div>

                      <div className="mb-4">
                        <label className="block text-sm text-gray-400 mb-1">系统提示词 *</label>
                        <textarea
                          value={formData.system_prompt}
                          onChange={(e) => setFormData({ ...formData, system_prompt: e.target.value })}
                          className="w-full h-32 px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white font-mono text-sm resize-none"
                          placeholder="定义 AI 如何生成提示词..."
                        />
                      </div>

                      <div className="mb-4">
                        <label className="block text-sm text-gray-400 mb-1">输出格式 (可选)</label>
                        <textarea
                          value={formData.output_format || ''}
                          onChange={(e) => setFormData({ ...formData, output_format: e.target.value })}
                          className="w-full h-32 px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white font-mono text-sm resize-none"
                          placeholder="定义 JSON 输出格式或其他格式要求..."
                        />
                      </div>

                      <div className="mb-4">
                        <label className="block text-sm text-gray-400 mb-1">用户提示词模板</label>
                        <textarea
                          value={formData.user_prompt_template}
                          onChange={(e) => setFormData({ ...formData, user_prompt_template: e.target.value })}
                          className="w-full h-20 px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white font-mono text-sm resize-none"
                          placeholder="可使用上面的变量..."
                        />
                      </div>

                      {/* Few-shot 示例管理 */}
                      <div className="mb-4">
                        <div className="flex items-center justify-between mb-2">
                          <button
                            type="button"
                            onClick={() => setShowExamples(!showExamples)}
                            className="flex items-center gap-2 text-sm text-gray-400 hover:text-white transition-colors"
                          >
                            {showExamples ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                            <FileText className="w-4 h-4" />
                            Few-shot 示例 ({formData.few_shot_examples.length})
                          </button>
                          <div className="flex items-center gap-2">
                            <input
                              ref={fileInputRef}
                              type="file"
                              accept=".txt"
                              multiple
                              onChange={handleFileUpload}
                              className="hidden"
                            />
                            <button
                              type="button"
                              onClick={() => fileInputRef.current?.click()}
                              className="flex items-center gap-1 px-3 py-1.5 text-xs bg-dark-700 hover:bg-dark-600 text-gray-300 rounded-lg transition-colors"
                            >
                              <Upload className="w-3 h-3" />
                              上传 TXT
                            </button>
                            <button
                              type="button"
                              onClick={addExample}
                              className="flex items-center gap-1 px-3 py-1.5 text-xs bg-accent-primary/10 hover:bg-accent-primary/20 text-accent-primary rounded-lg transition-colors"
                            >
                              <Plus className="w-3 h-3" />
                              添加示例
                            </button>
                          </div>
                        </div>

                        <AnimatePresence>
                          {showExamples && (
                            <motion.div
                              initial={{ height: 0, opacity: 0 }}
                              animate={{ height: 'auto', opacity: 1 }}
                              exit={{ height: 0, opacity: 0 }}
                              className="overflow-hidden"
                            >
                              <div className="p-3 bg-dark-800/50 rounded-lg border border-dark-600 space-y-3">
                                <p className="text-xs text-gray-500">
                                  提供输入输出示例，帮助模型学习生成风格。TXT 文件格式：每行 "输入|||输出" 或整个文件作为一个输出示例。
                                </p>

                                {formData.few_shot_examples.length === 0 ? (
                                  <div className="text-center py-4 text-gray-500 text-sm">
                                    暂无示例，点击「添加示例」或「上传 TXT」
                                  </div>
                                ) : (
                                  <div className="space-y-2 max-h-48 overflow-y-auto">
                                    {formData.few_shot_examples.map((example, idx) => (
                                      <div key={idx} className="flex gap-2 items-start p-2 bg-dark-700/50 rounded-lg">
                                        <div className="flex-1 space-y-1">
                                          <input
                                            type="text"
                                            value={example.input}
                                            onChange={(e) => updateExample(idx, 'input', e.target.value)}
                                            className="w-full px-2 py-1 text-sm bg-dark-800 border border-dark-600 rounded text-white"
                                            placeholder="输入描述"
                                          />
                                          <textarea
                                            value={example.output}
                                            onChange={(e) => updateExample(idx, 'output', e.target.value)}
                                            className="w-full px-2 py-1 text-xs bg-dark-800 border border-dark-600 rounded text-gray-300 resize-none h-12 font-mono"
                                            placeholder="期望的提示词输出..."
                                          />
                                        </div>
                                        <button
                                          type="button"
                                          onClick={() => removeExample(idx)}
                                          className="p-1 text-gray-500 hover:text-red-500 transition-colors"
                                        >
                                          <X className="w-4 h-4" />
                                        </button>
                                      </div>
                                    ))}
                                  </div>
                                )}
                              </div>
                            </motion.div>
                          )}
                        </AnimatePresence>
                      </div>

                      <div className="flex items-center gap-6 mb-4">
                        <label className="flex items-center gap-2 cursor-pointer">
                          <input
                            type="checkbox"
                            checked={formData.is_active}
                            onChange={(e) => setFormData({ ...formData, is_active: e.target.checked })}
                            className="w-4 h-4 rounded border-dark-600 text-accent-primary focus:ring-accent-primary"
                          />
                          <span className="text-sm text-gray-300">启用</span>
                        </label>
                        <label className="flex items-center gap-2 cursor-pointer">
                          <input
                            type="checkbox"
                            checked={formData.is_default}
                            onChange={(e) => setFormData({ ...formData, is_default: e.target.checked })}
                            className="w-4 h-4 rounded border-dark-600 text-accent-primary focus:ring-accent-primary"
                          />
                          <span className="text-sm text-gray-300">设为默认</span>
                        </label>
                      </div>

                      <div className="flex justify-end gap-2">
                        <button
                          onClick={cancelEdit}
                          className="px-4 py-2 text-gray-400 hover:text-white transition-colors"
                        >
                          取消
                        </button>
                        <button
                          onClick={handleUpdate}
                          className="flex items-center gap-2 px-5 py-2 bg-accent-primary text-white rounded-lg font-medium"
                        >
                          <Save className="w-4 h-4" />
                          保存修改
                        </button>
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </motion.div>
          ))}
        </div>
      )}

      {/* 删除确认弹窗 */}
      <AnimatePresence>
        {deleteConfirmId && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm"
          >
            <motion.div
              initial={{ scale: 0.9, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.9, opacity: 0 }}
              className="bg-dark-800 border border-dark-600 rounded-xl p-6 w-full max-w-sm shadow-xl"
            >
              <h3 className="text-lg font-semibold text-white mb-2">确认删除</h3>
              <p className="text-gray-400 mb-6">
                确定要删除这个生成器吗？此操作无法撤销。
              </p>
              <div className="flex justify-end gap-3">
                <button
                  onClick={() => setDeleteConfirmId(null)}
                  className="px-4 py-2 text-gray-300 hover:text-white hover:bg-dark-700 rounded-lg transition-colors"
                >
                  取消
                </button>
                <button
                  onClick={executeDelete}
                  className="px-4 py-2 bg-red-500 hover:bg-red-600 text-white rounded-lg transition-colors"
                >
                  确认删除
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
