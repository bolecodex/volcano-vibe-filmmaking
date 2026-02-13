/**
 * ProjectWorkbench - 统一工作台页面
 * 
 * 将 ExecutionDetail（agent流式输出）与 EntityManager（主体管理）融合
 * 
 * 功能：
 * - 4个Tab统一管理：美术风格、角色列表、场景列表、分镜头列表
 * - Agent运行时自动切换到对应Tab
 * - 底部始终保留可折叠的日志面板
 */
import React, { useState, useEffect, useCallback, useRef } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowLeft,
  ArrowUp,
  Loader2,
  Palette,
  Users,
  MapPin,
  Film,
  Package,
  Check,
  AlertCircle,
  Bot,
  RotateCcw,
  X,
  Maximize2,
  Minimize2,
  Play,
  FileText,
  History,
  ChevronLeft,
  Clock,
  MessageSquare,
  Wrench,
  CheckCircle2,
  XCircle,
  Scissors,
} from 'lucide-react';
import { api } from '@/services/api';
import { useNotificationContext } from '@/contexts/NotificationContext';
import { usePageContext } from '@/contexts/PageContext';
import { SSE_EVENTS, type AssetGeneratedPayload, type AssetFailedPayload } from '@/constants/sseEvents';
import type {
  NovelAnalysisResult,
  CharacterWithImages,
  SceneWithImages,
  StoryboardSceneDetail,
  NovelProjectSessionInfo,
  TokenUsageInfo,
} from '@/types/novelAnalyzer';
import type { TabType as PageTabType } from '@/types/pageContext';

// 子组件
import LogPanel from './components/LogPanel';
import StyleTab from './components/tabs/StyleTab';
import CharactersTab from './components/tabs/CharactersTab';
import ScenesTab from './components/tabs/ScenesTab';
import StoryboardTab from './components/tabs/StoryboardTab';
import PropsTab from './components/tabs/PropsTab';
import ScreenplayTab from './components/tabs/ScreenplayTab';
import EditorTab from './components/tabs/EditorTab';
import FloatingSourcePanel from '@/components/FloatingSourcePanel';
import type { SceneAssetGroup, ShotAsset } from './components/tabs/EditorTab/types';

// ========== 类型定义 ==========

// Tab 类型
type TabType = 'screenplay' | 'style' | 'characters' | 'props' | 'scenes' | 'storyboard' | 'editor';

// Tab 状态
type TabStatus = 'pending' | 'running' | 'completed' | 'error';

// Tab 配置
interface TabConfig {
  id: TabType;
  label: string;
  icon: React.ReactNode;
  phase: string; // 对应的 agent phase
}

// 日志项
interface LogItem {
  id: string;
  message: string;
  level: string;
  timestamp: Date;
}

// 样式数据
interface StyleData {
  synopsis?: {
    title?: string;
    genre?: string;
    summary?: string;
    core_conflict?: string;
    themes?: string[];
  };
  style?: {
    base_style?: string;
    matched_style_name?: string;
    matched_style_description?: string;
    matched_style_image?: string;
    style_keywords?: string[];
    detailed_prompt?: string;
    detailed_description?: string;
    mood?: string;
  };
}

// ========== Tab 配置 ==========
const TAB_CONFIG: TabConfig[] = [
  { id: 'screenplay', label: '剧本', icon: <FileText size={16} />, phase: 'phase1' },
  { id: 'style', label: '美术风格', icon: <Palette size={16} />, phase: 'phase1' },
  { id: 'characters', label: '角色列表', icon: <Users size={16} />, phase: 'phase2' },
  { id: 'props', label: '道具列表', icon: <Package size={16} />, phase: 'phase2' },
  { id: 'scenes', label: '场景列表', icon: <MapPin size={16} />, phase: 'phase2' },
  { id: 'storyboard', label: '分镜头列表', icon: <Film size={16} />, phase: 'phase4' },
  { id: 'editor', label: '剪辑', icon: <Scissors size={16} />, phase: 'phase5' },
];

// ========== 工具函数 ==========
const formatTime = (timeStr: string) => {
  try {
    const date = new Date(timeStr);
    return date.toLocaleString('zh-CN', {
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return timeStr;
  }
};

const getFileName = (path?: string) => {
  if (!path) return '未知来源';
  const parts = path.split(/[/\\]/);
  return parts[parts.length - 1] || path;
};

// ========== 主组件 ==========
export default function ProjectWorkbenchPage() {
  const navigate = useNavigate();
  const { projectId } = useParams<{ projectId: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const tabFromUrl = searchParams.get('tab') as TabType | null;

  // ========== 基础状态 ==========
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string>('');
  const [storyTitle, setStoryTitle] = useState<string>('');

  // ========== Agent 执行状态 ==========
  const [isLiveMode, setIsLiveMode] = useState(false);
  const [currentPhase, setCurrentPhase] = useState<string>('');
  const [progress, setProgress] = useState(0);
  const [isCompleted, setIsCompleted] = useState(false);

  // ========== Tab 状态 ==========
  // 从 URL 参数初始化 tab，如果无效则默认为 'screenplay'
  const validTabs: TabType[] = ['screenplay', 'style', 'characters', 'props', 'scenes', 'storyboard', 'editor'];
  const initialTab = tabFromUrl && validTabs.includes(tabFromUrl) ? tabFromUrl : 'screenplay';
  const [activeTab, setActiveTab] = useState<TabType>(initialTab);

  // 获取 PageContext 用于同步当前 tab
  const { setTab: setPageContextTab } = usePageContext();

  // Tab 切换时同步 URL 和 PageContext
  const handleTabChange = useCallback((tab: TabType) => {
    setActiveTab(tab);
    setPageContextTab(tab); // 同步到 PageContext
    setSearchParams((prev) => {
      const newParams = new URLSearchParams(prev);
      newParams.set('tab', tab);
      return newParams;
    }, { replace: true });
  }, [setSearchParams, setPageContextTab]);

  // 初始化时也同步 PageContext
  useEffect(() => {
    setPageContextTab(activeTab);
  }, []);
  const [tabStatus, setTabStatus] = useState<Record<TabType, TabStatus>>({
    screenplay: 'pending',
    style: 'pending',
    characters: 'pending',
    props: 'pending',
    scenes: 'pending',
    storyboard: 'pending',
    editor: 'pending',
  });

  // ========== 数据状态 ==========
  const [styleData, setStyleData] = useState<StyleData | null>(null);
  const [characters, setCharacters] = useState<CharacterWithImages[]>([]);
  const [props, setProps] = useState<any[]>([]);
  const [scenes, setScenes] = useState<SceneWithImages[]>([]);
  const [storyboardScenes, setStoryboardScenes] = useState<StoryboardSceneDetail[]>([]);
  const [analysisId, setAnalysisId] = useState<string | null>(projectId || null);
  const [screenplayRefreshTrigger, setScreenplayRefreshTrigger] = useState(0);
  
  // ========== SSE 全局监听状态 ==========
  const { subscribe } = useNotificationContext();
  
  // 各实体类型的数据脏标记（用于懒加载刷新）
  const [staleData, setStaleData] = useState<{
    characters: boolean;
    props: boolean;
    scenes: boolean;
    shots: boolean;
  }>({
    characters: false,
    props: false,
    scenes: false,
    shots: false,
  });

  // ========== 日志状态 ==========
  const [logs, setLogs] = useState<LogItem[]>([]);
  const [isLogPanelExpanded, setIsLogPanelExpanded] = useState(true);
  const logIdCounter = useRef(0);

  // ========== 项目助手状态 ==========
  // 助手面板始终显示，只记录折叠状态
  const [isChatCollapsed, setIsChatCollapsed] = useState(false);
  const [isChatMaximized, setIsChatMaximized] = useState(false);

  // ========== 原文查看状态 ==========
  const [showSourceContent, setShowSourceContent] = useState(false);
  const [sourceContent, setSourceContent] = useState<string | null>(null);
  const [screenplayForPanel, setScreenplayForPanel] = useState<string | null>(null);
  const [isLoadingSource, setIsLoadingSource] = useState(false);

  // ========== 页面上下文状态（用于传递给 Agent） ==========
  const [focusedEntity, setFocusedEntity] = useState<{ type: string; id: number; name?: string } | undefined>(undefined);
  const [selectedEntities, setSelectedEntities] = useState<Array<{ type: string; id: number; name?: string }>>([]);

  // ========== Refs ==========
  const eventSourceRef = useRef<EventSource | null>(null);
  const analysisAbortRef = useRef<AbortController | null>(null);
  const lastLoadedIdRef = useRef<string | null>(null);
  const hasStartedAnalysis = useRef(false);
  const tokenBufferRef = useRef<string>('');  // 用于累积 token 输出

  // ========== 加载历史日志 ==========
  const loadHistoryLogs = useCallback(async (pid: string) => {
    try {
      const response = await api.getProjectLogs(pid);
      if (response.success && response.data?.logs?.length) {
        const historyLogs: LogItem[] = response.data.logs.map((log, idx) => ({
          id: `history-${idx}`,
          message: log.message,
          level: log.level || 'info',
          timestamp: log.timestamp ? new Date(log.timestamp) : new Date(),
        }));
        setLogs(historyLogs);
        logIdCounter.current = historyLogs.length;
      }
    } catch (err) {
      console.error('[LOGS] Failed to load history logs:', err);
    }
  }, []);

  // ========== 添加日志 ==========
  const addLog = useCallback((message: string, level: string = 'info') => {
    const newLog: LogItem = {
      id: `log-${logIdCounter.current++}`,
      message,
      level,
      timestamp: new Date(),
    };
    setLogs((prev) => [...prev, newLog]);
  }, []);

  // ========== 清空日志 ==========
  const clearLogs = useCallback(() => {
    setLogs([]);
    logIdCounter.current = 0;
    // 同步清空后端持久化的日志
    if (projectId) {
      api.clearProjectLogs(projectId).catch((err) => {
        console.error('[LOGS] Failed to clear logs from backend:', err);
      });
    }
  }, [projectId]);

  // ========== 更新 Tab 状态 ==========
  const updateTabStatus = useCallback((tab: TabType, status: TabStatus) => {
    setTabStatus((prev) => ({ ...prev, [tab]: status }));
  }, []);

  // ========== 加载项目风格数据 ==========
  const loadStyleData = useCallback(async (id: string) => {
    try {
      const response = await api.getProjectStyle(id);
      if (response.success && response.data) {
        const styleInfo = response.data;
        // 只有当确实有风格数据时才设置（检查关键字段是否有值）
        const hasStyleData = !!(
          styleInfo.base_style || 
          styleInfo.art_style || 
          styleInfo.style_prompt ||
          styleInfo.template_name
        );
        
        if (hasStyleData) {
          // API 返回的字段：base_style, template_name, template_preview_image, style_prompt, art_style 等
          setStyleData((prev) => ({
            ...prev,
            style: {
              base_style: styleInfo.base_style || styleInfo.art_style,
              matched_style_name: styleInfo.template_name || styleInfo.base_style,
              matched_style_description: styleInfo.art_style,
              matched_style_image: styleInfo.template_preview_image,  // 模板预览图
              preview_image_path: styleInfo.template_preview_image,   // 兼容字段
              style_keywords: styleInfo.color_palette,
              detailed_prompt: styleInfo.style_prompt,
              detailed_description: styleInfo.art_style,
            },
          }));
          updateTabStatus('style', 'completed');
        }
        // 如果没有数据，保持 tab 状态为 pending，不设置 styleData.style
      }
    } catch (err) {
      console.error('加载风格数据失败:', err);
    }
  }, [updateTabStatus]);

  // ========== 加载项目基本信息 ==========
  const loadProjectInfo = useCallback(async (id: string) => {
    try {
      const response = await api.getProjectDetail(id);
      if (response.success && response.data) {
        const project = response.data;
        if (project.name) {
          setStoryTitle(project.name);
        }
        // 只有当有 meta 数据（Agent 分析后才有）时才设置 synopsis
        // meta 包含 genre、synopsis、themes 等分析结果
        if (project.meta && (project.meta.genre || project.meta.synopsis || project.meta.themes?.length)) {
          setStyleData((prev) => ({
            ...prev,
            synopsis: {
              title: project.name,
              summary: project.meta?.synopsis || project.description,
              genre: project.meta?.genre,
              themes: project.meta?.themes,
            },
          }));
        }
        // 如果有 screenplay 数据，设置 tab 状态为 completed（页面刷新后恢复状态）
        if (project.screenplay) {
          updateTabStatus('screenplay', 'completed');
        }
      }
    } catch (err) {
      console.error('加载项目信息失败:', err);
    }
  }, [updateTabStatus]);

  // ========== 加载实体数据 ==========
  // updateStatus: 是否更新 Tab 状态（分析进行中时应传 false，避免提前设置为 completed）
  const loadEntities = useCallback(async (id: string, updateStatus: boolean = true) => {
    try {
      // 使用新的项目资源 API - 并行加载所有数据
      const [charactersResponse, propsResponse, scenesResponse, storyboardResponse] = await Promise.all([
        api.getProjectCharacters(id).catch(() => ({ success: false, data: [], total: 0 })),
        api.getProjectProps(id).catch(() => ({ success: false, data: [], total: 0 })),
        api.getProjectScenes(id).catch(() => ({ success: false, data: [], total: 0 })),
        api.getProjectStoryboard(id).catch(() => ({ success: false, data: { scenes: [] } })),
      ]);

      // 处理角色数据 - API 返回 data 字段而不是 characters
      if (charactersResponse.success && charactersResponse.data) {
        // 转换为 CharacterWithImages 格式
        const characterData = charactersResponse.data.map((c: any) => ({
          id: c.id,
          elementCtx: {
            name: c.name,
            gender: c.gender,
            ageGroup: c.age,
            prompt: c.prompt,
          },
          name: c.name,
          gender: c.gender,
          age: c.age,
          age_group: c.age,
          appearance: c.appearance,  // 中文外貌描述
          personality: c.personality,  // 中文性格描述
          prompt: c.prompt,
          front_image_path: c.front_image_path,
          front_image_url: c.front_image_url,
          image_status: c.image_status,  // 添加 image_status 字段
          images: c.front_image_path || c.front_image_url ? [{
            id: 1,
            path: c.front_image_path || '',
            url: c.front_image_url || '',
            is_current: true,
            created_at: c.created_at,
          }] : [],
        }));
        setCharacters(characterData);
        
        if (updateStatus && characterData.length > 0) {
          updateTabStatus('characters', 'completed');
        }
      }

      // 处理道具数据
      if (propsResponse.success && propsResponse.data) {
        setProps(propsResponse.data);
        
        if (updateStatus && propsResponse.data.length > 0) {
          updateTabStatus('props', 'completed');
        }
      }

      // 处理场景数据 - API 返回 data 字段而不是 scenes
      if (scenesResponse.success && scenesResponse.data) {
        // 转换为 SceneWithImages 格式
        const sceneData = scenesResponse.data.map((s: any) => ({
          id: s.id,
          elementCtx: {
            name: s.name,
            style: s.atmosphere,
            prompt: s.prompt,
          },
          name: s.name,
          style: s.atmosphere,
          prompt: s.prompt,
          image_path: s.image_path,
          image_url: s.image_url,
          image_status: s.image_status,  // 添加 image_status 字段
          images: s.image_path || s.image_url ? [{
            id: 1,
            path: s.image_path || '',
            url: s.image_url || '',
            is_current: true,
            created_at: s.created_at,
          }] : [],
          // 多角度镜头数据
          camera_angles: s.camera_angles || [],
        }));
        setScenes(sceneData);
        
        if (updateStatus && sceneData.length > 0) {
          updateTabStatus('scenes', 'completed');
        }
      }

      // 处理分镜头数据
      if (storyboardResponse.success && storyboardResponse.data?.scenes) {
        setStoryboardScenes(storyboardResponse.data.scenes || []);
        if (updateStatus && storyboardResponse.data.scenes?.length > 0) {
          updateTabStatus('storyboard', 'completed');
          updateTabStatus('editor', 'completed');  // 剪辑 Tab 依赖分镜头数据
        }
      }
    } catch (err) {
      console.error('加载数据失败:', err);
    }
  }, [updateTabStatus]);

  // ========== 启动流式分析 ==========
  const startNovelAnalysis = useCallback((pid: string) => {
    // 不再自动取消之前的请求，因为 StrictMode 会导致问题
    // 如果需要取消，应该由用户明确触发
    setIsLiveMode(true);
    setProgress(0);
    setIsCompleted(false);
    clearLogs();
    // 剧本是第一个阶段（phase0），先设置 screenplay 为 running
    updateTabStatus('screenplay', 'running');
    handleTabChange('screenplay');
    addLog('🚀 开始分析小说...', 'info');

    // 注意：不要在这里移除 autoAnalyze 参数，否则会触发 useEffect 重新执行并取消请求
    // autoAnalyze 参数会在分析完成后的 onComplete 回调中移除

    analysisAbortRef.current = api.runNovelAnalysisStream(pid, true, {
      onPhaseStart: (phase, message) => {
        // 清空 token buffer，为新阶段做准备
        tokenBufferRef.current = '';
        addLog(`开始阶段: ${phase} - ${message}`, 'info');
        setCurrentPhase(phase);

        // Phase 映射关系：
        // phase0 = screenplay (剧本改编) - 第一个阶段，显示剧本 Tab
        // phase1 = summary (概要提取) - 剧本完成，开始美术风格
        // phase2 = style (风格提取) - 继续在美术风格 Tab
        // phase3 = entities (角色+道具提取) - 跳转到角色列表
        // phase4 = scenes (场景提取) - 跳转到场景列表
        // phase5 = shots (分镜头提取) - 跳转到分镜头列表

        if (phase === 'phase0') {
          // 剧本改编开始 - 显示剧本 Tab
          handleTabChange('screenplay');
          updateTabStatus('screenplay', 'running');
        } else if (phase === 'phase1') {
          // 概要提取开始 - 剧本已完成，开始风格分析
          updateTabStatus('style', 'running');
        } else if (phase === 'phase2') {
          // 风格提取开始 - 继续提取风格，保持 running
          // 不跳转 Tab，因为风格还在提取中
        } else if (phase === 'phase3') {
          // 实体提取开始 - 跳转到角色列表 Tab
          handleTabChange('characters');
          updateTabStatus('characters', 'running');
          updateTabStatus('props', 'running');
        } else if (phase === 'phase4') {
          // 场景提取开始 - 跳转到场景列表 Tab
          handleTabChange('scenes');
          updateTabStatus('scenes', 'running');
        } else if (phase === 'phase5') {
          // 分镜头提取开始 - 跳转到分镜头列表 Tab
          handleTabChange('storyboard');
          updateTabStatus('storyboard', 'running');
        }
      },

      onProgress: (phase, message, prog) => {
        setProgress(prog);
        setCurrentPhase(phase);
        addLog(`[${phase}] ${message} (${prog}%)`, 'info');
      },

      onLog: (message) => {
        addLog(message, 'info');

        // 解析日志中的标题
        if (message.includes('项目名称:') || message.includes('识别到项目名称:')) {
          const match = message.match(/项目名称[:：]\s*(.+)/);
          if (match) {
            setStoryTitle(match[1].trim());
          }
        }
      },

      onPhaseComplete: (phase, result) => {

        // Phase complete 映射关系：
        // summary = 概要完成 - 更新 synopsis 数据，style tab 继续 running
        // style = 风格完成 - 更新 style 数据，style tab completed
        // entities = 实体完成 - characters + props tabs completed
        // scenes = 场景提取完成 - scenes tab completed
        // shots = 分镜头提取完成 - storyboard tab completed

        if (phase === 'summary') {
          // 概要完成 - 更新 synopsis 数据，剧本已生成
          // 注意：style tab 仍然 running（等待风格提取完成）
          const project = result.project || {};
          const meta = result.meta || {};
          if (project.name) {
            setStoryTitle(project.name);
          }
          setStyleData((prev) => ({
            ...prev,
            synopsis: {
              title: project.name,
              summary: project.description,
              genre: meta.genre,
              themes: meta.themes,
            },
          }));
          // 剧本在 summary 阶段生成完成
          updateTabStatus('screenplay', 'completed');
        }

        if (phase === 'style') {
          // 风格完成 - 更新风格数据，设置 style tab 完成
          const styleResult = result || {};
          setStyleData((prev) => ({
            ...prev,
            style: {
              base_style: styleResult.base_style || styleResult.matched_style_name,
              matched_style_name: styleResult.matched_style_name,
              matched_style_description: styleResult.style_description || styleResult.matched_style_description,
              matched_style_image: styleResult.style_image || styleResult.matched_style_image,
              style_keywords: styleResult.style_keywords,
              detailed_prompt: styleResult.style_prompt || styleResult.detailed_prompt,
              detailed_description: styleResult.style_description,
              mood: styleResult.mood,
            },
          }));
          updateTabStatus('style', 'completed');
        }

        if (phase === 'entities') {
          // 实体完成 - 设置角色和道具 Tab 完成
          updateTabStatus('characters', 'completed');
          updateTabStatus('props', 'completed');
        }

        if (phase === 'scenes') {
          // 场景提取完成 - 只设置场景 Tab 完成
          updateTabStatus('scenes', 'completed');
        }

        if (phase === 'shots') {
          // 分镜头提取完成 - 不在这里设置完成状态
          // 等待 refresh 事件 (scope === 'storyboard') 时再设置，确保数据已保存
          // updateTabStatus('storyboard', 'completed'); // 移到 onRefresh 中处理
        }
      },

      onRefresh: (scope, message) => {
        addLog(`📝 ${message}`, 'info');

        // 根据 scope 刷新数据 - 使用细粒度刷新，避免触发其他 Tab 状态变化
        if (scope === 'screenplay' && pid) {
          // 触发 ScreenplayTab 重新加载数据
          setScreenplayRefreshTrigger((prev) => prev + 1);
          // 同时更新浮动面板中的剧本数据
          api.getProjectDetail(pid).then((response) => {
            if (response.success && response.data?.screenplay) {
              setScreenplayForPanel(response.data.screenplay);
            }
          }).catch(() => {});
        }
        if (scope === 'project_meta' && pid) {
          loadProjectInfo(pid);
        }
        if (scope === 'style' && pid) {
          loadStyleData(pid);
        }
        if (scope === 'entities' && pid) {
          // 分析进行中，只刷新数据不更新 Tab 状态
          loadEntities(pid, false);
        }
        if (scope === 'scenes' && pid) {
          // 细粒度刷新：只刷新场景数据，不触发分镜头加载
          api.getProjectScenes(pid).then((response) => {
            if (response.success && response.data) {
              const sceneData = response.data.map((s: any) => ({
                id: s.id,
                elementCtx: {
                  name: s.name,
                  style: s.atmosphere,
                  prompt: s.prompt,
                },
                name: s.name,
                style: s.atmosphere,
                prompt: s.prompt,
                image_path: s.image_path,
                image_url: s.image_url,
                image_status: s.image_status,
                images: s.image_path || s.image_url ? [{
                  id: 1,
                  path: s.image_path || '',
                  url: s.image_url || '',
                  is_current: true,
                  created_at: s.created_at,
                }] : [],
                camera_angles: s.camera_angles || [],
              }));
              setScenes(sceneData);
            }
          }).catch(() => {});
        }
        if (scope === 'storyboard' && pid) {
          // 分镜头数据更新完成，刷新分镜头列表并设置完成状态
          api.getProjectStoryboard(pid).then((response) => {
            if (response.success && response.data?.scenes) {
              setStoryboardScenes(response.data.scenes);
              // 分镜头刷新事件表示 phase5 完成，设置 Tab 状态为完成
              updateTabStatus('storyboard', 'completed');
              updateTabStatus('editor', 'completed');  // 剪辑 Tab 依赖分镜头数据
            }
          }).catch(() => {});
        }
      },

      onToken: (token) => {
        // 累积 token 到 buffer
        tokenBufferRef.current += token;
        
        // 更新日志 - 追加或更新最后一条 token 日志
        setLogs((prev) => {
          const lastLog = prev[prev.length - 1];
          
          // 如果最后一条是 token 类型，直接更新它
          if (lastLog && lastLog.level === 'token') {
            const updated = [...prev];
            updated[updated.length - 1] = {
              ...lastLog,
              message: tokenBufferRef.current,
            };
            return updated;
          }
          
          // 否则创建新的 token 日志
          return [...prev, {
            id: `token-${logIdCounter.current++}`,
            message: tokenBufferRef.current,
            level: 'token',
            timestamp: new Date(),
          }];
        });
      },

      onComplete: async (result) => {

        setIsLiveMode(false);
        setIsCompleted(true);
        setProgress(100);

        // 更新所有 Tab 状态
        updateTabStatus('screenplay', 'completed');
        updateTabStatus('style', 'completed');
        updateTabStatus('characters', 'completed');
        updateTabStatus('props', 'completed');
        updateTabStatus('scenes', 'completed');
        updateTabStatus('storyboard', 'completed');
        updateTabStatus('editor', 'completed');

        // 加载所有最终数据
        if (pid) {
          setAnalysisId(pid);
          // 并行加载所有数据确保界面完整更新
          await Promise.all([
            loadProjectInfo(pid),
            loadStyleData(pid),
            loadEntities(pid),
          ]);
          lastLoadedIdRef.current = pid;
        }

        addLog('✅ 分析完成!', 'success');

        // 自动生成所有角色、道具、场景图片
        if (pid) {
          addLog('🎨 开始自动生成角色、道具、场景图片...', 'info');
          try {
            const [charResult, propResult, sceneResult] = await Promise.all([
              api.batchGenerateCharacterImages(pid, { pending_only: true }).catch(err => {
                console.error('角色图片批量生成提交失败:', err);
                return null;
              }),
              api.batchGeneratePropImages(pid, { pending_only: true }).catch(err => {
                console.error('道具图片批量生成提交失败:', err);
                return null;
              }),
              api.batchGenerateSceneImages(pid, { batch_type: 'main_pending' }).catch(err => {
                console.error('场景图片批量生成提交失败:', err);
                return null;
              }),
            ]);

            const charCount = charResult?.total || 0;
            const propCount = propResult?.total || 0;
            const sceneCount = sceneResult?.total || 0;
            const totalTasks = charCount + propCount + sceneCount;

            if (totalTasks > 0) {
              addLog(`🖼️ 已提交 ${totalTasks} 个图片生成任务（角色: ${charCount}, 道具: ${propCount}, 场景: ${sceneCount}）`, 'info');
            } else {
              addLog('ℹ️ 所有实体已有图片，无需生成', 'info');
            }
          } catch (err) {
            console.error('自动生成图片失败:', err);
            addLog('⚠️ 自动生成图片提交失败，可手动在各 Tab 中批量生成', 'warning');
          }
        }
      },

      onError: (err) => {
        console.error('[ERROR]', err);
        setError(err);
        setIsLiveMode(false);
        addLog(`❌ 错误: ${err}`, 'error');
      },
    });
  }, [addLog, clearLogs, handleTabChange, loadEntities, loadProjectInfo, loadStyleData, setSearchParams, updateTabStatus]);

  // ========== 手动启动分析 ==========
  const handleStartAnalysis = useCallback(() => {
    if (projectId && !isLiveMode) {
      hasStartedAnalysis.current = true;
      startNovelAnalysis(projectId);
    }
  }, [projectId, isLiveMode, startNovelAnalysis]);

  // ========== 初始化（加载数据）==========
  useEffect(() => {
    const initialize = async () => {
      // 避免重复加载
      if (projectId && lastLoadedIdRef.current === projectId) {
        return;
      }

      setIsLoading(true);
      setError('');

      try {
        // 如果有 projectId，加载项目信息
        if (projectId) {
          
          // 尝试获取项目信息
          try {
            const projectResponse = await api.selectProject(projectId);
            if (projectResponse.success) {
              setAnalysisId(projectId);
            }
          } catch (e) {
          }

          // 并行加载项目数据（包括历史日志）
          setAnalysisId(projectId);
          await Promise.all([
            loadProjectInfo(projectId),
            loadStyleData(projectId),
            loadEntities(projectId),
            loadHistoryLogs(projectId),
          ]);
          lastLoadedIdRef.current = projectId;
        }
      } catch (err) {
        console.error('[INIT] Error:', err);
        setError((err as Error).message || '加载失败');
      } finally {
        setIsLoading(false);
      }
    };

    initialize();

    return () => {
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
      }
    };
  }, [projectId, loadProjectInfo, loadStyleData, loadEntities, loadHistoryLogs]);

  // ========== 自动分析逻辑 ==========
  // 检查 URL 参数 autoAnalyze=true 时自动启动分析
  useEffect(() => {
    const shouldAutoAnalyze = searchParams.get('autoAnalyze') === 'true';
    
    // 只有满足所有条件才自动分析
    if (
      shouldAutoAnalyze &&
      projectId &&
      !isLoading &&
      !isLiveMode &&
      !hasStartedAnalysis.current
    ) {
      // 检查项目是否已分析过（有分析数据）
      const isAlreadyAnalyzed = !!(
        styleData?.synopsis?.genre ||      // 有题材信息
        styleData?.style?.base_style ||    // 有风格数据
        characters.length > 0 ||           // 有角色数据
        scenes.length > 0                  // 有场景数据
      );

      if (!isAlreadyAnalyzed) {
        hasStartedAnalysis.current = true;
        startNovelAnalysis(projectId);
      } else {
      }

      // 移除 URL 参数，避免刷新页面重复触发
      setSearchParams((prev) => {
        const newParams = new URLSearchParams(prev);
        newParams.delete('autoAnalyze');
        return newParams;
      }, { replace: true });
    }
  }, [projectId, isLoading, isLiveMode, searchParams, setSearchParams, styleData, characters, scenes, startNovelAnalysis]);

  // ========== 组件卸载时取消分析请求 ==========
  // 注意：在开发模式下 React StrictMode 会双重挂载组件
  // 为避免请求被意外取消，我们延迟 abort 操作
  useEffect(() => {
    return () => {
      // 延迟取消请求，避免 StrictMode 的双重挂载问题
      const abortRef = analysisAbortRef.current;
      setTimeout(() => {
        if (abortRef) {
          abortRef.abort();
        }
      }, 200);
    };
  }, []);

  // ========== 刷新数据（支持细粒度刷新） ==========
  type RefreshScope = 'characters' | 'props' | 'scenes' | 'storyboard' | 'all';
  
  const handleRefresh = useCallback(async (scope: RefreshScope = 'all') => {
    if (!analysisId) return;
    
    // 全量刷新
    if (scope === 'all') {
      await loadEntities(analysisId);
      return;
    }
    
    // 细粒度刷新
    try {
      if (scope === 'characters') {
        const response = await api.getProjectCharacters(analysisId);
        if (response.success && response.data) {
          const characterData = response.data.map((c: any) => ({
            id: c.id,
            elementCtx: {
              name: c.name,
              gender: c.gender,
              ageGroup: c.age,
              prompt: c.prompt,
            },
            name: c.name,
            gender: c.gender,
            age: c.age,
            age_group: c.age,
            appearance: c.appearance,
            personality: c.personality,
            prompt: c.prompt,
            front_image_path: c.front_image_path,
            front_image_url: c.front_image_url,
            image_status: c.image_status,  // 添加 image_status 字段
            images: c.front_image_path || c.front_image_url ? [{
              id: 1,
              path: c.front_image_path || '',
              url: c.front_image_url || '',
              is_current: true,
              created_at: c.created_at,
            }] : [],
          }));
          setCharacters(characterData);
        }
      } else if (scope === 'props') {
        const response = await api.getProjectProps(analysisId);
        if (response.success && response.data) {
          setProps(response.data);
        }
      } else if (scope === 'scenes') {
        const response = await api.getProjectScenes(analysisId);
        if (response.success && response.data) {
          const sceneData = response.data.map((s: any) => ({
            id: s.id,
            elementCtx: {
              name: s.name,
              style: s.atmosphere,
              prompt: s.prompt,
            },
            name: s.name,
            style: s.atmosphere,
            prompt: s.prompt,
            image_path: s.image_path,
            image_url: s.image_url,
            image_status: s.image_status,  // 添加 image_status 字段
            images: s.image_path || s.image_url ? [{
              id: 1,
              path: s.image_path || '',
              url: s.image_url || '',
              is_current: true,
              created_at: s.created_at,
            }] : [],
            camera_angles: s.camera_angles || [],
          }));
          setScenes(sceneData);
        }
      } else if (scope === 'storyboard') {
        const response = await api.getProjectStoryboard(analysisId);
        if (response.success && response.data?.scenes) {
          setStoryboardScenes(response.data.scenes);
        }
      }
    } catch (err) {
      console.error(`刷新 ${scope} 数据失败:`, err);
    }
  }, [analysisId, loadEntities]);

  // ========== SSE 事件处理 - 素材生成完成 ==========
  const handleAssetGenerated = useCallback((payload: AssetGeneratedPayload) => {
    const { entity_type, entity_id, image_url, image_path } = payload;
    
    // 根据 entity_type 更新对应的状态
    // ✅ 修复：始终更新数据（包含 image_status），确保切换 Tab 时状态正确
    if (entity_type === 'character') {
      // 始终更新 characters 数据，包含 image_status
      setCharacters(prev => prev.map(c => 
        c.id === entity_id
          ? {
              ...c,
              front_image_path: image_path || (c as any).front_image_path,
              front_image_url: image_url || (c as any).front_image_url,
              image_status: 'completed',  // ✅ 关键：更新 image_status
            }
          : c
      ));
      // 不在当前 Tab 时，额外标记脏数据用于获取其他可能变更的字段
      if (activeTab !== 'characters') {
        setStaleData(prev => ({ ...prev, characters: true }));
      }
    } else if (entity_type === 'prop') {
      // 始终更新 props 数据，包含 image_status
      setProps(prev => prev.map(p =>
        p.id === entity_id
          ? {
              ...p,
              image_path: image_path || p.image_path,
              image_url: image_url || p.image_url,
              image_status: 'completed',  // ✅ 关键：更新 image_status
            }
          : p
      ));
      if (activeTab !== 'props') {
        setStaleData(prev => ({ ...prev, props: true }));
      }
    } else if (entity_type === 'scene') {
      // ✅ 检查是否为角度图（角度图有专门的 ANGLE_COMPLETED 事件处理）
      const view_type = (payload as any).view_type;
      const isAngleImage = view_type && view_type.startsWith('angle_');

      // ✅ 只有主图才更新场景的 image_path、image_url，避免角度图覆盖主图
      if (!isAngleImage) {
        setScenes(prev => prev.map(s =>
          s.id === entity_id
            ? {
                ...s,
                image_path: image_path || (s as any).image_path,
                image_url: image_url || (s as any).image_url,
                image_status: 'completed',
              }
            : s
        ));
      }

      if (activeTab !== 'scenes') {
        setStaleData(prev => ({ ...prev, scenes: true }));
      }
    } else if (entity_type === 'shot') {
      // 始终更新 storyboard 数据
      setStoryboardScenes(prev => prev.map(scene => ({
        ...scene,
        shots: scene.shots.map(shot =>
          shot.id === entity_id
            ? {
                ...shot,
                image_path: image_path || shot.image_path,
                image_url: image_url || shot.image_url,
                image_status: 'completed',
              }
            : shot
        ),
      })));
      if (activeTab !== 'storyboard') {
        setStaleData(prev => ({ ...prev, shots: true }));
      }
    }
  }, [activeTab]);

  // ========== SSE 事件处理 - 素材生成失败 ==========
  const handleAssetFailed = useCallback((payload: AssetFailedPayload) => {
    const { entity_type, entity_id, error } = payload;
    console.warn('❌ SSE asset:failed', entity_type, entity_id, error);
    // 失败事件可以在 Tab 组件内部处理，这里只做日志记录
  }, []);

  // ========== SSE 全局监听 ==========
  useEffect(() => {
    // 订阅素材生成完成事件
    const unsubGenerated = subscribe(SSE_EVENTS.ASSET.GENERATED, (payload) => {
      handleAssetGenerated(payload as AssetGeneratedPayload);
    });

    // 订阅素材生成失败事件
    const unsubFailed = subscribe(SSE_EVENTS.ASSET.FAILED, (payload) => {
      handleAssetFailed(payload as AssetFailedPayload);
    });

    return () => {
      unsubGenerated();
      unsubFailed();
    };
  }, [subscribe, handleAssetGenerated, handleAssetFailed]);

  // ========== Tab 切换时检查脏数据 ==========
  useEffect(() => {
    if (activeTab === 'characters' && staleData.characters) {
      loadEntities(analysisId!);
      setStaleData(prev => ({ ...prev, characters: false }));
    } else if (activeTab === 'props' && staleData.props) {
      loadEntities(analysisId!);
      setStaleData(prev => ({ ...prev, props: false }));
    } else if (activeTab === 'scenes' && staleData.scenes) {
      loadEntities(analysisId!);
      setStaleData(prev => ({ ...prev, scenes: false }));
    } else if (activeTab === 'storyboard' && staleData.shots) {
      loadEntities(analysisId!);
      setStaleData(prev => ({ ...prev, shots: false }));
    }
  }, [activeTab, staleData, analysisId, loadEntities]);

  // ========== 查看原文/剧本面板 ==========
  const handleViewSourceContent = useCallback(async () => {
    if (!projectId) return;
    
    // 如果已经加载过原文，直接显示（但仍需刷新剧本状态）
    if (sourceContent !== null) {
      setShowSourceContent(true);
      // 尝试更新剧本数据（可能在后台生成完成）
      try {
        const response = await api.getProjectDetail(projectId);
        if (response.success && response.data) {
          setScreenplayForPanel(response.data.screenplay || null);
        }
      } catch {}
      return;
    }

    setIsLoadingSource(true);
    try {
      const response = await api.getProjectDetail(projectId);
      if (response.success && response.data) {
        setSourceContent(response.data.source_content || '');
        setScreenplayForPanel(response.data.screenplay || null);
        setShowSourceContent(true);
      }
    } catch (err) {
      console.error('加载原文失败:', err);
    } finally {
      setIsLoadingSource(false);
    }
  }, [projectId, sourceContent]);

  // ========== 获取显示标题 ==========
  const getDisplayTitle = () => {
    // 优先使用 storyTitle 状态
    if (storyTitle) return storyTitle;
    // 其次从 styleData 中获取
    if (styleData?.synopsis?.title) return styleData.synopsis.title;
    // 默认显示
    return '新项目';
  };

  // ========== 获取 Tab 状态样式 ==========
  const getTabStatusStyle = (status: TabStatus) => {
    switch (status) {
      case 'running':
        return 'text-amber-400 bg-amber-500/10 border-amber-500/30';
      case 'completed':
        return 'text-emerald-400';
      case 'error':
        return 'text-red-400';
      default:
        return 'text-gray-500';
    }
  };

  // ========== 渲染 Tab 状态图标 ==========
  const renderTabStatusIcon = (status: TabStatus) => {
    switch (status) {
      case 'running':
        return <Loader2 size={12} className="animate-spin" />;
      case 'completed':
        return <Check size={12} />;
      case 'error':
        return <AlertCircle size={12} />;
      default:
        return null;
    }
  };

  // ========== Loading 状态 ==========
  if (isLoading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-[#0a0a0f] via-[#0d0d14] to-[#0a0a0f] flex items-center justify-center">
        <div className="flex flex-col items-center gap-6">
          <div className="relative">
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-violet-500/20 to-fuchsia-500/20 flex items-center justify-center">
              <Loader2 className="w-6 h-6 text-violet-400 animate-spin" />
            </div>
            <div className="absolute -inset-2 rounded-3xl bg-gradient-to-r from-violet-500/10 to-fuchsia-500/10 blur-xl animate-pulse" />
          </div>
          <span className="text-white/40 text-sm font-medium tracking-wide">正在加载...</span>
        </div>
      </div>
    );
  }

  // ========== Error 状态 ==========
  if (error && !isLiveMode) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-[#0a0a0f] via-[#0d0d14] to-[#0a0a0f] flex items-center justify-center">
        <div className="text-center max-w-md px-6">
          <div className="w-16 h-16 mx-auto mb-6 rounded-2xl bg-gradient-to-br from-red-500/10 to-orange-500/10 flex items-center justify-center border border-red-500/20">
            <AlertCircle size={24} className="text-red-400" />
          </div>
          <h2 className="text-xl font-semibold text-white mb-3">加载失败</h2>
          <p className="text-white/50 text-sm mb-8 leading-relaxed">{error}</p>
          <button
            onClick={() => navigate('/')}
            className="px-6 py-2.5 bg-white/5 hover:bg-white/10 text-white/80 text-sm font-medium rounded-xl transition-all duration-200 border border-white/10 hover:border-white/20 cursor-pointer"
          >
            返回首页
          </button>
        </div>
      </div>
    );
  }

  // ========== 主渲染 ==========
  return (
    <div className="h-screen flex bg-gradient-to-br from-[#0a0a0f] via-[#0d0d14] to-[#0a0a0f] overflow-hidden">
      {/* 背景装饰 */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden">
        <div className="absolute top-0 left-1/4 w-96 h-96 bg-violet-500/[0.03] rounded-full blur-3xl" />
        <div className="absolute bottom-0 right-1/4 w-96 h-96 bg-fuchsia-500/[0.03] rounded-full blur-3xl" />
      </div>

      {/* 左侧主内容区 */}
      <div className={`flex-1 flex flex-col min-w-0 transition-all duration-300 ${
        activeTab === 'editor' ? 'mr-0' : (isChatCollapsed ? 'mr-0' : 'mr-[400px]')
      }`}>
      {/* 顶部导航栏 - 精简版，顶部留出空间避开 macOS 窗口控制按钮，支持拖动 */}
      <header className="flex-shrink-0 relative z-10 pt-8 pb-1 px-4 window-drag-region">
        <div className="flex items-center gap-2">
          {/* 返回按钮 */}
          <motion.button
            onClick={() => navigate('/')}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            className="p-1 rounded text-white/40 hover:text-white transition-colors duration-200 cursor-pointer window-no-drag"
          >
            <ArrowLeft size={16} />
          </motion.button>

          {/* 项目名称 */}
          <h1 className="text-sm font-medium text-white/80 truncate">
            {isLiveMode ? '正在分析...' : getDisplayTitle()}
          </h1>

          {/* 分析进度指示器 */}
          {isLiveMode && (
            <div className="flex items-center gap-1 px-1.5 py-0.5 rounded-full bg-violet-500/20">
              <div className="w-1 h-1 rounded-full bg-violet-400 animate-pulse" />
              <span className="text-[9px] font-medium text-violet-300">{progress}%</span>
            </div>
          )}

          {/* 查看原文按钮 - 始终显示 */}
          {projectId && (
            <motion.button
              onClick={handleViewSourceContent}
              disabled={isLoadingSource}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className={`ml-auto flex items-center gap-1.5 px-3 py-1.5 
                       ${showSourceContent 
                         ? 'bg-violet-500/20 border border-violet-500/30 text-violet-300' 
                         : 'bg-white/[0.04] border border-white/[0.06] text-white/70 hover:bg-white/[0.08] hover:text-white'}
                       disabled:opacity-50 disabled:cursor-not-allowed
                       text-xs font-medium rounded-lg 
                       transition-all cursor-pointer window-no-drag`}
            >
              {isLoadingSource ? <Loader2 size={12} className="animate-spin" /> : <FileText size={12} />}
              <span>{isLoadingSource ? '加载中...' : showSourceContent ? '原文已打开' : '查看原文'}</span>
            </motion.button>
          )}
        </div>
      </header>

      {/* Tab 栏 */}
      <div className="flex-shrink-0 relative z-10 border-b border-white/[0.06] bg-black/20 backdrop-blur-sm">
        <div className="px-4">
          <div className="flex gap-1">
            {TAB_CONFIG.map((tab) => {
              const status = tabStatus[tab.id];
              const isActive = activeTab === tab.id;
              // 剪辑 Tab 不显示状态
              const isEditorTab = tab.id === 'editor';

              return (
                <motion.button
                  key={tab.id}
                  onClick={() => handleTabChange(tab.id)}
                  whileHover={{ y: -1 }}
                  whileTap={{ y: 0 }}
                  className={`
                    relative flex items-center gap-2 px-4 py-3 text-sm font-medium transition-all cursor-pointer
                    ${isActive ? 'text-white' : 'text-white/50 hover:text-white/70'}
                    ${!isEditorTab && status === 'running' ? 'bg-amber-500/5' : ''}
                  `}
                >
                  {/* Tab 图标 */}
                  <span className={isEditorTab ? '' : getTabStatusStyle(status)}>{tab.icon}</span>

                  {/* Tab 标签 */}
                  <span>{tab.label}</span>

                  {/* 状态图标 - 剪辑 Tab 不显示 */}
                  {!isEditorTab && (
                    <span className={`ml-1 ${getTabStatusStyle(status)}`}>
                      {renderTabStatusIcon(status)}
                    </span>
                  )}

                  {/* 激活指示器 */}
                  {isActive && (
                    <motion.div
                      layoutId="activeTab"
                      className="absolute bottom-0 left-0 right-0 h-0.5 bg-gradient-to-r from-violet-500 to-fuchsia-500"
                      transition={{ type: 'spring', stiffness: 500, damping: 30 }}
                    />
                  )}

                  {/* 运行中动画指示器 */}
                  {status === 'running' && (
                    <motion.div
                      className="absolute bottom-0 left-0 right-0 h-0.5 bg-gradient-to-r from-amber-400 to-orange-400"
                      animate={{ opacity: [0.5, 1, 0.5] }}
                      transition={{ duration: 1.5, repeat: Infinity }}
                    />
                  )}
                </motion.button>
              );
            })}
          </div>
        </div>
      </div>

      {/* 主内容区 */}
      <main className="flex-1 overflow-hidden relative z-0">
        <AnimatePresence mode="wait">
          {activeTab === 'style' && (
            <motion.div
              key="style"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              transition={{ duration: 0.2 }}
              className="h-full"
            >
              <StyleTab
                styleData={styleData}
                isLoading={tabStatus.style === 'running'}
                projectId={projectId}
              />
            </motion.div>
          )}

          {activeTab === 'screenplay' && (
            <motion.div
              key="screenplay"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              transition={{ duration: 0.2 }}
              className="h-full"
            >
              <ScreenplayTab
                projectId={projectId}
                isLoading={tabStatus.screenplay === 'running'}
                refreshTrigger={screenplayRefreshTrigger}
              />
            </motion.div>
          )}

          {activeTab === 'characters' && (
            <motion.div
              key="characters"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              transition={{ duration: 0.2 }}
              className="h-full"
            >
              <CharactersTab
                analysisId={analysisId}
                characters={characters}
                setCharacters={setCharacters}
                isLoading={tabStatus.characters === 'running'}
                onRefresh={handleRefresh}
                hasStyleAnchor={!!(styleData?.style?.base_style || styleData?.style?.detailed_prompt)}
                projectStyleName={styleData?.style?.matched_style_name || styleData?.style?.base_style || ''}
                onFocusCharacter={(char) => {
                  if (char) {
                    setFocusedEntity({ type: 'character', id: char.id, name: char.name });
                  } else {
                    setFocusedEntity(undefined);
                  }
                }}
              />
            </motion.div>
          )}

          {activeTab === 'props' && (
            <motion.div
              key="props"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              transition={{ duration: 0.2 }}
              className="h-full"
            >
              <PropsTab
                analysisId={analysisId}
                isLoading={tabStatus.props === 'running'}
                onRefresh={handleRefresh}
                hasStyleAnchor={!!(styleData?.style?.base_style || styleData?.style?.detailed_prompt)}
                projectStyleName={styleData?.style?.matched_style_name || styleData?.style?.base_style || ''}
              />
            </motion.div>
          )}

          {activeTab === 'scenes' && (
            <motion.div
              key="scenes"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              transition={{ duration: 0.2 }}
              className="h-full"
            >
              <ScenesTab
                analysisId={analysisId}
                scenes={scenes}
                setScenes={setScenes}
                isLoading={tabStatus.scenes === 'running'}
                onRefresh={handleRefresh}
                hasStyleAnchor={!!(styleData?.style?.base_style || styleData?.style?.detailed_prompt)}
                projectStyleName={styleData?.style?.matched_style_name || styleData?.style?.base_style || ''}
                onFocusScene={(scene) => {
                  if (scene) {
                    setFocusedEntity({ type: 'scene', id: scene.id, name: scene.name });
                  } else {
                    setFocusedEntity(undefined);
                  }
                }}
              />
            </motion.div>
          )}

          {activeTab === 'storyboard' && (
            <motion.div
              key="storyboard"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              transition={{ duration: 0.2 }}
              className="h-full"
            >
              <StoryboardTab
                analysisId={analysisId}
                scenes={storyboardScenes}
                setScenes={setStoryboardScenes}
                characters={characters}
                projectScenes={scenes}
                isLoading={tabStatus.storyboard === 'running'}
                onRefresh={handleRefresh}
                onFocusShot={(shot) => {
                  if (shot) {
                    setFocusedEntity({ type: 'shot', id: shot.id, name: shot.name });
                  } else {
                    setFocusedEntity(undefined);
                  }
                }}
              />
            </motion.div>
          )}

          {activeTab === 'editor' && (
            <motion.div
              key="editor"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              transition={{ duration: 0.2 }}
              className="h-full"
            >
              <EditorTab
                analysisId={analysisId}
                projectName={storyTitle}
                scenes={storyboardScenes.map((scene): SceneAssetGroup => ({
                  sceneId: scene.scene_id,
                  sceneName: scene.scene_name,
                  shots: scene.shots.map((shot): ShotAsset => ({
                    shotId: shot.id,
                    sceneId: scene.scene_id,
                    sceneName: scene.scene_name,
                    shotNumber: shot.shot_number,
                    imageUrl: shot.image_url,
                    imagePath: shot.image_path,
                    imageStatus: shot.image_status || 'none',
                    videoUrl: shot.video_url,
                    videoPath: shot.video_path,
                    videoStatus: shot.video_status || 'none',
                    defaultDuration: 3,
                    dialogues: shot.dialogues?.map(d => ({
                      type: d.type,
                      speaker: d.speaker,
                      text: d.text,
                    })) || [],
                    characters: shot.characters || [],
                    imagePrompt: shot.image_prompt,
                  })),
                }))}
                isLoading={tabStatus.editor === 'running'}
                onRefresh={() => handleRefresh('storyboard')}
              />
            </motion.div>
          )}
        </AnimatePresence>
      </main>

      {/* 底部日志面板 - Agent 运行时或有历史日志时显示 */}
      <AnimatePresence>
        {(isLiveMode || logs.length > 0) && (
          <LogPanel
            logs={logs}
            isExpanded={isLogPanelExpanded}
            setIsExpanded={setIsLogPanelExpanded}
            onClear={clearLogs}
            isLiveMode={isLiveMode}
          />
        )}
      </AnimatePresence>
      </div>

      {/* 右侧项目助手面板 - 固定常驻，剪辑 Tab 时隐藏 */}
      <AnimatePresence>
        {!isChatCollapsed && analysisId && activeTab !== 'editor' && (
          <NovelProjectChatPanel
            analysisId={analysisId}
            projectTitle={storyTitle}
            isMaximized={isChatMaximized}
            onMaximize={() => setIsChatMaximized(!isChatMaximized)}
            onClose={() => setIsChatCollapsed(true)}
            onDataUpdated={handleRefresh}
            currentTab={activeTab}
            focusedEntity={focusedEntity}
            selectedEntities={selectedEntities.length > 0 ? selectedEntities : undefined}
          />
        )}
      </AnimatePresence>

      {/* 折叠时的迷你助手入口 - 剪辑 Tab 时隐藏 */}
      <AnimatePresence>
        {isChatCollapsed && analysisId && activeTab !== 'editor' && (
          <motion.div
            initial={{ x: 100, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            exit={{ x: 100, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="fixed right-0 top-1/2 -translate-y-1/2 z-50"
          >
            <motion.button
              whileHover={{ x: -4 }}
              onClick={() => setIsChatCollapsed(false)}
              className="flex items-center gap-2 px-3 py-4 bg-gradient-to-l from-violet-600 to-violet-700 
                       text-white rounded-l-xl shadow-lg cursor-pointer border-l border-t border-b border-violet-500/30"
            >
              <Bot size={20} />
              <div className="flex flex-col items-start">
                <span className="text-xs font-medium">项目助手</span>
                <span className="text-[10px] text-violet-200/70">点击展开</span>
              </div>
            </motion.button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 原文浮动面板 - 可拖拽，不阻挡工作区 */}
      <FloatingSourcePanel
        isOpen={showSourceContent}
        onClose={() => setShowSourceContent(false)}
        title={storyTitle || '小说原文'}
        content={sourceContent}
        screenplay={screenplayForPanel}
        isLoading={isLoadingSource}
      />
    </div>
  );
}

// ========== 聊天消息类型 ==========
interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
}

// ========== Markdown 渲染组件 ==========
function ChatMarkdownRenderer({ content, isStreaming = false }: { content: string; isStreaming?: boolean }) {
  const renderContent = () => {
    const lines = content.split('\n');
    const elements: JSX.Element[] = [];
    let currentList: string[] = [];
    let listType: 'bullet' | 'number' | null = null;
    
    const flushList = () => {
      if (currentList.length > 0 && listType) {
        elements.push(
          <div key={`list-${elements.length}`} className="my-1.5 space-y-0.5">
            {currentList.map((item, idx) => (
              <div key={idx} className="flex items-start gap-1.5 text-[13px]">
                <span className="text-white/30 flex-shrink-0 w-4 text-right">
                  {listType === 'number' ? `${idx + 1}.` : '•'}
                </span>
                <span className="flex-1 text-white/70">{parseInlineFormatting(item)}</span>
              </div>
            ))}
          </div>
        );
        currentList = [];
        listType = null;
      }
    };
    
    const parseInlineFormatting = (text: string): (string | JSX.Element)[] => {
      const result: (string | JSX.Element)[] = [];
      let remaining = text;
      let keyIndex = 0;
      
      while (remaining.length > 0) {
        const boldMatch = remaining.match(/\*\*(.+?)\*\*/);
        if (boldMatch && boldMatch.index !== undefined) {
          if (boldMatch.index > 0) {
            result.push(remaining.slice(0, boldMatch.index));
          }
          result.push(
            <span key={`bold-${keyIndex++}`} className="font-medium text-white/90">
              {boldMatch[1]}
            </span>
          );
          remaining = remaining.slice(boldMatch.index + boldMatch[0].length);
        } else {
          result.push(remaining);
          break;
        }
      }
      
      return result;
    };
    
    lines.forEach((line, idx) => {
      const trimmedLine = line.trim();
      
      if (trimmedLine === '') {
        flushList();
        elements.push(<div key={`empty-${idx}`} className="h-1.5" />);
        return;
      }
      
      if (trimmedLine.startsWith('### ')) {
        flushList();
        const title = trimmedLine.slice(4);
        elements.push(
          <div key={`h3-${idx}`} className="text-[13px] font-medium text-white/90 mt-3 mb-1.5 pb-1 border-b border-white/[0.06]">
            {parseInlineFormatting(title)}
          </div>
        );
        return;
      }
      
      if (trimmedLine.startsWith('#### ')) {
        flushList();
        const title = trimmedLine.slice(5);
        elements.push(
          <div key={`h4-${idx}`} className="text-[13px] font-medium text-white/70 mt-2 mb-1">
            {parseInlineFormatting(title)}
          </div>
        );
        return;
      }
      
      const numberMatch = trimmedLine.match(/^(\d+)\.\s+(.+)$/);
      if (numberMatch) {
        if (listType !== 'number') {
          flushList();
          listType = 'number';
        }
        currentList.push(numberMatch[2]);
        return;
      }
      
      if (trimmedLine.startsWith('- ') || trimmedLine.startsWith('• ')) {
        if (listType !== 'bullet') {
          flushList();
          listType = 'bullet';
        }
        currentList.push(trimmedLine.slice(2));
        return;
      }
      
      flushList();
      elements.push(
        <div key={`p-${idx}`} className="text-[13px] leading-relaxed text-white/70">
          {parseInlineFormatting(trimmedLine)}
        </div>
      );
    });
    
    flushList();
    
    return elements;
  };
  
  return (
    <div className="chat-markdown space-y-0.5">
      {renderContent()}
      {isStreaming && (
        <span className="inline-block w-1.5 h-3.5 bg-white/40 ml-0.5 animate-pulse align-middle rounded-sm" />
      )}
    </div>
  );
}

// ========== 工具调用信息类型 ==========
interface ToolCallInfo {
  id: string;
  name: string;
  args: Record<string, unknown>;
  status: 'calling' | 'success' | 'error';
  result?: string;
}

// ========== 项目助手聊天面板组件 ==========
function NovelProjectChatPanel({
  analysisId,
  projectTitle,
  isMaximized,
  onMaximize,
  onClose,
  onDataUpdated,
  currentTab,
  focusedEntity,
  selectedEntities,
}: {
  analysisId: string;
  projectTitle?: string;
  isMaximized: boolean;
  onMaximize: () => void;
  onClose: () => void;
  onDataUpdated: () => void;
  currentTab?: TabType;
  focusedEntity?: { type: string; id: number; name?: string };
  selectedEntities?: Array<{ type: string; id: number; name?: string }>;
}) {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isCreatingSession, setIsCreatingSession] = useState(false);
  const [currentResponse, setCurrentResponse] = useState('');
  const [tokenUsage, setTokenUsage] = useState<TokenUsageInfo | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  
  // 工具调用状态
  const [toolCalls, setToolCalls] = useState<ToolCallInfo[]>([]);
  
  // 历史会话相关状态
  const [showHistory, setShowHistory] = useState(false);
  const [sessionList, setSessionList] = useState<NovelProjectSessionInfo[]>([]);
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  const [isLoadingSessionHistory, setIsLoadingSessionHistory] = useState(false);

  // 滚动到底部
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, currentResponse]);

  // 创建会话
  const createSession = async () => {
    setIsCreatingSession(true);
    try {
      const response = await api.createNovelProjectSession(analysisId);
      if (response.success) {
        setSessionId(response.session_id);
        // 添加欢迎消息
        const title = response.project_title || projectTitle || '当前项目';
        setMessages([{
          id: 'welcome',
          role: 'assistant',
          content: `你好！我是「${title}」的项目助手。\n\n我可以帮助你管理这个项目的所有数据，包括：\n- 风格管理（查询、创建、修改风格）\n- 角色管理（查看、创建、更新角色）\n- 场景管理（查看、创建场景）\n- 分镜管理（查看、创建、重排分镜）\n\n你可以问我：\n- "这个项目有多少角色？"\n- "列出所有场景"\n- "创建一个新角色"\n- "查看项目统计"\n\n有什么我可以帮你的吗？`,
          timestamp: new Date(),
        }]);
      }
    } catch (error) {
      console.error('创建会话失败:', error);
    } finally {
      setIsCreatingSession(false);
    }
  };

  // 初始化时创建会话
  useEffect(() => {
    createSession();
    
    // 清理函数
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
      if (sessionId) {
        api.deleteNovelProjectSession(sessionId).catch(() => {});
      }
    };
  }, [analysisId]);

  // 加载历史会话列表
  const loadSessionList = async () => {
    setIsLoadingHistory(true);
    try {
      const response = await api.getNovelProjectSessions(analysisId);
      if (response.success) {
        setSessionList(response.sessions);
      }
    } catch (error) {
      console.error('加载会话列表失败:', error);
    } finally {
      setIsLoadingHistory(false);
    }
  };

  // 打开历史面板
  const openHistoryPanel = () => {
    setShowHistory(true);
    loadSessionList();
  };

  // 切换到历史会话
  const switchToSession = async (historySessionId: string) => {
    if (historySessionId === sessionId) {
      setShowHistory(false);
      return;
    }
    
    setIsLoadingSessionHistory(true);
    try {
      const response = await api.getNovelProjectSessionHistory(historySessionId);
      if (response.success) {
        // 更新当前会话 ID
        setSessionId(historySessionId);
        
        // 转换历史消息格式
        const historyMessages: ChatMessage[] = response.messages.map(msg => ({
          id: msg.id,
          role: msg.role as 'user' | 'assistant',
          content: msg.content,
          timestamp: new Date(msg.timestamp),
        }));
        
        setMessages(historyMessages);
        setCurrentResponse('');
        setShowHistory(false);
      }
    } catch (error) {
      console.error('加载会话历史失败:', error);
    } finally {
      setIsLoadingSessionHistory(false);
    }
  };

  // 格式化时间
  const formatTime = (dateString: string) => {
    const date = new Date(dateString);
    const now = new Date();
    const diff = now.getTime() - date.getTime();
    const days = Math.floor(diff / (1000 * 60 * 60 * 24));
    
    if (days === 0) {
      return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
    } else if (days === 1) {
      return '昨天';
    } else if (days < 7) {
      return `${days}天前`;
    } else {
      return date.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' });
    }
  };

  // 发送消息（使用结构化流式 API）
  const sendMessage = async () => {
    if (!inputValue.trim() || !sessionId || isLoading) return;

    const userMessage: ChatMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: inputValue.trim(),
      timestamp: new Date(),
    };

    setMessages(prev => [...prev, userMessage]);
    setInputValue('');
    setIsLoading(true);
    setCurrentResponse('');
    setToolCalls([]); // 清空工具调用状态

    // 构建页面上下文
    const pageContext = {
      page: 'workbench' as const,
      tab: currentTab,
      focus: focusedEntity,
      selected: selectedEntities,
    };

    // 使用结构化流式响应
    abortControllerRef.current = api.streamChatWithNovelProjectStructured(
      sessionId,
      userMessage.content,
      {
        onText: (content) => {
          setCurrentResponse(prev => prev + content);
        },
        onToolCall: (event) => {
          // 添加新的工具调用
          setToolCalls(prev => [...prev, {
            id: event.id,
            name: event.name,
            args: event.args,
            status: 'calling',
          }]);
        },
        onToolResult: (event) => {
          // 更新工具调用状态
          setToolCalls(prev => prev.map(tc => 
            tc.id === event.id || tc.name === event.name
              ? { ...tc, status: event.success ? 'success' : 'error', result: event.result }
              : tc
          ));
        },
        onUsage: (usage) => {
          setTokenUsage(usage);
        },
        onDone: () => {
          setCurrentResponse(prev => {
            if (prev) {
              const assistantMessage: ChatMessage = {
                id: `assistant-${Date.now()}`,
                role: 'assistant',
                content: prev,
                timestamp: new Date(),
              };
              setMessages(msgs => [...msgs, assistantMessage]);
              
              // 检查是否执行了操作，刷新数据
              if (prev.includes('✅') || prev.includes('成功')) {
                onDataUpdated();
              }
            }
            return '';
          });
          setToolCalls([]); // 对话完成后清空工具调用状态
          setIsLoading(false);
        },
        onError: (error) => {
          console.error('对话错误:', error);
          setMessages(prev => [...prev, {
            id: `error-${Date.now()}`,
            role: 'assistant',
            content: `发生错误: ${error}`,
            timestamp: new Date(),
          }]);
          setCurrentResponse('');
          setToolCalls([]);
          setIsLoading(false);
        },
      },
      pageContext
    );
  };

  // 新建会话
  const startNewSession = async () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    
    if (!sessionId) return;
    
    try {
      // 调用后端创建新会话（会保留旧会话历史）
      const response = await api.newNovelProjectConversation(sessionId);
      
      if (response.success && response.session_id) {
        // 更新为新的会话 ID
        setSessionId(response.session_id);
        setMessages([]);
        setCurrentResponse('');
        
        // 添加新欢迎消息
        const title = response.project_title || projectTitle || '当前项目';
        setMessages([{
          id: 'welcome-new',
          role: 'assistant',
          content: `已创建新对话。\n\n我是「${title}」的项目助手，有什么我可以帮你的吗？`,
          timestamp: new Date(),
        }]);
      }
    } catch (error) {
      console.error('创建新会话失败:', error);
    }
  };

  // 处理按键
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  // 面板样式 - 固定右侧或全屏，顶部与主内容对齐，无间距
  const panelStyle = isMaximized 
    ? 'fixed inset-4 z-50 rounded-2xl' 
    : 'fixed right-0 top-[52px] bottom-0 w-[400px] z-40';

  // 自动调整输入框高度
  const handleInputChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInputValue(e.target.value);
    // 重置高度后再设置为scrollHeight
    e.target.style.height = 'auto';
    const lineHeight = 20; // 每行约20px
    const minHeight = lineHeight * 3; // 最小3行
    const maxHeight = lineHeight * 8; // 最大8行
    const newHeight = Math.min(Math.max(e.target.scrollHeight, minHeight), maxHeight);
    e.target.style.height = `${newHeight}px`;
  };

  return (
    <motion.div
      initial={{ x: 100, opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      exit={{ x: 100, opacity: 0 }}
      transition={{ type: 'spring', stiffness: 300, damping: 30 }}
      className={`${panelStyle} bg-[#0a0a0c] border-l border-white/[0.04] 
                 flex flex-col overflow-hidden`}
    >
      {/* 头部工具栏 */}
      <div className="flex-shrink-0 flex items-center justify-between px-4 py-3 border-b border-white/[0.04] bg-white/[0.01]">
        <div className="flex items-center gap-2">
          {showHistory ? (
            <>
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => setShowHistory(false)}
                className="p-1 rounded-lg text-white/40 hover:text-white/70 hover:bg-white/[0.06]
                         transition-all cursor-pointer"
              >
                <ChevronLeft size={18} />
              </motion.button>
              <History size={18} className="text-violet-400" />
              <span className="text-sm font-medium text-white/80">历史会话</span>
            </>
          ) : (
            <>
              <Bot size={18} className="text-violet-400" />
              <span className="text-sm font-medium text-white/80">项目助手</span>
            </>
          )}
        </div>
        <div className="flex items-center gap-1">
          {!showHistory && (
            <>
              {/* 历史会话按钮 */}
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={openHistoryPanel}
                disabled={isLoading}
                title="历史会话"
                className="p-1.5 rounded-lg text-white/40 hover:text-white/70 hover:bg-white/[0.06]
                         transition-all disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer"
              >
                <History size={16} />
              </motion.button>
              {/* 新建会话按钮 */}
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={startNewSession}
                disabled={isLoading || !sessionId}
                title="新建会话"
                className="p-1.5 rounded-lg text-white/40 hover:text-white/70 hover:bg-white/[0.06]
                         transition-all disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer"
              >
                <RotateCcw size={16} />
              </motion.button>
            </>
          )}
          {/* 最大化/最小化按钮 */}
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={onMaximize}
            title={isMaximized ? '还原' : '最大化'}
            className="p-1.5 rounded-lg text-white/40 hover:text-white/70 hover:bg-white/[0.06]
                     transition-all cursor-pointer"
          >
            {isMaximized ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
          </motion.button>
          {/* 关闭按钮 */}
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={onClose}
            title="关闭"
            className="p-1.5 rounded-lg text-white/40 hover:text-red-400 hover:bg-red-500/10
                     transition-all cursor-pointer"
          >
            <X size={16} />
          </motion.button>
        </div>
      </div>

      {/* 消息区域 / 历史会话列表 */}
      <div className="flex-1 overflow-y-auto p-4 space-y-3 storyboard-scrollbar">
        {showHistory ? (
          // 历史会话列表
          <div className="space-y-2">
            {isLoadingHistory ? (
              <div className="flex items-center justify-center h-32">
                <div className="flex flex-col items-center gap-3">
                  <Loader2 className="w-5 h-5 text-white/30 animate-spin" />
                  <span className="text-sm text-white/40">加载中...</span>
                </div>
              </div>
            ) : sessionList.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-32 text-white/30">
                <History size={32} className="mb-2 opacity-50" />
                <span className="text-sm">暂无历史会话</span>
              </div>
            ) : (
              sessionList.map((session) => (
                <motion.button
                  key={session.session_id}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  whileHover={{ scale: 1.01 }}
                  whileTap={{ scale: 0.99 }}
                  onClick={() => switchToSession(session.session_id)}
                  disabled={isLoadingSessionHistory}
                  className={`w-full text-left p-3 rounded-xl border transition-all cursor-pointer
                    ${session.session_id === sessionId 
                      ? 'bg-violet-500/20 border-violet-500/40' 
                      : 'bg-white/[0.02] border-white/[0.04] hover:bg-white/[0.05] hover:border-white/[0.08]'}
                    ${isLoadingSessionHistory ? 'opacity-50 cursor-wait' : ''}
                  `}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <MessageSquare size={14} className="text-violet-400 flex-shrink-0" />
                        <span className="text-[13px] font-medium text-white/80 truncate">
                          {session.message_count > 0 ? `${session.message_count} 条消息` : '新会话'}
                        </span>
                        {session.session_id === sessionId && (
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-violet-500/30 text-violet-300">
                            当前
                          </span>
                        )}
                      </div>
                      {session.last_message && (
                        <p className="text-[12px] text-white/40 line-clamp-2 leading-relaxed">
                          {session.last_message}
                        </p>
                      )}
                    </div>
                    <div className="flex items-center gap-1 text-[11px] text-white/30 flex-shrink-0">
                      <Clock size={12} />
                      <span>{formatTime(session.updated_at)}</span>
                    </div>
                  </div>
                </motion.button>
              ))
            )}
          </div>
        ) : isCreatingSession ? (
          <div className="flex items-center justify-center h-full">
            <div className="flex flex-col items-center gap-3">
              <Loader2 className="w-6 h-6 text-white/30 animate-spin" />
              <span className="text-sm text-white/40">初始化会话中...</span>
            </div>
          </div>
        ) : (
          <>
            {messages.map((msg) => (
              <motion.div
                key={msg.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.2 }}
                className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div className={`max-w-[88%] rounded-xl px-3.5 py-2.5 ${
                  msg.role === 'user'
                    ? 'bg-violet-500/90 text-white'
                    : 'bg-white/[0.03] text-white/80 border border-white/[0.04]'
                }`}>
                  {msg.role === 'user' ? (
                    <div className="text-[13px] whitespace-pre-wrap break-words leading-relaxed">
                      {msg.content}
                    </div>
                  ) : (
                    <ChatMarkdownRenderer content={msg.content} />
                  )}
                </div>
              </motion.div>
            ))}
            
            {/* 工具调用状态显示 */}
            {toolCalls.length > 0 && (
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex justify-start"
              >
                <div className="max-w-[88%] rounded-xl px-3.5 py-2.5 bg-gradient-to-br from-violet-500/10 to-blue-500/10 border border-violet-500/20">
                  <div className="flex items-center gap-2 mb-2">
                    <Wrench size={14} className="text-violet-400" />
                    <span className="text-[12px] font-medium text-violet-300">工具执行</span>
                  </div>
                  <div className="space-y-1.5">
                    {toolCalls.map((tc, index) => (
                      <motion.div 
                        key={`${tc.id}-${index}`}
                        initial={{ opacity: 0, x: -8 }}
                        animate={{ opacity: 1, x: 0 }}
                        transition={{ delay: index * 0.05 }}
                        className="flex items-center gap-2 text-[12px]"
                      >
                        {tc.status === 'calling' ? (
                          <Loader2 size={12} className="text-yellow-400 animate-spin flex-shrink-0" />
                        ) : tc.status === 'success' ? (
                          <CheckCircle2 size={12} className="text-emerald-400 flex-shrink-0" />
                        ) : (
                          <XCircle size={12} className="text-red-400 flex-shrink-0" />
                        )}
                        <code className="text-white/70 font-mono bg-black/20 px-1.5 py-0.5 rounded">
                          {tc.name}
                        </code>
                        {tc.status === 'calling' && (
                          <span className="text-white/40">执行中...</span>
                        )}
                      </motion.div>
                    ))}
                  </div>
                </div>
              </motion.div>
            )}
            
            {/* 流式响应显示 */}
            {currentResponse && (
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex justify-start"
              >
                <div className="max-w-[88%] rounded-xl px-3.5 py-2.5 bg-white/[0.03] text-white/80 border border-white/[0.04]">
                  <ChatMarkdownRenderer content={currentResponse} isStreaming={true} />
                </div>
              </motion.div>
            )}
            
            {/* 加载指示器 */}
            {isLoading && !currentResponse && toolCalls.length === 0 && (
              <div className="flex justify-start">
                <div className="rounded-xl px-3.5 py-2.5 bg-white/[0.03] border border-white/[0.04]">
                  <div className="flex items-center gap-2">
                    <div className="flex gap-1">
                      <span className="w-1.5 h-1.5 rounded-full bg-white/30 animate-pulse" style={{ animationDelay: '0ms' }} />
                      <span className="w-1.5 h-1.5 rounded-full bg-white/30 animate-pulse" style={{ animationDelay: '150ms' }} />
                      <span className="w-1.5 h-1.5 rounded-full bg-white/30 animate-pulse" style={{ animationDelay: '300ms' }} />
                    </div>
                    <span className="text-[13px] text-white/40">思考中</span>
                  </div>
                </div>
              </div>
            )}
            
            <div ref={messagesEndRef} />
          </>
        )}
      </div>

      {/* 输入区域 - 分离式设计（历史面板时隐藏） */}
      {!showHistory && (
        <div className="p-3 border-t border-white/[0.04] flex-shrink-0">
          <div className="bg-white/[0.03] rounded-2xl border border-white/[0.06] focus-within:border-white/[0.10] transition-colors overflow-hidden">
            {/* 输入框区域 */}
            <textarea
              value={inputValue}
              onChange={handleInputChange}
              onKeyDown={handleKeyDown}
              placeholder="输入消息，Shift+Enter换行"
              rows={3}
              disabled={isLoading || !sessionId}
              className="w-full px-4 py-3 bg-transparent text-[13px] text-white/90 leading-relaxed
                       placeholder:text-white/25 
                       focus:outline-none
                       resize-none disabled:opacity-40 storyboard-scrollbar"
              style={{ minHeight: '60px', maxHeight: '160px' }}
            />
            {/* 底部工具栏 - 固定分离区域 */}
            <div className="flex items-center justify-between px-3 py-2 border-t border-white/[0.04] bg-white/[0.01]">
              <div className="flex items-center gap-2">
                {/* Token 使用信息展示 */}
                {tokenUsage && (
                  <div className="flex items-center gap-2 text-[10px] text-white/30 font-mono">
                    <span className="flex items-center gap-1" title="输入 tokens">
                      <span className="text-emerald-400/60">↑</span>
                      {tokenUsage.input_tokens.toLocaleString()}
                    </span>
                    <span className="text-white/10">|</span>
                    <span className="flex items-center gap-1" title="输出 tokens">
                      <span className="text-blue-400/60">↓</span>
                      {tokenUsage.output_tokens.toLocaleString()}
                    </span>
                    <span className="text-white/10">|</span>
                    <span className="text-white/40" title="总计 tokens">
                      Σ {tokenUsage.total_tokens.toLocaleString()}
                    </span>
                  </div>
                )}
              </div>
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={sendMessage}
                disabled={!inputValue.trim() || isLoading || !sessionId}
                className="p-2 bg-white/10 hover:bg-white/15 
                         text-white/70 hover:text-white rounded-lg
                         transition-all disabled:opacity-20 disabled:cursor-not-allowed cursor-pointer"
              >
                <ArrowUp size={16} />
              </motion.button>
            </div>
          </div>
          <p className="text-[11px] text-white/20 mt-2 text-center">
            试试说 "查看项目统计" 或 "列出所有角色"
          </p>
        </div>
      )}
    </motion.div>
  );
}

