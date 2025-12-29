/**
 * 工作流状态管理 Hook
 */
import { useMemo, useCallback } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/services/api';
import type { WorkflowStep, WorkflowState, StepStatus } from '@/types/workflow';

interface UseWorkflowOptions {
  projectPath: string | null;
  enabled?: boolean;
}

export function useWorkflow({ projectPath, enabled = true }: UseWorkflowOptions) {
  // 获取章节列表
  const { data: chaptersData, isLoading: chaptersLoading, refetch: refetchChapters } = useQuery({
    queryKey: ['chapters', projectPath],
    queryFn: () => api.getChaptersList(),
    enabled: enabled && !!projectPath,
    staleTime: 30000,
  });

  // 获取角色分析状态
  const { data: charactersStatus, refetch: refetchCharacters } = useQuery({
    queryKey: ['charactersStatus', projectPath],
    queryFn: () => api.getCharactersStatus(),
    enabled: enabled && !!projectPath && chaptersData?.success,
    staleTime: 30000,
  });

  // 获取世界观分析状态
  const { data: worldbuildingStatus, refetch: refetchWorldbuilding } = useQuery({
    queryKey: ['worldbuildingStatus', projectPath],
    queryFn: () => api.getWorldbuildingStatus(),
    enabled: enabled && !!projectPath && chaptersData?.success,
    staleTime: 30000,
  });

  // 获取叙事分析状态
  const { data: narrativeStatus, refetch: refetchNarrative } = useQuery({
    queryKey: ['narrativeStatus', projectPath],
    queryFn: () => api.getNarrativeStatus(),
    enabled: enabled && !!projectPath && chaptersData?.success,
    staleTime: 30000,
  });

  // 获取剧情改编状态
  const { data: screenplayStatus, refetch: refetchScreenplay } = useQuery({
    queryKey: ['screenplayStatus', projectPath],
    queryFn: () => api.getScreenplayStatus(),
    enabled: enabled && !!projectPath && chaptersData?.success,
    staleTime: 30000,
  });

  // 获取分镜状态
  const { data: storyboardStatus, refetch: refetchStoryboard } = useQuery({
    queryKey: ['storyboardStatus', projectPath],
    queryFn: () => api.getStoryboardStatus(),
    enabled: enabled && !!projectPath && chaptersData?.success,
    staleTime: 30000,
  });

  // 获取风格锚点状态
  const { data: styleAnchorStatus, refetch: refetchStyleAnchor } = useQuery({
    queryKey: ['styleAnchorStatus', projectPath],
    queryFn: () => api.getStyleAnchorStatus(),
    enabled: enabled && !!projectPath && chaptersData?.success,
    staleTime: 30000,
  });

  // 刷新所有状态
  const refetchAll = useCallback(async () => {
    await Promise.all([
      refetchChapters(),
      refetchCharacters(),
      refetchWorldbuilding(),
      refetchNarrative(),
      refetchScreenplay(),
      refetchStoryboard(),
      refetchStyleAnchor(),
    ]);
  }, [refetchChapters, refetchCharacters, refetchWorldbuilding, refetchNarrative, refetchScreenplay, refetchStoryboard, refetchStyleAnchor]);

  // 计算工作流步骤
  const steps = useMemo((): WorkflowStep[] => {
    const hasChapters = chaptersData?.success && (chaptersData?.total_count || 0) > 0;
    const chapterCount = chaptersData?.total_count || 0;
    const totalChars = chaptersData?.total_chars || 0;

    // 格式化字数
    const formatChars = (chars: number) => {
      if (chars >= 10000) {
        return `${(chars / 10000).toFixed(1)}万字`;
      }
      return `${chars.toLocaleString()}字`;
    };

    // 第一步：章节提取
    const step1Status: StepStatus = hasChapters ? 'completed' : 'pending';

    // 第二步：内容分析（角色、世界观、叙事）
    const charactersExists = !!charactersStatus?.exists;
    const worldbuildingExists = !!worldbuildingStatus?.exists;
    const narrativeExists = !!narrativeStatus?.exists;
    
    const allAnalysisComplete = charactersExists && worldbuildingExists && narrativeExists;
    const anyAnalysisStarted = charactersExists || worldbuildingExists || narrativeExists;
    
    let step2Status: StepStatus = 'pending';
    if (allAnalysisComplete) {
      step2Status = 'completed';
    } else if (anyAnalysisStarted) {
      step2Status = 'in_progress';
    }

    // 第三步：剧情改编
    const screenplayExists = screenplayStatus?.has_data === true;
    const screenplayEpisodes = screenplayStatus?.episodes_count || 0;
    const screenplayScenes = screenplayStatus?.total_scenes || 0;
    const step3Status: StepStatus = screenplayExists ? 'completed' : 'pending';

    // 第四步：分镜生成
    const storyboardExists = storyboardStatus?.exists === true;
    const storyboardEpisodes = storyboardStatus?.total_episodes || 0;
    const storyboardFrames = storyboardStatus?.total_frames || 0;
    const step4Status: StepStatus = storyboardExists ? 'completed' : 'pending';

    // 第五步：风格提取
    const styleAnchorExists = styleAnchorStatus?.exists === true;
    const step5Status: StepStatus = styleAnchorExists ? 'completed' : 'pending';

    // 第六步：配音角色（暂时标记为待开始）
    const step6Status: StepStatus = 'pending';

    const result: WorkflowStep[] = [
      {
        id: 'chapter-split',
        stepNumber: 1,
        name: '章节提取',
        status: step1Status,
        result: hasChapters ? {
          count: chapterCount,
          stats: `${chapterCount}章 · ${formatChars(totalChars)}`,
        } : undefined,
        canRerun: hasChapters ? true : false,
      },
      {
        id: 'content-analysis',
        stepNumber: 2,
        name: '内容分析',
        status: step2Status,
        subTasks: hasChapters ? [
          {
            id: 'characters',
            name: '角色提取',
            status: charactersExists ? 'completed' : 'pending',
            canRerun: charactersExists,
          },
          {
            id: 'worldbuilding',
            name: '世界观分析',
            status: worldbuildingExists ? 'completed' : 'pending',
            canRerun: worldbuildingExists,
          },
          {
            id: 'narrative',
            name: '叙事结构',
            status: narrativeExists ? 'completed' : 'pending',
            canRerun: narrativeExists,
          },
        ] : undefined,
        canRerun: allAnalysisComplete,
      },
      {
        id: 'screenplay-adaptation',
        stepNumber: 3,
        name: '剧情改编',
        status: step3Status,
        result: screenplayExists ? {
          stats: `${screenplayEpisodes}集 · ${screenplayScenes}场景`,
        } : undefined,
        canRerun: screenplayExists,
      },
      {
        id: 'storyboard-generation',
        stepNumber: 4,
        name: '分镜生成',
        status: step4Status,
        result: storyboardExists ? {
          stats: `${storyboardEpisodes}集 · ${storyboardFrames}帧`,
        } : undefined,
        canRerun: storyboardExists,
      },
      {
        id: 'style-extraction',
        stepNumber: 5,
        name: '风格提取',
        status: step5Status,
        canRerun: styleAnchorExists,
      },
      {
        id: 'voice-extraction',
        stepNumber: 6,
        name: '配音角色',
        status: step6Status,
        canRerun: false,
      },
    ];

    return result;
  }, [chaptersData, charactersStatus, worldbuildingStatus, narrativeStatus, screenplayStatus, storyboardStatus, styleAnchorStatus]);

  // 计算当前步骤
  const currentStep = useMemo(() => {
    for (let i = 0; i < steps.length; i++) {
      if (steps[i].status !== 'completed') {
        return i;
      }
    }
    return steps.length - 1;
  }, [steps]);

  // 计算整体进度
  const overallProgress = useMemo(() => {
    const completedSteps = steps.filter(s => s.status === 'completed').length;
    return Math.round((completedSteps / steps.length) * 100);
  }, [steps]);

  const workflowState: WorkflowState = {
    steps,
    currentStep,
    overallProgress,
    isProcessing: false,
  };

  return {
    ...workflowState,
    chapters: chaptersData?.chapters || [],
    totalChars: chaptersData?.total_chars || 0,
    isLoading: chaptersLoading,
    refetch: refetchAll,
  };
}
