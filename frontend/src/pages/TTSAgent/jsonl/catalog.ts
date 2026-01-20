/**
 * TTS Agent 组件 Catalog
 * 
 * 定义 json-render 允许使用的组件及其 props schema
 * 使用 zod 进行类型验证
 */

import { createCatalog } from '@json-render/core';
import { z } from 'zod';

/**
 * TTS 组件 Catalog
 * 
 * 包含以下组件：
 * - Container: 根容器
 * - StatusMessage: 状态消息（info/success/warning/error）
 * - ThinkingBlock: 思考/推理过程展示
 * - DialogueItem: 单条对话
 * - DialogueList: 对话列表容器
 * - VoiceMapping: 音色匹配结果
 * - AudioPlayer: 音频播放器
 * - Progress: 进度条
 * - TextChunk: 流式文本片段
 */
export const ttsCatalog = createCatalog({
  components: {
    // 根容器
    Container: {
      props: z.object({}),
      hasChildren: true,
    },

    // 状态消息
    StatusMessage: {
      props: z.object({
        type: z.enum(['info', 'success', 'warning', 'error']),
        message: z.string(),
        code: z.string().optional(),
      }),
    },

    // 思考过程
    ThinkingBlock: {
      props: z.object({
        content: z.string(),
      }),
    },

    // 对话条目
    DialogueItem: {
      props: z.object({
        index: z.number(),
        character: z.string(),
        text: z.string(),
        instruction: z.string().optional(),
        characterDesc: z.string().optional(),
        context: z.string().optional(),
      }),
    },

    // 对话列表
    DialogueList: {
      props: z.object({
        items: z.array(z.object({
          index: z.number(),
          character: z.string(),
          text: z.string(),
          instruction: z.string().optional(),
          characterDesc: z.string().optional(),
        })),
        inputType: z.enum(['topic', 'article', 'dialogue']).optional(),
      }),
    },

    // 音色匹配
    VoiceMapping: {
      props: z.object({
        character: z.string(),
        voiceId: z.string(),
        voiceName: z.string().optional(),
        reason: z.string().optional(),
        previewAudio: z.string().optional(),
      }),
    },

    // 音频播放器
    AudioPlayer: {
      props: z.object({
        index: z.number(),
        path: z.string(),
        duration: z.number().optional(),
        character: z.string().optional(),
        text: z.string().optional(),
      }),
    },

    // 进度条
    Progress: {
      props: z.object({
        current: z.number(),
        total: z.number(),
        percent: z.number(),
        message: z.string().optional(),
      }),
    },

    // 流式文本片段
    TextChunk: {
      props: z.object({
        content: z.string(),
      }),
    },
  },
});

export type TTSCatalog = typeof ttsCatalog;
