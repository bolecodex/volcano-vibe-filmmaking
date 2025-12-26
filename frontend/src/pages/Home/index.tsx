import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FolderOpen, Search } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/services/api';
import StatusBar from '@/components/StatusBar';
import type { ProjectInfo } from '@/types/project';

export default function HomePage() {
  console.log('HomePage component rendering');
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');

  // 获取最近项目列表
  const { data: recentProjectsData, isLoading, error } = useQuery({
    queryKey: ['recentProjects'],
    queryFn: () => api.getRecentProjects(10),
    retry: false,
    refetchOnWindowFocus: false,
  });

  const projects = recentProjectsData?.projects || [];
  const filteredProjects = projects.filter((p) =>
    p.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  // 打开项目文件夹
  const handleOpenProject = async () => {
    try {
      const folderPath = await window.electron.file.openFolder();
      if (folderPath) {
        // 调用后端 API 打开项目
        const result = await api.openProject(folderPath);
        if (result.success) {
          // 导航到工作区页面
          navigate(`/workspace?path=${encodeURIComponent(folderPath)}`);
        } else {
          alert(`打开项目失败: ${result.message}`);
        }
      }
    } catch (error) {
      console.error('打开项目失败:', error);
      alert('打开项目失败，请检查后端服务是否运行');
    }
  };

  // 打开最近项目
  const handleOpenRecentProject = async (projectPath: string) => {
    try {
      const result = await api.openProject(projectPath);
      if (result.success) {
        navigate(`/workspace?path=${encodeURIComponent(projectPath)}`);
      } else {
        alert(`打开项目失败: ${result.message}`);
      }
    } catch (error) {
      console.error('打开项目失败:', error);
      alert('打开项目失败，请检查后端服务是否运行');
    }
  };

  return (
    <div className="h-full flex flex-col bg-bg-primary">
      {/* 头部拖拽区域 */}
      <div className="h-10 window-drag-region flex-shrink-0" />
      
      {/* 头部 Logo */}
      <div className="pt-4 pb-8 px-12">
        <div className="flex items-center gap-4">
          <div className="w-14 h-14 rounded-xl bg-gradient-to-br from-orange-400 to-orange-600 flex items-center justify-center">
            <span className="text-2xl">📖✨</span>
          </div>
          <div>
            <h1 className="text-2xl font-bold text-text-primary">小说影视化智能助手</h1>
            <p className="text-text-secondary">将文字转化为画面，让创意照进现实</p>
          </div>
        </div>
      </div>

      {/* 主内容区 */}
      <div className="flex-1 px-12 pb-8 flex gap-12 overflow-hidden">
        {/* 左侧: 开始区域 */}
        <div className="w-80 flex-shrink-0">
          <h2 className="text-sm font-medium text-text-secondary mb-4">开始</h2>
          
          <div className="space-y-2">
            <ActionButton
              icon={<FolderOpen size={20} />}
              title="打开项目"
              description="打开已有的项目文件夹"
              onClick={handleOpenProject}
            />
          </div>

          {/* 快捷键 */}
          <div className="mt-8 pt-6 border-t border-border">
            <h3 className="text-sm text-text-secondary mb-3">快捷键</h3>
            <div className="space-y-2 text-sm">
              <ShortcutItem label="打开项目" keys={['⌘', 'O']} />
              <ShortcutItem label="最近项目" keys={['⌘', 'R']} />
            </div>
          </div>
        </div>

        {/* 右侧: 最近项目 */}
        <div className="flex-1 flex flex-col min-w-0">
          <h2 className="text-sm font-medium text-text-secondary mb-4">最近项目</h2>
          
          {/* 搜索框 */}
          <div className="relative mb-4">
            <Search
              className="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted"
              size={16}
            />
            <input
              type="text"
              placeholder="搜索项目..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2.5 bg-bg-input border border-border rounded-lg text-text-primary placeholder:text-text-placeholder focus:outline-none focus:border-border-focus transition-colors"
            />
          </div>

          {/* 项目列表 */}
          <div className="flex-1 overflow-y-auto space-y-2">
            {error ? (
              <div className="text-center py-12 text-text-muted">
                <div>无法连接到后端服务</div>
                <div className="text-xs mt-2 text-text-placeholder">请确保后端服务正在运行 (http://127.0.0.1:8765)</div>
              </div>
            ) : isLoading ? (
              <div className="text-center py-12 text-text-muted">加载中...</div>
            ) : filteredProjects.length > 0 ? (
              filteredProjects.map((project) => (
                <ProjectCard
                  key={project.path}
                  project={project}
                  onClick={() => handleOpenRecentProject(project.path)}
                />
              ))
            ) : (
              <div className="text-center py-12 text-text-muted">
                {searchQuery ? '没有找到匹配的项目' : '暂无最近项目'}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 底部提示 */}
      <div className="px-12 py-4 text-center text-text-muted text-sm">
        💡 提示：拖拽文件夹到此窗口可直接打开项目
      </div>

      {/* 状态栏 */}
      <StatusBar />
    </div>
  );
}

// 操作按钮组件
function ActionButton({
  icon,
  title,
  description,
  onClick,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className="w-full flex items-center gap-4 p-4 rounded-lg hover:bg-bg-elevated transition-colors text-left group"
    >
      <div className="w-10 h-10 rounded-lg bg-bg-tertiary flex items-center justify-center text-text-secondary group-hover:text-text-primary transition-colors">
        {icon}
      </div>
      <div>
        <div className="font-medium text-text-primary">{title}</div>
        <div className="text-sm text-text-muted">{description}</div>
      </div>
    </button>
  );
}

// 快捷键显示组件
function ShortcutItem({ label, keys }: { label: string; keys: string[] }) {
  return (
    <div className="flex justify-between items-center text-text-muted">
      <span>{label}</span>
      <div className="flex gap-1">
        {keys.map((key, i) => (
          <kbd
            key={i}
            className="px-2 py-0.5 bg-bg-tertiary rounded text-xs border border-border"
          >
            {key}
          </kbd>
        ))}
      </div>
    </div>
  );
}

// 项目卡片组件
function ProjectCard({
  project,
  onClick,
}: {
  project: ProjectInfo;
  onClick: () => void;
}) {
  const formatDate = (dateStr?: string) => {
    if (!dateStr) return '未知';
    try {
      const date = new Date(dateStr);
      return date.toLocaleDateString('zh-CN', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
      });
    } catch {
      return '未知';
    }
  };

  return (
    <button
      onClick={onClick}
      className="w-full flex items-center gap-4 p-4 rounded-lg bg-bg-secondary hover:bg-bg-elevated border border-border transition-colors text-left"
    >
      <div className="w-10 h-10 rounded-lg bg-bg-tertiary flex items-center justify-center">
        📖
      </div>
      <div className="flex-1 min-w-0">
        <div className="font-medium text-text-primary truncate">{project.name}</div>
        <div className="text-sm text-text-muted flex items-center gap-1">
          <span>📅</span>
          <span>{formatDate(project.updated_at || project.created_at)}</span>
        </div>
      </div>
    </button>
  );
}

