import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, FolderOpen, Cpu, Check, AlertCircle, Loader2, Plus, Trash2, TestTube } from 'lucide-react';
import { api } from '@/services/api';

interface SettingsModalProps {
  onClose: () => void;
  onSave: (path: string) => void;
  currentPath: string;
}

type TabType = 'general' | 'llm';

export default function SettingsModal({ onClose, onSave, currentPath }: SettingsModalProps) {
  // 通用设置
  const [draftsPath, setDraftsPath] = useState(currentPath);
  const [defaultPath, setDefaultPath] = useState('');
  
  // 当前选中的标签
  const [activeTab, setActiveTab] = useState<TabType>('general');
  
  // LLM 设置
  const [llmLoading, setLlmLoading] = useState(false);
  const [llmSaving, setLlmSaving] = useState(false);
  const [llmTesting, setLlmTesting] = useState(false);
  const [llmError, setLlmError] = useState<string | null>(null);
  const [llmSuccess, setLlmSuccess] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<{ success: boolean; message: string; response?: string } | null>(null);
  
  const [baseUrl, setBaseUrl] = useState('');
  const [apiKey, setApiKey] = useState('');
  const [currentModel, setCurrentModel] = useState('');
  const [availableModels, setAvailableModels] = useState<string[]>([]);
  const [newModelName, setNewModelName] = useState('');
  const [showApiKey, setShowApiKey] = useState(false);

  // 获取默认路径
  useEffect(() => {
    const getDefaultPath = async () => {
      try {
        const path = await window.electron.app.getDefaultDraftsPath();
        setDefaultPath(path);
        if (!currentPath) {
          setDraftsPath(path);
        }
      } catch (err) {
        console.error('获取默认路径失败:', err);
        try {
          const userDataPath = await window.electron.app.getPath('userData');
          const fallbackPath = `${userDataPath}/Drafts`;
          setDefaultPath(fallbackPath);
          if (!currentPath) {
            setDraftsPath(fallbackPath);
          }
        } catch (e) {
          console.error('降级获取路径也失败:', e);
        }
      }
    };
    getDefaultPath();
  }, [currentPath]);

  // 加载 LLM 设置
  useEffect(() => {
    if (activeTab === 'llm') {
      loadLLMSettings();
    }
  }, [activeTab]);

  const loadLLMSettings = async () => {
    setLlmLoading(true);
    setLlmError(null);
    try {
      const settings = await api.getLLMSettings();
      setBaseUrl(settings.base_url);
      setApiKey(settings.api_key);
      setCurrentModel(settings.current_model);
      setAvailableModels(settings.available_models);
    } catch (err) {
      console.error('加载 LLM 设置失败:', err);
      setLlmError('加载设置失败，请检查后端服务是否正常运行');
    } finally {
      setLlmLoading(false);
    }
  };

  // 选择文件夹
  const handleSelectFolder = async () => {
    try {
      const folderPath = await window.electron.file.openFolder();
      if (folderPath) {
        setDraftsPath(folderPath);
      }
    } catch (err) {
      console.error('选择文件夹失败:', err);
    }
  };

  // 保存通用设置
  const handleSaveGeneral = () => {
    onSave(draftsPath);
  };

  // 保存 LLM 设置
  const handleSaveLLM = async () => {
    setLlmSaving(true);
    setLlmError(null);
    setLlmSuccess(null);
    try {
      const response = await api.updateLLMSettings({
        base_url: baseUrl,
        api_key: apiKey.includes('...') ? undefined : apiKey, // 如果是掩码，不更新
        current_model: currentModel,
      });
      if (response.success) {
        setLlmSuccess('设置保存成功');
        setApiKey(response.api_key); // 更新为掩码版本
        setTimeout(() => setLlmSuccess(null), 3000);
      }
    } catch (err) {
      console.error('保存 LLM 设置失败:', err);
      setLlmError('保存设置失败');
    } finally {
      setLlmSaving(false);
    }
  };

  // 测试模型
  const handleTestModel = async () => {
    setLlmTesting(true);
    setTestResult(null);
    try {
      const result = await api.testLLMModel({ model: currentModel });
      setTestResult(result);
    } catch (err) {
      console.error('测试模型失败:', err);
      setTestResult({ success: false, message: '测试请求失败' });
    } finally {
      setLlmTesting(false);
    }
  };

  // 添加新模型
  const handleAddModel = async () => {
    if (!newModelName.trim()) return;
    try {
      const result = await api.addLLMModel(newModelName.trim());
      if (result.success) {
        setAvailableModels(result.available_models);
        setNewModelName('');
      } else {
        setLlmError(result.message);
      }
    } catch (err) {
      console.error('添加模型失败:', err);
      setLlmError('添加模型失败');
    }
  };

  // 移除模型
  const handleRemoveModel = async (modelName: string) => {
    if (modelName === currentModel) {
      setLlmError('不能移除当前正在使用的模型');
      return;
    }
    try {
      const result = await api.removeLLMModel(modelName);
      if (result.success) {
        setAvailableModels(result.available_models);
      } else {
        setLlmError(result.message);
      }
    } catch (err) {
      console.error('移除模型失败:', err);
      setLlmError('移除模型失败');
    }
  };

  // 截断路径显示
  const truncatePath = (path: string) => {
    if (!path) return '';
    if (path.length <= 35) return path;
    const parts = path.split('/');
    if (parts.length <= 2) return path;
    return `${parts[0]}/${parts[1]}/...${parts[parts.length - 1]}`;
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm"
      onClick={onClose}
    >
      <motion.div
        initial={{ scale: 0.95, opacity: 0, y: 10 }}
        animate={{ scale: 1, opacity: 1, y: 0 }}
        exit={{ scale: 0.95, opacity: 0, y: 10 }}
        transition={{ type: 'spring', duration: 0.3 }}
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-lg bg-[#1e1e22] rounded-xl shadow-2xl overflow-hidden"
      >
        {/* 标题栏 */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.06]">
          <h2 className="text-base font-medium text-white">设置</h2>
          <button
            onClick={onClose}
            className="p-1.5 text-gray-500 hover:text-white hover:bg-white/[0.06] rounded-lg transition-all"
          >
            <X size={18} />
          </button>
        </div>

        {/* 标签栏 */}
        <div className="flex border-b border-white/[0.06]">
          <button
            onClick={() => setActiveTab('general')}
            className={`flex-1 py-3 text-sm font-medium transition-all ${
              activeTab === 'general'
                ? 'text-[#2dd4bf] border-b-2 border-[#2dd4bf]'
                : 'text-gray-400 hover:text-white'
            }`}
          >
            <FolderOpen size={16} className="inline-block mr-2" />
            通用
          </button>
          <button
            onClick={() => setActiveTab('llm')}
            className={`flex-1 py-3 text-sm font-medium transition-all ${
              activeTab === 'llm'
                ? 'text-[#2dd4bf] border-b-2 border-[#2dd4bf]'
                : 'text-gray-400 hover:text-white'
            }`}
          >
            <Cpu size={16} className="inline-block mr-2" />
            AI 模型
          </button>
        </div>

        {/* 内容区 */}
        <div className="p-5 min-h-[320px]">
          <AnimatePresence mode="wait">
            {activeTab === 'general' && (
              <motion.div
                key="general"
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 10 }}
              >
                {/* 草稿位置 */}
                <div className="flex items-center gap-3">
                  <label className="text-sm text-gray-400 whitespace-nowrap">草稿位置</label>
                  <div className="flex-1 flex items-center gap-2">
                    <div className="flex-1 px-3 py-2 bg-[#2a2a2e] rounded-md">
                      <p className="text-sm text-gray-300 truncate" title={draftsPath || defaultPath}>
                        {truncatePath(draftsPath || defaultPath || '加载中...')}
                      </p>
                    </div>
                    <button
                      onClick={handleSelectFolder}
                      className="p-2 text-gray-400 hover:text-white hover:bg-white/[0.06] rounded-md transition-all"
                      title="选择文件夹"
                    >
                      <FolderOpen size={18} />
                    </button>
                  </div>
                </div>
              </motion.div>
            )}

            {activeTab === 'llm' && (
              <motion.div
                key="llm"
                initial={{ opacity: 0, x: 10 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -10 }}
                className="space-y-4"
              >
                {llmLoading ? (
                  <div className="flex items-center justify-center py-8">
                    <Loader2 size={24} className="animate-spin text-[#2dd4bf]" />
                    <span className="ml-2 text-gray-400">加载中...</span>
                  </div>
                ) : (
                  <>
                    {/* 错误/成功提示 */}
                    {llmError && (
                      <div className="flex items-center gap-2 px-3 py-2 bg-red-500/10 border border-red-500/20 rounded-md">
                        <AlertCircle size={16} className="text-red-400" />
                        <span className="text-sm text-red-400">{llmError}</span>
                      </div>
                    )}
                    {llmSuccess && (
                      <div className="flex items-center gap-2 px-3 py-2 bg-green-500/10 border border-green-500/20 rounded-md">
                        <Check size={16} className="text-green-400" />
                        <span className="text-sm text-green-400">{llmSuccess}</span>
                      </div>
                    )}

                    {/* API 地址 */}
                    <div className="space-y-1.5">
                      <label className="text-sm text-gray-400">API 地址</label>
                      <input
                        type="text"
                        value={baseUrl}
                        onChange={(e) => setBaseUrl(e.target.value)}
                        className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                   text-sm text-gray-200 placeholder-gray-500
                                   focus:outline-none focus:border-[#2dd4bf]/50 transition-all"
                        placeholder="https://api.example.com/v1"
                      />
                    </div>

                    {/* API 密钥 */}
                    <div className="space-y-1.5">
                      <label className="text-sm text-gray-400">API 密钥</label>
                      <div className="relative">
                        <input
                          type={showApiKey ? 'text' : 'password'}
                          value={apiKey}
                          onChange={(e) => setApiKey(e.target.value)}
                          className="w-full px-3 py-2 pr-20 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                     text-sm text-gray-200 placeholder-gray-500
                                     focus:outline-none focus:border-[#2dd4bf]/50 transition-all"
                          placeholder="sk-..."
                        />
                        <button
                          onClick={() => setShowApiKey(!showApiKey)}
                          className="absolute right-2 top-1/2 -translate-y-1/2 px-2 py-1 text-xs text-gray-400 
                                     hover:text-white transition-all"
                        >
                          {showApiKey ? '隐藏' : '显示'}
                        </button>
                      </div>
                    </div>

                    {/* 当前模型 */}
                    <div className="space-y-1.5">
                      <label className="text-sm text-gray-400">当前模型</label>
                      <div className="flex gap-2">
                        <select
                          value={currentModel}
                          onChange={(e) => setCurrentModel(e.target.value)}
                          className="flex-1 px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                     text-sm text-gray-200
                                     focus:outline-none focus:border-[#2dd4bf]/50 transition-all"
                        >
                          {availableModels.map((model) => (
                            <option key={model} value={model}>
                              {model}
                            </option>
                          ))}
                        </select>
                        <button
                          onClick={handleTestModel}
                          disabled={llmTesting}
                          className="px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                     text-sm text-gray-300 hover:text-white hover:border-[#2dd4bf]/50
                                     disabled:opacity-50 disabled:cursor-not-allowed transition-all
                                     flex items-center gap-1.5"
                        >
                          {llmTesting ? (
                            <Loader2 size={14} className="animate-spin" />
                          ) : (
                            <TestTube size={14} />
                          )}
                          测试
                        </button>
                      </div>
                    </div>

                    {/* 测试结果 */}
                    {testResult && (
                      <div className={`px-3 py-2 rounded-md text-sm ${
                        testResult.success 
                          ? 'bg-green-500/10 border border-green-500/20' 
                          : 'bg-red-500/10 border border-red-500/20'
                      }`}>
                        <div className={`flex items-center gap-2 ${
                          testResult.success ? 'text-green-400' : 'text-red-400'
                        }`}>
                          {testResult.success ? <Check size={14} /> : <AlertCircle size={14} />}
                          {testResult.message}
                        </div>
                        {testResult.response && (
                          <p className="mt-1.5 text-gray-400 text-xs">
                            响应: {testResult.response}
                          </p>
                        )}
                      </div>
                    )}

                    {/* 可用模型列表 */}
                    <div className="space-y-1.5">
                      <label className="text-sm text-gray-400">可用模型</label>
                      <div className="space-y-1">
                        {availableModels.map((model) => (
                          <div
                            key={model}
                            className="flex items-center justify-between px-3 py-1.5 bg-[#2a2a2e] rounded-md"
                          >
                            <span className={`text-sm ${
                              model === currentModel ? 'text-[#2dd4bf]' : 'text-gray-300'
                            }`}>
                              {model}
                              {model === currentModel && (
                                <span className="ml-2 text-xs text-gray-500">(当前)</span>
                              )}
                            </span>
                            <button
                              onClick={() => handleRemoveModel(model)}
                              disabled={model === currentModel}
                              className="p-1 text-gray-500 hover:text-red-400 disabled:opacity-30 
                                         disabled:cursor-not-allowed transition-all"
                              title={model === currentModel ? '不能移除当前模型' : '移除模型'}
                            >
                              <Trash2 size={14} />
                            </button>
                          </div>
                        ))}
                      </div>
                      {/* 添加新模型 */}
                      <div className="flex gap-2 mt-2">
                        <input
                          type="text"
                          value={newModelName}
                          onChange={(e) => setNewModelName(e.target.value)}
                          onKeyDown={(e) => e.key === 'Enter' && handleAddModel()}
                          className="flex-1 px-3 py-1.5 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                     text-sm text-gray-200 placeholder-gray-500
                                     focus:outline-none focus:border-[#2dd4bf]/50 transition-all"
                          placeholder="输入新模型名称..."
                        />
                        <button
                          onClick={handleAddModel}
                          disabled={!newModelName.trim()}
                          className="px-3 py-1.5 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                     text-sm text-gray-300 hover:text-white hover:border-[#2dd4bf]/50
                                     disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                        >
                          <Plus size={16} />
                        </button>
                      </div>
                    </div>
                  </>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* 底部按钮 */}
        <div className="flex gap-3 px-5 py-4 border-t border-white/[0.06]">
          <button
            onClick={onClose}
            className="flex-1 py-2.5 bg-[#2a2a2e] hover:bg-[#333338] 
                      border border-white/[0.08] hover:border-white/[0.12]
                      text-sm text-gray-300 rounded-md transition-all"
          >
            取消
          </button>
          <button
            onClick={activeTab === 'general' ? handleSaveGeneral : handleSaveLLM}
            disabled={activeTab === 'llm' && (llmLoading || llmSaving)}
            className="flex-1 py-2.5 bg-[#2dd4bf] hover:bg-[#14b8a6]
                      text-sm text-black font-medium rounded-md transition-all
                      disabled:opacity-50 disabled:cursor-not-allowed
                      flex items-center justify-center gap-2"
          >
            {llmSaving && <Loader2 size={16} className="animate-spin" />}
            保存
          </button>
        </div>
      </motion.div>
    </motion.div>
  );
}
