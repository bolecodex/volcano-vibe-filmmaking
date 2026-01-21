/**
 * 阶段一：对话列表组件
 */

import { useState } from 'react';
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

interface DialogueListProps {
  dialogues: DialogueItem[];
  onUpdate: (dialogues: DialogueItem[]) => Promise<void>;
  readonly?: boolean;
  isStreaming?: boolean;
}

export default function DialogueList({
  dialogues,
  onUpdate,
  readonly = false,
  isStreaming = false,
}: DialogueListProps) {
  const [editingIndex, setEditingIndex] = useState<number | null>(null);
  const [editForm, setEditForm] = useState<Partial<DialogueItem>>({});

  // 开始编辑
  const handleEdit = (index: number) => {
    if (readonly) return;
    const dialogue = dialogues[index];
    setEditingIndex(index);
    setEditForm({
      character: dialogue.character,
      text: dialogue.text,
      instruction: dialogue.instruction,
      character_desc: dialogue.character_desc,
    });
  };

  // 保存编辑
  const handleSave = async () => {
    if (editingIndex === null) return;
    
    const updated = [...dialogues];
    updated[editingIndex] = {
      ...updated[editingIndex],
      ...editForm,
    };
    await onUpdate(updated);
    setEditingIndex(null);
    setEditForm({});
  };

  // 取消编辑
  const handleCancel = () => {
    setEditingIndex(null);
    setEditForm({});
  };

  // 删除对话
  const handleDelete = async (index: number) => {
    if (readonly) return;
    const updated = dialogues.filter((_, i) => i !== index);
    // 重新编号
    updated.forEach((item, i) => {
      item.index = i + 1;
    });
    await onUpdate(updated);
  };

  // 添加对话
  const handleAdd = async () => {
    if (readonly) return;
    const newDialogue: DialogueItem = {
      index: dialogues.length + 1,
      character: '新角色',
      text: '请输入台词...',
      instruction: '',
    };
    await onUpdate([...dialogues, newDialogue]);
  };

  // 统计角色
  const characters = [...new Set(dialogues.map(d => d.character))];

  return (
    <div className="space-y-6">
      {/* 统计信息 */}
      <div className="flex items-center gap-6 p-4 bg-white/[0.02] rounded-xl border border-white/5">
        <div className="flex items-center gap-2 text-sm">
          <MessageSquare size={16} className="text-pink-400" />
          <span className="text-gray-400">{dialogues.length} 条对话</span>
        </div>
        <div className="flex items-center gap-2 text-sm">
          <User size={16} className="text-blue-400" />
          <span className="text-gray-400">{characters.length} 个角色</span>
        </div>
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
        <AnimatePresence>
          {dialogues.map((dialogue, index) => (
            <motion.div
              key={`${dialogue.index}-${index}`}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, x: -20 }}
              transition={{ delay: index * 0.05 }}
              className="group bg-white/[0.02] rounded-xl border border-white/5 
                       hover:border-white/10 transition-all overflow-hidden"
            >
              {editingIndex === index ? (
                // 编辑模式
                <div className="p-4 space-y-4">
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs text-gray-500 mb-1">角色名称</label>
                      <input
                        type="text"
                        value={editForm.character || ''}
                        onChange={(e) => setEditForm({ ...editForm, character: e.target.value })}
                        className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg
                                 text-sm text-gray-200 focus:outline-none focus:border-pink-500/30"
                      />
                    </div>
                    <div>
                      <label className="block text-xs text-gray-500 mb-1">角色描述</label>
                      <input
                        type="text"
                        value={editForm.character_desc || ''}
                        onChange={(e) => setEditForm({ ...editForm, character_desc: e.target.value })}
                        placeholder="如：年轻女性、沉稳男性"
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
                      onChange={(e) => setEditForm({ ...editForm, instruction: e.target.value })}
                      placeholder="如：[#用悲伤的语气说]"
                      className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg
                               text-sm text-gray-200 placeholder:text-gray-600
                               focus:outline-none focus:border-pink-500/30"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-gray-500 mb-1">台词内容</label>
                    <textarea
                      value={editForm.text || ''}
                      onChange={(e) => setEditForm({ ...editForm, text: e.target.value })}
                      rows={3}
                      className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg
                               text-sm text-gray-200 resize-none
                               focus:outline-none focus:border-pink-500/30"
                    />
                  </div>
                  <div className="flex justify-end gap-2">
                    <button
                      onClick={handleCancel}
                      className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-gray-400
                               hover:text-white hover:bg-white/5 rounded-lg transition-colors"
                    >
                      <X size={14} />
                      取消
                    </button>
                    <button
                      onClick={handleSave}
                      className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-white
                               bg-pink-500 hover:bg-pink-400 rounded-lg transition-colors"
                    >
                      <Check size={14} />
                      保存
                    </button>
                  </div>
                </div>
              ) : (
                // 查看模式
                <div className="flex items-start p-4">
                  {/* 拖动手柄 */}
                  <div className="flex-shrink-0 p-1 text-gray-700 cursor-move opacity-0 group-hover:opacity-100 transition-opacity">
                    <GripVertical size={16} />
                  </div>

                  {/* 序号 */}
                  <div className="flex-shrink-0 w-8 h-8 rounded-lg bg-white/5 
                                flex items-center justify-center text-xs text-gray-500 mr-4">
                    #{dialogue.index}
                  </div>

                  {/* 内容 */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-2">
                      <span className="text-sm font-medium text-pink-400">
                        {dialogue.character}
                      </span>
                      {dialogue.character_desc && (
                        <span className="text-xs text-gray-600">
                          ({dialogue.character_desc})
                        </span>
                      )}
                    </div>
                    {dialogue.instruction && (
                      <div className="text-xs text-blue-400/80 mb-1">
                        {dialogue.instruction}
                      </div>
                    )}
                    <p className="text-sm text-gray-300 leading-relaxed">
                      {dialogue.text}
                    </p>
                  </div>

                  {/* 操作按钮 */}
                  {!readonly && !isStreaming && (
                    <div className="flex-shrink-0 flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity ml-4">
                      <button
                        onClick={() => handleEdit(index)}
                        className="p-2 text-gray-500 hover:text-white hover:bg-white/5 rounded-lg transition-colors"
                      >
                        <Edit3 size={14} />
                      </button>
                      <button
                        onClick={() => handleDelete(index)}
                        className="p-2 text-gray-500 hover:text-red-400 hover:bg-red-500/10 rounded-lg transition-colors"
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  )}
                </div>
              )}
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </div>
  );
}
