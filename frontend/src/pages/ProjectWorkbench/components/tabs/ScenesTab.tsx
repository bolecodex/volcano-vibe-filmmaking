/**
 * ScenesTab - 场景列表 Tab 组件
 * 
 * 展示场景列表，支持生成图片、编辑场景信息、查看历史版本等功能
 */
import React, { useState, useCallback, useRef, useEffect, useMemo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Loader2,
  MapPin,
  Plus,
  Image as ImageIcon,
  Sparkles,
  ChevronDown,
  Trash2,
  Share2,
  Check,
  Download,
} from 'lucide-react';
import { api } from '@/services/api';
import { useNotificationContext } from '@/contexts/NotificationContext';
import {
  SSE_EVENTS,
  type AssetGeneratedPayload,
  type AssetFailedPayload,
  type SceneAngleGeneratingPayload,
  type SceneAngleCompletedPayload,
  type SceneAngleFailedPayload,
} from '@/constants/sseEvents';
import type { SceneWithImages } from '@/types/novelAnalyzer';
import EntityImageHistoryModal from '@/components/EntityImageHistoryModal';
import SceneAngleThumbnails, { type CameraAngleItem } from '@/components/SceneAngleThumbnails';
import ImageLightbox from '@/components/ImageLightbox';
import ConfirmModal from '@/components/ConfirmModal';
import AddSceneModal from '@/components/AddSceneModal';
import EditSceneModal from '@/components/EditSceneModal';
import ImportPublicScenesModal from '@/components/ImportPublicScenesModal';
import { getImageUrl } from '@/utils/imageUrl';

// 容器动画变体
const containerVariants = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.06 },
  },
};

// 卡片动画变体
const cardVariants = {
  hidden: { opacity: 0, y: 20, scale: 0.95 },
  show: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: { type: 'spring', stiffness: 300, damping: 24 },
  },
};

// 刷新范围类型
type RefreshScope = 'characters' | 'props' | 'scenes' | 'storyboard' | 'all';

interface ScenesTabProps {
  analysisId: string | null;
  scenes: SceneWithImages[];
  setScenes: React.Dispatch<React.SetStateAction<SceneWithImages[]>>;
  isLoading: boolean;
  onRefresh: (scope?: RefreshScope) => void;
  hasStyleAnchor?: boolean;      // 项目是否有风格锚点
  projectStyleName?: string;     // 项目风格名称
  onFocusScene?: (scene: { id: number; name: string } | null) => void;  // 聚焦场景回调
}

export default function ScenesTab({
  analysisId,
  scenes,
  setScenes,
  isLoading,
  onRefresh,
  hasStyleAnchor = false,
  projectStyleName = '',
  onFocusScene,
}: ScenesTabProps) {
  const [searchQuery, setSearchQuery] = useState('');
  const [generatingIds, setGeneratingIds] = useState<Set<number>>(new Set());
  const [focusedSceneId, setFocusedSceneId] = useState<number | null>(null);
  const [isBatchGenerating, setIsBatchGenerating] = useState(false);
  const [showMainBatchMenu, setShowMainBatchMenu] = useState(false);
  const [showAngleBatchMenu, setShowAngleBatchMenu] = useState(false);
  const mainBatchMenuRef = useRef<HTMLDivElement>(null);
  const angleBatchMenuRef = useRef<HTMLDivElement>(null);


  // 图片放大弹窗状态
  const [showLightbox, setShowLightbox] = useState(false);
  const [lightboxSceneId, setLightboxSceneId] = useState<number | null>(null);
  const [lightboxIndex, setLightboxIndex] = useState(0);

  // 历史弹窗状态
  const [showHistory, setShowHistory] = useState(false);
  const [selectedScene, setSelectedScene] = useState<{
    id: number;
    name: string;
    angleIndex: number;  // -1 表示主图，>=0 表示角度图
    angleName: string;   // 角度名称
  } | null>(null);

  // 删除确认状态
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  // 添加场景弹窗状态
  const [showAddScene, setShowAddScene] = useState(false);

  // 从公共库导入弹窗状态
  const [showImportModal, setShowImportModal] = useState(false);

  // 编辑场景弹窗状态
  const [showEditScene, setShowEditScene] = useState(false);
  const [editingScene, setEditingScene] = useState<{
    id: number;
    name: string;
    prompt: string;
    imageUrl: string | null;
    angleIndex: number;  // -1 = 主图, >=0 = 角度
    angleName?: string;
  } | null>(null);

  // 正在重绘中的场景 ID 集合
  const [redrawingIds, setRedrawingIds] = useState<Set<number>>(new Set());

  // 发布到公共库相关状态
  const [publishingScene, setPublishingScene] = useState<{ id: number; name: string } | null>(null);
  const [publishTags, setPublishTags] = useState('');
  const [isPublishing, setIsPublishing] = useState(false);
  const [publishSuccess, setPublishSuccess] = useState(false);

  // 多角度视图状态
  // 记录每个场景当前选中的角度索引（-1 表示主图）
  const [selectedAngleByScene, setSelectedAngleByScene] = useState<Record<number, number>>({});
  // 正在生成角度图片的 ID 集合
  const [generatingAngleIds, setGeneratingAngleIds] = useState<Set<number>>(new Set());

  // SSE 通知订阅
  const { subscribe } = useNotificationContext();

  // 处理添加场景成功
  const handleAddSceneSuccess = useCallback((sceneId: number, isRedrawing: boolean) => {
    if (isRedrawing) {
      // 添加到重绘中集合
      setRedrawingIds((prev) => new Set(prev).add(sceneId));
    }
    // 刷新场景列表
    onRefresh('scenes');
  }, [onRefresh]);

  // 确认删除场景
  const confirmDeleteScene = useCallback(async () => {
    if (!confirmDeleteId || !analysisId || deletingId) return;

    setDeletingId(confirmDeleteId);
    setConfirmDeleteId(null);

    try {
      const response = await api.deleteProjectScene(analysisId, confirmDeleteId);
      if (response.success) {
        onRefresh('scenes');
      }
    } catch (err: any) {
      console.error('删除场景失败:', err);
    } finally {
      setDeletingId(null);
    }
  }, [confirmDeleteId, analysisId, deletingId, onRefresh]);

  // 发布场景到公共库
  const handlePublishScene = useCallback(async () => {
    if (!publishingScene || !analysisId || isPublishing) return;

    setIsPublishing(true);
    try {
      const response = await api.publishSceneToPublic(analysisId, publishingScene.id, publishTags);
      if (response.success) {
        setPublishSuccess(true);
        setTimeout(() => {
          setPublishingScene(null);
          setPublishTags('');
          setPublishSuccess(false);
        }, 1500);
      } else {
        console.error('发布失败:', response.message);
      }
    } catch (err) {
      console.error('发布失败:', err);
    } finally {
      setIsPublishing(false);
    }
  }, [publishingScene, analysisId, isPublishing, publishTags]);

  // ========== SSE 订阅：监听素材生成完成事件 ==========
  useEffect(() => {
    // 订阅素材生成完成事件
    const unsubGenerated = subscribe(SSE_EVENTS.ASSET.GENERATED, (payload) => {
      const { entity_type, entity_id, image_url, image_path, view_type } = payload as AssetGeneratedPayload & { view_type?: string };

      // 只处理场景类型的事件
      if (entity_type === 'scene') {
        // ✅ 检查是否为角度图（角度图有专门的 ANGLE_COMPLETED 事件处理）
        const isAngleImage = view_type && view_type.startsWith('angle_');

        // 从重绘中集合移除（不管是主图还是角度图都要移除）
        setRedrawingIds((prev) => {
          const next = new Set(prev);
          next.delete(entity_id);
          return next;
        });

        // 从生成中集合移除
        setGeneratingIds((prev) => {
          const next = new Set(prev);
          next.delete(entity_id);
          return next;
        });

        // ✅ 只有主图才更新场景的 image_path、image_url，避免角度图覆盖主图
        if (!isAngleImage) {
          setScenes((prev) =>
            prev.map((s) =>
              s.id === entity_id
                ? {
                  ...s,
                  image_path: image_path || (s as any).image_path,
                  image_url: image_url || (s as any).image_url,
                  image_status: 'completed' as const,
                  images: image_path || image_url
                    ? [
                      {
                        id: Date.now(),
                        path: image_path || '',
                        url: image_url || '',
                        is_current: true,
                        created_at: new Date().toISOString(),
                      },
                    ]
                    : s.images,
                }
                : s
            )
          );
        }

        // 如果是角度图，刷新数据获取最新状态
        if (isAngleImage) {
          onRefresh('scenes');
        }
      }
    });

    // 订阅素材生成失败事件
    const unsubFailed = subscribe(SSE_EVENTS.ASSET.FAILED, (payload) => {
      const { entity_type, entity_id, error } = payload as AssetFailedPayload;

      if (entity_type === 'scene') {
        console.warn('❌ ScenesTab: 场景图片生成失败', entity_id, error);

        // 从状态集合中移除
        setRedrawingIds((prev) => {
          const next = new Set(prev);
          next.delete(entity_id);
          return next;
        });
        setGeneratingIds((prev) => {
          const next = new Set(prev);
          next.delete(entity_id);
          return next;
        });

        // 更新场景状态为失败
        setScenes((prev) =>
          prev.map((s) =>
            s.id === entity_id
              ? { ...s, image_status: 'failed' as const }
              : s
          )
        );
      }
    });

    // ⭐ 订阅场景角度图开始生成事件
    const unsubAngleGenerating = subscribe(SSE_EVENTS.SCENE.ANGLE_GENERATING, (payload) => {
      const { scene_id, angle_id, angle_index, angle_name } = payload as SceneAngleGeneratingPayload;

      // 添加到生成中集合
      setGeneratingAngleIds((prev) => new Set(prev).add(angle_id));

      // 更新场景中角度的 status
      setScenes((prev) =>
        prev.map((s) =>
          s.id === scene_id
            ? {
              ...s,
              camera_angles: ((s as any).camera_angles || []).map((a: any) =>
                a.id === angle_id ? { ...a, status: 'generating' } : a
              ),
            }
            : s
        )
      );
    });

    // ⭐ 订阅场景角度图生成完成事件
    const unsubAngleCompleted = subscribe(SSE_EVENTS.SCENE.ANGLE_COMPLETED, (payload) => {
      const { scene_id, angle_id, angle_index, angle_name, image_url } = payload as SceneAngleCompletedPayload;

      // 从生成中集合移除
      setGeneratingAngleIds((prev) => {
        const next = new Set(prev);
        next.delete(angle_id);
        return next;
      });

      // 更新场景中角度的 status 和 image_url
      setScenes((prev) =>
        prev.map((s) =>
          s.id === scene_id
            ? {
              ...s,
              camera_angles: ((s as any).camera_angles || []).map((a: any) =>
                a.id === angle_id ? { ...a, status: 'completed', image_url } : a
              ),
            }
            : s
        )
      );
    });

    // ⭐ 订阅场景角度图生成失败事件
    const unsubAngleFailed = subscribe(SSE_EVENTS.SCENE.ANGLE_FAILED, (payload) => {
      const { scene_id, angle_id, angle_name, error } = payload as SceneAngleFailedPayload;
      console.warn('❌ ScenesTab: 角度图生成失败', scene_id, angle_name, error);

      // 从生成中集合移除
      setGeneratingAngleIds((prev) => {
        const next = new Set(prev);
        next.delete(angle_id);
        return next;
      });

      // 更新场景中角度的 status
      setScenes((prev) =>
        prev.map((s) =>
          s.id === scene_id
            ? {
              ...s,
              camera_angles: ((s as any).camera_angles || []).map((a: any) =>
                a.id === angle_id ? { ...a, status: 'failed' } : a
              ),
            }
            : s
        )
      );
    });

    return () => {
      unsubGenerated();
      unsubFailed();
      unsubAngleGenerating();
      unsubAngleCompleted();
      unsubAngleFailed();
    };
  }, [subscribe, setScenes, onRefresh]);

  // 点击外部关闭下拉菜单
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (mainBatchMenuRef.current && !mainBatchMenuRef.current.contains(event.target as Node)) {
        setShowMainBatchMenu(false);
      }
      if (angleBatchMenuRef.current && !angleBatchMenuRef.current.contains(event.target as Node)) {
        setShowAngleBatchMenu(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // ========== 初始化时根据 image_status 同步生成状态 ==========
  useEffect(() => {
    // 根据后端状态重新计算集合（同步模式，确保与后端状态一致）
    // pending: 队列等待中，generating: 正在生成，downloading: 正在下载
    const newGeneratingIds = new Set<number>();
    const newGeneratingAngleIds = new Set<number>();

    scenes.forEach((scene) => {
      const imageStatus = (scene as any).image_status;
      // generating, pending, downloading 都视为进行中
      if (imageStatus === 'generating' || imageStatus === 'pending' || imageStatus === 'downloading') {
        newGeneratingIds.add(scene.id);
      }

      // 遍历角度图，检查是否有进行中的角度
      const cameraAngles = (scene as any).camera_angles || [];
      cameraAngles.forEach((angle: any) => {
        if (angle.status === 'generating' || angle.status === 'pending' || angle.status === 'downloading') {
          newGeneratingAngleIds.add(angle.id);
        }
      });
    });

    // 直接替换集合，确保与后端状态同步（移除已完成的 ID）
    setGeneratingIds(newGeneratingIds);
    setGeneratingAngleIds(newGeneratingAngleIds);
  }, [scenes]);

  // 过滤场景（兼容两种数据格式）
  const filteredScenes = scenes.filter((scene) => {
    const name = (scene as any).name || scene.elementCtx?.name || '';
    return name.toLowerCase().includes(searchQuery.toLowerCase());
  });

  // 获取批量操作统计数据
  const batchStats = useMemo(() => {
    let pendingMainCount = 0;   // 没有主图的场景数
    let pendingAngleCount = 0;  // 有主图但没有角度图的任务数
    let totalAngleCount = 0;    // 有主图的场景的角度图总数
    let scenesWithMainImage = 0; // 有主图的场景数

    scenes.forEach((s) => {
      const imagePath = (s as any).image_path;
      const imageUrl = (s as any).image_url;
      const currentImage = s.images?.find((img: any) => img.is_current);
      const hasMainImage = imagePath || imageUrl || currentImage?.path || currentImage?.url;
      const cameraAngles = (s as any).camera_angles || [];

      if (!hasMainImage) {
        pendingMainCount++;
      } else {
        // 只统计有主图的场景的角度
        scenesWithMainImage++;
        totalAngleCount += cameraAngles.length;
        pendingAngleCount += cameraAngles.filter((a: any) => !a.image_url).length;
      }
    });

    return {
      pendingMainCount,
      totalSceneCount: scenes.length,
      pendingAngleCount,
      totalAngleCount,
      scenesWithMainImage,
    };
  }, [scenes]);

  // 生成单个场景图片（异步模式，依赖 SSE 事件更新状态）
  const handleGenerateImage = useCallback(
    async (sceneId: number) => {
      if (!analysisId || generatingIds.has(sceneId)) return;

      // 获取场景的 prompt
      const scene = scenes.find((s) => s.id === sceneId);
      const scenePrompt = (scene as any)?.prompt || scene?.elementCtx?.prompt || '';

      // 添加到生成中集合
      setGeneratingIds((prev) => new Set(prev).add(sceneId));

      try {
        // 使用统一媒体生成接口（异步模式）
        const response = await api.generateMedia({
          prompt: scenePrompt || 'Scene background, high quality, detailed, cinematic lighting',
          model: 'seedream-4.5',
          mode: 't2i',
          aspect_ratio: '16:9',
          size: '2K',
          project_id: analysisId,
          entity_type: 'scene',
          entity_id: sceneId,
          sync: false,  // 异步模式
          priority: 5,
        });

        if (response.success && response.task_id) {
          // 任务提交成功，通过 SSE 事件监听结果
          // 不需要在这里等待，SSE 会推送完成事件
        } else {
          console.error('生成任务提交失败:', response);
          // 任务提交失败，从生成中集合移除
          setGeneratingIds((prev) => {
            const next = new Set(prev);
            next.delete(sceneId);
            return next;
          });
        }
      } catch (err) {
        console.error('生成图片失败:', err);
        // 请求失败，从生成中集合移除
        setGeneratingIds((prev) => {
          const next = new Set(prev);
          next.delete(sceneId);
          return next;
        });
      }
      // 注意：不在 finally 中清除状态，而是在 SSE 事件回调中处理
    },
    [analysisId, generatingIds, scenes]
  );

  // 生成单个角度图片
  const handleGenerateAngleImage = useCallback(
    async (sceneId: number, angleId: number) => {
      if (!analysisId || generatingAngleIds.has(angleId)) return;

      setGeneratingAngleIds((prev) => new Set(prev).add(angleId));

      try {
        const response = await api.generateSceneAngleImage(sceneId, angleId, analysisId, {
          strength: 0.4, // 使用主图作为参考
        });

        if (response.success) {
          // 任务是异步的，需要等待完成后刷新
          // 这里设置一个简单的轮询来检查状态
          setTimeout(() => {
            onRefresh('scenes');
            setGeneratingAngleIds((prev) => {
              const next = new Set(prev);
              next.delete(angleId);
              return next;
            });
          }, 30000); // 30秒后刷新（实际应该监听任务完成事件）
        } else {
          console.error('生成角度图片失败:', response.message);
          setGeneratingAngleIds((prev) => {
            const next = new Set(prev);
            next.delete(angleId);
            return next;
          });
        }
      } catch (err) {
        console.error('生成角度图片失败:', err);
        setGeneratingAngleIds((prev) => {
          const next = new Set(prev);
          next.delete(angleId);
          return next;
        });
      }
    },
    [analysisId, generatingAngleIds, onRefresh]
  );

  // 切换场景的角度选择
  const handleSelectAngle = useCallback((sceneId: number, angleIndex: number) => {
    setSelectedAngleByScene((prev) => ({
      ...prev,
      [sceneId]: angleIndex,
    }));
  }, []);

  // 点击图片放大查看
  const handleImageClick = useCallback((sceneId: number, angleIndex: number) => {
    setLightboxSceneId(sceneId);
    setLightboxIndex(angleIndex === -1 ? 0 : angleIndex + 1); // -1是主图(index=0)，角度从1开始
    setShowLightbox(true);
  }, []);

  // 智能生成图片（根据当前选中的角度）
  const handleSmartGenerate = useCallback(
    async (sceneId: number, selectedAngle: number, cameraAngles: CameraAngleItem[], mainImageUrl: string | null) => {
      if (!analysisId) return;

      // 如果选中的是主图（-1），生成主图
      if (selectedAngle === -1) {
        handleGenerateImage(sceneId);
        return;
      }

      // 找到选中的角度数据
      const angle = cameraAngles.find((a) => a.angle_index === selectedAngle);
      if (!angle) {
        console.error('未找到角度数据');
        return;
      }

      // 如果没有主图，先生成主图，再生成角度图
      if (!mainImageUrl) {
        setGeneratingIds((prev) => new Set(prev).add(sceneId));

        try {
          // 获取场景的 prompt
          const scene = scenes.find((s) => s.id === sceneId);
          const scenePrompt = (scene as any)?.prompt || scene?.elementCtx?.prompt || '';

          const response = await api.generateSceneImage(analysisId, sceneId, {
            prompt: scenePrompt || 'Scene background, high quality, detailed, cinematic lighting',
            size: '2K',
            aspect_ratio: '16:9',
          });

          if (response.success) {
            // 刷新后再生成角度图（只刷新场景数据）
            onRefresh('scenes');
            // 等待一小段时间后生成角度图
            setTimeout(() => {
              handleGenerateAngleImage(sceneId, angle.id);
            }, 2000);
          }
        } catch (err) {
          console.error('生成主图失败:', err);
        } finally {
          setGeneratingIds((prev) => {
            const next = new Set(prev);
            next.delete(sceneId);
            return next;
          });
        }
        return;
      }

      // 有主图，直接生成角度图
      handleGenerateAngleImage(sceneId, angle.id);
    },
    [analysisId, handleGenerateImage, handleGenerateAngleImage, scenes, onRefresh]
  );

  // 批量生成
  type SceneBatchType = 'main_pending' | 'main_all' | 'angle_pending' | 'angle_all';

  const handleBatchGenerate = useCallback(async (batchType: SceneBatchType) => {
    if (!analysisId || isBatchGenerating) return;

    // 关闭下拉菜单
    setShowMainBatchMenu(false);
    setShowAngleBatchMenu(false);
    setIsBatchGenerating(true);

    try {
      const response = await api.batchGenerateSceneImages(analysisId, {
        batch_type: batchType,
        size: '2K',
        aspect_ratio: '16:9',
      });

      // ✅ 任务提交后立即清除按钮加载状态
      setIsBatchGenerating(false);

      if (response.success) {
        // 刷新场景数据以显示最新状态（SSE 也会推送更新）
        onRefresh('scenes');
      } else {
        console.error('批量生成失败:', response.message);
      }
    } catch (err) {
      console.error('批量生成失败:', err);
      setIsBatchGenerating(false);
    }
  }, [analysisId, isBatchGenerating, onRefresh]);

  // 加载中状态
  if (isLoading && scenes.length === 0) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex flex-col items-center gap-4"
        >
          <div className="relative">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-purple-500/20 to-pink-500/20 flex items-center justify-center">
              <Loader2 className="w-7 h-7 text-purple-400 animate-spin" />
            </div>
          </div>
          <span className="text-white/40 text-sm">正在提取场景信息...</span>
        </motion.div>
      </div>
    );
  }

  // 空状态 - 提供手动添加入口
  if (scenes.length === 0) {
    return (
      <div className="h-full flex flex-col">
        {/* 空状态主体 */}
        <div className="flex-1 flex items-center justify-center">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="text-center"
          >
            <div className="w-20 h-20 rounded-3xl bg-gradient-to-br from-purple-500/10 to-pink-500/10 border border-white/[0.06] flex items-center justify-center mx-auto mb-6">
              <MapPin size={32} className="text-purple-400/40" />
            </div>
            <p className="text-white/40 text-sm mb-6">暂无场景数据</p>
            
            {/* 操作按钮 */}
            <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => setShowAddScene(true)}
                className="flex items-center gap-2 px-5 py-2.5 rounded-xl
                         bg-gradient-to-r from-violet-600 to-fuchsia-600 
                         hover:from-violet-500 hover:to-fuchsia-500
                         text-white text-sm font-medium
                         shadow-lg shadow-violet-500/20
                         transition-all duration-200 cursor-pointer"
              >
                <Plus size={18} />
                <span>手动添加场景</span>
              </motion.button>
              
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => setShowImportModal(true)}
                className="flex items-center gap-2 px-5 py-2.5 rounded-xl
                         bg-white/[0.04] hover:bg-white/[0.08]
                         text-white/70 hover:text-white text-sm font-medium
                         border border-white/[0.06] hover:border-teal-500/30
                         transition-all duration-200 cursor-pointer"
              >
                <Download size={18} />
                <span>从公共库导入</span>
              </motion.button>
            </div>
            
            <p className="text-white/20 text-xs mt-6">或点击"开始分析"自动提取场景</p>
          </motion.div>
        </div>
        
        {/* 添加场景弹窗 */}
        {analysisId && (
          <AddSceneModal
            isOpen={showAddScene}
            onClose={() => setShowAddScene(false)}
            projectId={analysisId}
            hasStyleAnchor={hasStyleAnchor}
            projectStyleName={projectStyleName}
            onSuccess={handleAddSceneSuccess}
          />
        )}

        {/* 从公共库导入场景弹窗 */}
        {analysisId && (
          <ImportPublicScenesModal
            isOpen={showImportModal}
            onClose={() => setShowImportModal(false)}
            projectId={analysisId}
            onSuccess={() => onRefresh('scenes')}
          />
        )}
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* 精简工具栏 */}
      <div className="flex-shrink-0 px-4 py-2.5 border-b border-white/[0.04] flex items-center justify-between">
        <span className="text-white/50 text-sm">
          共 <span className="text-white/70">{scenes.length}</span> 个场景
        </span>

        <div className="flex items-center gap-2">
          {/* 主图批量操作 */}
          <div className="relative" ref={mainBatchMenuRef}>
            <motion.button
              whileHover={{ scale: 1.02, y: -1 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => {
                setShowMainBatchMenu(!showMainBatchMenu);
                setShowAngleBatchMenu(false);
              }}
              disabled={isBatchGenerating || scenes.length === 0}
              className="px-3 py-1.5 bg-gradient-to-r from-violet-600 to-fuchsia-600 hover:from-violet-500 hover:to-fuchsia-500 text-white text-xs font-medium rounded-full disabled:opacity-30 disabled:cursor-not-allowed transition-all cursor-pointer shadow-lg shadow-violet-500/20 flex items-center gap-1.5"
            >
              {isBatchGenerating ? (
                <span className="flex items-center gap-1.5">
                  <Loader2 size={12} className="animate-spin" />
                  生成中...
                </span>
              ) : (
                <>
                  <span>主图</span>
                  <ChevronDown size={12} className={`transition-transform ${showMainBatchMenu ? 'rotate-180' : ''}`} />
                </>
              )}
            </motion.button>

            {/* 主图下拉菜单 */}
            <AnimatePresence>
              {showMainBatchMenu && !isBatchGenerating && (
                <motion.div
                  initial={{ opacity: 0, y: -10, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -10, scale: 0.95 }}
                  transition={{ duration: 0.15 }}
                  className="absolute right-0 mt-2 w-44 bg-gray-800/95 backdrop-blur-sm border border-white/10 rounded-lg shadow-xl overflow-hidden z-50"
                >
                  <button
                    onClick={() => handleBatchGenerate('main_pending')}
                    disabled={batchStats.pendingMainCount === 0}
                    className="w-full px-4 py-2.5 text-left text-sm text-white/90 hover:bg-white/10 disabled:opacity-40 disabled:cursor-not-allowed transition-colors flex items-center justify-between"
                  >
                    <span>批量生成</span>
                    <span className={`text-xs px-2 py-0.5 rounded-full ${batchStats.pendingMainCount > 0 ? 'text-violet-400 bg-violet-500/20' : 'text-white/30 bg-white/5'}`}>
                      {batchStats.pendingMainCount}
                    </span>
                  </button>
                  <button
                    onClick={() => handleBatchGenerate('main_all')}
                    className="w-full px-4 py-2.5 text-left text-sm text-white/90 hover:bg-white/10 transition-colors flex items-center justify-between"
                  >
                    <span>批量重绘</span>
                    <span className="text-xs text-fuchsia-400 bg-fuchsia-500/20 px-2 py-0.5 rounded-full">
                      {batchStats.totalSceneCount}
                    </span>
                  </button>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* 角度图批量操作 */}
          <div className="relative" ref={angleBatchMenuRef}>
            <motion.button
              whileHover={{ scale: 1.02, y: -1 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => {
                setShowAngleBatchMenu(!showAngleBatchMenu);
                setShowMainBatchMenu(false);
              }}
              disabled={isBatchGenerating || scenes.length === 0}
              className="px-3 py-1.5 bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white text-xs font-medium rounded-full disabled:opacity-30 disabled:cursor-not-allowed transition-all cursor-pointer shadow-lg shadow-emerald-500/20 flex items-center gap-1.5"
            >
              {isBatchGenerating ? (
                <span className="flex items-center gap-1.5">
                  <Loader2 size={12} className="animate-spin" />
                  生成中...
                </span>
              ) : (
                <>
                  <span>角度图</span>
                  <ChevronDown size={12} className={`transition-transform ${showAngleBatchMenu ? 'rotate-180' : ''}`} />
                </>
              )}
            </motion.button>

            {/* 角度图下拉菜单 */}
            <AnimatePresence>
              {showAngleBatchMenu && !isBatchGenerating && (
                <motion.div
                  initial={{ opacity: 0, y: -10, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -10, scale: 0.95 }}
                  transition={{ duration: 0.15 }}
                  className="absolute right-0 mt-2 w-44 bg-gray-800/95 backdrop-blur-sm border border-white/10 rounded-lg shadow-xl overflow-hidden z-50"
                >
                  <button
                    onClick={() => handleBatchGenerate('angle_pending')}
                    disabled={batchStats.pendingAngleCount === 0}
                    className="w-full px-4 py-2.5 text-left text-sm text-white/90 hover:bg-white/10 disabled:opacity-40 disabled:cursor-not-allowed transition-colors flex items-center justify-between"
                  >
                    <span>批量生成</span>
                    <span className={`text-xs px-2 py-0.5 rounded-full ${batchStats.pendingAngleCount > 0 ? 'text-emerald-400 bg-emerald-500/20' : 'text-white/30 bg-white/5'}`}>
                      {batchStats.pendingAngleCount}
                    </span>
                  </button>
                  <button
                    onClick={() => handleBatchGenerate('angle_all')}
                    disabled={batchStats.totalAngleCount === 0}
                    className="w-full px-4 py-2.5 text-left text-sm text-white/90 hover:bg-white/10 disabled:opacity-40 disabled:cursor-not-allowed transition-colors flex items-center justify-between"
                  >
                    <span>批量重绘</span>
                    <span className={`text-xs px-2 py-0.5 rounded-full ${batchStats.totalAngleCount > 0 ? 'text-amber-400 bg-amber-500/20' : 'text-white/30 bg-white/5'}`}>
                      {batchStats.totalAngleCount}
                    </span>
                  </button>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
      </div>

      {/* 场景网格 */}
      <div className="flex-1 overflow-y-auto custom-scrollbar">
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="show"
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4 p-6"
        >
          {filteredScenes.map((scene) => {
            // 优先使用直接字段，兼容 elementCtx
            const name = (scene as any).name || scene.elementCtx?.name || '未知场景';
            const style = (scene as any).style || scene.elementCtx?.style || '';
            const prompt = (scene as any).prompt || scene.elementCtx?.prompt || '';
            const currentImage = scene.images?.find((img) => img.is_current);
            // 尝试多种图片路径（使用 getImageUrl 统一处理远程URL和本地路径）
            const imagePath = (scene as any).image_path;
            const imageUrlDirect = (scene as any).image_url;
            const thumbUrlDirect = (scene as any).thumbnail_url;

            // 兜底逻辑：优先使用远程URL，否则通过文件服务API访问本地路径
            const finalThumbUrl = thumbUrlDirect || (currentImage as any)?.thumbnail_url || getImageUrl(imageUrlDirect, imagePath);
            const finalFullUrl = getImageUrl(imageUrlDirect, imagePath) || getImageUrl(currentImage?.url, currentImage?.path);

            const mainImageUrl = finalThumbUrl || finalFullUrl;
            const imageStatus = (scene as any).image_status || 'none';
            // pending: 队列等待中，generating: 正在生成，downloading: 正在下载
            const isGenerating = generatingIds.has(scene.id) || imageStatus === 'generating' || imageStatus === 'pending';
            const isDownloading = imageStatus === 'downloading';

            // 获取多角度镜头数据（包含 status 字段）
            const cameraAngles: CameraAngleItem[] = ((scene as any).camera_angles || []).map((a: any) => ({
              id: a.id,
              angle_index: a.angle_index,
              angle_name: a.angle_name,
              shot_type: a.shot_type,
              prompt: a.prompt,
              image_url: a.image_url,
              status: a.status || 'none',  // 默认为 'none'（从未生成过）
            }));

            // 当前选中的角度索引（-1 表示主图）
            const selectedAngle = selectedAngleByScene[scene.id] ?? -1;

            // 根据选中的角度确定显示的图片
            // 如果选中了角度但角度没有图片，显示"待生成"而不是主图
            let displayImageUrl: string | null = null;
            if (selectedAngle === -1) {
              // 选中主图
              displayImageUrl = mainImageUrl;
            } else {
              // 选中角度图
              const selectedAngleData = cameraAngles.find(a => a.angle_index === selectedAngle);
              if (selectedAngleData?.image_url) {
                displayImageUrl = getImageUrl(selectedAngleData.image_url, null);
              }
              // 如果角度没有图片，displayImageUrl 保持 null，显示待生成
            }

            const imageUrl = displayImageUrl;

            // 判断当前选中的是主图还是角度图，是否有图片
            const isAngleSelected = selectedAngle >= 0;
            const hasCurrentImage = !!imageUrl;
            const selectedAngleData = isAngleSelected
              ? cameraAngles.find(a => a.angle_index === selectedAngle)
              : null;
            // 优先使用后端的 status 字段，兼容前端本地的 generatingAngleIds
            // pending: 队列等待中，generating: 正在生成，downloading: 正在下载
            const isAngleGenerating = isAngleSelected && selectedAngleData
              ? (selectedAngleData.status === 'generating' || selectedAngleData.status === 'pending' || generatingAngleIds.has(selectedAngleData.id))
              : false;
            const isAngleDownloading = isAngleSelected && selectedAngleData?.status === 'downloading';
            const isAngleFailed = isAngleSelected && selectedAngleData?.status === 'failed';
            const isRedrawing = redrawingIds.has(scene.id);
            const isInProgress = isGenerating || isDownloading;
            const isAngleInProgress = isAngleGenerating || isAngleDownloading;
            const isAnyGenerating = isInProgress || isAngleInProgress || isRedrawing;

            // 处理场景聚焦
            const handleSceneFocus = () => {
              setFocusedSceneId(scene.id);
              onFocusScene?.({ id: scene.id, name });
            };

            return (
              <motion.div
                key={scene.id}
                variants={cardVariants}
                whileHover={{ y: -4 }}
                onClick={handleSceneFocus}
                className=""
              >
                {/* 大图区域 - 独立的 group 控制悬浮操作按钮显示 */}
                <div
                  className="group/image relative aspect-video rounded-xl overflow-hidden bg-gradient-to-br from-white/[0.03] to-white/[0.01] border border-white/[0.06] hover:border-purple-500/30 transition-all cursor-pointer"
                  onClick={(e) => { e.stopPropagation(); handleImageClick(scene.id, selectedAngle); }}
                >
                  {/* 左上角发布按钮 - 悬浮显示 */}
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      setPublishingScene({ id: scene.id, name });
                    }}
                    className="absolute top-2 left-2 p-1.5 rounded-lg bg-black/60 hover:bg-emerald-600/90 backdrop-blur-sm opacity-0 group-hover/image:opacity-100 transition-all z-10 duration-200 transform hover:scale-105"
                    title="发布到公共库"
                  >
                    <Share2 size={14} className="text-white/90" />
                  </button>

                  {/* 右上角删除按钮 - 常显 */}
                  {deletingId !== scene.id && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setConfirmDeleteId(scene.id);
                      }}
                      className="absolute top-2 right-2 p-1.5 rounded-lg bg-black/60 
                        hover:bg-red-500/80 transition-colors z-10"
                    >
                      <Trash2 size={14} className="text-white/70 hover:text-white" />
                    </button>
                  )}

                  {/* 图片 */}
                  {imageUrl ? (
                    <img
                      src={imageUrl}
                      alt={name}
                      className="absolute inset-0 w-full h-full object-cover cursor-zoom-in"
                    />
                  ) : isAngleGenerating ? (
                    /* 角度图正在生成中 */
                    <div className="absolute inset-0 flex flex-col items-center justify-center bg-black/50">
                      <motion.div
                        animate={{ rotate: 360 }}
                        transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
                        className="w-12 h-12 rounded-full border-2 border-violet-500/30 border-t-violet-400 mb-3"
                      />
                      <span className="text-white/80 text-xs font-medium">
                        {selectedAngleData?.angle_name || '角度'} 生成中...
                      </span>
                    </div>
                  ) : isAngleFailed ? (
                    /* 角度图生成失败 */
                    <div className="absolute inset-0 flex flex-col items-center justify-center">
                      <ImageIcon size={32} className="text-red-400/40 mb-2" />
                      <span className="text-red-300/60 text-xs">
                        {selectedAngleData?.angle_name || '角度'} 生成失败
                      </span>
                      <span className="text-white/30 text-[10px] mt-1">点击重绘按钮重试</span>
                    </div>
                  ) : (
                    <div className="absolute inset-0 flex flex-col items-center justify-center">
                      <ImageIcon size={32} className="text-white/10 mb-2" />
                      <span className="text-white/20 text-xs">
                        {isAngleSelected ? `${selectedAngleData?.angle_name || '角度'} 待生成` : '主图待生成'}
                      </span>
                    </div>
                  )}

                  {/* 生成中/下载中覆盖层 - 居中显示 */}
                  <AnimatePresence>
                    {isAnyGenerating && (
                      <motion.div
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        className="absolute inset-0 bg-black/70 backdrop-blur-sm flex flex-col items-center justify-center"
                      >
                        <motion.div
                          animate={{ rotate: 360 }}
                          transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
                          className={`w-10 h-10 rounded-full border-2 mb-3 ${
                            (isDownloading || isAngleDownloading)
                              ? 'border-blue-500/30 border-t-blue-400'
                              : isRedrawing
                                ? 'border-cyan-500/30 border-t-cyan-400'
                                : 'border-purple-500/30 border-t-purple-400'
                          }`}
                        />
                        <span className="text-white/80 text-xs font-medium">
                          {isRedrawing 
                            ? '正在重绘中...' 
                            : (isDownloading || isAngleDownloading) 
                              ? '正在下载中...' 
                              : '图片生成中'}
                        </span>
                        <div className="flex items-center gap-1 mt-1.5">
                          {[0, 1, 2].map((i) => (
                            <motion.div
                              key={i}
                              className={`w-1 h-1 rounded-full ${
                                (isDownloading || isAngleDownloading) 
                                  ? 'bg-blue-400' 
                                  : isRedrawing 
                                    ? 'bg-cyan-400' 
                                    : 'bg-purple-400'
                              }`}
                              animate={{ opacity: [0.3, 1, 0.3] }}
                              transition={{ duration: 1, repeat: Infinity, delay: i * 0.2 }}
                            />
                          ))}
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>

                  {/* 悬浮操作层 - 编辑 | 重绘 | 图集 - 只在大图区域触发 */}
                  <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent opacity-0 group-hover/image:opacity-100 transition-opacity duration-200 flex items-end justify-center pb-3 pointer-events-none group-hover/image:pointer-events-auto">
                    <div className="flex items-center text-xs font-medium">
                      {/* 编辑 */}
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          const currentAngleName = isAngleSelected
                            ? cameraAngles.find(a => a.angle_index === selectedAngle)?.angle_name || '角度'
                            : '主图';
                          const currentAnglePrompt = isAngleSelected
                            ? cameraAngles.find(a => a.angle_index === selectedAngle)?.prompt || ''
                            : prompt;
                          setEditingScene({
                            id: scene.id,
                            name: isAngleSelected ? currentAngleName : name,
                            prompt: currentAnglePrompt,
                            imageUrl,
                            angleIndex: selectedAngle,
                            angleName: currentAngleName,
                          });
                          setShowEditScene(true);
                        }}
                        className="px-3 py-1.5 text-white/70 hover:text-white hover:bg-white/10 rounded-l-md transition-colors cursor-pointer"
                      >
                        编辑
                      </button>
                      <span className="text-white/20">|</span>
                      {/* 重绘 */}
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          handleSmartGenerate(scene.id, selectedAngle, cameraAngles, mainImageUrl);
                        }}
                        disabled={isAnyGenerating}
                        className="px-3 py-1.5 text-purple-300 hover:text-purple-200 hover:bg-purple-500/10 transition-colors disabled:opacity-50 cursor-pointer"
                      >
                        重绘
                      </button>
                      {/* 图集 - 仅有图片时显示 */}
                      {imageUrl && (
                        <>
                          <span className="text-white/20">|</span>
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              const angleName = isAngleSelected
                                ? cameraAngles.find(a => a.angle_index === selectedAngle)?.angle_name || '角度'
                                : '主图';
                              setSelectedScene({
                                id: scene.id,
                                name,
                                angleIndex: selectedAngle,
                                angleName,
                              });
                              setShowHistory(true);
                            }}
                            className="px-3 py-1.5 text-white/70 hover:text-white hover:bg-white/10 rounded-r-md transition-colors cursor-pointer relative"
                          >
                            图集
                            {((scene as any).image_version_count || 0) > 1 && (
                              <span className="absolute -top-1.5 -right-0.5 min-w-[16px] h-4 px-1 rounded-full bg-purple-500 text-[10px] text-white flex items-center justify-center font-medium">
                                {(scene as any).image_version_count}
                              </span>
                            )}
                          </button>
                        </>
                      )}
                    </div>
                  </div>

                </div>

                {/* 多角度缩略图 - 始终显示 */}
                <SceneAngleThumbnails
                  mainImageUrl={mainImageUrl}
                  cameraAngles={cameraAngles}
                  selectedIndex={selectedAngle}
                  onSelect={(index) => handleSelectAngle(scene.id, index)}
                  onGenerateAngle={(angleId) => handleGenerateAngleImage(scene.id, angleId)}
                  generatingAngleIds={generatingAngleIds}
                  disabled={isGenerating}
                />

                {/* 场景信息 */}
                <div className="mt-2">
                  <h3 className="text-sm font-medium text-white truncate transition-colors">
                    {name}
                  </h3>
                  <p className="text-xs text-white/40 mt-1 line-clamp-2">{prompt}</p>
                </div>
              </motion.div>
            );
          })}

          {/* 添加场景卡片 */}
          <motion.div
            variants={cardVariants}
            whileHover={{ scale: 1.02 }}
            onClick={() => setShowAddScene(true)}
            className="group/add aspect-video rounded-xl border-2 border-dashed border-white/[0.08] hover:border-purple-500/30 flex flex-col items-center justify-center cursor-pointer transition-all"
          >
            <div className="w-12 h-12 rounded-xl bg-white/[0.03] group-hover/add:bg-purple-500/10 flex items-center justify-center mb-3 transition-colors">
              <Plus size={24} className="text-white/20 group-hover/add:text-purple-400 transition-colors" />
            </div>
            <span className="text-white/30 group-hover/add:text-purple-300 text-sm transition-colors">
              添加场景
            </span>
          </motion.div>

          {/* 从公共库导入卡片 */}
          <motion.div
            variants={cardVariants}
            whileHover={{ scale: 1.02 }}
            onClick={() => setShowImportModal(true)}
            className="group/import aspect-video rounded-xl border-2 border-dashed border-white/[0.08] hover:border-teal-500/30 flex flex-col items-center justify-center cursor-pointer transition-all"
          >
            <div className="w-12 h-12 rounded-xl bg-white/[0.03] group-hover/import:bg-teal-500/10 flex items-center justify-center mb-3 transition-colors">
              <Download size={24} className="text-white/20 group-hover/import:text-teal-400 transition-colors" />
            </div>
            <span className="text-white/30 group-hover/import:text-teal-300 text-sm transition-colors">
              从公共库导入
            </span>
          </motion.div>
        </motion.div>
      </div>

      {/* 图片放大弹窗 */}
      {(() => {
        // 构建当前场景的图片列表
        const currentScene = lightboxSceneId !== null
          ? scenes.find(s => s.id === lightboxSceneId)
          : null;

        if (!currentScene) return null;

        const mainImageUrl = currentScene.image_url || currentScene.image_path;
        const mainImageStatus = (currentScene as any).image_status || 'none';
        const cameraAngles = currentScene.camera_angles || [];

        // 确定主图状态：如果有 generating 状态的资源，显示 generating
        const isMainGenerating = generatingIds.has(currentScene.id) || redrawingIds.has(currentScene.id);
        const mainStatus = isMainGenerating ? 'generating' : mainImageStatus;

        const lightboxImages = [
          // 主图
          { url: mainImageUrl, label: '主图', isMain: true, status: mainStatus as any },
          // 角度图
          ...cameraAngles.map(angle => {
            // 确定角度状态：只有 'generating' 才表示正在生成
            const isAngleGenerating = generatingAngleIds.has(angle.id) || angle.status === 'generating';
            const angleStatus = isAngleGenerating ? 'generating' : (angle.status || 'none');
            return {
              url: angle.image_url,
              label: angle.angle_name,
              isMain: false,
              status: angleStatus as any,
            };
          })
        ];

        return (
          <ImageLightbox
            isOpen={showLightbox}
            images={lightboxImages}
            currentIndex={lightboxIndex}
            onIndexChange={(index) => {
              setLightboxIndex(index);
              // 同步更新外部选中状态
              if (lightboxSceneId !== null) {
                const angleIndex = index === 0 ? -1 : index - 1;
                setSelectedAngleByScene(prev => ({
                  ...prev,
                  [lightboxSceneId]: angleIndex,
                }));
              }
            }}
            onClose={() => {
              setShowLightbox(false);
              setLightboxSceneId(null);
            }}
          />
        );
      })()}

      {/* 历史图片弹窗 - 根据当前选择的角度显示对应历史 */}
      {analysisId && selectedScene && (
        <EntityImageHistoryModal
          isOpen={showHistory}
          onClose={() => {
            setShowHistory(false);
            setSelectedScene(null);
          }}
          analysisId={analysisId}
          entityType="scene"
          entityId={selectedScene.id}
          entityName={`${selectedScene.name} · ${selectedScene.angleName}`}
          viewType={selectedScene.angleIndex === -1 ? 'wide' : `angle_${selectedScene.angleIndex}`}
          onVersionChange={onRefresh}
        />
      )}

      {/* 删除确认弹窗 */}
      <ConfirmModal
        isOpen={confirmDeleteId !== null}
        message="确定要删除该场景吗？这将同时删除所有关联的分镜。此操作无法撤销。"
        confirmText="删除"
        cancelText="取消"
        confirmType="danger"
        onConfirm={confirmDeleteScene}
        onCancel={() => setConfirmDeleteId(null)}
      />

      {/* 添加场景弹窗 */}
      {analysisId && (
        <AddSceneModal
          isOpen={showAddScene}
          onClose={() => setShowAddScene(false)}
          projectId={analysisId}
          hasStyleAnchor={hasStyleAnchor}
          projectStyleName={projectStyleName}
          onSuccess={handleAddSceneSuccess}
        />
      )}

      {/* 从公共库导入场景弹窗 */}
      {analysisId && (
        <ImportPublicScenesModal
          isOpen={showImportModal}
          onClose={() => setShowImportModal(false)}
          projectId={analysisId}
          onSuccess={() => onRefresh('scenes')}
        />
      )}

      {/* 编辑场景弹窗 */}
      {editingScene && (
        <EditSceneModal
          isOpen={showEditScene}
          onClose={() => {
            setShowEditScene(false);
            setEditingScene(null);
          }}
          sceneId={editingScene.id}
          initialName={editingScene.name}
          initialPrompt={editingScene.prompt}
          imageUrl={editingScene.imageUrl}
          angleIndex={editingScene.angleIndex}
          angleName={editingScene.angleName}
          onSuccess={() => onRefresh('scenes')}
        />
      )}

      {/* 发布到公共库弹窗 */}
      <AnimatePresence>
        {publishingScene && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
            onClick={() => {
              if (!isPublishing) {
                setPublishingScene(null);
                setPublishTags('');
              }
            }}
          >
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              onClick={(e) => e.stopPropagation()}
              className="bg-gray-800 border border-white/10 rounded-2xl p-6 w-96 shadow-2xl"
            >
              {publishSuccess ? (
                <div className="flex flex-col items-center py-4">
                  <div className="w-14 h-14 rounded-full bg-emerald-500/20 flex items-center justify-center mb-4">
                    <Check size={28} className="text-emerald-400" />
                  </div>
                  <h3 className="text-lg font-semibold text-white">发布成功！</h3>
                  <p className="text-sm text-white/50 mt-1">场景已添加到公共场景库</p>
                </div>
              ) : (
                <>
                  <div className="flex items-center gap-3 mb-5">
                    <div className="w-10 h-10 rounded-xl bg-emerald-500/20 flex items-center justify-center">
                      <Share2 size={20} className="text-emerald-400" />
                    </div>
                    <div>
                      <h3 className="text-lg font-semibold text-white">发布到公共库</h3>
                      <p className="text-xs text-white/50">将场景「{publishingScene.name}」分享给其他项目使用</p>
                    </div>
                  </div>

                  <div className="mb-5">
                    <label className="block text-sm text-white/70 mb-2">标签（可选，逗号分隔）</label>
                    <input
                      type="text"
                      value={publishTags}
                      onChange={(e) => setPublishTags(e.target.value)}
                      placeholder="如：室内,现代,都市"
                      className="w-full px-4 py-2.5 bg-white/5 border border-white/10 rounded-lg text-sm text-white placeholder:text-white/30 focus:outline-none focus:border-emerald-500/50 transition-colors"
                    />
                  </div>

                  <div className="flex gap-3">
                    <button
                      onClick={() => {
                        setPublishingScene(null);
                        setPublishTags('');
                      }}
                      disabled={isPublishing}
                      className="flex-1 px-4 py-2.5 bg-white/5 hover:bg-white/10 text-white/70 rounded-lg text-sm font-medium transition-colors disabled:opacity-50"
                    >
                      取消
                    </button>
                    <button
                      onClick={handlePublishScene}
                      disabled={isPublishing}
                      className="flex-1 px-4 py-2.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-sm font-medium transition-colors disabled:opacity-50 flex items-center justify-center gap-2"
                    >
                      {isPublishing ? (
                        <>
                          <Loader2 size={14} className="animate-spin" />
                          发布中...
                        </>
                      ) : (
                        '确认发布'
                      )}
                    </button>
                  </div>
                </>
              )}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

