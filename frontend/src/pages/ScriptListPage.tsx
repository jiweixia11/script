import { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Plus, FileText, Calendar, Layers, Trash2, Eye, Users } from 'lucide-react';
import toast from 'react-hot-toast';
import { scriptApi } from '../services/api';
import type { ScriptListItem } from '../types';

export default function ScriptListPage() {
  const [scripts, setScripts] = useState<ScriptListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [deleteId, setDeleteId] = useState<number | null>(null);
  const didOnceRef = useRef(false);
  const isDev = (import.meta as any).env?.DEV;
  const toastShownRef = useRef(false);

  useEffect(() => {
    if (isDev && didOnceRef.current) return;
    didOnceRef.current = true;
    loadScripts();
  }, []);

  const loadScripts = async () => {
    try {
      let success = false;
      for (let i = 0; i < 3; i++) {
        try {
          const data = await scriptApi.list();
          setScripts(data);
          success = true;
          break;
        } catch (error: any) {
          const code = error?.code || '';
          const name = error?.name || '';
          const aborted = code.includes('ERR_ABORTED') || code.includes('ERR_CANCELED') || name === 'AbortError';
          if (aborted) {
            await new Promise((r) => setTimeout(r, 300 * (i + 1)));
            continue;
          }
          if (!toastShownRef.current) {
            console.error('加载失败:', error);
            toast.error('加载剧本列表失败');
            toastShownRef.current = true;
          }
          break;
        }
      }
      if (!success && !toastShownRef.current) {
        toast.error('加载超时，请稍后重试');
        toastShownRef.current = true;
      }
    } finally {
      setLoading(false);
    }
  };

  const handleDeleteClick = (id: number, e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDeleteId(id);
  };

  const handleConfirmDelete = async () => {
    if (!deleteId) return;

    try {
      await scriptApi.delete(deleteId);
      toast.success('删除成功');
      setScripts(scripts.filter(s => s.id !== deleteId));
    } catch (error) {
      toast.error('删除失败');
    } finally {
      setDeleteId(null);
    }
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('zh-CN', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  };

  return (
    <div>
      {/* 页面标题 */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-display font-bold text-white mb-2">剧本管理</h1>
          <p className="text-gray-400">管理和浏览你的所有剧本</p>
        </div>
        <Link
          to="/"
          className="flex items-center gap-2 px-5 py-2.5 bg-accent-primary hover:bg-accent-primary/90 text-white rounded-xl font-medium transition-colors btn-glow"
        >
          <Plus className="w-5 h-5" />
          创建新剧本
        </Link>
      </div>

      {/* 剧本列表 */}
      {loading ? (
        <div className="flex items-center justify-center h-64">
          <div className="w-8 h-8 border-2 border-accent-primary border-t-transparent rounded-full animate-spin" />
        </div>
      ) : scripts.length === 0 ? (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass rounded-2xl p-12 text-center"
        >
          <FileText className="w-16 h-16 text-gray-600 mx-auto mb-4" />
          <h3 className="text-xl font-semibold text-white mb-2">还没有剧本</h3>
          <p className="text-gray-400 mb-6">开始创建你的第一个剧本吧</p>
          <Link
            to="/"
            className="inline-flex items-center gap-2 px-6 py-3 bg-accent-primary text-white rounded-xl font-medium btn-glow"
          >
            <Plus className="w-5 h-5" />
            创建新剧本
          </Link>
        </motion.div>
      ) : (
        <div className="grid gap-4">
          {scripts.map((script, index) => (
            <motion.div
              key={script.id}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.05 }}
            >
              <Link
                to={`/scripts/${script.id}`}
                className="block glass rounded-xl p-6 card-hover group"
              >
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center gap-3 mb-2">
                      <h3 className="text-xl font-semibold text-white group-hover:text-accent-primary transition-colors">
                        {script.title}
                      </h3>
                      {script.genre && (
                        <span className="tag">{script.genre}</span>
                      )}
                    </div>
                    
                    {script.description && (
                      <p className="text-gray-400 mb-4 line-clamp-2">
                        {script.description}
                      </p>
                    )}
                    
                    <div className="flex items-center gap-6 text-sm text-gray-500">
                      <div className="flex items-center gap-1.5">
                        <Layers className="w-4 h-4" />
                        <span>{script.total_chapters} 章</span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <FileText className="w-4 h-4" />
                        <span>{script.scene_count} 个分镜</span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <Users className="w-4 h-4" />
                        <span>{script.character_count || 0} 个角色</span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <Calendar className="w-4 h-4" />
                        <span>{formatDate(script.updated_at)}</span>
                      </div>
                    </div>
                  </div>
                  
                  <div className="flex items-center gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
                    <button
                      className="p-2 rounded-lg hover:bg-dark-700 text-gray-400 hover:text-white transition-colors"
                      title="查看"
                    >
                      <Eye className="w-5 h-5" />
                    </button>
                    <button
                      onClick={(e) => handleDeleteClick(script.id, e)}
                      className="p-2 rounded-lg hover:bg-red-500/10 text-gray-400 hover:text-red-500 transition-colors"
                      title="删除"
                    >
                      <Trash2 className="w-5 h-5" />
                    </button>
                  </div>
                </div>
              </Link>
            </motion.div>
          ))}
        </div>
      )}

      {/* 删除确认对话框 */}
      {deleteId && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            className="w-full max-w-md bg-dark-800 rounded-2xl p-6 border border-dark-600 shadow-xl"
          >
            <h3 className="text-xl font-semibold text-white mb-2">确认删除</h3>
            <p className="text-gray-400 mb-6">
              确定要删除这个剧本吗？此操作无法撤销。
            </p>
            <div className="flex items-center justify-end gap-3">
              <button
                onClick={() => setDeleteId(null)}
                className="px-4 py-2 text-gray-400 hover:text-white hover:bg-dark-700 rounded-lg transition-colors"
              >
                取消
              </button>
              <button
                onClick={handleConfirmDelete}
                className="px-4 py-2 bg-red-500 hover:bg-red-600 text-white rounded-lg transition-colors"
              >
                删除
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </div>
  );
}
