/**
 * 主体管理页面
 * 
 * 展示导入的分析结果中的角色和场景列表
 * 支持生成角色/场景图片
 */
import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  ArrowLeft, 
  User, 
  MapPin, 
  Loader2, 
  Wand2, 
  Image as ImageIcon,
  RefreshCw,
  CheckCircle2,
  XCircle,
  Sparkles,
  Film
} from 'lucide-react';
import { api } from '@/services/api';
import type { 
  CharacterWithImages, 
  SceneWithImages,
  EntityImage 
} from '@/types/novelAnalyzer';

// Tab 类型
type TabType = 'characters' | 'scenes';

// 生成状态
interface GeneratingState {
  [key: string]: 'idle' | 'generating' | 'success' | 'error';
}

export default function EntityManagerPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const analysisId = searchParams.get('id');
  
  // 数据状态
  const [characters, setCharacters] = useState<CharacterWithImages[]>([]);
  const [scenes, setScenes] = useState<SceneWithImages[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string>('');
  
  // UI 状态
  const [activeTab, setActiveTab] = useState<TabType>('characters');
  const [generatingState, setGeneratingState] = useState<GeneratingState>({});
  
  // 加载主体数据
  const loadEntities = useCallback(async () => {
    if (!analysisId) {
      setError('缺少分析ID');
      setIsLoading(false);
      return;
    }
    
    try {
      setIsLoading(true);
      const response = await api.getEntitiesList(analysisId);
      
      if (response.success && response.data) {
        setCharacters(response.data.characters || []);
        setScenes(response.data.scenes || []);
      } else {
        setError(response.message || '加载失败');
      }
    } catch (err) {
      console.error('Failed to load entities:', err);
      setError((err as Error).message || '加载失败');
    } finally {
      setIsLoading(false);
    }
  }, [analysisId]);

  useEffect(() => {
    loadEntities();
  }, [loadEntities]);

  // 生成角色图片
  const handleGenerateCharacterImage = async (characterId: number) => {
    if (!analysisId) return;
    
    const key = `char-${characterId}`;
    setGeneratingState(prev => ({ ...prev, [key]: 'generating' }));
    
    try {
      const response = await api.generateCharacterImage(analysisId, characterId);
      if (response.success) {
        setGeneratingState(prev => ({ ...prev, [key]: 'success' }));
        // 延迟刷新数据
        setTimeout(() => loadEntities(), 1000);
      } else {
        setGeneratingState(prev => ({ ...prev, [key]: 'error' }));
      }
    } catch (err) {
      console.error('Failed to generate character image:', err);
      setGeneratingState(prev => ({ ...prev, [key]: 'error' }));
    }
  };

  // 生成场景图片
  const handleGenerateSceneImage = async (sceneId: number) => {
    if (!analysisId) return;
    
    const key = `scene-${sceneId}`;
    setGeneratingState(prev => ({ ...prev, [key]: 'generating' }));
    
    try {
      const response = await api.generateSceneImage(analysisId, sceneId);
      if (response.success) {
        setGeneratingState(prev => ({ ...prev, [key]: 'success' }));
        // 延迟刷新数据
        setTimeout(() => loadEntities(), 1000);
      } else {
        setGeneratingState(prev => ({ ...prev, [key]: 'error' }));
      }
    } catch (err) {
      console.error('Failed to generate scene image:', err);
      setGeneratingState(prev => ({ ...prev, [key]: 'error' }));
    }
  };

  // 获取生成按钮状态
  const getGenerateButtonState = (key: string) => {
    return generatingState[key] || 'idle';
  };

  // Loading 状态
  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#0a0a0b] flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <Loader2 className="w-6 h-6 text-white/20 animate-spin" />
          <span className="text-white/30 text-sm">加载中...</span>
        </div>
      </div>
    );
  }

  // Error 状态
  if (error) {
    return (
      <div className="min-h-screen bg-[#0a0a0b] flex items-center justify-center">
        <div className="text-center max-w-md px-6">
          <XCircle className="w-12 h-12 text-red-400/60 mx-auto mb-4" />
          <h2 className="text-lg font-medium text-white mb-2">加载失败</h2>
          <p className="text-white/40 text-sm mb-6">{error}</p>
          <div className="flex gap-3 justify-center">
            <button
              onClick={() => navigate('/')}
              className="px-5 py-2 bg-white/10 hover:bg-white/15 text-white text-sm rounded-lg transition-colors"
            >
              返回首页
            </button>
            <button
              onClick={loadEntities}
              className="px-5 py-2 bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-300 text-sm rounded-lg transition-colors flex items-center gap-2"
            >
              <RefreshCw size={14} />
              重试
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#0a0a0b] flex flex-col">
      {/* 顶部导航 */}
      <header className="flex-shrink-0 border-b border-white/[0.04] bg-[#0a0a0b]/80 backdrop-blur-xl sticky top-0 z-50 window-drag-region">
        <div className="max-w-6xl mx-auto px-8 py-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <button
                onClick={() => navigate(-1)}
                className="p-1.5 -ml-1.5 text-white/30 hover:text-white/60 transition-colors window-no-drag"
              >
                <ArrowLeft size={18} />
              </button>
              <div>
                <h1 className="text-[15px] font-medium text-white flex items-center gap-2">
                  <Sparkles size={16} className="text-amber-400" />
                  主体管理
                </h1>
                <p className="text-white/30 text-xs mt-0.5">
                  角色与场景作画 · {characters.length} 个角色 · {scenes.length} 个场景
                </p>
              </div>
            </div>
            
            {/* 右侧操作 */}
            <div className="flex items-center gap-3">
              <button
                onClick={loadEntities}
                className="p-2 text-white/40 hover:text-white/70 transition-colors window-no-drag"
                title="刷新数据"
              >
                <RefreshCw size={16} />
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Tab 切换 */}
      <div className="border-b border-white/[0.04]">
        <div className="max-w-6xl mx-auto px-8">
          <div className="flex gap-1">
            <button
              onClick={() => setActiveTab('characters')}
              className={`px-4 py-3 text-sm font-medium transition-colors relative ${
                activeTab === 'characters'
                  ? 'text-cyan-400'
                  : 'text-white/40 hover:text-white/60'
              }`}
            >
              <span className="flex items-center gap-2">
                <User size={14} />
                角色列表
                <span className="text-xs text-white/30">({characters.length})</span>
              </span>
              {activeTab === 'characters' && (
                <motion.div
                  layoutId="activeTab"
                  className="absolute bottom-0 left-0 right-0 h-0.5 bg-cyan-400"
                />
              )}
            </button>
            <button
              onClick={() => setActiveTab('scenes')}
              className={`px-4 py-3 text-sm font-medium transition-colors relative ${
                activeTab === 'scenes'
                  ? 'text-purple-400'
                  : 'text-white/40 hover:text-white/60'
              }`}
            >
              <span className="flex items-center gap-2">
                <MapPin size={14} />
                场景列表
                <span className="text-xs text-white/30">({scenes.length})</span>
              </span>
              {activeTab === 'scenes' && (
                <motion.div
                  layoutId="activeTab"
                  className="absolute bottom-0 left-0 right-0 h-0.5 bg-purple-400"
                />
              )}
            </button>
          </div>
        </div>
      </div>

      {/* 主内容区 */}
      <main className="flex-1 overflow-y-auto">
        <div className="max-w-6xl mx-auto px-8 py-8">
          <AnimatePresence mode="wait">
            {activeTab === 'characters' ? (
              <motion.div
                key="characters"
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                transition={{ duration: 0.2 }}
              >
                {characters.length === 0 ? (
                  <EmptyState type="characters" />
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                    {characters.map((char) => (
                      <CharacterCard
                        key={char.id}
                        character={char}
                        generateState={getGenerateButtonState(`char-${char.id}`)}
                        onGenerate={() => handleGenerateCharacterImage(char.id)}
                      />
                    ))}
                  </div>
                )}
              </motion.div>
            ) : (
              <motion.div
                key="scenes"
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                transition={{ duration: 0.2 }}
              >
                {scenes.length === 0 ? (
                  <EmptyState type="scenes" />
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    {scenes.map((scene) => (
                      <SceneCard
                        key={scene.id}
                        scene={scene}
                        generateState={getGenerateButtonState(`scene-${scene.id}`)}
                        onGenerate={() => handleGenerateSceneImage(scene.id)}
                      />
                    ))}
                  </div>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </main>

      {/* 底部操作栏 */}
      <div className="flex-shrink-0 border-t border-white/[0.04] bg-[#0a0a0b]">
        <div className="max-w-6xl mx-auto px-8 py-4">
          <div className="flex items-center justify-between">
            <div className="text-xs text-white/30">
              提示：点击"生成图片"按钮为角色或场景生成作画
            </div>
            <button
              onClick={() => navigate(`/storyboard?id=${analysisId}`)}
              className="px-5 py-2 bg-white text-black text-sm font-medium rounded-lg transition-all 
                       hover:bg-white/90 flex items-center gap-2"
            >
              <Film size={14} />
              进入分镜
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

// 空状态组件
function EmptyState({ type }: { type: 'characters' | 'scenes' }) {
  return (
    <div className="text-center py-20">
      <div className="w-16 h-16 rounded-2xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-center mx-auto mb-4">
        {type === 'characters' ? (
          <User size={24} className="text-white/20" />
        ) : (
          <MapPin size={24} className="text-white/20" />
        )}
      </div>
      <h3 className="text-white/60 font-medium mb-2">
        暂无{type === 'characters' ? '角色' : '场景'}数据
      </h3>
      <p className="text-white/30 text-sm">
        {type === 'characters' 
          ? '分析结果中未包含角色信息' 
          : '分析结果中未包含场景信息'}
      </p>
    </div>
  );
}

// 角色卡片组件
function CharacterCard({ 
  character, 
  generateState, 
  onGenerate 
}: { 
  character: CharacterWithImages; 
  generateState: 'idle' | 'generating' | 'success' | 'error';
  onGenerate: () => void;
}) {
  const ctx = character.elementCtx || {};
  const name = ctx.name || '未知角色';
  const gender = ctx.gender || '';
  const ageGroup = ctx.ageGroup || '';
  const prompt = ctx.prompt || ctx.description || '';
  const currentImage = character.images?.find(img => img.is_current);
  
  return (
    <motion.div
      layout
      className="group bg-white/[0.02] border border-white/[0.06] hover:border-white/[0.12] rounded-2xl overflow-hidden transition-all duration-300"
    >
      {/* 图片区域 */}
      <div className="aspect-[3/4] bg-gradient-to-br from-cyan-500/5 to-purple-500/5 relative">
        {currentImage ? (
          <img 
            src={currentImage.url} 
            alt={name}
            className="w-full h-full object-cover"
          />
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <div className="w-16 h-16 rounded-full bg-white/[0.03] border border-white/[0.08] flex items-center justify-center mb-3">
              <User size={28} className="text-white/15" />
            </div>
            <span className="text-white/20 text-sm">暂无图片</span>
          </div>
        )}
        
        {/* 悬浮操作 */}
        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent opacity-0 group-hover:opacity-100 transition-opacity flex items-end p-4">
          <button
            onClick={onGenerate}
            disabled={generateState === 'generating'}
            className={`w-full py-2.5 rounded-lg text-sm font-medium flex items-center justify-center gap-2 transition-all
              ${generateState === 'generating' 
                ? 'bg-white/10 text-white/50 cursor-wait' 
                : generateState === 'success'
                ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                : generateState === 'error'
                ? 'bg-red-500/20 text-red-300 border border-red-500/30'
                : 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/30 hover:bg-cyan-500/30'
              }`}
          >
            {generateState === 'generating' ? (
              <>
                <Loader2 size={14} className="animate-spin" />
                生成中...
              </>
            ) : generateState === 'success' ? (
              <>
                <CheckCircle2 size={14} />
                生成成功
              </>
            ) : generateState === 'error' ? (
              <>
                <XCircle size={14} />
                生成失败
              </>
            ) : (
              <>
                <Wand2 size={14} />
                生成图片
              </>
            )}
          </button>
        </div>
      </div>
      
      {/* 信息区域 */}
      <div className="p-4">
        <div className="flex items-start justify-between mb-2">
          <h3 className="text-base font-medium text-white group-hover:text-cyan-300 transition-colors">
            {name}
          </h3>
          <div className="flex gap-1.5">
            {gender && (
              <span className="text-[10px] px-1.5 py-0.5 bg-white/5 rounded text-white/40">
                {gender}
              </span>
            )}
            {ageGroup && (
              <span className="text-[10px] px-1.5 py-0.5 bg-white/5 rounded text-white/40">
                {ageGroup}
              </span>
            )}
          </div>
        </div>
        
        {prompt && (
          <p className="text-white/40 text-xs leading-relaxed line-clamp-3">
            {prompt}
          </p>
        )}
        
        {/* 图片数量指示 */}
        {character.images && character.images.length > 0 && (
          <div className="flex items-center gap-1.5 mt-3 pt-3 border-t border-white/[0.04]">
            <ImageIcon size={12} className="text-white/30" />
            <span className="text-[10px] text-white/30">
              {character.images.length} 张图片
            </span>
          </div>
        )}
      </div>
    </motion.div>
  );
}

// 场景卡片组件
function SceneCard({ 
  scene, 
  generateState, 
  onGenerate 
}: { 
  scene: SceneWithImages; 
  generateState: 'idle' | 'generating' | 'success' | 'error';
  onGenerate: () => void;
}) {
  const ctx = scene.elementCtx || {};
  const name = ctx.name || '未知场景';
  const style = ctx.style || '';
  const prompt = ctx.prompt || ctx.description || '';
  const currentImage = scene.images?.find(img => img.is_current);
  
  return (
    <motion.div
      layout
      className="group bg-white/[0.02] border border-white/[0.06] hover:border-white/[0.12] rounded-2xl overflow-hidden transition-all duration-300"
    >
      {/* 图片区域 - 场景用宽幅比例 */}
      <div className="aspect-video bg-gradient-to-br from-purple-500/5 to-amber-500/5 relative">
        {currentImage ? (
          <img 
            src={currentImage.url} 
            alt={name}
            className="w-full h-full object-cover"
          />
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <div className="w-16 h-16 rounded-xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-center mb-3">
              <MapPin size={28} className="text-white/15" />
            </div>
            <span className="text-white/20 text-sm">暂无图片</span>
          </div>
        )}
        
        {/* 悬浮操作 */}
        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent opacity-0 group-hover:opacity-100 transition-opacity flex items-end p-4">
          <button
            onClick={onGenerate}
            disabled={generateState === 'generating'}
            className={`w-full py-2.5 rounded-lg text-sm font-medium flex items-center justify-center gap-2 transition-all
              ${generateState === 'generating' 
                ? 'bg-white/10 text-white/50 cursor-wait' 
                : generateState === 'success'
                ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                : generateState === 'error'
                ? 'bg-red-500/20 text-red-300 border border-red-500/30'
                : 'bg-purple-500/20 text-purple-300 border border-purple-500/30 hover:bg-purple-500/30'
              }`}
          >
            {generateState === 'generating' ? (
              <>
                <Loader2 size={14} className="animate-spin" />
                生成中...
              </>
            ) : generateState === 'success' ? (
              <>
                <CheckCircle2 size={14} />
                生成成功
              </>
            ) : generateState === 'error' ? (
              <>
                <XCircle size={14} />
                生成失败
              </>
            ) : (
              <>
                <Wand2 size={14} />
                生成图片
              </>
            )}
          </button>
        </div>
      </div>
      
      {/* 信息区域 */}
      <div className="p-4">
        <div className="flex items-start justify-between mb-2">
          <h3 className="text-base font-medium text-white group-hover:text-purple-300 transition-colors">
            {name}
          </h3>
          {style && (
            <span className="text-[10px] px-1.5 py-0.5 bg-purple-500/10 rounded text-purple-300/60">
              {style}
            </span>
          )}
        </div>
        
        {prompt && (
          <p className="text-white/40 text-xs leading-relaxed line-clamp-3">
            {prompt}
          </p>
        )}
        
        {/* 图片数量指示 */}
        {scene.images && scene.images.length > 0 && (
          <div className="flex items-center gap-1.5 mt-3 pt-3 border-t border-white/[0.04]">
            <ImageIcon size={12} className="text-white/30" />
            <span className="text-[10px] text-white/30">
              {scene.images.length} 张图片
            </span>
          </div>
        )}
      </div>
    </motion.div>
  );
}

