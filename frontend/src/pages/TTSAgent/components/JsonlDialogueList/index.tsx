/**
 * JSONL 动态对话列表组件
 * 
 * 基于 json-render 理念，通过 JSON 数据驱动渲染
 * 支持流式添加、编辑、删除对话条目
 */

import React, { useState, useCallback, useMemo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  User,
  Edit3,
  Trash2,
  Plus,
  Check,
  X,
  GripVertical,
  MessageSquare,
} from 'lucide-react';
import type { DialogueItem } from '../../types/tts';
import type { RenderItem, DialogueItemProps } from '../../types/jsonl';

// ============================================================================
// 类型定义
// ============================================================================

interface JsonlDialogueListProps {
  /** 静态对话列表（已完成的） */
  dialogues?: DialogueItem[];
  /** 流式渲染项（正在接收的） */
  streamItems?: RenderItem[];
  /** 是否正在流式加载 */
  isStreaming?: boolean;
  /** 更新回调 */
  onUpdate?: (dialogues: DialogueItem[]) => Promise<void>;
  /** 是否只读模式 */
  readonly?: boolean;
}

// ============================================================================
// 单个对话条目组件（适配截图样式）
// ============================================================================

interface DialogueCardProps {
  dialogue: DialogueItem;
  index: number;
  isEditing: boolean;
  editForm: Partial<DialogueItem>;
  onEdit: () => void;
  onSave: () => void;
  onCancel: () => void;
  onDelete: () => void;
  onFormChange: (form: Partial<DialogueItem>) => void;
  readonly?: boolean;
  isStreaming?: boolean;
}

const DialogueCard: React.FC<DialogueCardProps> = ({
  dialogue,
  index,
  isEditing,
  editForm,
  onEdit,
  onSave,
  onCancel,
  onDelete,
  onFormChange,
  readonly,
  isStreaming,
}) => {
  if (isEditing) {
    // 编辑模式
    return (
      <motion.div
        layout
        className="bg-white/[0.03] rounded-xl border border-pink-500/30 p-4 space-y-4"
      >
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-xs text-gray-500 mb-1">角色名称</label>
            <input
              type="text"
              value={editForm.character || ''}
              onChange={(e) => onFormChange({ ...editForm, character: e.target.value })}
              className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg
                       text-sm text-gray-200 focus:outline-none focus:border-pink-500/30"
            />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">角色描述</label>
            <input
              type="text"
              value={editForm.character_desc || ''}
              onChange={(e) => onFormChange({ ...editForm, character_desc: e.target.value })}
              placeholder="如：男性35岁，星际探险队队长"
              className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg
                       text-sm text-gray-200 placeholder:text-gray-600
                       focus:outline-none focus:border-pink-500/30"
            />
          </div>
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">语音指令</label>
          <input
            type="text"
            value={editForm.instruction || ''}
            onChange={(e) => onFormChange({ ...editForm, instruction: e.target.value })}
            placeholder="如：[#用沉稳威严的语气说]"
            className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg
                     text-sm text-emerald-400 placeholder:text-gray-600
                     focus:outline-none focus:border-pink-500/30"
          />
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">台词内容</label>
          <textarea
            value={editForm.text || ''}
            onChange={(e) => onFormChange({ ...editForm, text: e.target.value })}
            rows={3}
            className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg
                     text-sm text-gray-200 resize-none
                     focus:outline-none focus:border-pink-500/30"
          />
        </div>
        <div className="flex justify-end gap-2">
          <button
            onClick={onCancel}
            className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-gray-400
                     hover:text-white hover:bg-white/5 rounded-lg transition-colors"
          >
            <X size={14} />
            取消
          </button>
          <button
            onClick={onSave}
            className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-white
                     bg-pink-500 hover:bg-pink-400 rounded-lg transition-colors"
          >
            <Check size={14} />
            保存
          </button>
        </div>
      </motion.div>
    );
  }

  // 查看模式（匹配截图样式）
  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, x: -20 }}
      transition={{ delay: index * 0.03 }}
      className={`group bg-white/[0.02] rounded-xl border border-white/5 
                hover:border-white/10 transition-all overflow-hidden
                ${isStreaming ? 'border-pink-500/20 animate-pulse' : ''}`}
    >
      <div className="flex items-start p-4">
        {/* 拖动手柄 */}
        {!readonly && (
          <div className="flex-shrink-0 p-1 text-gray-700 cursor-move opacity-0 group-hover:opacity-100 transition-opacity">
            <GripVertical size={16} />
          </div>
        )}

        {/* 序号 */}
        <div className="flex-shrink-0 w-10 h-10 rounded-lg bg-white/5 
                      flex items-center justify-center text-sm text-gray-500 mr-4">
          #{dialogue.index}
        </div>

        {/* 内容 */}
        <div className="flex-1 min-w-0">
          {/* 角色名称和描述 */}
          <div className="flex items-center gap-2 mb-2 flex-wrap">
            <span className="text-base font-medium text-pink-400">
              {dialogue.character}
            </span>
            {dialogue.character_desc && (
              <span className="text-sm text-gray-500">
                （{dialogue.character_desc}）
              </span>
            )}
          </div>
          
          {/* 语音指令（绿色） */}
          {dialogue.instruction && (
            <div className="text-sm text-emerald-400 mb-2 font-mono">
              {dialogue.instruction}
            </div>
          )}
          
          {/* 台词内容 */}
          <p className="text-base text-gray-200 leading-relaxed">
            {dialogue.text}
          </p>
        </div>

        {/* 操作按钮 */}
        {!readonly && (
          <div className="flex-shrink-0 flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity ml-4">
            <button
              onClick={onEdit}
              className="p-2 text-gray-500 hover:text-white hover:bg-white/5 rounded-lg transition-colors"
              title="编辑"
            >
              <Edit3 size={14} />
            </button>
            <button
              onClick={onDelete}
              className="p-2 text-gray-500 hover:text-red-400 hover:bg-red-500/10 rounded-lg transition-colors"
              title="删除"
            >
              <Trash2 size={14} />
            </button>
          </div>
        )}
      </div>
    </motion.div>
  );
};

// ============================================================================
// 流式对话条目（正在接收的）
// ============================================================================

const StreamingDialogueCard: React.FC<{ item: RenderItem }> = ({ item }) => {
  const props = item.props as DialogueItemProps;
  
  return (
    <motion.div
      initial={{ opacity: 0, y: 10, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      className="bg-white/[0.02] rounded-xl border border-pink-500/30 
                overflow-hidden relative"
    >
      {/* 流式加载指示条 */}
      <div className="absolute top-0 left-0 right-0 h-0.5 bg-gradient-to-r from-pink-500 via-purple-500 to-pink-500 animate-pulse" />
      
      <div className="flex items-start p-4">
        {/* 序号 */}
        <div className="flex-shrink-0 w-10 h-10 rounded-lg bg-pink-500/10 
                      flex items-center justify-center text-sm text-pink-400 mr-4">
          #{props.index + 1}
        </div>

        {/* 内容 */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-2 flex-wrap">
            <span className="text-base font-medium text-pink-400">
              {props.character}
            </span>
            {props.characterDesc && (
              <span className="text-sm text-gray-500">
                （{props.characterDesc}）
              </span>
            )}
          </div>
          
          {props.instruction && (
            <div className="text-sm text-emerald-400 mb-2 font-mono">
              {props.instruction}
            </div>
          )}
          
          <p className="text-base text-gray-200 leading-relaxed">
            {props.text}
          </p>
        </div>
      </div>
    </motion.div>
  );
};

// ============================================================================
// 主组件
// ============================================================================

export const JsonlDialogueList: React.FC<JsonlDialogueListProps> = ({
  dialogues = [],
  streamItems = [],
  isStreaming = false,
  onUpdate,
  readonly = false,
}) => {
  const [editingIndex, setEditingIndex] = useState<number | null>(null);
  const [editForm, setEditForm] = useState<Partial<DialogueItem>>({});

  // 从流式 items 中提取 DialogueItem
  const streamDialogues = useMemo(() => {
    return streamItems
      .filter(item => item.component === 'DialogueItem')
      .map(item => item.props as DialogueItemProps);
  }, [streamItems]);

  // 合并静态和流式对话
  const allDialogues = useMemo(() => {
    if (isStreaming && streamDialogues.length > 0) {
      // 流式模式：显示流式对话
      return streamDialogues.map((props, idx) => ({
        index: props.index ?? idx + 1,
        character: props.character,
        character_desc: props.characterDesc,
        text: props.text,
        instruction: props.instruction,
        context: props.context,
      } as DialogueItem));
    }
    return dialogues;
  }, [dialogues, streamDialogues, isStreaming]);

  // 统计角色
  const characters = useMemo(() => {
    return [...new Set(allDialogues.map(d => d.character))];
  }, [allDialogues]);

  // 编辑操作
  const handleEdit = useCallback((index: number) => {
    const dialogue = allDialogues[index];
    setEditingIndex(index);
    setEditForm({
      character: dialogue.character,
      text: dialogue.text,
      instruction: dialogue.instruction,
      character_desc: dialogue.character_desc,
    });
  }, [allDialogues]);

  const handleSave = useCallback(async () => {
    if (editingIndex === null || !onUpdate) return;
    
    const updated = [...allDialogues];
    updated[editingIndex] = {
      ...updated[editingIndex],
      ...editForm,
    };
    await onUpdate(updated);
    setEditingIndex(null);
    setEditForm({});
  }, [editingIndex, editForm, allDialogues, onUpdate]);

  const handleCancel = useCallback(() => {
    setEditingIndex(null);
    setEditForm({});
  }, []);

  const handleDelete = useCallback(async (index: number) => {
    if (!onUpdate) return;
    const updated = allDialogues.filter((_, i) => i !== index);
    updated.forEach((item, i) => {
      item.index = i + 1;
    });
    await onUpdate(updated);
  }, [allDialogues, onUpdate]);

  const handleAdd = useCallback(async () => {
    if (!onUpdate) return;
    const newDialogue: DialogueItem = {
      index: allDialogues.length + 1,
      character: '新角色',
      text: '请输入台词...',
      instruction: '',
    };
    await onUpdate([...allDialogues, newDialogue]);
  }, [allDialogues, onUpdate]);

  return (
    <div className="space-y-4">
      {/* 统计信息栏 */}
      <div className="flex items-center gap-6 p-4 bg-white/[0.02] rounded-xl border border-white/5">
        <div className="flex items-center gap-2 text-sm">
          <MessageSquare size={16} className="text-pink-400" />
          <span className="text-gray-400">{allDialogues.length} 条对话</span>
        </div>
        <div className="flex items-center gap-2 text-sm">
          <User size={16} className="text-blue-400" />
          <span className="text-gray-400">{characters.length} 个角色</span>
        </div>
        
        {/* 流式加载指示器 */}
        {isStreaming && (
          <div className="flex items-center gap-2 text-sm text-pink-400">
            <div className="w-2 h-2 rounded-full bg-pink-500 animate-pulse" />
            <span>正在接收...</span>
          </div>
        )}
        
        {!readonly && !isStreaming && (
          <div className="ml-auto flex items-center gap-2">
            <button
              onClick={handleAdd}
              className="flex items-center gap-2 px-3 py-1.5 text-sm text-gray-400 
                       hover:text-white hover:bg-white/5 rounded-lg transition-colors"
            >
              <Plus size={16} />
              添加对话
            </button>
          </div>
        )}
      </div>

      {/* 对话列表 */}
      <div className="space-y-3">
        <AnimatePresence mode="popLayout">
          {allDialogues.map((dialogue, index) => (
            <DialogueCard
              key={`dialogue-${dialogue.index}-${index}`}
              dialogue={dialogue}
              index={index}
              isEditing={editingIndex === index}
              editForm={editForm}
              onEdit={() => handleEdit(index)}
              onSave={handleSave}
              onCancel={handleCancel}
              onDelete={() => handleDelete(index)}
              onFormChange={setEditForm}
              readonly={readonly || isStreaming}
              isStreaming={isStreaming && index === allDialogues.length - 1}
            />
          ))}
        </AnimatePresence>
      </div>

      {/* 空状态 */}
      {allDialogues.length === 0 && !isStreaming && (
        <div className="text-center py-12 text-gray-500">
          <MessageSquare size={48} className="mx-auto mb-4 opacity-30" />
          <p>暂无对话数据</p>
          {!readonly && (
            <button
              onClick={handleAdd}
              className="mt-4 px-4 py-2 text-sm text-pink-400 hover:text-pink-300 
                       bg-pink-500/10 hover:bg-pink-500/20 rounded-lg transition-colors"
            >
              添加第一条对话
            </button>
          )}
        </div>
      )}
    </div>
  );
};

export default JsonlDialogueList;
