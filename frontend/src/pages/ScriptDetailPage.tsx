import { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { 
  ArrowLeft, Edit3, Wand2, Loader2, Image, Video, BookOpen,
  ChevronDown, ChevronRight, Clock, Sparkles, Users, User, Plus, Clapperboard, Lock,
  Save, X, Volume2, AlignLeft, BrainCircuit, MessageSquare
} from 'lucide-react';
import toast from 'react-hot-toast';
import { scriptApi } from '../services/api';
import { useGeneration } from '../contexts/GenerationContext';
import VimEditor from '../components/VimEditor';
import type { Script } from '../types';

export default function ScriptDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { state: generationState, startAutomation, isScriptLocked } = useGeneration();
  const [script, setScript] = useState<Script | null>(null);
  const [loading, setLoading] = useState(true);
  const [expandedChapters, setExpandedChapters] = useState<Set<number>>(new Set());
  const [expandedEpisodes, setExpandedEpisodes] = useState<Set<number>>(new Set());
  
  // 编辑状态
  const [isEditingTitle, setIsEditingTitle] = useState(false);
  const [isEditingSynopsis, setIsEditingSynopsis] = useState(false);
  const [editTitle, setEditTitle] = useState('');
  const [editSynopsis, setEditSynopsis] = useState('');
  const [saving, setSaving] = useState(false);
  
  const isLocked = script ? isScriptLocked(script.id) : false;
  const isAutomating = generationState.isGenerating && generationState.taskType === 'automate';

  useEffect(() => {
    if (id) loadScript(parseInt(id));
  }, [id]);

  const loadScript = async (scriptId: number) => {
    if (isNaN(scriptId)) {
      console.error('[loadScript] Invalid scriptId:', scriptId);
      toast.error('无效的剧本ID');
      setLoading(false);
      return;
    }

    console.log('[loadScript] Loading script:', scriptId);
    setLoading(true);
    try {
      const data = await scriptApi.get(scriptId);
      console.log('[loadScript] Data received:', data);
      setScript(data);
      
      // 默认展开第一章和第一个情节
      if (data.chapters && data.chapters.length > 0) {
        setExpandedChapters(new Set([data.chapters[0].id]));
        if (data.chapters[0].episodes && data.chapters[0].episodes.length > 0) {
          setExpandedEpisodes(new Set([data.chapters[0].episodes[0].id]));
        }
      }
    } catch (error: any) {
      console.error('加载失败:', error);
      let errorMsg = '加载剧本失败';
      
      if (error.response) {
        console.error('[loadScript] Server Error:', error.response.status, error.response.data);
        // 从响应中提取错误详情
        if (error.response.data?.detail) {
          errorMsg = error.response.data.detail;
        } else if (error.response.data?.message) {
          errorMsg = error.response.data.message;
        } else if (error.response.status === 404) {
          errorMsg = '剧本不存在';
        } else if (error.response.status === 500) {
          errorMsg = '服务器错误，请稍后重试';
        }
      } else if (error.request) {
        console.error('[loadScript] Network Error: No response received', error.request);
        errorMsg = '网络连接失败，请检查网络或后端服务';
      } else {
        console.error('[loadScript] Error Message:', error.message);
        errorMsg = error.message || '加载剧本失败';
      }
      
      toast.error(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  const handleAutomate = async () => {
    if (!script || isLocked) return;
    
    try {
      await startAutomation(script.id, script.title);
      // 自动化完成后重新加载剧本
      await loadScript(script.id);
    } catch (error) {
      // 错误已在 context 中处理
    }
  };

  const toggleChapter = (chapterId: number) => {
    setExpandedChapters(prev => {
      const next = new Set(prev);
      if (next.has(chapterId)) {
        next.delete(chapterId);
      } else {
        next.add(chapterId);
      }
      return next;
    });
  };

  const toggleEpisode = (episodeId: number) => {
    setExpandedEpisodes(prev => {
      const next = new Set(prev);
      if (next.has(episodeId)) {
        next.delete(episodeId);
      } else {
        next.add(episodeId);
      }
      return next;
    });
  };

  // 开始编辑标题
  const startEditTitle = () => {
    if (!script || isLocked) return;
    setEditTitle(script.title || '');
    setIsEditingTitle(true);
  };

  // 开始编辑概要
  const startEditSynopsis = () => {
    if (!script || isLocked) return;
    setEditSynopsis(script.content || '');
    setIsEditingSynopsis(true);
  };

  // 保存标题
  const saveTitle = async () => {
    if (!script || !editTitle.trim()) return;
    setSaving(true);
    try {
      const updated = await scriptApi.update(script.id, { title: editTitle.trim() });
      setScript({ ...script, title: updated.title });
      setIsEditingTitle(false);
      toast.success('标题已更新');
    } catch (error) {
      console.error('保存失败:', error);
      toast.error('保存失败');
    } finally {
      setSaving(false);
    }
  };

  // 保存概要
  const saveSynopsis = async () => {
    if (!script) return;
    setSaving(true);
    try {
      const updated = await scriptApi.update(script.id, { content: editSynopsis.trim() });
      setScript({ ...script, content: updated.content });
      setIsEditingSynopsis(false);
      toast.success('剧情概要已更新');
    } catch (error) {
      console.error('保存失败:', error);
      toast.error('保存失败');
    } finally {
      setSaving(false);
    }
  };

  // 取消编辑
  const cancelEditTitle = () => {
    setIsEditingTitle(false);
    setEditTitle('');
  };

  const cancelEditSynopsis = () => {
    setIsEditingSynopsis(false);
    setEditSynopsis('');
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="w-8 h-8 border-2 border-accent-primary border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!script) {
    return (
      <div className="text-center py-12">
        <p className="text-gray-400">剧本不存在</p>
        <Link to="/scripts" className="text-accent-primary hover:underline mt-2 inline-block">
          返回列表
        </Link>
      </div>
    );
  }

  return (
    <div className="relative">
      {/* 锁定覆盖层 - 阻止所有交互 */}
      {isLocked && (
        <div className="absolute inset-0 bg-dark-900/50 backdrop-blur-sm z-40 rounded-xl" />
      )}
      
      {/* 锁定提示 */}
      {isLocked && (
        <div className="mb-4 p-4 bg-amber-500/20 border border-amber-500/50 rounded-xl flex items-center gap-3 relative z-50">
          <Lock className="w-5 h-5 text-amber-400" />
          <div>
            <p className="text-amber-300 font-medium">自动化处理中</p>
            <p className="text-amber-300/70 text-sm">剧本正在进行自动化扩写与生成，暂时无法编辑</p>
          </div>
        </div>
      )}
      
      {/* 返回按钮和标题 */}
      <div className="flex items-center gap-4 mb-6">
        <Link
          to="/scripts"
          className="p-2 rounded-lg hover:bg-dark-700 text-gray-400 hover:text-white transition-colors"
        >
          <ArrowLeft className="w-5 h-5" />
        </Link>
        <div className="flex-1">
          {isEditingTitle ? (
            <div className="flex items-center gap-3">
              <input
                type="text"
                value={editTitle}
                onChange={(e) => setEditTitle(e.target.value)}
                className="text-2xl font-display font-bold bg-dark-700 border border-dark-500 rounded-lg px-3 py-1 text-white focus:border-accent-primary focus:outline-none w-full max-w-md"
                placeholder="输入剧本标题"
                autoFocus
                onKeyDown={(e) => {
                  if (e.key === 'Enter') saveTitle();
                  if (e.key === 'Escape') cancelEditTitle();
                }}
              />
              <button
                onClick={saveTitle}
                disabled={saving || !editTitle.trim()}
                className="p-2 rounded-lg bg-accent-primary/20 text-accent-primary hover:bg-accent-primary/30 transition-colors disabled:opacity-50"
              >
                {saving ? <Loader2 className="w-5 h-5 animate-spin" /> : <Save className="w-5 h-5" />}
              </button>
              <button
                onClick={cancelEditTitle}
                className="p-2 rounded-lg bg-dark-600 text-gray-400 hover:bg-dark-500 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
          ) : (
            <div className="flex items-center gap-3 group">
              <h1 className="text-3xl font-display font-bold text-white">{script.title}</h1>
              {script.genre && <span className="tag">{script.genre}</span>}
              {!isLocked && (
                <button
                  onClick={startEditTitle}
                  className="p-1.5 rounded-lg text-gray-500 hover:text-accent-primary hover:bg-dark-700 transition-colors opacity-0 group-hover:opacity-100"
                  title="编辑标题"
                >
                  <Edit3 className="w-4 h-4" />
                </button>
              )}
            </div>
          )}
          {script.description && (
            <p className="text-gray-400 mt-1">{script.description}</p>
          )}
        </div>
        <Link
          to={`/scripts/${script.id}/structure`}
          className="flex items-center gap-2 px-4 py-2.5 bg-dark-700 hover:bg-dark-600 text-white rounded-xl font-medium transition-colors"
        >
          <BookOpen className="w-5 h-5" />
          结构管理
        </Link>
        <button
          onClick={handleAutomate}
          disabled={isAutomating || isLocked}
          className="flex items-center gap-2 px-5 py-2.5 bg-gradient-to-r from-accent-primary to-accent-rose text-white rounded-xl font-medium transition-all btn-glow disabled:opacity-50"
        >
          {isAutomating ? (
            <>
              <Loader2 className="w-5 h-5 animate-spin" />
              处理中...
            </>
          ) : isLocked ? (
            <>
              <Lock className="w-5 h-5" />
              处理中...
            </>
          ) : (
            <>
              <Wand2 className="w-5 h-5" />
              自动化扩写与生成
            </>
          )}
        </button>
      </div>

      {/* 剧本概要 */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="glass rounded-xl p-6 mb-6"
      >
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-lg font-semibold text-white flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-accent-primary" />
            剧情概要
          </h2>
          {!isLocked && !isEditingSynopsis && (
            <button
              onClick={startEditSynopsis}
              className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-gray-400 hover:text-accent-primary hover:bg-dark-700 rounded-lg transition-colors"
            >
              <Edit3 className="w-4 h-4" />
              编辑
            </button>
          )}
        </div>
        
        {isEditingSynopsis ? (
          <div className="space-y-3">
            <div className="h-64">
              <VimEditor
                value={editSynopsis}
                onChange={(val) => setEditSynopsis(val)}
                placeholder="输入剧情概要..."
                autoFocus
                className="h-full"
              />
            </div>
            <div className="flex items-center gap-2 justify-end">
              <button
                onClick={cancelEditSynopsis}
                className="px-4 py-2 text-sm text-gray-400 hover:text-white bg-dark-600 hover:bg-dark-500 rounded-lg transition-colors"
              >
                取消
              </button>
              <button
                onClick={saveSynopsis}
                disabled={saving}
                className="flex items-center gap-2 px-4 py-2 text-sm text-white bg-accent-primary hover:bg-accent-primary/80 rounded-lg transition-colors disabled:opacity-50"
              >
                {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
                保存
              </button>
            </div>
          </div>
        ) : (
          script.content ? (
            <p className="text-gray-300 leading-relaxed whitespace-pre-wrap">{script.content}</p>
          ) : (
            <div className="text-center py-6">
              <p className="text-gray-500 mb-3">还没有添加剧情概要</p>
              <button
                onClick={startEditSynopsis}
                className="inline-flex items-center gap-1.5 text-sm text-accent-primary hover:underline"
              >
                <Plus className="w-4 h-4" />
                添加概要
              </button>
            </div>
          )
        )}
      </motion.div>

      {/* 角色列表 */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="glass rounded-xl p-6 mb-6"
      >
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-white flex items-center gap-2">
            <Users className="w-5 h-5 text-accent-secondary" />
            角色列表
            <span className="text-sm font-normal text-gray-500">
              ({script.characters?.length || 0} 个角色)
            </span>
          </h2>
          <Link
            to={`/scripts/${script.id}/characters`}
            className="flex items-center gap-1 text-sm text-accent-primary hover:underline"
          >
            管理角色
            <ChevronRight className="w-4 h-4" />
          </Link>
        </div>
        
        {script.characters && script.characters.length > 0 ? (
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
            {script.characters.slice(0, 8).map((character) => (
              <Link
                key={character.id}
                to={`/scripts/${script.id}/characters`}
                className="flex items-center gap-3 p-3 bg-dark-700/50 rounded-lg hover:bg-dark-700 transition-colors group"
              >
                <div className="w-10 h-10 rounded-lg bg-dark-600 flex items-center justify-center flex-shrink-0">
                  <User className="w-5 h-5 text-gray-500" />
                </div>
                <div className="min-w-0">
                  <h4 className="font-medium text-white truncate group-hover:text-accent-primary transition-colors">
                    {character.name}
                  </h4>
                  <p className="text-xs text-gray-500 truncate">
                    {character.role_type === 'protagonist' ? '主角' : 
                     character.role_type === 'antagonist' ? '反派' : 
                     character.role_type === 'supporting' ? '配角' : '龙套'}
                  </p>
                </div>
              </Link>
            ))}
            {script.characters.length > 8 && (
              <Link
                to={`/scripts/${script.id}/characters`}
                className="flex items-center justify-center p-3 bg-dark-700/30 rounded-lg hover:bg-dark-700/50 transition-colors text-gray-400 hover:text-white"
              >
                +{script.characters.length - 8} 更多
              </Link>
            )}
          </div>
        ) : (
          <div className="text-center py-6">
            <User className="w-10 h-10 text-gray-600 mx-auto mb-2" />
            <p className="text-sm text-gray-500 mb-3">还没有添加角色</p>
            <Link
              to={`/scripts/${script.id}/characters`}
              className="inline-flex items-center gap-1 text-sm text-accent-primary hover:underline"
            >
              <Plus className="w-4 h-4" />
              添加角色
            </Link>
          </div>
        )}
      </motion.div>

      {/* 章节和分镜 - 新结构 */}
      <div className="space-y-4">
        {script.chapters && script.chapters.length > 0 ? (
          // 新结构：章节 → 情节 → 分镜
          script.chapters.map((chapter, chapterIndex) => (
            <motion.div
              key={chapter.id}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: chapterIndex * 0.05 }}
              className="glass rounded-xl overflow-hidden"
            >
              {/* 章节标题 */}
              <button
                onClick={() => toggleChapter(chapter.id)}
                className="w-full flex items-center justify-between p-4 hover:bg-dark-700/50 transition-colors"
              >
                <div className="flex items-center gap-3">
                  {expandedChapters.has(chapter.id) ? (
                    <ChevronDown className="w-5 h-5 text-accent-primary" />
                  ) : (
                    <ChevronRight className="w-5 h-5 text-gray-400" />
                  )}
                  <BookOpen className="w-5 h-5 text-accent-primary" />
                  <span className="text-lg font-semibold text-white">
                    第 {chapter.chapter_number} 章{chapter.title ? `：${chapter.title}` : ''}
                  </span>
                  <span className="text-sm text-gray-500">
                    ({chapter.episodes.length} 个情节)
                  </span>
                </div>
              </button>

              {/* 情节列表 */}
              {expandedChapters.has(chapter.id) && (
                <div className="border-t border-dark-600">
                  {chapter.episodes.map((episode) => (
                    <div key={episode.id} className="border-b border-dark-600 last:border-b-0">
                      {/* 情节标题 */}
                      <button
                        onClick={() => toggleEpisode(episode.id)}
                        className="w-full flex items-center gap-3 p-3 pl-8 hover:bg-dark-700/30 transition-colors"
                      >
                        {expandedEpisodes.has(episode.id) ? (
                          <ChevronDown className="w-4 h-4 text-accent-secondary" />
                        ) : (
                          <ChevronRight className="w-4 h-4 text-gray-400" />
                        )}
                        <Clapperboard className="w-4 h-4 text-accent-secondary" />
                        <span className="font-medium text-white">
                          情节 {episode.episode_number}{episode.title ? `：${episode.title}` : ''}
                        </span>
                        {episode.mood && (
                          <span className="text-xs px-2 py-0.5 rounded-full bg-accent-secondary/10 text-accent-secondary">
                            {episode.mood}
                          </span>
                        )}
                        <span className="text-xs text-gray-500">
                          ({episode.scenes.length} 个分镜)
                        </span>
                      </button>

                      {/* 情节详情 */}
                      {expandedEpisodes.has(episode.id) && (
                        <div className="bg-dark-800/50">
                          {/* 情节详细信息展示 */}
                          {(episode.description || episode.mood || episode.inner_monologue || (episode.dialogues && episode.dialogues.length > 0)) && (
                            <div className="p-4 border-b border-dark-700 bg-dark-700/20">
                              <div className="space-y-4 text-sm">
                                {/* 情节描述 */}
                                {episode.description && (
                                  <div>
                                    <div className="text-xs text-gray-500 mb-1.5 font-medium flex items-center gap-1">
                                      <AlignLeft className="w-3 h-3" />
                                      情节描述
                                    </div>
                                    <p className="text-gray-300 leading-relaxed whitespace-pre-wrap pl-1 border-l-2 border-accent-primary/30">
                                      {episode.description}
                                    </p>
                                  </div>
                                )}

                                {/* 内心独白 */}
                                {episode.inner_monologue && (
                                  <div>
                                    <div className="text-xs text-gray-500 mb-1.5 font-medium flex items-center gap-1">
                                      <BrainCircuit className="w-3 h-3" />
                                      内心独白
                                    </div>
                                    <p className="text-gray-400 italic leading-relaxed pl-1 border-l-2 border-accent-secondary/30">
                                      {episode.inner_monologue}
                                    </p>
                                  </div>
                                )}

                                {/* 台词列表 */}
                                {episode.dialogues && episode.dialogues.length > 0 && (
                                  <div>
                                    <div className="text-xs text-gray-500 mb-1.5 font-medium flex items-center gap-1">
                                      <MessageSquare className="w-3 h-3" />
                                      台词列表
                                    </div>
                                    <div className="space-y-1.5 pl-1">
                                      {episode.dialogues.map((dialogue, idx) => (
                                        <div key={idx} className="flex gap-2 text-gray-300 text-xs">
                                          <span className="text-accent-primary shrink-0 font-medium min-w-[3em]">
                                            {dialogue.character}:
                                          </span>
                                          <span className="text-gray-400">{dialogue.line}</span>
                                        </div>
                                      ))}
                                    </div>
                                  </div>
                                )}
                              </div>
                            </div>
                          )}

                          {/* 分镜列表 */}
                          {episode.scenes.map((scene) => (
                            <Link
                              key={scene.id}
                              to={`/scripts/${script.id}/scenes/${scene.id}`}
                              className="block p-3 pl-16 border-t border-dark-700 hover:bg-dark-700/30 transition-colors group"
                            >
                              <div className="flex items-start gap-3">
                                <div className="w-8 h-8 rounded bg-dark-600 flex items-center justify-center flex-shrink-0">
                                  <span className="text-xs font-mono text-gray-400">
                                    {scene.sort_order + 1}
                                  </span>
                                </div>
                                <div className="flex-1 min-w-0">
                                  <div className="flex items-center gap-2 mb-1">
                                    <h4 className="text-sm font-medium text-white group-hover:text-accent-primary transition-colors">
                                      {scene.title || `分镜 ${scene.sort_order + 1}`}
                                    </h4>
                                    {scene.mood && (
                                      <span className="text-xs px-1.5 py-0.5 rounded bg-dark-600 text-gray-400">
                                        {scene.mood}
                                      </span>
                                    )}
                                  </div>
                                  {scene.content && (
                                    <p className="text-xs text-gray-500 line-clamp-1">
                                      {scene.content}
                                    </p>
                                  )}
                                  <div className="flex items-center gap-3 mt-1 text-xs text-gray-500">
                                    {scene.duration && (
                                      <span className="flex items-center gap-1">
                                        <Clock className="w-3 h-3" />
                                        {scene.duration}s
                                      </span>
                                    )}
                                    {scene.start_frame_prompt && (
                                      <span className="flex items-center gap-1 text-green-500">
                                        <Image className="w-3 h-3" />
                                        图片
                                      </span>
                                    )}
                                    {scene.video_prompt && (
                                      <span className="flex items-center gap-1 text-blue-500">
                                        <Video className="w-3 h-3" />
                                        视频
                                      </span>
                                    )}
                                  </div>
                                </div>
                                <Edit3 className="w-4 h-4 text-gray-400 opacity-0 group-hover:opacity-100 transition-opacity" />
                              </div>
                            </Link>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </motion.div>
          ))
        ) : (
          // 旧结构兼容：直接显示分镜
          script.scenes && script.scenes.length > 0 ? (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              className="glass rounded-xl overflow-hidden"
            >
              <div className="p-4 border-b border-dark-600">
                <span className="text-lg font-semibold text-white">所有分镜</span>
                <span className="text-sm text-gray-500 ml-2">({script.scenes.length} 个)</span>
              </div>
              <div>
                {script.scenes.map((scene) => (
                  <Link
                    key={scene.id}
                    to={`/scripts/${script.id}/scenes/${scene.id}`}
                    className="block p-4 border-b border-dark-600 last:border-b-0 hover:bg-dark-700/30 transition-colors group"
                  >
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-lg bg-dark-600 flex items-center justify-center">
                        <span className="text-sm font-mono text-gray-400">{scene.scene_number || scene.sort_order + 1}</span>
                      </div>
                      <div className="flex-1">
                        <h4 className="font-medium text-white group-hover:text-accent-primary">
                          {scene.title || `分镜 ${scene.scene_number || scene.sort_order + 1}`}
                        </h4>
                        {scene.content && (
                          <p className="text-sm text-gray-400 line-clamp-1">{scene.content}</p>
                        )}
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            </motion.div>
          ) : (
            <div className="glass rounded-xl p-12 text-center">
              <BookOpen className="w-12 h-12 text-gray-600 mx-auto mb-4" />
              <p className="text-gray-400">还没有内容，请前往「结构管理」添加章节和分镜</p>
              <Link 
                to={`/scripts/${script.id}/structure`}
                className="inline-flex items-center gap-2 mt-4 text-accent-primary hover:underline"
              >
                <Plus className="w-4 h-4" />
                添加内容
              </Link>
            </div>
          )
        )}
      </div>
    </div>
  );
}

