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
  Film,
  Users,
  Layers,
  Eye,
  MoreHorizontal,
  Clapperboard,
  Video,
  Camera,
  MessageCircle,
  Clock,
  ChevronDown,
  ChevronUp,
  Play,
  X,
  Save,
  Edit3,
  Type,
  Upload,
  Plus,
  Trash2,
  AlertTriangle,
  Copy,
  Download,
  Search,
  Filter,
  Check
} from 'lucide-react';
import { api } from '@/services/api';
import type { 
  CharacterWithImages, 
  SceneWithImages,
  EntityImage,
  StoryboardSceneDetail,
  StoryboardShotDetail,
  CharacterLibraryItem,
  CharacterLibraryProjectInfo
} from '@/types/novelAnalyzer';

// Tab 类型
type TabType = 'characters' | 'scenes' | 'storyboard';

// 生成状态
interface GeneratingState {
  [key: string]: 'idle' | 'generating' | 'success' | 'error';
}

// 容器动画变体
const containerVariants = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: {
      staggerChildren: 0.06
    }
  }
};

// 卡片动画变体
const cardVariants = {
  hidden: { opacity: 0, y: 20, scale: 0.95 },
  show: { 
    opacity: 1, 
    y: 0, 
    scale: 1,
    transition: {
      type: "spring",
      stiffness: 300,
      damping: 24
    }
  }
};

// 将本地绝对路径转换为后端静态文件服务路径
// 例如: /Users/.../output/character_images/2/xxx.png -> http://127.0.0.1:8765/static/output/character_images/2/xxx.png
const convertToStaticPath = (path: string | null | undefined): string | null => {
  if (!path) return null;
  const outputMatch = path.match(/output[/\\](.+)$/);
  if (outputMatch) {
    return `http://127.0.0.1:8765/static/output/${outputMatch[1].replace(/\\/g, '/')}`;
  }
  return null;
};

export default function EntityManagerPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const analysisId = searchParams.get('id');
  
  // 数据状态
  const [characters, setCharacters] = useState<CharacterWithImages[]>([]);
  const [scenes, setScenes] = useState<SceneWithImages[]>([]);
  const [storyboardScenes, setStoryboardScenes] = useState<StoryboardSceneDetail[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string>('');
  
  // UI 状态
  const [activeTab, setActiveTab] = useState<TabType>('characters');
  const [generatingState, setGeneratingState] = useState<GeneratingState>({});
  const [selectedCard, setSelectedCard] = useState<string | null>(null);
  
  // 侧边栏状态
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [selectedCharacter, setSelectedCharacter] = useState<CharacterWithImages | null>(null);
  const [editingName, setEditingName] = useState('');
  const [editingPrompt, setEditingPrompt] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  
  // 创建角色弹窗状态
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [newCharacterName, setNewCharacterName] = useState('');
  const [newCharacterGender, setNewCharacterGender] = useState('');
  const [newCharacterAgeGroup, setNewCharacterAgeGroup] = useState('');
  const [newCharacterPrompt, setNewCharacterPrompt] = useState('');
  const [isCreating, setIsCreating] = useState(false);
  
  // 删除角色确认状态
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  
  // 复制角色状态
  const [duplicatingState, setDuplicatingState] = useState<{[key: number]: boolean}>({});
  
  // 导入角色弹窗状态
  const [importModalOpen, setImportModalOpen] = useState(false);
  const [importLibraryCharacters, setImportLibraryCharacters] = useState<CharacterLibraryItem[]>([]);
  const [importLibraryProjects, setImportLibraryProjects] = useState<CharacterLibraryProjectInfo[]>([]);
  const [importSelectedIds, setImportSelectedIds] = useState<Set<number>>(new Set());
  const [importSearchQuery, setImportSearchQuery] = useState('');
  const [importSelectedProject, setImportSelectedProject] = useState<number | null>(null);
  const [importIsLoading, setImportIsLoading] = useState(false);
  const [isImporting, setIsImporting] = useState(false);
  const [importPage, setImportPage] = useState(1);
  const [importTotal, setImportTotal] = useState(0);
  const importPageSize = 20;
  
  // 加载主体数据
  const loadEntities = useCallback(async () => {
    if (!analysisId) {
      setError('缺少分析ID');
      setIsLoading(false);
      return;
    }
    
    try {
      setIsLoading(true);
      
      // 并行加载实体列表和分镜头列表
      const [entitiesResponse, storyboardResponse] = await Promise.all([
        api.getEntitiesList(analysisId),
        api.getStoryboardList(analysisId).catch(() => ({ success: false, data: { scenes: [] } }))
      ]);
      
      if (entitiesResponse.success && entitiesResponse.data) {
        setCharacters(entitiesResponse.data.characters || []);
        setScenes(entitiesResponse.data.scenes || []);
      } else {
        setError(entitiesResponse.message || '加载失败');
      }
      
      // 加载分镜头数据（即使失败也不影响其他数据）
      if (storyboardResponse.success && storyboardResponse.data) {
        setStoryboardScenes(storyboardResponse.data.scenes || []);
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

  // 打开角色编辑侧边栏
  const handleOpenCharacterSidebar = (character: CharacterWithImages) => {
    const ctx = character.elementCtx || character as any;
    setSelectedCharacter(character);
    setEditingName(ctx.name || '');
    setEditingPrompt(ctx.prompt || ctx.description || '');
    setSidebarOpen(true);
    setSelectedCard(`char-${character.id}`);
  };

  // 关闭侧边栏
  const handleCloseSidebar = () => {
    setSidebarOpen(false);
    setSelectedCharacter(null);
    setSelectedCard(null);
  };

  // 保存角色信息
  const handleSaveCharacter = async () => {
    if (!selectedCharacter || !analysisId) return;
    
    setIsSaving(true);
    try {
      const response = await api.updateCharacterInfo(analysisId, selectedCharacter.id, {
        name: editingName,
        prompt: editingPrompt,
      });
      
      if (response.success) {
        // 更新本地状态
        setCharacters(prev => prev.map(c => {
          if (c.id === selectedCharacter.id) {
            return {
              ...c,
              elementCtx: {
                ...c.elementCtx,
                name: editingName,
                prompt: editingPrompt,
              }
            };
          }
          return c;
        }));
        // 更新选中的角色
        setSelectedCharacter(prev => prev ? {
          ...prev,
          elementCtx: {
            ...prev.elementCtx,
            name: editingName,
            prompt: editingPrompt,
          }
        } : null);
      }
    } catch (err) {
      console.error('Failed to save character:', err);
    } finally {
      setIsSaving(false);
    }
  };

  // 上传角色图片
  const handleUploadImage = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!selectedCharacter || !analysisId) return;
    
    const file = e.target.files?.[0];
    if (!file) return;
    
    // 验证文件类型
    const allowedTypes = ['image/png', 'image/jpeg', 'image/jpg', 'image/webp'];
    if (!allowedTypes.includes(file.type)) {
      alert('不支持的文件类型，请上传 PNG、JPG 或 WebP 格式的图片');
      return;
    }
    
    setIsUploading(true);
    try {
      const response = await api.uploadCharacterImage(analysisId, selectedCharacter.id, file);
      
      if (response.success && response.image_path) {
        // 刷新数据
        await loadEntities();
        
        // 更新选中角色的图片
        setSelectedCharacter(prev => {
          if (!prev) return null;
          return {
            ...prev,
            front_image_path: response.image_path,
          } as CharacterWithImages;
        });
      }
    } catch (err) {
      console.error('Failed to upload image:', err);
      alert('图片上传失败，请重试');
    } finally {
      setIsUploading(false);
      // 清空文件输入，以便可以再次选择同一文件
      e.target.value = '';
    }
  };

  // 打开创建角色弹窗
  const handleOpenCreateModal = () => {
    setNewCharacterName('');
    setNewCharacterGender('');
    setNewCharacterAgeGroup('');
    setNewCharacterPrompt('');
    setCreateModalOpen(true);
  };

  // 关闭创建角色弹窗
  const handleCloseCreateModal = () => {
    setCreateModalOpen(false);
  };

  // 创建角色
  const handleCreateCharacter = async () => {
    if (!analysisId || !newCharacterName.trim()) return;
    
    setIsCreating(true);
    try {
      const response = await api.createCharacter(analysisId, {
        name: newCharacterName.trim(),
        gender: newCharacterGender || undefined,
        age_group: newCharacterAgeGroup || undefined,
        prompt: newCharacterPrompt || undefined,
      });
      
      if (response.success && response.character) {
        // 刷新数据
        await loadEntities();
        // 关闭弹窗
        handleCloseCreateModal();
      } else {
        alert(response.error || '创建角色失败');
      }
    } catch (err) {
      console.error('Failed to create character:', err);
      alert('创建角色失败，请重试');
    } finally {
      setIsCreating(false);
    }
  };

  // 打开删除确认弹窗
  const handleOpenDeleteConfirm = () => {
    setDeleteConfirmOpen(true);
  };

  // 关闭删除确认弹窗
  const handleCloseDeleteConfirm = () => {
    setDeleteConfirmOpen(false);
  };

  // 删除角色
  const handleDeleteCharacter = async () => {
    if (!analysisId || !selectedCharacter) return;
    
    setIsDeleting(true);
    try {
      const response = await api.deleteCharacter(analysisId, selectedCharacter.id);
      
      if (response.success) {
        // 关闭确认弹窗和侧边栏
        handleCloseDeleteConfirm();
        handleCloseSidebar();
        // 刷新数据
        await loadEntities();
      } else {
        alert(response.error || '删除角色失败');
      }
    } catch (err) {
      console.error('Failed to delete character:', err);
      alert('删除角色失败，请重试');
    } finally {
      setIsDeleting(false);
    }
  };

  // 复制角色
  const handleDuplicateCharacter = async (character: CharacterWithImages, e: React.MouseEvent) => {
    e.stopPropagation(); // 阻止事件冒泡，避免触发卡片点击
    if (!analysisId) return;
    
    const ctx = character.elementCtx || character as any;
    const originalName = ctx.name || '未知角色';
    
    // 设置复制中状态
    setDuplicatingState(prev => ({ ...prev, [character.id]: true }));
    
    try {
      const response = await api.createCharacter(analysisId, {
        name: `${originalName} (副本)`,
        gender: ctx.gender || undefined,
        age_group: ctx.ageGroup || ctx.age_group || undefined,
        prompt: ctx.prompt || ctx.description || undefined,
      });
      
      if (response.success) {
        // 刷新数据
        await loadEntities();
      } else {
        alert(response.error || '复制角色失败');
      }
    } catch (err) {
      console.error('Failed to duplicate character:', err);
      alert('复制角色失败，请重试');
    } finally {
      setDuplicatingState(prev => ({ ...prev, [character.id]: false }));
    }
  };

  // 加载导入角色库数据
  const loadImportLibrary = useCallback(async () => {
    setImportIsLoading(true);
    try {
      const [charResult, projectsResult] = await Promise.all([
        api.getCharacterLibrary({
          page: importPage,
          page_size: importPageSize,
          search: importSearchQuery || undefined,
          project_id: importSelectedProject ?? undefined,
          has_image: true, // 只显示有图片的角色
        }),
        api.getCharacterLibraryProjects(),
      ]);

      if (charResult.success) {
        // 排除当前项目的角色（使用 UUID 比较）
        const filteredCharacters = charResult.characters.filter(
          char => char.project.uuid !== analysisId
        );
        setImportLibraryCharacters(filteredCharacters);
        setImportTotal(charResult.total);
      }
      if (projectsResult.success) {
        // 排除当前项目（使用 UUID 比较）
        const filteredProjects = projectsResult.projects.filter(
          p => p.uuid !== analysisId
        );
        setImportLibraryProjects(filteredProjects);
      }
    } catch (error) {
      console.error('加载角色库失败:', error);
    } finally {
      setImportIsLoading(false);
    }
  }, [importPage, importSearchQuery, importSelectedProject, analysisId]);

  // 打开导入弹窗
  const handleOpenImportModal = () => {
    setImportSelectedIds(new Set());
    setImportSearchQuery('');
    setImportSelectedProject(null);
    setImportPage(1);
    setImportModalOpen(true);
  };

  // 关闭导入弹窗
  const handleCloseImportModal = () => {
    setImportModalOpen(false);
    setImportSelectedIds(new Set());
  };

  // 切换角色选中状态
  const handleToggleImportSelect = (charId: number) => {
    setImportSelectedIds(prev => {
      const newSet = new Set(prev);
      if (newSet.has(charId)) {
        newSet.delete(charId);
      } else {
        newSet.add(charId);
      }
      return newSet;
    });
  };

  // 确认导入
  const handleConfirmImport = async () => {
    if (!analysisId || importSelectedIds.size === 0) return;
    
    setIsImporting(true);
    try {
      // 直接使用 UUID（analysisId 就是 UUID）
      const response = await api.batchImportCharacters(
        analysisId,
        Array.from(importSelectedIds)
      );
      
      if (response.success) {
        // 关闭弹窗并刷新
        handleCloseImportModal();
        await loadEntities();
      } else {
        alert(response.message || '导入失败');
      }
    } catch (err) {
      console.error('导入角色失败:', err);
      alert('导入角色失败，请重试');
    } finally {
      setIsImporting(false);
    }
  };

  // 当导入弹窗打开时加载数据
  useEffect(() => {
    if (importModalOpen) {
      loadImportLibrary();
    }
  }, [importModalOpen, loadImportLibrary]);

  // Loading 状态
  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#09090b] flex items-center justify-center relative overflow-hidden">
        {/* 背景装饰 */}
        <div className="absolute inset-0 overflow-hidden">
          <div className="absolute top-1/4 left-1/4 w-[600px] h-[600px] bg-violet-500/5 rounded-full blur-[120px]" />
          <div className="absolute bottom-1/4 right-1/4 w-[500px] h-[500px] bg-cyan-500/5 rounded-full blur-[100px]" />
        </div>
        
        <motion.div 
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          className="flex flex-col items-center gap-5 relative z-10"
        >
          <div className="relative">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-violet-500/20 to-cyan-500/20 flex items-center justify-center backdrop-blur-sm border border-white/10">
              <Loader2 className="w-7 h-7 text-white/50 animate-spin" />
            </div>
            <div className="absolute -inset-2 bg-gradient-to-r from-violet-500/20 to-cyan-500/20 rounded-3xl blur-xl animate-pulse" />
          </div>
          <div className="text-center">
            <span className="text-white/60 text-sm font-medium">正在加载主体数据</span>
            <p className="text-white/30 text-xs mt-1">请稍候...</p>
          </div>
        </motion.div>
      </div>
    );
  }

  // Error 状态
  if (error) {
    return (
      <div className="min-h-screen bg-[#09090b] flex items-center justify-center relative overflow-hidden">
        {/* 背景装饰 */}
        <div className="absolute inset-0 overflow-hidden">
          <div className="absolute top-1/3 left-1/3 w-[500px] h-[500px] bg-red-500/5 rounded-full blur-[100px]" />
        </div>
        
        <motion.div 
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-center max-w-md px-6 relative z-10"
        >
          <div className="w-20 h-20 rounded-3xl bg-gradient-to-br from-red-500/10 to-orange-500/10 flex items-center justify-center mx-auto mb-6 border border-red-500/20">
            <XCircle className="w-10 h-10 text-red-400/70" />
          </div>
          <h2 className="text-xl font-semibold text-white mb-3">加载失败</h2>
          <p className="text-white/40 text-sm mb-8 leading-relaxed">{error}</p>
          <div className="flex gap-4 justify-center">
            <button
              onClick={() => navigate('/')}
              className="px-6 py-2.5 bg-white/5 hover:bg-white/10 text-white/70 hover:text-white text-sm rounded-xl transition-all border border-white/10 cursor-pointer"
            >
              返回首页
            </button>
            <button
              onClick={loadEntities}
              className="px-6 py-2.5 bg-gradient-to-r from-cyan-500/20 to-violet-500/20 hover:from-cyan-500/30 hover:to-violet-500/30 text-white text-sm rounded-xl transition-all flex items-center gap-2 border border-cyan-500/20 cursor-pointer"
            >
              <RefreshCw size={14} />
              重新加载
            </button>
          </div>
        </motion.div>
      </div>
    );
  }

  return (
    <div className="h-screen bg-[#09090b] flex flex-col overflow-hidden relative">
      {/* 背景装饰 */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute -top-40 -right-40 w-[600px] h-[600px] bg-violet-500/[0.03] rounded-full blur-[100px]" />
        <div className="absolute -bottom-40 -left-40 w-[500px] h-[500px] bg-cyan-500/[0.03] rounded-full blur-[80px]" />
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[800px] h-[800px] bg-gradient-radial from-white/[0.01] to-transparent rounded-full" />
      </div>
      
      {/* 顶部导航 */}
      <header className="flex-shrink-0 border-b border-white/[0.06] bg-[#09090b]/80 backdrop-blur-2xl sticky top-0 z-50 window-drag-region">
        <div className="max-w-7xl mx-auto px-6 lg:px-8 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-5">
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => navigate(-1)}
                className="p-2.5 rounded-xl bg-white/[0.03] hover:bg-white/[0.08] text-white/40 hover:text-white/80 transition-all border border-white/[0.06] window-no-drag cursor-pointer"
              >
                <ArrowLeft size={16} />
              </motion.button>
              <div>
                <h1 className="text-lg font-semibold text-white flex items-center gap-2.5">
                  <div className="p-1.5 rounded-lg bg-gradient-to-br from-amber-400/20 to-orange-500/20 border border-amber-400/20">
                    <Sparkles size={14} className="text-amber-400" />
                  </div>
                  主体管理
                </h1>
                <p className="text-white/30 text-xs mt-1 flex items-center gap-2">
                  <span className="flex items-center gap-1">
                    <Users size={10} />
                    {characters.length} 个角色
                  </span>
                  <span className="text-white/20">·</span>
                  <span className="flex items-center gap-1">
                    <Layers size={10} />
                    {scenes.length} 个场景
                  </span>
                  <span className="text-white/20">·</span>
                  <span className="flex items-center gap-1">
                    <Clapperboard size={10} />
                    {storyboardScenes.reduce((acc, s) => acc + s.shots.length, 0)} 个镜头
                  </span>
                </p>
              </div>
            </div>
            
            {/* 右侧操作 */}
            <div className="flex items-center gap-3">
              <motion.button
                whileHover={{ scale: 1.05, rotate: 180 }}
                whileTap={{ scale: 0.95 }}
                transition={{ rotate: { duration: 0.3 } }}
                onClick={loadEntities}
                className="p-2.5 rounded-xl bg-white/[0.03] hover:bg-white/[0.08] text-white/40 hover:text-white/80 transition-all border border-white/[0.06] window-no-drag cursor-pointer"
                title="刷新数据"
              >
                <RefreshCw size={16} />
              </motion.button>
            </div>
          </div>
        </div>
      </header>

      {/* Tab 切换 */}
      <div className="border-b border-white/[0.06] bg-[#09090b]/50 backdrop-blur-xl relative z-10">
        <div className="max-w-7xl mx-auto px-6 lg:px-8">
          <div className="flex gap-1 relative">
            <TabButton
              active={activeTab === 'characters'}
              onClick={() => setActiveTab('characters')}
              icon={<User size={15} />}
              label="角色列表"
              count={characters.length}
              color="cyan"
            />
            <TabButton
              active={activeTab === 'scenes'}
              onClick={() => setActiveTab('scenes')}
              icon={<MapPin size={15} />}
              label="场景列表"
              count={scenes.length}
              color="violet"
            />
            <TabButton
              active={activeTab === 'storyboard'}
              onClick={() => setActiveTab('storyboard')}
              icon={<Clapperboard size={15} />}
              label="分镜头列表"
              count={storyboardScenes.reduce((acc, s) => acc + s.shots.length, 0)}
              color="amber"
            />
          </div>
        </div>
      </div>

      {/* 主内容区 */}
      <main className="flex-1 overflow-y-auto relative z-10">
        <div className="max-w-7xl mx-auto px-6 lg:px-8 py-8">
          <AnimatePresence mode="wait">
            {activeTab === 'characters' && (
              <motion.div
                key="characters"
                variants={containerVariants}
                initial="hidden"
                animate="show"
                exit={{ opacity: 0, y: -20 }}
              >
                <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6 gap-3 lg:gap-4">
                  {characters.map((char) => (
                    <motion.div key={char.id} variants={cardVariants}>
                      <CharacterCard
                        character={char}
                        generateState={getGenerateButtonState(`char-${char.id}`)}
                        onGenerate={() => handleGenerateCharacterImage(char.id)}
                        isSelected={selectedCard === `char-${char.id}`}
                        onSelect={() => handleOpenCharacterSidebar(char)}
                        isDuplicating={duplicatingState[char.id] || false}
                        onDuplicate={(e) => handleDuplicateCharacter(char, e)}
                      />
                    </motion.div>
                  ))}
                  {/* 添加角色卡片 - 导入和创建合并 */}
                  <motion.div variants={cardVariants}>
                    <div className="relative bg-gradient-to-b from-white/[0.02] to-transparent border-2 border-dashed border-white/[0.1] rounded-2xl overflow-hidden aspect-[3/4] flex flex-col">
                      {/* 导入角色按钮 */}
                      <motion.div
                        whileHover={{ backgroundColor: 'rgba(139, 92, 246, 0.08)' }}
                        whileTap={{ scale: 0.98 }}
                        onClick={handleOpenImportModal}
                        className="group flex-1 flex flex-col items-center justify-center cursor-pointer transition-all duration-200 border-b border-dashed border-white/[0.08]"
                      >
                        <div className="p-3 rounded-xl bg-gradient-to-br from-violet-500/10 to-pink-500/10 border border-violet-500/20 mb-2 group-hover:scale-110 group-hover:border-violet-400/40 transition-all">
                          <Download size={20} className="text-violet-400" />
                        </div>
                        <span className="text-white/50 group-hover:text-violet-300 text-xs font-medium transition-colors">
                          导入角色
                        </span>
                        <span className="text-white/25 text-[10px] mt-0.5">
                          从角色库导入
                        </span>
                      </motion.div>
                      
                      {/* 创建角色按钮 */}
                      <motion.div
                        whileHover={{ backgroundColor: 'rgba(6, 182, 212, 0.08)' }}
                        whileTap={{ scale: 0.98 }}
                        onClick={handleOpenCreateModal}
                        className="group flex-1 flex flex-col items-center justify-center cursor-pointer transition-all duration-200"
                      >
                        <div className="p-3 rounded-xl bg-gradient-to-br from-cyan-500/10 to-violet-500/10 border border-cyan-500/20 mb-2 group-hover:scale-110 group-hover:border-cyan-400/40 transition-all">
                          <Plus size={20} className="text-cyan-400" />
                        </div>
                        <span className="text-white/50 group-hover:text-cyan-300 text-xs font-medium transition-colors">
                          创建角色
                        </span>
                        <span className="text-white/25 text-[10px] mt-0.5">
                          手动添加新角色
                        </span>
                      </motion.div>
                    </div>
                  </motion.div>
                </div>
              </motion.div>
            )}
            {activeTab === 'scenes' && (
              <motion.div
                key="scenes"
                variants={containerVariants}
                initial="hidden"
                animate="show"
                exit={{ opacity: 0, y: -20 }}
              >
                {scenes.length === 0 ? (
                  <EmptyState type="scenes" />
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 lg:gap-5">
                    {scenes.map((scene, index) => (
                      <motion.div key={scene.id} variants={cardVariants}>
                        <SceneCard
                          scene={scene}
                          generateState={getGenerateButtonState(`scene-${scene.id}`)}
                          onGenerate={() => handleGenerateSceneImage(scene.id)}
                          isSelected={selectedCard === `scene-${scene.id}`}
                          onSelect={() => setSelectedCard(selectedCard === `scene-${scene.id}` ? null : `scene-${scene.id}`)}
                        />
                      </motion.div>
                    ))}
                  </div>
                )}
              </motion.div>
            )}
            {activeTab === 'storyboard' && (
              <motion.div
                key="storyboard"
                variants={containerVariants}
                initial="hidden"
                animate="show"
                exit={{ opacity: 0, y: -20 }}
              >
                {/* 顶部操作栏 */}
                <div className="flex items-center justify-between mb-6">
                  <div className="text-sm text-white/40">
                    共 {storyboardScenes.length} 个场景，
                    {storyboardScenes.reduce((acc, s) => acc + s.shots.length, 0)} 个镜头
                  </div>
                  <motion.button
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.98 }}
                    onClick={() => navigate(`/storyboard-editor?id=${analysisId}`)}
                    className="px-4 py-2.5 bg-gradient-to-r from-amber-500/20 to-orange-500/20 hover:from-amber-500/30 hover:to-orange-500/30 text-amber-300 text-sm font-medium rounded-xl transition-all flex items-center gap-2 border border-amber-500/20 cursor-pointer"
                  >
                    <Clapperboard size={16} />
                    打开分镜编辑器
                  </motion.button>
                </div>
                
                {storyboardScenes.length === 0 ? (
                  <EmptyState type="storyboard" />
                ) : (
                  <div className="space-y-6">
                    {storyboardScenes.map((scene) => (
                      <motion.div key={scene.id} variants={cardVariants}>
                        <StoryboardSceneCard scene={scene} />
                      </motion.div>
                    ))}
                  </div>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </main>

      {/* 角色编辑侧边栏 */}
      <AnimatePresence>
        {sidebarOpen && selectedCharacter && (
          <>
            {/* 遮罩层 */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="fixed inset-0 bg-black/50 backdrop-blur-sm z-40"
              onClick={handleCloseSidebar}
            />
            
            {/* 侧边栏 */}
            <motion.div
              initial={{ x: '100%' }}
              animate={{ x: 0 }}
              exit={{ x: '100%' }}
              transition={{ type: 'spring', damping: 25, stiffness: 300 }}
              className="fixed right-0 top-0 bottom-0 w-[420px] bg-[#0c0c0e] border-l border-white/[0.08] z-50 flex flex-col"
            >
              {/* 侧边栏头部 */}
              <div className="flex items-center justify-between p-5 border-b border-white/[0.06]">
                <div className="flex items-center gap-3">
                  <div className="p-2 rounded-xl bg-gradient-to-br from-cyan-500/20 to-violet-500/20 border border-cyan-500/20">
                    <User size={18} className="text-cyan-400" />
                  </div>
                  <div>
                    <h3 className="text-white font-medium">编辑角色</h3>
                    <p className="text-white/40 text-xs mt-0.5">修改角色信息和提示词</p>
                  </div>
                </div>
                <button
                  onClick={handleCloseSidebar}
                  className="p-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.08] text-white/40 hover:text-white transition-all cursor-pointer"
                >
                  <X size={18} />
                </button>
              </div>
              
              {/* 侧边栏内容 */}
              <div className="flex-1 overflow-y-auto p-5 space-y-6">
                {/* 角色图片预览 */}
                <div className="space-y-3">
                  <label className="text-xs text-white/50 uppercase tracking-wider flex items-center gap-2">
                    <ImageIcon size={12} />
                    角色图素材
                  </label>
                  <div className="aspect-[3/4] relative rounded-2xl overflow-hidden bg-gradient-to-br from-cyan-500/10 via-transparent to-violet-500/10 border border-white/[0.08]">
                    {(() => {
                      const currentImage = selectedCharacter.images?.find(img => img.is_current);
                      const localPath = currentImage?.path || (selectedCharacter as any).front_image_path;
                      const imageUrl = convertToStaticPath(localPath) || currentImage?.url || (selectedCharacter as any).front_image_url;
                      
                      return imageUrl ? (
                        <img 
                          src={imageUrl} 
                          alt={editingName}
                          className="w-full h-full object-cover"
                        />
                      ) : (
                        <div className="absolute inset-0 flex flex-col items-center justify-center">
                          <div className="w-16 h-16 rounded-2xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-center mb-3">
                            <User size={28} className="text-white/15" />
                          </div>
                          <span className="text-white/20 text-sm">暂无图片</span>
                        </div>
                      );
                    })()}
                    
                    {/* 操作按钮 */}
                    <div className="absolute bottom-3 left-3 right-3 flex gap-2">
                      {/* 上传图片按钮 */}
                      <label
                        className={`flex-1 py-2.5 bg-black/70 hover:bg-black/80 text-white text-sm font-medium rounded-xl border border-white/20 flex items-center justify-center gap-2 transition-all cursor-pointer backdrop-blur-md shadow-lg ${isUploading ? 'opacity-70 cursor-wait' : ''}`}
                      >
                        <input
                          type="file"
                          accept="image/png,image/jpeg,image/jpg,image/webp"
                          onChange={handleUploadImage}
                          disabled={isUploading}
                          className="hidden"
                        />
                        {isUploading ? (
                          <>
                            <Loader2 size={14} className="animate-spin" />
                            上传中...
                          </>
                        ) : (
                          <>
                            <Upload size={14} className="text-violet-400" />
                            上传
                          </>
                        )}
                      </label>
                      
                      {/* 生成图片按钮 */}
                      <button
                        onClick={() => handleGenerateCharacterImage(selectedCharacter.id)}
                        disabled={getGenerateButtonState(`char-${selectedCharacter.id}`) === 'generating'}
                        className="flex-1 py-2.5 bg-gradient-to-r from-cyan-600/90 to-cyan-500/90 hover:from-cyan-500 hover:to-cyan-400 text-white text-sm font-medium rounded-xl border border-cyan-400/30 flex items-center justify-center gap-2 transition-all cursor-pointer disabled:opacity-70 disabled:cursor-wait backdrop-blur-md shadow-lg"
                      >
                        {getGenerateButtonState(`char-${selectedCharacter.id}`) === 'generating' ? (
                          <>
                            <Loader2 size={14} className="animate-spin" />
                            生成中...
                          </>
                        ) : (
                          <>
                            <Wand2 size={14} />
                            生成
                          </>
                        )}
                      </button>
                    </div>
                  </div>
                </div>

                {/* 角色名字 */}
                <div className="space-y-3">
                  <label className="text-xs text-white/50 uppercase tracking-wider flex items-center gap-2">
                    <Type size={12} />
                    角色名字
                  </label>
                  <input
                    type="text"
                    value={editingName}
                    onChange={(e) => setEditingName(e.target.value)}
                    className="w-full px-4 py-3 bg-white/[0.03] border border-white/[0.08] rounded-xl text-white placeholder-white/30 focus:outline-none focus:border-cyan-500/40 focus:ring-1 focus:ring-cyan-500/20 transition-all"
                    placeholder="输入角色名字..."
                  />
                </div>

                {/* 角色提示词 */}
                <div className="space-y-3">
                  <label className="text-xs text-white/50 uppercase tracking-wider flex items-center gap-2">
                    <Edit3 size={12} />
                    角色描述
                  </label>
                  <textarea
                    value={editingPrompt}
                    onChange={(e) => setEditingPrompt(e.target.value)}
                    rows={12}
                    className="w-full px-4 py-3 bg-white/[0.03] border border-white/[0.08] rounded-xl text-white text-sm leading-relaxed placeholder-white/30 focus:outline-none focus:border-cyan-500/40 focus:ring-1 focus:ring-cyan-500/20 transition-all resize-none"
                    placeholder="输入角色描述提示词..."
                  />
                  <p className="text-white/30 text-xs">
                    {editingPrompt.length}/5000
                  </p>
                </div>

                {/* 角色标签信息 */}
                <div className="space-y-3">
                  <label className="text-xs text-white/50 uppercase tracking-wider">角色属性</label>
                  <div className="flex flex-wrap gap-2">
                    {(() => {
                      const ctx = selectedCharacter.elementCtx || selectedCharacter as any;
                      const gender = ctx.gender || '';
                      const ageGroup = ctx.ageGroup || ctx.age_group || '';
                      return (
                        <>
                          {gender && (
                            <span className="text-xs px-3 py-1.5 bg-cyan-500/10 text-cyan-300/80 rounded-lg border border-cyan-500/20">
                              {gender}
                            </span>
                          )}
                          {ageGroup && (
                            <span className="text-xs px-3 py-1.5 bg-violet-500/10 text-violet-300/80 rounded-lg border border-violet-500/20">
                              {ageGroup}
                            </span>
                          )}
                        </>
                      );
                    })()}
                  </div>
                </div>
              </div>
              
              {/* 侧边栏底部操作 */}
              <div className="p-5 border-t border-white/[0.06] space-y-3">
                <div className="flex gap-3">
                  <button
                    onClick={handleCloseSidebar}
                    className="flex-1 py-3 bg-white/[0.03] hover:bg-white/[0.08] text-white/60 hover:text-white text-sm font-medium rounded-xl border border-white/[0.08] transition-all cursor-pointer"
                  >
                    取消
                  </button>
                  <button
                    onClick={handleSaveCharacter}
                    disabled={isSaving}
                    className="flex-1 py-3 bg-gradient-to-r from-cyan-500/20 to-violet-500/20 hover:from-cyan-500/30 hover:to-violet-500/30 text-white text-sm font-medium rounded-xl border border-cyan-500/20 flex items-center justify-center gap-2 transition-all cursor-pointer disabled:opacity-50"
                  >
                    {isSaving ? (
                      <>
                        <Loader2 size={14} className="animate-spin" />
                        保存中...
                      </>
                    ) : (
                      <>
                        <Save size={14} />
                        保存修改
                      </>
                    )}
                  </button>
                </div>
                {/* 删除角色按钮 */}
                <button
                  onClick={handleOpenDeleteConfirm}
                  className="w-full py-2.5 bg-red-500/10 hover:bg-red-500/20 text-red-400 hover:text-red-300 text-sm font-medium rounded-xl border border-red-500/20 flex items-center justify-center gap-2 transition-all cursor-pointer"
                >
                  <Trash2 size={14} />
                  删除角色
                </button>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>

      {/* 创建角色弹窗 */}
      <AnimatePresence>
        {createModalOpen && (
          <>
            {/* 遮罩层 */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="fixed inset-0 bg-black/50 backdrop-blur-sm z-50"
              onClick={handleCloseCreateModal}
            />
            
            {/* 弹窗 */}
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: 20 }}
              transition={{ type: 'spring', damping: 25, stiffness: 300 }}
              className="fixed inset-0 flex items-center justify-center z-50 pointer-events-none"
            >
              <div className="w-[480px] bg-[#0c0c0e] border border-white/[0.08] rounded-2xl shadow-2xl pointer-events-auto">
                {/* 弹窗头部 */}
                <div className="flex items-center justify-between p-5 border-b border-white/[0.06]">
                  <div className="flex items-center gap-3">
                    <div className="p-2 rounded-xl bg-gradient-to-br from-cyan-500/20 to-violet-500/20 border border-cyan-500/20">
                      <Plus size={18} className="text-cyan-400" />
                    </div>
                    <div>
                      <h3 className="text-white font-medium">创建角色</h3>
                      <p className="text-white/40 text-xs mt-0.5">手动添加新角色到列表中</p>
                    </div>
                  </div>
                  <button
                    onClick={handleCloseCreateModal}
                    className="p-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.08] text-white/40 hover:text-white transition-all cursor-pointer"
                  >
                    <X size={18} />
                  </button>
                </div>
                
                {/* 弹窗内容 */}
                <div className="p-5 space-y-4">
                  {/* 角色名字 */}
                  <div className="space-y-2">
                    <label className="text-xs text-white/50 uppercase tracking-wider flex items-center gap-2">
                      <Type size={12} />
                      角色名字 <span className="text-red-400">*</span>
                    </label>
                    <input
                      type="text"
                      value={newCharacterName}
                      onChange={(e) => setNewCharacterName(e.target.value)}
                      className="w-full px-4 py-3 bg-white/[0.03] border border-white/[0.08] rounded-xl text-white placeholder-white/30 focus:outline-none focus:border-cyan-500/40 focus:ring-1 focus:ring-cyan-500/20 transition-all"
                      placeholder="输入角色名字..."
                      autoFocus
                    />
                  </div>

                  {/* 性别和年龄段 */}
                  <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <label className="text-xs text-white/50 uppercase tracking-wider">性别</label>
                      <select
                        value={newCharacterGender}
                        onChange={(e) => setNewCharacterGender(e.target.value)}
                        className="w-full px-4 py-3 bg-white/[0.03] border border-white/[0.08] rounded-xl text-white focus:outline-none focus:border-cyan-500/40 focus:ring-1 focus:ring-cyan-500/20 transition-all cursor-pointer"
                      >
                        <option value="" className="bg-[#1a1a1e]">选择性别</option>
                        <option value="男" className="bg-[#1a1a1e]">男</option>
                        <option value="女" className="bg-[#1a1a1e]">女</option>
                        <option value="未知" className="bg-[#1a1a1e]">未知</option>
                      </select>
                    </div>
                    <div className="space-y-2">
                      <label className="text-xs text-white/50 uppercase tracking-wider">年龄段</label>
                      <select
                        value={newCharacterAgeGroup}
                        onChange={(e) => setNewCharacterAgeGroup(e.target.value)}
                        className="w-full px-4 py-3 bg-white/[0.03] border border-white/[0.08] rounded-xl text-white focus:outline-none focus:border-cyan-500/40 focus:ring-1 focus:ring-cyan-500/20 transition-all cursor-pointer"
                      >
                        <option value="" className="bg-[#1a1a1e]">选择年龄段</option>
                        <option value="儿童" className="bg-[#1a1a1e]">儿童</option>
                        <option value="少年" className="bg-[#1a1a1e]">少年</option>
                        <option value="青年" className="bg-[#1a1a1e]">青年</option>
                        <option value="中年" className="bg-[#1a1a1e]">中年</option>
                        <option value="老年" className="bg-[#1a1a1e]">老年</option>
                      </select>
                    </div>
                  </div>

                  {/* 角色描述 */}
                  <div className="space-y-2">
                    <label className="text-xs text-white/50 uppercase tracking-wider flex items-center gap-2">
                      <Edit3 size={12} />
                      角色描述/绘画提示词
                    </label>
                    <textarea
                      value={newCharacterPrompt}
                      onChange={(e) => setNewCharacterPrompt(e.target.value)}
                      rows={5}
                      className="w-full px-4 py-3 bg-white/[0.03] border border-white/[0.08] rounded-xl text-white text-sm leading-relaxed placeholder-white/30 focus:outline-none focus:border-cyan-500/40 focus:ring-1 focus:ring-cyan-500/20 transition-all resize-none"
                      placeholder="描述角色的外貌特征、服装、气质等，用于生成角色图片..."
                    />
                  </div>
                </div>
                
                {/* 弹窗底部操作 */}
                <div className="p-5 border-t border-white/[0.06] flex gap-3">
                  <button
                    onClick={handleCloseCreateModal}
                    className="flex-1 py-3 bg-white/[0.03] hover:bg-white/[0.08] text-white/60 hover:text-white text-sm font-medium rounded-xl border border-white/[0.08] transition-all cursor-pointer"
                  >
                    取消
                  </button>
                  <button
                    onClick={handleCreateCharacter}
                    disabled={isCreating || !newCharacterName.trim()}
                    className="flex-1 py-3 bg-gradient-to-r from-cyan-500/20 to-violet-500/20 hover:from-cyan-500/30 hover:to-violet-500/30 text-white text-sm font-medium rounded-xl border border-cyan-500/20 flex items-center justify-center gap-2 transition-all cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    {isCreating ? (
                      <>
                        <Loader2 size={14} className="animate-spin" />
                        创建中...
                      </>
                    ) : (
                      <>
                        <Plus size={14} />
                        创建角色
                      </>
                    )}
                  </button>
                </div>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>

      {/* 删除确认弹窗 */}
      <AnimatePresence>
        {deleteConfirmOpen && selectedCharacter && (
          <>
            {/* 遮罩层 */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="fixed inset-0 bg-black/60 backdrop-blur-sm z-[60]"
              onClick={handleCloseDeleteConfirm}
            />
            
            {/* 弹窗 */}
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: 20 }}
              transition={{ type: 'spring', damping: 25, stiffness: 300 }}
              className="fixed inset-0 flex items-center justify-center z-[60] pointer-events-none"
            >
              <div className="w-[400px] bg-[#0c0c0e] border border-white/[0.08] rounded-2xl shadow-2xl pointer-events-auto">
                {/* 弹窗头部 */}
                <div className="flex items-center gap-4 p-5 border-b border-white/[0.06]">
                  <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/20">
                    <AlertTriangle size={24} className="text-red-400" />
                  </div>
                  <div>
                    <h3 className="text-white font-medium">确认删除角色</h3>
                    <p className="text-white/40 text-sm mt-0.5">此操作不可恢复</p>
                  </div>
                </div>
                
                {/* 弹窗内容 */}
                <div className="p-5">
                  <p className="text-white/70 text-sm leading-relaxed">
                    确定要删除角色 <span className="text-white font-medium">"{(selectedCharacter.elementCtx || selectedCharacter as any).name}"</span> 吗？
                  </p>
                  <p className="text-white/40 text-xs mt-2">
                    删除后，该角色的所有信息和图片将被永久移除。
                  </p>
                </div>
                
                {/* 弹窗底部操作 */}
                <div className="p-5 border-t border-white/[0.06] flex gap-3">
                  <button
                    onClick={handleCloseDeleteConfirm}
                    className="flex-1 py-3 bg-white/[0.03] hover:bg-white/[0.08] text-white/60 hover:text-white text-sm font-medium rounded-xl border border-white/[0.08] transition-all cursor-pointer"
                  >
                    取消
                  </button>
                  <button
                    onClick={handleDeleteCharacter}
                    disabled={isDeleting}
                    className="flex-1 py-3 bg-red-500/20 hover:bg-red-500/30 text-red-300 text-sm font-medium rounded-xl border border-red-500/30 flex items-center justify-center gap-2 transition-all cursor-pointer disabled:opacity-50"
                  >
                    {isDeleting ? (
                      <>
                        <Loader2 size={14} className="animate-spin" />
                        删除中...
                      </>
                    ) : (
                      <>
                        <Trash2 size={14} />
                        确认删除
                      </>
                    )}
                  </button>
                </div>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>

      {/* 导入角色弹窗 */}
      <AnimatePresence>
        {importModalOpen && (
          <>
            {/* 遮罩层 */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50"
              onClick={handleCloseImportModal}
            />
            
            {/* 弹窗 */}
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: 20 }}
              transition={{ type: 'spring', damping: 25, stiffness: 300 }}
              className="fixed inset-0 flex items-center justify-center z-50 pointer-events-none p-8"
            >
              <div className="w-full max-w-4xl max-h-[85vh] bg-[#0c0c0e] border border-white/[0.08] rounded-2xl shadow-2xl pointer-events-auto flex flex-col">
                {/* 弹窗头部 */}
                <div className="flex items-center justify-between p-5 border-b border-white/[0.06] flex-shrink-0">
                  <div className="flex items-center gap-3">
                    <div className="p-2 rounded-xl bg-gradient-to-br from-violet-500/20 to-pink-500/20 border border-violet-500/20">
                      <Download size={18} className="text-violet-400" />
                    </div>
                    <div>
                      <h3 className="text-white font-medium">从角色库导入</h3>
                      <p className="text-white/40 text-xs mt-0.5">选择要导入到当前项目的角色</p>
                    </div>
                  </div>
                  <button
                    onClick={handleCloseImportModal}
                    className="p-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.08] text-white/40 hover:text-white transition-all cursor-pointer"
                  >
                    <X size={18} />
                  </button>
                </div>

                {/* 筛选栏 */}
                <div className="px-5 py-4 border-b border-white/[0.06] flex-shrink-0">
                  <div className="flex items-center gap-3 flex-wrap">
                    {/* 搜索框 */}
                    <div className="relative group flex-1 min-w-[200px] max-w-[280px]">
                      <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-white/30 group-focus-within:text-violet-400 transition-colors" size={14} />
                      <input
                        type="text"
                        placeholder="搜索角色名..."
                        value={importSearchQuery}
                        onChange={(e) => {
                          setImportSearchQuery(e.target.value);
                          setImportPage(1);
                        }}
                        className="w-full pl-9 pr-3 py-2 bg-white/[0.03] rounded-lg text-sm text-white placeholder:text-white/30 border border-white/[0.08] focus:border-violet-500/40 focus:outline-none focus:ring-1 focus:ring-violet-500/20 transition-all"
                      />
                    </div>

                    {/* 项目筛选 */}
                    <select
                      value={importSelectedProject ?? ''}
                      onChange={(e) => {
                        setImportSelectedProject(e.target.value ? parseInt(e.target.value) : null);
                        setImportPage(1);
                      }}
                      className="px-3 py-2 bg-white/[0.03] rounded-lg text-sm text-white border border-white/[0.08] focus:border-violet-500/40 focus:outline-none cursor-pointer min-w-[160px]"
                    >
                      <option value="" className="bg-[#1a1a1e]">全部项目</option>
                      {importLibraryProjects.map(project => (
                        <option key={project.id} value={project.id} className="bg-[#1a1a1e]">
                          {project.name} ({project.character_count})
                        </option>
                      ))}
                    </select>

                    {/* 已选数量 */}
                    <div className="ml-auto text-sm text-white/50">
                      已选 <span className="text-violet-400 font-medium">{importSelectedIds.size}</span> 个角色
                    </div>
                  </div>
                </div>
                
                {/* 角色网格 */}
                <div className="flex-1 overflow-y-auto p-5">
                  {importIsLoading ? (
                    <div className="flex flex-col items-center justify-center py-16">
                      <Loader2 size={32} className="text-violet-400 animate-spin mb-4" />
                      <span className="text-white/40 text-sm">加载中...</span>
                    </div>
                  ) : importLibraryCharacters.length === 0 ? (
                    <div className="flex flex-col items-center justify-center py-16">
                      <div className="w-16 h-16 rounded-2xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-center mb-4">
                        <Users size={28} className="text-white/15" />
                      </div>
                      <span className="text-white/40 text-sm">
                        {importSearchQuery || importSelectedProject ? '没有找到匹配的角色' : '角色库为空'}
                      </span>
                    </div>
                  ) : (
                    <div className="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-5 lg:grid-cols-6 gap-3">
                      {importLibraryCharacters.map((char) => (
                        <ImportCharacterCard
                          key={char.id}
                          character={char}
                          isSelected={importSelectedIds.has(char.id)}
                          onToggle={() => handleToggleImportSelect(char.id)}
                        />
                      ))}
                    </div>
                  )}
                </div>
                
                {/* 弹窗底部操作 */}
                <div className="p-5 border-t border-white/[0.06] flex items-center justify-between flex-shrink-0">
                  <span className="text-sm text-white/40">
                    共 {importTotal} 个角色
                  </span>
                  <div className="flex gap-3">
                    <button
                      onClick={handleCloseImportModal}
                      className="px-6 py-2.5 bg-white/[0.03] hover:bg-white/[0.08] text-white/60 hover:text-white text-sm font-medium rounded-xl border border-white/[0.08] transition-all cursor-pointer"
                    >
                      取消
                    </button>
                    <button
                      onClick={handleConfirmImport}
                      disabled={isImporting || importSelectedIds.size === 0}
                      className="px-6 py-2.5 bg-gradient-to-r from-violet-500/20 to-pink-500/20 hover:from-violet-500/30 hover:to-pink-500/30 text-white text-sm font-medium rounded-xl border border-violet-500/20 flex items-center gap-2 transition-all cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      {isImporting ? (
                        <>
                          <Loader2 size={14} className="animate-spin" />
                          导入中...
                        </>
                      ) : (
                        <>
                          <Download size={14} />
                          导入 {importSelectedIds.size > 0 ? `(${importSelectedIds.size})` : ''}
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}

// Tab 按钮组件
function TabButton({ 
  active, 
  onClick, 
  icon, 
  label, 
  count, 
  color 
}: { 
  active: boolean; 
  onClick: () => void; 
  icon: React.ReactNode; 
  label: string; 
  count: number;
  color: 'cyan' | 'violet' | 'amber';
}) {
  const colorClasses = {
    cyan: {
      active: 'text-cyan-400',
      indicator: 'bg-gradient-to-r from-cyan-400 to-cyan-500',
      glow: 'shadow-cyan-500/30',
      badge: 'bg-cyan-500/20 text-cyan-300'
    },
    violet: {
      active: 'text-violet-400',
      indicator: 'bg-gradient-to-r from-violet-400 to-violet-500',
      glow: 'shadow-violet-500/30',
      badge: 'bg-violet-500/20 text-violet-300'
    },
    amber: {
      active: 'text-amber-400',
      indicator: 'bg-gradient-to-r from-amber-400 to-orange-500',
      glow: 'shadow-amber-500/30',
      badge: 'bg-amber-500/20 text-amber-300'
    }
  };

  return (
    <button
      onClick={onClick}
      className={`px-5 py-3.5 text-sm font-medium transition-all relative cursor-pointer ${
        active
          ? colorClasses[color].active
          : 'text-white/40 hover:text-white/60'
      }`}
    >
      <span className="flex items-center gap-2.5">
        {icon}
        {label}
        <span className={`text-xs px-2 py-0.5 rounded-full ${
          active 
            ? colorClasses[color].badge
            : 'bg-white/5 text-white/30'
        }`}>
          {count}
        </span>
      </span>
      {active && (
        <motion.div
          layoutId="activeTabIndicator"
          className={`absolute bottom-0 left-0 right-0 h-0.5 ${colorClasses[color].indicator} shadow-sm ${colorClasses[color].glow}`}
          transition={{ type: "spring", stiffness: 400, damping: 30 }}
        />
      )}
    </button>
  );
}

// 空状态组件
function EmptyState({ type }: { type: 'characters' | 'scenes' | 'storyboard' }) {
  const config = {
    characters: {
      icon: <User size={36} className="text-white/15" />,
      title: '暂无角色数据',
      description: '分析结果中未包含角色信息，请检查原文是否有角色描述'
    },
    scenes: {
      icon: <MapPin size={36} className="text-white/15" />,
      title: '暂无场景数据',
      description: '分析结果中未包含场景信息，请检查原文是否有场景描述'
    },
    storyboard: {
      icon: <Clapperboard size={36} className="text-white/15" />,
      title: '暂无分镜头数据',
      description: '分析结果中未包含分镜头信息，请先完成故事分析'
    }
  };

  return (
    <motion.div 
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="text-center py-24"
    >
      <div className="relative inline-block">
        <div className="w-24 h-24 rounded-3xl bg-gradient-to-br from-white/[0.03] to-white/[0.01] border border-white/[0.08] flex items-center justify-center mx-auto mb-6">
          {config[type].icon}
        </div>
        <div className="absolute -inset-4 bg-gradient-to-r from-violet-500/5 to-cyan-500/5 rounded-full blur-2xl" />
      </div>
      <h3 className="text-white/60 font-medium text-lg mb-2">
        {config[type].title}
      </h3>
      <p className="text-white/30 text-sm max-w-xs mx-auto">
        {config[type].description}
      </p>
    </motion.div>
  );
}

// 角色卡片组件
function CharacterCard({ 
  character, 
  generateState, 
  onGenerate,
  isSelected,
  onSelect,
  isDuplicating,
  onDuplicate
}: { 
  character: CharacterWithImages; 
  generateState: 'idle' | 'generating' | 'success' | 'error';
  onGenerate: () => void;
  isSelected: boolean;
  onSelect: () => void;
  isDuplicating: boolean;
  onDuplicate: (e: React.MouseEvent) => void;
}) {
  // 支持两种数据格式：嵌套格式 (elementCtx) 和扁平格式（直接字段）
  const ctx = character.elementCtx || character as any;
  const name = ctx.name || '未知角色';
  const gender = ctx.gender || '';
  const ageGroup = ctx.ageGroup || ctx.age_group || '';
  const prompt = ctx.prompt || ctx.description || '';
  
  // 支持两种图片格式：images 数组或直接的 front_image_path
  // 优先使用本地路径 (front_image_path)，转换为后端静态文件服务路径
  const currentImage = character.images?.find(img => img.is_current);
  const localPath = currentImage?.path || (character as any).front_image_path;
  const imageUrl = convertToStaticPath(localPath) || currentImage?.url || (character as any).front_image_url;
  
  return (
    <motion.div
      layout
      whileHover={{ y: -4 }}
      className={`group relative bg-gradient-to-b from-white/[0.04] to-white/[0.01] border rounded-2xl overflow-hidden transition-all duration-300 cursor-pointer ${
        isSelected 
          ? 'border-cyan-500/40 shadow-lg shadow-cyan-500/10' 
          : 'border-white/[0.08] hover:border-white/[0.15]'
      }`}
      onClick={onSelect}
    >
      {/* 图片区域 */}
      <div className="aspect-[3/4] relative overflow-hidden">
        {/* 背景渐变 */}
        <div className="absolute inset-0 bg-gradient-to-br from-cyan-500/10 via-transparent to-violet-500/10" />
        
        {imageUrl ? (
          <img 
            src={imageUrl} 
            alt={name}
            className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
          />
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <motion.div 
              whileHover={{ scale: 1.1, rotate: 5 }}
              className="w-14 h-14 rounded-2xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-center mb-3"
            >
              <User size={24} className="text-white/15" />
            </motion.div>
            <span className="text-white/20 text-xs">暂无图片</span>
          </div>
        )}
        
        {/* 顶部装饰条 */}
        <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-cyan-500/50 via-violet-500/50 to-cyan-500/50 opacity-0 group-hover:opacity-100 transition-opacity" />
        
        {/* 悬浮操作层 */}
        <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/40 to-transparent opacity-0 group-hover:opacity-100 transition-all duration-300 flex flex-col justify-end p-3">
          <GenerateButton
            state={generateState}
            onClick={(e) => {
              e.stopPropagation();
              onGenerate();
            }}
            color="cyan"
          />
        </div>

        {/* 右上角操作按钮区域 */}
        <div className="absolute top-2 right-2 flex items-center gap-1.5">
          {/* 复制按钮 */}
          <motion.button
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            onClick={onDuplicate}
            disabled={isDuplicating}
            className="p-1.5 bg-black/60 backdrop-blur-sm rounded-lg text-white/70 hover:text-white hover:bg-black/80 border border-white/10 transition-all cursor-pointer disabled:opacity-50 disabled:cursor-wait"
            title="复制角色"
          >
            {isDuplicating ? (
              <Loader2 size={12} className="animate-spin" />
            ) : (
              <Copy size={12} />
            )}
          </motion.button>
          
          {/* 图片数量角标 */}
          {character.images && character.images.length > 0 && (
            <div className="px-2 py-1 bg-black/60 backdrop-blur-sm rounded-lg text-[10px] text-white/70 flex items-center gap-1 border border-white/10">
              <ImageIcon size={10} />
              {character.images.length}
            </div>
          )}
        </div>
      </div>
      
      {/* 信息区域 */}
      <div className="p-3.5">
        <div className="flex items-start justify-between gap-2 mb-1.5">
          <h3 className="text-sm font-medium text-white truncate group-hover:text-cyan-300 transition-colors">
            {name}
          </h3>
          <button 
            className="p-1 rounded-md hover:bg-white/10 text-white/30 hover:text-white/60 transition-all opacity-0 group-hover:opacity-100 cursor-pointer"
            onClick={(e) => e.stopPropagation()}
          >
            <MoreHorizontal size={14} />
          </button>
        </div>
        
        {/* 标签 */}
        <div className="flex flex-wrap gap-1.5 mb-2">
          {gender && (
            <span className="text-[10px] px-2 py-0.5 bg-cyan-500/10 text-cyan-300/70 rounded-md border border-cyan-500/20">
              {gender}
            </span>
          )}
          {ageGroup && (
            <span className="text-[10px] px-2 py-0.5 bg-violet-500/10 text-violet-300/70 rounded-md border border-violet-500/20">
              {ageGroup}
            </span>
          )}
        </div>
        
        {prompt && (
          <p className="text-white/30 text-xs leading-relaxed line-clamp-2">
            {prompt}
          </p>
        )}
      </div>
    </motion.div>
  );
}

// 场景卡片组件
function SceneCard({ 
  scene, 
  generateState, 
  onGenerate,
  isSelected,
  onSelect
}: { 
  scene: SceneWithImages; 
  generateState: 'idle' | 'generating' | 'success' | 'error';
  onGenerate: () => void;
  isSelected: boolean;
  onSelect: () => void;
}) {
  // 支持两种数据格式：嵌套格式 (elementCtx) 和扁平格式（直接字段）
  const ctx = scene.elementCtx || scene as any;
  const name = ctx.name || '未知场景';
  const style = ctx.style || '';
  const prompt = ctx.prompt || ctx.description || '';
  
  // 支持两种图片格式：images 数组或直接的 image_path
  // 优先使用本地路径 (image_path)，转换为后端静态文件服务路径
  const currentImage = scene.images?.find(img => img.is_current);
  const localPath = currentImage?.path || (scene as any).image_path;
  const imageUrl = convertToStaticPath(localPath) || currentImage?.url || (scene as any).image_url;
  
  return (
    <motion.div
      layout
      whileHover={{ y: -4 }}
      className={`group relative bg-gradient-to-b from-white/[0.04] to-white/[0.01] border rounded-2xl overflow-hidden transition-all duration-300 cursor-pointer ${
        isSelected 
          ? 'border-violet-500/40 shadow-lg shadow-violet-500/10' 
          : 'border-white/[0.08] hover:border-white/[0.15]'
      }`}
      onClick={onSelect}
    >
      {/* 图片区域 - 场景用宽幅比例 */}
      <div className="aspect-video relative overflow-hidden">
        {/* 背景渐变 */}
        <div className="absolute inset-0 bg-gradient-to-br from-violet-500/10 via-transparent to-amber-500/10" />
        
        {imageUrl ? (
          <img 
            src={imageUrl} 
            alt={name}
            className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
          />
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <motion.div 
              whileHover={{ scale: 1.1, rotate: -5 }}
              className="w-16 h-16 rounded-2xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-center mb-3"
            >
              <MapPin size={28} className="text-white/15" />
            </motion.div>
            <span className="text-white/20 text-xs">暂无图片</span>
          </div>
        )}
        
        {/* 顶部装饰条 */}
        <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-violet-500/50 via-amber-500/50 to-violet-500/50 opacity-0 group-hover:opacity-100 transition-opacity" />
        
        {/* 悬浮操作层 */}
        <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/40 to-transparent opacity-0 group-hover:opacity-100 transition-all duration-300 flex flex-col justify-end p-4">
          <GenerateButton
            state={generateState}
            onClick={(e) => {
              e.stopPropagation();
              onGenerate();
            }}
            color="violet"
          />
        </div>

        {/* 图片数量角标 */}
        {scene.images && scene.images.length > 0 && (
          <div className="absolute top-3 right-3 px-2.5 py-1 bg-black/60 backdrop-blur-sm rounded-lg text-xs text-white/70 flex items-center gap-1.5 border border-white/10">
            <ImageIcon size={12} />
            {scene.images.length}
          </div>
        )}
      </div>
      
      {/* 信息区域 */}
      <div className="p-4">
        <div className="flex items-start justify-between gap-2 mb-2">
          <h3 className="text-base font-medium text-white group-hover:text-violet-300 transition-colors">
            {name}
          </h3>
          <div className="flex items-center gap-2">
            {style && (
              <span className="text-[10px] px-2 py-0.5 bg-violet-500/10 text-violet-300/70 rounded-md border border-violet-500/20">
                {style}
              </span>
            )}
            <button 
              className="p-1 rounded-md hover:bg-white/10 text-white/30 hover:text-white/60 transition-all opacity-0 group-hover:opacity-100 cursor-pointer"
              onClick={(e) => e.stopPropagation()}
            >
              <MoreHorizontal size={14} />
            </button>
          </div>
        </div>
        
        {prompt && (
          <p className="text-white/30 text-sm leading-relaxed line-clamp-2">
            {prompt}
          </p>
        )}
      </div>
    </motion.div>
  );
}

// 生成按钮组件
function GenerateButton({ 
  state, 
  onClick, 
  color 
}: { 
  state: 'idle' | 'generating' | 'success' | 'error'; 
  onClick: (e: React.MouseEvent) => void;
  color: 'cyan' | 'violet';
}) {
  const baseClasses = "w-full py-2.5 rounded-xl text-sm font-medium flex items-center justify-center gap-2 transition-all cursor-pointer";
  
  const colorVariants = {
    cyan: {
      idle: 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/30 hover:bg-cyan-500/30 hover:border-cyan-400/40',
      generating: 'bg-white/10 text-white/50 border border-white/10 cursor-wait',
      success: 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30',
      error: 'bg-red-500/20 text-red-300 border border-red-500/30'
    },
    violet: {
      idle: 'bg-violet-500/20 text-violet-300 border border-violet-500/30 hover:bg-violet-500/30 hover:border-violet-400/40',
      generating: 'bg-white/10 text-white/50 border border-white/10 cursor-wait',
      success: 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30',
      error: 'bg-red-500/20 text-red-300 border border-red-500/30'
    }
  };

  const content = {
    idle: (
      <>
        <Wand2 size={14} />
        生成图片
      </>
    ),
    generating: (
      <>
        <Loader2 size={14} className="animate-spin" />
        生成中...
      </>
    ),
    success: (
      <>
        <CheckCircle2 size={14} />
        生成成功
      </>
    ),
    error: (
      <>
        <XCircle size={14} />
        生成失败
      </>
    )
  };

  return (
    <motion.button
      whileHover={state === 'idle' ? { scale: 1.02 } : {}}
      whileTap={state === 'idle' ? { scale: 0.98 } : {}}
      onClick={onClick}
      disabled={state === 'generating'}
      className={`${baseClasses} ${colorVariants[color][state]}`}
    >
      {content[state]}
    </motion.button>
  );
}

// 分镜场景卡片组件
function StoryboardSceneCard({ scene }: { scene: StoryboardSceneDetail }) {
  const [isExpanded, setIsExpanded] = useState(true);
  
  return (
    <motion.div
      layout
      className="bg-gradient-to-b from-white/[0.04] to-white/[0.01] border border-white/[0.08] rounded-2xl overflow-hidden"
    >
      {/* 场景头部 */}
      <div 
        className="p-4 flex items-center justify-between cursor-pointer hover:bg-white/[0.02] transition-colors"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <div className="flex items-center gap-4">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-amber-500/20 to-orange-500/20 flex items-center justify-center border border-amber-500/20">
            <Film size={18} className="text-amber-400" />
          </div>
          <div>
            <h3 className="text-base font-medium text-white flex items-center gap-2">
              <span className="text-amber-400/80 text-sm">场景 {scene.scene_id}</span>
              <span className="text-white/20">|</span>
              {scene.scene_name}
            </h3>
            <div className="flex items-center gap-3 mt-1 text-xs text-white/40">
              <span className="flex items-center gap-1">
                <MapPin size={10} />
                {scene.location}
              </span>
              <span className="flex items-center gap-1">
                <Clock size={10} />
                {scene.time_of_day}
              </span>
              <span className="flex items-center gap-1">
                <Clapperboard size={10} />
                {scene.shots.length} 个镜头
              </span>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs px-2.5 py-1 bg-amber-500/10 text-amber-300/70 rounded-lg border border-amber-500/20">
            {scene.atmosphere}
          </span>
          <motion.div
            animate={{ rotate: isExpanded ? 180 : 0 }}
            transition={{ duration: 0.2 }}
            className="p-1.5 rounded-lg hover:bg-white/10 text-white/40"
          >
            <ChevronDown size={16} />
          </motion.div>
        </div>
      </div>
      
      {/* 场景描述 */}
      {scene.description && (
        <div className="px-4 pb-3">
          <p className="text-white/30 text-sm leading-relaxed pl-14">
            {scene.description}
          </p>
        </div>
      )}
      
      {/* 镜头列表 */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3 }}
            className="border-t border-white/[0.06]"
          >
            <div className="p-4 grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4 gap-4">
              {scene.shots.map((shot) => (
                <StoryboardShotCard key={shot.id} shot={shot} sceneId={scene.scene_id} />
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

// 分镜头卡片组件
function StoryboardShotCard({ shot, sceneId }: { shot: StoryboardShotDetail; sceneId: number }) {
  const hasImage = shot.image_url || shot.image_path;
  const hasVideo = shot.video_url || shot.video_path;
  
  // 状态样式映射
  const statusStyles = {
    pending: 'bg-white/5 text-white/40',
    generating: 'bg-amber-500/20 text-amber-300',
    completed: 'bg-emerald-500/20 text-emerald-300',
    error: 'bg-red-500/20 text-red-300'
  };
  
  return (
    <motion.div
      layout
      whileHover={{ y: -2 }}
      className="group bg-gradient-to-b from-white/[0.03] to-transparent border border-white/[0.06] rounded-xl overflow-hidden hover:border-amber-500/30 transition-all"
    >
      {/* 镜头图片区域 */}
      <div className="aspect-video relative overflow-hidden bg-gradient-to-br from-amber-500/5 to-orange-500/5">
        {hasImage ? (
          <img 
            src={shot.image_url || shot.image_path || ''} 
            alt={`镜头 ${shot.shot_number}`}
            className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
          />
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <div className="w-12 h-12 rounded-xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-center mb-2">
              <Camera size={20} className="text-white/15" />
            </div>
            <span className="text-white/20 text-xs">待生成</span>
          </div>
        )}
        
        {/* 镜头编号角标 */}
        <div className="absolute top-2 left-2 px-2 py-0.5 bg-black/70 backdrop-blur-sm rounded-md text-[10px] text-white/80 font-medium border border-white/10">
          {sceneId}-{shot.shot_number}
        </div>
        
        {/* 视频状态角标 */}
        {hasVideo && (
          <div className="absolute top-2 right-2 p-1.5 bg-black/70 backdrop-blur-sm rounded-md border border-white/10">
            <Play size={10} className="text-emerald-400" />
          </div>
        )}
        
        {/* 悬浮信息层 */}
        <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/30 to-transparent opacity-0 group-hover:opacity-100 transition-all duration-300 flex flex-col justify-end p-3">
          <p className="text-white/80 text-xs leading-relaxed line-clamp-3">
            {shot.composition}
          </p>
        </div>
      </div>
      
      {/* 镜头信息 */}
      <div className="p-3 space-y-2">
        {/* 镜头类型标签 */}
        <div className="flex flex-wrap gap-1.5">
          <span className="text-[10px] px-1.5 py-0.5 bg-amber-500/10 text-amber-300/70 rounded border border-amber-500/20">
            {shot.shot_type}
          </span>
          <span className="text-[10px] px-1.5 py-0.5 bg-violet-500/10 text-violet-300/70 rounded border border-violet-500/20">
            {shot.camera_angle}
          </span>
          {shot.camera_movement !== '静止镜头' && (
            <span className="text-[10px] px-1.5 py-0.5 bg-cyan-500/10 text-cyan-300/70 rounded border border-cyan-500/20">
              {shot.camera_movement}
            </span>
          )}
        </div>
        
        {/* 角色列表 */}
        {shot.characters && shot.characters.length > 0 && (
          <div className="flex items-center gap-1.5">
            <User size={10} className="text-white/30" />
            <span className="text-[10px] text-white/40">
              {shot.characters.join('、')}
            </span>
          </div>
        )}
        
        {/* 对白 */}
        {shot.dialogues && shot.dialogues.length > 0 && (
          <div className="space-y-1">
            {shot.dialogues.slice(0, 2).map((dialogue, idx) => (
              <div key={idx} className="flex items-start gap-1.5">
                <MessageCircle size={10} className="text-white/30 mt-0.5 flex-shrink-0" />
                <span className="text-[10px] text-white/40 line-clamp-1">
                  <span className="text-white/50">{dialogue.speaker}:</span> {dialogue.text}
                </span>
              </div>
            ))}
            {shot.dialogues.length > 2 && (
              <span className="text-[10px] text-white/30 pl-4">
                +{shot.dialogues.length - 2} 条对白
              </span>
            )}
          </div>
        )}
        
        {/* 状态指示器 */}
        <div className="flex items-center gap-2 pt-1 border-t border-white/[0.04]">
          <div className="flex items-center gap-1">
            <ImageIcon size={10} className="text-white/30" />
            <span className={`text-[9px] px-1.5 py-0.5 rounded ${statusStyles[shot.image_status]}`}>
              {shot.image_status === 'pending' ? '待生成' : 
               shot.image_status === 'generating' ? '生成中' :
               shot.image_status === 'completed' ? '已完成' : '失败'}
            </span>
          </div>
          <div className="flex items-center gap-1">
            <Video size={10} className="text-white/30" />
            <span className={`text-[9px] px-1.5 py-0.5 rounded ${statusStyles[shot.video_status]}`}>
              {shot.video_status === 'pending' ? '待生成' : 
               shot.video_status === 'generating' ? '生成中' :
               shot.video_status === 'completed' ? '已完成' : '失败'}
            </span>
          </div>
        </div>
      </div>
    </motion.div>
  );
}

// 导入角色卡片组件
function ImportCharacterCard({
  character,
  isSelected,
  onToggle,
}: {
  character: CharacterLibraryItem;
  isSelected: boolean;
  onToggle: () => void;
}) {
  const API_BASE = 'http://127.0.0.1:8765';
  
  // 获取图片URL
  const getImageUrl = (path: string | null | undefined): string | null => {
    if (!path) return null;
    if (path.startsWith('http://') || path.startsWith('https://')) {
      return path;
    }
    if (path.startsWith('/static/')) {
      return `${API_BASE}${path}`;
    }
    return null;
  };
  
  const imageUrl = getImageUrl(character.image_url);
  
  return (
    <motion.div
      whileHover={{ y: -2 }}
      whileTap={{ scale: 0.98 }}
      onClick={onToggle}
      className={`group relative cursor-pointer rounded-xl overflow-hidden border-2 transition-all duration-200 ${
        isSelected 
          ? 'border-violet-500 shadow-lg shadow-violet-500/20' 
          : 'border-transparent hover:border-white/20'
      }`}
    >
      {/* 图片区域 */}
      <div className="aspect-[3/4] relative overflow-hidden bg-gradient-to-br from-violet-500/10 to-pink-500/10">
        {imageUrl ? (
          <img
            src={imageUrl}
            alt={character.name}
            className="w-full h-full object-cover"
            onError={(e) => {
              (e.target as HTMLImageElement).style.display = 'none';
            }}
          />
        ) : (
          <div className="absolute inset-0 flex items-center justify-center">
            <User size={32} className="text-white/15" />
          </div>
        )}
        
        {/* 选中状态勾选 */}
        <div className={`absolute top-2 right-2 w-6 h-6 rounded-full flex items-center justify-center transition-all ${
          isSelected 
            ? 'bg-violet-500 border-2 border-white' 
            : 'bg-black/40 border border-white/30 opacity-0 group-hover:opacity-100'
        }`}>
          {isSelected && <Check size={14} className="text-white" />}
        </div>
        
        {/* 悬浮遮罩 */}
        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity" />
      </div>
      
      {/* 信息区域 */}
      <div className="p-2 bg-[#0c0c0e]">
        <h4 className="text-xs text-white font-medium truncate">{character.name}</h4>
        <p className="text-[10px] text-white/40 truncate mt-0.5">{character.project.name}</p>
      </div>
    </motion.div>
  );
}
