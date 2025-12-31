import axios, { AxiosInstance } from 'axios';
import type {
  TaskStatusResponse,
  TaskListResponse,
} from '@/types/workflow';
import type {
  NovelAnalyzeRequest,
  NovelAnalyzeResponse,
  NovelAnalysisResultResponse,
  NovelAnalysisStatusResponse,
  NovelAnalysisResult,
  CheckpointsListResponse,
  CheckpointDetailResponse,
  CheckpointResumeRequest,
  CheckpointResumeResponse,
  CheckpointDeleteResponse,
  CheckpointCleanupRequest,
  CheckpointCleanupResponse,
  ImportAnalysisRequest,
  ImportAnalysisResponse,
  EntitiesListResponse,
  StoryboardListResponse,
} from '@/types/novelAnalyzer';

const API_BASE = 'http://127.0.0.1:8765';

// ========== REST API 客户端 ==========

class ApiService {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: `${API_BASE}/api`,
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });
  }

  // ========== 任务管理 ==========

  /**
   * 获取任务状态
   */
  async getTaskStatus(taskId: string): Promise<TaskStatusResponse> {
    const { data } = await this.client.get<TaskStatusResponse>(`/tasks/${taskId}`);
    return data;
  }

  /**
   * 获取任务列表
   */
  async getTasksList(params?: {
    project_path?: string;
    status?: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
    limit?: number;
  }): Promise<TaskListResponse> {
    const { data } = await this.client.get<TaskListResponse>('/tasks', { params });
    return data;
  }

  /**
   * 获取指定类型的运行中任务
   */
  async getRunningTask(taskType: string): Promise<TaskStatusResponse> {
    const { data } = await this.client.get<TaskStatusResponse>(`/tasks/running/${taskType}`);
    return data;
  }

  /**
   * 取消任务
   */
  async cancelTask(taskId: string) {
    const { data } = await this.client.post(`/tasks/${taskId}/cancel`);
    return data;
  }

  /**
   * 订阅任务进度（SSE）
   */
  subscribeTaskProgress(taskId: string, callbacks: {
    onProgress: (data: { progress: number; current_step: string; status?: string }) => void;
    onComplete: (data: any) => void;
    onError: (error: string) => void;
  }): EventSource {
    const eventSource = new EventSource(`${API_BASE}/api/tasks/${taskId}/stream`);
    
    // 任务结束标志，用于区分正常关闭和异常错误
    let isTaskFinished = false;

    eventSource.addEventListener('status', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress(data);
      } catch {}
    });

    eventSource.addEventListener('progress', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress(data);
      } catch {}
    });

    eventSource.addEventListener('completed', (e) => {
      isTaskFinished = true;
      eventSource.close(); // 关闭连接，防止自动重连
      try {
        const data = JSON.parse(e.data);
        callbacks.onComplete(data);
      } catch {
        callbacks.onComplete({});
      }
    });
    
    eventSource.addEventListener('cancelled', () => {
      isTaskFinished = true;
      eventSource.close(); // 关闭连接，防止自动重连
      // 取消被视为一种完成状态，不是错误
      callbacks.onComplete({ cancelled: true });
    });

    eventSource.addEventListener('error', (e: any) => {
      // 如果任务已完成/取消，忽略后续的连接关闭错误
      if (isTaskFinished) {
        return;
      }
      
      if (e.data) {
        isTaskFinished = true;
        eventSource.close(); // 关闭连接，防止自动重连
        try {
          const data = JSON.parse(e.data);
          callbacks.onError(data.error || '任务失败');
        } catch {
          callbacks.onError('任务失败');
        }
      }
      // 注意：不再对空 data 报告"连接错误"，因为可能是正常的流结束
    });

    eventSource.onerror = () => {
      // 连接错误时不立即报错，可能是正常关闭
      // 只有在任务未完成且连接意外断开时才应该报错
      // 但由于 EventSource 会自动重连，这里暂不处理
    };

    return eventSource;
  }

  // ========== 小说分析 ==========

  /**
   * 提交小说分析任务
   */
  async runNovelAnalysis(request: NovelAnalyzeRequest): Promise<NovelAnalyzeResponse> {
    const { data } = await this.client.post<NovelAnalyzeResponse>('/novel-analyzer/run', request);
    return data;
  }

  /**
   * 获取分析结果
   */
  async getNovelAnalysisResult(taskId: string): Promise<NovelAnalysisResultResponse> {
    const { data } = await this.client.get<NovelAnalysisResultResponse>(`/novel-analyzer/${taskId}/result`);
    return data;
  }

  /**
   * 获取分析任务状态
   */
  async getNovelAnalysisStatus(taskId: string): Promise<NovelAnalysisStatusResponse> {
    const { data } = await this.client.get<NovelAnalysisStatusResponse>(`/novel-analyzer/${taskId}/status`);
    return data;
  }

  /**
   * 订阅小说分析进度（SSE）
   * 
   * 使用通用的任务进度订阅接口，并处理额外的日志事件
   */
  subscribeNovelAnalysisProgress(
    taskId: string,
    callbacks: {
      onProgress: (event: { progress: number; current_step: string; phase?: string }) => void;
      onLog: (message: string, level?: string) => void;
      onPhaseStart?: (phase: string, message: string) => void;
      onPhaseResult?: (phase: string, result: Record<string, any>) => void;
      onComplete: (result: NovelAnalysisResult) => void;
      onError: (error: string) => void;
    }
  ): EventSource {
    const eventSource = new EventSource(`${API_BASE}/api/tasks/${taskId}/stream`);
    
    let isTaskFinished = false;

    eventSource.addEventListener('status', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
        });
      } catch {}
    });

    eventSource.addEventListener('progress', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
          phase: data.phase,
        });
      } catch {}
    });

    eventSource.addEventListener('log', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onLog(data.message, data.level);
      } catch {}
    });

    eventSource.addEventListener('phase_start', (e) => {
      try {
        const data = JSON.parse(e.data);
        if (callbacks.onPhaseStart) {
          callbacks.onPhaseStart(data.phase, data.message);
        }
      } catch {}
    });

    eventSource.addEventListener('phase_result', (e) => {
      try {
        const data = JSON.parse(e.data);
        if (callbacks.onPhaseResult) {
          callbacks.onPhaseResult(data.phase, data.result);
        }
      } catch {}
    });

    eventSource.addEventListener('completed', (e) => {
      isTaskFinished = true;
      eventSource.close();
      try {
        const data = JSON.parse(e.data);
        callbacks.onComplete(data.result || {});
      } catch {
        callbacks.onComplete({} as NovelAnalysisResult);
      }
    });

    eventSource.addEventListener('cancelled', () => {
      isTaskFinished = true;
      eventSource.close();
      callbacks.onError('任务已取消');
    });

    eventSource.addEventListener('error', (e: any) => {
      if (isTaskFinished) return;
      
      if (e.data) {
        isTaskFinished = true;
        eventSource.close();
        try {
          const data = JSON.parse(e.data);
          callbacks.onError(data.error || '分析失败');
        } catch {
          callbacks.onError('分析失败');
        }
      }
    });

    return eventSource;
  }

  // ========== 检查点/执行记录管理 ==========

  /**
   * 列出执行记录
   */
  async getCheckpointsList(includeCompleted: boolean = false, checkpointDir?: string): Promise<CheckpointsListResponse> {
    const { data } = await this.client.get<CheckpointsListResponse>('/novel-analyzer/checkpoints/list', {
      params: {
        include_completed: includeCompleted,
        checkpoint_dir: checkpointDir,
      },
    });
    return data;
  }

  /**
   * 获取执行记录详情
   */
  async getCheckpointDetail(executionId: string): Promise<CheckpointDetailResponse> {
    const { data } = await this.client.get<CheckpointDetailResponse>(`/novel-analyzer/checkpoints/${executionId}`);
    return data;
  }

  /**
   * 恢复中断执行
   */
  async resumeCheckpoint(request: CheckpointResumeRequest): Promise<CheckpointResumeResponse> {
    const { data } = await this.client.post<CheckpointResumeResponse>('/novel-analyzer/checkpoints/resume', request);
    return data;
  }

  /**
   * 删除执行记录
   */
  async deleteCheckpoint(executionId: string): Promise<CheckpointDeleteResponse> {
    const { data } = await this.client.delete<CheckpointDeleteResponse>(`/novel-analyzer/checkpoints/${executionId}`);
    return data;
  }

  /**
   * 清理旧记录
   */
  async cleanupCheckpoints(request: CheckpointCleanupRequest): Promise<CheckpointCleanupResponse> {
    const { data } = await this.client.post<CheckpointCleanupResponse>('/novel-analyzer/checkpoints/cleanup', request);
    return data;
  }

  // ========== 分析结果导入 ==========

  /**
   * 导入分析结果到数据库
   * 
   * @param request 导入请求，包含 analysis_id
   * @returns 导入响应
   */
  async importAnalysisResult(request: ImportAnalysisRequest): Promise<ImportAnalysisResponse> {
    const { data } = await this.client.post<ImportAnalysisResponse>('/analysis/import', request);
    return data;
  }

  // ========== 主体管理 ==========

  /**
   * 获取主体列表（角色和场景）
   * 
   * @param analysisId 分析任务 ID
   * @returns 主体列表响应
   */
  async getEntitiesList(analysisId: string): Promise<EntitiesListResponse> {
    const { data } = await this.client.get<EntitiesListResponse>(`/analysis/${analysisId}/entities`);
    return data;
  }

  /**
   * 生成角色图片
   * 
   * @param analysisId 分析任务 ID
   * @param characterId 角色 ID
   * @returns 生成响应
   */
  async generateCharacterImage(analysisId: string, characterId: number): Promise<{ success: boolean; message: string; task_id?: string }> {
    const { data } = await this.client.post(`/analysis/${analysisId}/characters/${characterId}/generate-image`);
    return data;
  }

  /**
   * 生成场景图片
   * 
   * @param analysisId 分析任务 ID
   * @param sceneId 场景 ID
   * @returns 生成响应
   */
  async generateSceneImage(analysisId: string, sceneId: number): Promise<{ success: boolean; message: string; task_id?: string }> {
    const { data } = await this.client.post(`/analysis/${analysisId}/scenes/${sceneId}/generate-image`);
    return data;
  }

  // ========== 分镜头管理 ==========

  /**
   * 获取分镜头列表
   * 
   * @param analysisId 分析任务 ID
   * @returns 分镜头列表响应
   */
  async getStoryboardList(analysisId: string): Promise<StoryboardListResponse> {
    const { data } = await this.client.get<StoryboardListResponse>(`/analysis/${analysisId}/storyboard`);
    return data;
  }
}

export const api = new ApiService();
