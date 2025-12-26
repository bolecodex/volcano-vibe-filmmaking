import React, { useEffect, useState, useRef } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/services/api';
import StatusBar from '@/components/StatusBar';
import ChapterManager from '@/components/ChapterManager';
import type { ProjectInfo } from '@/types/project';
import { 
  Upload, 
  FileText, 
  Loader2, 
  Folder, 
  Calendar, 
  Clock, 
  Hash, 
  CheckCircle, 
  ArrowRight, 
  BookOpen, 
  Layers,
  Settings,
  RefreshCw,
  List,
  Eye
} from 'lucide-react';

export default function WorkspacePage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const projectPath = searchParams.get('path');
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const [isChapterManagerOpen, setIsChapterManagerOpen] = useState(false);

  // 获取当前项目信息
  const { data: currentProject, isLoading } = useQuery({
    queryKey: ['currentProject'],
    queryFn: () => api.getCurrentProject(),
    enabled: !!projectPath,
    refetchInterval: 5000,
  });

  // 上传文件 mutation
  const uploadMutation = useMutation({
    mutationFn: async ({ file, encoding }: { file: File; encoding: string }) => {
      return api.uploadNovel(file, encoding);
    },
    onSuccess: async () => {
      // 上传成功后刷新项目信息
      await queryClient.invalidateQueries({ queryKey: ['currentProject'] });
    },
  });

  // 切割章节 mutation
  const splitMutation = useMutation({
    mutationFn: async () => {
      return api.splitChapters();
    },
    onSuccess: async () => {
      // 切割成功后刷新项目信息
      await queryClient.invalidateQueries({ queryKey: ['currentProject'] });
    },
  });

  // 重新切割章节 mutation
  const reSplitMutation = useMutation({
    mutationFn: async () => {
      return api.resplitChapters();
    },
    onSuccess: async () => {
      // 切割成功后刷新项目信息
      await queryClient.invalidateQueries({ queryKey: ['currentProject'] });
    },
  });

  useEffect(() => {
    // 如果没有项目路径，返回首页
    if (!projectPath) {
      navigate('/');
    }
  }, [projectPath, navigate]);

  if (isLoading) {
    return (
      <div className="h-full flex items-center justify-center bg-bg-primary">
        <div className="text-text-secondary">加载中...</div>
      </div>
    );
  }

  // 如果没有项目路径，返回首页
  if (!currentProject?.project_path) {
    return (
      <div className="h-full flex flex-col bg-bg-primary">
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <div className="text-text-secondary mb-4">项目未打开或不存在</div>
            <button
              onClick={() => navigate('/')}
              className="px-4 py-2 bg-primary text-white rounded-lg hover:bg-primary-hover transition-colors"
            >
              返回首页
            </button>
          </div>
        </div>
        <StatusBar />
      </div>
    );
  }

  // 如果项目路径存在但没有项目信息（可能是新目录或未初始化的项目）
  if (!currentProject?.project) {
    return (
      <div className="h-full flex flex-col bg-bg-primary">
      {/* 头部 - 可拖拽区域 */}
      <div className="h-16 border-b border-border flex items-center justify-between px-6 window-drag-region">
        {/* macOS 红绿灯按钮区域预留空间 */}
        <div className="w-20 flex-shrink-0" />
        <div className="flex items-center gap-4 flex-1">
          <h1 className="text-lg font-semibold text-text-primary">📖✨ 小说影视化智能助手</h1>
          <span className="text-text-secondary">|</span>
          <span className="text-text-secondary">📁 {currentProject.project_path.split('/').pop() || '未命名项目'}</span>
        </div>
        <div className="flex items-center gap-2 window-no-drag">
          <button
            onClick={() => navigate('/')}
            className="px-3 py-1.5 text-sm text-text-secondary hover:text-text-primary transition-colors"
          >
            切换项目 ▼
          </button>
        </div>
      </div>

        {/* 主内容区 - 初始化提示 */}
        <div className="flex-1 overflow-hidden">
          <div className="h-full p-6">
            <div className="bg-bg-secondary rounded-lg p-6 border border-border">
              <h2 className="text-xl font-semibold mb-4 text-text-primary">项目初始化</h2>
              <div className="space-y-4 text-text-secondary">
                <div>
                  <p className="mb-2">这是一个新的项目目录，请先上传小说文件来初始化项目。</p>
                  <p className="text-sm text-text-muted">项目路径：<span className="font-mono text-xs">{currentProject.project_path}</span></p>
                </div>
                
                {/* 文件上传区域 */}
                <div className="mt-6">
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".txt,.md"
                    className="hidden"
                    onChange={async (e) => {
                      const file = e.target.files?.[0];
                      if (!file) return;

                      try {
                        // 上传文件
                        await uploadMutation.mutateAsync({ file, encoding: 'utf-8' });
                        
                        // 上传成功后自动开始切割章节
                        await splitMutation.mutateAsync();
                      } catch (error: any) {
                        alert(`操作失败: ${error.response?.data?.detail || error.message || '未知错误'}`);
                      } finally {
                        // 清空文件选择
                        if (fileInputRef.current) {
                          fileInputRef.current.value = '';
                        }
                      }
                    }}
                  />
                  
                  <button
                    onClick={() => fileInputRef.current?.click()}
                    disabled={uploadMutation.isPending || splitMutation.isPending}
                    className="px-4 py-2 bg-primary text-white rounded-lg hover:bg-primary-hover transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
                  >
                    {uploadMutation.isPending || splitMutation.isPending ? (
                      <>
                        <Loader2 className="animate-spin" size={16} />
                        <span>
                          {uploadMutation.isPending ? '上传中...' : '切割章节中...'}
                        </span>
                      </>
                    ) : (
                      <>
                        <Upload size={16} />
                        <span>上传小说文件</span>
                      </>
                    )}
                  </button>
                  
                  {uploadMutation.isError && (
                    <div className="mt-2 text-sm text-red-500">
                      上传失败: {uploadMutation.error instanceof Error ? uploadMutation.error.message : '未知错误'}
                    </div>
                  )}
                  
                  {splitMutation.isError && (
                    <div className="mt-2 text-sm text-red-500">
                      切割失败: {splitMutation.error instanceof Error ? splitMutation.error.message : '未知错误'}
                    </div>
                  )}
                  
                  {splitMutation.isSuccess && (
                    <div className="mt-2 text-sm text-green-500">
                      {splitMutation.data.message}
                      {splitMutation.data.chapter_count && ` (共 ${splitMutation.data.chapter_count} 章)`}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>

        <StatusBar />
      </div>
    );
  }

  const project = currentProject.project;

  return (
    <div className="h-full flex flex-col bg-bg-primary">
      {/* 头部 - 可拖拽区域 */}
      <div className="h-16 border-b border-border flex items-center justify-between px-6 window-drag-region">
        {/* macOS 红绿灯按钮区域预留空间 */}
        <div className="w-20 flex-shrink-0" />
        <div className="flex items-center gap-4 flex-1">
          <h1 className="text-lg font-semibold text-text-primary">📖✨ 小说影视化智能助手</h1>
          <span className="text-text-secondary">|</span>
          <span className="text-text-secondary">📁 {project.name}</span>
        </div>
        <div className="flex items-center gap-2 window-no-drag">
          <button
            onClick={() => navigate('/')}
            className="px-3 py-1.5 text-sm text-text-secondary hover:text-text-primary transition-colors"
          >
            切换项目 ▼
          </button>
          <button className="p-2 text-text-secondary hover:text-text-primary transition-colors">
            <Settings size={20} />
          </button>
        </div>
      </div>

      {/* 主内容区 */}
      <div className="flex-1 overflow-hidden">
        <div className="h-full p-6 overflow-y-auto max-w-5xl mx-auto">
          {/* 项目信息卡片 */}
          <div className="bg-bg-secondary rounded-xl p-6 border border-border mb-6 shadow-sm">
            <div className="flex items-center gap-2 mb-6">
              <BookOpen className="text-primary" size={24} />
              <h2 className="text-xl font-semibold text-text-primary">项目信息</h2>
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-x-8 gap-y-6">
              <InfoItem 
                icon={<Folder size={18} />}
                label="项目名称"
                value={project.name}
              />
              <InfoItem 
                icon={<Layers size={18} />}
                label="当前阶段"
                value={
                  <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-primary-light text-primary border border-primary/20">
                    {project.current_phase}
                  </span>
                }
              />
              <InfoItem 
                icon={<FileText size={18} />}
                label="源小说文件"
                value={project.source_novel ? project.source_novel.replace('source/', '') : '-'}
              />
               <InfoItem 
                icon={<Hash size={18} />}
                label="章节数量"
                value={project.artifact_count > 0 ? `${project.artifact_count} 章` : '-'}
              />
              <div className="col-span-1 md:col-span-2">
                <InfoItem 
                  icon={<Folder size={18} />}
                  label="项目路径"
                  value={<span className="font-mono text-sm break-all">{project.path}</span>}
                />
              </div>
              <InfoItem 
                icon={<Calendar size={18} />}
                label="创建时间"
                value={project.created_at ? new Date(project.created_at).toLocaleString('zh-CN') : '-'}
              />
              <InfoItem 
                icon={<Clock size={18} />}
                label="更新时间"
                value={project.updated_at ? new Date(project.updated_at).toLocaleString('zh-CN') : '-'}
              />
            </div>
          </div>

          {/* 操作区域 */}
          {project.current_phase === 'phase1_analysis' && project.source_novel && (
            <div className="bg-bg-secondary rounded-xl p-6 border border-border shadow-sm">
              <div className="flex items-center gap-2 mb-6">
                <ArrowRight className="text-primary" size={24} />
                <h2 className="text-xl font-semibold text-text-primary">下一步操作</h2>
              </div>
              
              <div className="space-y-3">
                {project.artifact_count === 0 ? (
                  <div className="bg-bg-tertiary rounded-lg p-6 border border-border/50">
                    <p className="text-text-secondary mb-4">小说文件已上传，请开始切割章节以进行后续分析。</p>
                    <button
                      onClick={async () => {
                        try {
                          await splitMutation.mutateAsync();
                        } catch (error: any) {
                          alert(`切割失败: ${error.response?.data?.detail || error.message || '未知错误'}`);
                        }
                      }}
                      disabled={splitMutation.isPending}
                      className="px-6 py-2.5 bg-primary text-white rounded-lg hover:bg-primary-hover transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2 font-medium shadow-lg shadow-primary/20"
                    >
                      {splitMutation.isPending ? (
                        <>
                          <Loader2 className="animate-spin" size={18} />
                          <span>正在智能切割章节...</span>
                        </>
                      ) : (
                        <>
                          <FileText size={18} />
                          <span>开始智能切割章节</span>
                        </>
                      )}
                    </button>
                    {splitMutation.isError && (
                      <div className="mt-3 text-sm text-red-500 bg-red-500/10 p-2 rounded border border-red-500/20">
                        切割失败: {splitMutation.error instanceof Error ? splitMutation.error.message : '未知错误'}
                      </div>
                    )}
                    {splitMutation.isSuccess && (
                      <div className="mt-3 text-sm text-green-500 bg-green-500/10 p-2 rounded border border-green-500/20 flex items-center gap-2">
                         <CheckCircle size={16} />
                        <span>{splitMutation.data.message}</span>
                        {splitMutation.data.chapter_count && <span className="font-semibold">(共 {splitMutation.data.chapter_count} 章)</span>}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="bg-green-500/5 rounded-lg p-6 border border-green-500/20">
                    <div className="flex items-start gap-4">
                      <div className="p-3 bg-green-500/10 rounded-full text-green-500">
                        <CheckCircle size={32} />
                      </div>
                      <div className="flex-1">
                         <h3 className="text-lg font-semibold text-text-primary mb-2">章节切割完成</h3>
                         <p className="text-text-secondary mb-4">
                           已成功识别并切割 <span className="text-green-500 font-bold">{project.artifact_count}</span> 个章节。
                         </p>
                         
                         {/* 章节管理按钮 */}
                         <div className="flex items-center gap-3 mb-4">
                           <button
                             onClick={() => setIsChapterManagerOpen(true)}
                             className="px-4 py-2.5 bg-primary text-white rounded-lg hover:bg-primary-hover transition-all flex items-center gap-2 font-medium shadow-lg shadow-primary/20"
                           >
                             <Eye size={18} />
                             <span>查看章节内容</span>
                           </button>
                           <button
                             onClick={() => setIsChapterManagerOpen(true)}
                             className="px-4 py-2.5 bg-bg-tertiary text-text-primary rounded-lg hover:bg-bg-secondary transition-all flex items-center gap-2 border border-border"
                           >
                             <List size={18} />
                             <span>章节管理</span>
                           </button>
                         </div>
                         
                         <div className="flex items-center gap-2 text-sm text-text-muted bg-bg-primary/50 p-3 rounded border border-border/50">
                           <ArrowRight size={14} />
                           <span>建议下一步：进行角色提取、世界观分析等深入处理。</span>
                         </div>
                         
                         <div className="mt-4 pt-4 border-t border-green-500/10">
                           <button
                             onClick={async () => {
                               if (confirm('确定要重新切割章节吗？这将覆盖当前的切割结果。')) {
                                 try {
                                   await reSplitMutation.mutateAsync();
                                 } catch (error: any) {
                                   alert(`切割失败: ${error.response?.data?.detail || error.message || '未知错误'}`);
                                 }
                               }
                             }}
                             disabled={reSplitMutation.isPending}
                             className="text-xs text-text-secondary hover:text-primary transition-colors flex items-center gap-1.5 disabled:opacity-50 disabled:cursor-not-allowed"
                           >
                             {reSplitMutation.isPending ? (
                               <Loader2 className="animate-spin" size={12} />
                             ) : (
                               <RefreshCw size={12} />
                             )}
                             <span>如果不满意，可以重新切割章节</span>
                           </button>
                           {reSplitMutation.isError && (
                             <div className="mt-2 text-xs text-red-500">
                               重新切割失败: {reSplitMutation.error instanceof Error ? reSplitMutation.error.message : '未知错误'}
                             </div>
                           )}
                           {reSplitMutation.isSuccess && (
                             <div className="mt-2 text-xs text-green-500">
                               章节重新切割完成，共 {reSplitMutation.data.chapter_count} 章
                             </div>
                           )}
                         </div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      <StatusBar />

      {/* 章节管理侧边栏 */}
      <ChapterManager 
        isOpen={isChapterManagerOpen}
        onClose={() => setIsChapterManagerOpen(false)}
      />
    </div>
  );
}

function InfoItem({ icon, label, value }: { icon: React.ReactNode, label: string, value: React.ReactNode }) {
  return (
    <div className="flex items-start gap-3">
      <div className="mt-0.5 text-text-muted">{icon}</div>
      <div className="flex-1">
        <div className="text-sm text-text-muted mb-1">{label}</div>
        <div className="text-text-primary font-medium">{value}</div>
      </div>
    </div>
  );
}

