import axios, { AxiosInstance } from 'axios';
import type { 
  ProjectResponse, 
  ProjectStatus, 
  RecentProjectsResponse,
  ChaptersListResponse,
  ChapterDetailResponse
} from '@/types/project';
import type {
  CharactersListResponse,
  CharacterDetailResponse,
  CharacterUpdateResponse,
  CharacterCreateResponse,
  CharacterDeleteResponse,
  CharacterCreateRequest,
  CharacterUpdateRequest,
  FilteredCharactersListResponse,
  CharacterRestoreResponse,
  RelationshipsListResponse,
  RelationshipInfo,
  RelationshipUpdateRequest,
  RelationshipUpdateResponse,
  CharacterStatusResponse,
  CharacterRunResponse,
} from '@/types/character';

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
   * 打开项目文件夹
   */
  async openProject(path: string) {
    const { data } = await this.client.post<ProjectResponse>('/projects/open', { path });
    return data;
  }

  /**
   * 关闭当前项目
   */
  async closeProject() {
    const { data } = await this.client.post<ProjectResponse>('/projects/close');
    return data;
  }

  /**
   * 获取当前项目信息
   */
  async getCurrentProject() {
    const { data } = await this.client.get<ProjectResponse>('/projects/current');
    return data;
  }

  /**
   * 获取最近项目列表
   */
  async getRecentProjects(limit: number = 10) {
    const { data } = await this.client.get<RecentProjectsResponse>('/projects/recent', {
      params: { limit },
    });
    return data;
  }

  /**
   * 检查项目状态
   */
  async checkProjectStatus(path: string) {
    const { data } = await this.client.get<ProjectStatus>('/projects/check', {
      params: { path },
    });
    return data;
  }

  /**
   * 上传小说文件
   */
  async uploadNovel(file: File, encoding: string = 'utf-8') {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('encoding', encoding);

    const { data } = await this.client.post('/projects/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return data;
  }

  /**
   * 通过文件路径上传小说
   */
  async uploadNovelByPath(filePath: string, encoding: string = 'utf-8') {
    const { data } = await this.client.post('/projects/upload-by-path', {
      file_path: filePath,
      encoding,
    });
    return data;
  }

  /**
   * 切割章节
   */
  async splitChapters() {
    const { data } = await this.client.post('/projects/split-chapters', null, {
      timeout: 800000, // 800秒超时，章节切割可能耗时较长
    });
    return data;
  }

  /**
   * 重新切割章节
   */
  async resplitChapters() {
    const { data } = await this.client.post('/projects/resplit-chapters', null, {
      timeout: 800000, // 800秒超时，章节切割可能耗时较长
    });
    return data;
  }

  // ========== 章节管理 ==========

  /**
   * 获取章节列表
   */
  async getChaptersList() {
    const { data } = await this.client.get<ChaptersListResponse>('/projects/chapters');
    return data;
  }

  /**
   * 获取章节内容
   */
  async getChapterContent(chapterIndex: number) {
    const { data } = await this.client.get<ChapterDetailResponse>(`/projects/chapters/${chapterIndex}`);
    return data;
  }

  // ========== 分析状态 ==========

  /**
   * 获取角色分析状态
   */
  async getCharactersStatus(): Promise<CharacterStatusResponse> {
    const { data } = await this.client.get<CharacterStatusResponse>('/characters/status');
    return data;
  }

  /**
   * 获取世界观分析状态
   */
  async getWorldbuildingStatus() {
    const { data } = await this.client.get('/worldbuilding/status');
    return data;
  }

  /**
   * 获取叙事分析状态
   */
  async getNarrativeStatus() {
    const { data } = await this.client.get('/narrative/status');
    return data;
  }

  // ========== 分析任务 ==========

  /**
   * 运行角色提取
   */
  async runCharacterExtraction(): Promise<CharacterRunResponse> {
    const { data } = await this.client.post<CharacterRunResponse>('/characters/run', null, {
      timeout: 600000, // 10分钟超时
    });
    return data;
  }

  // ========== 角色管理 ==========

  /**
   * 获取角色列表
   */
  async getCharactersList(): Promise<CharactersListResponse> {
    const { data } = await this.client.get<CharactersListResponse>('/characters');
    return data;
  }

  /**
   * 获取角色详情
   */
  async getCharacterDetail(characterId: string): Promise<CharacterDetailResponse> {
    const { data } = await this.client.get<CharacterDetailResponse>(`/characters/${characterId}`);
    return data;
  }

  /**
   * 更新角色信息
   */
  async updateCharacter(characterId: string, updateData: CharacterUpdateRequest): Promise<CharacterUpdateResponse> {
    const { data } = await this.client.put<CharacterUpdateResponse>(`/characters/${characterId}`, updateData);
    return data;
  }

  /**
   * 创建角色
   */
  async createCharacter(characterData: CharacterCreateRequest): Promise<CharacterCreateResponse> {
    const { data } = await this.client.post<CharacterCreateResponse>('/characters', characterData);
    return data;
  }

  /**
   * 删除角色
   */
  async deleteCharacter(characterId: string): Promise<CharacterDeleteResponse> {
    const { data } = await this.client.delete<CharacterDeleteResponse>(`/characters/${characterId}`);
    return data;
  }

  /**
   * 获取被过滤角色列表
   */
  async getFilteredCharacters(): Promise<FilteredCharactersListResponse> {
    const { data } = await this.client.get<FilteredCharactersListResponse>('/characters/filtered/list');
    return data;
  }

  /**
   * 恢复被过滤角色
   */
  async restoreFilteredCharacter(name: string): Promise<CharacterRestoreResponse> {
    const { data } = await this.client.post<CharacterRestoreResponse>(`/characters/filtered/${encodeURIComponent(name)}/restore`);
    return data;
  }

  // ========== 角色关系管理 ==========

  /**
   * 获取关系列表
   */
  async getRelationshipsList(): Promise<RelationshipsListResponse> {
    const { data } = await this.client.get<RelationshipsListResponse>('/characters/relationships/list');
    return data;
  }

  /**
   * 更新关系
   */
  async updateRelationship(fromId: string, toId: string, updateData: RelationshipUpdateRequest): Promise<RelationshipUpdateResponse> {
    const { data } = await this.client.put<RelationshipUpdateResponse>(
      `/characters/relationships/${fromId}/${toId}`,
      updateData
    );
    return data;
  }

  /**
   * 删除关系
   */
  async deleteRelationship(fromId: string, toId: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/characters/relationships/${fromId}/${toId}`);
    return data;
  }

  /**
   * 创建关系
   */
  async createRelationship(relationship: RelationshipInfo): Promise<{ success: boolean; message: string; relationship?: RelationshipInfo }> {
    const { data } = await this.client.post('/characters/relationships', relationship);
    return data;
  }

  /**
   * 运行世界观分析
   */
  async runWorldbuildingExtraction() {
    const { data } = await this.client.post('/worldbuilding/run', null, {
      timeout: 600000,
    });
    return data;
  }

  /**
   * 运行叙事分析
   */
  async runNarrativeExtraction() {
    const { data } = await this.client.post('/narrative/run', null, {
      timeout: 600000,
    });
    return data;
  }

  // ========== 任务管理 ==========

  /**
   * 获取任务状态
   */
  async getTaskStatus(taskId: string) {
    const { data } = await this.client.get(`/tasks/${taskId}`);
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
      try {
        const data = JSON.parse(e.data);
        callbacks.onComplete(data);
      } catch {
        callbacks.onComplete({});
      }
    });

    eventSource.addEventListener('error', (e: any) => {
      if (e.data) {
        try {
          const data = JSON.parse(e.data);
          callbacks.onError(data.error || '任务失败');
        } catch {
          callbacks.onError('任务失败');
        }
      } else {
        callbacks.onError('连接错误');
      }
    });

    eventSource.onerror = () => {
      // 连接错误时不立即报错，可能是正常关闭
    };

    return eventSource;
  }
}

export const api = new ApiService();

