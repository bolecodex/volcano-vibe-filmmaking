/**
 * TTS Agent API 服务
 * 
 * 使用统一的 ApiService 进行请求，保持与其他模块一致
 */

import { api } from '@/services/api';
import type {
  SessionResponse,
  SessionListResponse,
  DialogueListResponse,
  VoiceMappingResponse,
  SynthesisResultResponse,
  VoiceListResponse,
  VoiceCategoryResponse,
  CreateSessionRequest,
  AnalyzeRequest,
  RefineDialogueRequest,
  UpdateDialogueRequest,
  RematchVoiceRequest,
  ChangeVoiceRequest,
  DialogueItem,
  TTSSession,
} from '../types/tts';

// ============================================================================
// TTS API 封装层 - 使用统一的 api 服务
// ============================================================================

export const ttsApi = {
  /**
   * 创建新会话
   */
  async createSession(data: CreateSessionRequest = {}): Promise<SessionResponse> {
    const result = await api.createTTSSession(data);
    return {
      session_id: result.session_id,
      status: result.status as SessionResponse['status'],
      project_id: result.project_id,
      dialogue_count: 0,
      voice_mapping_count: 0,
      audio_files_count: 0,
      created_at: result.created_at,
      updated_at: result.updated_at,
    };
  },

  /**
   * 获取会话列表
   */
  async listSessions(params: {
    project_id?: number;
    status?: string;
    search?: string;
    sort_by?: string;
    sort_order?: string;
    page?: number;
    page_size?: number;
  } = {}): Promise<SessionListResponse> {
    return api.listTTSSessions(params) as Promise<SessionListResponse>;
  },

  /**
   * 获取会话详情
   */
  async getSession(sessionId: string): Promise<SessionResponse> {
    return api.getTTSSession(sessionId) as Promise<SessionResponse>;
  },

  /**
   * 获取会话完整数据
   */
  async getSessionFull(sessionId: string): Promise<{ success: boolean } & TTSSession> {
    const result = await api.getTTSSessionFull(sessionId);
    return result as { success: boolean } & TTSSession;
  },

  /**
   * 删除会话
   */
  async deleteSession(sessionId: string): Promise<{ success: boolean; message: string }> {
    return api.deleteTTSSession(sessionId);
  },

  // ============================================================================
  // 阶段一：对话分析 API
  // ============================================================================

  /**
   * 分析输入（SSE 流式）
   */
  analyzeStream(
    sessionId: string,
    data: AnalyzeRequest,
    callbacks: {
      onChunk?: (chunk: string) => void;
      onDialogue?: (dialogue: DialogueItem) => void;
      onComplete?: (result: DialogueListResponse) => void;
      onError?: (error: string) => void;
      onStart?: () => void;
    }
  ): { abort: () => void; promise: Promise<DialogueListResponse> } {
    const { abort, promise } = api.streamTTSAnalyze(sessionId, data.user_input, {
      onStart: callbacks.onStart,
      onChunk: callbacks.onChunk,
      onDialogue: callbacks.onDialogue,
      onComplete: (result) => {
        const dialogueResponse: DialogueListResponse = {
          success: result.success,
          session_id: result.session_id,
          input_type: result.input_type,
          dialogue_list: result.dialogue_list as DialogueItem[],
        };
        callbacks.onComplete?.(dialogueResponse);
      },
      onError: callbacks.onError,
    });

    return {
      abort,
      promise: new Promise((resolve, reject) => {
        promise.then(() => {
          // 返回一个空的成功响应，实际数据通过 onComplete 回调传递
          resolve({
            success: true,
            session_id: sessionId,
            dialogue_list: [],
          });
        }).catch(reject);
      }),
    };
  },

  /**
   * 分析输入（非流式，兼容旧版）
   */
  async analyze(sessionId: string, data: AnalyzeRequest): Promise<DialogueListResponse> {
    return new Promise((resolve, reject) => {
      const { promise } = this.analyzeStream(sessionId, data, {
        onError: (error) => reject(new Error(error)),
      });
      promise.then(resolve).catch(reject);
    });
  },

  /**
   * 对话式修改
   */
  async refineDialogue(
    sessionId: string,
    data: RefineDialogueRequest
  ): Promise<DialogueListResponse> {
    const result = await api.refineTTSDialogue(sessionId, data);
    return result as DialogueListResponse;
  },

  /**
   * 手动更新对话列表
   */
  async updateDialogue(
    sessionId: string,
    data: UpdateDialogueRequest
  ): Promise<DialogueListResponse> {
    const result = await api.updateTTSDialogue(sessionId, data.dialogue_list);
    return result as DialogueListResponse;
  },

  /**
   * 确认对话列表
   */
  async confirmDialogue(sessionId: string): Promise<{
    success: boolean;
    session_id: string;
    message: string;
    dialogue_count: number;
  }> {
    return api.confirmTTSDialogue(sessionId);
  },

  // ============================================================================
  // 阶段二：音色匹配 API
  // ============================================================================

  /**
   * 匹配音色
   */
  async matchVoices(sessionId: string): Promise<VoiceMappingResponse> {
    const result = await api.matchTTSVoices(sessionId);
    return result as VoiceMappingResponse;
  },

  /**
   * 对话式重新匹配
   */
  async rematchVoice(
    sessionId: string,
    data: RematchVoiceRequest
  ): Promise<VoiceMappingResponse> {
    const result = await api.rematchTTSVoice(sessionId, data);
    return result as VoiceMappingResponse;
  },

  /**
   * 手动更换音色
   */
  async changeVoice(
    sessionId: string,
    character: string,
    data: ChangeVoiceRequest
  ): Promise<VoiceMappingResponse> {
    const result = await api.changeTTSVoice(sessionId, character, data);
    return result as VoiceMappingResponse;
  },

  /**
   * 确认音色选择
   */
  async confirmVoices(sessionId: string): Promise<{
    success: boolean;
    session_id: string;
    message: string;
    voice_mapping_count: number;
  }> {
    return api.confirmTTSVoices(sessionId);
  },

  // ============================================================================
  // 阶段三：批量合成 API
  // ============================================================================

  /**
   * 批量合成
   */
  async synthesize(sessionId: string): Promise<SynthesisResultResponse> {
    const result = await api.synthesizeTTS(sessionId);
    return result as SynthesisResultResponse;
  },

  // ============================================================================
  // 音色查询 API
  // ============================================================================

  /**
   * 获取音色列表
   */
  async getVoices(params: {
    gender?: string;
    category?: string;
    search?: string;
    limit?: number;
  } = {}): Promise<VoiceListResponse> {
    const result = await api.getTTSVoices(params);
    return result as VoiceListResponse;
  },

  /**
   * 获取音色分类
   */
  async getVoiceCategories(): Promise<VoiceCategoryResponse> {
    const result = await api.getTTSVoiceCategories();
    return result as VoiceCategoryResponse;
  },

  /**
   * 获取音色详情
   */
  async getVoiceDetail(voiceId: string): Promise<{ success: boolean; voice: any }> {
    return api.getTTSVoiceDetail(voiceId);
  },
};

export default ttsApi;
