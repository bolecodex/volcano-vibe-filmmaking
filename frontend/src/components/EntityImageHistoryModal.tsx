/**
 * 实体图片历史弹窗组件（精简版）
 * 
 * 展示所有图片生成历史版本，支持设置为当前版本
 */
import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { X, History, Check, Loader2, Star } from 'lucide-react';
import { api } from '@/services/api';
import type { EntityImageHistoryItem } from '@/types/novelAnalyzer';

// 将本地路径转换为静态服务路径
const convertToStaticPath = (path: string | null | undefined): string | null => {
  if (!path) return null;
  if (path.startsWith('http://') || path.startsWith('https://')) return path;
  const outputMatch = path.match(/output[/\\](.+)$/);
  if (outputMatch) {
    return `http://127.0.0.1:8765/static/output/${outputMatch[1].replace(/\\/g, '/')}`;
  }
  return null;
};

interface EntityImageHistoryModalProps {
  isOpen: boolean;
  onClose: () => void;
  analysisId: string;
  entityType: 'character' | 'scene' | 'prop' | 'shot';
  entityId: number;
  entityName: string;
  viewType?: string;  // 可选：主图='wide'，角度图='angle_0'等
  onVersionChange?: () => void;
}

export default function EntityImageHistoryModal({
  isOpen,
  onClose,
  analysisId,
  entityType,
  entityId,
  entityName,
  viewType,
  onVersionChange
}: EntityImageHistoryModalProps) {
  const [isLoading, setIsLoading] = useState(true);
  const [history, setHistory] = useState<EntityImageHistoryItem[]>([]);
  const [settingCurrent, setSettingCurrent] = useState<string | null>(null);
  
  // 加载历史数据
  const loadHistory = async () => {
    if (!analysisId || !entityId) return;
    
    setIsLoading(true);
    
    try {
      const response = await api.getEntityImageHistory(analysisId, entityType, entityId, {
        view_type: viewType,  // 传递视图类型参数
      });
      if (response.success) {
        setHistory(response.images.filter(img => img.status === 'completed'));
      }
    } catch (err) {
      console.error('Failed to load entity image history:', err);
    } finally {
      setIsLoading(false);
    }
  };
  
  useEffect(() => {
    if (isOpen) {
      loadHistory();
    }
  }, [isOpen, analysisId, entityType, entityId, viewType]);
  
  // 设置版本为当前
  const handleSetCurrent = async (assetId: string) => {
    setSettingCurrent(assetId);
    try {
      const response = await api.setEntityImageCurrent(analysisId, entityType, entityId, assetId);
      if (response.success) {
        setHistory(prev => prev.map(h => ({
          ...h,
          is_current: h.asset_id === assetId
        })));
        onVersionChange?.();
      }
    } catch (err) {
      console.error('Failed to set current version:', err);
    } finally {
      setSettingCurrent(null);
    }
  };
  
  if (!isOpen) return null;
  
  // 根据实体类型设置宽高比
  const aspectRatio = entityType === 'character' ? 'aspect-[3/4]' : 'aspect-video';
  const gridCols = entityType === 'character' ? 'grid-cols-3 md:grid-cols-4' : 'grid-cols-2 md:grid-cols-3';
  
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
            className="absolute inset-0 bg-black/80"
            onClick={onClose}
          />
          
          {/* 弹窗内容 */}
          <motion.div
            className="relative w-full max-w-3xl max-h-[80vh] mx-4 bg-slate-900 border border-white/10 rounded-xl shadow-2xl overflow-hidden"
            initial={{ scale: 0.95, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.95, opacity: 0 }}
            transition={{ duration: 0.15 }}
          >
            {/* 头部 */}
            <div className="flex items-center justify-between px-5 py-4 border-b border-white/10">
              <div className="flex items-center gap-2.5">
                <History className="w-5 h-5 text-violet-400" />
                <div>
                  <span className="text-white font-medium">{entityName}</span>
                  <span className="text-white/40 text-sm ml-2">· {history.length} 个版本</span>
                </div>
              </div>
              <button
                onClick={onClose}
                className="p-1.5 rounded-lg hover:bg-white/10 text-white/40 hover:text-white transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            
            {/* 内容区域 */}
            <div className="p-4 overflow-y-auto max-h-[calc(80vh-64px)]">
              {isLoading ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="w-6 h-6 text-violet-400 animate-spin" />
                </div>
              ) : history.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-12">
                  <p className="text-white/40 text-sm">暂无历史记录</p>
                </div>
              ) : (
                <div className={`grid ${gridCols} gap-3`}>
                  {history.map((item) => (
                    <motion.div
                      key={item.asset_id}
                      className={`relative group rounded-lg overflow-hidden cursor-pointer border-2 transition-all ${
                        item.is_current 
                          ? 'border-violet-500' 
                          : 'border-transparent hover:border-white/20'
                      }`}
                      whileHover={{ scale: 1.02 }}
                      onClick={() => !item.is_current && handleSetCurrent(item.asset_id)}
                    >
                      {/* 当前版本标识 */}
                      {item.is_current && (
                        <div className="absolute top-1.5 left-1.5 z-10 flex items-center gap-1 px-1.5 py-0.5 bg-violet-500 rounded text-[10px] text-white font-medium">
                          <Star className="w-2.5 h-2.5 fill-current" />
                          当前
                        </div>
                      )}
                      
                      {/* 图片 */}
                      <div className={`${aspectRatio} bg-slate-800`}>
                        {(item.file_path || item.file_url) && (
                          <img
                            src={convertToStaticPath(item.file_path) || item.file_url || ''}
                            alt="版本"
                            className="w-full h-full object-cover"
                          />
                        )}
                      </div>
                      
                      {/* 设为当前的悬浮层 */}
                      {!item.is_current && (
                        <div className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                          {settingCurrent === item.asset_id ? (
                            <Loader2 className="w-5 h-5 text-white animate-spin" />
                          ) : (
                            <div className="flex items-center gap-1.5 text-white text-xs">
                              <Check className="w-4 h-4" />
                              设为当前
                            </div>
                          )}
                        </div>
                      )}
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
