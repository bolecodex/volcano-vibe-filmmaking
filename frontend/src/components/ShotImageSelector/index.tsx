/**
 * ShotImageSelector - 分镜图片选择悬浮窗组件
 * 
 * 按分镜分组显示图片（参考剪辑页面素材库布局）
 * 支持两种数据范围：
 * - currentShot: 只显示当前分镜的图片（含历史版本）
 * - allShots: 显示所有分镜的图片（含历史版本），按 "S场景 #镜头" 分组
 */
import React, { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import { X, Image as ImageIcon, Loader2 } from 'lucide-react';
import { getImageUrl } from '@/utils/imageUrl';

// ===== 类型定义 =====

/** 分镜图片数据 */
export interface ShotImageItem {
  id: string;                // 唯一标识
  shotId: number;
  assetId?: string;          // 版本 ID
  path: string | null;
  url: string | null;
  label: string;             // 显示标签：如 "S1-镜头2"
  sceneNumber: number;
  shotNumber: number;
  isMain: boolean;           // 是否为主图
  status?: string;           // 图片状态：completed/generating/failed
}

/** 分镜分组 */
interface ShotGroup {
  shotId: number;
  sceneNumber: number;
  shotNumber: number;
  label: string;             // "S5 #1" 格式
  images: ShotImageItem[];
}

/** 组件 Props */
export interface ShotImageSelectorProps {
  /** 是否显示 */
  visible: boolean;
  /** 关闭回调 */
  onClose: () => void;
  /** 选中图片回调 */
  onSelect: (image: ShotImageItem) => void;
  /** 选择器标题 */
  title?: string;
  /** 数据范围 */
  scope: 'currentShot' | 'allShots';
  /** 当前分镜 ID */
  currentShotId?: number;
  /** 所有分镜数据 */
  allShots: Array<{
    scene: { id: number; scene_id: number };
    shot: {
      id: number;
      shot_number: number;
      image_path?: string | null;
      image_url?: string | null;
    };
  }>;
  /** 当前分镜的图片版本列表（用于 currentShot 模式） */
  currentShotVersions?: Array<{
    asset_id: string;
    file_path?: string | null;
    file_url?: string | null;
    thumbnail_url?: string | null;
    status?: string;
    is_current?: boolean;
  }>;
  /** 异步加载分镜图片版本函数（用于 allShots 模式懒加载） */
  loadShotVersions?: (shotId: number) => Promise<Array<{
    asset_id: string;
    file_path?: string | null;
    file_url?: string | null;
    thumbnail_url?: string | null;
    status?: string;
    is_current?: boolean;
  }>>;
  /** 定位锚点元素 */
  anchorRef?: React.RefObject<HTMLElement | null>;
}

// ===== 组件实现 =====

export const ShotImageSelector: React.FC<ShotImageSelectorProps> = ({
  visible,
  onClose,
  onSelect,
  title = '选择图片',
  scope,
  currentShotId,
  allShots,
  currentShotVersions,
  loadShotVersions,
  anchorRef,
}) => {
  // 悬浮窗位置
  const [position, setPosition] = useState({ top: 0, left: 0 });
  // 悬浮窗引用
  const popupRef = useRef<HTMLDivElement>(null);
  // 已加载的版本数据（allShots 模式）
  const [loadedVersions, setLoadedVersions] = useState<Map<number, ShotImageItem[]>>(new Map());
  // 是否正在初始化加载
  const [initialLoading, setInitialLoading] = useState(false);
  // 加载进度
  const [loadProgress, setLoadProgress] = useState({ loaded: 0, total: 0 });

  // 计算悬浮窗位置
  useEffect(() => {
    if (visible && anchorRef?.current) {
      const rect = anchorRef.current.getBoundingClientRect();
      const viewportWidth = window.innerWidth;
      const viewportHeight = window.innerHeight;
      const popupWidth = 360;
      const popupHeight = 450;
      
      // 顶部留出空间给 tab 栏，避免被遮挡
      const minTop = 120;

      let left = rect.left;
      let top = rect.bottom + 8;

      // 右边界检测
      if (left + popupWidth > viewportWidth - 20) {
        left = viewportWidth - popupWidth - 20;
      }
      
      // 下边界检测：如果下方空间不够，尝试显示在上方
      if (top + popupHeight > viewportHeight - 20) {
        const topAbove = rect.top - popupHeight - 8;
        if (topAbove >= minTop) {
          top = topAbove;
        } else {
          top = Math.min(top, viewportHeight - popupHeight - 20);
        }
      }
      
      left = Math.max(20, left);
      top = Math.max(minTop, top);

      setPosition({ top, left });
    }
  }, [visible, anchorRef]);

  // 点击外部关闭
  useEffect(() => {
    if (!visible) return;

    const handleClickOutside = (e: MouseEvent) => {
      if (popupRef.current && !popupRef.current.contains(e.target as Node)) {
        onClose();
      }
    };

    const timer = setTimeout(() => {
      document.addEventListener('mousedown', handleClickOutside);
    }, 100);

    return () => {
      clearTimeout(timer);
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [visible, onClose]);

  // 按 ESC 关闭
  useEffect(() => {
    if (!visible) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [visible, onClose]);

  // allShots 模式：加载所有分镜的版本
  useEffect(() => {
    if (!visible || scope !== 'allShots' || !loadShotVersions) return;
    
    // 防止重复加载
    let cancelled = false;
    
    const loadAllVersions = async () => {
      setInitialLoading(true);
      
      // 获取所有分镜（不仅仅是有图片的）
      const allShotsList = allShots;
      setLoadProgress({ loaded: 0, total: allShotsList.length });
      
      // 使用临时 Map 收集结果
      const resultsMap = new Map<number, ShotImageItem[]>();
      
      // 并行加载所有分镜的版本（限制并发数为 8）
      const batchSize = 8;
      for (let i = 0; i < allShotsList.length && !cancelled; i += batchSize) {
        const batch = allShotsList.slice(i, i + batchSize);
        
        const batchResults = await Promise.all(batch.map(async (shot) => {
          try {
            const versions = await loadShotVersions(shot.shot.id);
            const groupLabel = `S${shot.scene.scene_id} #${shot.shot.shot_number}`;
            
            // 过滤并转换版本数据
            // path: 本地绝对路径（用于提交任务和页面展示）
            // url: 远程 URL（备选，用于页面展示）
            const versionItems: ShotImageItem[] = versions
              .filter(v => v.status === 'completed' || !v.status)
              .map((v) => ({
                id: `shot_${shot.shot.id}_${v.asset_id}`,
                shotId: shot.shot.id,
                assetId: v.asset_id,
                path: v.file_path || null,      // 绝对路径，用于提交任务
                url: v.file_url || null,        // 远程 URL，备选展示
                label: groupLabel,
                sceneNumber: shot.scene.scene_id,
                shotNumber: shot.shot.shot_number,
                isMain: v.is_current || false,
                status: v.status,
              }));
            
            return { shotId: shot.shot.id, items: versionItems };
          } catch (err) {
            console.warn('加载分镜版本失败:', shot.shot.id, err);
            return { shotId: shot.shot.id, items: [] };
          }
        }));
        
        // 收集批次结果
        batchResults.forEach(result => {
          if (result.items.length > 0) {
            resultsMap.set(result.shotId, result.items);
          }
        });
        
        if (!cancelled) {
          setLoadProgress({ loaded: Math.min(i + batchSize, allShotsList.length), total: allShotsList.length });
        }
      }
      
      if (!cancelled) {
        setLoadedVersions(resultsMap);
        setInitialLoading(false);
      }
    };

    // 重置并开始加载
    setLoadedVersions(new Map());
    loadAllVersions();
    
    return () => {
      cancelled = true;
    };
  }, [visible, scope, allShots, loadShotVersions]);

  // 构建分组数据
  const shotGroups = useMemo((): ShotGroup[] => {
    const groups: ShotGroup[] = [];

    if (scope === 'currentShot') {
      // 当前分镜模式：只有一个分组
      const currentShot = allShots.find(s => s.shot.id === currentShotId);
      if (!currentShot) return groups;

      const groupLabel = `S${currentShot.scene.scene_id} #${currentShot.shot.shot_number}`;
      const images: ShotImageItem[] = [];
      
      if (currentShotVersions && currentShotVersions.length > 0) {
        currentShotVersions
          .filter(v => v.status === 'completed' || !v.status)
          .forEach((v) => {
            images.push({
              id: `shot_${currentShotId}_${v.asset_id}`,
              shotId: currentShotId!,
              assetId: v.asset_id,
              path: v.file_path || null,      // 绝对路径，用于提交任务
              url: v.file_url || null,        // 远程 URL，备选展示
              label: groupLabel,
              sceneNumber: currentShot.scene.scene_id,
              shotNumber: currentShot.shot.shot_number,
              isMain: v.is_current || false,
              status: v.status,
            });
          });
      } else if (currentShot.shot.image_path || currentShot.shot.image_url) {
        images.push({
          id: `shot_${currentShotId}_main`,
          shotId: currentShotId!,
          path: currentShot.shot.image_path || null,
          url: currentShot.shot.image_url || null,
          label: groupLabel,
          sceneNumber: currentShot.scene.scene_id,
          shotNumber: currentShot.shot.shot_number,
          isMain: true,
        });
      }

      if (images.length > 0) {
        groups.push({
          shotId: currentShotId!,
          sceneNumber: currentShot.scene.scene_id,
          shotNumber: currentShot.shot.shot_number,
          label: groupLabel,
          images,
        });
      }
    } else {
      // 所有分镜模式：按分镜分组
      allShots.forEach(item => {
        const { scene, shot } = item;
        const groupLabel = `S${scene.scene_id} #${shot.shot_number}`;
        
        // 优先使用已加载的版本数据
        const versions = loadedVersions.get(shot.id);
        
        if (versions && versions.length > 0) {
          groups.push({
            shotId: shot.id,
            sceneNumber: scene.scene_id,
            shotNumber: shot.shot_number,
            label: groupLabel,
            images: versions,
          });
        } else if (shot.image_path || shot.image_url) {
          // 回退：使用主图（如果版本还没加载完成）
          groups.push({
            shotId: shot.id,
            sceneNumber: scene.scene_id,
            shotNumber: shot.shot_number,
            label: groupLabel,
            images: [{
              id: `shot_${shot.id}_main`,
              shotId: shot.id,
              path: shot.image_path || null,
              url: shot.image_url || null,
              label: groupLabel,
              sceneNumber: scene.scene_id,
              shotNumber: shot.shot_number,
              isMain: true,
            }],
          });
        }
      });
    }

    // 按场景和镜头号排序
    return groups.sort((a, b) => {
      if (a.sceneNumber !== b.sceneNumber) return a.sceneNumber - b.sceneNumber;
      return a.shotNumber - b.shotNumber;
    });
  }, [scope, currentShotId, allShots, currentShotVersions, loadedVersions]);

  // 统计总图片数
  const totalImages = useMemo(() => {
    return shotGroups.reduce((sum, g) => sum + g.images.length, 0);
  }, [shotGroups]);

  // 获取图片显示 URL（用于页面展示）
  // 优先使用本地绝对路径通过文件服务 API 转换
  const getDisplayUrl = useCallback((image: ShotImageItem): string | null => {
    // 优先使用本地绝对路径（通过 getImageUrl 转换为 http://127.0.0.1:8765/api/files/serve?path=... 格式）
    if (image.path && image.path.startsWith('/')) {
      return getImageUrl(null, image.path);
    }
    // 备选：远程 URL
    if (image.url && (image.url.startsWith('http://') || image.url.startsWith('https://'))) {
      return image.url;
    }
    // 再尝试 path（可能是绝对路径）
    if (image.path) {
      return getImageUrl(null, image.path);
    }
    return null;
  }, []);

  // 选择图片
  const handleSelectImage = useCallback((image: ShotImageItem) => {
    onSelect(image);
    onClose();
  }, [onSelect, onClose]);

  if (!visible) return null;

  return (
    <div
      ref={popupRef}
      className="fixed z-[9999] bg-[#1a1a1a] border border-[#333] rounded-lg shadow-2xl"
      style={{
        top: position.top,
        left: position.left,
        width: 360,
        maxHeight: 450,
      }}
    >
      {/* 标题栏 */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-[#333]">
        <div className="flex items-center gap-2">
          <span className="text-white/80 text-xs font-medium">{title}</span>
          {!initialLoading && totalImages > 0 && (
            <span className="text-[10px] text-white/30">({totalImages}张)</span>
          )}
        </div>
        <button
          onClick={onClose}
          className="p-1 hover:bg-white/10 rounded transition-colors"
        >
          <X size={14} className="text-white/40" />
        </button>
      </div>

      {/* 图片列表 - 按分镜分组 */}
      <div 
        className="overflow-y-auto storyboard-scrollbar"
        style={{ 
          height: 400,
        }}
      >
        {initialLoading ? (
          <div className="flex flex-col items-center justify-center py-8 text-white/40">
            <Loader2 size={24} className="animate-spin mb-2" />
            <span className="text-xs">加载中... ({loadProgress.loaded}/{loadProgress.total})</span>
          </div>
        ) : shotGroups.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-8 text-white/40">
            <ImageIcon size={32} className="mb-2 opacity-30" />
            <span className="text-xs">暂无可选图片</span>
          </div>
        ) : (
          <div className="p-2 space-y-2">
            {shotGroups.map(group => (
              <div key={group.shotId}>
                {/* 分镜标题 + 分隔线 */}
                <div className="flex items-center gap-2 mb-1.5 px-0.5">
                  <span className="text-[10px] text-white/30 font-medium flex-shrink-0">
                    {group.label}
                  </span>
                  <div className="flex-1 h-px bg-white/[0.06]" />
                </div>

                {/* 图片网格：三列小图 */}
                <div className="grid grid-cols-3 gap-1">
                  {group.images.map(img => {
                    const displayUrl = getDisplayUrl(img);
                    return (
                      <div
                        key={img.id}
                        onClick={() => handleSelectImage(img)}
                        className="cursor-pointer"
                      >
                        <div className="aspect-[4/3] rounded overflow-hidden bg-[#222] hover:ring-2 hover:ring-fuchsia-500/60 transition-all">
                          {displayUrl ? (
                            <img
                              src={displayUrl}
                              alt={img.label}
                              className="w-full h-full object-cover"
                              loading="lazy"
                            />
                          ) : (
                            <div className="w-full h-full flex items-center justify-center">
                              <ImageIcon size={14} className="text-white/20" />
                            </div>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default ShotImageSelector;
