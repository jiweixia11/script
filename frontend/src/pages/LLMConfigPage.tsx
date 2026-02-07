import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  Cpu, Check, AlertCircle, Loader2, RefreshCw, 
  Zap, Cloud, Settings, Save, Eye, EyeOff, X, Volume2, Image as ImageIcon, Video as VideoIcon
} from 'lucide-react';
import toast from 'react-hot-toast';
import { llmApi, type LLMProvider, type LLMCurrentInfo, type MiniMaxConfigResponse, type ImageModelConfigResponse, type VideoModelConfigResponse } from '../services/api';

const providerIcons: Record<string, string> = {
  openai: '🤖',
  volcengine: '🌋',
  qwen: '🔮',
  zhipu: '💎',
  openrouter: '🔀',
};

const providerColors: Record<string, string> = {
  openai: 'from-green-500 to-emerald-600',
  volcengine: 'from-orange-500 to-red-500',
  qwen: 'from-purple-500 to-indigo-600',
  zhipu: 'from-blue-500 to-cyan-500',
  openrouter: 'from-violet-500 to-fuchsia-600',
};

const defaultConfigs: Record<string, { base_url: string; model: string }> = {
  openai: {
    base_url: 'https://api.openai.com/v1',
    model: 'gpt-4o',
  },
  volcengine: {
    base_url: 'https://ark.cn-beijing.volces.com/api/v3',
    model: 'ep-xxxxxxxx-xxxxx',
  },
  qwen: {
    base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    model: 'qwen-max',
  },
  zhipu: {
    base_url: 'https://open.bigmodel.cn/api/paas/v4',
    model: 'glm-4-plus',
  },
  openrouter: {
    base_url: 'https://openrouter.ai/api/v1',
    model: 'anthropic/claude-3.5-sonnet',
  },
};

export default function LLMConfigPage() {
  const [providers, setProviders] = useState<LLMProvider[]>([]);
  const [current, setCurrent] = useState<LLMCurrentInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<{
    success: boolean;
    message: string;
    response?: string;
  } | null>(null);
  
  // 配置表单状态
  const [editingProvider, setEditingProvider] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [showApiKey, setShowApiKey] = useState(false);
  const [configForm, setConfigForm] = useState({
    api_key: '',
    base_url: '',
    model: '',
  });

  // MiniMax 配置状态
  const [minimaxConfig, setMinimaxConfig] = useState<MiniMaxConfigResponse | null>(null);
  const [editingMinimax, setEditingMinimax] = useState(false);
  const [savingMinimax, setSavingMinimax] = useState(false);
  const [showMinimaxApiKey, setShowMinimaxApiKey] = useState(false);
  const [minimaxForm, setMinimaxForm] = useState({
    api_key: '',
    group_id: '',
  });

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const [providersList, currentInfo, minimaxConfigData] = await Promise.all([
        llmApi.listProviders(),
        llmApi.getCurrent(),
        llmApi.getMiniMaxConfig().catch(() => null),
      ]);
      setProviders(providersList);
      setCurrent(currentInfo);
      setMinimaxConfig(minimaxConfigData);
    } catch (error) {
      console.error('加载失败:', error);
      toast.error('加载 LLM 配置失败');
    } finally {
      setLoading(false);
    }
  };

  const handleStartEdit = async (providerId: string) => {
    try {
      const config = await llmApi.getConfig(providerId);
      setConfigForm({
        api_key: '',  // 不显示实际的 API Key
        base_url: config.base_url || defaultConfigs[providerId]?.base_url || '',
        model: config.model || defaultConfigs[providerId]?.model || '',
      });
      setEditingProvider(providerId);
      setShowApiKey(false);
    } catch (error) {
      toast.error('获取配置失败');
    }
  };

  const handleCancelEdit = () => {
    setEditingProvider(null);
    setConfigForm({ api_key: '', base_url: '', model: '' });
    setShowApiKey(false);
  };

  const handleSaveConfig = async () => {
    if (!editingProvider) return;
    
    if (!configForm.api_key.trim()) {
      toast.error('请输入 API Key');
      return;
    }
    
    setSaving(true);
    try {
      const result = await llmApi.saveConfig({
        provider: editingProvider,
        api_key: configForm.api_key.trim(),
        base_url: configForm.base_url.trim() || undefined,
        model: configForm.model.trim() || undefined,
      });
      
      toast.success(result.message);
      setCurrent(result.current);
      setEditingProvider(null);
      setConfigForm({ api_key: '', base_url: '', model: '' });
      loadData();
    } catch (error: any) {
      toast.error(error.response?.data?.detail || '保存失败');
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const result = await llmApi.testConnection();
      setTestResult(result);
      if (result.success) {
        toast.success('连接测试成功');
      } else {
        toast.error(result.message);
      }
    } catch (error: any) {
      setTestResult({
        success: false,
        message: error.response?.data?.detail || '测试失败',
      });
      toast.error('连接测试失败');
    } finally {
      setTesting(false);
    }
  };

  const handleSwitch = async (providerId: string) => {
    try {
      const result = await llmApi.switchProvider(providerId);
      setCurrent(result.current);
      toast.success(result.message);
      loadData();
    } catch (error: any) {
      toast.error(error.response?.data?.detail || '切换失败');
    }
  };

  const handleStartEditMinimax = async () => {
    try {
      const config = await llmApi.getMiniMaxConfig();
      setMinimaxForm({
        api_key: '',  // 不显示实际的 API Key
        group_id: config.group_id || '',
      });
      setEditingMinimax(true);
      setShowMinimaxApiKey(false);
    } catch (error) {
      toast.error('获取 MiniMax 配置失败');
    }
  };

  const handleCancelEditMinimax = () => {
    setEditingMinimax(false);
    setMinimaxForm({ api_key: '', group_id: '' });
    setShowMinimaxApiKey(false);
  };

  const handleSaveMinimaxConfig = async () => {
    if (!minimaxForm.api_key.trim()) {
      toast.error('请输入 API Key');
      return;
    }
    
    setSavingMinimax(true);
    try {
      const result = await llmApi.saveMiniMaxConfig({
        api_key: minimaxForm.api_key.trim(),
        group_id: minimaxForm.group_id.trim() || '',
      });
      
      toast.success(result.message);
      setEditingMinimax(false);
      setMinimaxForm({ api_key: '', group_id: '' });
      loadData();
    } catch (error: any) {
      toast.error(error.response?.data?.detail || '保存失败');
    } finally {
      setSavingMinimax(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="w-8 h-8 border-2 border-accent-primary border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto">
      {/* 页面标题 */}
      <div className="mb-8">
        <h1 className="text-3xl font-display font-bold text-white mb-2">LLM 配置</h1>
        <p className="text-gray-400">配置和管理大语言模型提供商</p>
      </div>

      {/* 当前状态卡片 */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="glass rounded-xl p-6 mb-6"
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <div className={`w-14 h-14 rounded-xl bg-gradient-to-br ${current ? providerColors[current.provider] || 'from-gray-500 to-gray-600' : 'from-gray-500 to-gray-600'} flex items-center justify-center text-2xl`}>
              {current ? providerIcons[current.provider] || <Cpu className="w-7 h-7 text-white" /> : <Cpu className="w-7 h-7 text-white" />}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-xl font-semibold text-white">
                  {providers.find(p => p.is_current)?.name || '未配置'}
                </h2>
                {current?.available ? (
                  <span className="flex items-center gap-1 px-2 py-0.5 text-xs rounded-full bg-green-500/10 text-green-500 border border-green-500/20">
                    <Check className="w-3 h-3" />
                    已连接
                  </span>
                ) : (
                  <span className="flex items-center gap-1 px-2 py-0.5 text-xs rounded-full bg-yellow-500/10 text-yellow-500 border border-yellow-500/20">
                    <AlertCircle className="w-3 h-3" />
                    未配置
                  </span>
                )}
              </div>
              <p className="text-sm text-gray-400 mt-1">
                模型: <code className="text-accent-primary">{current?.model || '无'}</code>
              </p>
            </div>
          </div>
          
          <button
            onClick={handleTest}
            disabled={testing || !current?.available}
            className="flex items-center gap-2 px-4 py-2 bg-dark-700 hover:bg-dark-600 text-white rounded-xl transition-colors disabled:opacity-50"
          >
            {testing ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Zap className="w-4 h-4" />
            )}
            测试连接
          </button>
        </div>

        {/* 测试结果 */}
        {testResult && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            className={`mt-4 p-4 rounded-lg ${testResult.success ? 'bg-green-500/10 border border-green-500/20' : 'bg-red-500/10 border border-red-500/20'}`}
          >
            <div className="flex items-center gap-2 mb-2">
              {testResult.success ? (
                <Check className="w-5 h-5 text-green-500" />
              ) : (
                <AlertCircle className="w-5 h-5 text-red-500" />
              )}
              <span className={testResult.success ? 'text-green-500' : 'text-red-500'}>
                {testResult.message}
              </span>
            </div>
            {testResult.response && (
              <p className="text-sm text-gray-400 mt-2">
                模型回复: <span className="text-white">{testResult.response}</span>
              </p>
            )}
          </motion.div>
        )}
      </motion.div>

      {/* 提供商列表 */}
      <h3 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
        <Cloud className="w-5 h-5 text-accent-secondary" />
        可用的提供商
      </h3>
      
      <div className="grid gap-4">
        {providers.map((provider, index) => (
          <motion.div
            key={provider.id}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.05 }}
            className={`glass rounded-xl overflow-hidden ${provider.is_current ? 'ring-2 ring-accent-primary' : ''}`}
          >
            <div className="p-5">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-4">
                  <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${providerColors[provider.id] || 'from-gray-500 to-gray-600'} flex items-center justify-center text-xl`}>
                    {providerIcons[provider.id] || <Cpu className="w-6 h-6 text-white" />}
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <h4 className="font-semibold text-white">{provider.name}</h4>
                      {provider.is_current && (
                        <span className="px-2 py-0.5 text-xs rounded-full bg-accent-primary/10 text-accent-primary border border-accent-primary/20">
                          当前使用
                        </span>
                      )}
                      {provider.configured ? (
                        <span className="px-2 py-0.5 text-xs rounded-full bg-green-500/10 text-green-500 border border-green-500/20">
                          已配置
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 text-xs rounded-full bg-gray-500/10 text-gray-500 border border-gray-500/20">
                          未配置
                        </span>
                      )}
                    </div>
                    <p className="text-sm text-gray-400 mt-1">{provider.description}</p>
                  </div>
                </div>
                
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleStartEdit(provider.id)}
                    className="flex items-center gap-2 px-3 py-2 bg-dark-700 hover:bg-dark-600 text-white rounded-lg transition-colors"
                  >
                    <Settings className="w-4 h-4" />
                    配置
                  </button>
                  {provider.configured && !provider.is_current && (
                    <button
                      onClick={() => handleSwitch(provider.id)}
                      className="flex items-center gap-2 px-3 py-2 bg-accent-primary hover:bg-accent-primary/90 text-white rounded-lg transition-colors"
                    >
                      <RefreshCw className="w-4 h-4" />
                      切换
                    </button>
                  )}
                </div>
              </div>
            </div>

            {/* 配置表单 */}
            <AnimatePresence>
              {editingProvider === provider.id && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: 'auto', opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  className="border-t border-dark-600 bg-dark-800/50"
                >
                  <div className="p-5 space-y-4">
                    <div className="flex items-center justify-between mb-2">
                      <h5 className="font-medium text-white">配置 {provider.name}</h5>
                      <button
                        onClick={handleCancelEdit}
                        className="p-1 hover:bg-dark-700 rounded text-gray-400 hover:text-white"
                      >
                        <X className="w-5 h-5" />
                      </button>
                    </div>
                    
                    {/* API Key */}
                    <div>
                      <label className="block text-sm text-gray-400 mb-1">
                        API Key <span className="text-red-500">*</span>
                      </label>
                      <div className="relative">
                        <input
                          type={showApiKey ? 'text' : 'password'}
                          value={configForm.api_key}
                          onChange={(e) => setConfigForm({ ...configForm, api_key: e.target.value })}
                          className="w-full px-4 py-2 pr-10 bg-dark-900 border border-dark-600 rounded-lg text-white font-mono text-sm"
                          placeholder="输入 API Key"
                        />
                        <button
                          type="button"
                          onClick={() => setShowApiKey(!showApiKey)}
                          className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-white"
                        >
                          {showApiKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                        </button>
                      </div>
                    </div>

                    {/* Base URL */}
                    <div>
                      <label className="block text-sm text-gray-400 mb-1">
                        API Base URL
                      </label>
                      <input
                        type="text"
                        value={configForm.base_url}
                        onChange={(e) => setConfigForm({ ...configForm, base_url: e.target.value })}
                        className="w-full px-4 py-2 bg-dark-900 border border-dark-600 rounded-lg text-white font-mono text-sm"
                        placeholder={defaultConfigs[provider.id]?.base_url || '默认 API 地址'}
                      />
                    </div>

                    {/* Model */}
                    <div>
                      <label className="block text-sm text-gray-400 mb-1">
                        模型名称
                        {provider.id === 'volcengine' && (
                          <span className="text-yellow-500 ml-2">(填写 Endpoint ID)</span>
                        )}
                      </label>
                      <input
                        type="text"
                        value={configForm.model}
                        onChange={(e) => setConfigForm({ ...configForm, model: e.target.value })}
                        className="w-full px-4 py-2 bg-dark-900 border border-dark-600 rounded-lg text-white font-mono text-sm"
                        placeholder={defaultConfigs[provider.id]?.model || '默认模型'}
                      />
                    </div>

                    {/* 提示信息 */}
                    {provider.id === 'volcengine' && (
                      <div className="p-3 bg-yellow-500/10 border border-yellow-500/20 rounded-lg text-sm text-yellow-500/80">
                        <p>火山引擎配置说明：</p>
                        <ol className="list-decimal list-inside mt-1 space-y-1">
                          <li>访问 <a href="https://console.volcengine.com/ark" target="_blank" className="underline">火山引擎控制台</a></li>
                          <li>创建推理接入点</li>
                          <li>将 Endpoint ID 填入「模型名称」（格式如 ep-xxx-xxx）</li>
                        </ol>
                      </div>
                    )}
                    
                    {provider.id === 'openrouter' && (
                      <div className="p-3 bg-violet-500/10 border border-violet-500/20 rounded-lg text-sm text-violet-500/80">
                        <p>OpenRouter 配置说明：</p>
                        <ol className="list-decimal list-inside mt-1 space-y-1">
                          <li>访问 <a href="https://openrouter.ai" target="_blank" rel="noopener noreferrer" className="underline">OpenRouter 官网</a></li>
                          <li>注册账号并获取 API Key</li>
                          <li>选择合适的模型（如 anthropic/claude-3.5-sonnet、google/gemini-pro-1.5、meta-llama/llama-3.1-70b 等）</li>
                          <li>填入模型名称，格式为 <code className="px-1 py-0.5 bg-dark-700 rounded">提供商/模型名</code></li>
                        </ol>
                        <p className="mt-2 text-xs">OpenRouter 支持多种主流模型，可在 <a href="https://openrouter.ai/models" target="_blank" rel="noopener noreferrer" className="underline">模型列表</a> 查看</p>
                      </div>
                    )}

                    {/* 保存按钮 */}
                    <div className="flex justify-end gap-2 pt-2">
                      <button
                        onClick={handleCancelEdit}
                        className="px-4 py-2 text-gray-400 hover:text-white transition-colors"
                      >
                        取消
                      </button>
                      <button
                        onClick={handleSaveConfig}
                        disabled={saving || !configForm.api_key.trim()}
                        className="flex items-center gap-2 px-5 py-2 bg-accent-primary hover:bg-accent-primary/90 text-white rounded-lg font-medium transition-colors disabled:opacity-50"
                      >
                        {saving ? (
                          <Loader2 className="w-4 h-4 animate-spin" />
                        ) : (
                          <Save className="w-4 h-4" />
                        )}
                        保存并启用
                      </button>
                    </div>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        ))}
      </div>

      {/* 图片模型配置区域 */}
      <div className="mt-8">
        <h3 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
          <ImageIcon className="w-5 h-5 text-accent-secondary" />
          图片生成模型配置
        </h3>
        
        <div className="grid gap-4">
          {['flux', 'midjourney', 'kling', 'jimo'].map((model) => (
            <ImageModelConfigCard key={model} model={model} />
          ))}
        </div>
      </div>

      {/* 视频模型配置区域 */}
      <div className="mt-8">
        <h3 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
          <VideoIcon className="w-5 h-5 text-accent-secondary" />
          视频生成模型配置
        </h3>
        
        <div className="grid gap-4">
          {['runway', 'pika', 'kling-video'].map((model) => (
            <VideoModelConfigCard key={model} model={model} />
          ))}
        </div>
      </div>

      {/* MiniMax 配置区域 */}
      <div className="mt-8">
        <h3 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
          <Volume2 className="w-5 h-5 text-accent-secondary" />
          音频服务配置（MiniMax）
        </h3>
        
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass rounded-xl overflow-hidden"
        >
          <div className="p-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-blue-500 to-indigo-600 flex items-center justify-center text-xl">
                  🎤
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h4 className="font-semibold text-white">MiniMax 语音生成</h4>
                    {minimaxConfig?.has_api_key ? (
                      <span className="px-2 py-0.5 text-xs rounded-full bg-green-500/10 text-green-500 border border-green-500/20">
                        已配置
                      </span>
                    ) : (
                      <span className="px-2 py-0.5 text-xs rounded-full bg-gray-500/10 text-gray-500 border border-gray-500/20">
                        未配置
                      </span>
                    )}
                  </div>
                  <p className="text-sm text-gray-400 mt-1">用于生成语音音频的 MiniMax API 配置</p>
                </div>
              </div>
              
              <button
                onClick={handleStartEditMinimax}
                className="flex items-center gap-2 px-3 py-2 bg-dark-700 hover:bg-dark-600 text-white rounded-lg transition-colors"
              >
                <Settings className="w-4 h-4" />
                配置
              </button>
            </div>
          </div>

          {/* MiniMax 配置表单 */}
          <AnimatePresence>
            {editingMinimax && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: 'auto', opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                className="border-t border-dark-600 bg-dark-800/50"
              >
                <div className="p-5 space-y-4">
                  <div className="flex items-center justify-between mb-2">
                    <h5 className="font-medium text-white">配置 MiniMax</h5>
                    <button
                      onClick={handleCancelEditMinimax}
                      className="p-1 hover:bg-dark-700 rounded text-gray-400 hover:text-white"
                    >
                      <X className="w-5 h-5" />
                    </button>
                  </div>
                  
                  {/* API Key */}
                  <div>
                    <label className="block text-sm text-gray-400 mb-1">
                      API Key <span className="text-red-500">*</span>
                    </label>
                    <div className="relative">
                      <input
                        type={showMinimaxApiKey ? 'text' : 'password'}
                        value={minimaxForm.api_key}
                        onChange={(e) => setMinimaxForm({ ...minimaxForm, api_key: e.target.value })}
                        className="w-full px-4 py-2 pr-10 bg-dark-900 border border-dark-600 rounded-lg text-white font-mono text-sm"
                        placeholder="输入 MiniMax API Key"
                      />
                      <button
                        type="button"
                        onClick={() => setShowMinimaxApiKey(!showMinimaxApiKey)}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-white"
                      >
                        {showMinimaxApiKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                      </button>
                    </div>
                  </div>

                  {/* Group ID */}
                  <div>
                    <label className="block text-sm text-gray-400 mb-1">
                      Group ID（可选）
                    </label>
                    <input
                      type="text"
                      value={minimaxForm.group_id}
                      onChange={(e) => setMinimaxForm({ ...minimaxForm, group_id: e.target.value })}
                      className="w-full px-4 py-2 bg-dark-900 border border-dark-600 rounded-lg text-white font-mono text-sm"
                      placeholder="输入 MiniMax Group ID（可选）"
                    />
                  </div>

                  {/* 提示信息 */}
                  <div className="p-3 bg-blue-500/10 border border-blue-500/20 rounded-lg text-sm text-blue-500/80">
                    <p>MiniMax 配置说明：</p>
                    <ol className="list-decimal list-inside mt-1 space-y-1">
                      <li>访问 <a href="https://platform.minimaxi.com" target="_blank" className="underline">MiniMax 开放平台</a></li>
                      <li>获取 API Key 并填入上方输入框</li>
                      <li>Group ID 为可选配置项</li>
                    </ol>
                  </div>

                  {/* 保存按钮 */}
                  <div className="flex justify-end gap-2 pt-2">
                    <button
                      onClick={handleCancelEditMinimax}
                      className="px-4 py-2 text-gray-400 hover:text-white transition-colors"
                    >
                      取消
                    </button>
                    <button
                      onClick={handleSaveMinimaxConfig}
                      disabled={savingMinimax || !minimaxForm.api_key.trim()}
                      className="flex items-center gap-2 px-5 py-2 bg-accent-primary hover:bg-accent-primary/90 text-white rounded-lg font-medium transition-colors disabled:opacity-50"
                    >
                      {savingMinimax ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : (
                        <Save className="w-4 h-4" />
                      )}
                      保存配置
                    </button>
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </motion.div>
      </div>
    </div>
  );
}



// 图片模型配置卡片组件
function ImageModelConfigCard({ model }: { model: string }) {
  const modelNames: Record<string, string> = {
    flux: 'Flux',
    midjourney: 'Midjourney',
    kling: '可灵 (Kling)',
    jimo: '即梦 (Jimo)',
  };
  
  const modelIcons: Record<string, string> = {
    flux: '🎨',
    midjourney: '✨',
    kling: '🌊',
    jimo: '💭',
  };
  
  const modelColors: Record<string, string> = {
    flux: 'from-purple-500 to-pink-600',
    midjourney: 'from-blue-500 to-cyan-600',
    kling: 'from-cyan-500 to-blue-600',
    jimo: 'from-indigo-500 to-purple-600',
  };
  
  const [config, setConfig] = useState<ImageModelConfigResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [showApiKey, setShowApiKey] = useState(false);
  const [form, setForm] = useState({ api_key: '', api_url: '', model_name: '' });
  
  useEffect(() => {
    loadConfig();
  }, [model]);
  
  const loadConfig = async () => {
    try {
      const data = await llmApi.getImageModelConfig(model);
      setConfig(data);
      setForm({ 
        api_key: '', 
        api_url: data.api_url || '', 
        model_name: data.model_name || '' 
      });
    } catch (error) {
      // 忽略加载错误，视为未配置
    } finally {
      setLoading(false);
    }
  };
  
  const handleStartEdit = () => {
    setForm({ 
      api_key: '', 
      api_url: config?.api_url || '', 
      model_name: config?.model_name || '' 
    });
    setEditing(true);
    setShowApiKey(false);
  };
  
  const handleCancelEdit = () => {
    setEditing(false);
    setForm({ api_key: '', api_url: '', model_name: '' });
    setShowApiKey(false);
  };
  
  const handleSave = async () => {
    // 验证必填项
    if (model === 'jimo') {
      if (!form.api_key.trim()) {
        toast.error('请输入 API Key');
        return;
      }
      if (!form.model_name.trim()) {
        toast.error('即梦需要配置模型名称');
        return;
      }
    } else {
      if (!form.api_key.trim()) {
        toast.error('请输入 API Key');
        return;
      }
    }
    
    setSaving(true);
    try {
      await llmApi.saveImageModelConfig(model, {
        api_key: form.api_key.trim(),
        api_url: form.api_url.trim() || undefined,
        model_name: model === 'jimo' ? form.model_name.trim() : undefined,
      });
      toast.success(`${modelNames[model]} 配置已保存`);
      setEditing(false);
      setForm({ api_key: '', api_url: '', model_name: '' });
      loadConfig();
    } catch (error: any) {
      toast.error(error.response?.data?.detail || '保存失败');
    } finally {
      setSaving(false);
    }
  };
  
  if (loading) {
    return (
      <div className="glass rounded-xl p-5">
        <div className="flex items-center gap-2 text-gray-400">
          <Loader2 className="w-4 h-4 animate-spin" />
          <span>加载中...</span>
        </div>
      </div>
    );
  }
  
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="glass rounded-xl overflow-hidden"
    >
      <div className="p-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${modelColors[model] || 'from-gray-500 to-gray-600'} flex items-center justify-center text-xl`}>
              {modelIcons[model] || '🖼️'}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h4 className="font-semibold text-white">{modelNames[model]}</h4>
                {config?.has_api_key ? (
                  <span className="px-2 py-0.5 text-xs rounded-full bg-green-500/10 text-green-500 border border-green-500/20">
                    已配置
                  </span>
                ) : (
                  <span className="px-2 py-0.5 text-xs rounded-full bg-gray-500/10 text-gray-500 border border-gray-500/20">
                    未配置
                  </span>
                )}
              </div>
              <p className="text-sm text-gray-400 mt-1">用于生成图片的 {modelNames[model]} API 配置</p>
              {model === 'jimo' && config?.model_name && (
                 <p className="text-xs text-accent-primary mt-1">当前模型: {config.model_name}</p>
              )}
            </div>
          </div>
          
          <button
            onClick={handleStartEdit}
            className="flex items-center gap-2 px-3 py-2 bg-dark-700 hover:bg-dark-600 text-white rounded-lg transition-colors"
          >
            <Settings className="w-4 h-4" />
            配置
          </button>
        </div>
      </div>

      <AnimatePresence>
        {editing && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="border-t border-dark-600 bg-dark-800/50"
          >
            <div className="p-5 space-y-4">
              <div className="flex items-center justify-between mb-2">
                <h5 className="font-medium text-white">配置 {modelNames[model]}</h5>
                <button
                  onClick={handleCancelEdit}
                  className="p-1 hover:bg-dark-700 rounded text-gray-400 hover:text-white"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
              
              <div>
                <label className="block text-sm text-gray-400 mb-1">
                  API Key <span className="text-red-500">*</span>
                </label>
                <div className="relative">
                  <input
                    type={showApiKey ? 'text' : 'password'}
                    value={form.api_key}
                    onChange={(e) => setForm({ ...form, api_key: e.target.value })}
                    className="w-full px-4 py-2 pr-10 bg-dark-900 border border-dark-600 rounded-lg text-white font-mono text-sm"
                    placeholder={`输入 ${modelNames[model]} API Key`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowApiKey(!showApiKey)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-white"
                  >
                    {showApiKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-sm text-gray-400 mb-1">
                  API URL（接入点）{model === 'jimo' && <span className="text-gray-500">（默认已配置）</span>}
                </label>
                <input
                  type="text"
                  value={form.api_url}
                  onChange={(e) => setForm({ ...form, api_url: e.target.value })}
                  className="w-full px-4 py-2 bg-dark-900 border border-dark-600 rounded-lg text-white font-mono text-sm"
                  placeholder={model === 'jimo' ? `输入 ${modelNames[model]} API URL（可选）` : `输入 ${modelNames[model]} API URL（可选）`}
                />
              </div>

              {model === 'jimo' && (
                <div>
                  <label className="block text-sm text-gray-400 mb-1">
                    模型名称 <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="text"
                    value={form.model_name}
                    onChange={(e) => setForm({ ...form, model_name: e.target.value })}
                    className="w-full px-4 py-2 bg-dark-900 border border-dark-600 rounded-lg text-white font-mono text-sm"
                    placeholder="输入即梦模型名称 (如 ep-xxx)"
                  />
                </div>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <button
                  onClick={handleCancelEdit}
                  className="px-4 py-2 text-gray-400 hover:text-white transition-colors"
                >
                  取消
                </button>
                <button
                  onClick={handleSave}
                  disabled={saving || !form.api_key.trim() || (model === 'jimo' && !form.model_name.trim())}
                  className="flex items-center gap-2 px-5 py-2 bg-accent-primary hover:bg-accent-primary/90 text-white rounded-lg font-medium transition-colors disabled:opacity-50"
                >
                  {saving ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Save className="w-4 h-4" />
                  )}
                  保存配置
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

// 视频模型配置卡片组件
function VideoModelConfigCard({ model }: { model: string }) {
  const modelNames: Record<string, string> = {
    runway: 'Runway',
    pika: 'Pika',
    'kling-video': '可灵视频 (Kling Video)',
  };
  
  const modelIcons: Record<string, string> = {
    runway: '🎬',
    pika: '🎞️',
    'kling-video': '🌊',
  };
  
  const modelColors: Record<string, string> = {
    runway: 'from-violet-500 to-purple-600',
    pika: 'from-pink-500 to-rose-600',
    'kling-video': 'from-cyan-500 to-blue-600',
  };
  
  const [config, setConfig] = useState<VideoModelConfigResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [showApiKey, setShowApiKey] = useState(false);
  const [form, setForm] = useState({ api_key: '', api_url: '' });
  
  useEffect(() => {
    loadConfig();
  }, [model]);
  
  const loadConfig = async () => {
    try {
      const data = await llmApi.getVideoModelConfig(model);
      setConfig(data);
      setForm({ api_key: '', api_url: data.api_url || '' });
    } catch (error) {
      // 忽略加载错误，视为未配置
    } finally {
      setLoading(false);
    }
  };
  
  const handleStartEdit = () => {
    setForm({ api_key: '', api_url: config?.api_url || '' });
    setEditing(true);
    setShowApiKey(false);
  };
  
  const handleCancelEdit = () => {
    setEditing(false);
    setForm({ api_key: '', api_url: '' });
    setShowApiKey(false);
  };
  
  const handleSave = async () => {
    if (!form.api_key.trim()) {
      toast.error('请输入 API Key');
      return;
    }
    
    setSaving(true);
    try {
      await llmApi.saveVideoModelConfig(model, {
        api_key: form.api_key.trim(),
        api_url: form.api_url.trim() || undefined,
      });
      toast.success(`${modelNames[model]} 配置已保存`);
      setEditing(false);
      setForm({ api_key: '', api_url: '' });
      loadConfig();
    } catch (error: any) {
      toast.error(error.response?.data?.detail || '保存失败');
    } finally {
      setSaving(false);
    }
  };
  
  if (loading) {
    return (
      <div className="glass rounded-xl p-5">
        <div className="flex items-center gap-2 text-gray-400">
          <Loader2 className="w-4 h-4 animate-spin" />
          <span>加载中...</span>
        </div>
      </div>
    );
  }
  
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="glass rounded-xl overflow-hidden"
    >
      <div className="p-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${modelColors[model] || 'from-gray-500 to-gray-600'} flex items-center justify-center text-xl`}>
              {modelIcons[model] || '🎥'}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h4 className="font-semibold text-white">{modelNames[model]}</h4>
                {config?.has_api_key ? (
                  <span className="px-2 py-0.5 text-xs rounded-full bg-green-500/10 text-green-500 border border-green-500/20">
                    已配置
                  </span>
                ) : (
                  <span className="px-2 py-0.5 text-xs rounded-full bg-gray-500/10 text-gray-500 border border-gray-500/20">
                    未配置
                  </span>
                )}
              </div>
              <p className="text-sm text-gray-400 mt-1">用于生成视频的 {modelNames[model]} API 配置</p>
            </div>
          </div>
          
          <button
            onClick={handleStartEdit}
            className="flex items-center gap-2 px-3 py-2 bg-dark-700 hover:bg-dark-600 text-white rounded-lg transition-colors"
          >
            <Settings className="w-4 h-4" />
            配置
          </button>
        </div>
      </div>

      <AnimatePresence>
        {editing && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="border-t border-dark-600 bg-dark-800/50"
          >
            <div className="p-5 space-y-4">
              <div className="flex items-center justify-between mb-2">
                <h5 className="font-medium text-white">配置 {modelNames[model]}</h5>
                <button
                  onClick={handleCancelEdit}
                  className="p-1 hover:bg-dark-700 rounded text-gray-400 hover:text-white"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
              
              <div>
                <label className="block text-sm text-gray-400 mb-1">
                  API Key <span className="text-red-500">*</span>
                </label>
                <div className="relative">
                  <input
                    type={showApiKey ? 'text' : 'password'}
                    value={form.api_key}
                    onChange={(e) => setForm({ ...form, api_key: e.target.value })}
                    className="w-full px-4 py-2 pr-10 bg-dark-900 border border-dark-600 rounded-lg text-white font-mono text-sm"
                    placeholder={`输入 ${modelNames[model]} API Key`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowApiKey(!showApiKey)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-white"
                  >
                    {showApiKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-sm text-gray-400 mb-1">
                  API URL（可选）
                </label>
                <input
                  type="text"
                  value={form.api_url}
                  onChange={(e) => setForm({ ...form, api_url: e.target.value })}
                  className="w-full px-4 py-2 bg-dark-900 border border-dark-600 rounded-lg text-white font-mono text-sm"
                  placeholder={`输入 ${modelNames[model]} API URL（可选）`}
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  onClick={handleCancelEdit}
                  className="px-4 py-2 text-gray-400 hover:text-white transition-colors"
                >
                  取消
                </button>
                <button
                  onClick={handleSave}
                  disabled={saving || !form.api_key.trim()}
                  className="flex items-center gap-2 px-5 py-2 bg-accent-primary hover:bg-accent-primary/90 text-white rounded-lg font-medium transition-colors disabled:opacity-50"
                >
                  {saving ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Save className="w-4 h-4" />
                  )}
                  保存配置
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}
