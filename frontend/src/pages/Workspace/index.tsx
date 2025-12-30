/**
 * 工作区页面
 * 整合工作流侧边栏、章节网格、推拉门面板、AI处理蒙层
 */
import { useEffect, useRef, useCallback, useState } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/services/api';
import { Upload, Loader2, ArrowLeft } from 'lucide-react';

// 组件
import WorkflowSidebar from './components/WorkflowSidebar';
import ChapterGrid from './components/ChapterGrid';
import ChapterSlidePanel, { PanelHandle } from './components/ChapterSlidePanel';
import CharacterPanel from './components/CharacterPanel';
import CharacterVisualPanel from './components/CharacterVisualPanel';
import WorldbuildingPanel from './components/WorldbuildingPanel';
import NarrativePanel from './components/NarrativePanel';
import ScreenplayPanel from './components/ScreenplayPanel';
import StoryboardPanel from './components/StoryboardPanel';
import ScreenplayConfigModal from './components/ScreenplayConfigModal';
import StyleAnchorPanel from './components/StyleAnchorPanel';
import ConfirmModal from '@/components/ConfirmModal';

// Hooks
import { useWorkflow } from './hooks/useWorkflow';
import { useSlidePanel } from './hooks/useSlidePanel';
import { useTaskProgress } from './hooks/useTaskProgress';

// Types
import type { ChapterItem } from '@/types/workflow';
import type { ScreenplayGenerateRequest } from '@/types/screenplay';

export default function WorkspacePage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const projectPath = searchParams.get('path');
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  
  // 控制是否显示初始化界面
  const [showInitView, setShowInitView] = useState(false);
  
  // 控制角色面板显示
  const [isCharacterPanelOpen, setIsCharacterPanelOpen] = useState(false);
  
  // 控制角色视觉面板显示
  const [isCharacterVisualPanelOpen, setIsCharacterVisualPanelOpen] = useState(false);
  
  // 控制世界观面板显示
  const [isWorldbuildingPanelOpen, setIsWorldbuildingPanelOpen] = useState(false);
  
  // 控制叙事结构面板显示
  const [isNarrativePanelOpen, setIsNarrativePanelOpen] = useState(false);
  
  // 控制剧情改编面板显示
  const [isScreenplayPanelOpen, setIsScreenplayPanelOpen] = useState(false);
  
  // 控制分镜面板显示
  const [isStoryboardPanelOpen, setIsStoryboardPanelOpen] = useState(false);
  
  // 控制剧情改编配置弹窗
  const [isScreenplayConfigOpen, setIsScreenplayConfigOpen] = useState(false);
  
  // 控制风格锚点面板显示
  const [isStyleAnchorPanelOpen, setIsStyleAnchorPanelOpen] = useState(false);

  // 确认弹窗状态
  const [confirmModal, setConfirmModal] = useState<{
    isOpen: boolean;
    title: string;
    message: string;
    confirmText?: string;
    type?: 'warning' | 'danger' | 'info';
    onConfirm: () => void;
    isLoading?: boolean;
  }>({
    isOpen: false,
    title: '',
    message: '',
    onConfirm: () => {},
  });

  // 关闭确认弹窗
  const closeConfirmModal = useCallback(() => {
    setConfirmModal(prev => ({ ...prev, isOpen: false, isLoading: false }));
  }, []);

  // 获取当前项目信息
  const { data: currentProject, isLoading: projectLoading } = useQuery({
    queryKey: ['currentProject'],
    queryFn: () => api.getCurrentProject(),
    enabled: !!projectPath,
    refetchInterval: 10000,
  });

  // 工作流状态
  const workflow = useWorkflow({
    projectPath,
    enabled: !!currentProject?.project,
  });

  // 推拉门状态
  const slidePanel = useSlidePanel({
    totalChapters: workflow.chapters.length,
  });

  // 任务进度（传入项目路径用于持久化）
  const taskProgress = useTaskProgress({ projectPath });

  // 上传文件 mutation
  const uploadMutation = useMutation({
    mutationFn: async ({ file, encoding }: { file: File; encoding: string }) => {
      return api.uploadNovel(file, encoding);
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['currentProject'] });
    },
  });

  // 切割章节 mutation
  const splitMutation = useMutation({
    mutationFn: async () => {
      return api.splitChapters();
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['currentProject'] });
      await workflow.refetch();
    },
  });

  // 重新切割章节（带确认弹窗）
  const handleResplit = useCallback(() => {
    setConfirmModal({
      isOpen: true,
      title: '重新切割章节',
      message: '确定要重新切割章节吗？这将覆盖当前的切割结果，所有后续的分析数据也可能需要重新生成。',
      confirmText: '重新切割',
      type: 'warning',
      onConfirm: async () => {
        setConfirmModal(prev => ({ ...prev, isLoading: true }));
        try {
          await api.resplitChapters();
          await queryClient.invalidateQueries({ queryKey: ['currentProject'] });
          await workflow.refetch();
          closeConfirmModal();
        } catch (error: any) {
          closeConfirmModal();
          alert(`重新切割失败: ${error.response?.data?.detail || error.message}`);
        }
      },
    });
  }, [queryClient, workflow, closeConfirmModal]);

  // 开始内容分析
  const handleStartAnalysis = useCallback(async () => {
    // 启动三个并行任务
    await taskProgress.startMultipleTasks(['characters', 'worldbuilding', 'narrative']);
    // 完成后刷新状态
    await workflow.refetch();
  }, [taskProgress, workflow]);

  // 开始剧情改编（带配置）- 跳转到进度页面
  const handleStartScreenplay = useCallback(async (config?: ScreenplayGenerateRequest) => {
    try {
      // 调用 API 创建任务
      const result = await api.runScreenplayGeneration(config);
      if (result.task_id) {
        // 跳转到进度页面
        navigate(`/task-progress?taskId=${result.task_id}&taskType=screenplay_generation&path=${encodeURIComponent(projectPath || '')}`);
      }
    } catch (error: any) {
      console.error('启动剧情改编失败:', error);
      alert(`启动失败: ${error.response?.data?.detail || error.message}`);
    }
  }, [navigate, projectPath]);
  
  // 打开剧情改编配置弹窗
  const handleOpenScreenplayConfig = useCallback(() => {
    setIsScreenplayConfigOpen(true);
  }, []);
  
  // 确认剧情改编配置并启动
  const handleConfirmScreenplayConfig = useCallback(async (config: ScreenplayGenerateRequest) => {
    setIsScreenplayConfigOpen(false);
    await handleStartScreenplay(config);
  }, [handleStartScreenplay]);

  // 开始分镜生成 - 跳转到进度页面
  const handleStartStoryboard = useCallback(async () => {
    try {
      // 调用 API 创建任务
      const result = await api.runStoryboardGeneration();
      if (result.task_id) {
        // 跳转到进度页面
        navigate(`/task-progress?taskId=${result.task_id}&taskType=storyboard_generation&path=${encodeURIComponent(projectPath || '')}`);
      }
    } catch (error: any) {
      console.error('启动分镜生成失败:', error);
      alert(`启动失败: ${error.response?.data?.detail || error.message}`);
    }
  }, [navigate, projectPath]);

  // 开始风格提取 - 跳转到进度页面，使用世界观模式
  const handleStartStyleAnchor = useCallback(async () => {
    try {
      // 调用 API 创建任务，使用 worldbuilding 模式
      const result = await api.runStyleAnchorExtraction('worldbuilding');
      if (result.task_id) {
        // 跳转到进度页面
        navigate(`/task-progress?taskId=${result.task_id}&taskType=style_anchor&path=${encodeURIComponent(projectPath || '')}`);
      }
    } catch (error: any) {
      console.error('启动风格提取失败:', error);
      alert(`启动失败: ${error.response?.data?.detail || error.message}`);
    }
  }, [navigate, projectPath]);

  // 任务名称映射
  const taskNameMap: Record<string, string> = {
    'chapter-split': '章节提取',
    'content-analysis': '内容分析',
    'characters': '角色提取',
    'worldbuilding': '世界观分析',
    'narrative': '叙事结构分析',
    'screenplay-adaptation': '剧情改编',
    'storyboard-generation': '分镜生成',
    'style-extraction': '风格提取',
  };

  // 重新执行步骤（带确认弹窗）
  const handleRerun = useCallback((stepId: string, subTaskId?: string) => {
    const taskId = subTaskId || stepId;
    const taskName = taskNameMap[taskId] || taskId;

    // 需要二次确认的操作
    if (stepId === 'chapter-split') {
      handleResplit();
      return;
    }

    // 其他已完成的任务重新执行也需要确认
    setConfirmModal({
      isOpen: true,
      title: `重新执行${taskName}`,
      message: `确定要重新执行「${taskName}」吗？这将覆盖现有的分析结果。`,
      confirmText: '重新执行',
      type: 'warning',
      onConfirm: async () => {
        setConfirmModal(prev => ({ ...prev, isLoading: true }));
        try {
          if (stepId === 'content-analysis') {
            if (subTaskId) {
              // 重新执行单个子任务
              await taskProgress.startTask(subTaskId);
              await workflow.refetch();
            } else {
              // 重新执行所有分析
              closeConfirmModal();
              await handleStartAnalysis();
              return;
            }
          } else if (stepId === 'screenplay-adaptation') {
            // 重新执行剧情改编 - 打开配置弹窗
            closeConfirmModal();
            handleOpenScreenplayConfig();
            return;
          } else if (stepId === 'storyboard-generation') {
            // 重新执行分镜生成
            closeConfirmModal();
            await handleStartStoryboard();
            return;
          } else if (stepId === 'style-extraction') {
            // 重新执行风格提取
            closeConfirmModal();
            await handleStartStyleAnchor();
            return;
          }
          closeConfirmModal();
        } catch (error: any) {
          closeConfirmModal();
          alert(`重新执行失败: ${error.response?.data?.detail || error.message}`);
        }
      },
    });
  }, [handleResplit, handleStartAnalysis, handleOpenScreenplayConfig, handleStartStoryboard, handleStartStyleAnchor, taskProgress, workflow, closeConfirmModal]);

  // 点击子任务查看详情
  const handleSubTaskClick = useCallback((stepId: string, subTaskId: string) => {
    if (stepId === 'content-analysis') {
      if (subTaskId === 'characters') {
        setIsCharacterPanelOpen(true);
      } else if (subTaskId === 'worldbuilding') {
        setIsWorldbuildingPanelOpen(true);
      } else if (subTaskId === 'narrative') {
        setIsNarrativePanelOpen(true);
      }
    } else if (stepId === 'character-visual') {
      setIsCharacterVisualPanelOpen(true);
    }
  }, []);

  // 点击步骤查看详情
  const handleStepClick = useCallback((stepId: string) => {
    if (stepId === 'screenplay-adaptation') {
      setIsScreenplayPanelOpen(true);
    } else if (stepId === 'storyboard-generation') {
      setIsStoryboardPanelOpen(true);
    } else if (stepId === 'style-extraction') {
      setIsStyleAnchorPanelOpen(true);
    } else if (stepId === 'character-visual') {
      setIsCharacterVisualPanelOpen(true);
    }
  }, []);

  // 启动步骤
  const handleStartStep = useCallback(async (stepId: string) => {
    if (stepId === 'screenplay-adaptation') {
      // 打开配置弹窗让用户配置参数
      handleOpenScreenplayConfig();
    } else if (stepId === 'storyboard-generation') {
      await handleStartStoryboard();
    } else if (stepId === 'style-extraction') {
      await handleStartStyleAnchor();
    }
  }, [handleOpenScreenplayConfig, handleStartStoryboard, handleStartStyleAnchor]);

  // 查看任务详情 - 跳转到任务进度页面
  const handleViewTaskDetail = useCallback((taskId: string, taskType: string) => {
    // 将任务类型转换为后端格式
    const taskTypeMap: Record<string, string> = {
      'characters': 'character_extraction',
      'worldbuilding': 'worldbuilding_extraction',
      'narrative': 'narrative_extraction',
      'screenplay': 'screenplay_generation',
      'storyboard': 'storyboard_generation',
      'style': 'style_anchor',
    };
    const backendTaskType = taskTypeMap[taskType] || taskType;
    navigate(`/task-progress?taskId=${taskId}&taskType=${backendTaskType}&path=${encodeURIComponent(projectPath || '')}`);
  }, [navigate, projectPath]);

  // 检查是否需要显示初始化界面
  useEffect(() => {
    if (currentProject && !currentProject.project) {
      setShowInitView(true);
    } else {
      setShowInitView(false);
    }
  }, [currentProject]);

  // 如果没有项目路径，返回首页
  useEffect(() => {
    if (!projectPath) {
      navigate('/');
    }
  }, [projectPath, navigate]);

  // 页面加载时恢复未完成的任务
  useEffect(() => {
    if (projectPath && currentProject?.project) {
      taskProgress.resumePendingTasks();
    }
  }, [projectPath, currentProject?.project]);

  // 加载中
  if (projectLoading) {
    return (
      <div className="h-full flex items-center justify-center bg-[#1a1a1d]">
        <div className="text-center">
          <Loader2 size={32} className="animate-spin text-violet-500 mx-auto mb-4" />
          <div className="text-sm text-zinc-500">加载中...</div>
        </div>
      </div>
    );
  }

  // 如果没有项目路径
  if (!currentProject?.project_path) {
    return (
      <div className="h-full flex flex-col bg-[#1a1a1d]">
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <div className="text-zinc-500 mb-4">项目未打开或不存在</div>
            <button
              onClick={() => navigate('/')}
              className="px-4 py-2 bg-violet-500 text-white rounded-lg hover:bg-violet-600 transition-colors"
            >
              返回首页
            </button>
          </div>
        </div>
      </div>
    );
  }

  // 项目初始化界面（未上传小说）
  if (showInitView || !currentProject?.project) {
    return (
      <div className="h-full flex flex-col bg-[#1a1a1d]">
        {/* 简单头部 */}
        <div className="h-14 border-b border-white/[0.08] flex items-center px-6 window-drag-region">
          <div className="w-20 flex-shrink-0" />
          <div className="flex items-center gap-4 flex-1">
            {/* 返回按钮 */}
            <button
              onClick={() => navigate('/')}
              className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-zinc-400 
                       hover:text-white hover:bg-white/[0.05] transition-all group window-no-drag"
            >
              <ArrowLeft size={16} className="transition-transform group-hover:-translate-x-0.5" />
              <span className="text-sm">返回</span>
            </button>
            <span className="text-sm text-zinc-400">
              📁 {currentProject.project_path.split('/').pop() || '未命名项目'}
            </span>
          </div>
        </div>

        {/* 初始化内容 */}
        <div className="flex-1 flex items-center justify-center p-6">
          <div className="max-w-md w-full">
            <div className="bg-[#222225] rounded-2xl p-8 border border-white/[0.08]">
              <h2 className="text-xl font-semibold mb-4 text-white">项目初始化</h2>
              <p className="text-sm text-zinc-400 mb-2">
                这是一个新的项目目录，请先上传小说文件来初始化项目。
              </p>
              <p className="text-xs text-zinc-600 font-mono mb-6 break-all">
                {currentProject.project_path}
              </p>

              <input
                ref={fileInputRef}
                type="file"
                accept=".txt,.md"
                className="hidden"
                onChange={async (e) => {
                  const file = e.target.files?.[0];
                  if (!file) return;

                  try {
                    await uploadMutation.mutateAsync({ file, encoding: 'utf-8' });
                    await splitMutation.mutateAsync();
                  } catch (error: any) {
                    alert(`操作失败: ${error.response?.data?.detail || error.message || '未知错误'}`);
                  } finally {
                    if (fileInputRef.current) {
                      fileInputRef.current.value = '';
                    }
                  }
                }}
              />

              <button
                onClick={() => fileInputRef.current?.click()}
                disabled={uploadMutation.isPending || splitMutation.isPending}
                className="w-full px-4 py-3 bg-violet-500 text-white rounded-lg hover:bg-violet-600 
                         transition-colors disabled:opacity-50 disabled:cursor-not-allowed 
                         flex items-center justify-center gap-2"
              >
                {uploadMutation.isPending || splitMutation.isPending ? (
                  <>
                    <Loader2 className="animate-spin" size={18} />
                    <span>{uploadMutation.isPending ? '上传中...' : '切割章节中...'}</span>
                  </>
                ) : (
                  <>
                    <Upload size={18} />
                    <span>上传小说文件</span>
                  </>
                )}
              </button>

              {(uploadMutation.isError || splitMutation.isError) && (
                <div className="mt-4 text-sm text-red-400 bg-red-500/10 p-3 rounded-lg border border-red-500/20">
                  {uploadMutation.isError
                    ? `上传失败: ${uploadMutation.error instanceof Error ? uploadMutation.error.message : '未知错误'}`
                    : `切割失败: ${splitMutation.error instanceof Error ? splitMutation.error.message : '未知错误'}`}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    );
  }

  const project = currentProject.project;
  const hasChapters = workflow.chapters.length > 0;

  // 转换章节数据格式
  const chapterItems: ChapterItem[] = workflow.chapters.map((ch) => ({
    index: ch.index,
    title: ch.title,
    char_count: ch.char_count,
    content_preview: ch.content_preview,
    status: slidePanel.selectedChapterId === ch.index ? 'selected' : 
            ch.char_count < 1000 ? 'warning' : 'normal',
  }));

  return (
    <div className="h-full flex flex-col bg-[#1a1a1d] overflow-hidden">
      {/* 顶部拖动区域 */}
      <div className="h-10 flex-shrink-0 flex items-center px-4 window-drag-region">
        <div className="w-20 flex-shrink-0" />
        <div className="flex-1" />
      </div>

      {/* 主体区域 */}
      <div className="flex-1 flex overflow-hidden">
        {/* 左侧工作流导航 */}
        <WorkflowSidebar
          projectName={project.name}
          projectPath={project.path}
          steps={workflow.steps}
          onRerun={handleRerun}
          onSubTaskClick={handleSubTaskClick}
          onStepClick={handleStepClick}
          onStartStep={handleStartStep}
          onViewTaskDetail={handleViewTaskDetail}
          disabled={taskProgress.hasActiveTasks}
          runningTasks={taskProgress.parallelTasks}
        />

        {/* 主内容区 */}
        <main className="flex-1 flex flex-col overflow-hidden relative">
        {hasChapters ? (
          <ChapterGrid
            chapters={chapterItems}
            totalChars={workflow.totalChars}
            selectedChapterId={slidePanel.selectedChapterId}
            isLoading={workflow.isLoading}
            onChapterClick={slidePanel.openPanel}
            onResplit={handleResplit}
            onStartAnalysis={handleStartAnalysis}
            canStartAnalysis={hasChapters && !taskProgress.hasActiveTasks}
            isAnalyzing={taskProgress.hasActiveTasks}
          />
        ) : (
          // 空状态 - 等待章节切割
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center">
              {workflow.isLoading ? (
                <>
                  <Loader2 size={32} className="animate-spin text-violet-500 mx-auto mb-4" />
                  <div className="text-sm text-zinc-500">加载章节中...</div>
                </>
              ) : (
                <>
                  <div className="w-20 h-20 rounded-2xl bg-[#222225] flex items-center justify-center mx-auto mb-4">
                    <Upload size={32} className="text-zinc-600" />
                  </div>
                  <p className="text-sm text-zinc-500 mb-4">章节尚未切割</p>
                  <button
                    onClick={async () => {
                      try {
                        await splitMutation.mutateAsync();
                      } catch (error: any) {
                        alert(`切割失败: ${error.response?.data?.detail || error.message}`);
                      }
                    }}
                    disabled={splitMutation.isPending}
                    className="px-4 py-2 bg-violet-500 text-white rounded-lg hover:bg-violet-600 
                             transition-colors disabled:opacity-50 flex items-center gap-2"
                  >
                    {splitMutation.isPending ? (
                      <>
                        <Loader2 size={16} className="animate-spin" />
                        切割中...
                      </>
                    ) : (
                      '开始切割章节'
                    )}
                  </button>
                </>
              )}
            </div>
          </div>
        )}

        {/* 推拉门把手（面板关闭时显示） */}
        {!slidePanel.isOpen && hasChapters && (
          <PanelHandle onClick={() => {
            // 打开最后选中的章节，或第一章
            slidePanel.openPanel(slidePanel.selectedChapterId ?? 0);
          }} />
        )}
      </main>

      {/* 推拉门章节详情面板 */}
      <ChapterSlidePanel
        isOpen={slidePanel.isOpen}
        chapterId={slidePanel.selectedChapterId}
        chapterDetail={slidePanel.chapterDetail}
        isLoading={slidePanel.isDetailLoading}
        totalChapters={workflow.chapters.length}
        onClose={slidePanel.closePanel}
        onPrev={slidePanel.goToPrev}
        onNext={slidePanel.goToNext}
      />

      </div>

      {/* 角色管理面板 */}
      <CharacterPanel
        isOpen={isCharacterPanelOpen}
        onClose={() => setIsCharacterPanelOpen(false)}
        projectPath={projectPath}
        onOpenVisualPanel={() => setIsCharacterVisualPanelOpen(true)}
      />

      {/* 角色视觉面板 */}
      <CharacterVisualPanel
        isOpen={isCharacterVisualPanelOpen}
        onClose={() => setIsCharacterVisualPanelOpen(false)}
        projectPath={projectPath}
      />

      {/* 世界观管理面板 */}
      <WorldbuildingPanel
        isOpen={isWorldbuildingPanelOpen}
        onClose={() => setIsWorldbuildingPanelOpen(false)}
        projectPath={projectPath}
      />

      {/* 叙事结构面板 */}
      <NarrativePanel
        isOpen={isNarrativePanelOpen}
        onClose={() => setIsNarrativePanelOpen(false)}
        projectPath={projectPath}
      />

      {/* 剧情改编面板 */}
      <ScreenplayPanel
        isOpen={isScreenplayPanelOpen}
        onClose={() => setIsScreenplayPanelOpen(false)}
        projectPath={projectPath}
      />

      {/* 分镜面板 */}
      <StoryboardPanel
        isOpen={isStoryboardPanelOpen}
        onClose={() => setIsStoryboardPanelOpen(false)}
        projectPath={projectPath}
      />
      
      {/* 风格锚点面板 */}
      <StyleAnchorPanel
        isOpen={isStyleAnchorPanelOpen}
        onClose={() => setIsStyleAnchorPanelOpen(false)}
        projectPath={projectPath}
      />
      
      {/* 剧情改编配置弹窗 */}
      <ScreenplayConfigModal
        isOpen={isScreenplayConfigOpen}
        onClose={() => setIsScreenplayConfigOpen(false)}
        onConfirm={handleConfirmScreenplayConfig}
        isLoading={taskProgress.hasActiveTasks}
      />

      {/* 确认弹窗 */}
      <ConfirmModal
        isOpen={confirmModal.isOpen}
        onClose={closeConfirmModal}
        onConfirm={confirmModal.onConfirm}
        title={confirmModal.title}
        message={confirmModal.message}
        confirmText={confirmModal.confirmText}
        type={confirmModal.type}
        isLoading={confirmModal.isLoading}
      />
    </div>
  );
}
