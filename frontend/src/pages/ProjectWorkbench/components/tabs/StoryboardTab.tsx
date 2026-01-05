/**
 * StoryboardTab - 分镜头列表 Tab 组件
 * 
 * 两栏布局：
 * - 中间：图片预览
 * - 右侧：镜头详情
 * - 底部：场景折叠列表（推拉门效果）
 */
import React, { useState, useCallback, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Loader2,
  Film,
  Camera,
  MessageCircle,
  User,
  ChevronLeft,
  ChevronRight,
  Image as ImageIcon,
  Play,
  Check,
  Info,
  History,
  Sparkles,
  Video,
  Star,
  Trash2,
  Download,
  RefreshCcw,
  Wand2,
  Layers,
} from 'lucide-react';
import { api } from '@/services/api';
import type {
  StoryboardSceneDetail,
  StoryboardShotDetail,
  ShotImageVersion,
} from '@/types/novelAnalyzer';

// 将本地路径转换为静态路径
const convertToStaticPath = (path: string | null | undefined): string | null => {
  if (!path) return null;
  if (path.startsWith('http://') || path.startsWith('https://')) return path;
  const outputMatch = path.match(/output[/\\](.+)$/);
  if (outputMatch) {
    return `http://127.0.0.1:8765/static/output/${outputMatch[1].replace(/\\/g, '/')}`;
  }
  return null;
};

// 获取可显示的图片 URL
const getDisplayImageUrl = (imagePath?: string | null, imageUrl?: string | null): string | null => {
  if (imagePath) {
    const staticPath = convertToStaticPath(imagePath);
    if (staticPath) return staticPath;
  }
  return imageUrl || null;
};

interface StoryboardTabProps {
  analysisId: string | null;
  scenes: StoryboardSceneDetail[];
  setScenes: React.Dispatch<React.SetStateAction<StoryboardSceneDetail[]>>;
  isLoading: boolean;
  onRefresh: () => void;
}

export default function StoryboardTab({
  analysisId,
  scenes,
  isLoading,
  onRefresh,
}: StoryboardTabProps) {
  // 当前选中的镜头
  const [selectedShot, setSelectedShot] = useState<{
    scene: StoryboardSceneDetail;
    shot: StoryboardShotDetail;
  } | null>(null);

  // 右侧面板 Tab
  const [rightPanelTab, setRightPanelTab] = useState<'detail' | 'history'>('detail');

  // 批量生成状态
  const [isBatchGenerating, setIsBatchGenerating] = useState(false);

  // 单个镜头生成状态
  const [isGeneratingSingle, setIsGeneratingSingle] = useState(false);

  // 图片历史
  const [imageHistory, setImageHistory] = useState<ShotImageVersion[]>([]);
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  const [selectedVersion, setSelectedVersion] = useState<number | null>(null);

  // 场景折叠状态（用于推拉门效果）
  const [collapsedScenes, setCollapsedScenes] = useState<Set<number>>(new Set());

  // 底部镜头列表滚动容器引用
  const shotsScrollContainerRef = useRef<HTMLDivElement>(null);

  // 获取所有镜头扁平列表
  const allShots = scenes.flatMap((scene) =>
    scene.shots.map((shot) => ({ scene, shot }))
  );

  // 当前镜头索引
  const currentIndex = selectedShot
    ? allShots.findIndex(
        (item) =>
          item.scene.id === selectedShot.scene.id && item.shot.id === selectedShot.shot.id
      )
    : -1;

  // 待生成镜头数量
  const pendingShotsCount = scenes.reduce(
    (acc, scene) =>
      acc +
      scene.shots.filter(
        (s) => s.image_status === 'pending' || !s.image_status
      ).length,
    0
  );

  // 自动选择第一个镜头
  useEffect(() => {
    if (!selectedShot && scenes.length > 0 && scenes[0].shots.length > 0) {
      setSelectedShot({
        scene: scenes[0],
        shot: scenes[0].shots[0],
      });
    }
  }, [scenes, selectedShot]);

  // 当选中镜头变化时，加载历史并自动滚动
  useEffect(() => {
    if (selectedShot && analysisId) {
      loadShotHistory();
      scrollToSelectedShot();
    }
  }, [selectedShot, analysisId]);

  // 加载镜头图片历史
  const loadShotHistory = async () => {
    if (!selectedShot || !analysisId) return;

    setIsLoadingHistory(true);
    try {
      const response = await api.getShotImageHistory(analysisId, selectedShot.shot.id);
      if (response.success) {
        setImageHistory(response.history || []);
        setSelectedVersion(response.current_version);
      }
    } catch (err) {
      console.error('Failed to load shot history:', err);
    } finally {
      setIsLoadingHistory(false);
    }
  };

  // 滚动到选中的镜头，使其保持在中间位置
  const scrollToSelectedShot = useCallback(() => {
    if (!shotsScrollContainerRef.current || !selectedShot) return;

    const container = shotsScrollContainerRef.current;
    const selectedElement = container.querySelector(
      `[data-shot-id="${selectedShot.shot.id}"]`
    ) as HTMLElement;

    if (selectedElement) {
      const containerWidth = container.offsetWidth;
      const elementLeft = selectedElement.offsetLeft;
      const elementWidth = selectedElement.offsetWidth;

      // 计算让元素居中所需的滚动位置
      const scrollPosition = elementLeft - containerWidth / 2 + elementWidth / 2;

      container.scrollTo({
        left: Math.max(0, scrollPosition),
        behavior: 'smooth',
      });
    }
  }, [selectedShot]);

  // 切换场景折叠状态
  const toggleSceneCollapse = useCallback((sceneId: number) => {
    setCollapsedScenes((prev) => {
      const newSet = new Set(prev);
      if (newSet.has(sceneId)) {
        newSet.delete(sceneId);
      } else {
        newSet.add(sceneId);
      }
      return newSet;
    });
  }, []);

  // 导航镜头
  const navigateShot = (direction: 'prev' | 'next') => {
    if (currentIndex === -1) return;
    const newIndex = direction === 'prev' ? currentIndex - 1 : currentIndex + 1;
    if (newIndex >= 0 && newIndex < allShots.length) {
      setSelectedShot(allShots[newIndex]);
    }
  };

  // 批量生成
  const handleBatchGenerate = useCallback(async () => {
    if (!analysisId || isBatchGenerating) return;

    setIsBatchGenerating(true);

    try {
      const response = await api.batchGenerateShotImages(analysisId, {
        pending_only: true,
        size: '2K',
        aspect_ratio: '16:9',
        concurrency: 3,
      });

      if (response.success) {
        onRefresh();
      }
    } catch (err) {
      console.error('批量生成失败:', err);
    } finally {
      setIsBatchGenerating(false);
    }
  }, [analysisId, isBatchGenerating, pendingShotsCount, onRefresh]);

  // 设置当前版本
  const handleSetCurrentVersion = async (version: number) => {
    if (!analysisId || !selectedShot) return;

    try {
      const response = await api.setCurrentVersion(analysisId, selectedShot.shot.id, version);
      if (response.success) {
        setSelectedVersion(version);
        loadShotHistory();
        onRefresh();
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
        onRefresh();
      }
    } catch (err) {
      console.error('Failed to delete version:', err);
    }
  };

  // 生成单个镜头图片
  const handleGenerateSingle = async () => {
    if (!analysisId || !selectedShot || isGeneratingSingle) return;

    setIsGeneratingSingle(true);
    try {
      const response = await api.generateShotImage(analysisId, selectedShot.shot.id, {
        size: '2K',
        aspect_ratio: '16:9',
      });
      if (response.success) {
        loadShotHistory();
        onRefresh();
      }
    } catch (err) {
      console.error('生成失败:', err);
    } finally {
      setIsGeneratingSingle(false);
    }
  };

  // 下载当前图片
  const handleDownloadImage = () => {
    const imageUrl = getCurrentImage();
    if (!imageUrl || !selectedShot) return;

    const link = document.createElement('a');
    link.href = imageUrl;
    link.download = `shot_${selectedShot.scene.scene_id}_${selectedShot.shot.shot_number}.png`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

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

    return getDisplayImageUrl(selectedShot.shot.image_path, selectedShot.shot.image_url);
  };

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
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-violet-500/20 to-fuchsia-500/20 flex items-center justify-center border border-violet-500/20">
              <Loader2 className="w-7 h-7 text-violet-400 animate-spin" />
            </div>
          </div>
          <span className="text-white/40 text-sm">正在生成分镜头...</span>
        </motion.div>
      </div>
    );
  }

  // 空状态
  if (scenes.length === 0) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-center"
        >
          <div className="w-20 h-20 rounded-3xl bg-white/[0.02] border border-white/[0.06] flex items-center justify-center mx-auto mb-6">
            <Film size={32} className="text-white/15" />
          </div>
          <p className="text-white/30 text-sm">暂无分镜头数据</p>
          <p className="text-white/20 text-xs mt-2">分镜头将在分析完成后显示</p>
        </motion.div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* 精简工具栏 */}
      <div className="flex-shrink-0 px-4 py-2.5 border-b border-white/[0.04] flex items-center justify-between">
        {selectedShot ? (
          <div className="flex items-center gap-2">
            <span className="text-white/80 text-sm font-medium">
              S{selectedShot.scene.scene_id}
            </span>
            <span className="text-white/20">›</span>
            <span className="text-fuchsia-400/90 text-sm">
              镜头 {selectedShot.shot.shot_number}
            </span>
          </div>
        ) : (
          <span className="text-white/40 text-sm">选择镜头</span>
        )}

        <motion.button
          whileHover={{ scale: 1.02, y: -1 }}
          whileTap={{ scale: 0.98 }}
          onClick={handleBatchGenerate}
          disabled={isBatchGenerating || pendingShotsCount === 0}
          className="px-4 py-1.5 bg-gradient-to-r from-violet-600 to-fuchsia-600 hover:from-violet-500 hover:to-fuchsia-500 text-white text-xs font-medium rounded-full disabled:opacity-30 disabled:cursor-not-allowed transition-all cursor-pointer shadow-lg shadow-violet-500/20"
        >
          {isBatchGenerating ? (
            <span className="flex items-center gap-1.5">
              <Loader2 size={12} className="animate-spin" />
              生成中...
            </span>
          ) : (
            <span>
              批量生成 {pendingShotsCount > 0 && `(${pendingShotsCount})`}
            </span>
          )}
        </motion.button>
      </div>

      {/* 主内容区 - 两栏布局 */}
      <div className="flex-1 flex overflow-hidden">
        {/* 中间：图片预览区 - 现在占据更大空间 */}
        <div className="flex-1 flex flex-col overflow-hidden bg-[#08080a]">
          <div className="flex-1 relative flex items-center justify-center p-6">
            {/* 背景装饰 */}
            <div className="absolute inset-0 overflow-hidden pointer-events-none">
              <div className="absolute top-1/4 left-1/4 w-[400px] h-[400px] bg-violet-500/[0.02] rounded-full blur-[100px]" />
              <div className="absolute bottom-1/4 right-1/4 w-[300px] h-[300px] bg-fuchsia-500/[0.02] rounded-full blur-[80px]" />
            </div>

            {selectedShot ? (
              <div className="relative max-h-full flex flex-col items-center z-10">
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
                      className="max-h-[calc(100vh-380px)] w-auto rounded-xl shadow-2xl shadow-black/40"
                    />
                    <div className="absolute inset-0 rounded-xl border border-white/10 pointer-events-none" />

                    {/* 图片操作按钮 - 悬浮显示 */}
                    <div className="absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-black/90 via-black/60 to-transparent rounded-b-xl opacity-0 group-hover:opacity-100 transition-all duration-300">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-1.5 text-xs text-white/60">
                          <span>{selectedShot.shot.shot_type}</span>
                          {selectedVersion !== null && (
                            <>
                              <span className="text-white/30">·</span>
                              <span className="text-violet-300/80">v{selectedVersion}</span>
                            </>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          <motion.button
                            whileHover={{ scale: 1.1 }}
                            whileTap={{ scale: 0.95 }}
                            onClick={handleGenerateSingle}
                            disabled={isGeneratingSingle}
                            className="flex items-center gap-1.5 px-3 py-1.5 bg-violet-500/90 hover:bg-violet-500 text-white text-xs font-medium rounded-lg cursor-pointer disabled:opacity-50 transition-colors"
                          >
                            {isGeneratingSingle ? (
                              <Loader2 size={12} className="animate-spin" />
                            ) : (
                              <RefreshCcw size={12} />
                            )}
                            <span>重新生成</span>
                          </motion.button>
                          <motion.button
                            whileHover={{ scale: 1.1 }}
                            whileTap={{ scale: 0.95 }}
                            onClick={handleDownloadImage}
                            className="flex items-center gap-1.5 px-3 py-1.5 bg-white/10 hover:bg-white/20 text-white text-xs font-medium rounded-lg cursor-pointer backdrop-blur-sm transition-colors"
                          >
                            <Download size={12} />
                            <span>下载</span>
                          </motion.button>
                        </div>
                      </div>
                    </div>
                  </motion.div>
                ) : (
                  <motion.div 
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex flex-col items-center justify-center p-10"
                  >
                    <div className="w-24 h-24 rounded-3xl bg-gradient-to-br from-violet-500/10 to-fuchsia-500/10 border border-violet-500/20 flex items-center justify-center mb-5">
                      <ImageIcon size={36} className="text-violet-400/30" />
                    </div>
                    <p className="text-white/50 text-sm mb-1">暂无图片</p>
                    <p className="text-white/25 text-xs mb-5">点击下方按钮生成分镜图片</p>
                    <motion.button
                      whileHover={{ scale: 1.03, y: -2 }}
                      whileTap={{ scale: 0.97 }}
                      onClick={handleGenerateSingle}
                      disabled={isGeneratingSingle}
                      className="flex items-center gap-2 px-5 py-2.5 bg-gradient-to-r from-violet-600 to-fuchsia-600 hover:from-violet-500 hover:to-fuchsia-500 text-white text-sm font-medium rounded-xl cursor-pointer disabled:opacity-50 transition-all shadow-lg shadow-violet-500/25"
                    >
                      {isGeneratingSingle ? (
                        <>
                          <Loader2 size={16} className="animate-spin" />
                          <span>生成中...</span>
                        </>
                      ) : (
                        <>
                          <Wand2 size={16} />
                          <span>生成图片</span>
                        </>
                      )}
                    </motion.button>
                  </motion.div>
                )}

                {/* 导航按钮 */}
                <div className="absolute inset-y-0 left-0 right-0 flex items-center justify-between pointer-events-none px-2">
                  <motion.button
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.9 }}
                    onClick={() => navigateShot('prev')}
                    disabled={currentIndex <= 0}
                    className="p-2.5 bg-black/50 backdrop-blur-sm rounded-full text-white/60 hover:text-white disabled:opacity-20 pointer-events-auto cursor-pointer border border-white/10"
                  >
                    <ChevronLeft size={18} />
                  </motion.button>
                  <motion.button
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.9 }}
                    onClick={() => navigateShot('next')}
                    disabled={currentIndex >= allShots.length - 1}
                    className="p-2.5 bg-black/50 backdrop-blur-sm rounded-full text-white/60 hover:text-white disabled:opacity-20 pointer-events-auto cursor-pointer border border-white/10"
                  >
                    <ChevronRight size={18} />
                  </motion.button>
                </div>
              </div>
            ) : (
              <div className="text-center">
                <p className="text-white/20 text-sm">请从下方选择一个镜头</p>
              </div>
            )}
          </div>
        </div>

        {/* 右侧：详情/版本历史面板 - 扩大宽度 */}
        <div className="w-[280px] flex-shrink-0 border-l border-white/[0.06] bg-[#0a0a0c] flex flex-col">
          {/* Tab 切换 */}
          <div className="flex border-b border-white/[0.04]">
            <button
              onClick={() => setRightPanelTab('detail')}
              className={`flex-1 px-3 py-2.5 text-xs font-medium transition-colors cursor-pointer ${
                rightPanelTab === 'detail'
                  ? 'text-violet-400 border-b-2 border-violet-400 bg-violet-500/5'
                  : 'text-white/40 hover:text-white/60 hover:bg-white/[0.02]'
              }`}
            >
              <div className="flex items-center justify-center gap-1.5">
                <Info size={12} />
                <span>镜头详情</span>
              </div>
            </button>
            <button
              onClick={() => setRightPanelTab('history')}
              className={`flex-1 px-3 py-2.5 text-xs font-medium transition-colors cursor-pointer ${
                rightPanelTab === 'history'
                  ? 'text-violet-400 border-b-2 border-violet-400 bg-violet-500/5'
                  : 'text-white/40 hover:text-white/60 hover:bg-white/[0.02]'
              }`}
            >
              <div className="flex items-center justify-center gap-1.5">
                <History size={12} />
                <span>版本历史</span>
                {imageHistory.length > 0 && (
                  <span className="px-1.5 py-0.5 bg-violet-500/20 text-violet-300 rounded text-[10px]">
                    {imageHistory.length}
                  </span>
                )}
              </div>
            </button>
          </div>

          {/* 详情内容 */}
          <div className="flex-1 overflow-y-auto custom-scrollbar p-3">
            {rightPanelTab === 'detail' && selectedShot ? (
              <div className="space-y-4">
                {/* 镜头参数 */}
                <div className="space-y-2">
                  <div className="flex items-center gap-1.5 text-[10px] text-white/40 uppercase tracking-wider">
                    <Camera size={10} />
                    <span>镜头参数</span>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    <div className="p-2 bg-white/[0.02] rounded-lg border border-white/[0.06]">
                      <p className="text-[9px] text-white/40 mb-0.5">类型</p>
                      <p className="text-[11px] text-white/80">{selectedShot.shot.shot_type}</p>
                    </div>
                    <div className="p-2 bg-white/[0.02] rounded-lg border border-white/[0.06]">
                      <p className="text-[9px] text-white/40 mb-0.5">角度</p>
                      <p className="text-[11px] text-white/80">{selectedShot.shot.camera_angle}</p>
                    </div>
                    <div className="p-2 bg-white/[0.02] rounded-lg border border-white/[0.06]">
                      <p className="text-[9px] text-white/40 mb-0.5">运动</p>
                      <p className="text-[11px] text-white/80">{selectedShot.shot.camera_movement}</p>
                    </div>
                  </div>
                </div>

                {/* 关联角色 */}
                {selectedShot.shot.characters && selectedShot.shot.characters.length > 0 && (
                  <div className="space-y-2">
                    <div className="flex items-center gap-1.5 text-[10px] text-white/40 uppercase tracking-wider">
                      <User size={10} />
                      <span>出场角色</span>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {selectedShot.shot.characters.map((char, idx) => (
                        <span
                          key={idx}
                          className="px-2 py-1 bg-gradient-to-r from-violet-500/10 to-fuchsia-500/10 text-violet-300 text-[10px] rounded-lg border border-violet-500/20 font-medium"
                        >
                          {char}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {/* 构图说明 */}
                <div className="space-y-2">
                  <div className="flex items-center gap-1.5 text-[10px] text-white/40 uppercase tracking-wider">
                    <Layers size={10} />
                    <span>构图说明</span>
                  </div>
                  <p className="text-[11px] text-white/60 leading-relaxed p-2.5 bg-white/[0.02] rounded-lg border border-white/[0.06]">
                    {selectedShot.shot.composition}
                  </p>
                </div>

                {/* 图像提示词 */}
                <div className="space-y-2">
                  <div className="flex items-center gap-1.5 text-[10px] text-white/40 uppercase tracking-wider">
                    <Sparkles size={10} />
                    <span>图像提示词</span>
                  </div>
                  <p className="text-[11px] text-white/50 leading-relaxed italic p-2.5 bg-gradient-to-br from-violet-500/5 to-fuchsia-500/5 rounded-lg border border-violet-500/10">
                    {selectedShot.shot.image_prompt}
                  </p>
                </div>

                {/* 视频提示词 */}
                {selectedShot.shot.video_prompt && (
                  <div className="space-y-2">
                    <div className="flex items-center gap-1.5 text-[10px] text-white/40 uppercase tracking-wider">
                      <Video size={10} />
                      <span>视频提示词</span>
                    </div>
                    <p className="text-[11px] text-white/50 leading-relaxed italic p-2.5 bg-gradient-to-br from-violet-500/5 to-fuchsia-500/5 rounded-lg border border-violet-500/10">
                      {selectedShot.shot.video_prompt}
                    </p>
                  </div>
                )}

                {/* 对白列表 */}
                {selectedShot.shot.dialogues && selectedShot.shot.dialogues.length > 0 && (
                  <div className="space-y-2">
                    <div className="flex items-center gap-1.5 text-[10px] text-white/40 uppercase tracking-wider">
                      <MessageCircle size={10} />
                      <span>镜头对白</span>
                      <span className="ml-auto px-1.5 py-0.5 bg-violet-500/20 text-violet-300 rounded text-[9px]">
                        {selectedShot.shot.dialogues.length}条
                      </span>
                    </div>
                    <div className="space-y-1.5">
                      {selectedShot.shot.dialogues.map((dialogue, idx) => (
                        <div
                          key={idx}
                          className={`p-2.5 rounded-lg text-[11px] ${
                            dialogue.type === 'narration'
                              ? 'bg-white/[0.03] border-l-2 border-gray-400/50'
                              : dialogue.type === 'inner'
                              ? 'bg-fuchsia-500/5 border-l-2 border-fuchsia-400/50'
                              : dialogue.type === 'off_screen'
                              ? 'bg-violet-500/5 border-l-2 border-violet-400/50'
                              : 'bg-blue-500/5 border-l-2 border-blue-400/50'
                          }`}
                        >
                          <div className="flex items-center gap-1.5 mb-1">
                            <span
                              className={`px-1.5 py-0.5 rounded text-[9px] font-medium ${
                                dialogue.type === 'narration'
                                  ? 'bg-gray-500/20 text-gray-300/80'
                                  : dialogue.type === 'inner'
                                  ? 'bg-fuchsia-500/20 text-fuchsia-300/80'
                                  : dialogue.type === 'off_screen'
                                  ? 'bg-violet-500/20 text-violet-300/80'
                                  : 'bg-blue-500/20 text-blue-300/80'
                              }`}
                            >
                              {dialogue.type === 'narration'
                                ? '旁白'
                                : dialogue.type === 'inner'
                                ? '内心'
                                : dialogue.type === 'off_screen'
                                ? '画外'
                                : '对白'}
                            </span>
                            {dialogue.speaker && dialogue.type !== 'narration' && (
                              <span className="text-white/70 font-medium">{dialogue.speaker}</span>
                            )}
                          </div>
                          <p
                            className={`text-white/80 leading-relaxed ${
                              dialogue.type === 'inner' ? 'italic' : ''
                            }`}
                          >
                            {dialogue.text}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : rightPanelTab === 'detail' ? (
              <div className="flex flex-col items-center justify-center h-full text-center">
                <div className="w-14 h-14 rounded-2xl bg-white/[0.03] border border-white/[0.06] flex items-center justify-center mb-3">
                  <Info size={22} className="text-white/15" />
                </div>
                <p className="text-white/30 text-sm">选择镜头查看详情</p>
              </div>
            ) : (
              /* 版本历史 Tab */
              <div className="space-y-2">
                {isLoadingHistory && (
                  <div className="flex items-center justify-center py-8">
                    <Loader2 size={18} className="text-violet-400/50 animate-spin" />
                  </div>
                )}
                {!isLoadingHistory && imageHistory.length === 0 ? (
                  <div className="flex flex-col items-center justify-center h-40 text-center">
                    <div className="w-12 h-12 rounded-2xl bg-white/[0.03] border border-white/[0.06] flex items-center justify-center mb-3">
                      <ImageIcon size={18} className="text-white/15" />
                    </div>
                    <p className="text-white/30 text-sm">暂无版本历史</p>
                  </div>
                ) : (
                  <div className="grid grid-cols-2 gap-2">
                    {imageHistory.map((version) => (
                      <motion.div
                        key={version.version}
                        whileHover={{ scale: 1.02 }}
                        whileTap={{ scale: 0.98 }}
                        onClick={() => setSelectedVersion(version.version)}
                        className={`relative aspect-video rounded-lg overflow-hidden cursor-pointer group transition-all ${
                          selectedVersion === version.version
                            ? 'ring-2 ring-violet-500 ring-offset-2 ring-offset-[#0a0a0c]'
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
                        <div className="absolute bottom-1 left-1 px-1.5 py-0.5 bg-black/70 backdrop-blur-sm rounded-md text-[9px] text-white/80 font-medium">
                          v{version.version}
                        </div>

                        {/* 当前版本标记 */}
                        {version.is_current && (
                          <div className="absolute top-1 right-1 p-0.5 bg-violet-500 rounded-md">
                            <Star size={8} className="text-white" />
                          </div>
                        )}

                        {/* 悬浮操作按钮 */}
                        <div className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center gap-2">
                          {!version.is_current && (
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                handleSetCurrentVersion(version.version);
                              }}
                              className="p-1.5 bg-violet-500/80 hover:bg-violet-500 rounded-lg text-white cursor-pointer"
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
                            className="p-1.5 bg-red-500/80 hover:bg-red-500 rounded-lg text-white cursor-pointer"
                            title="删除版本"
                          >
                            <Trash2 size={10} />
                          </button>
                        </div>
                      </motion.div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 底部：时间轴风格镜头列表 */}
      <div className="h-[150px] border-t border-white/[0.04] bg-[#08080a] flex-shrink-0">
        <div className="h-full flex flex-col">
          {/* 时间轴指示条 */}
          <div className="h-[3px] bg-gradient-to-r from-violet-500/0 via-violet-500/30 to-violet-500/0 relative">
            {currentIndex >= 0 && allShots.length > 0 && (
              <motion.div
                className="absolute top-0 h-full bg-gradient-to-r from-violet-500 to-fuchsia-500 rounded-full"
                initial={false}
                animate={{
                  left: `${(currentIndex / allShots.length) * 100}%`,
                  width: `${100 / allShots.length}%`,
                }}
                transition={{ type: 'spring', stiffness: 300, damping: 30 }}
              />
            )}
          </div>

          {/* 镜头滚动列表 */}
          <div ref={shotsScrollContainerRef} className="flex-1 overflow-x-auto hide-scrollbar">
            <div className="h-full flex items-stretch gap-0 px-2 py-3">
              {scenes.map((scene, sceneIdx) => {
                const isCollapsed = collapsedScenes.has(scene.scene_id);
                const isCurrentScene = selectedShot?.scene.scene_id === scene.scene_id;

                return (
                  <React.Fragment key={scene.id}>
                    {/* 场景卡片 - 现代胶片风格 */}
                    <motion.div
                      layout
                      onClick={() => toggleSceneCollapse(scene.scene_id)}
                      className={`flex-shrink-0 h-full rounded-xl cursor-pointer relative overflow-hidden transition-all duration-300 ${
                        isCurrentScene
                          ? 'bg-gradient-to-b from-violet-500/20 via-violet-500/10 to-transparent'
                          : 'bg-gradient-to-b from-white/[0.03] via-white/[0.02] to-transparent hover:from-violet-500/10'
                      }`}
                      style={{ width: isCollapsed ? '48px' : '100px' }}
                      whileHover={{ y: -2 }}
                      whileTap={{ scale: 0.98 }}
                    >
                      {/* 顶部连接线 */}
                      <div className={`absolute top-0 left-1/2 -translate-x-1/2 w-0.5 h-2 rounded-b-full ${
                        isCurrentScene ? 'bg-violet-500' : 'bg-white/10'
                      }`} />

                      <AnimatePresence mode="wait">
                        {isCollapsed ? (
                          /* 折叠态 - 极简风格 */
                          <motion.div
                            key="collapsed"
                            initial={{ opacity: 0 }}
                            animate={{ opacity: 1 }}
                            exit={{ opacity: 0 }}
                            className="h-full flex flex-col items-center justify-center pt-3"
                          >
                            <div className={`w-8 h-8 rounded-lg flex items-center justify-center mb-1 ${
                              isCurrentScene 
                                ? 'bg-violet-500/30 border border-violet-500/40' 
                                : 'bg-white/[0.04] border border-white/[0.08]'
                            }`}>
                              <span className={`text-sm font-bold ${
                                isCurrentScene ? 'text-violet-300' : 'text-white/50'
                              }`}>
                                {scene.scene_id}
                              </span>
                            </div>
                            <ChevronRight size={10} className={`${
                              isCurrentScene ? 'text-violet-400' : 'text-white/25'
                            }`} />
                            <span className="text-[9px] text-white/30 mt-0.5">{scene.shots.length}</span>
                          </motion.div>
                        ) : (
                          /* 展开态 - 信息卡片 */
                          <motion.div
                            key="expanded"
                            initial={{ opacity: 0 }}
                            animate={{ opacity: 1 }}
                            exit={{ opacity: 0 }}
                            className="h-full p-2.5 pt-4 flex flex-col"
                          >
                            <div className="flex items-start justify-between mb-1.5">
                              <div className={`px-2 py-0.5 rounded-md text-[10px] font-semibold ${
                                isCurrentScene 
                                  ? 'bg-violet-500/30 text-violet-300' 
                                  : 'bg-white/[0.06] text-white/60'
                              }`}>
                                S{scene.scene_id}
                              </div>
                              <ChevronLeft size={10} className="text-white/25 mt-0.5" />
                            </div>
                            <p className="text-[9px] text-white/50 line-clamp-2 flex-1 leading-relaxed">
                              {scene.scene_name || '未命名场景'}
                            </p>
                            <div className="flex items-center gap-1.5 mt-auto pt-1 border-t border-white/[0.04]">
                              <Camera size={8} className="text-white/25" />
                              <span className="text-[8px] text-white/35">{scene.shots.length}</span>
                              {scene.time_of_day && (
                                <span className="text-[8px] text-fuchsia-400/40 ml-auto">{scene.time_of_day}</span>
                              )}
                            </div>
                          </motion.div>
                        )}
                      </AnimatePresence>
                    </motion.div>

                    {/* 场景与镜头之间的连接器 */}
                    {!isCollapsed && scene.shots.length > 0 && (
                      <div className="flex-shrink-0 w-2 flex items-center justify-center">
                        <div className={`w-px h-8 ${isCurrentScene ? 'bg-violet-500/30' : 'bg-white/[0.06]'}`} />
                      </div>
                    )}

                    {/* 镜头卡片组 - 电影胶片风格 */}
                    <AnimatePresence>
                      {!isCollapsed && scene.shots.map((shot) => {
                        const isSelected = selectedShot?.scene.id === scene.id && selectedShot?.shot.id === shot.id;
                        const imageUrl = getDisplayImageUrl(shot.image_path, shot.image_url);
                        const hasDialogues = shot.dialogues && shot.dialogues.length > 0;

                        return (
                          <motion.div
                            key={shot.id}
                            data-shot-id={shot.id}
                            initial={{ width: 0, opacity: 0, scale: 0.8 }}
                            animate={{ width: 100, opacity: 1, scale: 1 }}
                            exit={{ width: 0, opacity: 0, scale: 0.8 }}
                            transition={{ duration: 0.2, ease: 'easeOut' }}
                            whileHover={{ y: -4, scale: 1.02 }}
                            whileTap={{ scale: 0.98 }}
                            onClick={() => setSelectedShot({ scene, shot })}
                            className={`relative flex-shrink-0 h-full rounded-lg overflow-hidden cursor-pointer transition-all duration-200 ${
                              isSelected
                                ? 'ring-2 ring-fuchsia-500 shadow-lg shadow-fuchsia-500/30'
                                : 'ring-1 ring-white/[0.06] hover:ring-violet-400/40'
                            }`}
                          >
                            {/* 镜头缩略图 */}
                            <div className="absolute inset-0">
                              {imageUrl ? (
                                <img
                                  src={imageUrl}
                                  alt={`${scene.scene_id}-${shot.shot_number}`}
                                  className="w-full h-full object-cover"
                                />
                              ) : (
                                <div className="w-full h-full bg-gradient-to-br from-[#12121a] to-[#0a0a0c] flex flex-col items-center justify-center">
                                  <div className="w-8 h-8 rounded-lg bg-white/[0.03] flex items-center justify-center mb-1">
                                    <ImageIcon size={14} className="text-white/15" />
                                  </div>
                                  <span className="text-[8px] text-white/20">待生成</span>
                                </div>
                              )}
                            </div>

                            {/* 顶部渐变遮罩 */}
                            <div className="absolute inset-x-0 top-0 h-8 bg-gradient-to-b from-black/70 to-transparent" />

                            {/* 镜头编号标签 */}
                            <div className={`absolute top-1.5 left-1.5 px-1.5 py-0.5 rounded text-[9px] font-semibold ${
                              isSelected 
                                ? 'bg-fuchsia-500/90 text-white' 
                                : 'bg-black/60 backdrop-blur-sm text-white/80'
                            }`}>
                              {shot.shot_number}
                            </div>

                            {/* 状态指示器 */}
                            <div className="absolute top-1.5 right-1.5 flex items-center gap-1">
                              {shot.image_status === 'completed' && (
                                <div className="w-4 h-4 rounded-full bg-emerald-500/90 flex items-center justify-center">
                                  <Check size={8} className="text-white" />
                                </div>
                              )}
                              {shot.image_status === 'generating' && (
                                <div className="w-4 h-4 rounded-full bg-violet-500/90 flex items-center justify-center">
                                  <Loader2 size={8} className="text-white animate-spin" />
                                </div>
                              )}
                            </div>

                            {/* 底部信息栏 */}
                            <div className="absolute inset-x-0 bottom-0 p-1.5 bg-gradient-to-t from-black/90 via-black/60 to-transparent">
                              <div className="flex items-center justify-between">
                                <span className="text-[8px] text-white/50 truncate max-w-[50px]">
                                  {shot.shot_type?.replace('镜头', '')}
                                </span>
                                <div className="flex items-center gap-1">
                                  {hasDialogues && (
                                    <div className="flex items-center gap-0.5 px-1 py-0.5 bg-violet-500/60 rounded">
                                      <MessageCircle size={6} className="text-white" />
                                      <span className="text-[7px] text-white">{shot.dialogues.length}</span>
                                    </div>
                                  )}
                                  {(shot.video_url || shot.video_path) && (
                                    <div className="w-4 h-4 rounded bg-emerald-500/60 flex items-center justify-center">
                                      <Play size={6} className="text-white" />
                                    </div>
                                  )}
                                </div>
                              </div>
                            </div>

                            {/* 选中高亮效果 */}
                            {isSelected && (
                              <motion.div
                                layoutId="shot-highlight"
                                className="absolute inset-0 border-2 border-fuchsia-500/50 rounded-lg pointer-events-none"
                                transition={{ type: 'spring', stiffness: 400, damping: 30 }}
                              />
                            )}
                          </motion.div>
                        );
                      })}
                    </AnimatePresence>

                    {/* 场景间分隔器 */}
                    {sceneIdx < scenes.length - 1 && !isCollapsed && (
                      <div className="flex-shrink-0 w-4 flex items-center justify-center mx-1">
                        <div className="w-px h-full bg-gradient-to-b from-transparent via-white/[0.08] to-transparent" />
                      </div>
                    )}
                  </React.Fragment>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
