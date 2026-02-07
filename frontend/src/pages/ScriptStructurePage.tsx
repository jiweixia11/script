import { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  BookOpen, ChevronRight, ChevronDown, Plus, Trash2, Edit3, Save, X,
  Film, Clapperboard, ArrowLeft, GripVertical, Loader2, Wand2, Sparkles, FileText, Volume2,
  AlignLeft, BrainCircuit, MessageSquare
} from 'lucide-react';
import toast from 'react-hot-toast';
import { scriptApi, chapterApi, episodeApi, sceneApi } from '../services/api';
import { useGeneration } from '../contexts/GenerationContext';
import type { Script, Chapter, Episode, Scene } from '../types';

export default function ScriptStructurePage() {
  const { scriptId } = useParams<{ scriptId: string }>();
  
  const [script, setScript] = useState<Script | null>(null);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [loading, setLoading] = useState(true);
  
  // 展开状态
  const [expandedChapters, setExpandedChapters] = useState<Set<number>>(new Set());
  const [expandedEpisodes, setExpandedEpisodes] = useState<Set<number>>(new Set());
  const [expandedScenes, setExpandedScenes] = useState<Set<number>>(new Set());
  
  // 编辑状态
  const [editingChapter, setEditingChapter] = useState<number | null>(null);
  const [editingEpisode, setEditingEpisode] = useState<number | null>(null);
  const [editingScene, setEditingScene] = useState<number | null>(null);
  
  // 新建表单
  const [showNewChapter, setShowNewChapter] = useState(false);
  const [showNewEpisode, setShowNewEpisode] = useState<number | null>(null);
  const [showNewScene, setShowNewScene] = useState<number | null>(null);
  
  // 表单数据
  const [chapterForm, setChapterForm] = useState({ chapter_number: 1, title: '', summary: '' });
  const [episodeForm, setEpisodeForm] = useState({ episode_number: 1, title: '', description: '', mood: '' });
  const [sceneForm, setSceneForm] = useState({ title: '', content: '', duration: 0, mood: '' });
  
  const { state: generationState, startTask, updateTask, finishTask, generatingChapters, generatingEpisodes, addGeneratingChapter, removeGeneratingChapter, addGeneratingEpisode, removeGeneratingEpisode, addTask, updateTaskById, finishTaskById } = useGeneration();
  const [generatingAllChapters, setGeneratingAllChapters] = useState(false);
  
  // 生成配置
  const [episodesPerChapter, setEpisodesPerChapter] = useState(3);
  const [scenesPerEpisode, setScenesPerEpisode] = useState(8);
  
  // 继续解析小说
  const [showParseNovel, setShowParseNovel] = useState(false);
  const [novelContent, setNovelContent] = useState('');
  const [parsingNovel, setParsingNovel] = useState(false);
  
  // 添加章节模式: 'manual' = 手动添加, 'parse' = 解析小说
  const [addChapterMode, setAddChapterMode] = useState<'select' | 'manual' | 'parse'>('select');

  // 音频生成状态
  const [isGeneratingAudio, setIsGeneratingAudio] = useState(false);
  const [audioProgress, setAudioProgress] = useState<{
    step: string;
    message: string;
    percentage: number;
    generated_count?: number;
    total_count?: number;
  } | null>(null);
  const [audioStats, setAudioStats] = useState<{
    generated: number;
    total: number;
  } | null>(null);

  const handleGenerateAudio = async () => {
    if (!scriptId) return;
    
    setIsGeneratingAudio(true);
    setAudioProgress({
      step: 'start',
      message: '正在准备生成音频...',
      percentage: 0
    });
    
    // 使用 EventSource 监听 SSE
    const eventSource = new EventSource(`/api/scripts/${scriptId}/generate-audio`);
    
    eventSource.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        
        if (data.is_complete) {
          eventSource.close();
          setIsGeneratingAudio(false);
          setAudioProgress(null);
          toast.success(data.message);
          // 更新统计信息
          if (data.generated_count !== undefined && data.total_count !== undefined) {
            setAudioStats({
              generated: data.generated_count,
              total: data.total_count
            });
          }
          // 重新加载剧本以更新数据
          loadData(parseInt(scriptId));
        } else if (data.step === 'error') {
            eventSource.close();
            setIsGeneratingAudio(false);
            setAudioProgress(null);
            toast.error(data.message);
        } else {
          setAudioProgress({
            step: data.step,
            message: data.message,
            percentage: data.percentage,
            generated_count: data.generated_count,
            total_count: data.total_count
          });
        }
      } catch (error) {
        console.error('Error parsing SSE data:', error);
      }
    };
    
    eventSource.onerror = (error) => {
      console.error('SSE error:', error);
      eventSource.close();
      setIsGeneratingAudio(false);
      setAudioProgress(null);
      toast.error('音频生成失败');
    };
  };

  useEffect(() => {
    if (scriptId) {
      loadData(parseInt(scriptId));
    }
  }, [scriptId]);

  const loadData = async (id: number) => {
    console.log('[loadData] Starting load for id:', id);
    setLoading(true);
    try {
      // 1. 获取剧本详情（带重试逻辑）
      console.log('[loadData] Calling scriptApi.get');
      let scriptData = null;
      let retries = 0;
      const maxRetries = 3;
      while (retries < maxRetries && !scriptData) {
        try {
          scriptData = await scriptApi.get(id);
          console.log('[loadData] Script data received:', scriptData);
          setScript(scriptData);
          break;
        } catch (err: any) {
          retries++;
          console.error(`[loadData] Failed to fetch script (attempt ${retries}/${maxRetries}):`, err);
          
          if (retries >= maxRetries) {
            // 最后一次尝试失败
            const errorMsg = err?.response?.data?.detail || err?.message || '获取剧本详情失败';
            console.error('[loadData] All retries failed:', errorMsg);
            toast.error(`获取剧本详情失败: ${errorMsg}`);
            throw err;
          }
          
          // 等待后重试
          await new Promise(resolve => setTimeout(resolve, 300 * retries));
        }
      }

      // 2. 获取章节列表
      console.log('[loadData] Calling chapterApi.listByScript');
      try {
        const chaptersData = await chapterApi.listByScript(id);
        console.log('[loadData] Chapters data received:', chaptersData);
        setChapters(chaptersData);
        if (generatingChapters.size > 0) {
          for (const cid of Array.from(generatingChapters)) {
            const ch = chaptersData.find((c: Chapter) => c.id === cid);
            if (ch && ch.episodes && ch.episodes.length > 0) {
              removeGeneratingChapter(cid);
              finishTaskById(`chapter-${cid}`);
            }
          }
        }
        if (generatingEpisodes.size > 0) {
          const allEpisodes = chaptersData.flatMap((c: Chapter) => c.episodes || []);
          for (const eid of Array.from(generatingEpisodes)) {
            const ep = allEpisodes.find((e: Episode) => e.id === eid);
            if (ep && ep.scenes && ep.scenes.length > 0) {
              removeGeneratingEpisode(eid);
              finishTaskById(`episode-${eid}`);
            }
          }
        }
        
        // 统计已生成的音频数量
        let totalDialogues = 0;
        let generatedDialogues = 0;
        chaptersData.forEach((chapter: Chapter) => {
          chapter.episodes.forEach((episode: Episode) => {
            episode.scenes.forEach((scene: Scene) => {
              if (scene.dialogues) {
                scene.dialogues.forEach((dialogue) => {
                  if (dialogue.line) {
                    totalDialogues++;
                    if (dialogue.audio_url) {
                      generatedDialogues++;
                    }
                  }
                });
              }
            });
          });
        });
        setAudioStats({
          generated: generatedDialogues,
          total: totalDialogues
        });
        
      } catch (err) {
        console.error('[loadData] Failed to fetch chapters:', err);
        toast.error('获取章节列表失败');
        // 章节获取失败不影响剧本显示
      }
    } catch (error: any) {
      console.error('加载失败:', error);
      // 如果还没有显示错误消息（比如在重试循环中失败），在这里显示
      const errorMsg = error?.response?.data?.detail || error?.message || '加载剧本失败';
      toast.error(`加载剧本失败: ${errorMsg}`);
    } finally {
      setLoading(false);
    }
  };

  // 章节操作
  const toggleChapter = (id: number) => {
    setExpandedChapters(prev => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const handleCreateChapter = async () => {
    if (!scriptId) return;
    try {
      const newChapter = await chapterApi.create(parseInt(scriptId), chapterForm);
      setChapters([...chapters, { ...newChapter, episodes: [] }]);
      setShowNewChapter(false);
      setAddChapterMode('select');
      setChapterForm({ chapter_number: chapters.length + 2, title: '', summary: '' });
      toast.success('章节创建成功');
    } catch (error) {
      toast.error('创建失败');
    }
  };

  // 继续解析小说内容
  const handleContinueParseNovel = async () => {
    if (!scriptId || !novelContent.trim()) {
      toast.error('请输入小说内容');
      return;
    }
    
    if (novelContent.trim().length < 50) {
      toast.error('小说内容太短，请输入至少50个字符');
      return;
    }
    
    setParsingNovel(true);
    
    try {
      // 调用继续解析 API
      const result = await scriptApi.continueParseNovel(parseInt(scriptId), {
        content: novelContent.trim(),
        start_chapter_number: chapters.length + 1,
      });
      
      // 重新加载数据
      await loadData(parseInt(scriptId));
      
      // 重置状态
      setNovelContent('');
      setAddChapterMode('select');
      
      // 展开新添加的章节
      if (result.new_chapters && result.new_chapters.length > 0) {
        const newChapterIds = result.new_chapters.map((c: any) => c.id);
        setExpandedChapters(prev => new Set([...prev, ...newChapterIds]));
      }
      
      toast.success(`成功解析并添加了 ${result.new_chapters?.length || 0} 个章节`);
    } catch (error) {
      console.error('解析小说失败:', error);
      toast.error('解析小说失败，请重试');
    } finally {
      setParsingNovel(false);
    }
  };

  const handleUpdateChapter = async (chapter: Chapter) => {
    try {
      const updated = await chapterApi.update(chapter.id, {
        chapter_number: chapter.chapter_number,
        title: chapter.title,
        summary: chapter.summary,
      });
      setChapters(chapters.map(c => c.id === chapter.id ? { ...updated, episodes: c.episodes } : c));
      setEditingChapter(null);
      toast.success('更新成功');
    } catch (error) {
      toast.error('更新失败');
    }
  };

  const handleDeleteChapter = async (id: number) => {
    if (!confirm('确定要删除这个章节吗？其下的所有情节和分镜也会被删除。')) return;
    try {
      await chapterApi.delete(id);
      setChapters(chapters.filter(c => c.id !== id));
      toast.success('删除成功');
    } catch (error) {
      toast.error('删除失败');
    }
  };

  // 情节操作
  const toggleEpisode = (id: number) => {
    setExpandedEpisodes(prev => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const handleCreateEpisode = async (chapterId: number) => {
    try {
      const chapter = chapters.find(c => c.id === chapterId);
      const newEpisode = await episodeApi.create(chapterId, {
        ...episodeForm,
        episode_number: (chapter?.episodes.length || 0) + 1,
      });
      setChapters(chapters.map(c => 
        c.id === chapterId 
          ? { ...c, episodes: [...c.episodes, { ...newEpisode, scenes: [] }] }
          : c
      ));
      setShowNewEpisode(null);
      setEpisodeForm({ episode_number: 1, title: '', description: '', mood: '' });
      toast.success('情节创建成功');
    } catch (error) {
      toast.error('创建失败');
    }
  };

  const handleUpdateEpisode = async (chapterId: number, episode: Episode) => {
    try {
      const updated = await episodeApi.update(episode.id, {
        episode_number: episode.episode_number,
        title: episode.title,
        description: episode.description,
        mood: episode.mood,
      });
      setChapters(chapters.map(c => 
        c.id === chapterId 
          ? { ...c, episodes: c.episodes.map(e => e.id === episode.id ? { ...updated, scenes: e.scenes } : e) }
          : c
      ));
      setEditingEpisode(null);
      toast.success('更新成功');
    } catch (error) {
      toast.error('更新失败');
    }
  };

  const handleDeleteEpisode = async (chapterId: number, episodeId: number) => {
    if (!confirm('确定要删除这个情节吗？其下的所有分镜也会被删除。')) return;
    try {
      await episodeApi.delete(episodeId);
      setChapters(chapters.map(c => 
        c.id === chapterId 
          ? { ...c, episodes: c.episodes.filter(e => e.id !== episodeId) }
          : c
      ));
      toast.success('删除成功');
    } catch (error) {
      toast.error('删除失败');
    }
  };

  // 分镜操作
  const toggleScene = (id: number) => {
    setExpandedScenes(prev => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const handleCreateScene = async (episodeId: number) => {
    try {
      const newScene = await sceneApi.createInEpisode(episodeId, sceneForm);
      // 更新章节中的情节中的分镜列表
      setChapters(chapters.map(c => ({
        ...c,
        episodes: c.episodes.map(e => 
          e.id === episodeId 
            ? { ...e, scenes: [...e.scenes, newScene] }
            : e
        )
      })));
      setShowNewScene(null);
      setSceneForm({ title: '', content: '', duration: 0, mood: '' });
      toast.success('分镜创建成功');
    } catch (error) {
      toast.error('创建失败');
    }
  };

  const handleDeleteScene = async (episodeId: number, sceneId: number) => {
    if (!confirm('确定要删除这个分镜吗？')) return;
    try {
      await sceneApi.delete(sceneId);
      setChapters(chapters.map(c => ({
        ...c,
        episodes: c.episodes.map(e => 
          e.id === episodeId 
            ? { ...e, scenes: e.scenes.filter(s => s.id !== sceneId) }
            : e
        )
      })));
      toast.success('删除成功');
    } catch (error) {
      toast.error('删除失败');
    }
  };

  // AI 生成章节的情节（支持并发生成）
  const handleGenerateEpisodes = async (chapterId: number) => {
    if (!scriptId) return;
    
    // 防止重复点击同一个chapter
    if (generatingChapters.has(chapterId)) {
      console.log('[handleGenerateEpisodes] Already generating this chapter, skip');
      return;
    }
    
    const chapter = chapters.find(c => c.id === chapterId);
    const chapterName = chapter ? `第 ${chapter.chapter_number} 章${chapter.title ? `: ${chapter.title}` : ''}` : '';
    
    console.log('[handleGenerateEpisodes] Starting for chapter:', chapterId, chapterName);
    
    // 添加到正在生成的集合
    addGeneratingChapter(chapterId);
    addTask(`chapter-${chapterId}`, 'episodes', `正在生成 ${chapterName} 的情节...`, script?.title);
    
    try {
      const updatedChapter = await scriptApi.generateChapterEpisodes(
        parseInt(scriptId), 
        chapterId, 
        { episodes_count: episodesPerChapter }
      );
      
      console.log('[handleGenerateEpisodes] Success, episodes:', updatedChapter.episodes?.length);
      
      // 重新加载数据以确保 UI 更新
      await loadData(parseInt(scriptId));
      
      // 展开该章节
      setExpandedChapters(prev => new Set([...prev, chapterId]));
      
      toast.success(`${chapterName} 成功生成 ${updatedChapter.episodes?.length || 0} 个情节`);
    } catch (error: any) {
      console.error('[handleGenerateEpisodes] Error:', error);
      const errorMsg = error?.response?.data?.detail || error?.message || '生成情节失败';
      if (error?.response?.status === 404) {
        toast.error('数据已过期，正在刷新...');
        if (scriptId) await loadData(parseInt(scriptId));
      } else {
        toast.error(`${chapterName} 生成情节失败: ${errorMsg}`);
      }
    } finally {
      // 从正在生成的集合中移除
      removeGeneratingChapter(chapterId);
      finishTaskById(`chapter-${chapterId}`);
    }
  };

  // AI 生成情节的分镜（支持并发生成）
  const handleGenerateScenes = async (episodeId: number) => {
    if (!scriptId) return;
    
    // 防止重复点击同一个episode
    if (generatingEpisodes.has(episodeId)) {
      console.log('[handleGenerateScenes] Already generating this episode, skip');
      return;
    }
    
    // 查找情节信息
    let episodeName = '';
    for (const c of chapters) {
      const ep = c.episodes.find(e => e.id === episodeId);
      if (ep) {
        episodeName = `情节 ${ep.episode_number}${ep.title ? `: ${ep.title}` : ''}`;
        break;
      }
    }
    
    console.log('[handleGenerateScenes] Starting for episode:', episodeId, episodeName);
    
    // 添加到正在生成的集合
    addGeneratingEpisode(episodeId);
    addTask(`episode-${episodeId}`, 'scenes', `正在生成 ${episodeName} 的分镜...`, script?.title);
    
    try {
      const updatedEpisode = await scriptApi.generateEpisodeScenes(
        parseInt(scriptId), 
        episodeId, 
        { scenes_count: scenesPerEpisode }
      );
      
      console.log('[handleGenerateScenes] Success, scenes:', updatedEpisode.scenes?.length);
      
      toast.success(`${episodeName} 成功生成 ${updatedEpisode.scenes?.length || 0} 个分镜`);
      
      // 重新加载数据以确保 UI 更新
      try {
        await loadData(parseInt(scriptId));
      } catch (reloadError: any) {
        console.error('[handleGenerateScenes] Failed to reload data after generation:', reloadError);
        // 即使重新加载失败，生成分镜已经成功，所以只显示警告
        toast.error('分镜生成成功，但刷新数据失败，请手动刷新页面');
      }
      
    } catch (error: any) {
      console.error('[handleGenerateScenes] Error:', error);
      const errorMsg = error?.response?.data?.detail || error?.message || '生成分镜失败';
      if (error?.response?.status === 404) {
        toast.error('数据已过期，正在刷新...');
        if (scriptId) {
          try {
            await loadData(parseInt(scriptId));
          } catch (reloadError) {
            console.error('[handleGenerateScenes] Failed to reload after 404:', reloadError);
          }
        }
      } else {
        toast.error(`${episodeName} 生成分镜失败: ${errorMsg}`);
      }
    } finally {
      // 从正在生成的集合中移除
      removeGeneratingEpisode(episodeId);
      finishTaskById(`episode-${episodeId}`);
    }
  };

  // 批量生成所有章节的内容
  const handleGenerateAllContent = async () => {
    if (!scriptId) return;
    
    const emptyChapters = chapters.filter(c => c.episodes.length === 0);
    if (emptyChapters.length === 0) {
      toast.error('所有章节都已有情节，无需生成');
      return;
    }
    
    // 计算总任务数：每个空白章节需要生成情节，然后每个情节需要生成分镜
    const totalTasks = emptyChapters.length * (1 + episodesPerChapter);
    let completedTasks = 0;
    
    setGeneratingAllChapters(true);
    startTask('batch', '正在批量生成内容...', script?.title);
    updateTask(`准备处理 ${emptyChapters.length} 个章节...`, 0, 0, totalTasks);
    
    let successCount = 0;
    
    try {
      for (const chapter of emptyChapters) {
        const chapterName = `第 ${chapter.chapter_number} 章${chapter.title ? `: ${chapter.title}` : ''}`;
        
        try {
          updateTask(`正在为 ${chapterName} 生成情节...`, Math.round(completedTasks / totalTasks * 100), completedTasks, totalTasks);
          
          const updatedChapter = await scriptApi.generateChapterEpisodes(
            parseInt(scriptId), 
            chapter.id, 
            { episodes_count: episodesPerChapter }
          );
          
          // 更新章节数据
          setChapters(prev => prev.map(c => 
            c.id === chapter.id 
              ? { ...c, episodes: updatedChapter.episodes.map(e => ({ ...e, scenes: e.scenes || [] })) }
              : c
          ));
          
          successCount++;
          completedTasks++;
          
          // 为每个情节生成分镜
          for (let i = 0; i < updatedChapter.episodes.length; i++) {
            const episode = updatedChapter.episodes[i];
            const episodeName = `情节 ${episode.episode_number}${episode.title ? `: ${episode.title}` : ''}`;
            
            updateTask(`正在为 ${episodeName} 生成分镜...`, Math.round(completedTasks / totalTasks * 100), completedTasks, totalTasks);
            
            try {
              const updatedEpisode = await scriptApi.generateEpisodeScenes(
                parseInt(scriptId), 
                episode.id, 
                { scenes_count: scenesPerEpisode }
              );
              
              setChapters(prev => prev.map(c => ({
                ...c,
                episodes: c.episodes.map(e => 
                  e.id === episode.id 
                    ? { ...e, scenes: updatedEpisode.scenes || [] }
                    : e
                )
              })));
            } catch (err) {
              console.error(`生成情节 ${episode.id} 分镜失败:`, err);
            }
            
            completedTasks++;
          }
        } catch (err) {
          console.error(`生成章节 ${chapter.id} 情节失败:`, err);
          completedTasks += 1 + episodesPerChapter; // 跳过这个章节的所有任务
        }
      }
      
      // 重新加载数据以确保 UI 更新
      await loadData(parseInt(scriptId));
      
      // 展开所有章节
      setExpandedChapters(new Set(chapters.map(c => c.id)));
      
      finishTask(`批量生成完成，处理了 ${successCount} 个章节`);
    } catch (error) {
      console.error('批量生成失败:', error);
      finishTask();
      toast.error('批量生成失败');
    } finally {
      setGeneratingAllChapters(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-dark-900 flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-accent-primary" />
      </div>
    );
  }

  return (
    <div className="p-8">
      {/* 头部 */}
      <div className="flex items-center gap-4 mb-8">
        <Link 
          to={`/scripts/${scriptId}`}
          className="p-2 rounded-lg hover:bg-dark-700 transition-colors"
        >
          <ArrowLeft className="w-5 h-5" />
        </Link>
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <BookOpen className="w-6 h-6 text-accent-primary" />
            {script?.title} - 结构管理
          </h1>
          <p className="text-gray-400 mt-1">管理章节、情节和分镜的层级结构</p>
        </div>
      </div>

      {/* 批量生成工具栏 */}
      {chapters.length > 0 && chapters.some(c => c.episodes.length === 0) && (
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass rounded-xl p-4 mb-6"
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Sparkles className="w-5 h-5 text-accent-primary" />
              <div>
                <h3 className="font-medium">AI 批量生成</h3>
                <p className="text-sm text-gray-400">自动为所有空白章节生成情节和分镜</p>
              </div>
            </div>
            
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-2">
                <label className="text-xs text-gray-400">每章情节数</label>
                <input
                  type="number"
                  min={1}
                  max={5}
                  value={episodesPerChapter}
                  onChange={(e) => setEpisodesPerChapter(parseInt(e.target.value) || 2)}
                  className="w-16 px-2 py-1 bg-dark-700 rounded border border-dark-600 text-sm text-center"
                />
              </div>
              <div className="flex items-center gap-2">
                <label className="text-xs text-gray-400">每情节分镜数</label>
                <input
                  type="number"
                  min={1}
                  max={5}
                  value={scenesPerEpisode}
                  onChange={(e) => setScenesPerEpisode(parseInt(e.target.value) || 2)}
                  className="w-16 px-2 py-1 bg-dark-700 rounded border border-dark-600 text-sm text-center"
                />
              </div>
              <button
                onClick={handleGenerateAllContent}
                disabled={generatingAllChapters || generationState.isGenerating}
                className={`
                  flex items-center gap-2 px-4 py-2 rounded-lg transition-colors
                  ${generatingAllChapters
                    ? 'bg-dark-600 text-gray-500 cursor-not-allowed'
                    : 'bg-gradient-to-r from-accent-primary to-accent-rose text-white hover:opacity-90'
                  }
                `}
              >
                {generatingAllChapters ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>正在生成...</span>
                  </>
                ) : (
                  <>
                    <Wand2 className="w-4 h-4" />
                    <span>批量生成所有内容</span>
                  </>
                )}
              </button>
              
              <div className="flex items-center gap-3">
                {audioStats && audioStats.total > 0 && (
                  <div className="flex items-center gap-2 px-3 py-2 bg-dark-800 rounded-lg border border-dark-600">
                    <span className="text-xs text-gray-400">已生成:</span>
                    <span className={`text-sm font-medium ${audioStats.generated === audioStats.total ? 'text-green-400' : 'text-accent-primary'}`}>
                      {audioStats.generated} / {audioStats.total}
                    </span>
                    {audioStats.generated === audioStats.total && (
                      <span className="text-xs text-green-400">✓</span>
                    )}
                    {audioStats.total > 0 && (
                      <div className="w-24 h-1.5 bg-dark-600 rounded-full overflow-hidden">
                        <div 
                          className="h-full bg-accent-primary transition-all duration-300"
                          style={{ width: `${(audioStats.generated / audioStats.total) * 100}%` }}
                        />
                      </div>
                    )}
                  </div>
                )}
                <button
                  onClick={handleGenerateAudio}
                  disabled={isGeneratingAudio || Boolean(audioStats && audioStats.generated === audioStats.total && audioStats.total > 0)}
                  className={`
                    flex items-center gap-2 px-4 py-2 rounded-lg transition-colors
                    ${isGeneratingAudio || (audioStats && audioStats.generated === audioStats.total && audioStats.total > 0)
                      ? 'bg-dark-600 text-gray-500 cursor-not-allowed'
                      : 'bg-dark-700 hover:bg-dark-600 text-gray-200 border border-dark-600'
                    }
                  `}
                >
                  {isGeneratingAudio ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>生成中...</span>
                    </>
                  ) : audioStats && audioStats.generated === audioStats.total && audioStats.total > 0 ? (
                    <>
                      <Volume2 className="w-4 h-4" />
                      <span>已全部生成</span>
                    </>
                  ) : (
                    <>
                      <Volume2 className="w-4 h-4" />
                      <span>生成配音</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>
        </motion.div>
      )}

      {/* 添加章节区域 */}
      <div className="mb-6">
        <AnimatePresence mode="wait">
          {addChapterMode === 'select' ? (
            /* 选择添加方式 */
            <motion.div
              key="select"
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="flex items-center gap-3"
            >
              <button
                onClick={() => {
                  setChapterForm({ chapter_number: chapters.length + 1, title: '', summary: '' });
                  setAddChapterMode('manual');
                }}
                className="flex items-center gap-2 px-4 py-2 bg-accent-primary/10 hover:bg-accent-primary/20 text-accent-primary rounded-lg transition-colors"
              >
                <Plus className="w-4 h-4" />
                手动添加章节
              </button>
              <button
                onClick={() => {
                  setNovelContent('');
                  setAddChapterMode('parse');
                }}
                className="flex items-center gap-2 px-4 py-2 bg-accent-cyan/10 hover:bg-accent-cyan/20 text-accent-cyan rounded-lg transition-colors"
              >
                <FileText className="w-4 h-4" />
                继续解析小说
              </button>
            </motion.div>
          ) : addChapterMode === 'manual' ? (
            /* 手动添加章节表单 */
            <motion.div 
              key="manual"
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="glass rounded-xl p-4"
            >
              <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
                <Plus className="w-5 h-5 text-accent-primary" />
                手动添加章节
              </h3>
              <div className="grid grid-cols-3 gap-4 mb-4">
                <div>
                  <label className="block text-sm text-gray-400 mb-1">章节号</label>
                  <input
                    type="number"
                    value={chapterForm.chapter_number}
                    onChange={e => setChapterForm({ ...chapterForm, chapter_number: parseInt(e.target.value) })}
                    className="w-full px-3 py-2 bg-dark-700 rounded-lg border border-dark-600 focus:border-accent-primary outline-none"
                  />
                </div>
                <div className="col-span-2">
                  <label className="block text-sm text-gray-400 mb-1">章节标题</label>
                  <input
                    type="text"
                    value={chapterForm.title}
                    onChange={e => setChapterForm({ ...chapterForm, title: e.target.value })}
                    placeholder="第一章：开端"
                    className="w-full px-3 py-2 bg-dark-700 rounded-lg border border-dark-600 focus:border-accent-primary outline-none"
                  />
                </div>
              </div>
              <div className="mb-4">
                <label className="block text-sm text-gray-400 mb-1">章节摘要</label>
                <textarea
                  value={chapterForm.summary}
                  onChange={e => setChapterForm({ ...chapterForm, summary: e.target.value })}
                  placeholder="简要描述本章内容..."
                  rows={2}
                  className="w-full px-3 py-2 bg-dark-700 rounded-lg border border-dark-600 focus:border-accent-primary outline-none resize-none"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button
                  onClick={() => setAddChapterMode('select')}
                  className="px-4 py-2 rounded-lg hover:bg-dark-700 transition-colors"
                >
                  取消
                </button>
                <button
                  onClick={handleCreateChapter}
                  className="px-4 py-2 bg-accent-primary hover:bg-accent-primary/80 rounded-lg transition-colors"
                >
                  创建章节
                </button>
              </div>
            </motion.div>
          ) : (
            /* 继续解析小说 */
            <motion.div 
              key="parse"
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="glass rounded-xl p-4"
            >
              <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
                <FileText className="w-5 h-5 text-accent-cyan" />
                继续解析小说
              </h3>
              <p className="text-sm text-gray-400 mb-4">
                粘贴小说的后续内容，AI 将自动解析并添加为新章节（从第 {chapters.length + 1} 章开始）
              </p>
              <div className="mb-4">
                <textarea
                  value={novelContent}
                  onChange={e => setNovelContent(e.target.value)}
                  placeholder="将小说的后续内容粘贴到这里...&#10;&#10;AI 将自动分析并提取：&#10;• 新的角色信息&#10;• 章节结构&#10;• 情节划分&#10;• 分镜场景"
                  rows={8}
                  className="w-full px-4 py-3 bg-dark-700 rounded-lg border border-dark-600 focus:border-accent-cyan outline-none resize-none font-mono text-sm leading-relaxed"
                />
                <div className="flex justify-between mt-2">
                  <span className="text-xs text-gray-500">{novelContent.length} 字符</span>
                  <span className="text-xs text-gray-500">建议输入 500-10000 字符</span>
                </div>
              </div>
              <div className="flex justify-end gap-2">
                <button
                  onClick={() => {
                    setAddChapterMode('select');
                    setNovelContent('');
                  }}
                  className="px-4 py-2 rounded-lg hover:bg-dark-700 transition-colors"
                  disabled={parsingNovel}
                >
                  取消
                </button>
                <button
                  onClick={handleContinueParseNovel}
                  disabled={parsingNovel || novelContent.trim().length < 50}
                  className={`
                    flex items-center gap-2 px-4 py-2 rounded-lg transition-colors
                    ${parsingNovel || novelContent.trim().length < 50
                      ? 'bg-dark-600 text-gray-500 cursor-not-allowed'
                      : 'bg-accent-cyan hover:bg-accent-cyan/80 text-white'
                    }
                  `}
                >
                  {parsingNovel ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      正在解析...
                    </>
                  ) : (
                    <>
                      <Wand2 className="w-4 h-4" />
                      开始解析
                    </>
                  )}
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* 章节列表 */}
      <div className="space-y-4">
        {chapters.length === 0 ? (
          <div className="glass rounded-xl p-12 text-center">
            <BookOpen className="w-12 h-12 text-gray-600 mx-auto mb-4" />
            <p className="text-gray-400">还没有章节，点击上方按钮创建第一个章节</p>
          </div>
        ) : (
          <AnimatePresence>
            {chapters.map((chapter) => (
              <motion.div
                key={chapter.id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                className="glass rounded-xl overflow-hidden"
              >
                {/* 章节头部 */}
                <div 
                  className="flex items-center gap-3 p-4 cursor-pointer hover:bg-dark-700/50 transition-colors"
                  onClick={() => toggleChapter(chapter.id)}
                >
                  <GripVertical className="w-4 h-4 text-gray-600" />
                  {expandedChapters.has(chapter.id) ? (
                    <ChevronDown className="w-5 h-5 text-accent-primary" />
                  ) : (
                    <ChevronRight className="w-5 h-5 text-gray-400" />
                  )}
                  <BookOpen className="w-5 h-5 text-accent-primary" />
                  
                  {editingChapter === chapter.id ? (
                    <div className="flex-1 flex items-center gap-2" onClick={e => e.stopPropagation()}>
                      <input
                        type="number"
                        value={chapter.chapter_number}
                        onChange={e => {
                          const updated = { ...chapter, chapter_number: parseInt(e.target.value) };
                          setChapters(chapters.map(c => c.id === chapter.id ? updated : c));
                        }}
                        className="w-16 px-2 py-1 bg-dark-600 rounded border border-dark-500"
                      />
                      <input
                        type="text"
                        value={chapter.title || ''}
                        onChange={e => {
                          const updated = { ...chapter, title: e.target.value };
                          setChapters(chapters.map(c => c.id === chapter.id ? updated : c));
                        }}
                        className="flex-1 px-2 py-1 bg-dark-600 rounded border border-dark-500"
                      />
                      <button
                        onClick={() => handleUpdateChapter(chapter)}
                        className="p-1 text-green-400 hover:text-green-300"
                      >
                        <Save className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => setEditingChapter(null)}
                        className="p-1 text-gray-400 hover:text-white"
                      >
                        <X className="w-4 h-4" />
                      </button>
                    </div>
                  ) : (
                    <>
                      <span className="font-semibold">
                        第 {chapter.chapter_number} 章
                        {chapter.title && `: ${chapter.title}`}
                      </span>
                      <span className="text-sm text-gray-500 ml-2">
                        ({chapter.episodes.length} 个情节)
                      </span>
                    </>
                  )}
                  
                  <div className="ml-auto flex items-center gap-1" onClick={e => e.stopPropagation()}>
                    {/* AI 生成情节按钮 */}
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        e.preventDefault();
                        handleGenerateEpisodes(chapter.id);
                      }}
                      disabled={generatingChapters.has(chapter.id) || generatingAllChapters}
                      className={`
                        flex items-center gap-1 px-2 py-1 rounded text-xs transition-colors
                        ${generatingChapters.has(chapter.id)
                          ? 'bg-dark-600 text-gray-500 cursor-not-allowed'
                          : 'bg-accent-primary/10 text-accent-primary hover:bg-accent-primary/20'
                        }
                      `}
                      title="AI 生成情节"
                    >
                      {generatingChapters.has(chapter.id) ? (
                        <>
                          <Loader2 className="w-3 h-3 animate-spin" />
                          <span>生成中...</span>
                        </>
                      ) : (
                        <>
                          <Wand2 className="w-3 h-3" />
                          <span>生成情节</span>
                        </>
                      )}
                    </button>
                    <button
                      onClick={() => setEditingChapter(chapter.id)}
                      className="p-1.5 rounded hover:bg-dark-600 text-gray-400 hover:text-white transition-colors"
                    >
                      <Edit3 className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => handleDeleteChapter(chapter.id)}
                      className="p-1.5 rounded hover:bg-dark-600 text-gray-400 hover:text-red-400 transition-colors"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {/* 章节内容（情节列表） */}
                <AnimatePresence>
                  {expandedChapters.has(chapter.id) && (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: 'auto', opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      className="border-t border-dark-700"
                    >
                      <div className="p-4 pl-12 space-y-3">
                        {/* 情节列表 */}
                        {chapter.episodes.map((episode) => (
                          <div key={episode.id} className="bg-dark-800 rounded-lg overflow-hidden">
                            {/* 情节头部 */}
                            <div 
                              className="flex items-center gap-3 p-3 cursor-pointer hover:bg-dark-700/50 transition-colors"
                              onClick={() => toggleEpisode(episode.id)}
                            >
                              <GripVertical className="w-3.5 h-3.5 text-gray-600" />
                              {expandedEpisodes.has(episode.id) ? (
                                <ChevronDown className="w-4 h-4 text-accent-secondary" />
                              ) : (
                                <ChevronRight className="w-4 h-4 text-gray-400" />
                              )}
                              <Clapperboard className="w-4 h-4 text-accent-secondary" />
                              
                              <span className="font-medium text-sm">
                                情节 {episode.episode_number}
                                {episode.title && `: ${episode.title}`}
                              </span>
                              <span className="text-xs text-gray-500">
                                ({episode.scenes.length} 个分镜)
                              </span>
                              
                              <div className="ml-auto flex items-center gap-1" onClick={e => e.stopPropagation()}>
                                {/* AI 生成分镜按钮 */}
                                <button
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    e.preventDefault();
                                    handleGenerateScenes(episode.id);
                                  }}
                                  disabled={generatingEpisodes.has(episode.id) || generatingAllChapters}
                                  className={`
                                    flex items-center gap-1 px-2 py-0.5 rounded text-xs transition-colors
                                    ${generatingEpisodes.has(episode.id)
                                      ? 'bg-dark-600 text-gray-500 cursor-not-allowed'
                                      : 'bg-accent-secondary/10 text-accent-secondary hover:bg-accent-secondary/20'
                                    }
                                  `}
                                  title="AI 生成分镜"
                                >
                                  {generatingEpisodes.has(episode.id) ? (
                                    <>
                                      <Loader2 className="w-3 h-3 animate-spin" />
                                      <span>生成中</span>
                                    </>
                                  ) : (
                                    <>
                                      <Wand2 className="w-3 h-3" />
                                      <span>生成分镜</span>
                                    </>
                                  )}
                                </button>
                                <button
                                  onClick={() => setEditingEpisode(episode.id)}
                                  className="p-1 rounded hover:bg-dark-600 text-gray-400 hover:text-white transition-colors"
                                >
                                  <Edit3 className="w-3.5 h-3.5" />
                                </button>
                                <button
                                  onClick={() => handleDeleteEpisode(chapter.id, episode.id)}
                                  className="p-1 rounded hover:bg-dark-600 text-gray-400 hover:text-red-400 transition-colors"
                                >
                                  <Trash2 className="w-3.5 h-3.5" />
                                </button>
                              </div>
                            </div>

                            {/* 情节内容（分镜列表） */}
                            <AnimatePresence>
                              {expandedEpisodes.has(episode.id) && (
                                <motion.div
                                  initial={{ height: 0, opacity: 0 }}
                                  animate={{ height: 'auto', opacity: 1 }}
                                  exit={{ height: 0, opacity: 0 }}
                                  className="border-t border-dark-700"
                                >
                                  <div className="p-3 pl-10 space-y-2">
                                    {/* 情节详情展示 */}
                                    {(episode.description || episode.mood || episode.inner_monologue || (episode.dialogues && episode.dialogues.length > 0)) && (
                                      <div className="bg-dark-700/30 rounded-lg p-4 mb-4 text-sm space-y-4 border border-dark-600/50">
                                        {/* 情绪标签 */}
                                        {episode.mood && (
                                          <div className="flex items-center gap-2">
                                            <span className="text-xs text-gray-500 px-1.5 py-0.5 bg-dark-600 rounded border border-dark-500">
                                              {episode.mood}
                                            </span>
                                          </div>
                                        )}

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
                                    )}

                                    {/* 分镜列表 */}
                                    {episode.scenes.map((scene) => (
                                      <div 
                                        key={scene.id}
                                        className="bg-dark-700 rounded-lg overflow-hidden group"
                                      >
                                        <div 
                                          className="flex items-center gap-2 p-2 cursor-pointer hover:bg-dark-600 transition-colors"
                                          onClick={() => toggleScene(scene.id)}
                                        >
                                          <Film className="w-3.5 h-3.5 text-gray-500" />
                                          <span className="text-sm flex-1 font-medium">
                                            {scene.title || `分镜 ${scene.sort_order + 1}`}
                                          </span>
                                          {scene.duration && (
                                            <span className="text-xs text-gray-500">{scene.duration}s</span>
                                          )}
                                          {expandedScenes.has(scene.id) ? (
                                            <ChevronDown className="w-3.5 h-3.5 text-gray-400" />
                                          ) : (
                                            <ChevronRight className="w-3.5 h-3.5 text-gray-400" />
                                          )}
                                          <Link
                                            to={`/scripts/${scriptId}/scenes/${scene.id}`}
                                            onClick={(e) => e.stopPropagation()}
                                            className="p-1 rounded hover:bg-dark-500 text-gray-400 hover:text-white opacity-0 group-hover:opacity-100 transition-all"
                                            title="编辑分镜"
                                          >
                                            <Edit3 className="w-3.5 h-3.5" />
                                          </Link>
                                          <button
                                            onClick={(e) => {
                                              e.stopPropagation();
                                              handleDeleteScene(episode.id, scene.id);
                                            }}
                                            className="p-1 rounded hover:bg-dark-500 text-gray-400 hover:text-red-400 opacity-0 group-hover:opacity-100 transition-all"
                                            title="删除分镜"
                                          >
                                            <Trash2 className="w-3.5 h-3.5" />
                                          </button>
                                        </div>

                                        {/* 分镜详情 */}
                                        <AnimatePresence>
                                          {expandedScenes.has(scene.id) && (
                                            <motion.div
                                              initial={{ height: 0, opacity: 0 }}
                                              animate={{ height: 'auto', opacity: 1 }}
                                              exit={{ height: 0, opacity: 0 }}
                                              className="border-t border-dark-600 bg-dark-700/50"
                                            >
                                              <div className="p-3 text-sm space-y-3">
                                                {/* 画面描述 */}
                                                <div>
                                                  <div className="text-xs text-gray-500 mb-1">画面描述</div>
                                                  <p className="text-gray-300 leading-relaxed whitespace-pre-wrap">
                                                    {scene.content || '暂无画面描述'}
                                                  </p>
                                                </div>
                                                
                                                {/* 情绪 */}
                                                {scene.mood && (
                                                  <div>
                                                    <span className="text-xs text-gray-500 mr-2">情绪:</span>
                                                    <span className="text-gray-300">{scene.mood}</span>
                                                  </div>
                                                )}

                                                {/* 台词列表 */}
                                                {scene.dialogues && scene.dialogues.length > 0 && (
                                                  <div>
                                                    <div className="text-xs text-gray-500 mb-1">台词</div>
                                                    <div className="space-y-1">
                                                      {scene.dialogues.map((dialogue, idx) => (
                                                        <div key={idx} className="flex gap-2 text-gray-300">
                                                          <span className="text-accent-primary shrink-0 font-medium">
                                                            {dialogue.character}:
                                                          </span>
                                                          <span>{dialogue.line}</span>
                                                        </div>
                                                      ))}
                                                    </div>
                                                  </div>
                                                )}
                                              </div>
                                            </motion.div>
                                          )}
                                        </AnimatePresence>
                                      </div>
                                    ))}

                                    {/* 添加分镜 */}
                                    {showNewScene === episode.id ? (
                                      <div className="p-3 bg-dark-700 rounded-lg space-y-2">
                                        <input
                                          type="text"
                                          value={sceneForm.title}
                                          onChange={e => setSceneForm({ ...sceneForm, title: e.target.value })}
                                          placeholder="分镜标题"
                                          className="w-full px-2 py-1 bg-dark-600 rounded border border-dark-500 text-sm"
                                        />
                                        <textarea
                                          value={sceneForm.content}
                                          onChange={e => setSceneForm({ ...sceneForm, content: e.target.value })}
                                          placeholder="分镜内容描述..."
                                          rows={2}
                                          className="w-full px-2 py-1 bg-dark-600 rounded border border-dark-500 text-sm resize-none"
                                        />
                                        <div className="flex justify-end gap-2">
                                          <button
                                            onClick={() => setShowNewScene(null)}
                                            className="px-2 py-1 text-xs hover:bg-dark-600 rounded"
                                          >
                                            取消
                                          </button>
                                          <button
                                            onClick={() => handleCreateScene(episode.id)}
                                            className="px-2 py-1 text-xs bg-accent-primary hover:bg-accent-primary/80 rounded"
                                          >
                                            创建
                                          </button>
                                        </div>
                                      </div>
                                    ) : (
                                      <button
                                        onClick={() => setShowNewScene(episode.id)}
                                        className="flex items-center gap-1 text-xs text-gray-500 hover:text-accent-primary transition-colors"
                                      >
                                        <Plus className="w-3 h-3" />
                                        添加分镜
                                      </button>
                                    )}
                                  </div>
                                </motion.div>
                              )}
                            </AnimatePresence>
                          </div>
                        ))}

                        {/* 添加情节 */}
                        {showNewEpisode === chapter.id ? (
                          <div className="p-4 bg-dark-800 rounded-lg space-y-3">
                            <div className="grid grid-cols-2 gap-3">
                              <div>
                                <label className="block text-xs text-gray-400 mb-1">情节号</label>
                                <input
                                  type="number"
                                  value={episodeForm.episode_number}
                                  onChange={e => setEpisodeForm({ ...episodeForm, episode_number: parseInt(e.target.value) })}
                                  className="w-full px-2 py-1.5 bg-dark-700 rounded border border-dark-600 text-sm"
                                />
                              </div>
                              <div>
                                <label className="block text-xs text-gray-400 mb-1">情节标题</label>
                                <input
                                  type="text"
                                  value={episodeForm.title}
                                  onChange={e => setEpisodeForm({ ...episodeForm, title: e.target.value })}
                                  placeholder="相遇"
                                  className="w-full px-2 py-1.5 bg-dark-700 rounded border border-dark-600 text-sm"
                                />
                              </div>
                            </div>
                            <div>
                              <label className="block text-xs text-gray-400 mb-1">情节描述</label>
                              <textarea
                                value={episodeForm.description}
                                onChange={e => setEpisodeForm({ ...episodeForm, description: e.target.value })}
                                placeholder="描述这个情节的内容..."
                                rows={2}
                                className="w-full px-2 py-1.5 bg-dark-700 rounded border border-dark-600 text-sm resize-none"
                              />
                            </div>
                            <div className="flex justify-end gap-2">
                              <button
                                onClick={() => setShowNewEpisode(null)}
                                className="px-3 py-1.5 text-sm hover:bg-dark-700 rounded"
                              >
                                取消
                              </button>
                              <button
                                onClick={() => handleCreateEpisode(chapter.id)}
                                className="px-3 py-1.5 text-sm bg-accent-secondary hover:bg-accent-secondary/80 rounded"
                              >
                                创建情节
                              </button>
                            </div>
                          </div>
                        ) : (
                          <button
                            onClick={() => {
                              setEpisodeForm({ 
                                episode_number: chapter.episodes.length + 1, 
                                title: '', 
                                description: '', 
                                mood: '' 
                              });
                              setShowNewEpisode(chapter.id);
                            }}
                            className="flex items-center gap-1 text-sm text-gray-500 hover:text-accent-secondary transition-colors"
                          >
                            <Plus className="w-4 h-4" />
                            添加情节
                          </button>
                        )}
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </motion.div>
            ))}
          </AnimatePresence>
        )}
      </div>
      {/* 音频生成进度弹窗 */}
      <AnimatePresence>
        {isGeneratingAudio && audioProgress && (
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.9 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm"
          >
            <div className="bg-dark-800 rounded-xl p-6 w-96 border border-dark-600 shadow-xl">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold flex items-center gap-2">
                  <Volume2 className="w-5 h-5 text-accent-primary" />
                  正在生成配音
                </h3>
                <Loader2 className="w-5 h-5 animate-spin text-gray-400" />
              </div>
              
              <div className="space-y-4">
                <div className="flex justify-between items-center text-sm">
                  <span className="text-gray-300">{audioProgress.message}</span>
                  <span className="text-accent-primary">{audioProgress.percentage}%</span>
                </div>
                
                {audioProgress.generated_count !== undefined && audioProgress.total_count !== undefined && audioProgress.total_count > 0 && (
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-gray-400">进度:</span>
                    <span className="text-gray-300">
                      已生成 <span className="text-accent-primary font-medium">{audioProgress.generated_count}</span> / 
                      总计 <span className="text-gray-400">{audioProgress.total_count}</span>
                    </span>
                  </div>
                )}
                
                <div className="h-2 bg-dark-600 rounded-full overflow-hidden">
                  <motion.div
                    className="h-full bg-accent-primary"
                    initial={{ width: 0 }}
                    animate={{ width: `${audioProgress.percentage}%` }}
                    transition={{ duration: 0.5 }}
                  />
                </div>
                
                <div className="text-xs text-gray-500">
                  请勿关闭页面，生成过程可能需要几分钟...
                </div>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
