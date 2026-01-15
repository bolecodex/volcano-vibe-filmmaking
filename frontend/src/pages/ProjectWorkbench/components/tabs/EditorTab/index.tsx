/**
 * EditorTab - 视频剪辑 Tab 组件
 * 
 * 使用 JianyingDraftContext 管理状态，与后端同步。
 * 这是一个包装组件，提供 Context Provider。
 */
import React from 'react';
import type { EditorTabProps } from './types';
import { JianyingDraftProvider } from './context/JianyingDraftContext';
import EditorTabContent from './EditorTabContent';

// 导出工具函数
export { formatTimecode, formatDuration } from './EditorTabContent';

// ========== 主组件（带 Provider 包装） ==========
export default function EditorTab(props: EditorTabProps) {
  return (
    <JianyingDraftProvider>
      <EditorTabContent {...props} />
    </JianyingDraftProvider>
  );
}
