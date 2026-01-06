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
  ImportAnalysisRequest,
  ImportAnalysisResponse,
  EntitiesListResponse,
  StoryboardListResponse,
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
  ProjectListResponse,
  CreateProjectRequest,
  CreateProjectResponse,
  DeleteProjectResponse,
  // 公共资源库类型
  PublicLibraryStatsResponse,
  PublicCharacterListResponse,
  PublicPropListResponse,
  PublicSceneListResponse,
  PublicStyleListResponse,
  PublicResourceDetailResponse,
  PopularResourcesResponse,
  // 项目资源列表类型（新接口）
  ProjectDetailResponse,
  ProjectCharacterListResponse,
  ProjectPropListResponse,
  ProjectSceneListResponse,
  ProjectShotListResponse,
  ProjectStyleResponse,
  StyleTemplateListResponse,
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

  // ========== 项目管理 ==========

  /**
   * 获取项目列表
   * 
   * @param status 可选状态筛选 (draft/active/completed/archived)
   * @param limit 返回数量限制 (1-100)
   * @returns 项目列表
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
   * 创建新项目
   * 
   * @param request 创建项目请求
   * @returns 创建结果
   */
  async createProject(request: CreateProjectRequest): Promise<CreateProjectResponse> {
    const { data } = await this.client.post<CreateProjectResponse>('/projects', request);
    return data;
  }

  /**
   * 删除项目
   * 
   * @param projectId 项目 UUID
   * @param confirm 确认删除
   * @returns 删除结果
   */
  async deleteProject(projectId: string, confirm: boolean = true): Promise<DeleteProjectResponse> {
    const { data } = await this.client.delete<DeleteProjectResponse>(
      `/projects/${projectId}`,
      { params: { confirm } }
    );
    return data;
  }

  /**
   * 选择当前项目
   * 
   * @param projectId 项目 UUID
   * @returns 操作结果
   */
  async selectProject(projectId: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.post(`/projects/${projectId}/select`);
    return data;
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

    fetch(`${API_BASE}/api/novel-analyzer/run/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        project_id: projectId,
        save_to_db: saveToDb,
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

        // 解析 SSE 事件
        const parseEvent = (eventText: string): void => {
          const lines = eventText.split('\n');
          
          for (const line of lines) {
            if (line.startsWith('data: ')) {
              const content = line.slice(6);
              if (!content) continue;

              try {
                const event = JSON.parse(content);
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
                    break;
                  case 'error':
                    callbacks.onError?.(eventData.error || '分析失败');
                    break;
                }
              } catch (e) {
                // 忽略解析错误
              }
            }
          }
        };

        console.log('[SSE] Starting to read stream...');
        while (true) {
          const { done, value } = await reader.read();

          if (value) {
            const chunk = decoder.decode(value, { stream: true });
            buffer += chunk;
            console.log('[SSE] Received chunk:', chunk.length, 'bytes');
          }

          // SSE 事件以 \n\n 分隔
          let eventEnd = buffer.indexOf('\n\n');
          while (eventEnd !== -1) {
            const eventText = buffer.slice(0, eventEnd);
            buffer = buffer.slice(eventEnd + 2);

            if (eventText.trim()) {
              console.log('[SSE] Parsing event:', eventText.slice(0, 100));
              parseEvent(eventText);
            }

            eventEnd = buffer.indexOf('\n\n');
          }

          if (done) {
            console.log('[SSE] Stream done');
            // 流结束，处理 buffer 中剩余的内容
            if (buffer.trim()) {
              parseEvent(buffer);
            }
            break;
          }
        }
      })
      .catch((error) => {
        if (error.name !== 'AbortError') {
          callbacks.onError?.(error.message || '请求失败');
        }
      });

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
      } catch { }
    });

    eventSource.addEventListener('progress', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
          phase: data.phase,
        });
      } catch { }
    });

    eventSource.addEventListener('log', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onLog(data.message, data.level);
      } catch { }
    });

    eventSource.addEventListener('phase_start', (e) => {
      try {
        const data = JSON.parse(e.data);
        if (callbacks.onPhaseStart) {
          callbacks.onPhaseStart(data.phase, data.message);
        }
      } catch { }
    });

    eventSource.addEventListener('phase_result', (e) => {
      try {
        const data = JSON.parse(e.data);
        if (callbacks.onPhaseResult) {
          callbacks.onPhaseResult(data.phase, data.result);
        }
      } catch { }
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
   * @param request 生成请求参数（size, model）
   * @returns 生成响应
   */
  async generateCharacterImage(
    analysisId: string,
    characterId: number,
    request: CharacterImageGenerateRequest = {}
  ): Promise<{ success: boolean; message: string; asset_id?: string; image_url?: string; image_path?: string }> {
    const { data } = await this.client.post(
      `/assets/images/character`,
      null,
      {
        timeout: 180000,  // 3 分钟超时
        params: {
          character_id: characterId,
          analysis_id: analysisId,
          model: request.model || 'seedream-4.5',
          size: request.size || '2K',
          category: 'portrait',
          aspect_ratio: '3:4',
        }
      }
    );
    return {
      success: data.success,
      message: data.message,
      asset_id: data.asset_id,
      image_url: data.asset?.file_url,
      image_path: data.asset?.file_path,
    };
  }

  /**
   * 生成场景图片（统一素材中心接口）
   * 
   * @param analysisId 分析任务 ID
   * @param sceneId 场景 ID
   * @param request 生成请求参数（size, aspect_ratio, model）
   * @returns 生成响应
   */
  async generateSceneImage(
    analysisId: string,
    sceneId: number,
    request: SceneImageGenerateRequest = {}
  ): Promise<{ success: boolean; message: string; asset_id?: string; image_url?: string; image_path?: string }> {
    const { data } = await this.client.post(
      `/assets/images/scene`,
      null,
      {
        timeout: 180000,  // 3 分钟超时
        params: {
          scene_id: sceneId,
          analysis_id: analysisId,
          model: request.model || 'seedream-4.5',
          size: request.size || '2K',
          aspect_ratio: request.aspect_ratio || '16:9',
        }
      }
    );
    return {
      success: data.success,
      message: data.message,
      asset_id: data.asset_id,
      image_url: data.asset?.file_url,
      image_path: data.asset?.file_path,
    };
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
    const { data } = await this.client.delete<CharacterDeleteResponse>(`/analysis/${analysisId}/characters/${characterId}`);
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
   * @param analysisId 分析任务 ID
   * @param shotId 镜头 ID
   * @param request 更新请求（景别、角度、运动、描述、提示词、角色、对白等）
   * @returns 更新响应
   */
  async updateShot(analysisId: string, shotId: number, request: ShotUpdateRequest): Promise<ShotUpdateResponse> {
    const { data } = await this.client.put<ShotUpdateResponse>(
      `/analysis/${analysisId}/shots/${shotId}`,
      request
    );
    return data;
  }

  /**
   * 删除分镜头
   * 
   * @param analysisId 分析任务 ID
   * @param shotId 镜头 ID
   * @returns 删除响应
   */
  async deleteShot(analysisId: string, shotId: number): Promise<ShotDeleteResponse> {
    const { data } = await this.client.delete<ShotDeleteResponse>(
      `/analysis/${analysisId}/shots/${shotId}`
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
      `/analysis/${analysisId}/scenes/${sceneId}/shots`,
      request
    );
    return data;
  }

  /**
   * 生成单个分镜头图片（统一素材中心接口）
   * 
   * @param analysisId 分析任务 ID
   * @param shotId 镜头 ID
   * @param request 生成请求参数
   * @returns 生成响应
   */
  async generateShotImage(
    analysisId: string,
    shotId: number,
    request: ShotImageGenerateRequest = {}
  ): Promise<ShotImageGenerateResponse> {
    const { data } = await this.client.post(
      `/assets/images/shot`,
      null,
      {
        timeout: 180000,  // 3 分钟超时
        params: {
          shot_id: shotId,
          analysis_id: analysisId,
          model: request.model || 'seedream-4.5',
          size: request.size || '2K',
          aspect_ratio: request.aspect_ratio || '16:9',
        }
      }
    );
    return {
      success: data.success,
      message: data.message,
      shot_id: shotId,
      image_url: data.asset?.file_url,
      image_path: data.asset?.file_path,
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
   * 创建后台任务，立即返回任务ID，通过 SSE 订阅进度
   * 
   * @param analysisId 分析任务 ID
   * @param request 批量生成请求参数
   * @returns 任务创建响应，包含 task_id
   */
  async batchGenerateShotImages(
    analysisId: string,
    request: BatchShotImageGenerateRequest = {}
  ): Promise<BatchShotImageTaskResponse> {
    const { data } = await this.client.post<BatchShotImageTaskResponse>(
      `/assets/images/shots/batch`,
      {
        shot_ids: request.shot_ids,
        scene_ids: request.scene_ids,
        pending_only: request.pending_only ?? true,
        model: request.model || 'seedream-4.5',
        size: request.size || '2K',
        aspect_ratio: request.aspect_ratio || '16:9',
        concurrency: request.concurrency || 3,
      },
      {
        params: { analysis_id: analysisId }
      }
    );
    return data;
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
   * 创建后台任务，立即返回任务ID，通过 SSE 订阅进度
   * 
   * @param analysisId 分析任务 ID
   * @param request 批量生成请求参数
   * @returns 任务创建响应，包含 task_id
   */
  async batchGenerateCharacterImages(
    analysisId: string,
    request: BatchCharacterImageGenerateRequest = {}
  ): Promise<BatchCharacterImageTaskResponse> {
    const { data } = await this.client.post<BatchCharacterImageTaskResponse>(
      `/assets/images/characters/batch`,
      {
        character_ids: request.character_ids,
        pending_only: request.pending_only ?? true,
        category: 'portrait',
        model: request.model || 'seedream-4.5',
        size: request.size || '2K',
        aspect_ratio: '3:4',
      },
      {
        params: { analysis_id: analysisId }
      }
    );
    return data;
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
   * 创建后台任务，立即返回任务ID，通过 SSE 订阅进度
   * 
   * @param analysisId 分析任务 ID
   * @param request 批量生成请求参数
   * @returns 任务创建响应，包含 task_id
   */
  async batchGenerateSceneImages(
    analysisId: string,
    request: BatchSceneImageGenerateRequest = {}
  ): Promise<BatchSceneImageTaskResponse> {
    const { data } = await this.client.post<BatchSceneImageTaskResponse>(
      `/assets/images/scenes/batch`,
      {
        scene_ids: request.scene_ids,
        pending_only: request.pending_only ?? true,
        model: request.model || 'seedream-4.5',
        size: request.size || '2K',
        aspect_ratio: request.aspect_ratio || '16:9',
      },
      {
        params: { analysis_id: analysisId }
      }
    );
    return data;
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

  // ========== 公共资源库 ==========

  /**
   * 获取公共资源库统计信息
   */
  async getPublicLibraryStats(): Promise<PublicLibraryStatsResponse> {
    const { data } = await this.client.get<PublicLibraryStatsResponse>('/public-library/stats');
    return data;
  }

  /**
   * 获取公共角色列表
   */
  async getPublicCharacters(params: {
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
  async getPublicCharacter(characterId: number): Promise<PublicResourceDetailResponse> {
    const { data } = await this.client.get<PublicResourceDetailResponse>(`/public-library/characters/${characterId}`);
    return data;
  }

  /**
   * 获取公共道具列表
   */
  async getPublicProps(params: {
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
  async getPublicProp(propId: number): Promise<PublicResourceDetailResponse> {
    const { data } = await this.client.get<PublicResourceDetailResponse>(`/public-library/props/${propId}`);
    return data;
  }

  /**
   * 获取公共场景列表
   */
  async getPublicScenes(params: {
    page?: number;
    page_size?: number;
    search?: string;
    category?: string;
    time_of_day?: string;
    weather?: string;
    tags?: string;
    builtin_only?: boolean;
  } = {}): Promise<PublicSceneListResponse> {
    const { data } = await this.client.get<PublicSceneListResponse>('/public-library/scenes', {
      params,
    });
    return data;
  }

  /**
   * 获取公共场景详情
   */
  async getPublicScene(sceneId: number): Promise<PublicResourceDetailResponse> {
    const { data } = await this.client.get<PublicResourceDetailResponse>(`/public-library/scenes/${sceneId}`);
    return data;
  }

  /**
   * 获取公共风格模板列表
   */
  async getPublicStyles(params: {
    page?: number;
    page_size?: number;
    search?: string;
    category?: string;
    tags?: string;
    builtin_only?: boolean;
  } = {}): Promise<PublicStyleListResponse> {
    const { data } = await this.client.get<PublicStyleListResponse>('/public-library/styles', {
      params,
    });
    return data;
  }

  /**
   * 获取公共风格模板详情
   */
  async getPublicStyle(styleId: number): Promise<PublicResourceDetailResponse> {
    const { data } = await this.client.get<PublicResourceDetailResponse>(`/public-library/styles/${styleId}`);
    return data;
  }

  /**
   * 获取热门资源
   * 
   * @param resourceType 资源类型 characters/props/scenes/styles
   * @param limit 返回数量限制
   */
  async getPopularResources(
    resourceType: 'characters' | 'props' | 'scenes' | 'styles',
    limit: number = 10
  ): Promise<PopularResourcesResponse> {
    const { data } = await this.client.get<PopularResourcesResponse>(
      `/public-library/popular/${resourceType}`,
      { params: { limit } }
    );
    return data;
  }

  // ========== 角色库（兼容旧接口） ==========

  /**
   * 获取角色库列表（兼容旧接口，内部调用公共角色库）
   * @deprecated 请使用 getPublicCharacters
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
    // 转换参数格式
    const result = await this.getPublicCharacters({
      page: params.page,
      page_size: params.page_size,
      search: params.search,
      gender: params.gender,
      category: params.character_type,
    });
    
    // 转换响应格式以兼容旧接口
    return {
      success: result.success,
      message: result.message,
      total: result.total,
      page: result.page,
      page_size: result.page_size,
      characters: result.characters.map(char => ({
        id: char.id,
        name: char.name,
        gender: char.gender,
        age_group: char.age,
        character_type: char.category,
        prompt: char.prompt,
        image_url: char.preview_image_path,
        image_path: char.preview_image_path,
        image_status: char.preview_image_path ? 'completed' : 'pending',
        project: {
          id: 0,
          name: '公共资源库',
        },
      })),
    };
  }

  /**
   * 获取角色库统计信息（兼容旧接口）
   * @deprecated 请使用 getPublicLibraryStats
   */
  async getCharacterLibraryStats(): Promise<CharacterLibraryStatsResponse> {
    const stats = await this.getPublicLibraryStats();
    return {
      success: stats.success,
      total_characters: stats.characters,
      total_projects: 1, // 公共资源库视为一个项目
      with_image_count: 0, // 需要额外查询
      gender_distribution: {},
      type_distribution: {},
    };
  }

  /**
   * 获取有角色的项目列表（兼容旧接口）
   * @deprecated 公共资源库不再按项目分组
   */
  async getCharacterLibraryProjects(): Promise<CharacterLibraryProjectsResponse> {
    return {
      success: true,
      projects: [{
        id: 0,
        name: '公共资源库',
        character_count: 0,
      }],
    };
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
      '/public-library/characters/batch-import',
      request
    );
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
   * @returns 用于取消请求的 AbortController
   */
  streamChatWithNovelProject(
    sessionId: string,
    message: string,
    callbacks: {
      onChunk: (content: string) => void;
      onDone: () => void;
      onError: (error: string) => void;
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
  async newNovelProjectConversation(sessionId: string): Promise<{ success: boolean; message: string; thread_id: string }> {
    const { data } = await this.client.post(`/novel-project/sessions/${sessionId}/new`);
    return data;
  }

  // ========== 项目资源列表 API（新接口） ==========

  /**
   * 获取项目完整详情
   * 
   * @param projectId 项目 UUID
   * @returns 项目详情，包括元数据、风格锚点、统计信息
   */
  async getProjectDetail(projectId: string): Promise<ProjectDetailResponse> {
    const { data } = await this.client.get<ProjectDetailResponse>(`/projects/${projectId}/detail`);
    return data;
  }

  /**
   * 获取项目角色列表
   * 
   * @param projectId 项目 UUID
   * @param params 查询参数
   * @returns 角色列表
   */
  async getProjectCharacters(
    projectId: string,
    params: {
      role_type?: string;
      gender?: string;
      name?: string;
      limit?: number;
    } = {}
  ): Promise<ProjectCharacterListResponse> {
    const { data } = await this.client.get<ProjectCharacterListResponse>(
      `/projects/${projectId}/characters`,
      { params }
    );
    return data;
  }

  /**
   * 获取项目道具列表
   * 
   * @param projectId 项目 UUID
   * @param params 查询参数
   * @returns 道具列表
   */
  async getProjectProps(
    projectId: string,
    params: {
      category?: string;
      significance?: string;
      owner_character_id?: number;
      name?: string;
      limit?: number;
    } = {}
  ): Promise<ProjectPropListResponse> {
    const { data } = await this.client.get<ProjectPropListResponse>(
      `/projects/${projectId}/props`,
      { params }
    );
    return data;
  }

  /**
   * 获取项目场景列表
   * 
   * @param projectId 项目 UUID
   * @param params 查询参数
   * @returns 场景列表
   */
  async getProjectScenes(
    projectId: string,
    params: {
      time_of_day?: string;
      weather?: string;
      name?: string;
      limit?: number;
    } = {}
  ): Promise<ProjectSceneListResponse> {
    const { data } = await this.client.get<ProjectSceneListResponse>(
      `/projects/${projectId}/scenes`,
      { params }
    );
    return data;
  }

  /**
   * 获取场景分镜列表
   * 
   * @param projectId 项目 UUID
   * @param sceneId 场景 ID
   * @param params 查询参数
   * @returns 分镜列表
   */
  async getSceneShots(
    projectId: string,
    sceneId: number,
    params: {
      shot_type?: string;
      has_dialogue?: boolean;
      limit?: number;
    } = {}
  ): Promise<ProjectShotListResponse> {
    const { data } = await this.client.get<ProjectShotListResponse>(
      `/projects/${projectId}/scenes/${sceneId}/shots`,
      { params }
    );
    return data;
  }

  /**
   * 获取项目所有分镜列表
   * 
   * @param projectId 项目 UUID
   * @param params 查询参数
   * @returns 分镜列表
   */
  async getProjectAllShots(
    projectId: string,
    params: {
      shot_type?: string;
      has_dialogue?: boolean;
      limit?: number;
    } = {}
  ): Promise<ProjectShotListResponse> {
    const { data } = await this.client.get<ProjectShotListResponse>(
      `/projects/${projectId}/shots`,
      { params }
    );
    return data;
  }

  /**
   * 获取项目完整分镜头列表（按场景分组）
   * 
   * @param projectId 项目 UUID
   * @returns 分镜头列表响应（按场景分组）
   */
  async getProjectStoryboard(projectId: string): Promise<StoryboardListResponse> {
    const { data } = await this.client.get<StoryboardListResponse>(
      `/projects/${projectId}/storyboard`
    );
    return data;
  }

  /**
   * 获取项目风格详情
   * 
   * @param projectId 项目 UUID
   * @returns 风格锚点详情
   */
  async getProjectStyle(projectId: string): Promise<ProjectStyleResponse> {
    const { data } = await this.client.get<ProjectStyleResponse>(`/projects/${projectId}/style`);
    return data;
  }

  /**
   * 更新项目风格
   * 
   * @param projectId 项目 UUID
   * @param styleData 风格数据
   * @returns 更新后的风格
   */
  async updateProjectStyle(
    projectId: string,
    styleData: {
      base_style?: string;
      art_style?: string;
      style_prompt?: string;
      negative_prompt?: string;
      lighting_style?: string;
      color_palette?: string[];
      character_style_keywords?: string;
      background_style_keywords?: string;
      reference_images?: string[];
    }
  ): Promise<ProjectStyleResponse> {
    const { data } = await this.client.put<ProjectStyleResponse>(
      `/projects/${projectId}/style`,
      styleData
    );
    return data;
  }

  /**
   * 应用风格模版
   * 
   * @param projectId 项目 UUID
   * @param templateId 模版 ID
   * @returns 应用后的风格
   */
  async applyStyleTemplate(projectId: string, templateId: number): Promise<ProjectStyleResponse> {
    const { data } = await this.client.post<ProjectStyleResponse>(
      `/projects/${projectId}/style/apply-template/${templateId}`
    );
    return data;
  }

  /**
   * 获取风格模版列表
   * 
   * @param params 查询参数
   * @returns 风格模版列表
   */
  async getStyleTemplates(params: {
    category?: string;
    builtin_only?: boolean;
    limit?: number;
  } = {}): Promise<StyleTemplateListResponse> {
    const { data } = await this.client.get<StyleTemplateListResponse>(
      `/projects/style-templates`,
      { params }
    );
    return data;
  }
}

export const api = new ApiService();
