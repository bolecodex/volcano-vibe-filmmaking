import React from 'react';
import { Settings } from 'lucide-react';

export default function StatusBar() {
  return (
    <div className="h-8 bg-bg-primary border-t border-border flex items-center justify-between px-4 text-xs text-text-muted">
      {/* 左侧: 设置 */}
      <button className="flex items-center gap-1.5 hover:text-text-secondary transition-colors">
        <Settings size={14} />
        <span>设置</span>
      </button>

      {/* 中间: 版本和任务 */}
      <div className="flex items-center gap-4">
        <span>NOVEL-ANIME STUDIO V1.0.0</span>
        <span className="flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-status-offline" />
          <span>0个任务运行中</span>
        </span>
      </div>

      {/* 右侧: 状态指示 */}
      <div className="flex items-center gap-4">
        <span className="flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-status-online" />
          <span>工具已就绪</span>
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-status-online" />
          <span>系统在线</span>
        </span>
      </div>
    </div>
  );
}

