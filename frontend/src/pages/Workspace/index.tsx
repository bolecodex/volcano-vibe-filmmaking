import React, { useEffect, useState, useRef } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/services/api';
import StatusBar from '@/components/StatusBar';
import type { ProjectInfo } from '@/types/project';
import { Upload, FileText, Loader2 } from 'lucide-react';

export default function WorkspacePage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const projectPath = searchParams.get('path');
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();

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
        {/* 头部 */}
        <div className="h-16 border-b border-border flex items-center justify-between px-6">
          <div className="flex items-center gap-4">
            <h1 className="text-lg font-semibold text-text-primary">📖✨ 小说影视化智能助手</h1>
            <span className="text-text-secondary">|</span>
            <span className="text-text-secondary">📁 {currentProject.project_path.split('/').pop() || '未命名项目'}</span>
          </div>
          <div className="flex items-center gap-2">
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
      {/* 头部 */}
      <div className="h-16 border-b border-border flex items-center justify-between px-6">
        <div className="flex items-center gap-4">
          <h1 className="text-lg font-semibold text-text-primary">📖✨ 小说影视化智能助手</h1>
          <span className="text-text-secondary">|</span>
          <span className="text-text-secondary">📁 {project.name}</span>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => navigate('/')}
            className="px-3 py-1.5 text-sm text-text-secondary hover:text-text-primary transition-colors"
          >
            切换项目 ▼
          </button>
          <button className="p-2 text-text-secondary hover:text-text-primary transition-colors">
            ⚙️
          </button>
        </div>
      </div>

      {/* 主内容区 */}
      <div className="flex-1 overflow-hidden">
        <div className="h-full p-6 overflow-y-auto">
          {/* 项目信息卡片 */}
          <div className="bg-bg-secondary rounded-lg p-6 border border-border mb-4">
            <h2 className="text-xl font-semibold mb-4 text-text-primary">项目信息</h2>
            <div className="space-y-2 text-text-secondary">
              <div>
                <span className="text-text-muted">项目名称：</span>
                <span className="text-text-primary">{project.name}</span>
              </div>
              <div>
                <span className="text-text-muted">项目路径：</span>
                <span className="text-text-primary font-mono text-sm">{project.path}</span>
              </div>
              <div>
                <span className="text-text-muted">当前阶段：</span>
                <span className="text-text-primary">{project.current_phase}</span>
              </div>
              {project.source_novel && (
                <div>
                  <span className="text-text-muted">源小说文件：</span>
                  <span className="text-text-primary flex items-center gap-2">
                    <FileText size={14} />
                    {project.source_novel.replace('source/', '')}
                  </span>
                </div>
              )}
              {project.artifact_count > 0 && (
                <div>
                  <span className="text-text-muted">章节数量：</span>
                  <span className="text-text-primary">{project.artifact_count} 章</span>
                </div>
              )}
              {project.created_at && (
                <div>
                  <span className="text-text-muted">创建时间：</span>
                  <span className="text-text-primary">
                    {new Date(project.created_at).toLocaleString('zh-CN')}
                  </span>
                </div>
              )}
              {project.updated_at && (
                <div>
                  <span className="text-text-muted">更新时间：</span>
                  <span className="text-text-primary">
                    {new Date(project.updated_at).toLocaleString('zh-CN')}
                  </span>
                </div>
              )}
            </div>
          </div>

          {/* 操作区域 */}
          {project.current_phase === 'phase1_analysis' && project.source_novel && (
            <div className="bg-bg-secondary rounded-lg p-6 border border-border">
              <h2 className="text-xl font-semibold mb-4 text-text-primary">下一步操作</h2>
              <div className="space-y-3">
                {project.artifact_count === 0 ? (
                  <div className="text-text-secondary">
                    <p className="mb-3">小说文件已上传，但章节尚未切割。</p>
                    <button
                      onClick={async () => {
                        try {
                          await splitMutation.mutateAsync();
                        } catch (error: any) {
                          alert(`切割失败: ${error.response?.data?.detail || error.message || '未知错误'}`);
                        }
                      }}
                      disabled={splitMutation.isPending}
                      className="px-4 py-2 bg-primary text-white rounded-lg hover:bg-primary-hover transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
                    >
                      {splitMutation.isPending ? (
                        <>
                          <Loader2 className="animate-spin" size={16} />
                          <span>切割章节中...</span>
                        </>
                      ) : (
                        <>
                          <FileText size={16} />
                          <span>开始切割章节</span>
                        </>
                      )}
                    </button>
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
                ) : (
                  <div className="text-text-secondary">
                    <p className="mb-3">✅ 章节切割完成！共 {project.artifact_count} 章</p>
                    <p className="text-sm text-text-muted">可以进行下一步操作：角色提取、世界观分析等</p>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      <StatusBar />
    </div>
  );
}

