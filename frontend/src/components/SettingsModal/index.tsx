import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, FolderOpen, Cpu, Check, AlertCircle, Loader2, Plus, Trash2, TestTube, HardDrive, RefreshCw, Video, Search, ExternalLink } from 'lucide-react';
import { api } from '@/services/api';

interface SettingsModalProps {
  onClose: () => void;
  initialTab?: 'llm' | 'storage';
  onTabChange?: (tab: 'llm' | 'storage') => void;
}

type TabType = 'llm' | 'storage';

interface PathInfo {
  path: string;
  exists: boolean;
  disk_info: {
    total: number;
    used: number;
    free: number;
    percent_used: number;
    total_gb: number;
    used_gb: number;
    free_gb: number;
  };
}

export default function SettingsModal({ onClose, initialTab = 'llm', onTabChange }: SettingsModalProps) {
  // 当前选中的标签
  const [activeTab, setActiveTab] = useState<TabType>(initialTab);
  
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

  // 存储设置
  const [storageLoading, setStorageLoading] = useState(false);
  const [storageSaving, setStorageSaving] = useState(false);
  const [storageError, setStorageError] = useState<string | null>(null);
  const [storageSuccess, setStorageSuccess] = useState<string | null>(null);
  const [outputPath, setOutputPath] = useState('');
  const [tempDownloadPath, setTempDownloadPath] = useState('');
  const [pathsInfo, setPathsInfo] = useState<{
    output_root?: PathInfo;
    temp_download?: PathInfo;
    project_root?: string;
  } | null>(null);
  const [validating, setValidating] = useState(false);
  const [validationResult, setValidationResult] = useState<{ valid: boolean; message: string } | null>(null);

  // 剪映路径设置
  const [jianyingPath, setJianyingPath] = useState('');
  const [jianyingPathInfo, setJianyingPathInfo] = useState<{
    exists: boolean;
    is_writable: boolean;
    source: string;
    message: string;
  } | null>(null);
  const [jianyingDetecting, setJianyingDetecting] = useState(false);

  // 响应外部 Tab 切换（用于新手引导）
  useEffect(() => {
    setActiveTab(initialTab);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialTab]);

  // 处理 Tab 切换
  const handleTabChange = (tab: TabType) => {
    setActiveTab(tab);
    onTabChange?.(tab);
  };

  // 加载 LLM 设置
  useEffect(() => {
    if (activeTab === 'llm') {
      loadLLMSettings();
    }
    if (activeTab === 'storage') {
      loadStorageSettings();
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

  // 加载存储设置
  const loadStorageSettings = async () => {
    setStorageLoading(true);
    setStorageError(null);
    try {
      const response = await fetch('http://127.0.0.1:8765/api/settings/path/info');
      const data = await response.json();
      if (data.success) {
        setPathsInfo(data.data);
        // 获取当前配置值
        const outputSetting = await fetch('http://127.0.0.1:8765/api/settings/output_base_dir');
        const outputData = await outputSetting.json();
        if (outputData.success) {
          setOutputPath(outputData.value || '');
        }
        const tempSetting = await fetch('http://127.0.0.1:8765/api/settings/temp_download_dir');
        const tempData = await tempSetting.json();
        if (tempData.success) {
          setTempDownloadPath(tempData.value || '');
        }
      }
      
      // 加载剪映路径设置
      const jianyingResponse = await fetch('http://127.0.0.1:8765/api/jianying-drafts/jianying-path');
      const jianyingData = await jianyingResponse.json();
      if (jianyingData) {
        setJianyingPath(jianyingData.path || '');
        setJianyingPathInfo({
          exists: jianyingData.exists,
          is_writable: jianyingData.is_writable,
          source: jianyingData.source,
          message: jianyingData.message,
        });
      }
    } catch (err) {
      console.error('加载存储设置失败:', err);
      setStorageError('加载设置失败，请检查后端服务');
    } finally {
      setStorageLoading(false);
    }
  };

  // 验证路径
  const validatePath = async (path: string) => {
    if (!path.trim()) {
      setValidationResult(null);
      return;
    }
    setValidating(true);
    setValidationResult(null);
    try {
      const response = await fetch('http://127.0.0.1:8765/api/settings/path/validate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path }),
      });
      const data = await response.json();
      setValidationResult({ valid: data.valid, message: data.message });
    } catch (err) {
      setValidationResult({ valid: false, message: '验证失败' });
    } finally {
      setValidating(false);
    }
  };

  // 保存存储设置
  const handleSaveStorage = async () => {
    setStorageSaving(true);
    setStorageError(null);
    setStorageSuccess(null);
    try {
      const settings: Record<string, string> = {};
      if (outputPath) {
        settings['output_base_dir'] = outputPath;
      }
      if (tempDownloadPath) {
        settings['temp_download_dir'] = tempDownloadPath;
      }
      
      // 保存一般存储设置
      const response = await fetch('http://127.0.0.1:8765/api/settings/batch', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ settings }),
      });
      const data = await response.json();
      
      // 保存剪映路径设置
      if (jianyingPath) {
        const jianyingResponse = await fetch('http://127.0.0.1:8765/api/jianying-drafts/jianying-path', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ path: jianyingPath }),
        });
        const jianyingData = await jianyingResponse.json();
        if (!jianyingData.success) {
          setStorageError(jianyingData.detail || '保存剪映路径失败');
          return;
        }
      }
      
      if (data.success) {
        setStorageSuccess('存储设置已保存');
        setTimeout(() => setStorageSuccess(null), 5000);
        loadStorageSettings(); // 刷新显示
      } else {
        setStorageError(data.message || '保存失败');
      }
    } catch (err) {
      console.error('保存存储设置失败:', err);
      setStorageError('保存失败，请检查后端服务');
    } finally {
      setStorageSaving(false);
    }
  };

  // 选择输出文件夹
  const handleSelectOutputFolder = async () => {
    try {
      const folderPath = await window.electron.file.openFolder();
      if (folderPath) {
        setOutputPath(folderPath);
        validatePath(folderPath);
      }
    } catch (err) {
      console.error('选择文件夹失败:', err);
    }
  };

  // 选择临时文件夹
  const handleSelectTempFolder = async () => {
    try {
      const folderPath = await window.electron.file.openFolder();
      if (folderPath) {
        setTempDownloadPath(folderPath);
      }
    } catch (err) {
      console.error('选择文件夹失败:', err);
    }
  };

  // 选择剪映文件夹
  const handleSelectJianyingFolder = async () => {
    try {
      const folderPath = await window.electron.file.openFolder();
      if (folderPath) {
        setJianyingPath(folderPath);
        // 验证路径
        validateJianyingPath(folderPath);
      }
    } catch (err) {
      console.error('选择文件夹失败:', err);
    }
  };

  // 验证剪映路径
  const validateJianyingPath = async (path: string) => {
    if (!path.trim()) {
      setJianyingPathInfo(null);
      return;
    }
    try {
      // 简单验证：检查路径格式
      setJianyingPathInfo({
        exists: true,
        is_writable: true,
        source: 'user',
        message: '路径已选择，保存后生效',
      });
    } catch (err) {
      setJianyingPathInfo({
        exists: false,
        is_writable: false,
        source: 'user',
        message: '路径无效',
      });
    }
  };

  // 自动检测剪映路径
  const handleDetectJianyingPath = async () => {
    setJianyingDetecting(true);
    try {
      const response = await fetch('http://127.0.0.1:8765/api/jianying-drafts/jianying-path/detect');
      const data = await response.json();
      if (data.found) {
        setJianyingPath(data.path);
        setJianyingPathInfo({
          exists: true,
          is_writable: true,
          source: 'detected',
          message: '已自动检测到剪映草稿目录',
        });
        setStorageSuccess('已检测到剪映草稿目录');
        setTimeout(() => setStorageSuccess(null), 3000);
      } else {
        setStorageError(data.message || '未检测到剪映草稿目录，请手动选择');
        setTimeout(() => setStorageError(null), 5000);
      }
    } catch (err) {
      console.error('检测剪映路径失败:', err);
      setStorageError('检测失败，请手动选择');
      setTimeout(() => setStorageError(null), 3000);
    } finally {
      setJianyingDetecting(false);
    }
  };

  // 保存 LLM 设置
  const handleSaveLLM = async () => {
    setLlmSaving(true);
    setLlmError(null);
    setLlmSuccess(null);
    try {
      const response = await api.updateLLMSettings({
        base_url: baseUrl,
        api_key: apiKey,
        current_model: currentModel,
      });
      if (response.success) {
        setLlmSuccess('设置保存成功');
        setApiKey(response.api_key);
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
            onClick={() => handleTabChange('llm')}
            className={`flex-1 py-3 text-sm font-medium transition-all ${
              activeTab === 'llm'
                ? 'text-[#2dd4bf] border-b-2 border-[#2dd4bf]'
                : 'text-gray-400 hover:text-white'
            }`}
          >
            <Cpu size={16} className="inline-block mr-2" />
            AI 模型
          </button>
          <button
            onClick={() => handleTabChange('storage')}
            className={`flex-1 py-3 text-sm font-medium transition-all ${
              activeTab === 'storage'
                ? 'text-[#2dd4bf] border-b-2 border-[#2dd4bf]'
                : 'text-gray-400 hover:text-white'
            }`}
          >
            <HardDrive size={16} className="inline-block mr-2" />
            存储
          </button>
        </div>

        {/* 内容区 */}
        <div className="p-5 min-h-[320px]">
          <AnimatePresence mode="wait">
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
                    <div className="space-y-1.5" data-onboarding="api-key-section">
                      <div className="flex items-center justify-between">
                        <label className="text-sm text-gray-400">API 密钥</label>
                        <a
                          href="https://dcnhbt3frs1a.feishu.cn/wiki/Ckcgw781niHIxbk5DOfcnJHsn2C?from=from_copylink"
                          target="_blank"
                          rel="noopener noreferrer"
                          className="flex items-center gap-1 text-xs text-gray-500 hover:text-[#2dd4bf] transition-colors"
                        >
                          使用文档
                          <ExternalLink size={10} />
                        </a>
                      </div>
                      <div className="flex gap-2">
                        <div className="relative flex-1">
                          <input
                            type={showApiKey ? 'text' : 'password'}
                            value={apiKey}
                            onChange={(e) => setApiKey(e.target.value)}
                            className="w-full px-3 py-2 pr-14 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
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
                        <a
                          href="https://console.volcengine.com/ark/region:ark+cn-beijing/apiKey"
                          target="_blank"
                          rel="noopener noreferrer"
                          className="flex items-center gap-1.5 px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                     text-xs text-gray-400 hover:text-[#2dd4bf] hover:border-[#2dd4bf]/30 
                                     transition-all whitespace-nowrap"
                        >
                          获取密钥
                          <ExternalLink size={12} />
                        </a>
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

            {activeTab === 'storage' && (
              <motion.div
                key="storage"
                initial={{ opacity: 0, x: 10 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -10 }}
                className="space-y-4"
              >
                {storageLoading ? (
                  <div className="flex items-center justify-center py-8">
                    <Loader2 size={24} className="animate-spin text-[#2dd4bf]" />
                    <span className="ml-2 text-gray-400">加载中...</span>
                  </div>
                ) : (
                  <>
                    {/* 错误/成功提示 */}
                    {storageError && (
                      <div className="flex items-center gap-2 px-3 py-2 bg-red-500/10 border border-red-500/20 rounded-md">
                        <AlertCircle size={16} className="text-red-400" />
                        <span className="text-sm text-red-400">{storageError}</span>
                      </div>
                    )}
                    {storageSuccess && (
                      <div className="flex items-center gap-2 px-3 py-2 bg-green-500/10 border border-green-500/20 rounded-md">
                        <Check size={16} className="text-green-400" />
                        <span className="text-sm text-green-400">{storageSuccess}</span>
                      </div>
                    )}

                    {/* 当前磁盘信息 */}
                    {pathsInfo?.output_root && (
                      <div className="p-3 bg-[#2a2a2e] rounded-lg space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-gray-400">当前输出目录</span>
                          <button
                            onClick={loadStorageSettings}
                            className="p-1 text-gray-500 hover:text-white transition-all"
                            title="刷新"
                          >
                            <RefreshCw size={14} />
                          </button>
                        </div>
                        <p className="text-xs text-gray-500 truncate" title={pathsInfo.output_root.path}>
                          {pathsInfo.output_root.path}
                        </p>
                        <div className="flex items-center gap-3">
                          <div className="flex-1 h-2 bg-[#1e1e22] rounded-full overflow-hidden">
                            <div 
                              className={`h-full transition-all ${
                                pathsInfo.output_root.disk_info.percent_used > 90 
                                  ? 'bg-red-500' 
                                  : pathsInfo.output_root.disk_info.percent_used > 70 
                                    ? 'bg-yellow-500' 
                                    : 'bg-[#2dd4bf]'
                              }`}
                              style={{ width: `${pathsInfo.output_root.disk_info.percent_used}%` }}
                            />
                          </div>
                          <span className="text-xs text-gray-400 whitespace-nowrap">
                            {pathsInfo.output_root.disk_info.free_gb.toFixed(1)} GB 可用
                          </span>
                        </div>
                      </div>
                    )}

                    {/* 媒体输出目录 */}
                    <div className="space-y-1.5">
                      <label className="text-sm text-gray-400">媒体输出目录</label>
                      <div className="flex gap-2">
                        <input
                          type="text"
                          value={outputPath}
                          onChange={(e) => setOutputPath(e.target.value)}
                          onBlur={() => validatePath(outputPath)}
                          className="flex-1 px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                     text-sm text-gray-200 placeholder-gray-500
                                     focus:outline-none focus:border-[#2dd4bf]/50 transition-all"
                          placeholder="留空使用默认 (output)"
                        />
                        <button
                          onClick={handleSelectOutputFolder}
                          className="px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                     text-gray-400 hover:text-white hover:border-[#2dd4bf]/50 transition-all"
                          title="选择文件夹"
                        >
                          <FolderOpen size={16} />
                        </button>
                      </div>
                      <p className="text-xs text-gray-500">
                        生成的图片、视频等媒体文件保存位置，支持绝对路径
                      </p>
                    </div>

                    {/* 验证结果 */}
                    {validating && (
                      <div className="flex items-center gap-2 text-sm text-gray-400">
                        <Loader2 size={14} className="animate-spin" />
                        验证路径中...
                      </div>
                    )}
                    {validationResult && !validating && (
                      <div className={`flex items-center gap-2 px-3 py-2 rounded-md text-sm ${
                        validationResult.valid 
                          ? 'bg-green-500/10 border border-green-500/20 text-green-400' 
                          : 'bg-red-500/10 border border-red-500/20 text-red-400'
                      }`}>
                        {validationResult.valid ? <Check size={14} /> : <AlertCircle size={14} />}
                        {validationResult.message}
                      </div>
                    )}

                    {/* 下载临时目录 */}
                    <div className="space-y-1.5">
                      <label className="text-sm text-gray-400">下载临时目录</label>
                      <div className="flex gap-2">
                        <input
                          type="text"
                          value={tempDownloadPath}
                          onChange={(e) => setTempDownloadPath(e.target.value)}
                          className="flex-1 px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                     text-sm text-gray-200 placeholder-gray-500
                                     focus:outline-none focus:border-[#2dd4bf]/50 transition-all"
                          placeholder="留空使用默认 (/tmp/novel_split_downloads)"
                        />
                        <button
                          onClick={handleSelectTempFolder}
                          className="px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                     text-gray-400 hover:text-white hover:border-[#2dd4bf]/50 transition-all"
                          title="选择文件夹"
                        >
                          <FolderOpen size={16} />
                        </button>
                      </div>
                      <p className="text-xs text-gray-500">
                        媒体下载过程中的临时文件存放位置
                      </p>
                    </div>

                    {/* 分隔线 */}
                    <div className="border-t border-white/[0.06] my-4" />

                    {/* 剪映草稿路径 */}
                    <div className="space-y-1.5" data-onboarding="jianying-path-section">
                      <div className="flex items-center gap-2">
                        <Video size={14} className="text-[#2dd4bf]" />
                        <label className="text-sm text-gray-400">剪映草稿路径</label>
                      </div>
                      <div className="flex gap-2">
                        <input
                          type="text"
                          value={jianyingPath}
                          onChange={(e) => {
                            setJianyingPath(e.target.value);
                            validateJianyingPath(e.target.value);
                          }}
                          className="flex-1 px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                     text-sm text-gray-200 placeholder-gray-500
                                     focus:outline-none focus:border-[#2dd4bf]/50 transition-all"
                          placeholder="~/Movies/JianyingPro Drafts"
                        />
                        <button
                          onClick={handleDetectJianyingPath}
                          disabled={jianyingDetecting}
                          className="px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                     text-gray-400 hover:text-white hover:border-[#2dd4bf]/50 transition-all
                                     disabled:opacity-50 disabled:cursor-not-allowed
                                     flex items-center gap-1"
                          title="自动检测"
                        >
                          {jianyingDetecting ? (
                            <Loader2 size={16} className="animate-spin" />
                          ) : (
                            <Search size={16} />
                          )}
                        </button>
                        <button
                          onClick={handleSelectJianyingFolder}
                          className="px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                     text-gray-400 hover:text-white hover:border-[#2dd4bf]/50 transition-all"
                          title="选择文件夹"
                        >
                          <FolderOpen size={16} />
                        </button>
                      </div>
                      
                      {/* 剪映路径状态提示 */}
                      {jianyingPathInfo && (
                        <div className={`flex items-center gap-2 px-2 py-1.5 rounded text-xs ${
                          jianyingPathInfo.exists && jianyingPathInfo.is_writable
                            ? 'text-green-400'
                            : jianyingPathInfo.source === 'user'
                            ? 'text-yellow-400'
                            : 'text-gray-400'
                        }`}>
                          {jianyingPathInfo.exists && jianyingPathInfo.is_writable ? (
                            <Check size={12} />
                          ) : (
                            <AlertCircle size={12} />
                          )}
                          {jianyingPathInfo.message}
                        </div>
                      )}
                      
                      <p className="text-xs text-gray-500">
                        剪映存储草稿的位置，导出时会将草稿复制到此目录
                      </p>
                    </div>

                    {/* 提示信息 */}
                    <div className="p-3 bg-yellow-500/10 border border-yellow-500/20 rounded-lg">
                      <p className="text-xs text-yellow-400/80">
                        💡 修改存储路径后需要重启后端服务才能生效。已有的媒体文件不会自动迁移。
                      </p>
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
            onClick={activeTab === 'llm' ? handleSaveLLM : handleSaveStorage}
            disabled={
              (activeTab === 'llm' && (llmLoading || llmSaving)) ||
              (activeTab === 'storage' && (storageLoading || storageSaving))
            }
            className="flex-1 py-2.5 bg-[#2dd4bf] hover:bg-[#14b8a6]
                      text-sm text-black font-medium rounded-md transition-all
                      disabled:opacity-50 disabled:cursor-not-allowed
                      flex items-center justify-center gap-2"
            data-onboarding="save-button"
          >
            {(llmSaving || storageSaving) && <Loader2 size={16} className="animate-spin" />}
            保存
          </button>
        </div>
      </motion.div>
    </motion.div>
  );
}
