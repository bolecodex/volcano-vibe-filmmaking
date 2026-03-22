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
  ShotReferencesResponse,
  ImageGenStartSessionRequest,
  ImageGenSessionResponse,
  ImageGenChatRequest,
  ImageGenChatResponse,
  ImageGenConversationHistoryResponse,
  ShotImageHistoryResponse,
  ShotImageVersionDetailResponse,
  VersionOperationResponse,
  BatchShotImageGenerateRequest,
  BatchShotImageGenerateResponse,
  BatchShotImageTaskResponse,
  BatchCharacterImageGenerateRequest,
  BatchCharacterImageTaskResponse,
  BatchSceneImageGenerateRequest,
  BatchSceneImageTaskResponse,
  CharacterInfoUpdateRequest,
  CharacterInfoUpdateResponse,
  CharacterImageUploadResponse,
  CharacterCreateRequest,
  CharacterCreateResponse,
  CharacterDeleteResponse,
  CharacterLibraryListResponse,
  CharacterLibraryStatsResponse,
  CharacterLibraryProjectsResponse,
  BatchImportCharactersRequest,
  BatchImportCharactersResponse,
  PublicSceneListResponse,
  PublicCharacterListResponse,
  PublicPropListResponse,
  PublicLibraryStatsResponse,
  PublicResourceDetailResponse as ResourceDetailResponse,
  ShotUpdateRequest,
  ShotUpdateResponse,
  ShotCreateRequest,
  ShotCreateResponse,
  ShotDeleteResponse,
  ShotImageGenerateRequest,
  ShotImageGenerateResponse,
  LLMSettingsResponse,
  LLMSettingsUpdateRequest,
  LLMSettingsUpdateResponse,
  ModelTestRequest,
  ModelTestResponse,
  ImageModelsListResponse,
  CharacterImageGenerateRequest,
  SceneImageGenerateRequest,
  CharacterImageHistoryResponse,
  SetCurrentVersionResponse,
  DeleteVersionResponse,
  CharacterAssetsResponse,
  AssetListResponse,
  CharacterCreatorSessionResponse,
  CharacterCreatorChatRequest,
  CharacterCreatorChatResponse,
  NovelProjectSessionRequest,
  NovelProjectSessionResponse,
  NovelProjectChatRequest,
  NovelProjectChatResponse,
  NovelProjectSessionsListResponse,
  NovelProjectSessionHistoryResponse,
  TokenUsageInfo,
  SceneAngleImagesResponse,
  ProjectListResponse,
  CreateProjectRequest,
  CreateProjectResponse,
  DeleteProjectResponse,
  ProjectDetailResponse,
  ProjectCharacterListResponse,
  ProjectPropListResponse,
  ProjectSceneListResponse,
  ProjectStyleResponse,
  ProjectStyleData,
  StyleTemplateListResponse,
  StyleTemplateItem,
  PropImageGenerateRequest,
  BatchPropImageGenerateRequest,
  BatchPropImageTaskResponse,
  AssetTaskStatusResponse,
  BatchProgressResponse,
  AssetWorkerStatusResponse,
  SceneCameraAnglesResponse,
  CameraAngleRequest,
  BatchCameraAnglesRequest,
  OperationResponse,
  EntityImageHistoryResponse,
  SetCurrentAssetResponse,
} from '@/types/novelAnalyzer';

const API_BASE = 'http://127.0.0.1:8765';

// ========== REST API 客户端 ==========

class ApiService {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: `${API_BASE}/api`,
      timeout: 180000,  // 180 秒超时，支持 TTS 合成等长时间操作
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
      } catch { }
    });

    eventSource.addEventListener('progress', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress(data);
      } catch { }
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

  // ========== 项目管理 ==========

  /**
   * 获取项目列表
   * @param status 状态筛选: draft/active/completed/archived
   * @param limit 返回数量限制（1-100）
   */
  async getProjectsList(status?: string, limit: number = 20): Promise<ProjectListResponse> {
    const params: Record<string, any> = { limit };
    if (status) {
      params.status = status;
    }
    const { data } = await this.client.get<ProjectListResponse>('/projects', { params });
    return data;
  }

  /**
   * 创建项目
   * @param request 创建项目请求
   */
  async createProject(request: CreateProjectRequest): Promise<CreateProjectResponse> {
    const { data } = await this.client.post<CreateProjectResponse>('/projects', request);
    return data;
  }

  /**
   * 删除项目
   * @param projectId 项目 UUID
   * @param confirm 确认删除
   */
  async deleteProject(projectId: string, confirm: boolean = true): Promise<DeleteProjectResponse> {
    const { data } = await this.client.delete<DeleteProjectResponse>(`/projects/${projectId}`, {
      params: { confirm }
    });
    return data;
  }

  /**
   * 获取项目详情
   * @param projectId 项目 UUID
   */
  async getProjectDetail(projectId: string): Promise<ProjectDetailResponse> {
    const { data } = await this.client.get<ProjectDetailResponse>(`/projects/${projectId}/detail`);
    return data;
  }

  /**
   * 获取项目角色列表
   * @param projectId 项目 UUID
   * @param roleType 角色类型筛选
   */
  async getProjectCharacters(projectId: string, roleType?: string): Promise<ProjectCharacterListResponse> {
    const params: Record<string, any> = {};
    if (roleType) params.role_type = roleType;
    const { data } = await this.client.get<ProjectCharacterListResponse>(`/projects/${projectId}/characters`, { params });
    return data;
  }

  /**
   * 获取项目道具列表
   * @param projectId 项目 UUID
   * @param options 筛选选项
   */
  async getProjectProps(projectId: string, options?: { category?: string }): Promise<ProjectPropListResponse> {
    const params: Record<string, any> = {};
    if (options?.category) params.category = options.category;
    const { data } = await this.client.get<ProjectPropListResponse>(`/projects/${projectId}/props`, { params });
    return data;
  }

  /**
   * 获取项目场景列表
   * @param projectId 项目 UUID
   * @param timeOfDay 时间段筛选
   */
  async getProjectScenes(projectId: string, timeOfDay?: string): Promise<ProjectSceneListResponse> {
    const params: Record<string, any> = {};
    if (timeOfDay) params.time_of_day = timeOfDay;
    const { data } = await this.client.get<ProjectSceneListResponse>(`/projects/${projectId}/scenes`, { params });
    return data;
  }

  /**
   * 删除项目道具
   * @param projectId 项目 UUID
   * @param propId 道具 ID
   */
  async deleteProjectProp(projectId: string, propId: number): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/projects/${projectId}/props/${propId}`);
    return data;
  }

  /**
   * 删除项目场景
   * @param projectId 项目 UUID
   * @param sceneId 场景 ID
   */
  async deleteProjectScene(projectId: string, sceneId: number): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/projects/${projectId}/scenes/${sceneId}`);
    return data;
  }

  /**
   * 发布场景到公共库
   * @param projectId 项目 UUID
   * @param sceneId 场景 ID
   * @param tags 标签（逗号分隔）
   */
  async publishSceneToPublic(projectId: string, sceneId: number, tags: string): Promise<{ success: boolean; message: string; new_id?: number }> {
    const { data } = await this.client.post(`/projects/${projectId}/scenes/${sceneId}/publish`, { tags });
    return data;
  }

  /**
   * 获取项目分镜板（所有场景及其分镜）
   * @param projectId 项目 UUID
   */
  async getProjectStoryboard(projectId: string): Promise<StoryboardListResponse> {
    const { data } = await this.client.get<StoryboardListResponse>(`/projects/${projectId}/storyboard`);
    return data;
  }

  /**
   * 获取项目所有镜头的媒体资源（包括历史版本）
   * @param projectId 项目 UUID
   * @param assetType 资源类型过滤: image/video，不传返回全部
   */
  async getProjectShotAssets(projectId: string, assetType?: 'image' | 'video'): Promise<{
    success: boolean;
    message: string;
    total: number;
    assets: Array<{
      asset_id: string;
      shot_id: number;
      scene_id: number;
      shot_number: number;
      asset_type: 'image' | 'video';
      file_url: string | null;
      file_path: string | null;
      thumbnail_url: string | null;
      duration_seconds: number | null;
      is_current: boolean;
      created_at: string | null;
    }>;
  }> {
    const params: Record<string, any> = {};
    if (assetType) params.asset_type = assetType;
    const { data } = await this.client.get(`/projects/${projectId}/shot-assets`, { params });
    return data;
  }

  /**
   * 获取分镜关联元素参考图信息
   * @param shotId 分镜 ID
   * @returns 分镜关联的角色、场景、道具及其图片信息
   */
  async getShotReferences(shotId: number): Promise<ShotReferencesResponse> {
    const { data } = await this.client.get<ShotReferencesResponse>(`/shots/${shotId}/references`);
    return data;
  }

  /**
   * 添加分镜角色关联
   * @param shotId 分镜 ID
   * @param characterId 角色 ID
   * @param isMainFocus 是否为主焦点
   */
  async addShotCharacter(shotId: number, characterId: number, isMainFocus: boolean = false): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.post<{ success: boolean; message: string }>(
      `/shots/${shotId}/characters`,
      { character_id: characterId, is_main_focus: isMainFocus }
    );
    return data;
  }

  /**
   * 移除分镜角色关联
   * @param shotId 分镜 ID
   * @param characterId 角色 ID
   */
  async removeShotCharacter(shotId: number, characterId: number): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete<{ success: boolean; message: string }>(
      `/shots/${shotId}/characters/${characterId}`
    );
    return data;
  }

  /**
   * 添加分镜道具关联
   * @param shotId 分镜 ID
   * @param propId 道具 ID
   * @param isMainFocus 是否为主焦点
   */
  async addShotProp(shotId: number, propId: number, isMainFocus: boolean = false): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.post<{ success: boolean; message: string }>(
      `/shots/${shotId}/props`,
      { prop_id: propId, is_main_focus: isMainFocus }
    );
    return data;
  }

  /**
   * 移除分镜道具关联
   * @param shotId 分镜 ID
   * @param propId 道具 ID
   */
  async removeShotProp(shotId: number, propId: number): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete<{ success: boolean; message: string }>(
      `/shots/${shotId}/props/${propId}`
    );
    return data;
  }

  // ========== 场景多角度镜头 API ==========

  /**
   * 获取场景的所有镜头角度
   * @param sceneId 场景 ID
   */
  async getSceneCameraAngles(sceneId: number): Promise<SceneCameraAnglesResponse> {
    const { data } = await this.client.get<SceneCameraAnglesResponse>(`/projects/scenes/${sceneId}/camera-angles`);
    return data;
  }

  /**
   * 为场景创建一个镜头角度
   * @param sceneId 场景 ID
   * @param request 角度信息
   */
  async createCameraAngle(sceneId: number, request: CameraAngleRequest): Promise<OperationResponse> {
    const { data } = await this.client.post<OperationResponse>(`/projects/scenes/${sceneId}/camera-angles`, request);
    return data;
  }

  /**
   * 批量创建场景的多角度镜头
   * @param sceneId 场景 ID
   * @param request 角度列表
   */
  async batchCreateCameraAngles(sceneId: number, request: BatchCameraAnglesRequest): Promise<OperationResponse> {
    const { data } = await this.client.post<OperationResponse>(`/projects/scenes/${sceneId}/camera-angles/batch`, request);
    return data;
  }

  /**
   * 更新镜头角度
   * @param angleId 角度 ID
   * @param request 更新内容
   */
  async updateCameraAngle(angleId: number, request: Partial<CameraAngleRequest & { image_url?: string }>): Promise<OperationResponse> {
    const { data } = await this.client.put<OperationResponse>(`/projects/camera-angles/${angleId}`, request);
    return data;
  }

  /**
   * 删除镜头角度
   * @param angleId 角度 ID
   */
  async deleteCameraAngle(angleId: number): Promise<OperationResponse> {
    const { data } = await this.client.delete<OperationResponse>(`/projects/camera-angles/${angleId}`);
    return data;
  }

  /**
   * 生成单个角度的场景图片（使用主图作为参考）
   * @param sceneId 场景 ID
   * @param angleId 角度 ID
   * @param analysisId 项目 UUID
   * @param options 生成选项
   */
  async generateSceneAngleImage(
    sceneId: number,
    angleId: number,
    analysisId: string,
    options: {
      model?: string;
      size?: string;
      aspect_ratio?: string;
      strength?: number;
    } = {}
  ): Promise<{ success: boolean; message: string; task_id?: string }> {
    const { data } = await this.client.post(
      `/assets/images/scene/${sceneId}/angle/${angleId}`,
      {
        model: options.model || 'seedream-5.0',
        size: options.size || '2K',
        aspect_ratio: options.aspect_ratio || '16:9',
        strength: options.strength || 0.4,
      },
      {
        params: { analysis_id: analysisId },
      }
    );
    return data;
  }

  /**
   * 获取项目风格
   * @param projectId 项目 UUID
   */
  async getProjectStyle(projectId: string): Promise<ProjectStyleResponse> {
    const { data } = await this.client.get<ProjectStyleResponse>(`/projects/${projectId}/style`);
    return data;
  }

  /**
   * 更新项目风格
   * @param projectId 项目 UUID
   * @param styleData 风格数据
   */
  async updateProjectStyle(projectId: string, styleData: Partial<ProjectStyleData>): Promise<ProjectStyleResponse> {
    const { data } = await this.client.put<ProjectStyleResponse>(`/projects/${projectId}/style`, styleData);
    return data;
  }

  /**
   * 更新项目剧本
   * @param projectId 项目 UUID
   * @param screenplay 剧本内容
   */
  async updateScreenplay(projectId: string, screenplay: string): Promise<{
    success: boolean;
    message: string;
    data?: {
      old_length: number;
      new_length: number;
      screenplay: string;
    };
  }> {
    const { data } = await this.client.put<{
      success: boolean;
      message: string;
      data?: {
        old_length: number;
        new_length: number;
        screenplay: string;
      };
    }>(`/projects/${projectId}/screenplay`, { screenplay });
    return data;
  }

  /**
   * 获取风格模版列表
   * @param options 筛选选项
   */
  async getStyleTemplates(options?: {
    category?: string;
    builtin_only?: boolean;
    limit?: number;
  }): Promise<StyleTemplateListResponse> {
    const params: Record<string, any> = {};
    if (options?.category) params.category = options.category;
    if (options?.builtin_only) params.builtin_only = options.builtin_only;
    if (options?.limit) params.limit = options.limit;
    const { data } = await this.client.get<StyleTemplateListResponse>('/projects/style-templates', { params });
    return data;
  }

  /**
   * 应用风格模版到项目
   * @param projectId 项目 UUID
   * @param templateId 模版 ID
   */
  async applyStyleTemplate(projectId: string, templateId: number): Promise<ProjectStyleResponse> {
    const { data } = await this.client.post<ProjectStyleResponse>(
      `/projects/${projectId}/style/apply-template/${templateId}`
    );
    return data;
  }

  /**
   * 创建风格模板
   */
  async createStyleTemplate(data: {
    name: string;
    style_prompt: string;
    description?: string;
    preview_image_path?: string;
  }): Promise<{ success: boolean; message?: string; data?: { id: number } }> {
    const { data: res } = await this.client.post('/public-library/styles', data);
    return res;
  }

  /**
   * 更新风格模板
   */
  async updateStyleTemplate(
    styleId: number,
    data: {
      name?: string;
      style_prompt?: string;
      description?: string;
      preview_image_path?: string;
    }
  ): Promise<{ success: boolean; message?: string }> {
    const { data: res } = await this.client.put(`/public-library/styles/${styleId}`, data);
    return res;
  }

  /**
   * 删除风格模板
   */
  async deleteStyleTemplate(styleId: number): Promise<{ success: boolean; message?: string }> {
    const { data } = await this.client.delete(`/public-library/styles/${styleId}`);
    return data;
  }

  /**
   * 上传风格预览图
   */
  async uploadStylePreview(file: File): Promise<{ success: boolean; message?: string; image_path?: string }> {
    const formData = new FormData();
    formData.append('file', file);
    const { data } = await this.client.post('/public-library/styles/upload-preview', formData);
    return data;
  }

  /**
   * AI 生成风格预览图
   */
  async generateStylePreview(
    stylePrompt: string,
    previewPrompt?: string
  ): Promise<{ success: boolean; message?: string; image_url?: string; image_path?: string }> {
    const { data } = await this.client.post('/public-library/styles/generate-preview', {
      style_prompt: stylePrompt,
      preview_prompt: previewPrompt || '',
    });
    return data;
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
   * 流式运行小说分析（SSE）
   * 
   * 通过 SSE 流式返回分析进度和结果
   * 
   * @param projectId 项目 UUID
   * @param saveToDb 是否保存到数据库
   * @param callbacks 回调函数
   * @returns 用于取消请求的 AbortController
   */
  runNovelAnalysisStream(
    projectId: string,
    saveToDb: boolean,
    callbacks: {
      onPhaseStart?: (phase: string, message: string) => void;
      onProgress?: (phase: string, message: string, progress: number) => void;
      onLog?: (message: string) => void;
      onPhaseComplete?: (phase: string, result: Record<string, any>) => void;
      onRefresh?: (scope: string, message: string) => void;
      onToken?: (token: string) => void;
      onComplete?: (result: NovelAnalysisResult) => void;
      onError?: (error: string) => void;
    }
  ): AbortController {
    const abortController = new AbortController();

    // 改用 EventSource（GET SSE）：在浏览器/Electron 环境下比 fetch streaming 更稳定
    const params = new URLSearchParams({
      project_id: projectId,
      save_to_db: String(saveToDb),
    });

    const eventSource = new EventSource(`${API_BASE}/api/novel-analyzer/run/stream?${params.toString()}`);

    let isFinished = false;
    const close = () => {
      if (isFinished) return;
      isFinished = true;
      eventSource.close();
    };

    abortController.signal.addEventListener('abort', () => {
      close();
    });

    eventSource.onmessage = (e) => {
      if (abortController.signal.aborted || isFinished) return;

      try {
        const event = JSON.parse(e.data);
        const eventType = event.type;
        const eventData = event.data || {};

        switch (eventType) {
          case 'phase_start':
            callbacks.onPhaseStart?.(eventData.phase, eventData.message);
            break;
          case 'progress':
            callbacks.onProgress?.(eventData.phase, eventData.message, eventData.progress);
            break;
          case 'log':
            callbacks.onLog?.(eventData.message);
            break;
          case 'phase_complete':
            callbacks.onPhaseComplete?.(eventData.phase, eventData.result);
            break;
          case 'refresh':
            callbacks.onRefresh?.(eventData.scope, eventData.message);
            break;
          case 'token':
            callbacks.onToken?.(eventData.token);
            break;
          case 'complete':
            callbacks.onComplete?.(eventData as NovelAnalysisResult);
            close();
            break;
          case 'error':
            callbacks.onError?.(eventData.error || '分析失败');
            close();
            break;
        }
      } catch {
        // 忽略解析错误
      }
    };

    eventSource.onerror = () => {
      // EventSource 在断开/重连等场景会触发 onerror，不要立即报错
      if (abortController.signal.aborted || isFinished) return;
      if (eventSource.readyState === EventSource.CLOSED) {
        callbacks.onError?.('连接已关闭');
        close();
      }
    };

    return abortController;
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
   * 获取可用的图像生成模型列表
   */
  async getImageModels(): Promise<ImageModelsListResponse> {
    const { data } = await this.client.get<ImageModelsListResponse>('/analysis/image-models');
    return data;
  }

  /**
   * 生成角色图片（统一素材中心接口）
   * 
   * @param analysisId 分析任务 ID
   * @param characterId 角色 ID
   * @param request 生成请求参数（prompt, size, model 等）
   * @returns 生成响应
   */
  async generateCharacterImage(
    analysisId: string,
    characterId: number,
    request: CharacterImageGenerateRequest = {}
  ): Promise<{ success: boolean; message: string; task_id?: string; image_url?: string; image_path?: string }> {
    const { data } = await this.client.post(
      `/assets/images/character`,
      {
        character_id: characterId,
        prompt: request.prompt || 'Character portrait, high quality, detailed, anime style',
        model: request.model || 'seedream-5.0',
        size: request.size || '2K',
        aspect_ratio: request.aspect_ratio || '3:4',
        view_type: request.view_type || 'front',
        style_prompt: request.style_prompt || '',
        sync: request.sync ?? true,  // 默认同步执行
        priority: 5,
      },
      {
        timeout: 180000,  // 3 分钟超时
        params: { analysis_id: analysisId }
      }
    );

    // 处理同步模式返回
    if (request.sync !== false && data.urls?.length > 0) {
      return {
        success: data.success,
        message: data.message || '生成成功',
        image_url: data.urls[0],
        image_path: data.files?.[0],
      };
    }

    // 异步模式返回 task_id
    return {
      success: data.success,
      message: data.message,
      task_id: data.task_id,
      image_url: data.urls?.[0],
      image_path: data.files?.[0],
    };
  }

  /**
   * 生成场景图片（统一素材中心接口）
   * 
   * @param analysisId 分析任务 ID
   * @param sceneId 场景 ID
   * @param request 生成请求参数（prompt, size, aspect_ratio, model 等）
   * @returns 生成响应
   */
  async generateSceneImage(
    analysisId: string,
    sceneId: number,
    request: SceneImageGenerateRequest = {}
  ): Promise<{ success: boolean; message: string; task_id?: string; image_url?: string; image_path?: string }> {
    const { data } = await this.client.post(
      `/assets/images/scene`,
      {
        scene_id: sceneId,
        prompt: request.prompt || 'Scene background, high quality, detailed, cinematic lighting',
        model: request.model || 'seedream-5.0',
        size: request.size || '2K',
        aspect_ratio: request.aspect_ratio || '16:9',
        time_of_day: request.time_of_day || '',
        weather: request.weather || '',
        sync: request.sync ?? true,  // 默认同步执行
        priority: 5,
      },
      {
        timeout: 180000,  // 3 分钟超时
        params: { analysis_id: analysisId }
      }
    );

    // 处理同步模式返回
    if (request.sync !== false && data.urls?.length > 0) {
      return {
        success: data.success,
        message: data.message || '生成成功',
        image_url: data.urls[0],
        image_path: data.files?.[0],
      };
    }

    // 异步模式返回 task_id
    return {
      success: data.success,
      message: data.message,
      task_id: data.task_id,
      image_url: data.urls?.[0],
      image_path: data.files?.[0],
    };
  }

  /**
   * 获取场景多角度图片
   * 
   * @param analysisId 分析任务 ID
   * @param sceneId 场景 ID
   * @returns 场景多角度图片响应（主图 + 3张角度图）
   */
  async getSceneAngleImages(
    analysisId: string,
    sceneId: number
  ): Promise<SceneAngleImagesResponse> {
    const { data } = await this.client.get<SceneAngleImagesResponse>(
      `/assets/images/scene/${sceneId}/angles`,
      { params: { analysis_id: analysisId } }
    );
    return data;
  }

  /**
   * 更新角色信息
   * 
   * @param analysisId 分析任务 ID
   * @param characterId 角色 ID
   * @param request 更新请求（name, prompt）
   * @returns 更新响应
   */
  async updateCharacterInfo(analysisId: string, characterId: number, request: CharacterInfoUpdateRequest): Promise<CharacterInfoUpdateResponse> {
    const { data } = await this.client.put<CharacterInfoUpdateResponse>(`/analysis/${analysisId}/characters/${characterId}`, request);
    return data;
  }

  /**
   * 上传角色图片
   * 
   * @param analysisId 分析任务 ID
   * @param characterId 角色 ID
   * @param file 图片文件
   * @returns 上传响应
   */
  async uploadCharacterImage(analysisId: string, characterId: number, file: File): Promise<CharacterImageUploadResponse> {
    const formData = new FormData();
    formData.append('file', file);

    const { data } = await this.client.post<CharacterImageUploadResponse>(
      `/analysis/${analysisId}/characters/${characterId}/upload-image`,
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
        timeout: 60000, // 60秒超时
      }
    );
    return data;
  }

  /**
   * 创建角色
   * 
   * @param analysisId 分析任务 ID
   * @param request 创建请求（name, gender, age_group, prompt 等）
   * @returns 创建响应
   */
  async createCharacter(analysisId: string, request: CharacterCreateRequest): Promise<CharacterCreateResponse> {
    const { data } = await this.client.post<CharacterCreateResponse>(`/analysis/${analysisId}/characters`, request);
    return data;
  }

  /**
   * 删除角色
   * 
   * @param analysisId 分析任务 ID
   * @param characterId 角色 ID
   * @returns 删除响应
   */
  async deleteCharacter(analysisId: string, characterId: number): Promise<CharacterDeleteResponse> {
    const { data } = await this.client.delete<CharacterDeleteResponse>(`/characters/${characterId}`);
    return data;
  }

  // ========== 角色图片历史 ==========

  /**
   * 获取角色图片历史版本列表
   * 
   * @param analysisId 分析任务 ID
   * @param characterId 角色 ID
   * @param category 可选的图片类别过滤（portrait/full_body等）
   * @returns 图片历史响应
   */
  async getCharacterImageHistory(
    analysisId: string,
    characterId: number,
    category?: string
  ): Promise<CharacterImageHistoryResponse> {
    const params = category ? { category } : {};
    const { data } = await this.client.get<CharacterImageHistoryResponse>(
      `/analysis/${analysisId}/characters/${characterId}/image-history`,
      { params }
    );
    return data;
  }

  /**
   * 设置角色图片版本为当前
   * 
   * @param analysisId 分析任务 ID
   * @param characterId 角色 ID
   * @param assetId 素材 ID
   * @returns 设置响应
   */
  async setCharacterImageVersion(
    analysisId: string,
    characterId: number,
    assetId: string
  ): Promise<SetCurrentVersionResponse> {
    const { data } = await this.client.post<SetCurrentVersionResponse>(
      `/analysis/${analysisId}/characters/${characterId}/image-history/${assetId}/set-current`
    );
    return data;
  }

  /**
   * 删除角色图片版本
   * 
   * @param analysisId 分析任务 ID
   * @param characterId 角色 ID
   * @param assetId 素材 ID
   * @param deleteFile 是否同时删除文件
   * @returns 删除响应
   */
  async deleteCharacterImageVersion(
    analysisId: string,
    characterId: number,
    assetId: string,
    deleteFile: boolean = false
  ): Promise<DeleteVersionResponse> {
    const { data } = await this.client.delete<DeleteVersionResponse>(
      `/analysis/${analysisId}/characters/${characterId}/image-history/${assetId}`,
      { params: { delete_file: deleteFile } }
    );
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

  /**
   * 更新分镜头信息
   * 
   * @param analysisId 分析任务 ID (API 不需要，但保留参数兼容性)
   * @param shotId 镜头 ID
   * @param request 更新请求（景别、角度、运动、描述、提示词、角色、对白等）
   * @returns 更新响应
   */
  async updateShot(analysisId: string, shotId: number, request: ShotUpdateRequest): Promise<ShotUpdateResponse> {
    const { data } = await this.client.put<ShotUpdateResponse>(
      `/shots/${shotId}`,
      request
    );
    return data;
  }

  /**
   * 删除分镜头
   * 
   * @param analysisId 分析任务 ID (API 不需要，但保留参数兼容性)
   * @param shotId 镜头 ID
   * @returns 删除响应
   */
  async deleteShot(analysisId: string, shotId: number): Promise<ShotDeleteResponse> {
    const { data } = await this.client.delete<ShotDeleteResponse>(
      `/shots/${shotId}`
    );
    return data;
  }

  /**
   * 添加分镜头
   * 
   * @param analysisId 分析任务 ID
   * @param sceneId 场景 ID
   * @param request 创建请求
   * @returns 创建响应
   */
  async createShot(analysisId: string, sceneId: number, request: ShotCreateRequest): Promise<ShotCreateResponse> {
    const { data } = await this.client.post<ShotCreateResponse>(
      `/projects/${analysisId}/scenes/${sceneId}/shots`,
      request
    );
    return data;
  }

  /**
   * 插入分镜头
   * 
   * @param analysisId 分析任务 ID
   * @param sceneId 场景 ID
   * @param afterShotNumber 在此分镜序号后插入
   * @param request 创建请求参数（可选 shot_type 等）
   * @returns 创建响应
   */
  async insertShot(
    analysisId: string,
    sceneId: number,
    afterShotNumber: number,
    request?: Partial<ShotCreateRequest>
  ): Promise<ShotCreateResponse> {
    const params = new URLSearchParams();
    params.append('after_shot_number', afterShotNumber.toString());
    if (request?.shot_type) params.append('shot_type', request.shot_type);
    if (request?.camera_angle) params.append('camera_angle', request.camera_angle);
    if (request?.action_description) params.append('action_description', request.action_description);

    const { data } = await this.client.post<ShotCreateResponse>(
      `/projects/${analysisId}/scenes/${sceneId}/shots/insert?${params.toString()}`
    );
    return data;
  }

  /**
   * 生成单个分镜头图片（统一素材中心接口）
   * 
   * @param analysisId 分析任务 ID
   * @param shotId 镜头 ID
   * @param request 生成请求参数（prompt, size, aspect_ratio, model 等）
   * @returns 生成响应
   */
  async generateShotImage(
    analysisId: string,
    shotId: number,
    request: ShotImageGenerateRequest = {}
  ): Promise<ShotImageGenerateResponse> {
    const { data } = await this.client.post(
      `/assets/images/shot`,
      {
        shot_id: shotId,
        prompt: request.prompt || 'Cinematic shot, high quality, detailed composition',
        model: request.model || 'seedream-5.0',
        size: request.size || '2K',
        aspect_ratio: request.aspect_ratio || '16:9',
        camera_angle: request.camera_angle || '',
        sync: request.sync ?? true,  // 默认同步执行
        priority: 5,
      },
      {
        timeout: 180000,  // 3 分钟超时
        params: { analysis_id: analysisId }
      }
    );

    // 处理同步模式返回
    if (request.sync !== false && data.urls?.length > 0) {
      return {
        success: data.success,
        message: data.message || '生成成功',
        shot_id: shotId,
        image_url: data.urls[0],
        image_path: data.files?.[0],
      };
    }

    // 异步模式返回 task_id
    return {
      success: data.success,
      message: data.message,
      shot_id: shotId,
      image_url: data.urls?.[0],
      image_path: data.files?.[0],
      error: data.success ? undefined : data.message,
    };
  }

  // ========== 图片生成会话 ==========

  /**
   * 启动图片生成会话
   */
  async startImageGenSession(request: ImageGenStartSessionRequest): Promise<ImageGenSessionResponse> {
    const { data } = await this.client.post<ImageGenSessionResponse>('/image-gen/sessions', request);
    return data;
  }

  /**
   * 发送对话消息
   * 图片生成可能需要较长时间，设置 5 分钟超时
   */
  async sendImageGenChat(request: ImageGenChatRequest): Promise<ImageGenChatResponse> {
    const { data } = await this.client.post<ImageGenChatResponse>('/image-gen/chat', request, {
      timeout: 300000,  // 5 分钟超时
    });
    return data;
  }

  /**
   * 获取对话历史
   */
  async getImageGenHistory(sessionId: string, limit: number = 50): Promise<ImageGenConversationHistoryResponse> {
    const { data } = await this.client.get<ImageGenConversationHistoryResponse>(
      `/image-gen/sessions/${sessionId}/history`,
      { params: { limit } }
    );
    return data;
  }

  // ========== 镜头图片历史 ==========

  /**
   * 获取镜头图片历史
   */
  async getShotImageHistory(analysisId: string, shotId: number): Promise<ShotImageHistoryResponse> {
    const { data } = await this.client.get<ShotImageHistoryResponse>(
      `/analysis/${analysisId}/shots/${shotId}/history`
    );
    return data;
  }

  /**
   * 获取指定版本详情
   */
  async getShotImageVersion(analysisId: string, shotId: number, version: number): Promise<ShotImageVersionDetailResponse> {
    const { data } = await this.client.get<ShotImageVersionDetailResponse>(
      `/analysis/${analysisId}/shots/${shotId}/history/${version}`
    );
    return data;
  }

  /**
   * 设置当前版本
   */
  async setCurrentVersion(analysisId: string, shotId: number, version: number): Promise<VersionOperationResponse> {
    const { data } = await this.client.post<VersionOperationResponse>(
      `/analysis/${analysisId}/shots/${shotId}/history/${version}/set-current`
    );
    return data;
  }

  /**
   * 删除指定版本
   */
  async deleteShotVersion(analysisId: string, shotId: number, version: number): Promise<VersionOperationResponse> {
    const { data } = await this.client.delete<VersionOperationResponse>(
      `/analysis/${analysisId}/shots/${shotId}/history/${version}`
    );
    return data;
  }

  // ========== 批量分镜头图片生成 ==========

  /**
   * 批量生成分镜头图片（统一素材中心接口，异步任务模式）
   * 
   * 创建后台任务，立即返回批次ID，通过 SSE 订阅进度
   * 
   * @param analysisId 分析任务 ID
   * @param request 批量生成请求参数
   * @returns 批次创建响应，包含 batch_id
   */
  async batchGenerateShotImages(
    analysisId: string,
    request: BatchShotImageGenerateRequest = {}
  ): Promise<BatchShotImageTaskResponse> {
    const { data } = await this.client.post<BatchShotImageTaskResponse>(
      `/assets/images/shots/batch`,
      {
        shot_ids: request.shot_ids || [],
        scene_ids: request.scene_ids || [],
        pending_only: request.pending_only ?? true,
        model: request.model || 'seedream-5.0',
        size: request.size || '2K',
        aspect_ratio: request.aspect_ratio || '16:9',
        priority: 5,
        concurrency: request.concurrency || 3,
      },
      {
        params: { analysis_id: analysisId }
      }
    );

    // 兼容新返回格式
    return {
      success: data.success,
      message: data.message,
      task_id: data.batch_id || data.task_id,  // 优先使用 batch_id
      total: data.total_count || data.total || 0,
      analysis_id: analysisId,
    };
  }

  /**
   * 订阅批量分镜图片生成进度（SSE）
   * 
   * @param taskId 任务 ID
   * @param callbacks 回调函数
   * @returns EventSource 实例，用于关闭订阅
   */
  subscribeBatchShotImageProgress(
    taskId: string,
    callbacks: {
      onProgress: (data: { progress: number; current_step: string; completed?: number; total?: number }) => void;
      onShotCompleted: (data: {
        shot_id: number;
        scene_id?: number;
        shot_number?: number;
        image_url?: string;
        image_path?: string;
        success: boolean;
      }) => void;
      onComplete: (result: { total: number; success_count: number; failed_count: number }) => void;
      onError: (error: string) => void;
    }
  ): EventSource {
    const eventSource = new EventSource(`${API_BASE}/api/tasks/${taskId}/stream`);

    eventSource.addEventListener('status', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
        });
      } catch { }
    });

    eventSource.addEventListener('progress', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
        });
      } catch { }
    });

    // 单个镜头完成事件
    eventSource.addEventListener('shot_completed', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onShotCompleted({
          shot_id: data.shot_id,
          scene_id: data.scene_id,
          shot_number: data.shot_number,
          image_url: data.image_url,
          image_path: data.image_path,
          success: data.success,
        });
      } catch { }
    });

    eventSource.addEventListener('completed', (e) => {
      try {
        const data = JSON.parse(e.data);
        const result = data.result || {};
        callbacks.onComplete({
          total: result.total || 0,
          success_count: result.success_count || 0,
          failed_count: result.failed_count || 0,
        });
      } catch { }
      eventSource.close();
    });

    eventSource.addEventListener('failed', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onError(data.error || '批量生成失败');
      } catch {
        callbacks.onError('批量生成失败');
      }
      eventSource.close();
    });

    eventSource.onerror = () => {
      callbacks.onError('连接中断');
      eventSource.close();
    };

    return eventSource;
  }

  // ========== 批量角色图片生成 ==========

  /**
   * 批量生成角色图片（统一素材中心接口，异步任务模式）
   * 
   * 创建后台任务，立即返回批次ID，通过 SSE 订阅进度
   * 
   * @param analysisId 分析任务 ID
   * @param request 批量生成请求参数
   * @returns 批次创建响应，包含 batch_id
   */
  async batchGenerateCharacterImages(
    analysisId: string,
    request: BatchCharacterImageGenerateRequest = {}
  ): Promise<BatchCharacterImageTaskResponse> {
    const { data } = await this.client.post<BatchCharacterImageTaskResponse>(
      `/assets/images/characters/batch`,
      {
        character_ids: request.character_ids || [],
        pending_only: request.pending_only ?? true,
        view_type: 'front',
        model: request.model || 'seedream-5.0',
        size: request.size || '2K',
        aspect_ratio: '3:4',
        priority: 5,
        concurrency: request.concurrency || 3,
      },
      {
        params: { analysis_id: analysisId }
      }
    );

    // 兼容新返回格式
    return {
      success: data.success,
      message: data.message,
      task_id: data.batch_id || data.task_id,  // 优先使用 batch_id
      total: data.total_count || data.total || 0,
      analysis_id: analysisId,
    };
  }

  /**
   * 订阅批量角色图片生成进度（SSE）
   * 
   * @param taskId 任务 ID
   * @param callbacks 回调函数
   * @returns EventSource 实例，用于关闭订阅
   */
  subscribeBatchCharacterImageProgress(
    taskId: string,
    callbacks: {
      onProgress: (data: { progress: number; current_step: string }) => void;
      onCharacterCompleted: (data: {
        character_id: number;
        character_name?: string;
        image_url?: string;
        image_path?: string;
        success: boolean;
      }) => void;
      onComplete: (result: { total: number; success_count: number; failed_count: number }) => void;
      onError: (error: string) => void;
    }
  ): EventSource {
    const eventSource = new EventSource(`${API_BASE}/api/tasks/${taskId}/stream`);

    eventSource.addEventListener('status', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
        });
      } catch { }
    });

    eventSource.addEventListener('progress', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
        });
      } catch { }
    });

    // 单个角色完成事件
    eventSource.addEventListener('character_completed', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onCharacterCompleted({
          character_id: data.character_id,
          character_name: data.character_name,
          image_url: data.image_url,
          image_path: data.image_path,
          success: data.success,
        });
      } catch { }
    });

    eventSource.addEventListener('completed', (e) => {
      try {
        const data = JSON.parse(e.data);
        const result = data.result || {};
        callbacks.onComplete({
          total: result.total || 0,
          success_count: result.success_count || 0,
          failed_count: result.failed_count || 0,
        });
      } catch { }
      eventSource.close();
    });

    eventSource.addEventListener('failed', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onError(data.error || '批量生成失败');
      } catch {
        callbacks.onError('批量生成失败');
      }
      eventSource.close();
    });

    eventSource.onerror = () => {
      callbacks.onError('连接中断');
      eventSource.close();
    };

    return eventSource;
  }

  // ========== 批量场景图片生成 ==========

  /**
   * 批量生成场景图片（统一素材中心接口，异步任务模式）
   * 
   * 创建后台任务，立即返回批次ID，通过 SSE 订阅进度
   * 
   * @param analysisId 分析任务 ID
   * @param request 批量生成请求参数
   * @returns 批次创建响应，包含 batch_id
   */
  async batchGenerateSceneImages(
    analysisId: string,
    request: BatchSceneImageGenerateRequest = {}
  ): Promise<BatchSceneImageTaskResponse> {
    const { data } = await this.client.post<BatchSceneImageTaskResponse>(
      `/assets/images/scenes/batch`,
      {
        scene_ids: request.scene_ids || [],
        batch_type: request.batch_type || 'main_pending',
        model: request.model || 'seedream-5.0',
        size: request.size || '2K',
        aspect_ratio: request.aspect_ratio || '16:9',
        priority: 5,
        concurrency: request.concurrency || 3,
      },
      {
        params: { analysis_id: analysisId }
      }
    );

    // 兼容新返回格式
    return {
      success: data.success,
      message: data.message,
      task_id: data.batch_id || data.task_id,  // 优先使用 batch_id
      total: data.total_count || data.total || 0,
      analysis_id: analysisId,
    };
  }

  /**
   * 订阅批量场景图片生成进度（SSE）
   * 
   * @param taskId 任务 ID
   * @param callbacks 回调函数
   * @returns EventSource 实例，用于关闭订阅
   */
  subscribeBatchSceneImageProgress(
    taskId: string,
    callbacks: {
      onProgress: (data: { progress: number; current_step: string }) => void;
      onSceneCompleted: (data: {
        scene_id: number;
        image_url?: string;
        image_path?: string;
        success: boolean;
      }) => void;
      onComplete: (result: { total: number; success_count: number; failed_count: number }) => void;
      onError: (error: string) => void;
    }
  ): EventSource {
    const eventSource = new EventSource(`${API_BASE}/api/tasks/${taskId}/stream`);

    eventSource.addEventListener('status', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
        });
      } catch { }
    });

    eventSource.addEventListener('progress', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
        });
      } catch { }
    });

    // 单个场景完成事件
    eventSource.addEventListener('scene_completed', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onSceneCompleted({
          scene_id: data.scene_id,
          image_url: data.image_url,
          image_path: data.image_path,
          success: data.success,
        });
      } catch { }
    });

    eventSource.addEventListener('completed', (e) => {
      try {
        const data = JSON.parse(e.data);
        const result = data.result || {};
        callbacks.onComplete({
          total: result.total || 0,
          success_count: result.success_count || 0,
          failed_count: result.failed_count || 0,
        });
      } catch { }
      eventSource.close();
    });

    eventSource.addEventListener('failed', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onError(data.error || '批量生成失败');
      } catch {
        callbacks.onError('批量生成失败');
      }
      eventSource.close();
    });

    eventSource.onerror = () => {
      callbacks.onError('连接中断');
      eventSource.close();
    };

    return eventSource;
  }

  // ========== 批量道具图片生成 ==========

  /**
   * 生成单个道具图片（统一素材中心接口）
   * 
   * @param analysisId 分析任务 ID
   * @param propId 道具 ID
   * @param request 生成请求参数（prompt, size, aspect_ratio, model 等）
   * @returns 生成响应
   */
  async generatePropImage(
    analysisId: string,
    propId: number,
    request: PropImageGenerateRequest = {}
  ): Promise<{ success: boolean; message: string; task_id?: string; image_url?: string; image_path?: string }> {
    const { data } = await this.client.post(
      `/assets/images/prop`,
      {
        prop_id: propId,
        prompt: request.prompt || 'Prop item, high quality, detailed, clean background',
        model: request.model || 'seedream-5.0',
        size: request.size || '2K',
        aspect_ratio: request.aspect_ratio || '1:1',
        view_type: request.view_type || 'front',
        sync: request.sync ?? true,  // 默认同步执行
        priority: 5,
      },
      {
        timeout: 180000,  // 3 分钟超时
        params: { analysis_id: analysisId }
      }
    );

    // 处理同步模式返回
    if (request.sync !== false && data.urls?.length > 0) {
      return {
        success: data.success,
        message: data.message || '生成成功',
        image_url: data.urls[0],
        image_path: data.files?.[0],
      };
    }

    // 异步模式返回 task_id
    return {
      success: data.success,
      message: data.message,
      task_id: data.task_id,
      image_url: data.urls?.[0],
      image_path: data.files?.[0],
    };
  }

  /**
   * 批量生成道具图片（统一素材中心接口，异步任务模式）
   * 
   * 创建后台任务，立即返回批次ID，通过 SSE 订阅进度
   * 
   * @param analysisId 分析任务 ID
   * @param request 批量生成请求参数
   * @returns 批次创建响应，包含 batch_id
   */
  async batchGeneratePropImages(
    analysisId: string,
    request: BatchPropImageGenerateRequest = {}
  ): Promise<BatchPropImageTaskResponse> {
    const { data } = await this.client.post<BatchPropImageTaskResponse>(
      `/assets/images/props/batch`,
      {
        prop_ids: request.prop_ids || [],
        pending_only: request.pending_only ?? true,
        model: request.model || 'seedream-5.0',
        size: request.size || '2K',
        aspect_ratio: request.aspect_ratio || '1:1',
        priority: 5,
        concurrency: request.concurrency || 3,
      },
      {
        params: { analysis_id: analysisId }
      }
    );

    // 兼容新返回格式
    return {
      success: data.success,
      message: data.message,
      task_id: data.batch_id || data.task_id,  // 优先使用 batch_id
      total: data.total_count || data.total || 0,
      analysis_id: analysisId,
    };
  }

  /**
   * 订阅批量道具图片生成进度（SSE）
   * 
   * @param taskId 任务 ID
   * @param callbacks 回调函数
   * @returns EventSource 实例，用于关闭订阅
   */
  subscribeBatchPropImageProgress(
    taskId: string,
    callbacks: {
      onProgress: (data: { progress: number; current_step: string }) => void;
      onPropCompleted: (data: {
        prop_id: number;
        prop_name?: string;
        image_url?: string;
        image_path?: string;
        success: boolean;
      }) => void;
      onComplete: (result: { total: number; success_count: number; failed_count: number }) => void;
      onError: (error: string) => void;
    }
  ): EventSource {
    const eventSource = new EventSource(`${API_BASE}/api/tasks/${taskId}/stream`);

    eventSource.addEventListener('status', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
        });
      } catch { }
    });

    eventSource.addEventListener('progress', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
        });
      } catch { }
    });

    // 单个道具完成事件
    eventSource.addEventListener('prop_completed', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onPropCompleted({
          prop_id: data.prop_id,
          prop_name: data.prop_name,
          image_url: data.image_url,
          image_path: data.image_path,
          success: data.success,
        });
      } catch { }
    });

    eventSource.addEventListener('completed', (e) => {
      try {
        const data = JSON.parse(e.data);
        const result = data.result || {};
        callbacks.onComplete({
          total: result.total || 0,
          success_count: result.success_count || 0,
          failed_count: result.failed_count || 0,
        });
      } catch { }
      eventSource.close();
    });

    eventSource.addEventListener('failed', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onError(data.error || '批量生成失败');
      } catch {
        callbacks.onError('批量生成失败');
      }
      eventSource.close();
    });

    eventSource.onerror = () => {
      callbacks.onError('连接中断');
      eventSource.close();
    };

    return eventSource;
  }

  // ========== 素材任务查询 ==========

  /**
   * 获取素材任务状态
   * 
   * @param taskId 任务 ID
   * @returns 任务状态详情
   */
  async getAssetTaskStatus(taskId: string): Promise<AssetTaskStatusResponse> {
    const { data } = await this.client.get<AssetTaskStatusResponse>(`/assets/tasks/${taskId}`);
    return data;
  }

  /**
   * 获取批次进度
   * 
   * @param batchId 批次 ID
   * @returns 批次进度详情
   */
  async getBatchProgress(batchId: string): Promise<BatchProgressResponse> {
    const { data } = await this.client.get<BatchProgressResponse>(`/assets/batches/${batchId}/progress`);
    return data;
  }

  /**
   * 订阅素材任务进度（SSE）
   * 
   * 通用的任务进度订阅方法，支持所有类型的素材生成任务
   * 
   * @param batchId 批次 ID
   * @param callbacks 回调函数
   * @returns EventSource 实例，用于关闭订阅
   */
  subscribeAssetTaskProgress(
    batchId: string,
    callbacks: {
      onProgress: (data: { progress: number; current_step: string; status?: string }) => void;
      onItemCompleted: (data: { entity_type: string; entity_id: number; success: boolean; image_url?: string; image_path?: string }) => void;
      onComplete: (result: { total: number; success_count: number; failed_count: number }) => void;
      onError: (error: string) => void;
    }
  ): EventSource {
    // 使用 batch_id 订阅批次进度
    const eventSource = new EventSource(`${API_BASE}/api/assets/tasks/stream?batch_id=${batchId}`);

    let isFinished = false;

    eventSource.addEventListener('status', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
          status: data.status,
        });
      } catch { }
    });

    eventSource.addEventListener('progress', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
          status: data.status,
        });
      } catch { }
    });

    // 通用的单项完成事件
    eventSource.addEventListener('item_completed', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onItemCompleted({
          entity_type: data.entity_type,
          entity_id: data.entity_id,
          success: data.success,
          image_url: data.image_url,
          image_path: data.image_path,
        });
      } catch { }
    });

    eventSource.addEventListener('completed', (e) => {
      isFinished = true;
      try {
        const data = JSON.parse(e.data);
        const result = data.result || {};
        callbacks.onComplete({
          total: result.total || 0,
          success_count: result.success_count || 0,
          failed_count: result.failed_count || 0,
        });
      } catch { }
      eventSource.close();
    });

    eventSource.addEventListener('failed', (e) => {
      isFinished = true;
      try {
        const data = JSON.parse(e.data);
        callbacks.onError(data.error || '任务失败');
      } catch {
        callbacks.onError('任务失败');
      }
      eventSource.close();
    });

    eventSource.onerror = () => {
      if (!isFinished) {
        callbacks.onError('连接中断');
      }
      eventSource.close();
    };

    return eventSource;
  }

  /**
   * 获取 Worker 状态
   * 
   * @returns Worker 状态信息
   */
  async getAssetWorkerStatus(): Promise<AssetWorkerStatusResponse> {
    const { data } = await this.client.get<AssetWorkerStatusResponse>(`/assets/worker/status`);
    return data;
  }

  // ========== 实体历史图片（通用接口） ==========

  /**
   * 获取实体的历史图片列表（通用方法）
   * 
   * 支持角色、场景、道具、分镜四种实体类型
   * 
   * @param analysisId 项目 UUID
   * @param entityType 实体类型: character/scene/prop/shot
   * @param entityId 实体 ID
   * @param options 可选参数
   * @returns 历史图片列表
   */
  async getEntityImageHistory(
    analysisId: string,
    entityType: 'character' | 'scene' | 'prop' | 'shot',
    entityId: number,
    options?: {
      view_type?: string;
      status?: 'pending' | 'generating' | 'completed' | 'failed';
      limit?: number;
    }
  ): Promise<EntityImageHistoryResponse> {
    const { data } = await this.client.get<EntityImageHistoryResponse>(
      `/assets/images/${entityType}/${entityId}/history`,
      {
        params: {
          analysis_id: analysisId,
          ...options,
        },
      }
    );
    return data;
  }

  /**
   * 设置某个历史图片为当前版本
   * 
   * @param analysisId 项目 UUID
   * @param entityType 实体类型: character/scene/prop/shot
   * @param entityId 实体 ID
   * @param assetId 要设为当前版本的素材 ID
   * @returns 设置结果
   */
  async setEntityImageCurrent(
    analysisId: string,
    entityType: 'character' | 'scene' | 'prop' | 'shot',
    entityId: number,
    assetId: string
  ): Promise<SetCurrentAssetResponse> {
    const { data } = await this.client.post<SetCurrentAssetResponse>(
      `/assets/images/${entityType}/${entityId}/set-current`,
      { asset_id: assetId },
      {
        params: { analysis_id: analysisId },
      }
    );
    return data;
  }

  /**
   * 设置实体的当前素材版本（通用，支持图片和视频）
   * 
   * @param analysisId 分析任务 ID（项目 ID）
   * @param entityType 实体类型
   * @param entityId 实体 ID
   * @param assetId 素材 ID
   * @param assetType 素材类型: image/video
   */
  async setEntityAssetCurrent(
    analysisId: string,
    entityType: 'character' | 'scene' | 'prop' | 'shot',
    entityId: number,
    assetId: string,
    assetType: 'image' | 'video'
  ): Promise<SetCurrentAssetResponse> {
    const { data } = await this.client.post<SetCurrentAssetResponse>(
      `/assets/${entityType}/${entityId}/set-current`,
      { asset_id: assetId, asset_type: assetType },
      {
        params: { analysis_id: analysisId },
      }
    );
    return data;
  }

  /**
   * 上传本地文件到版本列表（Web 环境，需要上传文件内容）
   * 
   * @deprecated 桌面应用请使用 addLocalAsset 方法
   */
  async uploadAsset(
    analysisId: string,
    entityType: 'character' | 'scene' | 'prop' | 'shot',
    entityId: number,
    file: File,
    assetType: 'image' | 'video',
    setAsCurrent: boolean = false
  ): Promise<{
    success: boolean;
    asset_id?: string;
    file_path?: string;
    file_url?: string;
    is_current?: boolean;
    message?: string;
  }> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('analysis_id', analysisId);
    formData.append('entity_type', entityType);
    formData.append('entity_id', String(entityId));
    formData.append('asset_type', assetType);
    formData.append('set_as_current', String(setAsCurrent));

    const { data } = await this.client.post('/assets/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      timeout: 120000,
    });
    return data;
  }

  /**
   * 添加本地文件到版本列表（桌面应用专用，直接使用文件路径）
   * 
   * @param analysisId 项目 ID
   * @param entityType 实体类型
   * @param entityId 实体 ID
   * @param filePath 本地文件的绝对路径
   * @param assetType 素材类型: image/video
   * @param setAsCurrent 是否设为当前版本
   * @returns 添加响应
   */
  async addLocalAsset(
    analysisId: string,
    entityType: 'character' | 'scene' | 'prop' | 'shot',
    entityId: number,
    filePath: string,
    assetType: 'image' | 'video',
    setAsCurrent: boolean = false
  ): Promise<{
    success: boolean;
    asset_id?: string;
    file_path?: string;
    file_url?: string;
    is_current?: boolean;
    message?: string;
  }> {
    const { data } = await this.client.post(
      '/assets/add-local',
      {
        file_path: filePath,
        entity_type: entityType,
        entity_id: entityId,
        asset_type: assetType,
        set_as_current: setAsCurrent,
      },
      {
        params: { analysis_id: analysisId },
      }
    );
    return data;
  }

  // ========== 角色库 ==========

  /**
   * 获取角色库列表
   */
  async getCharacterLibrary(params: {
    page?: number;
    page_size?: number;
    search?: string;
    project_id?: number;
    gender?: string;
    character_type?: string;
    has_image?: boolean;
  } = {}): Promise<CharacterLibraryListResponse> {
    const { data } = await this.client.get<CharacterLibraryListResponse>('/character-library', {
      params,
    });
    return data;
  }

  /**
   * 发布角色到公共库
   */
  async publishCharacterToPublic(projectId: string, characterId: number, tags: string): Promise<{ success: boolean; message: string; new_id?: number }> {
    const { data } = await this.client.post(`/projects/${projectId}/characters/${characterId}/publish`, { tags });
    return data;
  }

  /**
   * 发布道具到公共库
   */
  async publishPropToPublic(projectId: string, propId: number, tags: string): Promise<{ success: boolean; message: string; new_id?: number }> {
    const { data } = await this.client.post(`/projects/${projectId}/props/${propId}/publish`, { tags });
    return data;
  }

  /**
   * 获取角色库统计信息
   */
  async getCharacterLibraryStats(): Promise<CharacterLibraryStatsResponse> {
    const { data } = await this.client.get<CharacterLibraryStatsResponse>('/character-library/stats');
    return data;
  }

  /**
   * 获取有角色的项目列表
   */
  async getCharacterLibraryProjects(): Promise<CharacterLibraryProjectsResponse> {
    const { data } = await this.client.get<CharacterLibraryProjectsResponse>('/character-library/projects');
    return data;
  }

  /**
   * 批量导入角色到指定项目
   * 
   * @param analysisUuid 目标项目的UUID
   * @param characterIds 要导入的角色ID列表
   * @returns 导入结果
   */
  async batchImportCharacters(
    analysisUuid: string,
    characterIds: number[]
  ): Promise<BatchImportCharactersResponse> {
    const request: BatchImportCharactersRequest = {
      analysis_uuid: analysisUuid,
      character_ids: characterIds,
    };
    const { data } = await this.client.post<BatchImportCharactersResponse>(
      '/character-library/batch-import',
      request
    );
    return data;
  }

  /**
   * 从角色库删除角色
   * 
   * @param characterId 角色ID
   * @returns 删除结果
   */
  async deleteCharacterFromLibrary(characterId: number): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/character-library/${characterId}`);
    return data;
  }

  // ========== 公共资源库（角色） ==========

  /**
   * 获取公共角色库列表
   */
  async getPublicCharacterLibrary(params: {
    page?: number;
    page_size?: number;
    search?: string;
    category?: string;
    gender?: string;
    tags?: string;
    builtin_only?: boolean;
  } = {}): Promise<PublicCharacterListResponse> {
    const { data } = await this.client.get<PublicCharacterListResponse>('/public-library/characters', {
      params,
    });
    return data;
  }

  /**
   * 获取公共角色详情
   */
  async getPublicCharacterDetail(characterId: number): Promise<ResourceDetailResponse> {
    const { data } = await this.client.get<ResourceDetailResponse>(`/public-library/characters/${characterId}`);
    return data;
  }

  /**
   * 从公共库导入角色到项目
   * 
   * @param projectId 目标项目的UUID
   * @param publicCharacterId 公共库角色ID
   * @returns 导入结果
   */
  async importCharacterFromPublic(
    projectId: string,
    publicCharacterId: number
  ): Promise<{ success: boolean; message: string; new_id?: number }> {
    const { data } = await this.client.post(`/projects/${projectId}/characters/import-from-public`, {
      public_id: publicCharacterId
    });
    return data;
  }

  /**
   * 删除公共角色
   * 
   * @param characterId 公共角色ID
   * @returns 删除结果
   */
  async deletePublicCharacter(characterId: number): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/public-library/characters/${characterId}`);
    return data;
  }

  /**
   * 创建公共角色
   */
  async createPublicCharacter(params: {
    name: string;
    gender?: string;
    age?: string;
    personality?: string;
    appearance?: string;
    background?: string;
    abilities?: string;
    prompt?: string;
    voice_description?: string;
    category?: string;
    tags?: string[];
  }): Promise<{ success: boolean; message: string; character_id: number }> {
    const { data } = await this.client.post('/public-library/characters', params);
    return data;
  }

  /**
   * 获取角色图片列表（多版本）
   */
  async getPublicCharacterImages(characterId: number): Promise<{
    success: boolean;
    character_id: number;
    character_name: string;
    images: Array<{
      id: string;
      file_path: string | null;
      thumbnail_path: string | null;
      prompt_used: string | null;
      model: string | null;
      is_primary: boolean;
      created_at: string | null;
    }>;
    total: number;
  }> {
    const { data } = await this.client.get(`/public-library/characters/${characterId}/images`);
    return data;
  }

  /**
   * 设置角色主图
   */
  async setPublicCharacterPrimaryImage(characterId: number, imageId: string): Promise<{
    success: boolean;
    message: string;
    image_id: string;
    preview_image_path: string | null;
  }> {
    const { data } = await this.client.post(`/public-library/characters/${characterId}/images/set-primary`, {
      image_id: imageId,
    });
    return data;
  }

  /**
   * 删除角色图片
   */
  async deletePublicCharacterImage(characterId: number, imageId: string): Promise<{
    success: boolean;
    message: string;
    remaining_images: number;
    new_primary_id: string | null;
  }> {
    const { data } = await this.client.delete(`/public-library/characters/${characterId}/images/${imageId}`);
    return data;
  }

  /**
   * 直接生成角色预览图
   */
  async generatePublicCharacterImage(
    characterId: number,
    params?: {
      custom_prompt?: string;
      model?: string;
      size?: string;
      aspect_ratio?: string;
    }
  ): Promise<{
    success: boolean;
    message: string;
    character_id: number;
    image_id: string;
    image_path: string;
    total_images: number;
  }> {
    const { data } = await this.client.post(`/public-library/characters/${characterId}/generate-image`, params || {});
    return data;
  }

  /**
   * 改图（图生图）- 基于已有图片进行编辑
   */
  async editPublicCharacterImage(
    characterId: number,
    params: {
      source_image_id: string;
      edit_prompt: string;
      model?: string;
      size?: string;
      aspect_ratio?: string;
      strength?: number;
    }
  ): Promise<{
    success: boolean;
    message: string;
    character_id: number;
    image_id: string;
    image_path: string;
    source_image_id: string;
    total_images: number;
  }> {
    const { data } = await this.client.post(`/public-library/characters/${characterId}/edit-image`, params);
    return data;
  }

  /**
   * 更新公共角色信息
   */
  async updatePublicCharacter(
    characterId: number,
    updates: {
      name?: string;
      gender?: string;
      age?: string;
      personality?: string;
      appearance?: string;
      background?: string;
      abilities?: string;
      prompt?: string;
      voice_description?: string;
      category?: string;
      tags?: string[];
    }
  ): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.put(`/public-library/characters/${characterId}`, updates);
    return data;
  }

  // ========== 公共资源库（场景） ==========

  /**
   * 获取公共场景库列表
   */
  async getPublicSceneLibrary(params: {
    page?: number;
    page_size?: number;
    search?: string;
    category?: string;
    location?: string;
    time_of_day?: string;
    weather?: string;
    is_builtin?: boolean;
    sort_by?: string;
    sort_order?: string;
  } = {}): Promise<PublicSceneListResponse> {
    const { data } = await this.client.get<PublicSceneListResponse>('/public-library/scenes', {
      params,
    });
    return data;
  }

  /**
   * 获取公共场景详情
   */
  async getPublicSceneDetail(sceneId: number): Promise<ResourceDetailResponse> {
    const { data } = await this.client.get<ResourceDetailResponse>(`/public-library/scenes/${sceneId}`);
    return data;
  }

  /**
   * 获取公共资源库统计信息
   */
  async getPublicLibraryStats(): Promise<PublicLibraryStatsResponse> {
    const { data } = await this.client.get<PublicLibraryStatsResponse>('/public-library/stats');
    return data;
  }

  /**
   * 导入公共场景到项目
   */
  async importSceneFromPublic(projectId: string, sceneId: number): Promise<{ success: boolean; message: string; new_id?: number }> {
    const { data } = await this.client.post(`/projects/${projectId}/scenes/import-from-public`, {
      public_id: sceneId
    });
    return data;
  }

  /**
   * 删除公共场景
   * 
   * @param sceneId 公共场景ID
   * @returns 删除结果
   */
  async deletePublicScene(sceneId: number): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/public-library/scenes/${sceneId}`);
    return data;
  }

  /**
   * 创建公共场景
   */
  async createPublicScene(params: {
    name: string;
    category?: string;
    location?: string;
    time_of_day?: string;
    weather?: string;
    atmosphere?: string;
    description?: string;
    prompt?: string;
    tags?: string[];
  }): Promise<{ success: boolean; message: string; scene_id: number }> {
    const { data } = await this.client.post('/public-library/scenes', params);
    return data;
  }

  /**
   * AI 辅助生成资源字段
   */
  async aiAssistGenerate(params: {
    resource_type: 'character' | 'prop' | 'scene';
    user_input: string;
  }): Promise<{ success: boolean; data?: Record<string, any>; message?: string }> {
    const { data } = await this.client.post('/public-library/ai-assist', params);
    return data;
  }

  // ========== 公共资源库（道具） ==========

  /**
   * 获取公共道具库列表
   */
  async getPublicPropLibrary(params: {
    page?: number;
    page_size?: number;
    search?: string;
    category?: string;
    tags?: string;
    builtin_only?: boolean;
  } = {}): Promise<PublicPropListResponse> {
    const { data } = await this.client.get<PublicPropListResponse>('/public-library/props', {
      params,
    });
    return data;
  }

  /**
   * 获取公共道具详情
   */
  async getPublicPropDetail(propId: number): Promise<ResourceDetailResponse> {
    const { data } = await this.client.get<ResourceDetailResponse>(`/public-library/props/${propId}`);
    return data;
  }

  /**
   * 删除公共道具
   * 
   * @param propId 公共道具ID
   * @returns 删除结果
   */
  async deletePublicProp(propId: number): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/public-library/props/${propId}`);
    return data;
  }

  /**
   * 创建公共道具
   */
  async createPublicProp(params: {
    name: string;
    category?: string;
    description?: string;
    significance?: string;
    prompt?: string;
    tags?: string[];
  }): Promise<{ success: boolean; message: string; prop_id: number }> {
    const { data } = await this.client.post('/public-library/props', params);
    return data;
  }

  /**
   * 从公共库导入道具到项目
   * 
   * @param projectId 目标项目的UUID
   * @param publicPropId 公共库道具ID
   * @returns 导入结果
   */
  async importPropFromPublic(
    projectId: string,
    publicPropId: number
  ): Promise<{ success: boolean; message: string; new_id?: number }> {
    const { data } = await this.client.post(`/projects/${projectId}/props/import-from-public`, {
      public_id: publicPropId
    });
    return data;
  }

  // ========== LLM 设置 ==========

  /**
   * 获取 LLM 设置
   */
  async getLLMSettings(): Promise<LLMSettingsResponse> {
    const { data } = await this.client.get<LLMSettingsResponse>('/llm/settings');
    return data;
  }

  /**
   * 更新 LLM 设置
   */
  async updateLLMSettings(request: LLMSettingsUpdateRequest): Promise<LLMSettingsUpdateResponse> {
    const { data } = await this.client.put<LLMSettingsUpdateResponse>('/llm/settings', request);
    return data;
  }

  /**
   * 测试 LLM 模型连接
   */
  async testLLMModel(request: ModelTestRequest = {}): Promise<ModelTestResponse> {
    const { data } = await this.client.post<ModelTestResponse>('/llm/settings/test', request, {
      timeout: 60000, // 60秒超时
    });
    return data;
  }

  /**
   * 添加新模型
   */
  async addLLMModel(modelName: string): Promise<{ success: boolean; message: string; available_models: string[] }> {
    const { data } = await this.client.post(`/llm/settings/add-model?model_name=${encodeURIComponent(modelName)}`);
    return data;
  }

  /**
   * 移除模型
   */
  async removeLLMModel(modelName: string): Promise<{ success: boolean; message: string; available_models: string[] }> {
    const { data } = await this.client.delete(`/llm/settings/remove-model/${encodeURIComponent(modelName)}`);
    return data;
  }

  // ========== 角色素材 ==========

  /**
   * 获取角色所有素材（直属 + 出镜）
   * 
   * @param characterId 角色 ID
   * @returns 角色素材视图，包含直属素材和出镜素材
   */
  async getCharacterAllAssets(characterId: number): Promise<CharacterAssetsResponse> {
    const { data } = await this.client.get<CharacterAssetsResponse>(
      `/assets/characters/${characterId}/all`
    );
    return data;
  }

  /**
   * 获取角色直属素材
   * 
   * @param characterId 角色 ID
   * @param category 可选的类别过滤（portrait/full_body等）
   * @returns 素材列表
   */
  async getCharacterOwnAssets(characterId: number, category?: string): Promise<AssetListResponse> {
    const params = category ? { category } : {};
    const { data } = await this.client.get<AssetListResponse>(
      `/assets/characters/${characterId}/own`,
      { params }
    );
    return data;
  }

  /**
   * 获取角色出镜素材
   * 
   * @param characterId 角色 ID
   * @returns 出镜素材列表
   */
  async getCharacterAppearances(characterId: number): Promise<AssetListResponse> {
    const { data } = await this.client.get<AssetListResponse>(
      `/assets/characters/${characterId}/appearances`
    );
    return data;
  }

  // ========== 角色创建助手 ==========

  /**
   * 创建角色创建会话
   * 
   * @returns 会话信息，包含 session_id
   */
  async createCharacterCreatorSession(): Promise<CharacterCreatorSessionResponse> {
    const { data } = await this.client.post<CharacterCreatorSessionResponse>(
      '/character-creator/sessions'
    );
    return data;
  }

  /**
   * 与角色创建助手对话（非流式）
   * 
   * @param sessionId 会话 ID
   * @param message 用户消息
   * @returns 完整的 Agent 回复
   */
  async chatWithCharacterCreator(sessionId: string, message: string): Promise<CharacterCreatorChatResponse> {
    const request: CharacterCreatorChatRequest = {
      session_id: sessionId,
      message,
    };
    const { data } = await this.client.post<CharacterCreatorChatResponse>(
      '/character-creator/chat',
      request,
      { timeout: 120000 }  // 2分钟超时
    );
    return data;
  }

  /**
   * 与角色创建助手流式对话（SSE）
   * 
   * @param sessionId 会话 ID
   * @param message 用户消息
   * @param callbacks 回调函数
   * @returns 用于取消请求的 AbortController
   */
  streamChatWithCharacterCreator(
    sessionId: string,
    message: string,
    callbacks: {
      onChunk: (content: string) => void;
      onDone: () => void;
      onError: (error: string) => void;
    }
  ): AbortController {
    const abortController = new AbortController();

    fetch(`${API_BASE}/api/character-creator/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        session_id: sessionId,
        message,
      }),
      signal: abortController.signal,
    })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }

        const reader = response.body?.getReader();
        if (!reader) {
          throw new Error('No response body');
        }

        const decoder = new TextDecoder();
        let buffer = '';
        let receivedDone = false;

        // 解析单个 SSE 事件
        const parseEvent = (eventText: string): void => {
          // SSE 事件格式: data: 内容\n\n
          // 内容可能包含多行，每行都以 data: 开头
          const lines = eventText.split('\n');
          const contentLines: string[] = [];

          for (const line of lines) {
            if (line.startsWith('data: ')) {
              contentLines.push(line.slice(6));
            } else if (line.startsWith('data:')) {
              contentLines.push(line.slice(5));
            }
          }

          // 用换行符连接多行内容，保持原始格式
          const content = contentLines.join('\n');

          if (!content) return;

          if (content === '[DONE]') {
            receivedDone = true;
            callbacks.onDone();
          } else if (content.startsWith('[ERROR]')) {
            callbacks.onError(content.slice(8));
          } else {
            callbacks.onChunk(content);
          }
        };

        while (true) {
          const { done, value } = await reader.read();

          if (value) {
            buffer += decoder.decode(value, { stream: true });
          }

          // SSE 事件以 \n\n 分隔
          let eventEnd = buffer.indexOf('\n\n');
          while (eventEnd !== -1) {
            const eventText = buffer.slice(0, eventEnd);
            buffer = buffer.slice(eventEnd + 2);

            if (eventText.trim()) {
              parseEvent(eventText);
            }

            eventEnd = buffer.indexOf('\n\n');
          }

          if (done) {
            // 流结束，处理 buffer 中剩余的内容
            if (buffer.trim()) {
              parseEvent(buffer);
            }
            // 如果没有收到 [DONE]，也要触发完成回调
            if (!receivedDone) {
              callbacks.onDone();
            }
            break;
          }
        }
      })
      .catch((error) => {
        if (error.name !== 'AbortError') {
          callbacks.onError(error.message || '请求失败');
        }
      });

    return abortController;
  }

  /**
   * 结束角色创建会话
   * 
   * @param sessionId 会话 ID
   */
  async deleteCharacterCreatorSession(sessionId: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/character-creator/sessions/${sessionId}`);
    return data;
  }

  // ========== 小说项目助手 ==========

  /**
   * 创建小说项目助手会话
   * 
   * @param analysisId 项目 UUID
   * @returns 会话信息，包含 session_id
   */
  async createNovelProjectSession(analysisId: string): Promise<NovelProjectSessionResponse> {
    const request: NovelProjectSessionRequest = { analysis_id: analysisId };
    const { data } = await this.client.post<NovelProjectSessionResponse>(
      '/novel-project/sessions',
      request
    );
    return data;
  }

  /**
   * 与小说项目助手对话（非流式）
   * 
   * @param sessionId 会话 ID
   * @param message 用户消息
   * @returns 完整的 Agent 回复
   */
  async chatWithNovelProject(sessionId: string, message: string): Promise<NovelProjectChatResponse> {
    const request: NovelProjectChatRequest = {
      session_id: sessionId,
      message,
    };
    const { data } = await this.client.post<NovelProjectChatResponse>(
      '/novel-project/chat',
      request,
      { timeout: 120000 }  // 2分钟超时
    );
    return data;
  }

  /**
   * 与小说项目助手流式对话（SSE）
   * 
   * @param sessionId 会话 ID
   * @param message 用户消息
   * @param callbacks 回调函数
   * @param pageContext 可选的页面上下文信息
   * @returns 用于取消请求的 AbortController
   */
  streamChatWithNovelProject(
    sessionId: string,
    message: string,
    callbacks: {
      onChunk: (content: string) => void;
      onDone: () => void;
      onError: (error: string) => void;
      onUsage?: (usage: TokenUsageInfo) => void;
    },
    pageContext?: {
      page: string;
      tab?: string;
      focus?: { type: string; id: number; name?: string; context?: Record<string, any> };
      selected?: Array<{ type: string; id: number; name?: string }>;
      state?: { editing?: boolean; modal?: string; expanded?: string[] };
    }
  ): AbortController {
    const abortController = new AbortController();

    fetch(`${API_BASE}/api/novel-project/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        session_id: sessionId,
        message,
        page_context: pageContext,
      }),
      signal: abortController.signal,
    })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }

        const reader = response.body?.getReader();
        if (!reader) {
          throw new Error('No response body');
        }

        const decoder = new TextDecoder();
        let buffer = '';
        let receivedDone = false;

        // 解析单个 SSE 事件
        const parseEvent = (eventText: string): void => {
          // SSE 事件格式: 
          // 普通消息: data: 内容\n\n
          // 带事件类型: event: usage\ndata: {...}\n\n
          const lines = eventText.split('\n');
          let eventType: string | null = null;
          const contentLines: string[] = [];

          for (const line of lines) {
            if (line.startsWith('event: ')) {
              eventType = line.slice(7).trim();
            } else if (line.startsWith('data: ')) {
              contentLines.push(line.slice(6));
            } else if (line.startsWith('data:')) {
              contentLines.push(line.slice(5));
            }
          }

          // 用换行符连接多行内容，保持原始格式
          const content = contentLines.join('\n');

          if (!content) return;

          // 处理 usage 事件
          if (eventType === 'usage' && callbacks.onUsage) {
            try {
              const usage = JSON.parse(content) as TokenUsageInfo;
              callbacks.onUsage(usage);
            } catch (e) {
              console.warn('解析 usage 信息失败:', content);
            }
            return;
          }

          if (content === '[DONE]') {
            receivedDone = true;
            callbacks.onDone();
          } else if (content.startsWith('[ERROR]')) {
            callbacks.onError(content.slice(8));
          } else {
            callbacks.onChunk(content);
          }
        };

        while (true) {
          const { done, value } = await reader.read();

          if (value) {
            buffer += decoder.decode(value, { stream: true });
          }

          // SSE 事件以 \n\n 分隔
          let eventEnd = buffer.indexOf('\n\n');
          while (eventEnd !== -1) {
            const eventText = buffer.slice(0, eventEnd);
            buffer = buffer.slice(eventEnd + 2);

            if (eventText.trim()) {
              parseEvent(eventText);
            }

            eventEnd = buffer.indexOf('\n\n');
          }

          if (done) {
            // 流结束，处理 buffer 中剩余的内容
            if (buffer.trim()) {
              parseEvent(buffer);
            }
            // 如果没有收到 [DONE]，也要触发完成回调
            if (!receivedDone) {
              callbacks.onDone();
            }
            break;
          }
        }
      })
      .catch((error) => {
        if (error.name !== 'AbortError') {
          callbacks.onError(error.message || '请求失败');
        }
      });

    return abortController;
  }

  /**
   * 与小说项目助手流式对话（结构化事件 SSE）
   * 
   * 返回结构化的事件流，包含思考过程、工具调用、执行结果等信息。
   * 
   * @param sessionId 会话 ID
   * @param message 用户消息
   * @param callbacks 回调函数
   * @param pageContext 可选的页面上下文信息
   * @returns 用于取消请求的 AbortController
   */
  streamChatWithNovelProjectStructured(
    sessionId: string,
    message: string,
    callbacks: {
      onText: (content: string) => void;
      onToolCall: (event: { id: string; name: string; args: Record<string, unknown> }) => void;
      onToolResult: (event: { id: string; name: string; success: boolean; result: string }) => void;
      onDone: () => void;
      onError: (error: string) => void;
      onUsage?: (usage: TokenUsageInfo) => void;
    },
    pageContext?: {
      page: string;
      tab?: string;
      focus?: { type: string; id: number; name?: string; context?: Record<string, any> };
      selected?: Array<{ type: string; id: number; name?: string }>;
      state?: { editing?: boolean; modal?: string; expanded?: string[] };
    }
  ): AbortController {
    const abortController = new AbortController();

    fetch(`${API_BASE}/api/novel-project/chat/stream/structured`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        session_id: sessionId,
        message,
        page_context: pageContext,
      }),
      signal: abortController.signal,
    })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }

        const reader = response.body?.getReader();
        if (!reader) {
          throw new Error('No response body');
        }

        const decoder = new TextDecoder();
        let buffer = '';
        let receivedDone = false;

        // 解析单个 SSE 事件
        const parseEvent = (eventText: string): void => {
          const lines = eventText.split('\n');
          let eventType: string | null = null;
          let dataContent = '';

          for (const line of lines) {
            if (line.startsWith('event: ')) {
              eventType = line.slice(7).trim();
            } else if (line.startsWith('data: ')) {
              dataContent = line.slice(6);
            } else if (line.startsWith('data:')) {
              dataContent = line.slice(5);
            }
          }

          if (!dataContent) return;

          try {
            const event = JSON.parse(dataContent);
            const type = event.type || eventType;

            switch (type) {
              case 'text':
                callbacks.onText(event.content || '');
                break;
              case 'tool_call':
                callbacks.onToolCall({
                  id: event.id || '',
                  name: event.name || '',
                  args: event.args || {},
                });
                break;
              case 'tool_result':
                callbacks.onToolResult({
                  id: event.id || '',
                  name: event.name || '',
                  success: event.success ?? true,
                  result: event.result || '',
                });
                break;
              case 'usage':
                if (callbacks.onUsage) {
                  callbacks.onUsage(event.data as TokenUsageInfo);
                }
                break;
              case 'error':
                callbacks.onError(event.message || '未知错误');
                break;
              case 'done':
                receivedDone = true;
                callbacks.onDone();
                break;
            }
          } catch {
            // 解析失败，忽略
          }
        };

        while (true) {
          const { done, value } = await reader.read();

          if (value) {
            buffer += decoder.decode(value, { stream: true });
          }

          // SSE 事件以 \n\n 分隔
          let eventEnd = buffer.indexOf('\n\n');
          while (eventEnd !== -1) {
            const eventText = buffer.slice(0, eventEnd);
            buffer = buffer.slice(eventEnd + 2);

            if (eventText.trim()) {
              parseEvent(eventText);
            }

            eventEnd = buffer.indexOf('\n\n');
          }

          if (done) {
            if (buffer.trim()) {
              parseEvent(buffer);
            }
            if (!receivedDone) {
              callbacks.onDone();
            }
            break;
          }
        }
      })
      .catch((error) => {
        if (error.name !== 'AbortError') {
          callbacks.onError(error.message || '请求失败');
        }
      });

    return abortController;
  }

  /**
   * 结束小说项目助手会话
   * 
   * @param sessionId 会话 ID
   */
  async deleteNovelProjectSession(sessionId: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/novel-project/sessions/${sessionId}`);
    return data;
  }

  /**
   * 开启新对话（清空对话历史）
   * 
   * @param sessionId 会话 ID
   */
  async newNovelProjectConversation(sessionId: string): Promise<{ success: boolean; message: string; session_id: string; project_title?: string }> {
    const { data } = await this.client.post(`/novel-project/sessions/${sessionId}/new`);
    return data;
  }

  /**
   * 获取项目助手会话列表
   * 
   * @param analysisId 可选，按项目 UUID 过滤
   * @param limit 返回数量限制
   * @param offset 偏移量
   * @returns 会话列表
   */
  async getNovelProjectSessions(
    analysisId?: string,
    limit: number = 50,
    offset: number = 0
  ): Promise<NovelProjectSessionsListResponse> {
    const params = new URLSearchParams();
    if (analysisId) params.append('analysis_id', analysisId);
    params.append('limit', limit.toString());
    params.append('offset', offset.toString());
    
    const { data } = await this.client.get<NovelProjectSessionsListResponse>(
      `/novel-project/sessions?${params.toString()}`
    );
    return data;
  }

  /**
   * 获取项目助手会话历史
   * 
   * @param sessionId 会话 ID
   * @returns 会话历史（包含所有消息）
   */
  async getNovelProjectSessionHistory(sessionId: string): Promise<NovelProjectSessionHistoryResponse> {
    const { data } = await this.client.get<NovelProjectSessionHistoryResponse>(
      `/novel-project/sessions/${sessionId}/history`
    );
    return data;
  }

  // ========== 统一媒体生成接口 ==========

  /**
   * 获取可用的媒体生成模型列表
   * 
   * @param mediaType 媒体类型筛选: image/video/audio
   * @returns 模型列表
   */
  async getMediaModels(mediaType?: string): Promise<{
    success: boolean;
    models: Array<{
      model_id: string;
      model_name: string;
      provider_id: string;
      provider_name: string;
      media_type: string;
      quality_tier: string;
      supports_modes: string[];
    }>;
    total: number;
  }> {
    const params: Record<string, any> = {};
    if (mediaType) params.media_type = mediaType;
    const { data } = await this.client.get('/media/models', { params });
    return data;
  }

  /**
   * 统一媒体生成请求
   * 
   * 支持图片和视频生成，根据 model 自动路由到对应供应商
   * 
   * @param request 生成请求参数
   * @returns 生成响应（异步模式返回 task_id）
   */
  async generateMedia(request: {
    prompt: string;
    model: string;
    mode?: 't2i' | 'i2i' | 't2v' | 'i2v';
    aspect_ratio?: string;
    size?: string;
    duration?: string;
    resolution?: string;
    input_image?: string;
    input_images?: string[];
    end_frame?: string;  // 尾帧图片路径（首尾帧模式）
    strength?: number;
    // Seedance 2.0 多模态参考
    reference_images?: string[];   // 参考图片 (最多 9 张)
    reference_videos?: string[];   // 参考视频 (最多 3 个)
    reference_audios?: string[];   // 参考音频 (最多 3 段)
    web_search?: boolean;          // 联网搜索增强
    watermark?: boolean;           // 水印
    generate_audio?: boolean;      // 有声视频
    project_id?: string;
    entity_type?: 'character' | 'scene' | 'shot' | 'prop';
    entity_id?: number;
    asset_id?: string;
    sync?: boolean;
    wait_for_result?: boolean;
    priority?: number;
    extra_params?: Record<string, any>;
  }): Promise<{
    success: boolean;
    task_id: string;
    asset_id?: string;  // 预创建的素材 ID，用于版本追踪
    request_id?: string;
    status: string;
    progress?: number;
    assets: Array<{
      id: string;
      url: string;
      local_path?: string;
      media_type: string;
      width?: number;
      height?: number;
    }>;
    provider_id?: string;
    provider_name?: string;
    model_id?: string;
    model_name?: string;
    elapsed_seconds?: number;
    error_code?: string;
    error_message?: string;
    message: string;
  }> {
    const mode = request.mode || 't2i';
    const isVideoMode = mode === 't2v' || mode === 'i2v';

    // 构建请求参数，根据模式智能过滤
    const requestBody: Record<string, any> = {
      prompt: request.prompt,
      model: request.model,
      mode: mode,
      aspect_ratio: request.aspect_ratio || '1:1',
      input_image: request.input_image,
      input_images: request.input_images || [],
      project_id: request.project_id,
      entity_type: request.entity_type,
      entity_id: request.entity_id,
      asset_id: request.asset_id,
      sync: request.sync ?? false,  // 默认异步模式
      wait_for_result: request.wait_for_result ?? false,
      extra_params: request.extra_params || {},
    };

    // 图片模式专用参数
    if (!isVideoMode) {
      requestBody.size = request.size || '2K';
      if (request.strength !== undefined) {
        requestBody.strength = request.strength;
      }
    }

    // 视频模式专用参数
    if (isVideoMode) {
      requestBody.duration = request.duration || '5';
      requestBody.resolution = request.resolution || '720p';
      // ⭐ 尾帧参数（首尾帧模式：Seedance, Veo3.1）
      if (request.end_frame) {
        requestBody.end_frame = request.end_frame;
      }
      // ⭐ Seedance 2.0 多模态参考
      if (request.reference_images?.length) {
        requestBody.reference_images = request.reference_images;
      }
      if (request.reference_videos?.length) {
        requestBody.reference_videos = request.reference_videos;
      }
      if (request.reference_audios?.length) {
        requestBody.reference_audios = request.reference_audios;
      }
      if (request.web_search) {
        requestBody.web_search = true;
      }
      if (request.watermark !== undefined) {
        requestBody.watermark = request.watermark;
      }
      if (request.generate_audio !== undefined) {
        requestBody.generate_audio = request.generate_audio;
      }
    }

    // 可选参数：只在有值时传递
    if (request.priority !== undefined) {
      requestBody.priority = request.priority;
    }

    const { data } = await this.client.post('/media/generate', requestBody, {
      timeout: request.sync ? 180000 : 30000,  // 同步模式 3 分钟，异步模式 30 秒
    });
    return data;
  }

  /**
   * 查询媒体生成任务状态
   * 
   * @param taskId 任务 ID
   * @param model 模型 ID（用于确定供应商）
   * @returns 任务状态
   */
  async getMediaTaskStatus(taskId: string, model: string): Promise<{
    success: boolean;
    task_id: string;
    status: string;
    progress?: number;
    assets: Array<{
      id: string;
      url: string;
      local_path?: string;
      media_type: string;
    }>;
    error_code?: string;
    error_message?: string;
    message: string;
  }> {
    const { data } = await this.client.get(`/media/tasks/${taskId}`, {
      params: { model },
    });
    return data;
  }

  /**
   * 订阅媒体生成任务进度（SSE）
   * 
   * @param taskId 任务 ID
   * @param model 模型 ID
   * @param callbacks 回调函数
   * @returns EventSource 实例，用于关闭订阅
   */
  subscribeMediaTaskProgress(
    taskId: string,
    model: string,
    callbacks: {
      onProgress: (data: { status: string; progress?: number }) => void;
      onCompleted: (data: { status: string; assets: Array<{ id: string; url: string; local_path?: string }> }) => void;
      onFailed: (data: { error_code?: string; error_message?: string }) => void;
      onError: (error: string) => void;
    }
  ): EventSource {
    const eventSource = new EventSource(
      `${API_BASE}/api/media/tasks/${taskId}/stream?model=${encodeURIComponent(model)}`
    );

    let isFinished = false;

    eventSource.addEventListener('progress', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          status: data.status,
          progress: data.progress,
        });
      } catch { }
    });

    eventSource.addEventListener('completed', (e) => {
      isFinished = true;
      try {
        const data = JSON.parse(e.data);
        callbacks.onCompleted({
          status: data.status,
          assets: data.assets || [],
        });
      } catch { }
      eventSource.close();
    });

    eventSource.addEventListener('failed', (e) => {
      isFinished = true;
      try {
        const data = JSON.parse(e.data);
        callbacks.onFailed({
          error_code: data.error_code,
          error_message: data.error_message,
        });
      } catch {
        callbacks.onFailed({ error_message: '生成失败' });
      }
      eventSource.close();
    });

    eventSource.addEventListener('error', (e: any) => {
      if (isFinished) return;

      if (e.data) {
        try {
          const data = JSON.parse(e.data);
          callbacks.onError(data.error || '发生错误');
        } catch {
          callbacks.onError('发生错误');
        }
      }
    });

    eventSource.onerror = () => {
      if (!isFinished) {
        callbacks.onError('连接中断');
      }
      eventSource.close();
    };

    return eventSource;
  }

  /**
   * 获取媒体任务列表
   * 
   * @param options 查询参数
   * @returns 任务列表
   */
  async getMediaTasks(options?: {
    status?: string;
    media_type?: string;
    project_id?: string;
    limit?: number;
    offset?: number;
  }): Promise<{
    success: boolean;
    total: number;
    offset: number;
    limit: number;
    tasks: Array<{
      id: string;
      task_type: string;
      status: string;
      created_at: string;
      completed_at?: string;
    }>;
  }> {
    const { data } = await this.client.get('/media/tasks', { params: options });
    return data;
  }

  /**
   * 获取媒体任务统计
   * 
   * @param projectId 项目 ID（可选）
   * @returns 任务统计
   */
  async getMediaStats(projectId?: string): Promise<{
    success: boolean;
    queue_length: number;
    running_count: number;
    by_status: Record<string, number>;
    by_type: Record<string, number>;
    today: Record<string, number>;
  }> {
    const params = projectId ? { project_id: projectId } : {};
    const { data } = await this.client.get('/media/stats', { params });
    return data;
  }

  /**
   * 取消媒体生成任务
   * 
   * @param taskId 任务 ID
   * @returns 取消结果
   */
  async cancelMediaTask(taskId: string): Promise<{ success: boolean; message?: string }> {
    const { data } = await this.client.post(`/media/tasks/${taskId}/cancel`);
    return data;
  }

// ========== 剪辑草稿管理 ==========

  /**
   * 创建或获取草稿
   * 
   * 首次进入剪辑页面时调用，自动初始化或加载现有草稿
   * 
   * @param params 请求参数
   * @returns 草稿完整内容
   */
  async createOrGetDraft(params: {
    projectId: string;
    draftId?: string;
    name?: string;
  }): Promise<{
    success: boolean;
    message?: string;
    data?: Record<string, unknown>;
    error?: string;
  }> {
    const { data } = await this.client.post('/drafts', params);
    return data;
  }

  /**
   * 获取草稿详情
   * 
   * @param draftId 草稿 ID
   * @returns 草稿完整内容
   */
  async getDraft(draftId: string): Promise<{
    success: boolean;
    message?: string;
    data?: Record<string, unknown>;
    error?: string;
  }> {
    const { data } = await this.client.get(`/drafts/${draftId}`);
    return data;
  }

  /**
   * 更新草稿（实时保存）
   * 
   * @param draftId 草稿 ID
   * @param updateData 要更新的数据
   * @returns 更新结果
   */
  async updateDraft(draftId: string, updateData: {
    name?: string;
    canvas?: Record<string, unknown>;
    clips?: Array<Record<string, unknown>>;
    subtitleTrack?: Array<Record<string, unknown>>;
    audioTrack?: Array<Record<string, unknown>>;
    timeline?: Record<string, unknown>;
    exportConfig?: Record<string, unknown>;
  }): Promise<{
    success: boolean;
    message?: string;
    error?: string;
    version?: number;
    updatedAt?: string;
  }> {
    const { data } = await this.client.put(`/drafts/${draftId}`, updateData);
    return data;
  }

  /**
   * 列出项目草稿
   * 
   * @param projectId 项目 UUID
   * @returns 草稿列表
   */
  async listProjectDrafts(projectId: string): Promise<{
    success: boolean;
    drafts: Array<{
      draftId: string;
      projectId: string;
      name: string;
      durationMs: number;
      clipCount: number;
      aspectRatio: string;
      resolutionWidth: number;
      resolutionHeight: number;
      frameRate: number;
      createdAt: string;
      updatedAt: string;
    }>;
    total: number;
  }> {
    const { data } = await this.client.get(`/drafts/project/${projectId}`);
    return data;
  }

  /**
   * 删除草稿
   * 
   * @param draftId 草稿 ID
   * @returns 删除结果
   */
  async deleteDraft(draftId: string): Promise<{
    success: boolean;
    message?: string;
    error?: string;
  }> {
    const { data } = await this.client.delete(`/drafts/${draftId}`);
    return data;
  }

  /**
   * 复制草稿
   * 
   * @param draftId 原草稿 ID
   * @param name 新草稿名称
   * @returns 新草稿内容
   */
  async duplicateDraft(draftId: string, name?: string): Promise<{
    success: boolean;
    message?: string;
    data?: Record<string, unknown>;
    error?: string;
  }> {
    const { data } = await this.client.post(`/drafts/${draftId}/duplicate`, { name });
    return data;
  }

  // ========== 公共角色库 Agent 接口 ==========

  /**
   * 创建公共角色库 Agent 会话
   * 
   * @returns 会话信息，包含 session_id
   */
  async createPublicCharacterAgentSession(): Promise<{ success: boolean; session_id: string; message?: string }> {
    const { data } = await this.client.post<{ success: boolean; session_id: string; message?: string }>(
      '/public-character-agent/sessions'
    );
    return data;
  }

  /**
   * 与公共角色库 Agent 对话（结构化流式）
   * 
   * @param sessionId 会话 ID
   * @param message 用户消息
   * @param callbacks 回调函数
   * @returns 用于取消请求的 AbortController
   */
  streamChatWithPublicCharacterAgent(
    sessionId: string,
    message: string,
    callbacks: {
      onText: (content: string) => void;
      onToolCall: (event: { id: string; name: string; args: Record<string, unknown> }) => void;
      onToolResult: (event: { id: string; name: string; success: boolean; result: string }) => void;
      onDone: () => void;
      onError: (error: string) => void;
    },
    pageContext?: {
      page: string;
      tab?: string;
      focus?: {
        type: string;
        id: number;
        name?: string;
        context?: Record<string, unknown>;
      };
      selected?: Array<{
        type: string;
        id: number;
        name?: string;
      }>;
      state?: {
        editing?: boolean;
        modal?: string;
      };
    }
  ): AbortController {
    const abortController = new AbortController();

    const requestBody: Record<string, unknown> = {
      session_id: sessionId,
      message,
    };
    
    // 如果有页面上下文，添加到请求体
    if (pageContext) {
      requestBody.page_context = pageContext;
    }

    fetch(`${API_BASE}/api/public-character-agent/chat/stream/structured`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(requestBody),
      signal: abortController.signal,
    })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }

        const reader = response.body?.getReader();
        if (!reader) {
          throw new Error('No response body');
        }

        const decoder = new TextDecoder();
        let buffer = '';
        let receivedDone = false;

        const parseEvent = (eventText: string) => {
          const lines = eventText.split('\n');
          let eventType = '';
          let eventData = '';

          for (const line of lines) {
            if (line.startsWith('event:')) {
              eventType = line.slice(6).trim();
            } else if (line.startsWith('data:')) {
              eventData = line.slice(5).trim();
            }
          }

          if (!eventType || !eventData) return;

          try {
            const data = JSON.parse(eventData);

            switch (eventType) {
              case 'text':
                if (data.content) {
                  callbacks.onText(data.content);
                }
                break;
              case 'tool_call':
                callbacks.onToolCall({
                  id: data.id || `tool-${Date.now()}`,
                  name: data.name || 'unknown',
                  args: data.args || {},
                });
                break;
              case 'tool_result':
                callbacks.onToolResult({
                  id: data.id || '',
                  name: data.name || 'unknown',
                  success: data.success !== false,
                  result: data.result || '',
                });
                break;
              case 'done':
                receivedDone = true;
                callbacks.onDone();
                break;
              case 'error':
                callbacks.onError(data.message || '未知错误');
                break;
            }
          } catch {
            // 忽略解析错误
          }
        };

        while (true) {
          const { done, value } = await reader.read();

          if (value) {
            buffer += decoder.decode(value, { stream: true });
          }

          let eventEnd = buffer.indexOf('\n\n');
          while (eventEnd !== -1) {
            const eventText = buffer.slice(0, eventEnd);
            buffer = buffer.slice(eventEnd + 2);

            if (eventText.trim()) {
              parseEvent(eventText);
            }

            eventEnd = buffer.indexOf('\n\n');
          }

          if (done) {
            if (buffer.trim()) {
              parseEvent(buffer);
            }
            if (!receivedDone) {
              callbacks.onDone();
            }
            break;
          }
        }
      })
      .catch((error) => {
        if (error.name !== 'AbortError') {
          callbacks.onError(error.message || '请求失败');
        }
      });

    return abortController;
  }

  /**
   * 结束公共角色库 Agent 会话
   * 
   * @param sessionId 会话 ID
   */
  async deletePublicCharacterAgentSession(sessionId: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/public-character-agent/sessions/${sessionId}`);
    return data;
  }

  /**
   * 开启新的公共角色库 Agent 对话
   * 
   * @param sessionId 会话 ID
   */
  async newPublicCharacterAgentConversation(sessionId: string): Promise<{ success: boolean; message: string; session_id: string }> {
    const { data } = await this.client.post(`/public-character-agent/sessions/${sessionId}/new`);
    return data;
  }

  // ========== 公共道具/场景图片生成接口 ==========

  /**
   * 生成公共道具预览图
   */
  async generatePublicPropImage(
    propId: number,
    params?: { custom_prompt?: string; model?: string; size?: string; aspect_ratio?: string }
  ): Promise<{ success: boolean; message: string; prop_id: number; task_id: string }> {
    const { data } = await this.client.post(`/public-library/props/${propId}/generate-image`, params || {});
    return data;
  }

  /**
   * 生成公共场景预览图
   */
  async generatePublicSceneImage(
    sceneId: number,
    params?: { custom_prompt?: string; model?: string; size?: string; aspect_ratio?: string }
  ): Promise<{ success: boolean; message: string; scene_id: number; task_id: string }> {
    const { data } = await this.client.post(`/public-library/scenes/${sceneId}/generate-image`, params || {});
    return data;
  }

  // ========== 公共道具/场景图片管理接口 ==========

  /**
   * 获取道具图片列表（多版本）
   */
  async getPublicPropImages(propId: number): Promise<{
    success: boolean;
    entity_id: number;
    entity_name: string;
    images: Array<{
      id: string;
      file_path?: string;
      thumbnail_path?: string;
      prompt_used?: string;
      model?: string;
      is_primary: boolean;
      created_at?: string;
    }>;
    total: number;
  }> {
    const { data } = await this.client.get(`/public-library/props/${propId}/images`);
    return data;
  }

  /**
   * 设置道具主图
   */
  async setPublicPropImagePrimary(propId: number, imageId: string): Promise<{
    success: boolean;
    message: string;
    image_id: string;
    preview_image_path: string | null;
  }> {
    const { data } = await this.client.post(`/public-library/props/${propId}/images/set-primary`, {
      image_id: imageId,
    });
    return data;
  }

  /**
   * 获取场景图片列表（多版本）
   */
  async getPublicSceneImages(sceneId: number): Promise<{
    success: boolean;
    entity_id: number;
    entity_name: string;
    images: Array<{
      id: string;
      file_path?: string;
      thumbnail_path?: string;
      prompt_used?: string;
      model?: string;
      is_primary: boolean;
      created_at?: string;
    }>;
    total: number;
  }> {
    const { data } = await this.client.get(`/public-library/scenes/${sceneId}/images`);
    return data;
  }

  /**
   * 设置场景主图
   */
  async setPublicSceneImagePrimary(sceneId: number, imageId: string): Promise<{
    success: boolean;
    message: string;
    image_id: string;
    preview_image_path: string | null;
  }> {
    const { data } = await this.client.post(`/public-library/scenes/${sceneId}/images/set-primary`, {
      image_id: imageId,
    });
    return data;
  }

  // ========== 公共道具库/场景库 Agent 接口 ==========

  /**
   * 创建公共库 Agent 会话（通用）
   */
  async createPublicLibraryAgentSession(agentType: 'prop' | 'scene'): Promise<{ success: boolean; session_id: string; message?: string }> {
    const prefix = agentType === 'prop' ? 'public-prop-agent' : 'public-scene-agent';
    const { data } = await this.client.post(`/${prefix}/sessions`);
    return data;
  }

  /**
   * 与公共库 Agent 流式对话（通用）
   */
  streamChatWithPublicLibraryAgent(
    agentType: 'prop' | 'scene',
    sessionId: string,
    message: string,
    callbacks: {
      onText: (content: string) => void;
      onToolCall: (event: { id: string; name: string; args: Record<string, unknown> }) => void;
      onToolResult: (event: { id: string; name: string; success: boolean; result: string }) => void;
      onDone: () => void;
      onError: (error: string) => void;
    },
  ): AbortController {
    const prefix = agentType === 'prop' ? 'public-prop-agent' : 'public-scene-agent';
    const abortController = new AbortController();

    fetch(`${API_BASE}/api/${prefix}/chat/stream/structured`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId, message }),
      signal: abortController.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        const reader = response.body?.getReader();
        if (!reader) throw new Error('No response body');
        const decoder = new TextDecoder();
        let buffer = '';
        let receivedDone = false;

        const parseEvent = (eventText: string) => {
          const lines = eventText.split('\n');
          let eventType = '';
          let eventData = '';
          for (const line of lines) {
            if (line.startsWith('event:')) eventType = line.slice(6).trim();
            else if (line.startsWith('data:')) eventData = line.slice(5).trim();
          }
          if (!eventType || !eventData) return;
          try {
            const data = JSON.parse(eventData);
            switch (eventType) {
              case 'text': if (data.content) callbacks.onText(data.content); break;
              case 'tool_call': callbacks.onToolCall({ id: data.id || `tool-${Date.now()}`, name: data.name || 'unknown', args: data.args || {} }); break;
              case 'tool_result': callbacks.onToolResult({ id: data.id || '', name: data.name || 'unknown', success: data.success !== false, result: data.result || '' }); break;
              case 'done': receivedDone = true; callbacks.onDone(); break;
              case 'error': callbacks.onError(data.message || '未知错误'); break;
            }
          } catch { /* ignore */ }
        };

        while (true) {
          const { done, value } = await reader.read();
          if (value) buffer += decoder.decode(value, { stream: true });
          let eventEnd = buffer.indexOf('\n\n');
          while (eventEnd !== -1) {
            const eventText = buffer.slice(0, eventEnd);
            buffer = buffer.slice(eventEnd + 2);
            if (eventText.trim()) parseEvent(eventText);
            eventEnd = buffer.indexOf('\n\n');
          }
          if (done) {
            if (buffer.trim()) parseEvent(buffer);
            if (!receivedDone) callbacks.onDone();
            break;
          }
        }
      })
      .catch((error) => { if (error.name !== 'AbortError') callbacks.onError(error.message || '请求失败'); });

    return abortController;
  }

  /**
   * 新建公共库 Agent 对话（通用）
   */
  async newPublicLibraryAgentConversation(agentType: 'prop' | 'scene', sessionId: string): Promise<{ success: boolean; message: string; session_id: string }> {
    const prefix = agentType === 'prop' ? 'public-prop-agent' : 'public-scene-agent';
    const { data } = await this.client.post(`/${prefix}/sessions/${sessionId}/new`);
    return data;
  }

  // ========== TTS Agent 接口 ==========

  /**
   * 创建 TTS Agent 会话
   */
  async createTTSSession(params: { project_id?: number } = {}): Promise<{
    session_id: string;
    status: string;
    project_id?: number;
    created_at: string;
    updated_at: string;
  }> {
    const { data } = await this.client.post('/tts/sessions', params);
    return data;
  }

  /**
   * 获取 TTS 会话列表
   */
  async listTTSSessions(params: {
    project_id?: number;
    status?: string;
    search?: string;
    sort_by?: string;
    sort_order?: string;
    page?: number;
    page_size?: number;
  } = {}): Promise<{
    success: boolean;
    sessions: Array<{
      session_id: string;
      status: string;
      user_input?: string;
      input_type?: string;
      dialogue_count: number;
      voice_mapping_count: number;
      has_merged_audio: boolean;
      created_at?: string;
      updated_at?: string;
    }>;
    total: number;
    page: number;
    page_size: number;
    has_more: boolean;
  }> {
    const { data } = await this.client.get('/tts/sessions', { params });
    return data;
  }

  /**
   * 获取 TTS 会话详情
   */
  async getTTSSession(sessionId: string): Promise<{
    session_id: string;
    status: string;
    project_id?: number;
    user_input?: string;
    input_type?: string;
    dialogue_count: number;
    voice_mapping_count: number;
    audio_files_count: number;
    merged_audio?: string;
    error?: string;
    created_at: string;
    updated_at: string;
  }> {
    const { data } = await this.client.get(`/tts/sessions/${sessionId}`);
    return data;
  }

  /**
   * 获取 TTS 会话完整数据
   */
  async getTTSSessionFull(sessionId: string): Promise<{
    success: boolean;
    session_id: string;
    status: string;
    project_id?: number;
    user_input?: string;
    input_type?: string;
    dialogue_list: Array<{
      id?: number;
      index: number;
      character: string;
      character_desc?: string;
      text: string;
      instruction?: string;
      context?: string;
      audio_path?: string;
      duration_ms?: number;
    }>;
    voice_mapping: Array<{
      id?: number;
      character: string;
      voice_id: string;
      voice_name?: string;
      reason?: string;
      preview_text?: string;
      preview_audio?: string;
    }>;
    audio_files: string[];
    merged_audio?: string;
    output_dir?: string;
    error?: string;
    created_at: string;
    updated_at: string;
  }> {
    const { data } = await this.client.get(`/tts/sessions/${sessionId}/full`);
    return data;
  }

  /**
   * 删除 TTS 会话
   */
  async deleteTTSSession(sessionId: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/tts/sessions/${sessionId}`);
    return data;
  }

  /**
   * TTS 分析输入（流式 SSE）
   */
  streamTTSAnalyze(
    sessionId: string,
    userInput: string,
    callbacks: {
      onStart?: () => void;
      onChunk?: (chunk: string) => void;
      onDialogue?: (dialogue: {
        id?: number;
        index: number;
        character: string;
        character_desc?: string;
        text: string;
        instruction?: string;
        context?: string;
      }) => void;
      onComplete?: (result: {
        success: boolean;
        session_id: string;
        input_type?: string;
        dialogue_list: Array<{
          id?: number;
          index: number;
          character: string;
          character_desc?: string;
          text: string;
          instruction?: string;
          context?: string;
        }>;
      }) => void;
      onError?: (error: string) => void;
    }
  ): { abort: () => void; promise: Promise<void> } {
    const abortController = new AbortController();

    const promise = (async () => {
      try {
        const response = await fetch(`${API_BASE}/api/tts/sessions/${sessionId}/analyze`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Accept': 'application/x-ndjson',
          },
          body: JSON.stringify({ user_input: userInput }),
          signal: abortController.signal,
        });

        if (!response.ok) {
          const error = await response.json().catch(() => ({ detail: response.statusText }));
          throw new Error(error.detail || 'Request failed');
        }

        const reader = response.body?.getReader();
        if (!reader) {
          throw new Error('No response body');
        }

        const decoder = new TextDecoder();
        let buffer = '';
        
        // 收集流式返回的对话列表
        const dialogueList: Array<{
          id?: number;
          index: number;
          character: string;
          character_desc?: string;
          text: string;
          instruction?: string;
          context?: string;
        }> = [];
        let inputType: string | undefined;
        let hasStarted = false;

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';

          for (const line of lines) {
            const trimmed = line.trim();
            if (!trimmed) continue;

            try {
              const eventData = JSON.parse(trimmed);

              // 处理 json-render patch 格式
              if (eventData.op === 'add' && eventData.path === '/root/children/-') {
                const component = eventData.value;
                
                if (component.type === 'StatusMessage') {
                  const props = component.props || {};
                  // 发送开始事件
                  if (props.message?.includes('开始') && !hasStarted) {
                    hasStarted = true;
                    callbacks.onStart?.();
                  }
                  // 发送状态消息作为 chunk
                  if (props.message) {
                    callbacks.onChunk?.(`[${props.type || 'info'}] ${props.message}\n`);
                  }
                  // 处理错误
                  if (props.type === 'error') {
                    callbacks.onError?.(props.message || '分析失败');
                  }
                } else if (component.type === 'ThinkingBlock') {
                  // 思考过程作为 chunk
                  const content = component.props?.content;
                  if (content) {
                    callbacks.onChunk?.(content);
                  }
                } else if (component.type === 'DialogueItem') {
                  // 收集对话条目
                  const props = component.props || {};
                  const dialogueItem = {
                    index: props.index ?? dialogueList.length + 1,
                    character: props.character || '',
                    character_desc: props.characterDesc || '',
                    text: props.text || '',
                    instruction: props.instruction || '',
                    context: props.context || '',
                  };
                  dialogueList.push(dialogueItem);
                  callbacks.onDialogue?.(dialogueItem);
                  // 发送进度提示
                  callbacks.onChunk?.(`📝 识别对话 #${dialogueList.length}: ${props.character}\n`);
                }
              } else if (eventData.done === true) {
                // 完成事件
                const summary = eventData.summary || {};
                inputType = summary.inputType;
                
                // 发送完成回调
                callbacks.onComplete?.({
                  success: true,
                  session_id: summary.sessionId || sessionId,
                  input_type: inputType,
                  dialogue_list: dialogueList,
                });
              }
            } catch {
              // 忽略解析错误
            }
          }
        }
        
        // 如果没有收到 done 事件但有对话数据，也发送完成
        if (dialogueList.length > 0 && !inputType) {
          callbacks.onComplete?.({
            success: true,
            session_id: sessionId,
            input_type: inputType,
            dialogue_list: dialogueList,
          });
        }
      } catch (err) {
        if ((err as Error).name !== 'AbortError') {
          callbacks.onError?.((err as Error).message);
        }
      }
    })();

    return {
      abort: () => abortController.abort(),
      promise,
    };
  }

  /**
   * TTS 对话式修改
   */
  async refineTTSDialogue(
    sessionId: string,
    params: { instruction: string; target_indices?: number[] }
  ): Promise<{
    success: boolean;
    session_id: string;
    input_type?: string;
    dialogue_list: Array<{
      id?: number;
      index: number;
      character: string;
      character_desc?: string;
      text: string;
      instruction?: string;
      context?: string;
    }>;
    error?: string;
  }> {
    const { data } = await this.client.post(`/tts/sessions/${sessionId}/dialogue/refine`, params);
    return data;
  }

  /**
   * TTS 手动更新对话列表
   */
  async updateTTSDialogue(
    sessionId: string,
    dialogueList: Array<{
      id?: number;
      index: number;
      character: string;
      character_desc?: string;
      text: string;
      instruction?: string;
      context?: string;
    }>
  ): Promise<{
    success: boolean;
    session_id: string;
    input_type?: string;
    dialogue_list: Array<{
      id?: number;
      index: number;
      character: string;
      character_desc?: string;
      text: string;
      instruction?: string;
      context?: string;
    }>;
    error?: string;
  }> {
    const { data } = await this.client.put(`/tts/sessions/${sessionId}/dialogue`, { dialogue_list: dialogueList });
    return data;
  }

  /**
   * TTS 确认对话列表
   */
  async confirmTTSDialogue(sessionId: string): Promise<{
    success: boolean;
    session_id: string;
    message: string;
    dialogue_count: number;
  }> {
    const { data } = await this.client.post(`/tts/sessions/${sessionId}/dialogue/confirm`);
    return data;
  }

  /**
   * TTS 匹配音色
   */
  async matchTTSVoices(sessionId: string): Promise<{
    success: boolean;
    session_id: string;
    voice_mapping: Array<{
      id?: number;
      character: string;
      voice_id: string;
      voice_name?: string;
      reason?: string;
      preview_text?: string;
      preview_audio?: string;
    }>;
    error?: string;
  }> {
    const { data } = await this.client.post(`/tts/sessions/${sessionId}/match`);
    return data;
  }

  /**
   * TTS 对话式重新匹配音色
   */
  async rematchTTSVoice(
    sessionId: string,
    params: { instruction: string; target_characters?: string[] }
  ): Promise<{
    success: boolean;
    session_id: string;
    voice_mapping: Array<{
      id?: number;
      character: string;
      voice_id: string;
      voice_name?: string;
      reason?: string;
      preview_text?: string;
      preview_audio?: string;
    }>;
    error?: string;
  }> {
    const { data } = await this.client.post(`/tts/sessions/${sessionId}/voice/rematch`, params);
    return data;
  }

  /**
   * TTS 手动更换音色
   */
  async changeTTSVoice(
    sessionId: string,
    character: string,
    params: { voice_id: string; voice_name?: string }
  ): Promise<{
    success: boolean;
    session_id: string;
    voice_mapping: Array<{
      id?: number;
      character: string;
      voice_id: string;
      voice_name?: string;
      reason?: string;
      preview_text?: string;
      preview_audio?: string;
    }>;
    error?: string;
  }> {
    const { data } = await this.client.put(`/tts/sessions/${sessionId}/voice/${encodeURIComponent(character)}`, params);
    return data;
  }

  /**
   * TTS 确认音色选择
   */
  async confirmTTSVoices(sessionId: string): Promise<{
    success: boolean;
    session_id: string;
    message: string;
    voice_mapping_count: number;
  }> {
    const { data } = await this.client.post(`/tts/sessions/${sessionId}/voice/confirm`);
    return data;
  }

  /**
   * TTS 批量合成
   */
  async synthesizeTTS(sessionId: string): Promise<{
    success: boolean;
    session_id: string;
    audio_files: string[];
    merged_audio?: string;
    output_dir?: string;
    error?: string;
  }> {
    const { data } = await this.client.post(`/tts/sessions/${sessionId}/synthesize`);
    return data;
  }

  /**
   * 获取 TTS 音色列表
   */
  async getTTSVoices(params: {
    gender?: string;
    category?: string;
    search?: string;
    limit?: number;
  } = {}): Promise<{
    success: boolean;
    voices: Array<{
      voice_id: string;
      name: string;
      gender: string;
      description?: string;
      tags?: string[];
      category?: string;
    }>;
    total: number;
  }> {
    const { data } = await this.client.get('/tts/voices', { params });
    return data;
  }

  /**
   * 获取 TTS 音色分类
   */
  async getTTSVoiceCategories(): Promise<{
    success: boolean;
    categories: Array<{
      category: string;
      name: string;
      description?: string;
      count: number;
    }>;
  }> {
    const { data } = await this.client.get('/tts/voices/categories');
    return data;
  }

  /**
   * 获取 TTS 音色详情
   */
  async getTTSVoiceDetail(voiceId: string): Promise<{
    success: boolean;
    voice: {
      voice_id: string;
      name: string;
      gender: string;
      description?: string;
      tags?: string[];
      category?: string;
    };
  }> {
    const { data } = await this.client.get(`/tts/voices/${encodeURIComponent(voiceId)}`);
    return data;
  }

  // =====================================================================
  //                           视频导出
  // =====================================================================

  /**
   * 提交视频导出任务
   */
  async exportVideo(params: {
    project_id: string;
    clips: Array<{
      source_path: string;
      asset_type: string;
      duration_seconds: number;
    }>;
    resolution?: string;
    fps?: number;
  }): Promise<{
    success: boolean;
    task_id: string;
    message: string;
  }> {
    const { data } = await this.client.post('/export/video', params);
    return data;
  }

  /**
   * 查询视频导出任务状态
   */
  async getExportStatus(taskId: string): Promise<{
    task_id: string;
    status: 'pending' | 'processing' | 'completed' | 'failed';
    progress: number;
    output_path?: string;
    error_message?: string;
  }> {
    const { data } = await this.client.get(`/export/video/${taskId}/status`);
    return data;
  }

  // ========== 项目日志 ==========

  /**
   * 获取项目历史日志
   * @param projectId 项目 UUID
   * @param limit 返回数量限制
   */
  async getProjectLogs(projectId: string, limit: number = 5000): Promise<{
    success: boolean;
    data?: {
      logs: Array<{
        id: number;
        project_id: string;
        message: string;
        level: string;
        timestamp: string;
      }>;
      total: number;
    };
    error?: string;
  }> {
    const { data } = await this.client.get(`/projects/${projectId}/logs`, {
      params: { limit },
    });
    return data;
  }

  /**
   * 清空项目日志
   * @param projectId 项目 UUID
   */
  async clearProjectLogs(projectId: string): Promise<{
    success: boolean;
    data?: { deleted_count: number };
    error?: string;
  }> {
    const { data } = await this.client.delete(`/projects/${projectId}/logs`);
    return data;
  }
}

export const api = new ApiService();
