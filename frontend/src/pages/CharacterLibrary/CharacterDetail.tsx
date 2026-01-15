/**
 * 公共角色详情页
 * 
 * 功能：
 * - 查看角色详细信息
 * - 编辑角色信息
 * - 管理角色图片（多版本）
 * - 生成新预览图
 */
import { useState, useEffect, useCallback } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ChevronLeft,
  ChevronRight,
  Edit3,
  Save,
  X,
  Loader2,
  Trash2,
  Star,
  Sparkles,
  User,
  RefreshCw,
  Check,
  Bot,
  AlertTriangle,
} from 'lucide-react';
import { api } from '@/services/api';
import { getImageUrl as getImageUrlUtil } from '@/utils/imageUrl';
import PublicCharacterAgentPanel from './PublicCharacterAgentPanel';
import { usePublicCharacterAgent } from '@/contexts/PublicCharacterAgentContext';
import ImageGenerationModal from './ImageGenerationModal';
import { useNotification } from '@/hooks/useNotification';
import { SSE_EVENTS, PublicCharacterImageCompletedPayload, PublicCharacterImageFailedPayload } from '@/constants/sseEvents';

// 将路径转换为完整 URL
const getImageUrl = (path: string | null | undefined): string | null => {
  return getImageUrlUtil(path, path);
};

// 图片类型
interface CharacterImage {
  id: string;
  file_path: string | null;
  thumbnail_path: string | null;
  prompt_used: string | null;
  model: string | null;
  is_primary: boolean;
  created_at: string | null;
}

// 角色列表项类型（用于快速切换）
interface CharacterListItem {
  id: number;
  name: string;
  preview_image_path: string | null;
}

// 角色详情类型
interface CharacterDetail {
  id: number;
  name: string;
  gender: string | null;
  age: string | null;
  category: string | null;
  personality: string | null;
  appearance: string | null;
  background: string | null;
  abilities: string | null;
  prompt: string | null;
  voice_description: string | null;
  tags: string[];
  is_builtin: boolean;
  preview_image_path: string | null;
}

// 分类选项
const categoryOptions = [
  { value: '', label: '未分类' },
  { value: 'protagonist', label: '主角' },
  { value: 'supporting', label: '配角' },
  { value: 'villain', label: '反派' },
  { value: 'minor', label: '路人' },
  { value: '古风', label: '古风' },
  { value: '科幻', label: '科幻' },
  { value: '现代', label: '现代' },
  { value: '奇幻', label: '奇幻' },
];

// 性别选项
const genderOptions = [
  { value: '', label: '未知' },
  { value: 'male', label: '男' },
  { value: 'female', label: '女' },
  { value: 'unknown', label: '其他' },
];

// 性别显示映射
const genderDisplayMap: Record<string, string> = {
  'male': '♂ 男',
  'female': '♀ 女',
  '男': '♂ 男',
  '女': '♀ 女',
  '男性': '♂ 男',
  '女性': '♀ 女',
  'unknown': '其他',
};

const getGenderDisplay = (gender: string | null | undefined): string => {
  if (!gender) return '未知';
  return genderDisplayMap[gender] || gender;
};

export default function CharacterDetailPage() {
  const navigate = useNavigate();
  const { characterId } = useParams<{ characterId: string }>();
  
  // 获取智能体上下文，用于设置页面上下文
  const { setPageContext } = usePublicCharacterAgent();
  
  // 角色数据状态
  const [character, setCharacter] = useState<CharacterDetail | null>(null);
  const [images, setImages] = useState<CharacterImage[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  
  // 编辑状态
  const [isEditing, setIsEditing] = useState(false);
  const [editForm, setEditForm] = useState<Partial<CharacterDetail>>({});
  const [isSaving, setIsSaving] = useState(false);
  
  // 设置页面上下文 - 当角色数据加载后
  useEffect(() => {
    if (character) {
      setPageContext({
        page: 'character-library',
        tab: 'public-characters',
        focus: {
          type: 'public_character',
          id: character.id,
          name: character.name,
          context: {
            category: character.category || undefined,
            gender: character.gender || undefined,
          },
        },
        state: {
          editing: isEditing,
        },
      });
    }
    
    // 清理：离开页面时清空上下文
    return () => {
      setPageContext(null);
    };
  }, [character, isEditing, setPageContext]);
  
  // 图片操作状态
  const [isGenerating, setIsGenerating] = useState(false);
  const [deletingImageId, setDeletingImageId] = useState<string | null>(null);
  const [settingPrimaryId, setSettingPrimaryId] = useState<string | null>(null);
  
  // 当前显示的图片索引
  const [currentImageIndex, setCurrentImageIndex] = useState(0);
  
  // 当图片列表变化时，重置索引到主图位置
  useEffect(() => {
    if (images.length > 0) {
      const primaryIndex = images.findIndex(img => img.is_primary);
      setCurrentImageIndex(primaryIndex >= 0 ? primaryIndex : 0);
    }
  }, [images]);
  
  // 图片预览状态
  const [previewImage, setPreviewImage] = useState<CharacterImage | null>(null);
  
  // 角色列表（用于快速切换）
  const [characterList, setCharacterList] = useState<CharacterListItem[]>([]);
  const [currentCharacterIndex, setCurrentCharacterIndex] = useState(-1);
  
  // 删除确认状态
  const [deleteConfirmImage, setDeleteConfirmImage] = useState<CharacterImage | null>(null);
  
  // 提示消息
  const [toast, setToast] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
  
  // 智能体助手状态
  const [isChatCollapsed, setIsChatCollapsed] = useState(false);
  const [isChatMaximized, setIsChatMaximized] = useState(false);
  
  // 图片生成弹窗状态
  const [isGenerationModalOpen, setIsGenerationModalOpen] = useState(false);

  const showToast = (type: 'success' | 'error', message: string) => {
    setToast({ type, message });
    setTimeout(() => setToast(null), 3000);
  };
  
  // SSE 监听：图片生成完成
  useNotification(
    SSE_EVENTS.PUBLIC_CHARACTER.IMAGE_COMPLETED,
    useCallback((payload: PublicCharacterImageCompletedPayload) => {
      // 只处理当前角色的事件
      if (characterId && payload.id === parseInt(characterId)) {
        showToast('success', payload.message || '图片生成成功');
        setIsGenerating(false);
        setIsGenerationModalOpen(false);
        loadCharacter();
      }
    }, [characterId])
  );
  
  // SSE 监听：图片生成失败
  useNotification(
    SSE_EVENTS.PUBLIC_CHARACTER.IMAGE_FAILED,
    useCallback((payload: PublicCharacterImageFailedPayload) => {
      // 只处理当前角色的事件
      if (characterId && payload.id === parseInt(characterId)) {
        showToast('error', payload.message || payload.error || '图片生成失败');
        setIsGenerating(false);
      }
    }, [characterId])
  );

  // 加载角色数据
  const loadCharacter = useCallback(async () => {
    if (!characterId) return;
    
    setIsLoading(true);
    setError(null);
    
    try {
      const [detailRes, imagesRes] = await Promise.all([
        api.getPublicCharacterDetail(parseInt(characterId)),
        api.getPublicCharacterImages(parseInt(characterId)),
      ]);
      
      if (detailRes.success && detailRes.data) {
        setCharacter(detailRes.data as CharacterDetail);
        setEditForm(detailRes.data as CharacterDetail);
      }
      
      if (imagesRes.success) {
        setImages(imagesRes.images);
      }
    } catch (err) {
      setError('加载角色数据失败');
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  }, [characterId]);

  useEffect(() => {
    loadCharacter();
  }, [loadCharacter]);

  // 加载角色列表（用于快速切换）
  useEffect(() => {
    const loadCharacterList = async () => {
      try {
        const res = await api.getPublicCharacterLibrary({ page_size: 100 });
        if (res.success && res.characters) {
          setCharacterList(res.characters.map(c => ({
            id: c.id,
            name: c.name,
            preview_image_path: c.preview_image_path,
          })));
        }
      } catch (err) {
        console.error('加载角色列表失败:', err);
      }
    };
    loadCharacterList();
  }, []);

  // 更新当前角色在列表中的索引
  useEffect(() => {
    if (characterId && characterList.length > 0) {
      const index = characterList.findIndex(c => c.id === parseInt(characterId));
      setCurrentCharacterIndex(index);
    }
  }, [characterId, characterList]);

  // 切换到上一个角色
  const goToPrevCharacter = useCallback(() => {
    if (characterList.length > 0 && currentCharacterIndex > 0) {
      const prevChar = characterList[currentCharacterIndex - 1];
      navigate(`/character-library/${prevChar.id}`);
    }
  }, [characterList, currentCharacterIndex, navigate]);

  // 切换到下一个角色
  const goToNextCharacter = useCallback(() => {
    if (characterList.length > 0 && currentCharacterIndex < characterList.length - 1) {
      const nextChar = characterList[currentCharacterIndex + 1];
      navigate(`/character-library/${nextChar.id}`);
    }
  }, [characterList, currentCharacterIndex, navigate]);

  // 保存编辑
  const handleSave = async () => {
    if (!character) return;
    
    setIsSaving(true);
    try {
      const res = await api.updatePublicCharacter(character.id, {
        name: editForm.name,
        gender: editForm.gender || undefined,
        age: editForm.age || undefined,
        personality: editForm.personality || undefined,
        appearance: editForm.appearance || undefined,
        background: editForm.background || undefined,
        abilities: editForm.abilities || undefined,
        prompt: editForm.prompt || undefined,
        voice_description: editForm.voice_description || undefined,
        category: editForm.category || undefined,
        tags: editForm.tags,
      });
      
      if (res.success) {
        showToast('success', '保存成功');
        setIsEditing(false);
        loadCharacter();
      } else {
        showToast('error', res.message || '保存失败');
      }
    } catch {
      showToast('error', '保存失败');
    } finally {
      setIsSaving(false);
    }
  };

  // 打开图片生成弹窗
  const handleGenerateImage = () => {
    setIsGenerationModalOpen(true);
  };
  
  // 生成/改图（带参数）- 异步模式，提交后等待 SSE 事件
  const handleGenerateWithParams = async (params: {
    mode: 'generate' | 'edit';
    prompt: string;
    model: string;
    size: string;
    aspect_ratio: string;
    source_image_id?: string;
    strength?: number;
  }) => {
    if (!character) return;
    
    setIsGenerating(true);
    try {
      let res;
      
      if (params.mode === 'edit' && params.source_image_id) {
        // 改图模式
        res = await api.editPublicCharacterImage(character.id, {
          source_image_id: params.source_image_id,
          edit_prompt: params.prompt,
          model: params.model,
          size: params.size,
          aspect_ratio: params.aspect_ratio,
          strength: params.strength,
        });
      } else {
        // 文生图模式
        res = await api.generatePublicCharacterImage(character.id, {
          custom_prompt: params.prompt,
          model: params.model,
          size: params.size,
          aspect_ratio: params.aspect_ratio,
        });
      }
      
      if (res.success) {
        // 异步模式：任务已提交，显示提示，保持 isGenerating 状态等待 SSE 事件
        showToast('success', res.message || '任务已提交，正在生成中...');
        // 注意：不在这里关闭弹窗和设置 isGenerating=false
        // 这些操作由 SSE 事件回调处理
      } else {
        showToast('error', res.message || '提交失败');
        setIsGenerating(false);
      }
    } catch {
      showToast('error', '提交失败');
      setIsGenerating(false);
    }
    // 注意：成功时不在 finally 中设置 isGenerating=false，等待 SSE 事件
  };

  // 设置主图
  const handleSetPrimary = async (imageId: string) => {
    if (!character) return;
    
    setSettingPrimaryId(imageId);
    try {
      const res = await api.setPublicCharacterPrimaryImage(character.id, imageId);
      
      if (res.success) {
        showToast('success', '已设为主图');
        loadCharacter();
      }
    } catch {
      showToast('error', '设置失败');
    } finally {
      setSettingPrimaryId(null);
    }
  };

  // 请求删除图片（显示确认对话框）
  const requestDeleteImage = (image: CharacterImage) => {
    setDeleteConfirmImage(image);
  };
  
  // 确认删除图片
  const confirmDeleteImage = async () => {
    if (!character || !deleteConfirmImage) return;
    
    const imageId = deleteConfirmImage.id;
    setDeletingImageId(imageId);
    setDeleteConfirmImage(null);
    
    try {
      const res = await api.deletePublicCharacterImage(character.id, imageId);
      
      if (res.success) {
        showToast('success', '图片已删除');
        loadCharacter();
        if (previewImage?.id === imageId) {
          setPreviewImage(null);
        }
      }
    } catch {
      showToast('error', '删除失败');
    } finally {
      setDeletingImageId(null);
    }
  };
  
  // 取消删除
  const cancelDeleteImage = () => {
    setDeleteConfirmImage(null);
  };

  // 渲染加载状态
  if (isLoading) {
    return (
      <div className="h-screen w-screen bg-[#0a0a0c] flex items-center justify-center">
        <Loader2 className="animate-spin text-indigo-500" size={32} />
      </div>
    );
  }

  // 渲染错误状态
  if (error || !character) {
    return (
      <div className="h-screen w-screen bg-[#0a0a0c] flex flex-col items-center justify-center gap-4">
        <p className="text-red-400">{error || '角色不存在'}</p>
        <button
          onClick={() => navigate('/character-library')}
          className="px-4 py-2 bg-indigo-600 text-white rounded-lg cursor-pointer"
        >
          返回列表
        </button>
      </div>
    );
  }

  const primaryImage = images.find(img => img.is_primary) || images[0];
  
  // 当前显示的图片（用于快速切换）
  const currentImage = images[currentImageIndex] || primaryImage;
  
  // 切换到上一张图片
  const goToPrevImage = () => {
    if (images.length > 0) {
      setCurrentImageIndex(prev => (prev - 1 + images.length) % images.length);
    }
  };
  
  // 切换到下一张图片
  const goToNextImage = () => {
    if (images.length > 0) {
      setCurrentImageIndex(prev => (prev + 1) % images.length);
    }
  };

  return (
    <div className="h-screen w-screen bg-[#0a0a0c] overflow-hidden flex flex-col">
      {/* 顶部导航 */}
      <header className="flex-shrink-0 pt-10 pb-3 px-6 border-b border-white/5 bg-[#0a0a0c]/80 backdrop-blur-md window-drag-region z-10">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4 window-no-drag">
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => navigate('/character-library')}
              className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
            >
              <ChevronLeft size={20} />
            </motion.button>
            
            {/* 快速切换角色 */}
            <div className="flex items-center gap-1 bg-white/5 rounded-lg p-1">
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={goToPrevCharacter}
                disabled={currentCharacterIndex <= 0}
                className="p-1.5 text-gray-400 hover:text-white hover:bg-white/10 rounded-md transition-colors cursor-pointer disabled:opacity-30 disabled:cursor-not-allowed"
                title="上一个角色"
              >
                <ChevronLeft size={16} />
              </motion.button>
              <span className="px-2 text-xs text-gray-400 min-w-[60px] text-center">
                {currentCharacterIndex >= 0 ? `${currentCharacterIndex + 1} / ${characterList.length}` : '-'}
              </span>
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={goToNextCharacter}
                disabled={currentCharacterIndex < 0 || currentCharacterIndex >= characterList.length - 1}
                className="p-1.5 text-gray-400 hover:text-white hover:bg-white/10 rounded-md transition-colors cursor-pointer disabled:opacity-30 disabled:cursor-not-allowed"
                title="下一个角色"
              >
                <ChevronRight size={16} />
              </motion.button>
            </div>
            
            <div>
              <h1 className="text-lg font-semibold text-white">{character.name}</h1>
              <p className="text-xs text-gray-500">公共角色详情</p>
            </div>
          </div>
          
          <div className="flex items-center gap-2 window-no-drag">
            {!character.is_builtin && (
              isEditing ? (
                <>
                  <motion.button
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    onClick={() => {
                      setIsEditing(false);
                      setEditForm(character);
                    }}
                    className="flex items-center gap-2 px-3 py-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
                  >
                    <X size={16} />
                    取消
                  </motion.button>
                  <motion.button
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    onClick={handleSave}
                    disabled={isSaving}
                    className="flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg transition-colors cursor-pointer disabled:opacity-50"
                  >
                    {isSaving ? <Loader2 size={16} className="animate-spin" /> : <Save size={16} />}
                    保存
                  </motion.button>
                </>
              ) : (
                <motion.button
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={() => setIsEditing(true)}
                  className="flex items-center gap-2 px-4 py-2 bg-white/5 hover:bg-white/10 text-white rounded-lg transition-colors cursor-pointer"
                >
                  <Edit3 size={16} />
                  编辑
                </motion.button>
              )
            )}
            <motion.button
              whileHover={{ rotate: 180 }}
              transition={{ duration: 0.3 }}
              onClick={loadCharacter}
              className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
            >
              <RefreshCw size={18} />
            </motion.button>
          </div>
        </div>
      </header>

      {/* 主体区域 - 左右分栏 */}
      <div className="flex-1 flex overflow-hidden">
        {/* 左侧：主内容区 */}
        <div className={`flex-1 overflow-y-auto p-6 custom-scrollbar transition-all duration-300 ${
          isChatCollapsed ? '' : 'mr-[400px]'
        }`}>
          <div className="max-w-5xl mx-auto grid grid-cols-1 lg:grid-cols-2 gap-8">
            {/* 图片区域 */}
          <div className="space-y-4">
            {/* 主图 */}
            <div className="aspect-[3/4] rounded-2xl bg-[#0d0d10] overflow-hidden relative border border-white/5 group/main">
              {currentImage ? (
                <AnimatePresence mode="wait">
                  <motion.img
                    key={currentImage.id}
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.2 }}
                    src={getImageUrl(currentImage.file_path) || ''}
                    alt={character.name}
                    className="w-full h-full object-contain"
                  />
                </AnimatePresence>
              ) : (
                <div className="w-full h-full flex items-center justify-center">
                  <User size={80} className="text-gray-600" />
                </div>
              )}
              
              {/* 左右切换按钮 - 有多张图片时显示 */}
              {images.length > 1 && (
                <>
                  <motion.button
                    initial={{ opacity: 0 }}
                    whileHover={{ opacity: 1, scale: 1.1 }}
                    onClick={goToPrevImage}
                    className="absolute left-2 top-1/2 -translate-y-1/2 p-2 bg-black/50 hover:bg-black/70 
                             text-white rounded-full backdrop-blur-sm cursor-pointer
                             opacity-0 group-hover/main:opacity-70 transition-opacity"
                  >
                    <ChevronLeft size={24} />
                  </motion.button>
                  <motion.button
                    initial={{ opacity: 0 }}
                    whileHover={{ opacity: 1, scale: 1.1 }}
                    onClick={goToNextImage}
                    className="absolute right-2 top-1/2 -translate-y-1/2 p-2 bg-black/50 hover:bg-black/70 
                             text-white rounded-full backdrop-blur-sm cursor-pointer
                             opacity-0 group-hover/main:opacity-70 transition-opacity"
                  >
                    <ChevronRight size={24} />
                  </motion.button>
                </>
              )}
              
              {/* 图片计数器和主图标记 */}
              {images.length > 0 && (
                <div className="absolute top-3 left-3 flex items-center gap-2">
                  {/* 当前图片是主图的标记 */}
                  {currentImage?.is_primary && (
                    <div className="flex items-center gap-1 px-2 py-1 bg-indigo-500/90 rounded-lg backdrop-blur-sm">
                      <Star size={12} className="text-white fill-white" />
                      <span className="text-xs text-white font-medium">主图</span>
                    </div>
                  )}
                  {/* 图片位置指示器 */}
                  <div className="px-2 py-1 bg-black/50 rounded-lg backdrop-blur-sm">
                    <span className="text-xs text-white/80">{currentImageIndex + 1} / {images.length}</span>
                  </div>
                </div>
              )}
              
              {/* 快捷操作按钮 */}
              <div className="absolute top-3 right-3 flex items-center gap-2 opacity-0 group-hover/main:opacity-100 transition-opacity">
                {/* 设为主图按钮 */}
                {currentImage && !currentImage.is_primary && (
                  <motion.button
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    onClick={() => handleSetPrimary(currentImage.id)}
                    disabled={settingPrimaryId === currentImage.id}
                    className="flex items-center gap-1 px-2 py-1.5 bg-indigo-500/90 hover:bg-indigo-500 
                             text-white text-xs rounded-lg backdrop-blur-sm cursor-pointer disabled:opacity-50"
                    title="设为主图"
                  >
                    {settingPrimaryId === currentImage.id ? (
                      <Loader2 size={14} className="animate-spin" />
                    ) : (
                      <Star size={14} />
                    )}
                    设为主图
                  </motion.button>
                )}
                {/* 删除按钮 */}
                {currentImage && (
                  <motion.button
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    onClick={() => requestDeleteImage(currentImage)}
                    disabled={deletingImageId === currentImage.id}
                    className="p-1.5 bg-red-500/90 hover:bg-red-500 text-white rounded-lg 
                             backdrop-blur-sm cursor-pointer disabled:opacity-50"
                    title="删除图片"
                  >
                    {deletingImageId === currentImage.id ? (
                      <Loader2 size={14} className="animate-spin" />
                    ) : (
                      <Trash2 size={14} />
                    )}
                  </motion.button>
                )}
              </div>
              
              {/* 生成按钮 */}
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={handleGenerateImage}
                disabled={isGenerating}
                className="absolute bottom-4 right-4 flex items-center gap-2 px-4 py-2 bg-indigo-600/90 hover:bg-indigo-500 text-white rounded-xl backdrop-blur-sm cursor-pointer disabled:opacity-50 transition-colors"
              >
                {isGenerating ? (
                  <Loader2 size={18} className="animate-spin" />
                ) : (
                  <Sparkles size={18} />
                )}
                {isGenerating ? '生成中...' : '生成新图片'}
              </motion.button>
            </div>

            {/* 图片历史版本 */}
            {images.length > 0 && (
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-sm font-medium text-gray-400">图片版本 ({images.length})</h3>
                  <span className="text-[10px] text-gray-500">单击切换 · 双击放大</span>
                </div>
                <div className="flex gap-2 overflow-x-auto pb-2 custom-scrollbar">
                  {images.map((img, index) => (
                    <motion.div
                      key={img.id}
                      whileHover={{ scale: 1.02 }}
                      className={`relative flex-shrink-0 w-20 h-24 rounded-lg overflow-hidden border-2 cursor-pointer ${
                        index === currentImageIndex 
                          ? 'border-indigo-500 ring-2 ring-indigo-500/30' 
                          : img.is_primary 
                            ? 'border-indigo-500/50' 
                            : 'border-white/10 hover:border-white/30'
                      }`}
                      onClick={() => setCurrentImageIndex(index)}
                      onDoubleClick={() => setPreviewImage(img)}
                    >
                      <img
                        src={getImageUrl(img.thumbnail_path || img.file_path) || ''}
                        alt=""
                        className="w-full h-full object-cover"
                      />
                      
                      {/* 序号标记 */}
                      <div className={`absolute bottom-1 right-1 w-5 h-5 flex items-center justify-center rounded text-[10px] font-medium ${
                        index === currentImageIndex 
                          ? 'bg-indigo-500 text-white' 
                          : 'bg-black/60 text-white/80'
                      }`}>
                        {index + 1}
                      </div>
                      
                      {/* 主图标记 */}
                      {img.is_primary && (
                        <div className="absolute top-1 left-1 p-0.5 bg-indigo-500 rounded">
                          <Star size={10} className="text-white fill-white" />
                        </div>
                      )}
                    </motion.div>
                  ))}
                </div>
                
                {/* 选中图片的操作工具栏 */}
                {currentImage && (
                  <motion.div 
                    initial={{ opacity: 0, y: -8 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="mt-3 flex items-center justify-between bg-white/[0.03] rounded-lg p-2 border border-white/5"
                  >
                    <span className="text-xs text-gray-500 pl-2">
                      已选择第 {currentImageIndex + 1} 张
                      {currentImage.is_primary && (
                        <span className="ml-2 text-indigo-400">（主图）</span>
                      )}
                    </span>
                    <div className="flex items-center gap-2">
                      {!currentImage.is_primary && (
                        <button
                          onClick={() => handleSetPrimary(currentImage.id)}
                          disabled={settingPrimaryId === currentImage.id}
                          className="flex items-center gap-1.5 px-3 py-1.5 bg-indigo-500/20 hover:bg-indigo-500/30 
                                   text-indigo-300 text-xs rounded-md cursor-pointer transition-colors
                                   disabled:opacity-50 disabled:cursor-not-allowed"
                          title="设为主图"
                        >
                          {settingPrimaryId === currentImage.id ? (
                            <Loader2 size={12} className="animate-spin" />
                          ) : (
                            <Star size={12} />
                          )}
                          设为主图
                        </button>
                      )}
                      <button
                        onClick={() => requestDeleteImage(currentImage)}
                        disabled={deletingImageId === currentImage.id}
                        className="flex items-center gap-1.5 px-3 py-1.5 bg-red-500/20 hover:bg-red-500/30 
                                 text-red-300 text-xs rounded-md cursor-pointer transition-colors
                                 disabled:opacity-50 disabled:cursor-not-allowed"
                        title="删除图片"
                      >
                        {deletingImageId === currentImage.id ? (
                          <Loader2 size={12} className="animate-spin" />
                        ) : (
                          <Trash2 size={12} />
                        )}
                        删除
                      </button>
                    </div>
                  </motion.div>
                )}
              </div>
            )}
          </div>

          {/* 右侧：信息区域 */}
          <div className="space-y-6">
            {/* 基本信息 */}
            <div className="bg-white/[0.02] rounded-xl border border-white/5 p-6 space-y-4">
              <h3 className="text-sm font-medium text-gray-400 mb-4">基本信息</h3>
              
              {/* 名称 */}
              <div>
                <label className="block text-xs text-gray-500 mb-1">名称</label>
                {isEditing ? (
                  <input
                    type="text"
                    value={editForm.name || ''}
                    onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
                    className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white focus:outline-none focus:border-indigo-500"
                  />
                ) : (
                  <p className="text-white">{character.name}</p>
                )}
              </div>
              
              {/* 性别和年龄 */}
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs text-gray-500 mb-1">性别</label>
                  {isEditing ? (
                    <select
                      value={editForm.gender || ''}
                      onChange={(e) => setEditForm({ ...editForm, gender: e.target.value })}
                      className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white focus:outline-none focus:border-indigo-500"
                    >
                      {genderOptions.map(opt => (
                        <option key={opt.value} value={opt.value}>{opt.label}</option>
                      ))}
                    </select>
                  ) : (
                    <p className="text-gray-300">{getGenderDisplay(character.gender)}</p>
                  )}
                </div>
                <div>
                  <label className="block text-xs text-gray-500 mb-1">年龄</label>
                  {isEditing ? (
                    <input
                      type="text"
                      value={editForm.age || ''}
                      onChange={(e) => setEditForm({ ...editForm, age: e.target.value })}
                      className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white focus:outline-none focus:border-indigo-500"
                    />
                  ) : (
                    <p className="text-gray-300">{character.age || '未知'}</p>
                  )}
                </div>
              </div>
              
              {/* 分类 */}
              <div>
                <label className="block text-xs text-gray-500 mb-1">分类</label>
                {isEditing ? (
                  <select
                    value={editForm.category || ''}
                    onChange={(e) => setEditForm({ ...editForm, category: e.target.value })}
                    className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white focus:outline-none focus:border-indigo-500"
                  >
                    {categoryOptions.map(opt => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>
                ) : (
                  <p className="text-gray-300">{character.category || '未分类'}</p>
                )}
              </div>
            </div>

            {/* 角色描述 */}
            <div className="bg-white/[0.02] rounded-xl border border-white/5 p-6 space-y-4">
              <h3 className="text-sm font-medium text-gray-400 mb-4">角色描述</h3>
              
              {/* 性格特点 */}
              <div>
                <label className="block text-xs text-gray-500 mb-1">性格特点</label>
                {isEditing ? (
                  <textarea
                    value={editForm.personality || ''}
                    onChange={(e) => setEditForm({ ...editForm, personality: e.target.value })}
                    rows={2}
                    className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white focus:outline-none focus:border-indigo-500 resize-none"
                  />
                ) : (
                  <p className="text-gray-300 text-sm whitespace-pre-wrap">{character.personality || '-'}</p>
                )}
              </div>
              
              {/* 外貌描述 */}
              <div>
                <label className="block text-xs text-gray-500 mb-1">外貌描述</label>
                {isEditing ? (
                  <textarea
                    value={editForm.appearance || ''}
                    onChange={(e) => setEditForm({ ...editForm, appearance: e.target.value })}
                    rows={3}
                    className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white focus:outline-none focus:border-indigo-500 resize-none"
                  />
                ) : (
                  <p className="text-gray-300 text-sm whitespace-pre-wrap">{character.appearance || '-'}</p>
                )}
              </div>
              
              {/* 背景故事 */}
              <div>
                <label className="block text-xs text-gray-500 mb-1">背景故事</label>
                {isEditing ? (
                  <textarea
                    value={editForm.background || ''}
                    onChange={(e) => setEditForm({ ...editForm, background: e.target.value })}
                    rows={3}
                    className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white focus:outline-none focus:border-indigo-500 resize-none"
                  />
                ) : (
                  <p className="text-gray-300 text-sm whitespace-pre-wrap">{character.background || '-'}</p>
                )}
              </div>
            </div>

            {/* 绘画提示词 */}
            <div className="bg-white/[0.02] rounded-xl border border-white/5 p-6">
              <h3 className="text-sm font-medium text-gray-400 mb-4">绘画提示词</h3>
              {isEditing ? (
                <textarea
                  value={editForm.prompt || ''}
                  onChange={(e) => setEditForm({ ...editForm, prompt: e.target.value })}
                  rows={4}
                  placeholder="用于 AI 生成图片的英文提示词..."
                  className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white focus:outline-none focus:border-indigo-500 resize-none font-mono text-sm"
                />
              ) : (
                <p className="text-gray-300 text-sm whitespace-pre-wrap font-mono bg-white/5 p-3 rounded-lg">
                  {character.prompt || '暂无提示词'}
                </p>
              )}
            </div>

            {/* 标签 */}
            {character.tags && character.tags.length > 0 && (
              <div>
                <h3 className="text-sm font-medium text-gray-400 mb-3">标签</h3>
                <div className="flex flex-wrap gap-2">
                  {character.tags.map((tag, idx) => (
                    <span
                      key={idx}
                      className="px-2 py-1 text-xs bg-indigo-500/10 text-indigo-300 rounded-lg border border-indigo-500/20"
                    >
                      {tag}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
        </div>

        {/* 右侧：智能体助手面板 */}
        <AnimatePresence>
          {!isChatCollapsed && (
            <div className={isChatMaximized 
              ? 'fixed inset-4 z-50 rounded-2xl overflow-hidden' 
              : 'fixed right-0 top-[52px] bottom-0 w-[400px] z-20'
            }>
              <PublicCharacterAgentPanel
                isMaximized={isChatMaximized}
                onMaximize={() => setIsChatMaximized(!isChatMaximized)}
                onClose={() => setIsChatCollapsed(true)}
                onDataUpdated={loadCharacter}
              />
            </div>
          )}
        </AnimatePresence>

        {/* 折叠时的入口按钮 */}
        <AnimatePresence>
          {isChatCollapsed && (
            <motion.button
              initial={{ x: 100, opacity: 0 }}
              animate={{ x: 0, opacity: 1 }}
              exit={{ x: 100, opacity: 0 }}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => setIsChatCollapsed(false)}
              className="fixed right-4 bottom-6 z-20 p-4 bg-indigo-600 hover:bg-indigo-500 
                       text-white rounded-xl shadow-xl shadow-indigo-500/20 cursor-pointer
                       transition-colors"
              title="打开角色助手"
            >
              <Bot size={24} />
            </motion.button>
          )}
        </AnimatePresence>
      </div>

      {/* 图片预览弹窗 */}
      <AnimatePresence>
        {previewImage && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/80 backdrop-blur-sm flex items-center justify-center z-50 p-8"
            onClick={() => setPreviewImage(null)}
          >
            <motion.div
              initial={{ scale: 0.9, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.9, opacity: 0 }}
              className="relative max-w-4xl max-h-full"
              onClick={(e) => e.stopPropagation()}
            >
              <img
                src={getImageUrl(previewImage.file_path) || ''}
                alt=""
                className="max-w-full max-h-[80vh] object-contain rounded-xl"
              />
              <button
                onClick={() => setPreviewImage(null)}
                className="absolute top-4 right-4 p-2 bg-black/50 hover:bg-black/70 rounded-full text-white cursor-pointer"
              >
                <X size={20} />
              </button>
              
              {/* 图片信息 */}
              <div className="absolute bottom-4 left-4 right-4 bg-black/70 backdrop-blur-sm rounded-xl p-4">
                <div className="flex items-center justify-between">
                  <div className="text-sm text-gray-300">
                    <p>模型: {previewImage.model || '未知'}</p>
                    <p className="text-xs text-gray-500 mt-1">
                      创建于: {previewImage.created_at ? new Date(previewImage.created_at).toLocaleString() : '未知'}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    {!previewImage.is_primary && (
                      <button
                        onClick={() => handleSetPrimary(previewImage.id)}
                        disabled={settingPrimaryId === previewImage.id}
                        className="flex items-center gap-1 px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white text-sm rounded-lg cursor-pointer disabled:opacity-50"
                      >
                        {settingPrimaryId === previewImage.id ? (
                          <Loader2 size={14} className="animate-spin" />
                        ) : (
                          <Star size={14} />
                        )}
                        设为主图
                      </button>
                    )}
                    <button
                      onClick={() => requestDeleteImage(previewImage)}
                      disabled={deletingImageId === previewImage.id}
                      className="flex items-center gap-1 px-3 py-1.5 bg-red-600 hover:bg-red-500 text-white text-sm rounded-lg cursor-pointer disabled:opacity-50"
                    >
                      {deletingImageId === previewImage.id ? (
                        <Loader2 size={14} className="animate-spin" />
                      ) : (
                        <Trash2 size={14} />
                      )}
                      删除
                    </button>
                  </div>
                </div>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Toast 提示 */}
      <AnimatePresence>
        {toast && (
          <motion.div
            initial={{ opacity: 0, y: 50 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 50 }}
            className={`fixed bottom-8 left-1/2 -translate-x-1/2 px-5 py-3 rounded-xl shadow-2xl flex items-center gap-2 backdrop-blur-md border z-[100] ${
              toast.type === 'success'
                ? 'bg-emerald-600/90 border-emerald-500/50 text-white'
                : 'bg-red-600/90 border-red-500/50 text-white'
            }`}
          >
            {toast.type === 'success' ? <Check size={18} /> : <X size={18} />}
            <span className="text-sm font-medium">{toast.message}</span>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 删除图片确认对话框 */}
      <AnimatePresence>
        {deleteConfirmImage && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/70 backdrop-blur-sm z-[200] flex items-center justify-center p-4"
            onClick={cancelDeleteImage}
          >
            <motion.div
              initial={{ scale: 0.9, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.9, opacity: 0 }}
              className="bg-[#1a1a1f] rounded-2xl border border-white/10 p-6 max-w-sm w-full shadow-2xl"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex items-start gap-4 mb-5">
                <div className="w-12 h-12 rounded-full bg-red-500/20 flex items-center justify-center flex-shrink-0">
                  <AlertTriangle size={24} className="text-red-400" />
                </div>
                <div>
                  <h3 className="text-lg font-semibold text-white mb-1">确认删除图片</h3>
                  <p className="text-sm text-gray-400">
                    {deleteConfirmImage.is_primary 
                      ? '这是当前的主图，删除后将自动选择其他图片作为主图。' 
                      : '删除后无法恢复，确定要删除这张图片吗？'}
                  </p>
                </div>
              </div>
              
              {/* 图片预览 */}
              <div className="mb-5 rounded-lg overflow-hidden border border-white/10">
                <img 
                  src={getImageUrl(deleteConfirmImage.thumbnail_path || deleteConfirmImage.file_path) || ''} 
                  alt="" 
                  className="w-full h-32 object-cover"
                />
              </div>
              
              <div className="flex gap-3">
                <button
                  onClick={cancelDeleteImage}
                  className="flex-1 px-4 py-2.5 bg-white/5 hover:bg-white/10 text-gray-300 rounded-xl transition-colors cursor-pointer"
                >
                  取消
                </button>
                <button
                  onClick={confirmDeleteImage}
                  className="flex-1 px-4 py-2.5 bg-red-600 hover:bg-red-500 text-white rounded-xl transition-colors cursor-pointer flex items-center justify-center gap-2"
                >
                  <Trash2 size={16} />
                  确认删除
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
      
      {/* 图片生成配置弹窗 */}
      <ImageGenerationModal
        isOpen={isGenerationModalOpen}
        onClose={() => setIsGenerationModalOpen(false)}
        onGenerate={handleGenerateWithParams}
        isGenerating={isGenerating}
        defaultPrompt={character?.prompt || character?.appearance || ''}
        images={images}
        currentImageId={images[currentImageIndex]?.id}
        getImageUrl={getImageUrl}
      />
    </div>
  );
}
