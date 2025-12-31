# NovelAnalyzer 前后端集成开发方案

## 1. 功能概述

实现一个完整的小说分析流程：

1. **前端选择/输入小说** → 用户通过界面选择文件或粘贴小说内容
2. **提交分析任务** → 后端接收内容，调用 `NovelAnalyzerOrchestrator` 进行分析
3. **流式进度反馈** → 分析过程中实时推送进度信息和日志到前端
4. **结果展示** → 分析完成后，前端展示完整的 JSON 产物

---

## 2. 系统架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                           前端 (Electron + React)                    │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────────────┐    ┌──────────────────┐    ┌────────────────┐ │
│  │  NovelInputPage  │ -> │ AnalysisProgress │ -> │ ResultViewer   │ │
│  │  - 文件选择       │    │  - SSE 进度监听   │    │  - JSON 树展示  │ │
│  │  - 文本粘贴       │    │  - 日志实时滚动   │    │  - 分页 Tab     │ │
│  │  - 提交分析       │    │  - 阶段进度条     │    │  - 导出功能     │ │
│  └──────────────────┘    └──────────────────┘    └────────────────┘ │
│                                                                      │
└────────────────────────────────┬────────────────────────────────────┘
                                 │ HTTP / SSE
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        后端 (FastAPI)                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │                    /api/novel-analyzer                          ││
│  ├─────────────────────────────────────────────────────────────────┤│
│  │  POST /run          - 提交分析任务，返回 task_id                ││
│  │  GET  /status       - 获取分析状态                              ││
│  │  GET  /{task_id}/stream  - SSE 实时进度流                       ││
│  │  GET  /{task_id}/result  - 获取最终分析结果                     ││
│  └─────────────────────────────────────────────────────────────────┘│
│                                 │                                    │
│                                 ▼                                    │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │              NovelAnalyzerOrchestrator                          ││
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────────┐ ││
│  │  │Highlight │  │ Style    │  │ Entity   │  │ Storyboard       │ ││
│  │  │ Agent    │  │ Agent    │  │ Agent    │  │ Generator        │ ││
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────────────┘ ││
│  └─────────────────────────────────────────────────────────────────┘│
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 3. 后端开发

### 3.1 新增 API 路由文件

**文件路径**: `backend/api/novel_analyzer.py`

```python
"""
小说分析 API

提供小说综合分析的接口，支持 SSE 实时进度推送
"""
from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional
import asyncio
import json

from ..services.task_manager import get_task_manager, TaskType
from ..services.project_service import get_project_service

router = APIRouter()


class NovelAnalyzeRequest(BaseModel):
    """分析请求"""
    content: Optional[str] = None      # 小说文本内容
    file_path: Optional[str] = None    # 或者指定文件路径
    enable_storyboard: bool = True     # 是否生成分镜


class NovelAnalyzeResponse(BaseModel):
    """分析响应"""
    success: bool
    message: str
    task_id: Optional[str] = None


@router.post("/run", response_model=NovelAnalyzeResponse)
async def run_novel_analysis(
    request: NovelAnalyzeRequest,
    background_tasks: BackgroundTasks
):
    """
    提交小说分析任务
    
    返回 task_id，可通过 SSE 接口订阅进度
    """
    # 验证输入
    if not request.content and not request.file_path:
        raise HTTPException(400, "请提供 content 或 file_path")
    
    # 创建任务
    manager = get_task_manager()
    project_service = get_project_service()
    current_project = project_service.get_current_project()
    
    task = manager.create_task(
        task_type=TaskType.NOVEL_ANALYSIS,  # 需要新增此类型
        project_path=current_project["project_path"] if current_project else None,
    )
    
    # 后台执行分析
    background_tasks.add_task(
        _run_analysis_task,
        task_id=task.task_id,
        content=request.content,
        file_path=request.file_path,
        enable_storyboard=request.enable_storyboard,
    )
    
    return NovelAnalyzeResponse(
        success=True,
        message="分析任务已创建",
        task_id=task.task_id
    )


async def _run_analysis_task(
    task_id: str,
    content: str = None,
    file_path: str = None,
    enable_storyboard: bool = True,
):
    """后台执行分析任务"""
    from agents.novel_analyzer import NovelAnalyzerOrchestrator
    
    manager = get_task_manager()
    
    try:
        manager.update_task(task_id, status="running", progress=0, current_step="初始化分析器...")
        
        # 创建进度回调
        def on_progress(phase: str, message: str, progress: int):
            manager.update_task(
                task_id,
                progress=progress,
                current_step=f"[{phase}] {message}"
            )
            # 推送 SSE 事件
            manager.emit_event(task_id, "progress", {
                "task_id": task_id,
                "phase": phase,
                "message": message,
                "progress": progress,
            })
        
        # 创建编排器（需要扩展支持进度回调）
        orchestrator = NovelAnalyzerOrchestrator(
            verbose=True,
            enable_storyboard=enable_storyboard,
            on_progress=on_progress,  # 新增：进度回调
        )
        
        # 执行分析
        if file_path:
            result = orchestrator.analyze_file(file_path)
        else:
            result = orchestrator.analyze_content(content)
        
        # 完成
        if result.get("success"):
            manager.complete_task(task_id, result=result)
        else:
            manager.fail_task(task_id, error=result.get("error", "分析失败"))
            
    except Exception as e:
        manager.fail_task(task_id, error=str(e))


@router.get("/{task_id}/result")
async def get_analysis_result(task_id: str):
    """获取分析结果"""
    manager = get_task_manager()
    task = manager.get_task(task_id)
    
    if not task:
        raise HTTPException(404, "任务不存在")
    
    if task.status != "completed":
        raise HTTPException(400, f"任务未完成，当前状态: {task.status}")
    
    return {
        "success": True,
        "message": "获取结果成功",
        "data": task.result
    }
```

### 3.2 扩展 NovelAnalyzerOrchestrator 支持进度回调

**修改文件**: `agents/novel_analyzer/agent.py`

需要在 `__init__` 中新增 `on_progress` 回调参数：

```python
def __init__(
    self,
    ...
    on_progress: Optional[Callable[[str, str, int], None]] = None,  # 新增
):
    self.on_progress = on_progress
```

在各阶段执行时调用：

```python
def _emit_progress(self, phase: str, message: str, progress: int):
    """发送进度事件"""
    if self.on_progress:
        self.on_progress(phase, message, progress)

# 在 _process_direct 中使用
def _process_direct(self):
    # Phase 1
    self._emit_progress("phase1", "开始并行分析 (梗概 + 风格)", 10)
    ...
    self._emit_progress("phase1", "并行分析完成", 30)
    
    # Phase 2
    self._emit_progress("phase2", "开始实体提取", 35)
    ...
    self._emit_progress("phase2", "实体提取完成", 60)
    
    # Phase 3
    self._emit_progress("phase3", "聚合分析结果", 65)
    ...
    self._emit_progress("phase3", "结果聚合完成", 70)
    
    # Phase 4
    self._emit_progress("phase4", "生成分镜", 75)
    ...
    self._emit_progress("phase4", "分镜生成完成", 95)
    
    # 保存
    self._emit_progress("save", "保存结果", 98)
    ...
    self._emit_progress("completed", "分析完成", 100)
```

### 3.3 注册路由

**修改文件**: `backend/api/__init__.py`

```python
from .novel_analyzer import router as novel_analyzer_router

api_router.include_router(novel_analyzer_router, prefix="/novel-analyzer", tags=["小说分析"])
```

### 3.4 新增任务类型

**修改文件**: `backend/services/task_manager.py`

```python
class TaskType(str, Enum):
    ...
    NOVEL_ANALYSIS = "novel_analysis"  # 新增
```

---

## 4. 前端开发

### 4.1 新增类型定义

**文件路径**: `frontend/src/types/novelAnalyzer.ts`

```typescript
// 分析请求
export interface NovelAnalyzeRequest {
  content?: string;
  file_path?: string;
  enable_storyboard?: boolean;
}

// 分析响应
export interface NovelAnalyzeResponse {
  success: boolean;
  message: string;
  task_id?: string;
}

// 分析结果
export interface NovelAnalysisResult {
  success: boolean;
  source_file?: string;
  content_length: number;
  synopsis?: SynopsisResult;
  highlights?: HighlightItem[];
  art_style?: ArtStyleResult;
  entities?: EntityResult;
  storyboard?: StoryboardData;
  formatted_output?: string;
  errors?: string[];
}

// 梗概
export interface SynopsisResult {
  title: string;
  genre: string;
  summary: string;
  core_conflict: string;
  themes: string[];
}

// 亮点
export interface HighlightItem {
  index: number;
  title: string;
  description: string;
  type: string;
}

// 美术风格
export interface ArtStyleResult {
  base_style: string;
  style_keywords: string[];
  detailed_prompt: string;
  mood: string;
  genre: string;
}

// 实体
export interface EntityResult {
  characters: CharacterEntity[];
  scenes: SceneEntity[];
  character_count: number;
  scene_count: number;
}

// 进度事件
export interface AnalysisProgressEvent {
  task_id: string;
  phase: string;
  message: string;
  progress: number;
}
```

### 4.2 新增 API 服务方法

**修改文件**: `frontend/src/services/api.ts`

```typescript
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
async getNovelAnalysisResult(taskId: string): Promise<{ success: boolean; data: NovelAnalysisResult }> {
  const { data } = await this.client.get(`/novel-analyzer/${taskId}/result`);
  return data;
}

/**
 * 订阅分析进度（SSE）
 */
subscribeNovelAnalysisProgress(
  taskId: string,
  callbacks: {
    onProgress: (event: AnalysisProgressEvent) => void;
    onLog: (message: string) => void;
    onComplete: (result: NovelAnalysisResult) => void;
    onError: (error: string) => void;
  }
): EventSource {
  const eventSource = new EventSource(`${API_BASE}/api/tasks/${taskId}/stream`);
  
  eventSource.addEventListener('progress', (e) => {
    try {
      const data = JSON.parse(e.data);
      callbacks.onProgress(data);
    } catch {}
  });
  
  eventSource.addEventListener('log', (e) => {
    try {
      const data = JSON.parse(e.data);
      callbacks.onLog(data.message);
    } catch {}
  });
  
  eventSource.addEventListener('completed', (e) => {
    eventSource.close();
    try {
      const data = JSON.parse(e.data);
      callbacks.onComplete(data.result);
    } catch {
      callbacks.onComplete({} as NovelAnalysisResult);
    }
  });
  
  eventSource.addEventListener('error', (e: any) => {
    eventSource.close();
    if (e.data) {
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
```

### 4.3 新增页面组件

#### 4.3.1 小说输入页面

**文件路径**: `frontend/src/pages/NovelAnalyzer/NovelInputPanel.tsx`

```tsx
/**
 * 小说输入面板
 * 
 * 功能：
 * - 文件选择（支持 .txt, .md）
 * - 文本粘贴输入
 * - 提交分析
 */
import React, { useState, useRef } from 'react';
import { api } from '@/services/api';

interface Props {
  onAnalysisStart: (taskId: string) => void;
}

export const NovelInputPanel: React.FC<Props> = ({ onAnalysisStart }) => {
  const [content, setContent] = useState('');
  const [fileName, setFileName] = useState('');
  const [loading, setLoading] = useState(false);
  const [enableStoryboard, setEnableStoryboard] = useState(true);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    
    setFileName(file.name);
    const text = await file.text();
    setContent(text);
  };

  const handleSubmit = async () => {
    if (!content.trim()) {
      alert('请输入或选择小说内容');
      return;
    }
    
    setLoading(true);
    try {
      const response = await api.runNovelAnalysis({
        content,
        enable_storyboard: enableStoryboard,
      });
      
      if (response.success && response.task_id) {
        onAnalysisStart(response.task_id);
      } else {
        alert(response.message || '提交失败');
      }
    } catch (error) {
      alert('提交失败: ' + (error as Error).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="novel-input-panel">
      <h2>📚 小说内容输入</h2>
      
      {/* 文件选择 */}
      <div className="file-section">
        <input
          ref={fileInputRef}
          type="file"
          accept=".txt,.md"
          onChange={handleFileSelect}
          style={{ display: 'none' }}
        />
        <button onClick={() => fileInputRef.current?.click()}>
          选择文件
        </button>
        {fileName && <span>已选择: {fileName}</span>}
      </div>
      
      {/* 文本输入 */}
      <div className="content-section">
        <textarea
          value={content}
          onChange={(e) => setContent(e.target.value)}
          placeholder="在此粘贴小说内容..."
          rows={20}
        />
        <div className="content-stats">
          字数: {content.length}
        </div>
      </div>
      
      {/* 选项 */}
      <div className="options-section">
        <label>
          <input
            type="checkbox"
            checked={enableStoryboard}
            onChange={(e) => setEnableStoryboard(e.target.checked)}
          />
          生成分镜 (Phase 4)
        </label>
      </div>
      
      {/* 提交按钮 */}
      <button 
        onClick={handleSubmit} 
        disabled={loading || !content.trim()}
        className="submit-btn"
      >
        {loading ? '提交中...' : '🚀 开始分析'}
      </button>
    </div>
  );
};
```

#### 4.3.2 分析进度面板

**文件路径**: `frontend/src/pages/NovelAnalyzer/AnalysisProgressPanel.tsx`

```tsx
/**
 * 分析进度面板
 * 
 * 功能：
 * - 实时进度条
 * - 阶段状态指示
 * - 日志滚动显示
 */
import React, { useEffect, useState, useRef } from 'react';
import { api } from '@/services/api';

interface Props {
  taskId: string;
  onComplete: (result: any) => void;
  onError: (error: string) => void;
}

interface PhaseStatus {
  phase1: 'pending' | 'running' | 'completed';
  phase2: 'pending' | 'running' | 'completed';
  phase3: 'pending' | 'running' | 'completed';
  phase4: 'pending' | 'running' | 'completed';
}

export const AnalysisProgressPanel: React.FC<Props> = ({ taskId, onComplete, onError }) => {
  const [progress, setProgress] = useState(0);
  const [currentStep, setCurrentStep] = useState('准备中...');
  const [logs, setLogs] = useState<string[]>([]);
  const [phases, setPhases] = useState<PhaseStatus>({
    phase1: 'pending',
    phase2: 'pending',
    phase3: 'pending',
    phase4: 'pending',
  });
  const logContainerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const eventSource = api.subscribeTaskProgress(taskId, {
      onProgress: (data) => {
        setProgress(data.progress);
        setCurrentStep(data.current_step);
        
        // 更新阶段状态
        if (data.current_step.includes('phase1') || data.current_step.includes('Phase 1')) {
          setPhases(p => ({ ...p, phase1: 'running' }));
        } else if (data.current_step.includes('phase2') || data.current_step.includes('Phase 2')) {
          setPhases(p => ({ ...p, phase1: 'completed', phase2: 'running' }));
        } else if (data.current_step.includes('phase3') || data.current_step.includes('Phase 3')) {
          setPhases(p => ({ ...p, phase2: 'completed', phase3: 'running' }));
        } else if (data.current_step.includes('phase4') || data.current_step.includes('Phase 4')) {
          setPhases(p => ({ ...p, phase3: 'completed', phase4: 'running' }));
        }
        
        // 添加日志
        setLogs(prev => [...prev, `[${new Date().toLocaleTimeString()}] ${data.current_step}`]);
      },
      onComplete: (data) => {
        setProgress(100);
        setPhases({
          phase1: 'completed',
          phase2: 'completed',
          phase3: 'completed',
          phase4: 'completed',
        });
        onComplete(data.result);
      },
      onError: (error) => {
        onError(error);
      },
    });

    return () => {
      eventSource.close();
    };
  }, [taskId, onComplete, onError]);

  // 日志自动滚动
  useEffect(() => {
    if (logContainerRef.current) {
      logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
    }
  }, [logs]);

  const phaseLabels = {
    phase1: '🌟 梗概 + 风格分析',
    phase2: '👥 实体提取',
    phase3: '📦 结果聚合',
    phase4: '🎬 分镜生成',
  };

  return (
    <div className="analysis-progress-panel">
      <h2>🔄 分析进行中</h2>
      
      {/* 总进度条 */}
      <div className="progress-bar-container">
        <div className="progress-bar" style={{ width: `${progress}%` }} />
        <span className="progress-text">{progress}%</span>
      </div>
      
      {/* 当前步骤 */}
      <div className="current-step">{currentStep}</div>
      
      {/* 阶段指示器 */}
      <div className="phases-indicator">
        {Object.entries(phaseLabels).map(([key, label]) => (
          <div 
            key={key} 
            className={`phase-item ${phases[key as keyof PhaseStatus]}`}
          >
            <span className="phase-icon">
              {phases[key as keyof PhaseStatus] === 'completed' ? '✅' :
               phases[key as keyof PhaseStatus] === 'running' ? '🔄' : '⏳'}
            </span>
            <span className="phase-label">{label}</span>
          </div>
        ))}
      </div>
      
      {/* 日志区域 */}
      <div className="logs-container" ref={logContainerRef}>
        <h3>📝 运行日志</h3>
        <div className="logs-content">
          {logs.map((log, i) => (
            <div key={i} className="log-line">{log}</div>
          ))}
        </div>
      </div>
    </div>
  );
};
```

#### 4.3.3 结果展示面板

**文件路径**: `frontend/src/pages/NovelAnalyzer/ResultViewerPanel.tsx`

```tsx
/**
 * 结果展示面板
 * 
 * 功能：
 * - Tab 切换不同数据类型
 * - JSON 树形展示
 * - Markdown 报告预览
 * - 导出功能
 */
import React, { useState } from 'react';

interface Props {
  result: any;
  onReset: () => void;
}

type TabKey = 'overview' | 'synopsis' | 'style' | 'entities' | 'storyboard' | 'raw';

export const ResultViewerPanel: React.FC<Props> = ({ result, onReset }) => {
  const [activeTab, setActiveTab] = useState<TabKey>('overview');

  const tabs: { key: TabKey; label: string; icon: string }[] = [
    { key: 'overview', label: '概览', icon: '📊' },
    { key: 'synopsis', label: '梗概', icon: '📋' },
    { key: 'style', label: '美术风格', icon: '🎨' },
    { key: 'entities', label: '角色场景', icon: '👥' },
    { key: 'storyboard', label: '分镜', icon: '🎬' },
    { key: 'raw', label: '原始JSON', icon: '📄' },
  ];

  const renderTabContent = () => {
    switch (activeTab) {
      case 'overview':
        return <OverviewTab result={result} />;
      case 'synopsis':
        return <SynopsisTab synopsis={result.synopsis} highlights={result.highlights} />;
      case 'style':
        return <StyleTab artStyle={result.art_style} />;
      case 'entities':
        return <EntitiesTab entities={result.entities} />;
      case 'storyboard':
        return <StoryboardTab storyboard={result.storyboard} />;
      case 'raw':
        return <RawJsonTab data={result} />;
      default:
        return null;
    }
  };

  return (
    <div className="result-viewer-panel">
      <div className="result-header">
        <h2>✅ 分析完成</h2>
        <button onClick={onReset}>重新分析</button>
      </div>
      
      {/* Tab 导航 */}
      <div className="tabs-nav">
        {tabs.map(tab => (
          <button
            key={tab.key}
            className={`tab-btn ${activeTab === tab.key ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.key)}
          >
            {tab.icon} {tab.label}
          </button>
        ))}
      </div>
      
      {/* Tab 内容 */}
      <div className="tab-content">
        {renderTabContent()}
      </div>
    </div>
  );
};

// 子组件：概览
const OverviewTab: React.FC<{ result: any }> = ({ result }) => (
  <div className="overview-tab">
    <div className="stat-cards">
      <div className="stat-card">
        <div className="stat-value">{result.synopsis?.title || '未知'}</div>
        <div className="stat-label">作品标题</div>
      </div>
      <div className="stat-card">
        <div className="stat-value">{result.entities?.character_count || 0}</div>
        <div className="stat-label">角色数量</div>
      </div>
      <div className="stat-card">
        <div className="stat-value">{result.entities?.scene_count || 0}</div>
        <div className="stat-label">场景数量</div>
      </div>
      <div className="stat-card">
        <div className="stat-value">{result.storyboard?.shots?.length || 0}</div>
        <div className="stat-label">分镜数量</div>
      </div>
    </div>
    
    {/* Markdown 预览 */}
    <div className="formatted-output">
      <h3>📝 分析报告</h3>
      <pre>{result.formatted_output}</pre>
    </div>
  </div>
);

// 子组件：梗概
const SynopsisTab: React.FC<{ synopsis: any; highlights: any[] }> = ({ synopsis, highlights }) => (
  <div className="synopsis-tab">
    <h3>📖 故事梗概</h3>
    <div className="synopsis-content">
      <p><strong>标题:</strong> {synopsis?.title}</p>
      <p><strong>类型:</strong> {synopsis?.genre}</p>
      <p><strong>简介:</strong> {synopsis?.summary}</p>
      <p><strong>核心冲突:</strong> {synopsis?.core_conflict}</p>
    </div>
    
    <h3>✨ 故事亮点</h3>
    <div className="highlights-list">
      {highlights?.map((h, i) => (
        <div key={i} className="highlight-item">
          <h4>{h.index}. {h.title}</h4>
          <p>{h.description}</p>
        </div>
      ))}
    </div>
  </div>
);

// 子组件：美术风格
const StyleTab: React.FC<{ artStyle: any }> = ({ artStyle }) => (
  <div className="style-tab">
    <h3>🎨 美术风格</h3>
    <div className="style-content">
      <p><strong>基础风格:</strong> {artStyle?.base_style}</p>
      <p><strong>情绪基调:</strong> {artStyle?.mood}</p>
      <div className="keywords">
        <strong>风格关键词:</strong>
        {artStyle?.style_keywords?.map((kw: string, i: number) => (
          <span key={i} className="keyword-tag">{kw}</span>
        ))}
      </div>
      <div className="detailed-prompt">
        <strong>详细描述:</strong>
        <p>{artStyle?.detailed_prompt}</p>
      </div>
    </div>
  </div>
);

// 子组件：实体
const EntitiesTab: React.FC<{ entities: any }> = ({ entities }) => (
  <div className="entities-tab">
    <h3>👤 角色列表 ({entities?.character_count || 0})</h3>
    <div className="characters-grid">
      {entities?.characters?.map((char: any, i: number) => (
        <div key={i} className="character-card">
          <h4>{char.elementCtx?.name}</h4>
          <p>性别: {char.elementCtx?.gender}</p>
          <p>年龄段: {char.elementCtx?.ageGroup}</p>
        </div>
      ))}
    </div>
    
    <h3>🏠 场景列表 ({entities?.scene_count || 0})</h3>
    <div className="scenes-grid">
      {entities?.scenes?.map((scene: any, i: number) => (
        <div key={i} className="scene-card">
          <h4>{scene.elementCtx?.name}</h4>
          <p>{scene.elementCtx?.prompt?.slice(0, 100)}...</p>
        </div>
      ))}
    </div>
  </div>
);

// 子组件：分镜
const StoryboardTab: React.FC<{ storyboard: any }> = ({ storyboard }) => (
  <div className="storyboard-tab">
    <h3>🎬 分镜列表</h3>
    <div className="shots-list">
      {storyboard?.shots?.slice(0, 20).map((shot: any, i: number) => (
        <div key={i} className="shot-card">
          <div className="shot-header">镜头 {shot.shot_id || i + 1}</div>
          <p><strong>场景:</strong> {shot.scene}</p>
          <p><strong>画面:</strong> {shot.description}</p>
          {shot.dialogue && <p><strong>对白:</strong> {shot.dialogue}</p>}
        </div>
      ))}
    </div>
  </div>
);

// 子组件：原始 JSON
const RawJsonTab: React.FC<{ data: any }> = ({ data }) => (
  <div className="raw-json-tab">
    <h3>📄 原始 JSON 数据</h3>
    <pre className="json-viewer">
      {JSON.stringify(data, null, 2)}
    </pre>
  </div>
);
```

#### 4.3.4 主页面组件

**文件路径**: `frontend/src/pages/NovelAnalyzer/index.tsx`

```tsx
/**
 * 小说分析主页面
 * 
 * 状态流转：input -> progress -> result
 */
import React, { useState } from 'react';
import { NovelInputPanel } from './NovelInputPanel';
import { AnalysisProgressPanel } from './AnalysisProgressPanel';
import { ResultViewerPanel } from './ResultViewerPanel';

type PageState = 'input' | 'progress' | 'result' | 'error';

export const NovelAnalyzerPage: React.FC = () => {
  const [pageState, setPageState] = useState<PageState>('input');
  const [taskId, setTaskId] = useState<string>('');
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState<string>('');

  const handleAnalysisStart = (id: string) => {
    setTaskId(id);
    setPageState('progress');
  };

  const handleComplete = (analysisResult: any) => {
    setResult(analysisResult);
    setPageState('result');
  };

  const handleError = (err: string) => {
    setError(err);
    setPageState('error');
  };

  const handleReset = () => {
    setTaskId('');
    setResult(null);
    setError('');
    setPageState('input');
  };

  return (
    <div className="novel-analyzer-page">
      {pageState === 'input' && (
        <NovelInputPanel onAnalysisStart={handleAnalysisStart} />
      )}
      
      {pageState === 'progress' && (
        <AnalysisProgressPanel
          taskId={taskId}
          onComplete={handleComplete}
          onError={handleError}
        />
      )}
      
      {pageState === 'result' && (
        <ResultViewerPanel result={result} onReset={handleReset} />
      )}
      
      {pageState === 'error' && (
        <div className="error-panel">
          <h2>❌ 分析失败</h2>
          <p>{error}</p>
          <button onClick={handleReset}>重新开始</button>
        </div>
      )}
    </div>
  );
};

export default NovelAnalyzerPage;
```

---

## 5. 开发任务清单

### 5.1 后端任务

| 序号 | 任务 | 优先级 | 预估工时 |
|------|------|--------|----------|
| B1 | 创建 `backend/api/novel_analyzer.py` 路由文件 | P0 | 2h |
| B2 | 扩展 `NovelAnalyzerOrchestrator` 支持 `on_progress` 回调 | P0 | 1h |
| B3 | 在 TaskType 中新增 `NOVEL_ANALYSIS` 类型 | P0 | 0.5h |
| B4 | 注册路由到 `api/__init__.py` | P0 | 0.5h |
| B5 | 实现日志事件推送（SSE log 事件） | P1 | 1h |

### 5.2 前端任务

| 序号 | 任务 | 优先级 | 预估工时 |
|------|------|--------|----------|
| F1 | 创建 `types/novelAnalyzer.ts` 类型定义 | P0 | 1h |
| F2 | 在 `api.ts` 中添加小说分析 API 方法 | P0 | 1h |
| F3 | 创建 `NovelInputPanel` 组件 | P0 | 2h |
| F4 | 创建 `AnalysisProgressPanel` 组件 | P0 | 3h |
| F5 | 创建 `ResultViewerPanel` 及子组件 | P0 | 4h |
| F6 | 创建 `NovelAnalyzerPage` 主页面 | P0 | 1h |
| F7 | 编写页面样式 CSS | P1 | 2h |
| F8 | 添加路由配置 | P0 | 0.5h |

---

## 6. SSE 事件协议

### 6.1 事件类型

| 事件名 | 触发时机 | 数据结构 |
|--------|----------|----------|
| `status` | 连接建立时 | `{ task_id, progress, current_step, status }` |
| `progress` | 进度更新时 | `{ task_id, phase, message, progress }` |
| `log` | 日志输出时 | `{ task_id, message, level }` |
| `completed` | 分析完成时 | `{ task_id, result: {...} }` |
| `error` | 分析失败时 | `{ task_id, error }` |
| `heartbeat` | 每30秒 | `{ task_id }` |

### 6.2 进度百分比分配

| 阶段 | 进度范围 | 描述 |
|------|----------|------|
| 初始化 | 0-5% | 创建分析器 |
| Phase 1 | 5-30% | 并行分析（梗概 + 风格） |
| Phase 2 | 30-60% | 实体提取 |
| Phase 3 | 60-75% | 结果聚合 |
| Phase 4 | 75-95% | 分镜生成 |
| 保存 | 95-100% | 保存结果文件 |

---

## 7. 注意事项

1. **大文本处理**：小说内容可能很大，前端需要考虑分片上传或限制大小
2. **超时处理**：分析可能耗时较长（5-10分钟），需要合理设置超时时间
3. **断线重连**：SSE 连接中断时，前端需要支持重新订阅
4. **结果缓存**：完成的分析结果应该缓存，避免重复查询
5. **错误恢复**：任务失败后应该支持重试，保留输入内容

---

## 8. 后续扩展

1. **历史记录**：保存历史分析任务，支持查看和重新加载
2. **批量分析**：支持同时分析多部小说
3. **结果编辑**：允许用户编辑和修正分析结果
4. **导出格式**：支持导出为 PDF、Word 等格式
5. **对比分析**：多部小说的对比分析功能

