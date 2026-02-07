import { createContext, useContext, useState, useCallback, useEffect, ReactNode } from 'react';
import toast from 'react-hot-toast';
import { scriptApi } from '../services/api';
import type { GenerateScriptRequest, GenerateOutlineRequest } from '../types';

// 任务类型
type TaskType = 'generate' | 'outline' | 'episodes' | 'scenes' | 'scene_prompts' | 'batch' | 'automate';

interface GenerationState {
  isGenerating: boolean;
  taskType: TaskType | null;
  progress: string;
  percentage: number;
  scriptId: number | null;
  scriptTitle: string;
  lockedScriptId: number | null;
  currentScene: number;
  totalScenes: number;
}

interface TaskItem {
  id: string;
  taskType: TaskType;
  message: string;
  title: string;
  percentage: number;
  current: number;
  total: number;
  createdAt: number;
}

interface GenerationContextType {
  state: GenerationState;
  startGeneration: (request: GenerateScriptRequest) => Promise<any>;
  startOutlineGeneration: (request: GenerateOutlineRequest) => Promise<any>;
  startAutomation: (scriptId: number, scriptTitle?: string) => Promise<void>;
  startTask: (taskType: TaskType, message: string, title?: string) => void;
  updateTask: (message: string, percentage?: number, current?: number, total?: number) => void;
  finishTask: (successMessage?: string) => void;
  cancelGeneration: () => void;
  clearGeneratedScript: () => void;
  isScriptLocked: (scriptId: number) => boolean;
  generatingChapters: Set<number>;
  generatingEpisodes: Set<number>;
  addGeneratingChapter: (id: number) => void;
  removeGeneratingChapter: (id: number) => void;
  addGeneratingEpisode: (id: number) => void;
  removeGeneratingEpisode: (id: number) => void;
  tasks: TaskItem[];
  addTask: (id: string, taskType: TaskType, message: string, title?: string) => void;
  updateTaskById: (id: string, message: string, percentage?: number, current?: number, total?: number) => void;
  finishTaskById: (id: string, successMessage?: string) => void;
  dismissTask: (id: string) => void;
}

const GenerationContext = createContext<GenerationContextType | undefined>(undefined);

const API_BASE_URL = import.meta.env.VITE_API_URL || '';

export function GenerationProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<GenerationState>({
    isGenerating: false,
    taskType: null,
    progress: '',
    percentage: 0,
    scriptId: null,
    scriptTitle: '',
    lockedScriptId: null,
    currentScene: 0,
    totalScenes: 0,
  });
  const [tasks, setTasks] = useState<TaskItem[]>(() => {
    try {
      const raw = localStorage.getItem('gen_tasks');
      if (raw) {
        const arr = JSON.parse(raw) as TaskItem[];
        const now = Date.now();
        return Array.isArray(arr) ? arr.filter(t => now - (t.createdAt || now) < 5 * 60 * 1000) : [];
      }
    } catch {}
    return [];
  });
  const [showAllTasks, setShowAllTasks] = useState(false);
  const [generatingChapters, setGeneratingChapters] = useState<Set<number>>(() => {
    try {
      const raw = localStorage.getItem('gen_chapters');
      if (raw) {
        const arr = JSON.parse(raw) as number[];
        return new Set(arr);
      }
    } catch {}
    return new Set();
  });
  const [generatingEpisodes, setGeneratingEpisodes] = useState<Set<number>>(() => {
    try {
      const raw = localStorage.getItem('gen_episodes');
      if (raw) {
        const arr = JSON.parse(raw) as number[];
        return new Set(arr);
      }
    } catch {}
    return new Set();
  });
  useEffect(() => {
    try {
      localStorage.setItem('gen_tasks', JSON.stringify(tasks));
    } catch {}
  }, [tasks]);
  useEffect(() => {
    const interval = setInterval(() => {
      const now = Date.now();
      setTasks(prev => prev.filter(t => now - (t.createdAt || now) < 5 * 60 * 1000));
    }, 30 * 1000);
    return () => clearInterval(interval);
  }, []);
  useEffect(() => {
    try {
      localStorage.setItem('gen_chapters', JSON.stringify(Array.from(generatingChapters)));
    } catch {}
  }, [generatingChapters]);
  useEffect(() => {
    try {
      localStorage.setItem('gen_episodes', JSON.stringify(Array.from(generatingEpisodes)));
    } catch {}
  }, [generatingEpisodes]);
  const addGeneratingChapter = useCallback((id: number) => {
    setGeneratingChapters(prev => new Set([...prev, id]));
  }, []);
  const removeGeneratingChapter = useCallback((id: number) => {
    setGeneratingChapters(prev => {
      const next = new Set(prev);
      next.delete(id);
      return next;
    });
  }, []);
  const addGeneratingEpisode = useCallback((id: number) => {
    setGeneratingEpisodes(prev => new Set([...prev, id]));
  }, []);
  const removeGeneratingEpisode = useCallback((id: number) => {
    setGeneratingEpisodes(prev => {
      const next = new Set(prev);
      next.delete(id);
      return next;
    });
  }, []);
  const addTask = useCallback((id: string, taskType: TaskType, message: string, title?: string) => {
    setTasks(prev => [
      ...prev.filter(t => t.id !== id),
      {
        id,
        taskType,
        message,
        title: title || '',
        percentage: 0,
        current: 0,
        total: 0,
        createdAt: Date.now(),
      },
    ]);
  }, []);
  const updateTaskById = useCallback((id: string, message: string, percentage?: number, current?: number, total?: number) => {
    setTasks(prev =>
      prev.map(t =>
        t.id === id
          ? {
              ...t,
              message,
              percentage: percentage ?? t.percentage,
              current: current ?? t.current,
              total: total ?? t.total,
            }
          : t
      )
    );
  }, []);
  const finishTaskById = useCallback((id: string, successMessage?: string) => {
    setTasks(prev => prev.filter(t => t.id !== id));
    if (successMessage) {
      toast.success(successMessage);
    }
  }, []);
  const dismissTask = useCallback((id: string) => {
    setTasks(prev => prev.filter(t => t.id !== id));
  }, []);

  const startGeneration = useCallback(async (request: GenerateScriptRequest) => {
    setState({
      isGenerating: true,
      taskType: 'generate',
      progress: '正在生成剧本...',
      percentage: 0,
      scriptId: null,
      scriptTitle: request.title || '新剧本',
      lockedScriptId: null,
      currentScene: 0,
      totalScenes: 0,
    });

    try {
      const script = await scriptApi.generate(request);
      setState({
        isGenerating: false,
        taskType: null,
        progress: '',
        percentage: 100,
        scriptId: script.id,
        scriptTitle: '',
        lockedScriptId: null,
        currentScene: 0,
        totalScenes: 0,
      });
      toast.success('剧本生成成功！');
      return script;
    } catch (error) {
      console.error('生成失败:', error);
      setState({
        isGenerating: false,
        taskType: null,
        progress: '',
        percentage: 0,
        scriptId: null,
        scriptTitle: '',
        lockedScriptId: null,
        currentScene: 0,
        totalScenes: 0,
      });
      toast.error('生成失败，请重试');
      throw error;
    }
  }, []);

  const startOutlineGeneration = useCallback(async (request: GenerateOutlineRequest) => {
    setState({
      isGenerating: true,
      taskType: 'generate',
      progress: '正在生成剧本大纲...',
      percentage: 0,
      scriptId: null,
      scriptTitle: request.title || '新剧本',
      lockedScriptId: null,
      currentScene: 0,
      totalScenes: 0,
    });

    try {
      const script = await scriptApi.generateOutline(request);
      setState({
        isGenerating: false,
        taskType: null,
        progress: '',
        percentage: 100,
        scriptId: script.id,
        scriptTitle: '',
        lockedScriptId: null,
        currentScene: 0,
        totalScenes: 0,
      });
      toast.success('大纲生成成功！请继续生成章节内容');
      return script;
    } catch (error) {
      console.error('生成大纲失败:', error);
      setState({
        isGenerating: false,
        taskType: null,
        progress: '',
        percentage: 0,
        scriptId: null,
        scriptTitle: '',
        lockedScriptId: null,
        currentScene: 0,
        totalScenes: 0,
      });
      toast.error('生成大纲失败，请重试');
      throw error;
    }
  }, []);

  const startAutomation = useCallback(async (scriptId: number, scriptTitle?: string) => {
    setState({
      isGenerating: true,
      taskType: 'automate',
      progress: '正在初始化自动化流程...',
      percentage: 0,
      scriptId: null,
      scriptTitle: scriptTitle || '',
      lockedScriptId: scriptId,
      currentScene: 0,
      totalScenes: 0,
    });

    try {
      // 使用 SSE 获取实时进度
      const eventSource = new EventSource(`${API_BASE_URL}/api/scripts/${scriptId}/automate`);
      
      await new Promise<void>((resolve, reject) => {
        eventSource.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            
            setState(prev => ({
              ...prev,
              progress: data.message,
              percentage: data.percentage,
              scriptTitle: data.script_title || prev.scriptTitle,
              currentScene: data.current_scene || 0,
              totalScenes: data.total_scenes || 0,
            }));
            
            if (data.is_complete) {
              eventSource.close();
              setState({
                isGenerating: false,
                taskType: null,
                progress: '',
                percentage: 100,
                scriptId: scriptId,
                scriptTitle: '',
                lockedScriptId: null,
                currentScene: 0,
                totalScenes: 0,
              });
              toast.success(data.message || '自动化处理完成！');
              resolve();
            }
          } catch (e) {
            console.error('解析 SSE 数据失败:', e);
          }
        };
        
        eventSource.onerror = (error) => {
          console.error('SSE 连接错误:', error);
          eventSource.close();
          reject(new Error('SSE 连接失败'));
        };
      });
    } catch (error) {
      console.error('自动化失败:', error);
      setState({
        isGenerating: false,
        taskType: null,
        progress: '',
        percentage: 0,
        scriptId: null,
        scriptTitle: '',
        lockedScriptId: null,
        currentScene: 0,
        totalScenes: 0,
      });
      toast.error('自动化处理失败，请重试');
      throw error;
    }
  }, []);

  // 通用任务开始方法
  const startTask = useCallback((taskType: TaskType, message: string, title?: string) => {
    setState({
      isGenerating: true,
      taskType: taskType as any,
      progress: message,
      percentage: 0,
      scriptId: null,
      scriptTitle: title || '',
      lockedScriptId: null,
      currentScene: 0,
      totalScenes: 0,
    });
  }, []);

  // 更新任务进度
  const updateTask = useCallback((message: string, percentage?: number, current?: number, total?: number) => {
    setState(prev => ({
      ...prev,
      progress: message,
      percentage: percentage ?? prev.percentage,
      currentScene: current ?? prev.currentScene,
      totalScenes: total ?? prev.totalScenes,
    }));
  }, []);

  // 结束任务
  const finishTask = useCallback((successMessage?: string) => {
    setState({
      isGenerating: false,
      taskType: null,
      progress: '',
      percentage: 100,
      scriptId: null,
      scriptTitle: '',
      lockedScriptId: null,
      currentScene: 0,
      totalScenes: 0,
    });
    if (successMessage) {
      toast.success(successMessage);
    }
  }, []);

  const cancelGeneration = useCallback(() => {
    setState({
      isGenerating: false,
      taskType: null,
      progress: '',
      percentage: 0,
      scriptId: null,
      scriptTitle: '',
      lockedScriptId: null,
      currentScene: 0,
      totalScenes: 0,
    });
  }, []);

  const clearGeneratedScript = useCallback(() => {
    setState(prev => ({
      ...prev,
      scriptId: null
    }));
  }, []);

  const isScriptLocked = useCallback((scriptId: number) => {
    return state.lockedScriptId === scriptId;
  }, [state.lockedScriptId]);

  return (
    <GenerationContext.Provider value={{ state, startGeneration, startOutlineGeneration, startAutomation, startTask, updateTask, finishTask, cancelGeneration, clearGeneratedScript, isScriptLocked, generatingChapters, generatingEpisodes, addGeneratingChapter, removeGeneratingChapter, addGeneratingEpisode, removeGeneratingEpisode, tasks, addTask, updateTaskById, finishTaskById, dismissTask }}>
      {children}
      
      {tasks.length > 0 && (
        <div className="fixed bottom-6 right-6 z-50">
          {tasks.length > 2 && !showAllTasks ? (
            <div className="flex flex-col gap-3">
              {tasks.slice(0, 2).map(t => (
                <div key={t.id} className="bg-dark-800 border border-dark-600 rounded-xl p-4 shadow-xl min-w-[320px]">
                  <div className="flex items-center gap-3 mb-2">
                    <div className="w-8 h-8 border-2 border-accent-primary border-t-transparent rounded-full animate-spin" />
                    <div className="flex-1">
                      <p className="text-white font-medium text-sm">
                        {t.taskType === 'automate' ? '自动化扩写与生成' :
                         t.taskType === 'episodes' ? '正在生成情节' :
                         t.taskType === 'scenes' ? '正在生成分镜' :
                         t.taskType === 'scene_prompts' ? '分镜描述生成中' :
                         t.taskType === 'batch' ? '批量生成中' :
                         t.taskType === 'outline' ? '正在生成大纲' :
                         '正在生成'}
                      </p>
                      {t.title && <p className="text-accent-primary text-xs font-medium">{t.title}</p>}
                      <p className="text-gray-400 text-xs mt-0.5">{t.message}</p>
                    </div>
                    <button onClick={() => dismissTask(t.id)} className="text-gray-500 hover:text-white text-xs px-2 py-1 rounded">
                      关闭
                    </button>
                  </div>
                  {(t.total > 0) && (
                    <>
                      <div className="w-full bg-dark-700 rounded-full h-2 mb-2">
                        <div
                          className="bg-gradient-to-r from-accent-primary to-accent-secondary h-2 rounded-full transition-all duration-300"
                          style={{ width: `${t.percentage}%` }}
                        />
                      </div>
                      <div className="flex justify-between text-xs text-gray-500">
                        <span>进度: {t.current}/{t.total}</span>
                        <span>{t.percentage}%</span>
                      </div>
                    </>
                  )}
                </div>
              ))}
              <button
                onClick={() => setShowAllTasks(true)}
                className="px-3 py-2 bg-dark-800 border border-dark-600 rounded-xl text-sm text-gray-300 hover:bg-dark-700 transition-colors"
              >
                展开剩余 {tasks.length - 2} 项
              </button>
            </div>
          ) : (
            <div className="flex flex-col gap-3">
              {tasks.map(t => (
                <div key={t.id} className="bg-dark-800 border border-dark-600 rounded-xl p-4 shadow-xl min-w-[320px]">
                  <div className="flex items-center gap-3 mb-2">
                    <div className="w-8 h-8 border-2 border-accent-primary border-t-transparent rounded-full animate-spin" />
                    <div className="flex-1">
                      <p className="text-white font-medium text-sm">
                        {t.taskType === 'automate' ? '自动化扩写与生成' :
                         t.taskType === 'episodes' ? '正在生成情节' :
                         t.taskType === 'scenes' ? '正在生成分镜' :
                         t.taskType === 'scene_prompts' ? '分镜描述生成中' :
                         t.taskType === 'batch' ? '批量生成中' :
                         t.taskType === 'outline' ? '正在生成大纲' :
                         '正在生成'}
                      </p>
                      {t.title && <p className="text-accent-primary text-xs font-medium">{t.title}</p>}
                      <p className="text-gray-400 text-xs mt-0.5">{t.message}</p>
                    </div>
                    <button onClick={() => dismissTask(t.id)} className="text-gray-500 hover:text-white text-xs px-2 py-1 rounded">
                      关闭
                    </button>
                  </div>
                  {(t.total > 0) && (
                    <>
                      <div className="w-full bg-dark-700 rounded-full h-2 mb-2">
                        <div
                          className="bg-gradient-to-r from-accent-primary to-accent-secondary h-2 rounded-full transition-all duration-300"
                          style={{ width: `${t.percentage}%` }}
                        />
                      </div>
                      <div className="flex justify-between text-xs text-gray-500">
                        <span>进度: {t.current}/{t.total}</span>
                        <span>{t.percentage}%</span>
                      </div>
                    </>
                  )}
                </div>
              ))}
              {tasks.length > 2 && (
                <button
                  onClick={() => setShowAllTasks(false)}
                  className="px-3 py-2 bg-dark-800 border border-dark-600 rounded-xl text-sm text-gray-300 hover:bg-dark-700 transition-colors"
                >
                  收起
                </button>
              )}
            </div>
          )}
        </div>
      )}
      
      {/* 兼容单任务全局指示器 */}
      {state.isGenerating && (
        <div className="fixed bottom-6 right-6 z-50">
          <div className="bg-dark-800 border border-dark-600 rounded-xl p-4 shadow-xl min-w-[320px]">
            <div className="flex items-center gap-3 mb-3">
              <div className="w-8 h-8 border-2 border-accent-primary border-t-transparent rounded-full animate-spin" />
              <div className="flex-1">
                <p className="text-white font-medium text-sm">
                  {state.taskType === 'automate' ? '自动化扩写与生成' : 
                   state.taskType === 'episodes' ? '正在生成情节' :
                   state.taskType === 'scenes' ? '正在生成分镜' :
                   state.taskType === 'batch' ? '批量生成中' :
                   state.taskType === 'outline' || state.progress.includes('大纲') ? '正在生成大纲' : 
                   '正在生成剧本'}
                </p>
                {state.scriptTitle && (
                  <p className="text-accent-primary text-xs font-medium">{state.scriptTitle}</p>
                )}
                <p className="text-gray-400 text-xs mt-0.5">{state.progress}</p>
              </div>
            </div>
            {(state.taskType === 'automate' || state.taskType === 'batch') && state.totalScenes > 0 && (
              <>
                <div className="w-full bg-dark-700 rounded-full h-2 mb-2">
                  <div 
                    className="bg-gradient-to-r from-accent-primary to-accent-secondary h-2 rounded-full transition-all duration-300"
                    style={{ width: `${state.percentage}%` }}
                  />
                </div>
                <div className="flex justify-between text-xs text-gray-500">
                  <span>进度: {state.currentScene}/{state.totalScenes}</span>
                  <span>{state.percentage}%</span>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </GenerationContext.Provider>
  );
}

export function useGeneration() {
  const context = useContext(GenerationContext);
  if (context === undefined) {
    throw new Error('useGeneration must be used within a GenerationProvider');
  }
  return context;
}
