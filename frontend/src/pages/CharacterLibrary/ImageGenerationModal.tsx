/**
 * 图片生成配置弹窗
 * 
 * 功能：
 * - 选择生成模式：文生图 / 改图
 * - 配置模型、尺寸、宽高比
 * - 编辑提示词
 * - 改图模式下选择源图片和修改强度
 */
import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  Sparkles,
  Wand2,
  Image as ImageIcon,
  Settings2,
  Loader2,
  ChevronDown,
} from 'lucide-react';

// 可用的模型选项
const MODEL_OPTIONS = [
  { value: 'seedream-5.0', label: '即梦 5.0', description: '最新版本，质量更高，细节更丰富' },
  { value: 'seedream-4.5', label: '即梦 4.5', description: '风格一致性强，质量更高' },
  { value: 'seedream-4.0', label: '即梦 4.0', description: '速度更快，真实感强' },
  { value: 'nano-banana', label: 'Nano Banana', description: '轻量级，速度快' },
  { value: 'nano-banana-pro', label: 'Nano Banana Pro', description: '高级版，支持更高分辨率' },
];

// 尺寸选项
const SIZE_OPTIONS = [
  { value: '2K', label: '2K', description: '标准质量' },
  { value: '4K', label: '4K', description: '高清质量' },
];

// 宽高比选项
const ASPECT_RATIO_OPTIONS = [
  { value: '1:1', label: '1:1', description: '正方形' },
  { value: '3:4', label: '3:4', description: '竖屏（推荐）' },
  { value: '4:3', label: '4:3', description: '横屏' },
  { value: '9:16', label: '9:16', description: '手机竖屏' },
  { value: '16:9', label: '16:9', description: '宽屏' },
  { value: '2:3', label: '2:3', description: '摄影竖屏' },
  { value: '3:2', label: '3:2', description: '摄影横屏' },
];

// 图片信息接口
interface CharacterImage {
  id: string;
  file_path: string | null;
  thumbnail_path: string | null;
  prompt_used: string | null;
  model: string | null;
  is_primary: boolean;
  created_at: string | null;
}

interface ImageGenerationModalProps {
  isOpen: boolean;
  onClose: () => void;
  onGenerate: (params: {
    mode: 'generate' | 'edit';
    prompt: string;
    model: string;
    size: string;
    aspect_ratio: string;
    source_image_id?: string;
    strength?: number;
  }) => Promise<void>;
  isGenerating: boolean;
  defaultPrompt: string;
  images: CharacterImage[];
  currentImageId?: string;
  getImageUrl: (path: string | null | undefined) => string | null;
}

export default function ImageGenerationModal({
  isOpen,
  onClose,
  onGenerate,
  isGenerating,
  defaultPrompt,
  images,
  currentImageId,
  getImageUrl,
}: ImageGenerationModalProps) {
  // 生成模式
  const [mode, setMode] = useState<'generate' | 'edit'>('generate');
  
  // 配置参数
  const [prompt, setPrompt] = useState(defaultPrompt);
  const [model, setModel] = useState('seedream-5.0');
  const [size, setSize] = useState('2K');
  const [aspectRatio, setAspectRatio] = useState('3:4');
  
  // 改图参数
  const [sourceImageId, setSourceImageId] = useState(currentImageId || (images[0]?.id ?? ''));
  const [strength, setStrength] = useState(0.6);
  
  // 展开/收起高级选项
  const [showAdvanced, setShowAdvanced] = useState(false);
  
  // 当弹窗打开时重置状态
  useEffect(() => {
    if (isOpen) {
      setPrompt(defaultPrompt);
      setSourceImageId(currentImageId || (images[0]?.id ?? ''));
    }
  }, [isOpen, defaultPrompt, currentImageId, images]);
  
  // 处理提交
  const handleSubmit = async () => {
    if (!prompt.trim()) return;
    
    await onGenerate({
      mode,
      prompt: prompt.trim(),
      model,
      size,
      aspect_ratio: aspectRatio,
      source_image_id: mode === 'edit' ? sourceImageId : undefined,
      strength: mode === 'edit' ? strength : undefined,
    });
  };
  
  // 获取选中的源图片
  const selectedSourceImage = images.find(img => img.id === sourceImageId);
  
  if (!isOpen) return null;
  
  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm"
        onClick={onClose}
      >
        <motion.div
          initial={{ scale: 0.9, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          exit={{ scale: 0.9, opacity: 0 }}
          transition={{ type: 'spring', damping: 25, stiffness: 300 }}
          className="relative w-full max-w-xl bg-[#1a1a1f] rounded-2xl shadow-2xl border border-white/10 overflow-hidden"
          onClick={e => e.stopPropagation()}
        >
          {/* 头部 */}
          <div className="flex items-center justify-between px-6 py-4 border-b border-white/10">
            <div className="flex items-center gap-3">
              <div className="p-2 bg-indigo-500/20 rounded-lg">
                <Sparkles size={20} className="text-indigo-400" />
              </div>
              <h2 className="text-lg font-semibold text-white">生成图片</h2>
            </div>
            <button
              onClick={onClose}
              className="p-2 text-white/60 hover:text-white hover:bg-white/10 rounded-lg transition-colors cursor-pointer"
            >
              <X size={20} />
            </button>
          </div>
          
          {/* 内容 */}
          <div className="p-6 space-y-5 max-h-[70vh] overflow-y-auto">
            {/* 模式切换 */}
            <div className="flex gap-2 p-1 bg-white/5 rounded-xl">
              <button
                onClick={() => setMode('generate')}
                className={`flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg font-medium transition-all cursor-pointer ${
                  mode === 'generate'
                    ? 'bg-indigo-600 text-white shadow-lg'
                    : 'text-white/60 hover:text-white hover:bg-white/5'
                }`}
              >
                <Wand2 size={16} />
                文生图
              </button>
              <button
                onClick={() => setMode('edit')}
                disabled={images.length === 0}
                className={`flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg font-medium transition-all cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed ${
                  mode === 'edit'
                    ? 'bg-violet-600 text-white shadow-lg'
                    : 'text-white/60 hover:text-white hover:bg-white/5'
                }`}
              >
                <ImageIcon size={16} />
                改图
              </button>
            </div>
            
            {/* 改图模式：选择源图片 */}
            {mode === 'edit' && images.length > 0 && (
              <div className="space-y-2">
                <label className="text-sm font-medium text-white/80">选择源图片</label>
                <div className="flex gap-2 overflow-x-auto pb-2">
                  {images.map(img => (
                    <button
                      key={img.id}
                      onClick={() => setSourceImageId(img.id)}
                      className={`relative flex-shrink-0 w-16 h-20 rounded-lg overflow-hidden border-2 transition-all cursor-pointer ${
                        sourceImageId === img.id
                          ? 'border-violet-500 ring-2 ring-violet-500/30'
                          : 'border-transparent hover:border-white/30'
                      }`}
                    >
                      <img
                        src={getImageUrl(img.thumbnail_path || img.file_path) || ''}
                        alt=""
                        className="w-full h-full object-cover"
                      />
                    </button>
                  ))}
                </div>
              </div>
            )}
            
            {/* 提示词输入 */}
            <div className="space-y-2">
              <label className="text-sm font-medium text-white/80">
                {mode === 'generate' ? '绘画提示词' : '编辑指令'}
              </label>
              <textarea
                value={prompt}
                onChange={e => setPrompt(e.target.value)}
                placeholder={mode === 'generate' 
                  ? '描述你想要生成的角色形象...'
                  : '描述你想要的修改，例如：换成红色头发、穿上盔甲...'
                }
                rows={4}
                className="w-full px-4 py-3 bg-white/5 border border-white/10 rounded-xl text-white placeholder-white/40 resize-none focus:outline-none focus:border-indigo-500/50 focus:ring-2 focus:ring-indigo-500/20 transition-all"
              />
            </div>
            
            {/* 基础选项：模型 */}
            <div className="space-y-2">
              <label className="text-sm font-medium text-white/80">模型</label>
              <div className="grid grid-cols-2 gap-2">
                {MODEL_OPTIONS.map(opt => (
                  <button
                    key={opt.value}
                    onClick={() => setModel(opt.value)}
                    className={`px-3 py-2 rounded-lg text-sm text-left transition-all cursor-pointer ${
                      model === opt.value
                        ? 'bg-indigo-600/30 border border-indigo-500/50 text-white'
                        : 'bg-white/5 border border-transparent text-white/70 hover:bg-white/10 hover:text-white'
                    }`}
                  >
                    <div className="font-medium">{opt.label}</div>
                    <div className="text-xs opacity-60 mt-0.5">{opt.description}</div>
                  </button>
                ))}
              </div>
            </div>
            
            {/* 高级选项折叠 */}
            <button
              onClick={() => setShowAdvanced(!showAdvanced)}
              className="flex items-center gap-2 text-sm text-white/60 hover:text-white transition-colors cursor-pointer"
            >
              <Settings2 size={14} />
              高级选项
              <ChevronDown
                size={14}
                className={`transition-transform ${showAdvanced ? 'rotate-180' : ''}`}
              />
            </button>
            
            {showAdvanced && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: 'auto', opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                className="space-y-4"
              >
                {/* 尺寸 */}
                <div className="space-y-2">
                  <label className="text-sm font-medium text-white/80">尺寸</label>
                  <div className="flex gap-2">
                    {SIZE_OPTIONS.map(opt => (
                      <button
                        key={opt.value}
                        onClick={() => setSize(opt.value)}
                        className={`flex-1 px-3 py-2 rounded-lg text-sm transition-all cursor-pointer ${
                          size === opt.value
                            ? 'bg-indigo-600/30 border border-indigo-500/50 text-white'
                            : 'bg-white/5 border border-transparent text-white/70 hover:bg-white/10'
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                </div>
                
                {/* 宽高比 */}
                <div className="space-y-2">
                  <label className="text-sm font-medium text-white/80">宽高比</label>
                  <div className="flex flex-wrap gap-2">
                    {ASPECT_RATIO_OPTIONS.map(opt => (
                      <button
                        key={opt.value}
                        onClick={() => setAspectRatio(opt.value)}
                        className={`px-3 py-1.5 rounded-lg text-sm transition-all cursor-pointer ${
                          aspectRatio === opt.value
                            ? 'bg-indigo-600/30 border border-indigo-500/50 text-white'
                            : 'bg-white/5 border border-transparent text-white/70 hover:bg-white/10'
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                </div>
                
                {/* 改图强度 */}
                {mode === 'edit' && (
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <label className="text-sm font-medium text-white/80">修改强度</label>
                      <span className="text-sm text-white/60">{Math.round(strength * 100)}%</span>
                    </div>
                    <input
                      type="range"
                      min="0.1"
                      max="1"
                      step="0.05"
                      value={strength}
                      onChange={e => setStrength(parseFloat(e.target.value))}
                      className="w-full h-2 bg-white/10 rounded-full appearance-none cursor-pointer
                               [&::-webkit-slider-thumb]:appearance-none
                               [&::-webkit-slider-thumb]:w-4 [&::-webkit-slider-thumb]:h-4
                               [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-violet-500
                               [&::-webkit-slider-thumb]:cursor-pointer [&::-webkit-slider-thumb]:shadow-lg"
                    />
                    <div className="flex justify-between text-xs text-white/40">
                      <span>轻微调整</span>
                      <span>大幅修改</span>
                    </div>
                  </div>
                )}
              </motion.div>
            )}
          </div>
          
          {/* 底部操作 */}
          <div className="flex gap-3 px-6 py-4 border-t border-white/10 bg-white/5">
            <button
              onClick={onClose}
              disabled={isGenerating}
              className="flex-1 px-4 py-2.5 bg-white/10 hover:bg-white/15 text-white rounded-xl font-medium transition-colors cursor-pointer disabled:opacity-50"
            >
              取消
            </button>
            <button
              onClick={handleSubmit}
              disabled={isGenerating || !prompt.trim()}
              className={`flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl font-medium transition-all cursor-pointer disabled:opacity-50 ${
                mode === 'generate'
                  ? 'bg-gradient-to-r from-indigo-600 to-indigo-500 hover:from-indigo-500 hover:to-indigo-400 text-white shadow-lg shadow-indigo-500/25'
                  : 'bg-gradient-to-r from-violet-600 to-violet-500 hover:from-violet-500 hover:to-violet-400 text-white shadow-lg shadow-violet-500/25'
              }`}
            >
              {isGenerating ? (
                <>
                  <Loader2 size={16} className="animate-spin" />
                  生成中...
                </>
              ) : (
                <>
                  {mode === 'generate' ? <Wand2 size={16} /> : <ImageIcon size={16} />}
                  {mode === 'generate' ? '生成图片' : '开始改图'}
                </>
              )}
            </button>
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
