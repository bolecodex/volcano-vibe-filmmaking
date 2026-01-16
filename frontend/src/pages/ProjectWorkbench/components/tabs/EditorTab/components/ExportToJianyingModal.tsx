/**
 * ExportToJianyingModal - 导出到剪映弹窗
 * 
 * 功能：
 * - 检查剪映路径配置
 * - 执行导出操作
 * - 显示导出结果
 */

import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, FolderOpen, Check, AlertCircle, Loader2, Search } from 'lucide-react';
import { jianyingDraftApi, JianyingPathInfo } from '../services/jianyingDraftApi';

interface ExportToJianyingModalProps {
  isOpen: boolean;
  onClose: () => void;
  projectId: string;
  projectName: string;
  shotAssets?: Array<{
    asset_id: string;
    shot_id: number;
    scene_id: number;
    shot_number: number;
    asset_type: 'image' | 'video';
    file_url: string | null;
    file_path: string | null;
    thumbnail_url: string | null;
    duration_seconds: number | null;
    is_current: boolean;
  }>;
}

type ExportState = 'checking' | 'config' | 'exporting' | 'success' | 'error';

export default function ExportToJianyingModal({
  isOpen,
  onClose,
  projectId,
  projectName,
  shotAssets,
}: ExportToJianyingModalProps) {
  const [state, setState] = useState<ExportState>('checking');
  const [pathInfo, setPathInfo] = useState<JianyingPathInfo | null>(null);
  const [jianyingPath, setJianyingPath] = useState('');
  const [exportedPath, setExportedPath] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const [detecting, setDetecting] = useState(false);
  const [draftId, setDraftId] = useState('');
  const [exportStep, setExportStep] = useState<'preparing' | 'copying' | 'writing'>('preparing');
  const [materialTotal, setMaterialTotal] = useState<number | null>(null);
  const exportTimerRef = React.useRef<number[]>([]);

  // 检查剪映路径配置
  useEffect(() => {
    let mounted = true;
    
    if (isOpen) {
      // 重置状态
      setState('checking');
      setErrorMessage('');
      
      const doCheck = async () => {
        try {
          await checkJianyingPath();
        } catch (err) {
          if (mounted) {
            console.error('检查剪映路径失败:', err);
            setState('config');
          }
        }
      };
      
      doCheck();
    }
    
    return () => {
      mounted = false;
    };
  }, [isOpen, projectId, projectName]);

  const checkJianyingPath = async () => {
    setState('checking');
    try {
      // 1. 首先创建/加载草稿
      const draftResponse = await jianyingDraftApi.loadOrCreateDraft(
        projectId,
        projectName,
        shotAssets?.map(asset => ({
          asset_id: asset.asset_id,
          shot_id: asset.shot_id,
          scene_id: asset.scene_id,
          shot_number: asset.shot_number,
          asset_type: asset.asset_type,
          file_url: asset.file_url,
          file_path: asset.file_path,
          thumbnail_url: asset.thumbnail_url,
          duration_seconds: asset.duration_seconds,
          is_current: asset.is_current,
          created_at: asset.created_at,
        })),
      );
      
      if (!draftResponse.success || !draftResponse.data) {
        setErrorMessage(draftResponse.message || '创建草稿失败');
        setState('error');
        return;
      }
      
      setDraftId(draftResponse.data.draft_id);
      
      // 2. 检查剪映路径
      const info = await jianyingDraftApi.getJianyingPath();
      setPathInfo(info);
      setJianyingPath(info.path);
      
      if (info.path && info.exists && info.is_writable) {
        // 路径有效，直接开始导出
        handleExportWithDraftId(draftResponse.data.draft_id, info.path);
      } else {
        // 路径无效，显示配置界面
        setState('config');
      }
    } catch (err) {
      console.error('检查剪映路径失败:', err);
      setState('config');
    }
  };

  // 自动检测路径
  const handleDetect = async () => {
    setDetecting(true);
    try {
      const result = await jianyingDraftApi.detectJianyingPath();
      if (result.found) {
        setJianyingPath(result.path);
        setPathInfo({
          path: result.path,
          exists: true,
          is_writable: true,
          source: 'detected',
          message: '已自动检测到剪映草稿目录',
        });
      } else {
        setErrorMessage(result.message);
      }
    } catch (err) {
      setErrorMessage('检测失败');
    } finally {
      setDetecting(false);
    }
  };

  // 选择文件夹
  const handleSelectFolder = async () => {
    try {
      const folderPath = await window.electron.file.openFolder();
      if (folderPath) {
        setJianyingPath(folderPath);
        setPathInfo({
          path: folderPath,
          exists: true,
          is_writable: true,
          source: 'user',
          message: '路径已选择',
        });
        setErrorMessage('');
      }
    } catch (err) {
      console.error('选择文件夹失败:', err);
    }
  };

  // 执行导出（使用内部 draftId）
  const handleExportWithDraftId = async (exportDraftId: string, targetPath?: string) => {
    setState('exporting');
    setErrorMessage('');
    setExportStep('preparing');
    setMaterialTotal(null);
    
    // 预设阶段提示
    exportTimerRef.current.forEach(id => window.clearTimeout(id));
    exportTimerRef.current = [
      window.setTimeout(() => setExportStep('copying'), 400),
      window.setTimeout(() => setExportStep('writing'), 1400),
    ];
    
    try {
      // 如果有新路径，先保存配置
      if (targetPath && targetPath !== pathInfo?.path) {
        await jianyingDraftApi.setJianyingPath(targetPath);
      }
      
      const result = await jianyingDraftApi.exportToJianying(exportDraftId, targetPath || jianyingPath);
      
      if (result.success) {
        setExportedPath(result.path);
        if (result.validation_report?.total !== undefined) {
          setMaterialTotal(result.validation_report.total);
        }
        setState('success');
      } else {
        setErrorMessage(result.message);
        setState('error');
      }
    } catch (err) {
      console.error('导出失败:', err);
      setErrorMessage('导出失败，请检查网络连接');
      setState('error');
    } finally {
      exportTimerRef.current.forEach(id => window.clearTimeout(id));
      exportTimerRef.current = [];
    }
  };

  // 执行导出（使用 state 中的 draftId）
  const handleExport = async (targetPath?: string) => {
    if (!draftId) {
      setErrorMessage('草稿未创建，请重试');
      setState('error');
      return;
    }
    await handleExportWithDraftId(draftId, targetPath);
  };

  // 关闭弹窗
  const handleClose = () => {
    setState('checking');
    setErrorMessage('');
    setExportedPath('');
    setMaterialTotal(null);
    setExportStep('preparing');
    onClose();
  };

  if (!isOpen) return null;

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm"
        onClick={handleClose}
      >
        <motion.div
          initial={{ scale: 0.95, opacity: 0, y: 10 }}
          animate={{ scale: 1, opacity: 1, y: 0 }}
          exit={{ scale: 0.95, opacity: 0, y: 10 }}
          transition={{ type: 'spring', duration: 0.3 }}
          onClick={(e) => e.stopPropagation()}
          className="w-full max-w-md bg-[#1e1e22] rounded-xl shadow-2xl overflow-hidden"
        >
          {/* 标题栏 */}
          <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.06]">
            <h2 className="text-base font-medium text-white">导出到剪映</h2>
            <button
              onClick={handleClose}
              className="p-1.5 text-gray-500 hover:text-white hover:bg-white/[0.06] rounded-lg transition-all"
            >
              <X size={18} />
            </button>
          </div>

          {/* 内容区 */}
          <div className="p-5 min-h-[200px]">
            {/* 检查中 */}
            {state === 'checking' && (
              <div className="flex flex-col items-center justify-center py-8">
                <Loader2 size={32} className="text-[#2dd4bf] animate-spin" />
                <p className="mt-4 text-gray-400 text-sm">检查剪映配置...</p>
              </div>
            )}

            {/* 配置路径 */}
            {state === 'config' && (
              <div className="space-y-4">
                <div className="text-center">
                  <AlertCircle size={32} className="text-yellow-400 mx-auto" />
                  <p className="mt-3 text-white text-sm">请配置剪映草稿路径</p>
                  <p className="mt-1 text-gray-500 text-xs">
                    选择剪映存储草稿的位置
                  </p>
                </div>

                <div className="space-y-2">
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={jianyingPath}
                      onChange={(e) => setJianyingPath(e.target.value)}
                      className="flex-1 px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                 text-sm text-gray-200 placeholder-gray-500
                                 focus:outline-none focus:border-[#2dd4bf]/50 transition-all"
                      placeholder="~/Movies/JianyingPro Drafts"
                    />
                    <button
                      onClick={handleDetect}
                      disabled={detecting}
                      className="px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                 text-gray-400 hover:text-white hover:border-[#2dd4bf]/50 transition-all
                                 disabled:opacity-50"
                      title="自动检测"
                    >
                      {detecting ? (
                        <Loader2 size={16} className="animate-spin" />
                      ) : (
                        <Search size={16} />
                      )}
                    </button>
                    <button
                      onClick={handleSelectFolder}
                      className="px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-md 
                                 text-gray-400 hover:text-white hover:border-[#2dd4bf]/50 transition-all"
                      title="选择文件夹"
                    >
                      <FolderOpen size={16} />
                    </button>
                  </div>

                  {pathInfo && (
                    <p className={`text-xs ${
                      pathInfo.exists ? 'text-green-400' : 'text-yellow-400'
                    }`}>
                      {pathInfo.message}
                    </p>
                  )}

                  {errorMessage && (
                    <p className="text-xs text-red-400">{errorMessage}</p>
                  )}
                </div>

                <div className="p-3 bg-[#2a2a2e] rounded-lg">
                  <p className="text-xs text-gray-500">
                    💡 macOS 默认位置: ~/Movies/JianyingPro Drafts
                  </p>
                </div>
              </div>
            )}

            {/* 导出中 */}
            {state === 'exporting' && (
              <div className="space-y-5 py-4">
                <div className="flex items-center gap-3">
                  <Loader2 size={28} className="text-[#2dd4bf] animate-spin" />
                  <div>
                    <p className="text-white text-sm font-medium">剪映草稿生成中...</p>
                    <p className="text-gray-500 text-xs">请勿关闭窗口</p>
                  </div>
                </div>
                
                <div className="h-2 rounded-full bg-white/10 overflow-hidden">
                  <div className="h-full w-2/3 bg-[#2dd4bf] animate-pulse" />
                </div>
                
                <div className="space-y-2 text-xs text-gray-400">
                  <div className={`flex items-center gap-2 ${exportStep === 'preparing' ? 'text-white' : ''}`}>
                    <span className="w-1.5 h-1.5 rounded-full bg-white/40" />
                    <span>检查素材完整性</span>
                  </div>
                  <div className={`flex items-center gap-2 ${exportStep === 'copying' ? 'text-white' : ''}`}>
                    <span className="w-1.5 h-1.5 rounded-full bg-white/40" />
                    <span>
                      复制素材
                      {materialTotal !== null ? `（共 ${materialTotal} 个）` : ''}
                    </span>
                  </div>
                  <div className={`flex items-center gap-2 ${exportStep === 'writing' ? 'text-white' : ''}`}>
                    <span className="w-1.5 h-1.5 rounded-full bg-white/40" />
                    <span>写入剪映草稿</span>
                  </div>
                </div>
              </div>
            )}

            {/* 导出成功 */}
            {state === 'success' && (
              <div className="space-y-4">
                <div className="text-center">
                  <Check size={48} className="text-green-400 mx-auto" />
                  <p className="mt-4 text-white text-base font-medium">导出成功!</p>
                  <p className="mt-2 text-gray-400 text-sm">
                    草稿「{projectName}」已导出到剪映
                  </p>
                </div>
              </div>
            )}

            {/* 导出失败 */}
            {state === 'error' && (
              <div className="space-y-4">
                <div className="text-center">
                  <AlertCircle size={32} className="text-red-400 mx-auto" />
                  <p className="mt-3 text-white text-sm">导出失败</p>
                  <p className="mt-1 text-red-400 text-xs">{errorMessage}</p>
                </div>
              </div>
            )}
          </div>

          {/* 底部按钮 */}
          <div className="flex gap-3 px-5 py-4 border-t border-white/[0.06]">
            {state === 'config' && (
              <>
                <button
                  onClick={handleClose}
                  className="flex-1 py-2.5 bg-[#2a2a2e] hover:bg-[#333338] 
                            border border-white/[0.08] hover:border-white/[0.12]
                            text-sm text-gray-300 rounded-md transition-all"
                >
                  取消
                </button>
                <button
                  onClick={() => handleExport(jianyingPath)}
                  disabled={!jianyingPath}
                  className="flex-1 py-2.5 bg-[#2dd4bf] hover:bg-[#14b8a6]
                            text-sm text-black font-medium rounded-md transition-all
                            disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  导出
                </button>
              </>
            )}

            {state === 'success' && (
              <button
                onClick={handleClose}
                className="w-full py-2.5 bg-[#2dd4bf] hover:bg-[#14b8a6]
                          text-sm text-black font-medium rounded-md transition-all"
              >
                完成
              </button>
            )}

            {state === 'error' && (
              <>
                <button
                  onClick={() => setState('config')}
                  className="flex-1 py-2.5 bg-[#2a2a2e] hover:bg-[#333338] 
                            border border-white/[0.08] hover:border-white/[0.12]
                            text-sm text-gray-300 rounded-md transition-all"
                >
                  重新配置
                </button>
                <button
                  onClick={handleClose}
                  className="flex-1 py-2.5 bg-[#2dd4bf] hover:bg-[#14b8a6]
                            text-sm text-black font-medium rounded-md transition-all"
                >
                  关闭
                </button>
              </>
            )}
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
