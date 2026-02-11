/**
 * PublicLibraryAddModal - 公共资源库添加弹窗
 * 
 * 支持两种模式：
 * - 手动填写：表单式填写各字段
 * - AI 辅助：用自然语言描述，AI 自动生成字段
 * 
 * 适用于角色库、道具库、场景库
 */
import React, { useState, useCallback, useEffect } from 'react';
import ReactDOM from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  PenLine,
  Bot,
  Loader2,
  Sparkles,
  Check,
  ArrowRight,
  RotateCcw,
} from 'lucide-react';
import { api } from '@/services/api';

// ============ 类型 ============

type ResourceType = 'character' | 'prop' | 'scene';
type TabMode = 'manual' | 'ai';

interface PublicLibraryAddModalProps {
  isOpen: boolean;
  onClose: () => void;
  resourceType: ResourceType;
  onSuccess: () => void;
}

// ============ 字段配置 ============

interface FieldConfig {
  key: string;
  label: string;
  placeholder: string;
  type: 'text' | 'textarea' | 'select';
  required?: boolean;
  options?: { value: string; label: string }[];
}

const CHARACTER_FIELDS: FieldConfig[] = [
  { key: 'name', label: '角色名称', placeholder: '输入角色名称', type: 'text', required: true },
  { key: 'gender', label: '性别', placeholder: '', type: 'select', options: [
    { value: '', label: '未指定' }, { value: '男', label: '男' }, { value: '女', label: '女' },
  ]},
  { key: 'age', label: '年龄', placeholder: '如：25岁、少年、中年', type: 'text' },
  { key: 'personality', label: '性格特点', placeholder: '描述角色的性格...', type: 'textarea' },
  { key: 'appearance', label: '外貌描述', placeholder: '描述角色的外貌特征...', type: 'textarea' },
  { key: 'background', label: '背景故事', placeholder: '角色的背景故事...', type: 'textarea' },
  { key: 'abilities', label: '能力/技能', placeholder: '角色的特殊能力...', type: 'textarea' },
  { key: 'prompt', label: '绘画提示词', placeholder: '英文提示词，用于AI生图...', type: 'textarea' },
  { key: 'category', label: '分类', placeholder: '', type: 'select', options: [
    { value: '原创', label: '原创' }, { value: '古风', label: '古风' }, { value: '现代', label: '现代' },
    { value: '奇幻', label: '奇幻' }, { value: '科幻', label: '科幻' },
  ]},
];

const PROP_FIELDS: FieldConfig[] = [
  { key: 'name', label: '道具名称', placeholder: '输入道具名称', type: 'text', required: true },
  { key: 'category', label: '分类', placeholder: '', type: 'select', options: [
    { value: 'weapon', label: '武器' }, { value: 'tool', label: '工具' },
    { value: 'artifact', label: '神器' }, { value: 'vehicle', label: '载具' }, { value: 'other', label: '其他' },
  ]},
  { key: 'description', label: '描述', placeholder: '描述这个道具...', type: 'textarea' },
  { key: 'significance', label: '重要性', placeholder: '这个道具的重要性和意义...', type: 'textarea' },
  { key: 'prompt', label: '绘画提示词', placeholder: '英文提示词，用于AI生图...', type: 'textarea' },
];

const SCENE_FIELDS: FieldConfig[] = [
  { key: 'name', label: '场景名称', placeholder: '输入场景名称', type: 'text', required: true },
  { key: 'category', label: '分类', placeholder: '', type: 'select', options: [
    { value: 'indoor', label: '室内' }, { value: 'outdoor', label: '室外' },
    { value: 'urban', label: '城市' }, { value: 'nature', label: '自然' }, { value: 'fantasy', label: '幻想' },
  ]},
  { key: 'location', label: '地点', placeholder: '描述场景的地点...', type: 'textarea' },
  { key: 'time_of_day', label: '时段', placeholder: '', type: 'select', options: [
    { value: '', label: '未指定' }, { value: 'day', label: '白天' }, { value: 'night', label: '夜晚' },
    { value: 'dawn', label: '黎明' }, { value: 'dusk', label: '黄昏' },
  ]},
  { key: 'weather', label: '天气', placeholder: '', type: 'select', options: [
    { value: '', label: '未指定' }, { value: 'sunny', label: '晴天' }, { value: 'rainy', label: '雨天' },
    { value: 'snowy', label: '雪天' }, { value: 'cloudy', label: '阴天' },
  ]},
  { key: 'atmosphere', label: '氛围', placeholder: '描述场景的氛围...', type: 'textarea' },
  { key: 'description', label: '详细描述', placeholder: '场景的详细描述...', type: 'textarea' },
  { key: 'prompt', label: '绘画提示词', placeholder: '英文提示词，用于AI生图...', type: 'textarea' },
];

const FIELDS_MAP: Record<ResourceType, FieldConfig[]> = {
  character: CHARACTER_FIELDS,
  prop: PROP_FIELDS,
  scene: SCENE_FIELDS,
};

const TITLE_MAP: Record<ResourceType, string> = {
  character: '添加角色',
  prop: '添加道具',
  scene: '添加场景',
};

const AI_PLACEHOLDER_MAP: Record<ResourceType, string> = {
  character: '描述你想创建的角色，例如：\n"一个身穿白色长裙的古风仙子，性格温柔但内心坚强，擅长琴棋书画，背景是某个仙门的弟子"',
  prop: '描述你想创建的道具，例如：\n"一把发着幽蓝色光芒的古剑，名叫寒霜，传说能冻结一切触碰之物"',
  scene: '描述你想创建的场景，例如：\n"一座隐藏在云雾中的山顶古庙，周围有千年古松环绕，夕阳的余晖洒在青石台阶上"',
};

const THEME_MAP: Record<ResourceType, { accent: string; border: string; bg: string; gradient: string }> = {
  character: { accent: 'text-indigo-400', border: 'border-indigo-500/30', bg: 'bg-indigo-500/20', gradient: 'from-indigo-500 to-purple-600' },
  prop: { accent: 'text-amber-400', border: 'border-amber-500/30', bg: 'bg-amber-500/20', gradient: 'from-amber-500 to-orange-600' },
  scene: { accent: 'text-blue-400', border: 'border-blue-500/30', bg: 'bg-blue-500/20', gradient: 'from-blue-500 to-cyan-600' },
};

// ============ 组件 ============

export default function PublicLibraryAddModal({
  isOpen,
  onClose,
  resourceType,
  onSuccess,
}: PublicLibraryAddModalProps) {
  const [tab, setTab] = useState<TabMode>('manual');
  const [formData, setFormData] = useState<Record<string, string>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  // AI 模式状态
  const [aiInput, setAiInput] = useState('');
  const [isAiGenerating, setIsAiGenerating] = useState(false);
  const [aiGenerated, setAiGenerated] = useState(false);

  const fields = FIELDS_MAP[resourceType];
  const theme = THEME_MAP[resourceType];

  // 重置
  useEffect(() => {
    if (isOpen) {
      setFormData({});
      setError(null);
      setSuccess(false);
      setAiInput('');
      setAiGenerated(false);
      setTab('manual');
    }
  }, [isOpen]);

  const updateField = useCallback((key: string, value: string) => {
    setFormData(prev => ({ ...prev, [key]: value }));
  }, []);

  // AI 生成
  const handleAiGenerate = async () => {
    if (!aiInput.trim()) return;
    setIsAiGenerating(true);
    setError(null);

    try {
      const result = await api.aiAssistGenerate({
        resource_type: resourceType,
        user_input: aiInput.trim(),
      });

      if (result.success && result.data) {
        const newFormData: Record<string, string> = {};
        for (const field of fields) {
          const val = result.data[field.key];
          if (val !== undefined && val !== null) {
            if (Array.isArray(val)) {
              newFormData[field.key] = val.join(', ');
            } else {
              newFormData[field.key] = String(val);
            }
          }
        }
        // tags 作为字符串保存
        if (result.data.tags && Array.isArray(result.data.tags)) {
          newFormData['_tags'] = result.data.tags.join(',');
        }
        setFormData(newFormData);
        setAiGenerated(true);
        setTab('manual'); // 切换到手动模式让用户预览/编辑
      } else {
        setError(result.message || 'AI 生成失败，请重试');
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'AI 服务不可用');
    } finally {
      setIsAiGenerating(false);
    }
  };

  // 提交
  const handleSubmit = async () => {
    const nameField = fields.find(f => f.required);
    if (nameField && !formData[nameField.key]?.trim()) {
      setError(`请填写${nameField.label}`);
      return;
    }

    setIsSubmitting(true);
    setError(null);

    try {
      const params: Record<string, any> = {};
      for (const field of fields) {
        if (formData[field.key]?.trim()) {
          params[field.key] = formData[field.key].trim();
        }
      }
      // 处理 tags
      if (formData['_tags']) {
        params.tags = formData['_tags'].split(',').map((t: string) => t.trim()).filter(Boolean);
      }

      if (resourceType === 'character') {
        await api.createPublicCharacter(params as any);
      } else if (resourceType === 'prop') {
        await api.createPublicProp(params as any);
      } else {
        await api.createPublicScene(params as any);
      }

      setSuccess(true);
      setTimeout(() => {
        onSuccess();
        onClose();
      }, 800);
    } catch (err: any) {
      setError(err?.response?.data?.detail || '创建失败');
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!isOpen) return null;

  const modal = (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          className="fixed inset-0 z-[9999] flex items-center justify-center"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
        >
          {/* 遮罩 */}
          <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />

          {/* 弹窗 */}
          <motion.div
            className="relative w-[560px] max-h-[85vh] bg-[#13131a] rounded-2xl border border-white/[0.08] shadow-2xl flex flex-col overflow-hidden"
            initial={{ scale: 0.95, opacity: 0, y: 20 }}
            animate={{ scale: 1, opacity: 1, y: 0 }}
            exit={{ scale: 0.95, opacity: 0, y: 20 }}
          >
            {/* 标题栏 */}
            <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.06] flex-shrink-0">
              <div className="flex items-center gap-2.5">
                <div className={`w-8 h-8 rounded-lg bg-gradient-to-br ${theme.gradient} flex items-center justify-center`}>
                  <Sparkles size={15} className="text-white" />
                </div>
                <span className="text-sm font-medium text-white/90">{TITLE_MAP[resourceType]}</span>
                {aiGenerated && (
                  <span className="text-[10px] px-2 py-0.5 rounded-full bg-green-500/20 text-green-400 border border-green-500/30">
                    AI 已生成
                  </span>
                )}
              </div>
              <button onClick={onClose} className="p-1 rounded-lg hover:bg-white/[0.06] text-white/40 hover:text-white/70 transition-colors">
                <X size={16} />
              </button>
            </div>

            {/* Tab 切换 */}
            <div className="flex items-center gap-1 px-5 pt-3 flex-shrink-0">
              <button
                onClick={() => setTab('manual')}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                  tab === 'manual'
                    ? `${theme.bg} ${theme.accent} border ${theme.border}`
                    : 'text-white/40 hover:text-white/60 hover:bg-white/[0.04]'
                }`}
              >
                <PenLine size={13} />
                手动填写
              </button>
              <button
                onClick={() => setTab('ai')}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                  tab === 'ai'
                    ? `${theme.bg} ${theme.accent} border ${theme.border}`
                    : 'text-white/40 hover:text-white/60 hover:bg-white/[0.04]'
                }`}
              >
                <Bot size={13} />
                AI 辅助
              </button>
            </div>

            {/* 内容区 */}
            <div className="flex-1 overflow-y-auto px-5 py-3">
              {/* 错误提示 */}
              {error && (
                <div className="mb-3 p-2.5 rounded-lg bg-red-500/10 border border-red-500/20 text-xs text-red-400">
                  {error}
                </div>
              )}

              {/* 成功提示 */}
              {success && (
                <div className="mb-3 p-2.5 rounded-lg bg-green-500/10 border border-green-500/20 text-xs text-green-400 flex items-center gap-2">
                  <Check size={14} />
                  创建成功！
                </div>
              )}

              {/* 手动模式 */}
              {tab === 'manual' && (
                <div className="space-y-3">
                  {fields.map(field => (
                    <div key={field.key}>
                      <label className="block text-[11px] text-white/40 mb-1">
                        {field.label}
                        {field.required && <span className="text-red-400 ml-0.5">*</span>}
                      </label>
                      {field.type === 'select' ? (
                        <select
                          value={formData[field.key] || (field.options?.[0]?.value ?? '')}
                          onChange={(e) => updateField(field.key, e.target.value)}
                          className="w-full px-3 py-2 bg-white/[0.04] rounded-lg text-sm text-white/80
                                   border border-white/[0.06] focus:border-white/20 focus:outline-none
                                   transition-colors appearance-none"
                        >
                          {field.options?.map(opt => (
                            <option key={opt.value} value={opt.value} className="bg-[#1a1a24]">
                              {opt.label}
                            </option>
                          ))}
                        </select>
                      ) : field.type === 'textarea' ? (
                        <textarea
                          value={formData[field.key] || ''}
                          onChange={(e) => updateField(field.key, e.target.value)}
                          placeholder={field.placeholder}
                          rows={2}
                          className="w-full px-3 py-2 bg-white/[0.04] rounded-lg text-sm text-white/80
                                   border border-white/[0.06] focus:border-white/20 focus:outline-none
                                   placeholder:text-white/20 resize-none transition-colors"
                        />
                      ) : (
                        <input
                          type="text"
                          value={formData[field.key] || ''}
                          onChange={(e) => updateField(field.key, e.target.value)}
                          placeholder={field.placeholder}
                          className="w-full px-3 py-2 bg-white/[0.04] rounded-lg text-sm text-white/80
                                   border border-white/[0.06] focus:border-white/20 focus:outline-none
                                   placeholder:text-white/20 transition-colors"
                        />
                      )}
                    </div>
                  ))}

                  {/* 标签 */}
                  <div>
                    <label className="block text-[11px] text-white/40 mb-1">标签</label>
                    <input
                      type="text"
                      value={formData['_tags'] || ''}
                      onChange={(e) => updateField('_tags', e.target.value)}
                      placeholder="用逗号分隔，如：武侠,江湖,侠客"
                      className="w-full px-3 py-2 bg-white/[0.04] rounded-lg text-sm text-white/80
                               border border-white/[0.06] focus:border-white/20 focus:outline-none
                               placeholder:text-white/20 transition-colors"
                    />
                  </div>
                </div>
              )}

              {/* AI 模式 */}
              {tab === 'ai' && (
                <div className="space-y-3">
                  <p className="text-xs text-white/40">用自然语言描述你想创建的内容，AI 将自动生成所有字段。</p>
                  <textarea
                    value={aiInput}
                    onChange={(e) => setAiInput(e.target.value)}
                    placeholder={AI_PLACEHOLDER_MAP[resourceType]}
                    rows={6}
                    className="w-full px-3 py-2.5 bg-white/[0.04] rounded-lg text-sm text-white/80
                             border border-white/[0.06] focus:border-white/20 focus:outline-none
                             placeholder:text-white/20 resize-none transition-colors leading-relaxed"
                  />
                  <button
                    onClick={handleAiGenerate}
                    disabled={!aiInput.trim() || isAiGenerating}
                    className={`w-full py-2.5 rounded-xl text-sm font-medium flex items-center justify-center gap-2
                             transition-colors disabled:opacity-50 disabled:cursor-not-allowed
                             bg-gradient-to-r ${theme.gradient} text-white hover:opacity-90`}
                  >
                    {isAiGenerating ? (
                      <>
                        <Loader2 size={15} className="animate-spin" />
                        AI 生成中...
                      </>
                    ) : (
                      <>
                        <Sparkles size={15} />
                        生成字段
                        <ArrowRight size={14} />
                      </>
                    )}
                  </button>
                  {aiGenerated && (
                    <p className="text-xs text-green-400/70 text-center">
                      已生成！已切换到"手动填写"页，你可以预览和编辑字段。
                    </p>
                  )}
                </div>
              )}
            </div>

            {/* 底部操作栏 */}
            {tab === 'manual' && (
              <div className="flex items-center justify-between px-5 py-3 border-t border-white/[0.06] flex-shrink-0">
                {aiGenerated && (
                  <button
                    onClick={() => { setAiGenerated(false); setTab('ai'); }}
                    className="flex items-center gap-1.5 text-xs text-white/40 hover:text-white/60 transition-colors"
                  >
                    <RotateCcw size={12} />
                    重新生成
                  </button>
                )}
                <div className="flex-1" />
                <div className="flex items-center gap-2">
                  <button
                    onClick={onClose}
                    className="px-4 py-2 rounded-lg text-xs text-white/50 hover:bg-white/[0.04] transition-colors"
                  >
                    取消
                  </button>
                  <button
                    onClick={handleSubmit}
                    disabled={isSubmitting || success}
                    className={`px-5 py-2 rounded-lg text-xs font-medium text-white transition-colors
                             disabled:opacity-50 disabled:cursor-not-allowed
                             bg-gradient-to-r ${theme.gradient} hover:opacity-90
                             flex items-center gap-1.5`}
                  >
                    {isSubmitting ? (
                      <>
                        <Loader2 size={13} className="animate-spin" />
                        创建中...
                      </>
                    ) : success ? (
                      <>
                        <Check size={13} />
                        已创建
                      </>
                    ) : (
                      '确认创建'
                    )}
                  </button>
                </div>
              </div>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );

  return ReactDOM.createPortal(modal, document.body);
}
