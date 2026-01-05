/**
 * StoryboardTab - 分镜头列表 Tab 组件
 * 
 * 集成原 StoryboardEditor 的功能：
 * - 三栏布局：左侧对话改图、中间图片预览、右侧详情
 * - 底部镜头列表
 */
import React, { useState, useCallback, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Loader2,
  Film,
  Wand2,
  RefreshCw,
  Camera,
  MessageCircle,
  User,
  ChevronLeft,
  ChevronRight,
  Send,
  Image as ImageIcon,
  Play,
  Check,
  Clapperboard,
  Clock,
  Layers,
  Info,
  History,
  Sparkles,
} from 'lucide-react';
import { api } from '@/services/api';
import type {
  StoryboardSceneDetail,
  StoryboardShotDetail,
  ImageGenConversationMessage,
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
  setScenes,
  isLoading,
  onRefresh,
}: StoryboardTabProps) {
  // 当前选中的镜头
  const [selectedShot, setSelectedShot] = useState<{
    scene: StoryboardSceneDetail;
    shot: StoryboardShotDetail;
  } | null>(null);

  // 会话状态
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [conversationHistory, setConversationHistory] = useState<ImageGenConversationMessage[]>([]);
  const [isStartingSession, setIsStartingSession] = useState(false);

  // 对话输入
  const [chatInput, setChatInput] = useState('');
  const [isSending, setIsSending] = useState(false);
  const chatContainerRef = useRef<HTMLDivElement>(null);

  // 右侧面板 Tab
  const [rightPanelTab, setRightPanelTab] = useState<'detail' | 'history'>('detail');

  // 批量生成状态
  const [isBatchGenerating, setIsBatchGenerating] = useState(false);
  const [batchProgress, setBatchProgress] = useState<{
    total: number;
    completed: number;
  } | null>(null);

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

  // 当选中镜头变化时，启动会话
  useEffect(() => {
    if (selectedShot && analysisId) {
      startOrGetSession();
    }
  }, [selectedShot, analysisId]);

  // 启动或获取会话
  const startOrGetSession = async () => {
    if (!selectedShot || !analysisId) return;

    setIsStartingSession(true);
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
      }
    } catch (err) {
      console.error('启动会话失败:', err);
    } finally {
      setIsStartingSession(false);
    }
  };

  // 发送消息
  const handleSendMessage = async () => {
    if (!chatInput.trim() || !sessionId || isSending) return;

    const message = chatInput.trim();
    setChatInput('');
    setIsSending(true);

    // 添加用户消息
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
        const assistantMessage: ImageGenConversationMessage = {
          role: 'assistant',
          content: response.response,
          timestamp: new Date().toISOString(),
          image_url: response.generated_image,
          image_path: response.image_path,
        };
        setConversationHistory((prev) => [...prev, assistantMessage]);

        // 如果生成了图片，刷新数据
        if (response.generated_image || response.image_path) {
          onRefresh();
        }
      }
    } catch (err) {
      const errorMessage: ImageGenConversationMessage = {
        role: 'assistant',
        content: `❌ 发送失败: ${(err as Error).message}`,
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
    setBatchProgress({ total: pendingShotsCount, completed: 0 });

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
      setBatchProgress(null);
    }
  }, [analysisId, isBatchGenerating, pendingShotsCount, onRefresh]);

  // 获取当前显示的图片
  const getCurrentImage = () => {
    if (!selectedShot) return null;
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
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-amber-500/20 to-orange-500/20 flex items-center justify-center">
              <Loader2 className="w-7 h-7 text-amber-400 animate-spin" />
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
      {/* 工具栏 */}
      <div className="flex-shrink-0 px-4 py-3 border-b border-white/[0.06] bg-black/20 flex items-center justify-between">
        <div className="flex items-center gap-3 text-sm text-white/50">
          <Film size={14} className="text-amber-400" />
          <span>
            {scenes.length} 场景 · {allShots.length} 镜头
          </span>
          {selectedShot && (
            <>
              <span className="text-white/20">·</span>
              <span className="text-amber-300">
                场景 {selectedShot.scene.scene_id} - 镜头 {selectedShot.shot.shot_number}
              </span>
            </>
          )}
        </div>

        <div className="flex items-center gap-2">
          <motion.button
            whileHover={{ scale: 1.05, rotate: 180 }}
            whileTap={{ scale: 0.95 }}
            transition={{ rotate: { duration: 0.3 } }}
            onClick={onRefresh}
            className="p-2 rounded-lg bg-white/[0.03] hover:bg-white/[0.08] text-white/40 hover:text-white/80 transition-all border border-white/[0.06] cursor-pointer"
          >
            <RefreshCw size={14} />
          </motion.button>

          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={handleBatchGenerate}
            disabled={isBatchGenerating || pendingShotsCount === 0}
            className="flex items-center gap-2 px-3 py-1.5 bg-gradient-to-r from-amber-500/20 to-orange-500/20 hover:from-amber-500/30 hover:to-orange-500/30 text-amber-300 text-sm rounded-lg border border-amber-500/20 disabled:opacity-40 disabled:cursor-not-allowed transition-all cursor-pointer"
          >
            {isBatchGenerating ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <Layers size={14} />
            )}
            <span>批量生成</span>
            {pendingShotsCount > 0 && (
              <span className="px-1.5 py-0.5 bg-amber-500/30 rounded text-[10px]">
                {pendingShotsCount}
              </span>
            )}
          </motion.button>
        </div>
      </div>

      {/* 主内容区 - 三栏布局 */}
      <div className="flex-1 flex overflow-hidden">
        {/* 左侧：对话改图面板 */}
        <div className="w-[320px] flex-shrink-0 border-r border-white/[0.06] flex flex-col bg-[#0c0c0e]">
          {/* 面板头部 */}
          <div className="p-3 border-b border-white/[0.06]">
            <div className="flex items-center gap-2 mb-2">
              <div className="p-1.5 rounded-lg bg-gradient-to-br from-violet-500/20 to-purple-500/20 border border-violet-500/20">
                <Wand2 size={12} className="text-violet-400" />
              </div>
              <span className="text-xs font-medium text-white">AI 改图对话</span>
              {isStartingSession && (
                <Loader2 size={10} className="text-white/40 animate-spin ml-auto" />
              )}
            </div>

            {selectedShot && (
              <div className="p-2 bg-white/[0.02] rounded-lg border border-white/[0.06]">
                <div className="flex items-center gap-2 text-[10px] text-white/50 mb-1">
                  <Camera size={10} />
                  <span>当前镜头</span>
                  <span className="ml-auto text-white/30">
                    {selectedShot.shot.shot_type}
                  </span>
                </div>
                <p className="text-[11px] text-white/70 line-clamp-2">
                  {selectedShot.shot.composition || selectedShot.shot.image_prompt}
                </p>
              </div>
            )}
          </div>

          {/* 对话历史 */}
          <div
            ref={chatContainerRef}
            className="flex-1 overflow-y-auto p-3 space-y-2 custom-scrollbar"
          >
            {conversationHistory.length === 0 && !isStartingSession && (
              <div className="text-center py-8">
                <MessageCircle size={20} className="text-white/15 mx-auto mb-2" />
                <p className="text-white/30 text-xs">输入描述来生成或修改图片</p>
              </div>
            )}

            {conversationHistory
              .filter((msg) => msg.role !== 'system')
              .map((msg, idx) => {
                const msgImageUrl = getDisplayImageUrl(msg.image_path, msg.image_url);

                return (
                  <motion.div
                    key={idx}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                  >
                    <div
                      className={`max-w-[85%] rounded-xl px-3 py-2 text-[11px] ${
                        msg.role === 'user'
                          ? 'bg-gradient-to-r from-amber-500/20 to-orange-500/20 border border-amber-500/25 text-white/90'
                          : 'bg-white/[0.05] border border-white/[0.08] text-white/80'
                      }`}
                    >
                      {msg.content}
                      {msgImageUrl && (
                        <img
                          src={msgImageUrl}
                          alt="生成的图片"
                          className="mt-2 w-full max-w-[180px] rounded-lg border border-white/10"
                        />
                      )}
                    </div>
                  </motion.div>
                );
              })}

            {isSending && (
              <div className="flex justify-start">
                <div className="px-3 py-2 bg-white/[0.05] rounded-xl flex items-center gap-2">
                  <Loader2 size={12} className="text-amber-400 animate-spin" />
                  <span className="text-white/50 text-[11px]">思考中...</span>
                </div>
              </div>
            )}
          </div>

          {/* 快捷操作 */}
          <div className="px-3 py-2 border-t border-white/[0.06]">
            <div className="flex gap-1.5 overflow-x-auto hide-scrollbar">
              {['生成图片', '调亮', '换角度'].map((prompt) => (
                <button
                  key={prompt}
                  onClick={() => setChatInput(prompt)}
                  className="px-2.5 py-1.5 bg-white/[0.03] hover:bg-white/[0.08] text-white/50 hover:text-white text-[10px] rounded-md border border-white/[0.06] transition-all whitespace-nowrap cursor-pointer"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>

          {/* 输入区域 */}
          <div className="p-3 border-t border-white/[0.06]">
            <div className="flex gap-2">
              <input
                type="text"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && handleSendMessage()}
                placeholder="描述你想要的修改..."
                disabled={!sessionId || isSending}
                className="flex-1 px-3 py-2 bg-white/[0.03] border border-white/[0.08] rounded-lg text-[11px] text-white placeholder-white/30 focus:outline-none focus:border-amber-500/40 transition-colors disabled:opacity-50"
              />
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={handleSendMessage}
                disabled={!sessionId || !chatInput.trim() || isSending}
                className="p-2 bg-gradient-to-r from-amber-500 to-orange-500 rounded-lg text-white disabled:opacity-30 cursor-pointer"
              >
                <Send size={14} />
              </motion.button>
            </div>
          </div>
        </div>

        {/* 中间：图片预览区 */}
        <div className="flex-1 flex flex-col overflow-hidden bg-[#08080a]">
          <div className="flex-1 relative flex items-center justify-center p-6">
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
                      className="max-h-[calc(100vh-400px)] w-auto rounded-xl shadow-2xl"
                    />
                    <div className="absolute inset-0 rounded-xl border border-white/10 pointer-events-none" />
                  </motion.div>
                ) : (
                  <div className="flex flex-col items-center justify-center p-8">
                    <div className="w-20 h-20 rounded-2xl bg-white/[0.02] border border-white/[0.06] flex items-center justify-center mb-4">
                      <ImageIcon size={28} className="text-white/10" />
                    </div>
                    <p className="text-white/40 text-sm mb-1">暂无图片</p>
                    <p className="text-white/20 text-xs">在左侧输入描述生成图片</p>
                  </div>
                )}

                {/* 导航按钮 */}
                <div className="absolute inset-y-0 left-0 right-0 flex items-center justify-between pointer-events-none px-2">
                  <motion.button
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.9 }}
                    onClick={() => navigateShot('prev')}
                    disabled={currentIndex <= 0}
                    className="p-2 bg-black/50 backdrop-blur-sm rounded-full text-white/60 hover:text-white disabled:opacity-20 pointer-events-auto cursor-pointer border border-white/10"
                  >
                    <ChevronLeft size={16} />
                  </motion.button>
                  <motion.button
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.9 }}
                    onClick={() => navigateShot('next')}
                    disabled={currentIndex >= allShots.length - 1}
                    className="p-2 bg-black/50 backdrop-blur-sm rounded-full text-white/60 hover:text-white disabled:opacity-20 pointer-events-auto cursor-pointer border border-white/10"
                  >
                    <ChevronRight size={16} />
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

        {/* 右侧：详情面板 */}
        <div className="w-[180px] flex-shrink-0 border-l border-white/[0.06] bg-[#0a0a0c] flex flex-col">
          {/* Tab 切换 */}
          <div className="flex border-b border-white/[0.04]">
            <button
              onClick={() => setRightPanelTab('detail')}
              className={`flex-1 px-2 py-2 text-[10px] font-medium transition-colors cursor-pointer ${
                rightPanelTab === 'detail'
                  ? 'text-amber-400 border-b-2 border-amber-400 bg-amber-500/5'
                  : 'text-white/40 hover:text-white/60'
              }`}
            >
              <div className="flex items-center justify-center gap-1">
                <Info size={10} />
                <span>详情</span>
              </div>
            </button>
            <button
              onClick={() => setRightPanelTab('history')}
              className={`flex-1 px-2 py-2 text-[10px] font-medium transition-colors cursor-pointer ${
                rightPanelTab === 'history'
                  ? 'text-amber-400 border-b-2 border-amber-400 bg-amber-500/5'
                  : 'text-white/40 hover:text-white/60'
              }`}
            >
              <div className="flex items-center justify-center gap-1">
                <History size={10} />
                <span>版本</span>
              </div>
            </button>
          </div>

          {/* 详情内容 */}
          <div className="flex-1 overflow-y-auto custom-scrollbar p-2">
            {rightPanelTab === 'detail' && selectedShot ? (
              <div className="space-y-3">
                {/* 镜头参数 */}
                <div className="space-y-1.5">
                  <div className="flex items-center gap-1 text-[9px] text-white/40 uppercase">
                    <Camera size={9} />
                    <span>参数</span>
                  </div>
                  <div className="space-y-1 text-[10px]">
                    <div className="flex justify-between">
                      <span className="text-white/30">类型</span>
                      <span className="text-white/60">{selectedShot.shot.shot_type}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-white/30">角度</span>
                      <span className="text-white/60">{selectedShot.shot.camera_angle}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-white/30">运动</span>
                      <span className="text-white/60">{selectedShot.shot.camera_movement}</span>
                    </div>
                  </div>
                </div>

                {/* 关联角色 */}
                {selectedShot.shot.characters?.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-1 text-[9px] text-white/40 uppercase">
                      <User size={9} />
                      <span>角色</span>
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {selectedShot.shot.characters.map((char, idx) => (
                        <span
                          key={idx}
                          className="px-1.5 py-0.5 bg-amber-500/10 text-amber-300/80 text-[9px] rounded border border-amber-500/20"
                        >
                          {char}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {/* 构图 */}
                <div className="space-y-1.5">
                  <div className="flex items-center gap-1 text-[9px] text-white/40 uppercase">
                    <Layers size={9} />
                    <span>构图</span>
                  </div>
                  <p className="text-[9px] text-white/50 leading-relaxed">
                    {selectedShot.shot.composition}
                  </p>
                </div>
              </div>
            ) : rightPanelTab === 'detail' ? (
              <div className="flex flex-col items-center justify-center h-full text-center">
                <Info size={20} className="text-white/10 mb-2" />
                <p className="text-white/20 text-[9px]">选择镜头查看详情</p>
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center h-full text-center">
                <ImageIcon size={20} className="text-white/10 mb-2" />
                <p className="text-white/20 text-[9px]">暂无版本</p>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 底部：镜头列表 */}
      <div className="h-[140px] border-t border-white/[0.06] bg-[#0c0c0e] flex-shrink-0">
        <div className="h-full flex flex-col">
          {/* 列表标题 */}
          <div className="px-3 py-1.5 flex items-center justify-between border-b border-white/[0.04]">
            <div className="flex items-center gap-2 text-[10px] text-white/50">
              <Clapperboard size={10} />
              <span>分镜头列表</span>
            </div>
            {currentIndex >= 0 && (
              <span className="text-[10px] text-white/30">
                {currentIndex + 1} / {allShots.length}
              </span>
            )}
          </div>

          {/* 镜头滚动列表 */}
          <div className="flex-1 overflow-x-auto hide-scrollbar">
            <div className="h-full flex items-center gap-2 px-3 py-2">
              {scenes.map((scene) => (
                <React.Fragment key={scene.id}>
                  {/* 场景分隔卡片 */}
                  <div className="flex-shrink-0 w-[100px] h-[80px] p-2 bg-gradient-to-br from-amber-500/10 to-orange-500/5 border border-amber-500/20 rounded-lg flex flex-col">
                    <div className="flex items-center gap-1 mb-1">
                      <Clapperboard size={10} className="text-amber-400" />
                      <span className="text-[9px] text-amber-400 font-medium">
                        场景 {scene.scene_id}
                      </span>
                    </div>
                    <p className="text-[9px] text-white/70 line-clamp-2 flex-1">
                      {scene.scene_name || '未命名'}
                    </p>
                    <span className="text-[8px] text-white/30">{scene.shots.length} 镜头</span>
                  </div>

                  {/* 场景下的镜头 */}
                  {scene.shots.map((shot) => {
                    const isSelected =
                      selectedShot?.scene.id === scene.id && selectedShot?.shot.id === shot.id;
                    const imageUrl = getDisplayImageUrl(shot.image_path, shot.image_url);

                    return (
                      <motion.div
                        key={shot.id}
                        whileHover={{ scale: 1.02, y: -2 }}
                        whileTap={{ scale: 0.98 }}
                        onClick={() => setSelectedShot({ scene, shot })}
                        className={`relative flex-shrink-0 w-[80px] h-[80px] rounded-lg overflow-hidden cursor-pointer transition-all ${
                          isSelected
                            ? 'ring-2 ring-amber-500 ring-offset-1 ring-offset-[#0c0c0e]'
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
                          <div className="w-full h-full bg-gradient-to-br from-white/[0.03] to-white/[0.01] flex flex-col items-center justify-center">
                            <Camera size={14} className="text-white/10 mb-0.5" />
                            <span className="text-[8px] text-white/20">待生成</span>
                          </div>
                        )}

                        {/* 镜头编号 */}
                        <div className="absolute top-1 left-1 px-1 py-0.5 bg-black/70 backdrop-blur-sm rounded text-[8px] text-white/70">
                          {scene.scene_id}-{shot.shot_number}
                        </div>

                        {/* 状态标记 */}
                        {shot.image_status === 'completed' && (
                          <div className="absolute top-1 right-1 p-0.5 bg-emerald-500/80 rounded">
                            <Check size={6} className="text-white" />
                          </div>
                        )}
                        {shot.image_status === 'generating' && (
                          <div className="absolute top-1 right-1 p-0.5 bg-amber-500/80 rounded">
                            <Loader2 size={6} className="text-white animate-spin" />
                          </div>
                        )}
                      </motion.div>
                    );
                  })}
                </React.Fragment>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

