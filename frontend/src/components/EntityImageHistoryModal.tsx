/**
 * 实体图片历史弹窗组件（通用版本）
 * 
 * 支持角色、场景、道具、分镜四种实体类型
 * 展示所有图片生成历史版本，支持查看、设置为当前版本
 */
import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  X, 
  History, 
  Check, 
  Loader2,
  Image as ImageIcon,
  Clock,
  Wand2,
  Star,
  RefreshCw,
  User,
  MapPin,
  Package,
  Film,
} from 'lucide-react';
import { api } from '@/services/api';
import type { EntityImageHistoryItem } from '@/types/novelAnalyzer';

// 实体类型配置
const ENTITY_CONFIG = {
  character: {
    label: '角色',
    icon: User,
    color: 'cyan',
    aspectRatio: 'aspect-[3/4]',
  },
  scene: {
    label: '场景',
    icon: MapPin,
    color: 'purple',
    aspectRatio: 'aspect-video',
  },
  prop: {
    label: '道具',
    icon: Package,
    color: 'amber',
    aspectRatio: 'aspect-square',
  },
  shot: {
    label: '分镜',
    icon: Film,
    color: 'pink',
    aspectRatio: 'aspect-video',
  },
};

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

interface EntityImageHistoryModalProps {
  isOpen: boolean;
  onClose: () => void;
  analysisId: string;
  entityType: 'character' | 'scene' | 'prop' | 'shot';
  entityId: number;
  entityName: string;
  onVersionChange?: () => void;  // 版本变化时的回调，用于刷新列表
}

export default function EntityImageHistoryModal({
  isOpen,
  onClose,
  analysisId,
  entityType,
  entityId,
  entityName,
  onVersionChange
}: EntityImageHistoryModalProps) {
  const [isLoading, setIsLoading] = useState(true);
  const [history, setHistory] = useState<EntityImageHistoryItem[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [currentCount, setCurrentCount] = useState(0);
  const [completedCount, setCompletedCount] = useState(0);
  const [error, setError] = useState<string>('');
  
  // 操作状态
  const [settingCurrent, setSettingCurrent] = useState<string | null>(null);
  
  // 获取实体配置
  const config = ENTITY_CONFIG[entityType];
  const IconComponent = config.icon;
  
  // 加载历史数据
  const loadHistory = async () => {
    if (!analysisId || !entityId) return;
    
    setIsLoading(true);
    setError('');
    
    try {
      const response = await api.getEntityImageHistory(analysisId, entityType, entityId);
      if (response.success) {
        setHistory(response.images);
        setTotalCount(response.total);
        setCurrentCount(response.current_count);
        setCompletedCount(response.completed_count);
      } else {
        setError('加载历史失败');
      }
    } catch (err) {
      setError('加载历史失败');
      console.error('Failed to load entity image history:', err);
    } finally {
      setIsLoading(false);
    }
  };
  
  useEffect(() => {
    if (isOpen) {
      loadHistory();
    }
  }, [isOpen, analysisId, entityType, entityId]);
  
  // 设置版本为当前
  const handleSetCurrent = async (assetId: string) => {
    setSettingCurrent(assetId);
    try {
      const response = await api.setEntityImageCurrent(analysisId, entityType, entityId, assetId);
      if (response.success) {
        // 更新本地状态
        setHistory(prev => prev.map(h => ({
          ...h,
          is_current: h.asset_id === assetId
        })));
        setCurrentCount(1);
        onVersionChange?.();
      }
    } catch (err) {
      console.error('Failed to set current version:', err);
    } finally {
      setSettingCurrent(null);
    }
  };
  
  if (!isOpen) return null;
  
  // 颜色样式
  const colorStyles = {
    cyan: {
      bg: 'from-cyan-500/20 to-blue-600/20',
      border: 'border-cyan-500/30',
      text: 'text-cyan-400',
      badge: 'bg-cyan-500/90',
      button: 'bg-cyan-600/20 hover:bg-cyan-600/40 border-cyan-500/30 text-cyan-300',
    },
    purple: {
      bg: 'from-purple-500/20 to-pink-600/20',
      border: 'border-purple-500/30',
      text: 'text-purple-400',
      badge: 'bg-purple-500/90',
      button: 'bg-purple-600/20 hover:bg-purple-600/40 border-purple-500/30 text-purple-300',
    },
    amber: {
      bg: 'from-amber-500/20 to-orange-600/20',
      border: 'border-amber-500/30',
      text: 'text-amber-400',
      badge: 'bg-amber-500/90',
      button: 'bg-amber-600/20 hover:bg-amber-600/40 border-amber-500/30 text-amber-300',
    },
    pink: {
      bg: 'from-pink-500/20 to-rose-600/20',
      border: 'border-pink-500/30',
      text: 'text-pink-400',
      badge: 'bg-pink-500/90',
      button: 'bg-pink-600/20 hover:bg-pink-600/40 border-pink-500/30 text-pink-300',
    },
  };
  
  const colors = colorStyles[config.color as keyof typeof colorStyles];
  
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
            className={`relative w-full max-w-4xl max-h-[85vh] mx-4 bg-slate-900/95 border ${colors.border} rounded-2xl shadow-2xl overflow-hidden`}
            initial={{ scale: 0.9, opacity: 0, y: 20 }}
            animate={{ scale: 1, opacity: 1, y: 0 }}
            exit={{ scale: 0.9, opacity: 0, y: 20 }}
            transition={{ type: 'spring', stiffness: 300, damping: 25 }}
          >
            {/* 头部 */}
            <div className={`flex items-center justify-between px-6 py-4 border-b ${colors.border.replace('border-', 'border-')}/20`}>
              <div className="flex items-center gap-3">
                <div className={`w-10 h-10 rounded-xl bg-gradient-to-br ${colors.bg} border ${colors.border} flex items-center justify-center`}>
                  <History className={`w-5 h-5 ${colors.text}`} />
                </div>
                <div>
                  <h2 className="text-lg font-medium text-white">{config.label}图片历史</h2>
                  <p className="text-sm text-slate-400">{entityName} · 共 {totalCount} 个版本</p>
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
                  <Loader2 className={`w-8 h-8 ${colors.text} animate-spin`} />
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
                <div className={`grid ${entityType === 'character' ? 'grid-cols-2 md:grid-cols-3' : 'grid-cols-1 md:grid-cols-2 lg:grid-cols-3'} gap-4`}>
                  {history.map((item, index) => (
                    <motion.div
                      key={item.asset_id}
                      className={`relative group rounded-xl overflow-hidden border-2 transition-all ${
                        item.is_current 
                          ? `${colors.border.replace('30', '60')} bg-${config.color}-500/5` 
                          : 'border-slate-700/50 bg-slate-800/30 hover:border-slate-600/50'
                      }`}
                      initial={{ opacity: 0, scale: 0.9 }}
                      animate={{ opacity: 1, scale: 1 }}
                      whileHover={{ scale: 1.02 }}
                    >
                      {/* 当前版本标识 */}
                      {item.is_current && (
                        <div className={`absolute top-2 left-2 z-10 flex items-center gap-1 px-2 py-1 ${colors.badge} rounded-md text-xs text-white font-medium`}>
                          <Star className="w-3 h-3" />
                          当前
                        </div>
                      )}
                      
                      {/* 版本号 */}
                      <div className="absolute top-2 right-2 z-10 px-2 py-1 bg-black/60 backdrop-blur-sm rounded-md text-xs text-slate-300">
                        #{index + 1}
                      </div>
                      
                      {/* 图片 */}
                      <div className={`${config.aspectRatio} bg-slate-800`}>
                        {item.file_path || item.file_url ? (
                          <img
                            src={convertToStaticPath(item.file_path) || item.file_url || ''}
                            alt={`版本 ${index + 1}`}
                            className="w-full h-full object-cover"
                            onError={(e) => {
                              (e.target as HTMLImageElement).style.display = 'none';
                            }}
                          />
                        ) : (
                          <div className="w-full h-full flex items-center justify-center">
                            <IconComponent className="w-12 h-12 text-slate-600" />
                          </div>
                        )}
                        
                        {/* 状态指示 */}
                        {item.status === 'generating' && (
                          <div className="absolute inset-0 bg-black/50 flex items-center justify-center">
                            <Loader2 className={`w-8 h-8 ${colors.text} animate-spin`} />
                          </div>
                        )}
                        {item.status === 'failed' && (
                          <div className="absolute inset-0 bg-red-900/30 flex items-center justify-center">
                            <span className="text-red-400 text-sm">生成失败</span>
                          </div>
                        )}
                        {item.status === 'pending' && (
                          <div className="absolute inset-0 bg-slate-900/50 flex items-center justify-center">
                            <span className="text-slate-400 text-sm">等待生成</span>
                          </div>
                        )}
                      </div>
                      
                      {/* 信息区域 */}
                      <div className="p-3 space-y-2">
                        {/* 视角类型 */}
                        {item.view_type && (
                          <div className="flex items-center gap-1.5 text-xs text-slate-400">
                            <IconComponent className="w-3 h-3" />
                            <span className="capitalize">{item.view_type}</span>
                          </div>
                        )}
                        
                        {/* 时间 */}
                        <div className="flex items-center gap-1.5 text-xs text-slate-400">
                          <Clock className="w-3 h-3" />
                          {formatDate(item.created_at)}
                        </div>
                        
                        {/* 模型 */}
                        {item.model_id && (
                          <div className="flex items-center gap-1.5 text-xs text-slate-500">
                            <Wand2 className="w-3 h-3" />
                            <span className="truncate">{item.model_id.split('/').pop()}</span>
                          </div>
                        )}
                        
                        {/* 操作按钮 */}
                        <div className="flex gap-2 pt-2">
                          {!item.is_current && item.status === 'completed' && (
                            <button
                              onClick={() => handleSetCurrent(item.asset_id)}
                              disabled={settingCurrent === item.asset_id}
                              className={`flex-1 flex items-center justify-center gap-1.5 py-1.5 ${colors.button} border rounded-lg text-xs transition-colors disabled:opacity-50`}
                            >
                              {settingCurrent === item.asset_id ? (
                                <Loader2 className="w-3 h-3 animate-spin" />
                              ) : (
                                <Check className="w-3 h-3" />
                              )}
                              设为当前
                            </button>
                          )}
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

