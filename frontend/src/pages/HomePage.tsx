import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Sparkles, Wand2, Film, ArrowRight, Loader2, Layers, GitBranch, BookOpen, FileText } from 'lucide-react';
import toast from 'react-hot-toast';
import { useGeneration } from '../contexts/GenerationContext';
import { scriptApi } from '../services/api';

export default function HomePage() {
  const navigate = useNavigate();
  const { state: generationState, startGeneration, startOutlineGeneration, startTask, finishTask, clearGeneratedScript } = useGeneration();
  const [description, setDescription] = useState('');
  const [showAdvanced, setShowAdvanced] = useState(false);
  // 生成模式: 'full' = 一次性生成, 'step' = 分步生成, 'novel' = 小说解析
  const [generateMode, setGenerateMode] = useState<'full' | 'step' | 'novel'>('step');
  // 小说内容（用于小说解析模式）
  const [novelContent, setNovelContent] = useState('');
  const [options, setOptions] = useState({
    title: '',
    genre: '',
    style: '',
    chapters: 3,
    episodes_per_chapter: 2,
    scenes_per_episode: 2,
  });

  // 当生成完成时自动导航
  useEffect(() => {
    if (generationState.scriptId && !generationState.isGenerating) {
      navigate(`/scripts/${generationState.scriptId}`);
      // 导航后清除 scriptId，防止返回首页时再次跳转
      clearGeneratedScript();
    }
  }, [generationState.scriptId, generationState.isGenerating, navigate, clearGeneratedScript]);

  const handleGenerate = async () => {
    if (generateMode === 'novel') {
      // 小说解析模式
      await handleParseNovel();
      return;
    }
    
    if (!description.trim()) {
      toast.error('请输入剧本描述');
      return;
    }

    if (generateMode === 'step') {
      // 分步生成模式：只生成大纲
      await handleGenerateOutline();
    } else {
      // 一次性生成模式
      try {
        const script = await startGeneration({
          description: description.trim(),
          title: options.title || undefined,
          genre: options.genre || undefined,
          style: options.style || undefined,
          chapters: options.chapters,
          episodes_per_chapter: options.episodes_per_chapter,
          scenes_per_episode: options.scenes_per_episode,
        });
        
        // 生成成功后导航
        if (script) {
          navigate(`/scripts/${script.id}`);
        }
      } catch (error) {
        // 错误已在 context 中处理
      }
    }
  };
  
  // 小说解析
  const handleParseNovel = async () => {
    if (!novelContent.trim()) {
      toast.error('请输入小说内容');
      return;
    }
    
    if (novelContent.trim().length < 100) {
      toast.error('小说内容太短，请输入至少100个字符');
      return;
    }
    
    startTask('generate', '正在解析小说内容...', options.title || '小说解析');
    
    try {
      const script = await scriptApi.parseNovel({
        content: novelContent.trim(),
        title: options.title || undefined,
        genre: options.genre || undefined,
        style: options.style || undefined,
      });
      
      finishTask('小说解析完成！');
      
      if (script) {
        navigate(`/scripts/${script.id}/structure`);
      }
    } catch (error) {
      console.error('小说解析失败:', error);
      finishTask();
      toast.error('小说解析失败，请重试');
    }
  };

  const handleGenerateOutline = async () => {
    if (!description.trim()) {
      toast.error('请输入剧本描述');
      return;
    }

    try {
      const script = await startOutlineGeneration({
        description: description.trim(),
        title: options.title || undefined,
        genre: options.genre || undefined,
        style: options.style || undefined,
        chapters: options.chapters,
      });
      
      if (script) {
        navigate(`/scripts/${script.id}/structure`);
      }
    } catch (error) {
      // 错误已在 context 中处理
    }
  };
  
  const isGenerating = generationState.isGenerating;

  const examples = [
    '一个程序员意外穿越到古代，用现代知识改变历史',
    '未来世界，人类与AI共存的爱情故事',
    '一只流浪猫在城市中寻找家的冒险旅程',
    '推理天才侦探破解连环密室杀人案',
  ];

  return (
    <div className="max-w-4xl mx-auto">
      {/* 标题区域 */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="text-center mb-12"
      >
        <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-dark-700 border border-dark-600 mb-6">
          <Sparkles className="w-4 h-4 text-accent-primary" />
          <span className="text-sm text-gray-400">AI 驱动的创作工具</span>
        </div>
        
        <h1 className="text-5xl font-display font-bold mb-4">
          <span className="gradient-text">一句话</span>
          <span className="text-white">，生成完整剧本</span>
        </h1>
        
        <p className="text-gray-400 text-lg max-w-2xl mx-auto">
          输入你的创意描述，AI 将为你生成完整的剧本、分镜和提示词，
          支持 Flux、Midjourney 等多种模型格式
        </p>
      </motion.div>

      {/* 输入区域 */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="glass rounded-2xl p-6 mb-6"
      >
        {generateMode === 'novel' ? (
          /* 小说解析模式：大文本输入框 */
          <div className="relative">
            <div className="flex items-center gap-2 mb-2">
              <FileText className="w-4 h-4 text-accent-cyan" />
              <span className="text-sm text-gray-400">粘贴小说内容</span>
            </div>
            <textarea
              value={novelContent}
              onChange={(e) => setNovelContent(e.target.value)}
              placeholder="将你的小说内容粘贴到这里...&#10;&#10;AI 将自动分析并提取：&#10;• 角色信息（名称、描述、关系）&#10;• 章节结构&#10;• 情节划分&#10;• 分镜场景"
              className="w-full h-64 bg-dark-800 border border-dark-600 rounded-xl p-4 text-white placeholder-gray-500 resize-none focus:border-accent-cyan focus:ring-2 focus:ring-accent-cyan/20 transition-all font-mono text-sm leading-relaxed"
            />
            
            <div className="absolute bottom-4 right-4 flex items-center gap-2">
              <span className="text-xs text-gray-500">{novelContent.length} 字符</span>
            </div>
          </div>
        ) : (
          /* 描述生成模式：简短描述输入框 */
          <>
            <div className="relative">
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="描述你想要的剧本，例如：一个关于时间旅行的科幻爱情故事..."
                className="w-full h-32 bg-dark-800 border border-dark-600 rounded-xl p-4 text-white placeholder-gray-500 resize-none focus:border-accent-primary focus:ring-2 focus:ring-accent-primary/20 transition-all"
              />
              
              <div className="absolute bottom-4 right-4 flex items-center gap-2">
                <span className="text-xs text-gray-500">{description.length} / 500</span>
              </div>
            </div>

            {/* 示例 */}
            <div className="mt-4">
              <p className="text-xs text-gray-500 mb-2">试试这些例子：</p>
              <div className="flex flex-wrap gap-2">
                {examples.map((example, i) => (
                  <button
                    key={i}
                    onClick={() => setDescription(example)}
                    className="px-3 py-1.5 text-xs bg-dark-700 hover:bg-dark-600 border border-dark-600 rounded-lg text-gray-400 hover:text-white transition-all"
                  >
                    {example.slice(0, 20)}...
                  </button>
                ))}
              </div>
            </div>
          </>
        )}

        {/* 生成模式选择 */}
        <div className="mt-4 flex items-center gap-4 flex-wrap">
          <span className="text-sm text-gray-500">生成模式：</span>
          <div className="flex gap-2 flex-wrap">
            <button
              onClick={() => setGenerateMode('step')}
              className={`
                flex items-center gap-2 px-4 py-2 rounded-lg text-sm transition-all
                ${generateMode === 'step'
                  ? 'bg-accent-primary/20 text-accent-primary border border-accent-primary/50'
                  : 'bg-dark-700 text-gray-400 border border-dark-600 hover:border-gray-500'
                }
              `}
            >
              <GitBranch className="w-4 h-4" />
              分步生成
              <span className="text-xs opacity-70">（推荐）</span>
            </button>
            <button
              onClick={() => setGenerateMode('full')}
              className={`
                flex items-center gap-2 px-4 py-2 rounded-lg text-sm transition-all
                ${generateMode === 'full'
                  ? 'bg-accent-secondary/20 text-accent-secondary border border-accent-secondary/50'
                  : 'bg-dark-700 text-gray-400 border border-dark-600 hover:border-gray-500'
                }
              `}
            >
              <Layers className="w-4 h-4" />
              一次性生成
            </button>
            <button
              onClick={() => setGenerateMode('novel')}
              className={`
                flex items-center gap-2 px-4 py-2 rounded-lg text-sm transition-all
                ${generateMode === 'novel'
                  ? 'bg-accent-cyan/20 text-accent-cyan border border-accent-cyan/50'
                  : 'bg-dark-700 text-gray-400 border border-dark-600 hover:border-gray-500'
                }
              `}
            >
              <BookOpen className="w-4 h-4" />
              小说解析
            </button>
          </div>
        </div>
        
        {/* 模式说明 */}
        <div className="mt-2 text-xs text-gray-500">
          {generateMode === 'step' ? (
            <span className="flex items-center gap-1">
              <GitBranch className="w-3 h-3" />
              先生成大纲，再逐步生成章节、情节和分镜，质量更高、更可控
            </span>
          ) : generateMode === 'full' ? (
            <span className="flex items-center gap-1">
              <Layers className="w-3 h-3" />
              一次性生成所有内容，速度快但可能因 token 限制导致内容不完整
            </span>
          ) : (
            <span className="flex items-center gap-1">
              <BookOpen className="w-3 h-3" />
              输入已有小说内容，AI 自动拆分角色、章节、情节和分镜
            </span>
          )}
        </div>

        {/* 高级选项 */}
        <div className="mt-4">
          <button
            onClick={() => setShowAdvanced(!showAdvanced)}
            className="text-sm text-gray-400 hover:text-accent-primary transition-colors"
          >
            {showAdvanced ? '收起高级选项' : '展开高级选项'}
          </button>
          
          {showAdvanced && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 'auto' }}
              className="mt-4 grid grid-cols-2 md:grid-cols-3 gap-4"
            >
              <div>
                <label className="block text-xs text-gray-500 mb-1">剧本标题（可选）</label>
                <input
                  type="text"
                  value={options.title}
                  onChange={(e) => setOptions({ ...options, title: e.target.value })}
                  placeholder="自动生成"
                  className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-sm text-white"
                />
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1">类型偏好</label>
                <select
                  value={options.genre}
                  onChange={(e) => setOptions({ ...options, genre: e.target.value })}
                  className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-sm text-white"
                >
                  <option value="">自动</option>
                  <option value="科幻">科幻</option>
                  <option value="爱情">爱情</option>
                  <option value="悬疑">悬疑</option>
                  <option value="动作">动作</option>
                  <option value="喜剧">喜剧</option>
                  <option value="恐怖">恐怖</option>
                </select>
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1">风格偏好</label>
                <select
                  value={options.style}
                  onChange={(e) => setOptions({ ...options, style: e.target.value })}
                  className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-sm text-white"
                >
                  <option value="">自动</option>
                  <option value="写实">写实</option>
                  <option value="动漫">动漫</option>
                  <option value="赛博朋克">赛博朋克</option>
                  <option value="复古">复古</option>
                  <option value="奇幻">奇幻</option>
                </select>
              </div>
              {generateMode !== 'novel' && (
                <div>
                  <label className="block text-xs text-gray-500 mb-1">章节数量</label>
                  <input
                    type="number"
                    min={1}
                    max={10}
                    value={options.chapters}
                    onChange={(e) => setOptions({ ...options, chapters: parseInt(e.target.value) || 3 })}
                    className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-sm text-white"
                  />
                </div>
              )}
              {generateMode === 'full' && (
                <>
                  <div>
                    <label className="block text-xs text-gray-500 mb-1">每章情节数</label>
                    <input
                      type="number"
                      min={1}
                      max={5}
                      value={options.episodes_per_chapter}
                      onChange={(e) => setOptions({ ...options, episodes_per_chapter: parseInt(e.target.value) || 2 })}
                      className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-sm text-white"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-gray-500 mb-1">每情节分镜数</label>
                    <input
                      type="number"
                      min={1}
                      max={5}
                      value={options.scenes_per_episode}
                      onChange={(e) => setOptions({ ...options, scenes_per_episode: parseInt(e.target.value) || 2 })}
                      className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-sm text-white"
                    />
                  </div>
                </>
              )}
            </motion.div>
          )}
        </div>
      </motion.div>

      {/* 生成按钮 */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
        className="flex justify-center"
      >
        <button
          onClick={handleGenerate}
          disabled={isGenerating || (generateMode === 'novel' ? !novelContent.trim() : !description.trim())}
          className={`
            group flex items-center gap-3 px-8 py-4 rounded-xl font-semibold text-lg
            transition-all duration-300
            ${isGenerating || (generateMode === 'novel' ? !novelContent.trim() : !description.trim())
              ? 'bg-dark-700 text-gray-500 cursor-not-allowed'
              : generateMode === 'novel'
                ? 'bg-gradient-to-r from-accent-cyan to-blue-500 text-white btn-glow'
                : 'bg-gradient-to-r from-accent-primary to-accent-rose text-white btn-glow'
            }
          `}
        >
          {isGenerating ? (
            <>
              <Loader2 className="w-5 h-5 animate-spin" />
              <span>
                {generateMode === 'novel' 
                  ? '正在解析小说...' 
                  : generateMode === 'step' 
                    ? '正在生成大纲...' 
                    : '正在生成剧本...'}
              </span>
            </>
          ) : (
            <>
              {generateMode === 'novel' ? (
                <BookOpen className="w-5 h-5 group-hover:animate-pulse" />
              ) : generateMode === 'step' ? (
                <GitBranch className="w-5 h-5 group-hover:animate-pulse" />
              ) : (
                <Wand2 className="w-5 h-5 group-hover:animate-pulse" />
              )}
              <span>
                {generateMode === 'novel' 
                  ? '开始解析' 
                  : generateMode === 'step' 
                    ? '生成大纲' 
                    : '生成完整剧本'}
              </span>
              <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
            </>
          )}
        </button>
      </motion.div>

      {/* 功能介绍 */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.3 }}
        className="mt-16 grid grid-cols-1 md:grid-cols-3 gap-6"
      >
        {[
          {
            icon: Film,
            title: '完整剧本',
            description: '自动生成章节化的完整剧本，包含角色、情节和对话',
            color: 'from-accent-primary to-yellow-500',
          },
          {
            icon: Wand2,
            title: '智能分镜',
            description: '将剧本划分为分镜场景，每个场景包含详细描述',
            color: 'from-accent-secondary to-pink-500',
          },
          {
            icon: Sparkles,
            title: '多模型提示词',
            description: '为 Flux、Midjourney 等模型生成专属提示词',
            color: 'from-accent-cyan to-blue-500',
          },
        ].map((feature, i) => (
          <div
            key={i}
            className="glass rounded-2xl p-6 card-hover"
          >
            <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${feature.color} flex items-center justify-center mb-4`}>
              <feature.icon className="w-6 h-6 text-white" />
            </div>
            <h3 className="text-lg font-semibold text-white mb-2">{feature.title}</h3>
            <p className="text-gray-400 text-sm">{feature.description}</p>
          </div>
        ))}
      </motion.div>
    </div>
  );
}

