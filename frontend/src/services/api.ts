import axios, { AxiosInstance } from 'axios';
import type { 
  ProjectResponse, 
  ProjectStatus, 
  RecentProjectsResponse,
  ChaptersListResponse,
  ChapterDetailResponse
} from '@/types/project';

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
}

export const api = new ApiService();

