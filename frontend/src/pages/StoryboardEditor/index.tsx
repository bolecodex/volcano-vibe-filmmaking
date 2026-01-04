/**
 * 分镜头编辑器页面
 * 
 * 三栏布局：
 * - 左侧：对话改图功能
 * - 中间：图片预览和历史版本
 * - 底部：所有镜头列表
 */
import React, { useState, useEffect, useCallback, useRef } from 'react';
import { createPortal } from 'react-dom';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowLeft,
  Camera,
  Loader2,
  RefreshCw,
  XCircle,
  Sparkles,
  Clapperboard,
  Send,
  Image as ImageIcon,
  History,
  Trash2,
  Check,
  Play,
  MessageCircle,
  User,
  Clock,
  ChevronLeft,
  ChevronRight,
  Wand2,
  Palette,
  Video,
  MoreVertical,
  Star,
  Info,
  Zap,
  Layers,
  X,
  CheckCircle2,
  AlertCircle,
} from 'lucide-react';
import { api } from '@/services/api';
import type {
  StoryboardSceneDetail,
  StoryboardShotDetail,
  ImageGenConversationMessage,
  ShotImageVersion,
  BatchShotImageGenerateResponse,
  BatchShotImageTaskResponse,
  ImageModelInfo,
} from '@/types/novelAnalyzer';
import { loadImageGenSettings, saveImageGenSettings } from '@/utils/imageGenSettings';

// ========== 批量生成任务持久化存储 ==========
const BATCH_TASK_STORAGE_KEY = 'storyboard_batch_task';

interface StoredBatchTask {
  taskId: string;
  analysisId: string;
  total: number;
  startedAt: string;
}

function getStoredBatchTask(analysisId: string): StoredBatchTask | null {
  try {
    const data = localStorage.getItem(BATCH_TASK_STORAGE_KEY);
    if (!data) return null;
    const task = JSON.parse(data) as StoredBatchTask;
    // 只返回当前 analysisId 的任务
    return task.analysisId === analysisId ? task : null;
  } catch {
    return null;
  }
}

function storeBatchTask(task: StoredBatchTask): void {
  localStorage.setItem(BATCH_TASK_STORAGE_KEY, JSON.stringify(task));
}

function clearBatchTask(): void {
  localStorage.removeItem(BATCH_TASK_STORAGE_KEY);
}

// 将本地绝对路径转换为后端静态文件服务路径
const convertToStaticPath = (path: string | null | undefined): string | null => {
  if (!path) return null;
  // 如果已经是 HTTP URL，直接返回
  if (path.startsWith('http://') || path.startsWith('https://')) {
    return path;
  }
  const outputMatch = path.match(/output[/\\](.+)$/);
  if (outputMatch) {
    return `http://127.0.0.1:8765/static/output/${outputMatch[1].replace(/\\/g, '/')}`;
  }
  return null;
};

// 获取可显示的图片 URL（优先本地路径，然后远程 URL）
const getDisplayImageUrl = (imagePath?: string | null, imageUrl?: string | null): string | null => {
  // 优先尝试本地路径
  if (imagePath) {
    const staticPath = convertToStaticPath(imagePath);
    if (staticPath) return staticPath;
  }
  // 回退到远程 URL
  return imageUrl || null;
};

export default function StoryboardEditorPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const analysisId = searchParams.get('id');

  // 数据状态
  const [scenes, setScenes] = useState<StoryboardSceneDetail[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string>('');

  // 当前选中的镜头
  const [selectedShot, setSelectedShot] = useState<{
    scene: StoryboardSceneDetail;
    shot: StoryboardShotDetail;
  } | null>(null);

  // 会话状态
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [conversationHistory, setConversationHistory] = useState<ImageGenConversationMessage[]>([]);
  const [isStartingSession, setIsStartingSession] = useState(false);
  const [sessionError, setSessionError] = useState<string | null>(null);

  // 对话输入
  const [chatInput, setChatInput] = useState('');
  const [isSending, setIsSending] = useState(false);
  const chatContainerRef = useRef<HTMLDivElement>(null);

  // 图片历史
  const [imageHistory, setImageHistory] = useState<ShotImageVersion[]>([]);
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  const [selectedVersion, setSelectedVersion] = useState<number | null>(null);

  // 批量生成状态
  const [isBatchGenerating, setIsBatchGenerating] = useState(false);
  const [batchProgress, setBatchProgress] = useState<{
    total: number;
    completed: number;
    success: number;
    failed: number;
    currentStep?: string;
  } | null>(null);
  const [batchResult, setBatchResult] = useState<{
    success: boolean;
    message: string;
    total: number;
    success_count: number;
    failed_count: number;
    results?: Array<{
      shot_id: string;
      success: boolean;
      error?: string;
    }>;
  } | null>(null);
  const [showBatchModal, setShowBatchModal] = useState(false);
  const batchEventSourceRef = useRef<EventSource | null>(null);
  
  // 场景信息展开面板状态
  const [showSceneInfo, setShowSceneInfo] = useState(false);
  
  // 右侧面板Tab状态
  const [rightPanelTab, setRightPanelTab] = useState<'detail' | 'history'>('detail');
  
  // 图像生成模型选项状态
  const [imageModels, setImageModels] = useState<ImageModelInfo[]>([]);
  // 从本地存储加载初始设置
  const savedSettings = loadImageGenSettings();
  const [selectedModel, setSelectedModel] = useState<string>(savedSettings.model);
  const [selectedSize, setSelectedSize] = useState<'2K' | '4K'>(savedSettings.size);
  const [selectedAspectRatio, setSelectedAspectRatio] = useState<'16:9' | '9:16' | '1:1' | '4:3' | '3:4'>(
    savedSettings.aspectRatio || '16:9'
  );
  const [showGenOptions, setShowGenOptions] = useState(false);
  const optionsButtonRef = useRef<HTMLButtonElement>(null);
  const [optionsPosition, setOptionsPosition] = useState({ top: 0, right: 0 });

  // 加载分镜数据
  const loadStoryboard = useCallback(async () => {
    if (!analysisId) {
      setError('缺少分析ID');
      setIsLoading(false);
      return;
    }

    try {
      setIsLoading(true);
      const response = await api.getStoryboardList(analysisId);

      if (response.success && response.data) {
        setScenes(response.data.scenes || []);
        // 自动选择第一个镜头
        if (response.data.scenes.length > 0 && response.data.scenes[0].shots.length > 0) {
          setSelectedShot({
            scene: response.data.scenes[0],
            shot: response.data.scenes[0].shots[0],
          });
        }
      } else {
        setError(response.message || '加载失败');
      }
    } catch (err) {
      console.error('Failed to load storyboard:', err);
      setError((err as Error).message || '加载失败');
    } finally {
      setIsLoading(false);
    }
  }, [analysisId]);

  useEffect(() => {
    loadStoryboard();
  }, [loadStoryboard]);
  
  // 加载可用图像模型列表
  useEffect(() => {
    const loadImageModels = async () => {
      try {
        const response = await api.getImageModels();
        if (response.success && response.models) {
          setImageModels(response.models);
          // 如果本地存储的设置不在可用模型中，则使用默认模型
          const savedSettings = loadImageGenSettings();
          const modelExists = response.models.some(m => m.id === savedSettings.model);
          if (!modelExists && response.default_model) {
            setSelectedModel(response.default_model);
            saveImageGenSettings({ model: response.default_model });
          }
        }
      } catch (err) {
        console.error('Failed to load image models:', err);
      }
    };
    loadImageModels();
  }, []);

  // 保存设置到本地存储
  useEffect(() => {
    saveImageGenSettings({
      model: selectedModel,
      size: selectedSize,
      aspectRatio: selectedAspectRatio,
    });
  }, [selectedModel, selectedSize, selectedAspectRatio]);
  
  // 点击外部关闭选项面板
  useEffect(() => {
    if (!showGenOptions) return;
    
    const handleClickOutside = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      if (!target.closest('.gen-options-panel') && !target.closest('.gen-options-button')) {
        setShowGenOptions(false);
      }
    };
    
    // 延迟添加监听器，避免捕获触发打开的那次点击
    const timer = setTimeout(() => {
      document.addEventListener('click', handleClickOutside);
    }, 10);
    
    return () => {
      clearTimeout(timer);
      document.removeEventListener('click', handleClickOutside);
    };
  }, [showGenOptions]);

  // 订阅批量生成任务进度的通用函数
  const subscribeToBatchTask = useCallback((taskId: string, total: number) => {
    // 关闭之前的 SSE 连接
    if (batchEventSourceRef.current) {
      batchEventSourceRef.current.close();
      batchEventSourceRef.current = null;
    }

    setIsBatchGenerating(true);
    setBatchProgress({
      total,
      completed: 0,
      success: 0,
      failed: 0,
      currentStep: '正在恢复进度...',
    });

    const eventSource = api.subscribeBatchShotImageProgress(taskId, {
      onProgress: (data) => {
        const match = data.current_step?.match(/已完成\s*(\d+)\/(\d+)\s*\(成功:\s*(\d+),\s*失败:\s*(\d+)\)/);
        if (match) {
          setBatchProgress({
            total: parseInt(match[2]),
            completed: parseInt(match[1]),
            success: parseInt(match[3]),
            failed: parseInt(match[4]),
            currentStep: data.current_step,
          });
        } else {
          setBatchProgress(prev => ({
            ...prev!,
            currentStep: data.current_step,
          }));
        }
      },
      onShotCompleted: (data) => {
        if (data.success && data.scene_id !== undefined) {
          setScenes(prevScenes => {
            return prevScenes.map(scene => {
              if (scene.scene_id === data.scene_id) {
                return {
                  ...scene,
                  shots: scene.shots.map(shot => {
                    if (shot.id === data.shot_id) {
                      return {
                        ...shot,
                        image_url: data.image_url,
                        image_path: data.image_path,
                        image_status: 'generated',
                      };
                    }
                    return shot;
                  }),
                };
              }
              return scene;
            });
          });
          
          setSelectedShot(prev => {
            if (prev && prev.shot.id === data.shot_id) {
              return {
                ...prev,
                shot: {
                  ...prev.shot,
                  image_url: data.image_url,
                  image_path: data.image_path,
                  image_status: 'generated',
                },
              };
            }
            return prev;
          });
        }
      },
      onComplete: (result) => {
        setBatchResult({
          success: result.failed_count === 0,
          message: `批量生成完成: ${result.success_count}/${result.total} 成功` + 
                   (result.failed_count > 0 ? `, ${result.failed_count} 失败` : ''),
          total: result.total,
          success_count: result.success_count,
          failed_count: result.failed_count,
        });
        setBatchProgress(prev => ({
          ...prev!,
          completed: result.total,
          success: result.success_count,
          failed: result.failed_count,
          currentStep: '完成',
        }));
        setIsBatchGenerating(false);
        batchEventSourceRef.current = null;
        clearBatchTask(); // 清除持久化的任务
        
        if (result.success_count > 0) {
          loadStoryboard();
        }
      },
      onError: (error) => {
        setBatchResult({
          success: false,
          message: error,
          total: batchProgress?.total || 0,
          success_count: batchProgress?.success || 0,
          failed_count: batchProgress?.failed || 0,
        });
        setIsBatchGenerating(false);
        batchEventSourceRef.current = null;
        clearBatchTask(); // 清除持久化的任务
      },
    });

    batchEventSourceRef.current = eventSource;
    return eventSource;
  }, [loadStoryboard]);

  // 页面加载时尝试恢复批量生成任务
  useEffect(() => {
    if (!analysisId || isLoading) return;

    const resumeBatchTask = async () => {
      const storedTask = getStoredBatchTask(analysisId);
      if (!storedTask) return;

      console.log('[BatchTask] Found stored task:', storedTask.taskId);

      try {
        // 查询后端任务状态
        const response = await api.getTaskStatus(storedTask.taskId);
        
        if (response.success && response.task) {
          const status = response.task.status;
          console.log('[BatchTask] Task status:', status);

          if (status === 'pending' || status === 'running') {
            // 任务仍在运行，重新订阅 SSE
            console.log('[BatchTask] Resuming task subscription...');
            setShowBatchModal(true);
            subscribeToBatchTask(storedTask.taskId, storedTask.total);
          } else if (status === 'completed') {
            // 任务已完成，清除存储并刷新数据
            console.log('[BatchTask] Task already completed, refreshing data...');
            clearBatchTask();
            loadStoryboard();
          } else {
            // 任务失败或取消，清除存储
            console.log('[BatchTask] Task failed or cancelled, clearing...');
            clearBatchTask();
          }
        } else {
          // 任务不存在，清除存储
          console.log('[BatchTask] Task not found, clearing storage...');
          clearBatchTask();
        }
      } catch (err) {
        console.error('[BatchTask] Failed to check task status:', err);
        clearBatchTask();
      }
    };

    resumeBatchTask();
  }, [analysisId, isLoading, subscribeToBatchTask, loadStoryboard]);

  // 当选中镜头变化时，启动或获取会话
  useEffect(() => {
    if (selectedShot && analysisId) {
      startOrGetSession();
      loadShotHistory();
    }
  }, [selectedShot, analysisId]);

  // 启动或获取会话
  const startOrGetSession = async () => {
    if (!selectedShot || !analysisId) return;

    setIsStartingSession(true);
    setSessionError(null);
    try {
      const response = await api.startImageGenSession({
        analysis_id: analysisId,
        scene_id: selectedShot.scene.scene_id,
        shot_id: selectedShot.shot.id,
      });

      if (response.success) {
        setSessionId(response.session_id);
        // 加载对话历史
        const historyResponse = await api.getImageGenHistory(response.session_id);
        if (historyResponse.success) {
          setConversationHistory(historyResponse.messages);
        }
      } else {
        setSessionError(response.message || '会话启动失败');
      }
    } catch (err: any) {
      // 提取错误信息
      const errorMessage = err?.response?.data?.detail || err?.message || '会话启动失败';
      setSessionError(errorMessage);
      console.error('Failed to start session:', errorMessage);
    } finally {
      setIsStartingSession(false);
    }
  };

  // 加载镜头图片历史
  const loadShotHistory = async () => {
    if (!selectedShot || !analysisId) return;

    setIsLoadingHistory(true);
    try {
      const response = await api.getShotImageHistory(analysisId, selectedShot.shot.id);
      if (response.success) {
        // 后端返回的是 history 字段
        setImageHistory(response.history || []);
        setSelectedVersion(response.current_version);
      }
    } catch (err) {
      console.error('Failed to load shot history:', err);
    } finally {
      setIsLoadingHistory(false);
    }
  };

  // 发送对话消息
  const handleSendMessage = async () => {
    if (!chatInput.trim() || !sessionId || isSending) return;

    const message = chatInput.trim();
    setChatInput('');
    setIsSending(true);

    // 立即添加用户消息到历史
    const userMessage: ImageGenConversationMessage = {
      role: 'user',
      content: message,
      timestamp: new Date().toISOString(),
    };
    setConversationHistory((prev) => [...prev, userMessage]);

    try {
      const response = await api.sendImageGenChat({
        session_id: sessionId,
        message,
      });

      if (response.success) {
        // 添加助手回复（包含图片信息）
        const assistantMessage: ImageGenConversationMessage = {
          role: 'assistant',
          content: response.response,
          timestamp: new Date().toISOString(),
          image_url: response.generated_image,
          image_path: response.image_path,
        };
        setConversationHistory((prev) => [...prev, assistantMessage]);

        // 如果生成了图片，刷新历史
        if (response.generated_image || response.image_path) {
          loadShotHistory();
          loadStoryboard(); // 刷新分镜数据
        }
      } else {
        // 添加错误消息
        const errorMessage: ImageGenConversationMessage = {
          role: 'assistant',
          content: `❌ ${response.error || '请求失败'}`,
          timestamp: new Date().toISOString(),
        };
        setConversationHistory((prev) => [...prev, errorMessage]);
      }
    } catch (err) {
      const errorMessage: ImageGenConversationMessage = {
        role: 'assistant',
        content: `❌ 网络错误: ${(err as Error).message}`,
        timestamp: new Date().toISOString(),
      };
      setConversationHistory((prev) => [...prev, errorMessage]);
    } finally {
      setIsSending(false);
    }
  };

  // 滚动到对话底部
  useEffect(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, [conversationHistory]);

  // 设置当前版本
  const handleSetCurrentVersion = async (version: number) => {
    if (!analysisId || !selectedShot) return;

    try {
      const response = await api.setCurrentVersion(analysisId, selectedShot.shot.id, version);
      if (response.success) {
        setSelectedVersion(version);
        loadShotHistory();
        loadStoryboard();
      }
    } catch (err) {
      console.error('Failed to set current version:', err);
    }
  };

  // 删除版本
  const handleDeleteVersion = async (version: number) => {
    if (!analysisId || !selectedShot) return;

    try {
      const response = await api.deleteShotVersion(analysisId, selectedShot.shot.id, version);
      if (response.success) {
        loadShotHistory();
        loadStoryboard();
      }
    } catch (err) {
      console.error('Failed to delete version:', err);
    }
  };

  // 批量生成分镜头图片
  const handleBatchGenerate = async (sceneId?: number) => {
    if (!analysisId || isBatchGenerating) return;

    // 关闭之前的 SSE 连接
    if (batchEventSourceRef.current) {
      batchEventSourceRef.current.close();
      batchEventSourceRef.current = null;
    }

    setIsBatchGenerating(true);
    setShowBatchModal(true);
    setBatchResult(null);
    
    // 计算待生成的镜头数量（仅用于初始显示，与后端逻辑一致）
    const pendingShots = sceneId
      ? scenes.find(s => s.scene_id === sceneId)?.shots.filter(s => isPendingStatus(s.image_status)).length || 0
      : scenes.reduce((acc, scene) => acc + scene.shots.filter(s => isPendingStatus(s.image_status)).length, 0);
    
    setBatchProgress({
      total: pendingShots,
      completed: 0,
      success: 0,
      failed: 0,
      currentStep: '正在创建任务...',
    });

    try {
      // 创建后台任务
      const response = await api.batchGenerateShotImages(analysisId, {
        scene_ids: sceneId ? [sceneId] : undefined,
        pending_only: true,
        size: selectedSize,
        aspect_ratio: selectedAspectRatio,
        model: selectedModel,
        use_character_reference: true,
        concurrency: 3,
      });

      if (!response.success || !response.task_id) {
        // 没有需要处理的镜头或创建失败
        setBatchResult({
          success: response.success,
          message: response.message,
          total: response.total,
          success_count: 0,
          failed_count: 0,
        });
        setIsBatchGenerating(false);
        return;
      }

      // 更新总数
      setBatchProgress(prev => ({
        ...prev!,
        total: response.total,
        currentStep: '正在连接进度流...',
      }));

      // 持久化任务信息，支持页面刷新/返回后恢复
      storeBatchTask({
        taskId: response.task_id,
        analysisId,
        total: response.total,
        startedAt: new Date().toISOString(),
      });

      // 订阅 SSE 进度更新
      const eventSource = api.subscribeBatchShotImageProgress(response.task_id, {
        onProgress: (data) => {
          // 解析 current_step 中的进度信息
          // 格式: "已完成 X/Y (成功: A, 失败: B)"
          const match = data.current_step?.match(/已完成\s*(\d+)\/(\d+)\s*\(成功:\s*(\d+),\s*失败:\s*(\d+)\)/);
          if (match) {
            setBatchProgress({
              total: parseInt(match[2]),
              completed: parseInt(match[1]),
              success: parseInt(match[3]),
              failed: parseInt(match[4]),
              currentStep: data.current_step,
            });
          } else {
            setBatchProgress(prev => ({
              ...prev!,
              currentStep: data.current_step,
            }));
          }
        },
        onShotCompleted: (data) => {
          // 单个镜头完成，实时更新 UI
          if (data.success && data.scene_id !== undefined) {
            setScenes(prevScenes => {
              return prevScenes.map(scene => {
                if (scene.scene_id === data.scene_id) {
                  return {
                    ...scene,
                    shots: scene.shots.map(shot => {
                      if (shot.id === data.shot_id) {
                        return {
                          ...shot,
                          image_url: data.image_url,
                          image_path: data.image_path,
                          image_status: 'generated',
                        };
                      }
                      return shot;
                    }),
                  };
                }
                return scene;
              });
            });
            
            // 如果当前选中的就是这个镜头，也更新选中状态
            setSelectedShot(prev => {
              if (prev && prev.shot.id === data.shot_id) {
                return {
                  ...prev,
                  shot: {
                    ...prev.shot,
                    image_url: data.image_url,
                    image_path: data.image_path,
                    image_status: 'generated',
                  },
                };
              }
              return prev;
            });
          }
        },
        onComplete: (result) => {
          setBatchResult({
            success: result.failed_count === 0,
            message: `批量生成完成: ${result.success_count}/${result.total} 成功` + 
                     (result.failed_count > 0 ? `, ${result.failed_count} 失败` : ''),
            total: result.total,
            success_count: result.success_count,
            failed_count: result.failed_count,
          });
          setBatchProgress(prev => ({
            ...prev!,
            completed: result.total,
            success: result.success_count,
            failed: result.failed_count,
            currentStep: '完成',
          }));
          setIsBatchGenerating(false);
          batchEventSourceRef.current = null;
          clearBatchTask(); // 清除持久化的任务
          
          // 最终刷新一次完整数据，确保同步
          if (result.success_count > 0) {
            loadStoryboard();
          }
        },
        onError: (error) => {
          setBatchResult({
            success: false,
            message: error,
            total: batchProgress?.total || 0,
            success_count: batchProgress?.success || 0,
            failed_count: batchProgress?.failed || 0,
          });
          setIsBatchGenerating(false);
          batchEventSourceRef.current = null;
          clearBatchTask(); // 清除持久化的任务
        },
      });

      batchEventSourceRef.current = eventSource;

    } catch (err: any) {
      const errorMessage = err?.response?.data?.detail || err?.message || '批量生成失败';
      setBatchResult({
        success: false,
        message: errorMessage,
        total: 0,
        success_count: 0,
        failed_count: 0,
      });
      setIsBatchGenerating(false);
    }
  };

  // 组件卸载时清理 SSE 连接
  useEffect(() => {
    return () => {
      if (batchEventSourceRef.current) {
        batchEventSourceRef.current.close();
      }
    };
  }, []);

  // 获取待生成镜头数量（与后端逻辑一致：pending, null, undefined, '' 都视为待处理）
  const isPendingStatus = (status: string | null | undefined) => 
    status === 'pending' || status === null || status === undefined || status === '';
  
  const pendingShotsCount = scenes.reduce(
    (acc, scene) => acc + scene.shots.filter(s => isPendingStatus(s.image_status)).length,
    0
  );

  // 获取所有镜头的扁平列表
  const allShots = scenes.flatMap((scene) =>
    scene.shots.map((shot) => ({ scene, shot }))
  );

  // 获取当前镜头在列表中的索引
  const currentIndex = selectedShot
    ? allShots.findIndex(
        (item) =>
          item.scene.id === selectedShot.scene.id &&
          item.shot.id === selectedShot.shot.id
      )
    : -1;

  // 导航到上一个/下一个镜头
  const navigateShot = (direction: 'prev' | 'next') => {
    if (currentIndex === -1) return;
    const newIndex = direction === 'prev' ? currentIndex - 1 : currentIndex + 1;
    if (newIndex >= 0 && newIndex < allShots.length) {
      setSelectedShot(allShots[newIndex]);
    }
  };

  // Loading 状态
  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#09090b] flex items-center justify-center relative overflow-hidden">
        <div className="absolute inset-0 overflow-hidden">
          <div className="absolute top-1/4 left-1/4 w-[600px] h-[600px] bg-amber-500/5 rounded-full blur-[120px]" />
          <div className="absolute bottom-1/4 right-1/4 w-[500px] h-[500px] bg-orange-500/5 rounded-full blur-[100px]" />
        </div>
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          className="flex flex-col items-center gap-5 relative z-10"
        >
          <div className="relative">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-amber-500/20 to-orange-500/20 flex items-center justify-center backdrop-blur-sm border border-white/10">
              <Loader2 className="w-7 h-7 text-white/50 animate-spin" />
            </div>
          </div>
          <span className="text-white/60 text-sm font-medium">正在加载分镜数据...</span>
        </motion.div>
      </div>
    );
  }

  // Error 状态
  if (error) {
    return (
      <div className="min-h-screen bg-[#09090b] flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-center max-w-md px-6"
        >
          <div className="w-20 h-20 rounded-3xl bg-gradient-to-br from-red-500/10 to-orange-500/10 flex items-center justify-center mx-auto mb-6 border border-red-500/20">
            <XCircle className="w-10 h-10 text-red-400/70" />
          </div>
          <h2 className="text-xl font-semibold text-white mb-3">加载失败</h2>
          <p className="text-white/40 text-sm mb-8">{error}</p>
          <div className="flex gap-4 justify-center">
            <button
              onClick={() => navigate('/')}
              className="px-6 py-2.5 bg-white/5 hover:bg-white/10 text-white/70 hover:text-white text-sm rounded-xl transition-all border border-white/10 cursor-pointer"
            >
              返回首页
            </button>
            <button
              onClick={loadStoryboard}
              className="px-6 py-2.5 bg-gradient-to-r from-amber-500/20 to-orange-500/20 hover:from-amber-500/30 hover:to-orange-500/30 text-white text-sm rounded-xl transition-all flex items-center gap-2 border border-amber-500/20 cursor-pointer"
            >
              <RefreshCw size={14} />
              重试
            </button>
          </div>
        </motion.div>
      </div>
    );
  }

  // 获取当前显示的图片
  const getCurrentImage = () => {
    if (!selectedShot) return null;

    // 如果选中了特定版本，显示该版本的图片
    if (selectedVersion !== null && imageHistory.length > 0) {
      const version = imageHistory.find((v) => v.version === selectedVersion);
      if (version) {
        return getDisplayImageUrl(version.image_path, version.image_url);
      }
    }

    // 否则显示当前镜头的图片
    return getDisplayImageUrl(selectedShot.shot.image_path, selectedShot.shot.image_url);
  };

  return (
    <div className="h-screen bg-[#09090b] flex flex-col overflow-hidden">
      {/* 顶部导航栏 */}
      <header className="flex-shrink-0 h-14 border-b border-white/[0.06] bg-[#09090b]/80 backdrop-blur-2xl flex items-center pl-20 pr-4 gap-4 window-drag-region overflow-visible">
        <motion.button
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          onClick={() => navigate(-1)}
          className="p-2 rounded-lg bg-white/[0.03] hover:bg-white/[0.08] text-white/40 hover:text-white/80 transition-all border border-white/[0.06] window-no-drag cursor-pointer"
        >
          <ArrowLeft size={16} />
        </motion.button>

        <div className="flex items-center gap-2">
          <div className="p-1.5 rounded-lg bg-gradient-to-br from-amber-400/20 to-orange-500/20 border border-amber-400/20">
            <Clapperboard size={14} className="text-amber-400" />
          </div>
          <h1 className="text-base font-medium text-white">分镜头编辑器</h1>
        </div>

        <div className="flex-1" />

        {selectedShot && (
          <div className="flex items-center gap-2 text-xs text-white/40">
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => setShowSceneInfo(!showSceneInfo)}
              className="flex items-center gap-1.5 px-2 py-1 bg-amber-500/10 hover:bg-amber-500/20 text-amber-300/80 rounded-md border border-amber-500/20 transition-colors window-no-drag cursor-pointer"
            >
              <Clapperboard size={12} />
              <span>场景 {selectedShot.scene.scene_id}</span>
              <Info size={10} className="text-amber-400/60" />
            </motion.button>
            <span className="text-white/20">·</span>
            <span className="px-2 py-1 bg-white/5 text-white/60 rounded-md border border-white/10">
              镜头 {selectedShot.shot.shot_number}
            </span>
          </div>
        )}

        {/* 生成选项按钮 */}
        <div className="relative">
          <motion.button
            ref={optionsButtonRef}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={(e) => {
              e.stopPropagation();
              // 计算按钮位置用于 Portal 面板定位
              if (optionsButtonRef.current) {
                const rect = optionsButtonRef.current.getBoundingClientRect();
                setOptionsPosition({
                  top: rect.bottom + 8,
                  right: window.innerWidth - rect.right,
                });
              }
              setShowGenOptions(!showGenOptions);
            }}
            className="gen-options-button flex items-center gap-2 px-3 py-2 text-sm rounded-xl bg-white/[0.05] hover:bg-white/[0.08] text-white/70 hover:text-white border border-white/[0.1] transition-all window-no-drag cursor-pointer"
          >
            <Palette size={14} />
            <span className="hidden sm:inline">选项</span>
          </motion.button>
          
          {/* 生成选项下拉面板 - 使用 Portal 渲染到 body 避免 overflow 裁剪 */}
          {showGenOptions && createPortal(
            <AnimatePresence>
              <motion.div
                initial={{ opacity: 0, y: -10, scale: 0.95 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -10, scale: 0.95 }}
                onClick={(e) => e.stopPropagation()}
                style={{ top: optionsPosition.top, right: optionsPosition.right }}
                className="gen-options-panel fixed w-80 p-4 bg-slate-900/95 backdrop-blur-xl border border-white/[0.1] rounded-2xl shadow-2xl z-[9999] window-no-drag"
              >
                <div className="space-y-4">
                  {/* 模型选择 */}
                  <div>
                    <label className="text-xs text-white/50 uppercase tracking-wider mb-2 block">绘图模型</label>
                    <div className="space-y-1">
                      {imageModels.map(model => (
                        <motion.button
                          key={model.id}
                          whileHover={{ scale: 1.01 }}
                          whileTap={{ scale: 0.99 }}
                          onClick={() => {
                            setSelectedModel(model.id);
                            saveImageGenSettings({ model: model.id });
                          }}
                          className={`w-full text-left px-3 py-2.5 rounded-xl transition-all ${
                            selectedModel === model.id
                              ? 'bg-emerald-500/20 border border-emerald-400/40 text-emerald-300'
                              : 'bg-white/[0.03] border border-white/[0.05] text-white/70 hover:bg-white/[0.06] hover:text-white'
                          }`}
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-medium text-sm">{model.name}</span>
                            {model.is_default && (
                              <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400">默认</span>
                            )}
                          </div>
                          <p className="text-xs text-white/40 mt-0.5">{model.description}</p>
                        </motion.button>
                      ))}
                      {imageModels.length === 0 && (
                        <div className="text-white/30 text-sm py-2 text-center">加载中...</div>
                      )}
                    </div>
                  </div>
                  
                  {/* 尺寸选择 */}
                  <div>
                    <label className="text-xs text-white/50 uppercase tracking-wider mb-2 block">图像分辨率</label>
                    <div className="flex gap-2">
                      {(['2K', '4K'] as const).map(size => (
                        <motion.button
                          key={size}
                          whileHover={{ scale: 1.02 }}
                          whileTap={{ scale: 0.98 }}
                          onClick={() => {
                            setSelectedSize(size);
                            saveImageGenSettings({ size });
                          }}
                          className={`flex-1 py-2 rounded-xl text-sm font-medium transition-all ${
                            selectedSize === size
                              ? 'bg-emerald-500/20 border border-emerald-400/40 text-emerald-300'
                              : 'bg-white/[0.03] border border-white/[0.05] text-white/50 hover:bg-white/[0.06] hover:text-white'
                          }`}
                        >
                          {size}
                        </motion.button>
                      ))}
                    </div>
                  </div>
                  
                  {/* 宽高比选择 */}
                  <div>
                    <label className="text-xs text-white/50 uppercase tracking-wider mb-2 block">宽高比</label>
                    <div className="grid grid-cols-5 gap-1.5">
                      {(['16:9', '9:16', '1:1', '4:3', '3:4'] as const).map(ratio => (
                        <motion.button
                          key={ratio}
                          whileHover={{ scale: 1.02 }}
                          whileTap={{ scale: 0.98 }}
                          onClick={() => {
                            setSelectedAspectRatio(ratio);
                            saveImageGenSettings({ aspectRatio: ratio });
                          }}
                          className={`py-1.5 rounded-lg text-xs font-medium transition-all ${
                            selectedAspectRatio === ratio
                              ? 'bg-emerald-500/20 border border-emerald-400/40 text-emerald-300'
                              : 'bg-white/[0.03] border border-white/[0.05] text-white/50 hover:bg-white/[0.06] hover:text-white'
                          }`}
                        >
                          {ratio}
                        </motion.button>
                      ))}
                    </div>
                  </div>
                </div>
                
                {/* 当前选择摘要 */}
                <div className="mt-4 pt-3 border-t border-white/[0.08] text-xs text-white/40">
                  当前: {imageModels.find(m => m.id === selectedModel)?.name || selectedModel} · {selectedSize} · {selectedAspectRatio}
                </div>
              </motion.div>
            </AnimatePresence>,
            document.body
          )}
        </div>

        {/* 批量生成按钮 */}
        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={() => {
            if (isBatchGenerating) {
              // 生成中时打开弹窗查看进度
              setShowBatchModal(true);
            } else {
              // 未生成时启动批量生成
              handleBatchGenerate();
            }
          }}
          disabled={!isBatchGenerating && pendingShotsCount === 0}
          className={`flex items-center gap-2 px-4 py-2 text-sm rounded-xl transition-all border window-no-drag cursor-pointer ${
            isBatchGenerating
              ? 'bg-gradient-to-r from-emerald-500/30 to-teal-500/30 text-emerald-300 border-emerald-500/40 animate-pulse'
              : 'bg-gradient-to-r from-emerald-500/20 to-teal-500/20 hover:from-emerald-500/30 hover:to-teal-500/30 text-emerald-300 border-emerald-500/20 disabled:opacity-40 disabled:cursor-not-allowed'
          }`}
        >
          {isBatchGenerating ? (
            <Loader2 size={14} className="animate-spin" />
          ) : (
            <Layers size={14} />
          )}
          <span>{isBatchGenerating ? '生成中...' : '批量生成'}</span>
          {isBatchGenerating && batchProgress ? (
            <span className="px-1.5 py-0.5 bg-emerald-500/30 rounded text-[10px]">
              {batchProgress.completed}/{batchProgress.total}
            </span>
          ) : pendingShotsCount > 0 && !isBatchGenerating ? (
            <span className="px-1.5 py-0.5 bg-emerald-500/30 rounded text-[10px]">
              {pendingShotsCount}
            </span>
          ) : null}
        </motion.button>

        <motion.button
          whileHover={{ scale: 1.05, rotate: 180 }}
          whileTap={{ scale: 0.95 }}
          transition={{ rotate: { duration: 0.3 } }}
          onClick={loadStoryboard}
          className="p-2 rounded-lg bg-white/[0.03] hover:bg-white/[0.08] text-white/40 hover:text-white/80 transition-all border border-white/[0.06] window-no-drag cursor-pointer"
        >
          <RefreshCw size={16} />
        </motion.button>
      </header>

      {/* 场景信息展开面板 */}
      <AnimatePresence>
        {showSceneInfo && selectedShot && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2, ease: 'easeInOut' }}
            className="flex-shrink-0 overflow-hidden border-b border-white/[0.06] bg-gradient-to-r from-[#0c0c0e] via-[#0d0d10] to-[#0c0c0e]"
          >
            <div className="px-6 py-4">
              <div className="flex items-start justify-between">
                {/* 左侧：场景基本信息 */}
                <div className="flex-1">
                  <div className="flex items-center gap-3 mb-3">
                    <div className="p-2 rounded-xl bg-gradient-to-br from-amber-500/20 to-orange-500/20 border border-amber-500/20">
                      <Clapperboard size={18} className="text-amber-400" />
                    </div>
                    <div>
                      <h3 className="text-base font-medium text-white">
                        场景 {selectedShot.scene.scene_id}: {selectedShot.scene.scene_name || '未命名场景'}
                      </h3>
                      <div className="flex items-center gap-3 mt-1 text-xs text-white/50">
                        {selectedShot.scene.location && (
                          <span className="flex items-center gap-1">
                            <span className="text-amber-400/70">📍</span>
                            {selectedShot.scene.location}
                          </span>
                        )}
                        {selectedShot.scene.time_of_day && (
                          <span className="flex items-center gap-1">
                            <Clock size={10} className="text-blue-400/70" />
                            {selectedShot.scene.time_of_day}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                  
                  {/* 场景描述 */}
                  {selectedShot.scene.description && (
                    <div className="mb-3">
                      <p className="text-sm text-white/60 leading-relaxed">
                        {selectedShot.scene.description}
                      </p>
                    </div>
                  )}
                  
                  {/* 氛围标签 */}
                  {selectedShot.scene.atmosphere && (
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-white/40">🎭 氛围:</span>
                      <div className="flex flex-wrap gap-1.5">
                        {selectedShot.scene.atmosphere.split(/[、,，]/).map((tag, idx) => (
                          <span
                            key={idx}
                            className="px-2 py-0.5 bg-purple-500/10 text-purple-300/80 text-[10px] rounded-full border border-purple-500/20"
                          >
                            {tag.trim()}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
                
                {/* 右侧：统计信息和关闭按钮 */}
                <div className="flex items-start gap-4 ml-6">
                  <div className="grid grid-cols-2 gap-3">
                    <div className="px-3 py-2 bg-white/[0.03] rounded-lg border border-white/[0.06] text-center">
                      <p className="text-lg font-medium text-white">{selectedShot.scene.shots.length}</p>
                      <p className="text-[10px] text-white/40">镜头数</p>
                    </div>
                    <div className="px-3 py-2 bg-white/[0.03] rounded-lg border border-white/[0.06] text-center">
                      <p className="text-lg font-medium text-emerald-400">
                        {selectedShot.scene.shots.filter(s => s.image_status === 'completed').length}
                      </p>
                      <p className="text-[10px] text-white/40">已完成</p>
                    </div>
                  </div>
                  <motion.button
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.9 }}
                    onClick={() => setShowSceneInfo(false)}
                    className="p-1.5 rounded-lg hover:bg-white/[0.05] text-white/40 hover:text-white/70 transition-colors cursor-pointer"
                  >
                    <X size={16} />
                  </motion.button>
                </div>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 主内容区 */}
      <div className="flex-1 flex overflow-hidden">
        {/* 左侧：对话改图面板 */}
        <div className="w-[380px] flex-shrink-0 border-r border-white/[0.06] flex flex-col bg-[#0c0c0e]">
          {/* 面板头部 */}
          <div className="p-4 border-b border-white/[0.06]">
            <div className="flex items-center gap-2 mb-3">
              <div className="p-1.5 rounded-lg bg-gradient-to-br from-violet-500/20 to-purple-500/20 border border-violet-500/20">
                <Wand2 size={14} className="text-violet-400" />
              </div>
              <span className="text-sm font-medium text-white">AI 改图对话</span>
              {isStartingSession && (
                <Loader2 size={12} className="text-white/40 animate-spin ml-auto" />
              )}
            </div>

            {selectedShot && (
              <>
                {/* 当前镜头信息 */}
                <div className="p-3 bg-white/[0.02] rounded-xl border border-white/[0.06]">
                  <div className="flex items-center gap-2 text-xs text-white/50 mb-2">
                    <Camera size={12} />
                    <span>当前镜头信息</span>
                    <span className="ml-auto text-[10px] text-white/30">
                      {selectedShot.shot.shot_type} · {selectedShot.shot.camera_angle}
                    </span>
                  </div>
                  <p className="text-xs text-white/70 leading-relaxed line-clamp-3">
                    {selectedShot.shot.composition || selectedShot.shot.image_prompt}
                  </p>
                  {selectedShot.shot.characters && selectedShot.shot.characters.length > 0 && (
                    <div className="flex items-center gap-1 mt-2">
                      <User size={10} className="text-white/30" />
                      <span className="text-[10px] text-white/40">
                        {selectedShot.shot.characters.join('、')}
                      </span>
                    </div>
                  )}
                </div>

                {/* 镜头对白展示区 */}
                {selectedShot.shot.dialogues && selectedShot.shot.dialogues.length > 0 && (
                  <div className="mt-3 p-3 bg-gradient-to-br from-blue-500/5 to-purple-500/5 rounded-xl border border-blue-500/10">
                    <div className="flex items-center gap-2 text-xs text-white/50 mb-2">
                      <MessageCircle size={12} className="text-blue-400/70" />
                      <span>镜头对白</span>
                      <span className="ml-auto px-1.5 py-0.5 bg-blue-500/20 text-blue-300/80 rounded text-[10px]">
                        {selectedShot.shot.dialogues.length}条
                      </span>
                    </div>
                    <div className="space-y-2 max-h-[120px] overflow-y-auto custom-scrollbar">
                      {selectedShot.shot.dialogues.map((dialogue, idx) => (
                        <div
                          key={idx}
                          className={`text-xs p-2 rounded-lg ${
                            dialogue.type === 'narration'
                              ? 'bg-white/[0.03] border-l-2 border-gray-400/50'
                              : dialogue.type === 'inner'
                              ? 'bg-purple-500/5 border-l-2 border-purple-400/50'
                              : dialogue.type === 'off_screen'
                              ? 'bg-amber-500/5 border-l-2 border-amber-400/50'
                              : 'bg-blue-500/5 border-l-2 border-blue-400/50'
                          }`}
                        >
                          <div className="flex items-center gap-1.5 mb-1">
                            <span
                              className={`px-1 py-0.5 rounded text-[9px] font-medium ${
                                dialogue.type === 'narration'
                                  ? 'bg-gray-500/20 text-gray-300/80'
                                  : dialogue.type === 'inner'
                                  ? 'bg-purple-500/20 text-purple-300/80'
                                  : dialogue.type === 'off_screen'
                                  ? 'bg-amber-500/20 text-amber-300/80'
                                  : 'bg-blue-500/20 text-blue-300/80'
                              }`}
                            >
                              {dialogue.type === 'narration' ? '旁白' : 
                               dialogue.type === 'inner' ? '内心' : 
                               dialogue.type === 'off_screen' ? '画外' : '对白'}
                            </span>
                            {dialogue.speaker && dialogue.type !== 'narration' && (
                              <span className="text-white/60 font-medium">{dialogue.speaker}</span>
                            )}
                          </div>
                          <p className={`text-white/70 leading-relaxed ${dialogue.type === 'inner' ? 'italic' : ''}`}>
                            {dialogue.text}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </div>

          {/* 对话历史 */}
          <div
            ref={chatContainerRef}
            className="flex-1 overflow-y-auto p-4 space-y-3 custom-scrollbar"
          >
            {/* 会话错误提示 */}
            {sessionError && (
              <div className="p-4 bg-red-500/10 border border-red-500/20 rounded-xl">
                <div className="flex items-start gap-3">
                  <XCircle size={16} className="text-red-400 mt-0.5 flex-shrink-0" />
                  <div>
                    <p className="text-red-300 text-[13px] leading-relaxed">{sessionError}</p>
                    <p className="text-red-300/60 text-xs mt-2">
                      请确保已在首页打开项目后再使用对话功能
                    </p>
                  </div>
                </div>
              </div>
            )}

            {conversationHistory.length === 0 && !isStartingSession && !sessionError && (
              <div className="text-center py-12">
                <div className="w-16 h-16 rounded-2xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-center mx-auto mb-4">
                  <MessageCircle size={24} className="text-white/20" />
                </div>
                <p className="text-white/50 text-sm font-medium mb-2">开始与 AI 对话</p>
                <p className="text-white/30 text-[13px]">
                  输入描述来生成或修改图片
                </p>
              </div>
            )}

            {conversationHistory
              .filter((msg) => msg.role !== 'system')
              .map((msg, idx) => {
                // 获取消息中的图片 URL（优先本地路径，然后远程 URL）
                const msgImageUrl = getDisplayImageUrl(msg.image_path, msg.image_url);
                
                  return (
                  <motion.div
                    key={idx}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                  >
                    <div
                      className={`max-w-[90%] rounded-2xl ${
                        msg.role === 'user'
                          ? 'bg-gradient-to-r from-amber-500/20 to-orange-500/20 border border-amber-500/25'
                          : 'bg-white/[0.05] border border-white/[0.08]'
                      }`}
                    >
                      {/* 文本内容 */}
                      <div className={`px-4 py-3 text-[13px] leading-[1.8] ${
                        msg.role === 'user' ? 'text-white/95' : 'text-white/85'
                      }`}>
                        {msg.content}
                      </div>
                      
                      {/* 图片展示（如果有） */}
                      {msgImageUrl && (
                        <div className="px-2 pb-2">
                          <div className="relative group">
                            <img
                              src={msgImageUrl}
                              alt="生成的图片"
                              className="w-full max-w-[240px] rounded-xl border border-white/10 cursor-pointer hover:opacity-90 transition-opacity"
                              onClick={() => {
                                // 点击图片可以在中间预览区域显示
                                const version = imageHistory.find(v => 
                                  v.image_url === msg.image_url || 
                                  v.image_path === msg.image_path
                                );
                                if (version) {
                                  setSelectedVersion(version.version);
                                }
                              }}
                            />
                            <div className="absolute inset-0 rounded-xl bg-black/40 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center pointer-events-none">
                              <ImageIcon size={20} className="text-white/70" />
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  </motion.div>
                );
              })}

            {isSending && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="flex justify-start"
              >
                <div className="px-4 py-3 bg-white/[0.05] rounded-2xl border border-white/[0.08] flex items-center gap-2.5">
                  <Loader2 size={14} className="text-amber-400 animate-spin" />
                  <span className="text-white/70 text-[13px]">AI 正在思考...</span>
                </div>
              </motion.div>
            )}
          </div>

          {/* 快捷操作 */}
          <div className="px-4 py-3 border-t border-white/[0.06]">
            <div className="flex gap-2 overflow-x-auto hide-scrollbar">
              {['生成图片', '调亮一点', '换个角度', '增加细节'].map((prompt) => (
                <button
                  key={prompt}
                  onClick={() => setChatInput(prompt)}
                  className="px-3.5 py-2 bg-white/[0.04] hover:bg-white/[0.10] text-white/60 hover:text-white text-[13px] rounded-lg border border-white/[0.08] transition-all whitespace-nowrap cursor-pointer"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>

          {/* 输入区域 */}
          <div className="p-4 border-t border-white/[0.06]">
            <div className="flex gap-2">
              <input
                type="text"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && handleSendMessage()}
                placeholder="描述你想要的修改..."
                disabled={!sessionId || isSending}
                className="flex-1 px-4 py-3 bg-white/[0.04] border border-white/[0.10] rounded-xl text-[13px] text-white placeholder-white/40 focus:outline-none focus:border-amber-500/40 focus:bg-white/[0.06] transition-colors disabled:opacity-50"
              />
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={handleSendMessage}
                disabled={!sessionId || !chatInput.trim() || isSending}
                className="p-3 bg-gradient-to-r from-amber-500 to-orange-500 rounded-xl text-white disabled:opacity-30 disabled:cursor-not-allowed transition-opacity cursor-pointer"
              >
                <Send size={18} />
              </motion.button>
            </div>
          </div>
        </div>

        {/* 中间：图片预览区 */}
        <div className="flex-1 flex flex-col overflow-hidden">
          <div className="flex-1 relative flex items-center justify-center p-8 bg-[#08080a]">
            {/* 背景装饰 */}
            <div className="absolute inset-0 overflow-hidden pointer-events-none">
              <div className="absolute top-1/4 right-1/4 w-[400px] h-[400px] bg-amber-500/[0.02] rounded-full blur-[100px]" />
            </div>

            {selectedShot ? (
              <div className="relative max-h-full flex flex-col items-center">
                {getCurrentImage() ? (
                  <motion.div
                    key={getCurrentImage()}
                    initial={{ opacity: 0, scale: 0.95 }}
                    animate={{ opacity: 1, scale: 1 }}
                    className="relative group"
                  >
                    <img
                      src={getCurrentImage()!}
                      alt={`镜头 ${selectedShot.shot.shot_number}`}
                      className="max-h-[calc(100vh-340px)] w-auto rounded-2xl shadow-2xl shadow-black/40"
                    />
                    <div className="absolute inset-0 rounded-2xl border border-white/10 pointer-events-none" />

                    {/* 图片信息覆盖层 */}
                    <div className="absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-black/80 to-transparent rounded-b-2xl opacity-0 group-hover:opacity-100 transition-opacity">
                      <div className="flex items-center justify-between text-xs text-white/70">
                        <span>{selectedShot.shot.shot_type} · {selectedShot.shot.camera_angle}</span>
                        {selectedVersion !== null && (
                          <span className="px-2 py-0.5 bg-amber-500/20 text-amber-300 rounded">
                            版本 {selectedVersion}
                          </span>
                        )}
                      </div>
                    </div>
                  </motion.div>
                ) : (
                  <div className="flex flex-col items-center justify-center p-12">
                    <div className="w-24 h-24 rounded-3xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-center mb-6">
                      <ImageIcon size={36} className="text-white/15" />
                    </div>
                    <p className="text-white/50 text-sm font-medium mb-2">暂无图片</p>
                    <p className="text-white/30 text-[13px]">在左侧输入描述生成图片</p>
                  </div>
                )}

                {/* 左右导航按钮 */}
                <div className="absolute inset-y-0 left-0 right-0 flex items-center justify-between pointer-events-none px-4">
                  <motion.button
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.9 }}
                    onClick={() => navigateShot('prev')}
                    disabled={currentIndex <= 0}
                    className="p-3 bg-black/50 backdrop-blur-sm rounded-full text-white/60 hover:text-white disabled:opacity-20 pointer-events-auto cursor-pointer border border-white/10"
                  >
                    <ChevronLeft size={20} />
                  </motion.button>
                  <motion.button
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.9 }}
                    onClick={() => navigateShot('next')}
                    disabled={currentIndex >= allShots.length - 1}
                    className="p-3 bg-black/50 backdrop-blur-sm rounded-full text-white/60 hover:text-white disabled:opacity-20 pointer-events-auto cursor-pointer border border-white/10"
                  >
                    <ChevronRight size={20} />
                  </motion.button>
                </div>
              </div>
            ) : (
              <div className="text-center">
                <p className="text-white/30 text-sm">请从下方选择一个镜头</p>
              </div>
            )}
          </div>

        </div>

        {/* 右侧：镜头详情/版本历史 Tab面板 */}
        <div className="w-[200px] flex-shrink-0 border-l border-white/[0.06] bg-[#0a0a0c] flex flex-col">
          {/* Tab切换 */}
          <div className="flex border-b border-white/[0.04]">
            <button
              onClick={() => setRightPanelTab('detail')}
              className={`flex-1 px-2 py-2.5 text-[11px] font-medium transition-colors cursor-pointer ${
                rightPanelTab === 'detail'
                  ? 'text-amber-400 border-b-2 border-amber-400 bg-amber-500/5'
                  : 'text-white/40 hover:text-white/60 hover:bg-white/[0.02]'
              }`}
            >
              <div className="flex items-center justify-center gap-1">
                <Info size={11} />
                <span>详情</span>
              </div>
            </button>
            <button
              onClick={() => setRightPanelTab('history')}
              className={`flex-1 px-2 py-2.5 text-[11px] font-medium transition-colors cursor-pointer ${
                rightPanelTab === 'history'
                  ? 'text-amber-400 border-b-2 border-amber-400 bg-amber-500/5'
                  : 'text-white/40 hover:text-white/60 hover:bg-white/[0.02]'
              }`}
            >
              <div className="flex items-center justify-center gap-1">
                <History size={11} />
                <span>版本</span>
                {imageHistory.length > 0 && (
                  <span className="px-1 py-0.5 bg-white/10 rounded text-[9px]">{imageHistory.length}</span>
                )}
              </div>
            </button>
          </div>

          {/* 内容区 */}
          <div className="flex-1 overflow-y-auto custom-scrollbar">
            {rightPanelTab === 'detail' ? (
              /* 镜头详情 Tab */
              selectedShot ? (
                <div className="p-3 space-y-3">
                  {/* 镜头基本信息 */}
                  <div className="space-y-2">
                    <div className="flex items-center gap-1.5 text-[10px] text-white/40 uppercase tracking-wider">
                      <Camera size={10} />
                      <span>镜头参数</span>
                    </div>
                    <div className="space-y-1.5">
                      <div className="flex items-start gap-2">
                        <span className="text-[10px] text-white/30 w-12 flex-shrink-0">类型</span>
                        <span className="text-[11px] text-white/70">{selectedShot.shot.shot_type}</span>
                      </div>
                      <div className="flex items-start gap-2">
                        <span className="text-[10px] text-white/30 w-12 flex-shrink-0">角度</span>
                        <span className="text-[11px] text-white/70">{selectedShot.shot.camera_angle}</span>
                      </div>
                      <div className="flex items-start gap-2">
                        <span className="text-[10px] text-white/30 w-12 flex-shrink-0">运动</span>
                        <span className="text-[11px] text-white/70">{selectedShot.shot.camera_movement}</span>
                      </div>
                    </div>
                  </div>

                  {/* 关联角色 */}
                  {selectedShot.shot.characters && selectedShot.shot.characters.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="flex items-center gap-1.5 text-[10px] text-white/40 uppercase tracking-wider">
                        <User size={10} />
                        <span>关联角色 ({selectedShot.shot.characters.length})</span>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {selectedShot.shot.characters.map((char, idx) => (
                          <span
                            key={idx}
                            className="px-2 py-1 bg-gradient-to-r from-amber-500/10 to-orange-500/10 text-amber-300/90 text-[10px] rounded-lg border border-amber-500/20 font-medium"
                          >
                            {char}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* 构图说明 */}
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-1.5 text-[10px] text-white/40 uppercase tracking-wider">
                      <Layers size={10} />
                      <span>构图</span>
                    </div>
                    <p className="text-[10px] text-white/60 leading-relaxed">
                      {selectedShot.shot.composition}
                    </p>
                  </div>

                  {/* 图像提示词 */}
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-1.5 text-[10px] text-white/40 uppercase tracking-wider">
                      <Sparkles size={10} />
                      <span>图像提示</span>
                    </div>
                    <p className="text-[10px] text-white/50 leading-relaxed italic">
                      {selectedShot.shot.image_prompt}
                    </p>
                  </div>

                  {/* 视频提示词 */}
                  {selectedShot.shot.video_prompt && (
                    <div className="space-y-1.5">
                      <div className="flex items-center gap-1.5 text-[10px] text-white/40 uppercase tracking-wider">
                        <Video size={10} />
                        <span>视频提示</span>
                      </div>
                      <p className="text-[10px] text-white/50 leading-relaxed italic">
                        {selectedShot.shot.video_prompt}
                      </p>
                    </div>
                  )}

                  {/* 对白列表 */}
                  {selectedShot.shot.dialogues && selectedShot.shot.dialogues.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="flex items-center gap-1.5 text-[10px] text-white/40 uppercase tracking-wider">
                        <MessageCircle size={10} />
                        <span>对白 ({selectedShot.shot.dialogues.length})</span>
                      </div>
                      <div className="space-y-1.5">
                        {selectedShot.shot.dialogues.map((dialogue, idx) => (
                          <div
                            key={idx}
                            className={`p-2 rounded-lg text-[10px] ${
                              dialogue.type === 'narration'
                                ? 'bg-gray-500/10 border-l-2 border-gray-400/50'
                                : dialogue.type === 'inner'
                                ? 'bg-purple-500/10 border-l-2 border-purple-400/50'
                                : dialogue.type === 'off_screen'
                                ? 'bg-amber-500/10 border-l-2 border-amber-400/50'
                                : 'bg-blue-500/10 border-l-2 border-blue-400/50'
                            }`}
                          >
                            <div className="flex items-center gap-1 mb-0.5">
                              <span
                                className={`px-1 py-0.5 rounded text-[8px] font-medium ${
                                  dialogue.type === 'narration'
                                    ? 'bg-gray-500/20 text-gray-300/80'
                                    : dialogue.type === 'inner'
                                    ? 'bg-purple-500/20 text-purple-300/80'
                                    : dialogue.type === 'off_screen'
                                    ? 'bg-amber-500/20 text-amber-300/80'
                                    : 'bg-blue-500/20 text-blue-300/80'
                                }`}
                              >
                                {dialogue.type === 'narration' ? '旁白' : 
                                 dialogue.type === 'inner' ? '内心' : 
                                 dialogue.type === 'off_screen' ? '画外' : '对白'}
                              </span>
                              {dialogue.speaker && dialogue.type !== 'narration' && (
                                <span className="text-white/60 font-medium">{dialogue.speaker}</span>
                              )}
                            </div>
                            <p className={`text-white/70 leading-relaxed ${dialogue.type === 'inner' ? 'italic' : ''}`}>
                              {dialogue.text}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="flex flex-col items-center justify-center h-full text-center px-3">
                  <Info size={24} className="text-white/10 mb-2" />
                  <p className="text-white/20 text-[10px]">选择镜头查看详情</p>
                </div>
              )
            ) : (
              /* 版本历史 Tab */
              <div className="p-2 space-y-2">
                {isLoadingHistory && (
                  <div className="flex items-center justify-center py-4">
                    <Loader2 size={16} className="text-white/30 animate-spin" />
                  </div>
                )}
                {!isLoadingHistory && imageHistory.length === 0 ? (
                  <div className="flex flex-col items-center justify-center h-40 text-center px-2">
                    <ImageIcon size={24} className="text-white/10 mb-2" />
                    <p className="text-white/20 text-[10px]">暂无版本</p>
                  </div>
                ) : (
                  imageHistory.map((version) => (
                    <motion.div
                      key={version.version}
                      whileHover={{ scale: 1.02 }}
                      whileTap={{ scale: 0.98 }}
                      onClick={() => setSelectedVersion(version.version)}
                      className={`relative w-full aspect-video rounded-lg overflow-hidden cursor-pointer group transition-all ${
                        selectedVersion === version.version
                          ? 'ring-2 ring-amber-500 ring-offset-1 ring-offset-[#0a0a0c]'
                          : 'hover:ring-1 hover:ring-white/20'
                      }`}
                    >
                      {getDisplayImageUrl(version.image_path, version.image_url) ? (
                        <img
                          src={getDisplayImageUrl(version.image_path, version.image_url)!}
                          alt={`版本 ${version.version}`}
                          className="w-full h-full object-cover"
                        />
                      ) : (
                        <div className="w-full h-full bg-white/[0.03] flex items-center justify-center">
                          <ImageIcon size={16} className="text-white/10" />
                        </div>
                      )}

                      {/* 版本号标签 */}
                      <div className="absolute bottom-1 left-1 px-1.5 py-0.5 bg-black/70 backdrop-blur-sm rounded text-[9px] text-white/80 font-medium">
                        v{version.version}
                      </div>

                      {/* 当前版本标记 */}
                      {version.is_current && (
                        <div className="absolute top-1 right-1 p-0.5 bg-amber-500 rounded">
                          <Star size={8} className="text-white" />
                        </div>
                      )}

                      {/* 悬浮操作按钮 */}
                      <div className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center gap-1">
                        {!version.is_current && (
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              handleSetCurrentVersion(version.version);
                            }}
                            className="p-1 bg-amber-500/80 hover:bg-amber-500 rounded text-white cursor-pointer"
                            title="设为当前版本"
                          >
                            <Check size={10} />
                          </button>
                        )}
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleDeleteVersion(version.version);
                          }}
                          className="p-1 bg-red-500/80 hover:bg-red-500 rounded text-white cursor-pointer"
                          title="删除版本"
                        >
                          <Trash2 size={10} />
                        </button>
                      </div>
                    </motion.div>
                  ))
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 底部：镜头列表 */}
      <div className="h-[180px] border-t border-white/[0.06] bg-[#0c0c0e] flex-shrink-0">
        <div className="h-full flex flex-col">
          {/* 列表标题 */}
          <div className="px-4 py-2 flex items-center justify-between border-b border-white/[0.04]">
            <div className="flex items-center gap-2 text-xs text-white/50">
              <Clapperboard size={12} />
              <span>分镜头列表</span>
              <span className="text-white/30">
                ({scenes.length}场景 · {allShots.length}镜头)
              </span>
            </div>
            <div className="flex items-center gap-2 text-xs text-white/30">
              {currentIndex >= 0 && (
                <span>
                  {currentIndex + 1} / {allShots.length}
                </span>
              )}
            </div>
          </div>

          {/* 镜头滚动列表 */}
          <div className="flex-1 overflow-x-auto hide-scrollbar">
            <div className="h-full flex items-center gap-3 px-4 py-3">
              {scenes.map((scene) => (
                <React.Fragment key={scene.id}>
                  {/* 场景分隔卡片 - 增强版 */}
                  <div className="flex-shrink-0 w-[140px] h-[110px] p-3 bg-gradient-to-br from-amber-500/10 to-orange-500/5 border border-amber-500/20 rounded-xl flex flex-col">
                    <div className="flex items-center gap-1.5 mb-1.5">
                      <Clapperboard size={12} className="text-amber-400" />
                      <span className="text-[11px] text-amber-400 font-medium">
                        场景 {scene.scene_id}
                      </span>
                    </div>
                    <p className="text-[10px] text-white/80 font-medium line-clamp-2 mb-1.5 flex-1">
                      {scene.scene_name || '未命名场景'}
                    </p>
                    <div className="flex items-center gap-2 text-[9px] text-white/40">
                      {scene.location && (
                        <span className="truncate max-w-[60px]" title={scene.location}>
                          📍{scene.location.split('·')[0]}
                        </span>
                      )}
                      {scene.time_of_day && (
                        <span>🕐{scene.time_of_day}</span>
                      )}
                    </div>
                    <div className="mt-1 text-[9px] text-white/30">
                      {scene.shots.length} 个镜头
                    </div>
                  </div>

                  {/* 场景下的镜头 */}
                  {scene.shots.map((shot) => {
                    const isSelected =
                      selectedShot?.scene.id === scene.id &&
                      selectedShot?.shot.id === shot.id;
                    const imageUrl = getDisplayImageUrl(shot.image_path, shot.image_url);
                    const hasDialogues = shot.dialogues && shot.dialogues.length > 0;

                    return (
                      <motion.div
                        key={shot.id}
                        whileHover={{ scale: 1.02, y: -2 }}
                        whileTap={{ scale: 0.98 }}
                        onClick={() => setSelectedShot({ scene, shot })}
                        className={`relative flex-shrink-0 w-[110px] h-[110px] rounded-xl overflow-hidden cursor-pointer group transition-all ${
                          isSelected
                            ? 'ring-2 ring-amber-500 ring-offset-2 ring-offset-[#0c0c0e]'
                            : 'hover:ring-1 hover:ring-white/20'
                        }`}
                      >
                        {imageUrl ? (
                          <img
                            src={imageUrl}
                            alt={`${scene.scene_id}-${shot.shot_number}`}
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <div className="w-full h-full bg-gradient-to-br from-white/[0.04] to-white/[0.02] flex flex-col items-center justify-center">
                            <Camera
                              size={20}
                              className="text-white/15 mb-1"
                            />
                            <span className="text-[10px] text-white/30">待生成</span>
                          </div>
                        )}

                        {/* 镜头编号 */}
                        <div className="absolute top-1.5 left-1.5 px-1.5 py-0.5 bg-black/70 backdrop-blur-sm rounded text-[10px] text-white/80 font-medium">
                          {scene.scene_id}-{shot.shot_number}
                        </div>

                        {/* 状态标记 */}
                        {shot.image_status === 'completed' && (
                          <div className="absolute top-1.5 right-1.5 p-1 bg-emerald-500/80 rounded">
                            <Check size={8} className="text-white" />
                          </div>
                        )}
                        {shot.image_status === 'generating' && (
                          <div className="absolute top-1.5 right-1.5 p-1 bg-amber-500/80 rounded">
                            <Loader2 size={8} className="text-white animate-spin" />
                          </div>
                        )}

                        {/* 对话数量标记 */}
                        {hasDialogues && (
                          <div className="absolute bottom-1.5 left-1.5 flex items-center gap-0.5 px-1 py-0.5 bg-blue-500/80 backdrop-blur-sm rounded">
                            <MessageCircle size={8} className="text-white" />
                            <span className="text-[8px] text-white font-medium">{shot.dialogues.length}</span>
                          </div>
                        )}

                        {/* 视频标记 */}
                        {(shot.video_url || shot.video_path) && (
                          <div className="absolute bottom-1.5 right-1.5 p-1 bg-black/60 backdrop-blur-sm rounded">
                            <Play size={10} className="text-emerald-400" />
                          </div>
                        )}

                        {/* 底部信息栏 - 常驻显示镜头类型 */}
                        <div className="absolute inset-x-0 bottom-0 px-1.5 py-1 bg-gradient-to-t from-black/90 via-black/60 to-transparent">
                          <p className="text-[9px] text-white/70 truncate text-center">
                            {shot.shot_type?.replace('镜头', '')}
                          </p>
                        </div>
                      </motion.div>
                    );
                  })}
                </React.Fragment>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* 浮动进度指示器（弹窗关闭时显示） */}
      <AnimatePresence>
        {isBatchGenerating && !showBatchModal && (
          <motion.div
            initial={{ opacity: 0, y: 20, scale: 0.9 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 20, scale: 0.9 }}
            onClick={() => setShowBatchModal(true)}
            className="fixed bottom-6 right-6 z-40 p-4 bg-[#0c0c0e] rounded-2xl border border-emerald-500/20 shadow-2xl shadow-black/40 cursor-pointer hover:border-emerald-500/40 transition-colors group"
          >
            <div className="flex items-center gap-3">
              <div className="relative">
                <div className="p-2 rounded-xl bg-gradient-to-br from-emerald-500/20 to-teal-500/20">
                  <Layers size={18} className="text-emerald-400" />
                </div>
                <div className="absolute -top-1 -right-1 w-3 h-3 bg-emerald-500 rounded-full animate-pulse" />
              </div>
              <div>
                <p className="text-white/80 text-sm font-medium">批量生成中</p>
                {batchProgress && (
                  <p className="text-white/40 text-xs">
                    {batchProgress.completed} / {batchProgress.total} 完成
                  </p>
                )}
              </div>
              <ChevronRight size={16} className="text-white/30 group-hover:text-white/60 transition-colors ml-2" />
            </div>
            {/* 进度条 */}
            {batchProgress && batchProgress.total > 0 && (
              <div className="mt-3 h-1.5 bg-white/[0.05] rounded-full overflow-hidden">
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${(batchProgress.completed / batchProgress.total) * 100}%` }}
                  transition={{ duration: 0.3, ease: 'easeOut' }}
                  className="h-full bg-gradient-to-r from-emerald-500 to-teal-500"
                />
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {/* 批量生成弹窗 */}
      <AnimatePresence>
        {showBatchModal && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
            onClick={() => setShowBatchModal(false)}
          >
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              onClick={(e) => e.stopPropagation()}
              className="w-[480px] bg-[#0c0c0e] rounded-2xl border border-white/[0.08] shadow-2xl overflow-hidden"
            >
              {/* 弹窗头部 */}
              <div className="px-6 py-4 border-b border-white/[0.06] flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="relative">
                    <div className="p-2 rounded-xl bg-gradient-to-br from-emerald-500/20 to-teal-500/20 border border-emerald-500/20">
                      <Layers size={18} className="text-emerald-400" />
                    </div>
                    {isBatchGenerating && (
                      <div className="absolute -top-1 -right-1 w-3 h-3 bg-emerald-500 rounded-full animate-pulse" />
                    )}
                  </div>
                  <div>
                    <h3 className="text-white font-medium">批量生成分镜图片</h3>
                    <p className="text-white/40 text-xs mt-0.5">
                      {isBatchGenerating ? '正在后台生成...' : '自动为待生成的镜头创建图片'}
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => setShowBatchModal(false)}
                  className="p-2 rounded-lg hover:bg-white/[0.05] text-white/40 hover:text-white/70 transition-colors cursor-pointer"
                  title={isBatchGenerating ? '最小化到右下角' : '关闭'}
                >
                  <X size={16} />
                </button>
              </div>

              {/* 弹窗内容 */}
              <div className="px-6 py-5">
                {isBatchGenerating ? (
                  <div className="space-y-4">
                    <div className="flex items-center gap-3">
                      <Loader2 size={20} className="text-emerald-400 animate-spin" />
                      <span className="text-white/80">
                        {batchProgress?.currentStep || '正在生成中...'}
                      </span>
                    </div>
                    
                    {batchProgress && (
                      <>
                        <div className="h-2 bg-white/[0.05] rounded-full overflow-hidden">
                          <motion.div
                            initial={{ width: 0 }}
                            animate={{ width: `${batchProgress.total > 0 ? (batchProgress.completed / batchProgress.total) * 100 : 0}%` }}
                            transition={{ duration: 0.3, ease: 'easeOut' }}
                            className="h-full bg-gradient-to-r from-emerald-500 to-teal-500"
                          />
                        </div>
                        <div className="flex items-center justify-between text-xs text-white/50">
                          <span>进度: {batchProgress.completed} / {batchProgress.total}</span>
                          <span className="flex items-center gap-3">
                            <span className="flex items-center gap-1">
                              <CheckCircle2 size={12} className="text-emerald-400" />
                              {batchProgress.success}
                            </span>
                            {batchProgress.failed > 0 && (
                              <span className="flex items-center gap-1">
                                <AlertCircle size={12} className="text-red-400" />
                                {batchProgress.failed}
                              </span>
                            )}
                          </span>
                        </div>
                      </>
                    )}
                    
                    <p className="text-white/30 text-xs">
                      💡 可以关闭此窗口，进度会在右下角显示
                    </p>
                  </div>
                ) : batchResult ? (
                  <div className="space-y-4">
                    {/* 完成状态 */}
                    <div className="flex items-center gap-3">
                      {batchResult.success ? (
                        <div className="p-2 rounded-xl bg-emerald-500/10 border border-emerald-500/20">
                          <CheckCircle2 size={20} className="text-emerald-400" />
                        </div>
                      ) : (
                        <div className="p-2 rounded-xl bg-red-500/10 border border-red-500/20">
                          <AlertCircle size={20} className="text-red-400" />
                        </div>
                      )}
                      <div>
                        <p className="text-white font-medium">
                          {batchResult.success ? '批量生成完成' : '生成出现问题'}
                        </p>
                        <p className="text-white/50 text-sm">{batchResult.message}</p>
                      </div>
                    </div>

                    {/* 统计信息 */}
                    <div className="grid grid-cols-3 gap-3">
                      <div className="p-3 bg-white/[0.02] rounded-xl border border-white/[0.06]">
                        <p className="text-white/40 text-xs mb-1">总数</p>
                        <p className="text-white text-lg font-medium">{batchResult.total}</p>
                      </div>
                      <div className="p-3 bg-emerald-500/5 rounded-xl border border-emerald-500/10">
                        <p className="text-emerald-400/60 text-xs mb-1">成功</p>
                        <p className="text-emerald-400 text-lg font-medium">{batchResult.success_count}</p>
                      </div>
                      <div className="p-3 bg-red-500/5 rounded-xl border border-red-500/10">
                        <p className="text-red-400/60 text-xs mb-1">失败</p>
                        <p className="text-red-400 text-lg font-medium">{batchResult.failed_count}</p>
                      </div>
                    </div>

                    {/* 失败详情（如果有） */}
                    {batchResult.results?.filter(r => !r.success).length ? (
                      <div className="max-h-[150px] overflow-y-auto custom-scrollbar space-y-2">
                        <p className="text-white/50 text-xs">失败的镜头:</p>
                        {batchResult.results.filter(r => !r.success).map((result, idx) => (
                          <div key={idx} className="p-2 bg-red-500/5 rounded-lg border border-red-500/10 text-xs">
                            <span className="text-red-300">镜头 {result.shot_id}</span>
                            <span className="text-white/30 mx-2">·</span>
                            <span className="text-white/40">{result.error}</span>
                          </div>
                        ))}
                      </div>
                    ) : null}
                  </div>
                ) : (
                  <div className="text-center py-4">
                    <Loader2 size={24} className="text-white/30 animate-spin mx-auto" />
                    <p className="text-white/40 text-sm mt-2">准备中...</p>
                  </div>
                )}
              </div>

              {/* 弹窗底部 */}
              {!isBatchGenerating && batchResult && (
                <div className="px-6 py-4 border-t border-white/[0.06]">
                  <button
                    onClick={() => setShowBatchModal(false)}
                    className="w-full py-2.5 bg-white/[0.05] hover:bg-white/[0.08] text-white/80 rounded-xl transition-colors cursor-pointer"
                  >
                    关闭
                  </button>
                </div>
              )}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

