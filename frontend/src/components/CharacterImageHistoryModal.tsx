/**
 * 角色图片历史弹窗组件
 * 
 * 展示角色的所有图片生成历史版本
 * 支持查看、设置为当前版本、删除版本
 */
import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  X, 
  History, 
  Check, 
  Trash2, 
  Loader2,
  Image as ImageIcon,
  Clock,
  Wand2,
  Star,
  RefreshCw
} from 'lucide-react';
import { api } from '@/services/api';
import type { CharacterImageVersion, CharacterImageHistoryResponse } from '@/types/novelAnalyzer';

// 将本地路径转换为静态服务路径
const convertToStaticPath = (path: string | null | undefined): string | null => {
  if (!path) return null;
  const outputMatch = path.match(/output[/\\](.+)$/);
  if (outputMatch) {
    return `http://127.0.0.1:8765/static/output/${outputMatch[1].replace(/\\/g, '/')}`;
  }
  return null;
};

// 格式化日期
const formatDate = (dateStr: string | null): string => {
  if (!dateStr) return '未知时间';
  const date = new Date(dateStr);
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  });
};

interface CharacterImageHistoryModalProps {
  isOpen: boolean;
  onClose: () => void;
  analysisId: string;
  characterId: number;
  characterName: string;
  onVersionChange?: () => void;  // 版本变化时的回调，用于刷新列表
}

export default function CharacterImageHistoryModal({
  isOpen,
  onClose,
  analysisId,
  characterId,
  characterName,
  onVersionChange
}: CharacterImageHistoryModalProps) {
  const [isLoading, setIsLoading] = useState(true);
  const [history, setHistory] = useState<CharacterImageVersion[]>([]);
  const [currentVersion, setCurrentVersion] = useState<number | null>(null);
  const [totalVersions, setTotalVersions] = useState(0);
  const [error, setError] = useState<string>('');
  
  // 操作状态
  const [settingCurrent, setSettingCurrent] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<string | null>(null);
  
  // 加载历史数据
  const loadHistory = async () => {
    if (!analysisId || !characterId) return;
    
    setIsLoading(true);
    setError('');
    
    try {
      const response = await api.getCharacterImageHistory(analysisId, characterId);
      if (response.success) {
        setHistory(response.history);
        setCurrentVersion(response.current_version);
        setTotalVersions(response.total_versions);
      } else {
        setError(response.message || '加载历史失败');
      }
    } catch (err) {
      setError('加载历史失败');
      console.error('Failed to load character image history:', err);
    } finally {
      setIsLoading(false);
    }
  };
  
  useEffect(() => {
    if (isOpen) {
      loadHistory();
    }
  }, [isOpen, analysisId, characterId]);
  
  // 设置版本为当前
  const handleSetCurrent = async (assetId: string, version: number) => {
    setSettingCurrent(assetId);
    try {
      const response = await api.setCharacterImageVersion(analysisId, characterId, assetId);
      if (response.success) {
        setCurrentVersion(version);
        // 更新本地状态
        setHistory(prev => prev.map(h => ({
          ...h,
          is_current: h.id === assetId
        })));
        onVersionChange?.();
      }
    } catch (err) {
      console.error('Failed to set current version:', err);
    } finally {
      setSettingCurrent(null);
    }
  };
  
  // 删除版本
  const handleDelete = async (assetId: string) => {
    if (!confirm('确定要删除这个版本吗？此操作不可恢复。')) return;
    
    setDeleting(assetId);
    try {
      const response = await api.deleteCharacterImageVersion(analysisId, characterId, assetId, true);
      if (response.success) {
        // 重新加载历史
        await loadHistory();
        onVersionChange?.();
      }
    } catch (err) {
      console.error('Failed to delete version:', err);
    } finally {
      setDeleting(null);
    }
  };
  
  if (!isOpen) return null;
  
  return createPortal(
    <AnimatePresence>
      {isOpen && (
        <motion.div
          className="fixed inset-0 z-[100] flex items-center justify-center"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
        >
          {/* 背景遮罩 */}
          <div 
            className="absolute inset-0 bg-black/70 backdrop-blur-sm"
            onClick={onClose}
          />
          
          {/* 弹窗内容 */}
          <motion.div
            className="relative w-full max-w-4xl max-h-[85vh] mx-4 bg-slate-900/95 border border-cyan-500/30 rounded-2xl shadow-2xl overflow-hidden"
            initial={{ scale: 0.9, opacity: 0, y: 20 }}
            animate={{ scale: 1, opacity: 1, y: 0 }}
            exit={{ scale: 0.9, opacity: 0, y: 20 }}
            transition={{ type: 'spring', stiffness: 300, damping: 25 }}
          >
            {/* 头部 */}
            <div className="flex items-center justify-between px-6 py-4 border-b border-cyan-500/20">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-500/20 to-blue-600/20 border border-cyan-500/30 flex items-center justify-center">
                  <History className="w-5 h-5 text-cyan-400" />
                </div>
                <div>
                  <h2 className="text-lg font-medium text-white">图片历史版本</h2>
                  <p className="text-sm text-slate-400">{characterName} · 共 {totalVersions} 个版本</p>
                </div>
              </div>
              <button
                onClick={onClose}
                className="p-2 rounded-lg hover:bg-slate-700/50 text-slate-400 hover:text-white transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            
            {/* 内容区域 */}
            <div className="p-6 overflow-y-auto max-h-[calc(85vh-80px)]">
              {isLoading ? (
                <div className="flex items-center justify-center py-16">
                  <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
                  <span className="ml-3 text-slate-400">加载中...</span>
                </div>
              ) : error ? (
                <div className="flex flex-col items-center justify-center py-16">
                  <p className="text-red-400 mb-4">{error}</p>
                  <button
                    onClick={loadHistory}
                    className="flex items-center gap-2 px-4 py-2 bg-slate-700/50 hover:bg-slate-600/50 rounded-lg text-white transition-colors"
                  >
                    <RefreshCw className="w-4 h-4" />
                    重试
                  </button>
                </div>
              ) : history.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-16">
                  <ImageIcon className="w-16 h-16 text-slate-600 mb-4" />
                  <p className="text-slate-400">暂无图片历史记录</p>
                  <p className="text-slate-500 text-sm mt-2">生成图片后将显示在这里</p>
                </div>
              ) : (
                <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
                  {history.map((version) => (
                    <motion.div
                      key={version.id}
                      className={`relative group rounded-xl overflow-hidden border-2 transition-all ${
                        version.is_current 
                          ? 'border-cyan-500/60 bg-cyan-500/5' 
                          : 'border-slate-700/50 bg-slate-800/30 hover:border-slate-600/50'
                      }`}
                      initial={{ opacity: 0, scale: 0.9 }}
                      animate={{ opacity: 1, scale: 1 }}
                      whileHover={{ scale: 1.02 }}
                    >
                      {/* 当前版本标识 */}
                      {version.is_current && (
                        <div className="absolute top-2 left-2 z-10 flex items-center gap-1 px-2 py-1 bg-cyan-500/90 rounded-md text-xs text-white font-medium">
                          <Star className="w-3 h-3" />
                          当前
                        </div>
                      )}
                      
                      {/* 版本号 */}
                      <div className="absolute top-2 right-2 z-10 px-2 py-1 bg-black/60 backdrop-blur-sm rounded-md text-xs text-slate-300">
                        v{version.version}
                      </div>
                      
                      {/* 图片 */}
                      <div className="aspect-[3/4] bg-slate-800">
                        {version.file_path || version.file_url ? (
                          <img
                            src={convertToStaticPath(version.file_path) || version.file_url || ''}
                            alt={`版本 ${version.version}`}
                            className="w-full h-full object-cover"
                            onError={(e) => {
                              (e.target as HTMLImageElement).style.display = 'none';
                            }}
                          />
                        ) : (
                          <div className="w-full h-full flex items-center justify-center">
                            <ImageIcon className="w-12 h-12 text-slate-600" />
                          </div>
                        )}
                        
                        {/* 状态指示 */}
                        {version.status === 'generating' && (
                          <div className="absolute inset-0 bg-black/50 flex items-center justify-center">
                            <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
                          </div>
                        )}
                        {version.status === 'failed' && (
                          <div className="absolute inset-0 bg-red-900/30 flex items-center justify-center">
                            <span className="text-red-400 text-sm">生成失败</span>
                          </div>
                        )}
                      </div>
                      
                      {/* 信息区域 */}
                      <div className="p-3 space-y-2">
                        {/* 时间 */}
                        <div className="flex items-center gap-1.5 text-xs text-slate-400">
                          <Clock className="w-3 h-3" />
                          {formatDate(version.created_at)}
                        </div>
                        
                        {/* 模型 */}
                        {version.model_id && (
                          <div className="flex items-center gap-1.5 text-xs text-slate-500">
                            <Wand2 className="w-3 h-3" />
                            <span className="truncate">{version.model_id.split('/').pop()}</span>
                          </div>
                        )}
                        
                        {/* 操作按钮 */}
                        <div className="flex gap-2 pt-2">
                          {!version.is_current && version.status === 'completed' && (
                            <button
                              onClick={() => handleSetCurrent(version.id, version.version)}
                              disabled={settingCurrent === version.id}
                              className="flex-1 flex items-center justify-center gap-1.5 py-1.5 bg-cyan-600/20 hover:bg-cyan-600/40 border border-cyan-500/30 rounded-lg text-xs text-cyan-300 transition-colors disabled:opacity-50"
                            >
                              {settingCurrent === version.id ? (
                                <Loader2 className="w-3 h-3 animate-spin" />
                              ) : (
                                <Check className="w-3 h-3" />
                              )}
                              设为当前
                            </button>
                          )}
                          
                          <button
                            onClick={() => handleDelete(version.id)}
                            disabled={deleting === version.id}
                            className="flex items-center justify-center gap-1.5 px-3 py-1.5 bg-red-600/20 hover:bg-red-600/40 border border-red-500/30 rounded-lg text-xs text-red-300 transition-colors disabled:opacity-50"
                          >
                            {deleting === version.id ? (
                              <Loader2 className="w-3 h-3 animate-spin" />
                            ) : (
                              <Trash2 className="w-3 h-3" />
                            )}
                          </button>
                        </div>
                      </div>
                    </motion.div>
                  ))}
                </div>
              )}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
}

