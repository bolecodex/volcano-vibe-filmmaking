# 工作区页面开发流程

基于设计稿 `design_mockup.html` 和现有代码库，本文档详细描述了工作区页面的开发计划。

---

## 一、整体架构概览

### 1.1 页面结构

```
┌────────────────────────────────────────────────────────────────┐
│                        工作区页面                               │
├───────────┬────────────────────────────────────┬──────────────┤
│   左侧    │            主内容区                 │   右侧推拉门  │
│  导航栏   │         章节目录网格                │   章节详情    │
│  (208px)  │                                    │   (440px)    │
│           │                                    │              │
│ - 项目信息 │  ┌──────────────────────────────┐  │  - 标题导航   │
│ - 工作流程 │  │ 标题栏: 搜索/操作按钮          │  │  - 操作按钮   │
│   步骤    │  │ 章节卡片网格                   │  │  - 内容预览   │
│           │  └──────────────────────────────┘  │  - 底部统计   │
└───────────┴────────────────────────────────────┴──────────────┘
```

### 1.2 工作流程步骤

| 步骤 | 名称 | 后端API | 状态 |
|------|------|---------|------|
| 1 | 章节提取 | `POST /api/projects/split-chapters` | ✅ 已有 |
| 2 | 角色提取 | `POST /api/characters/run` | ✅ 已有 |
| 2 | 世界观分析 | `POST /api/worldbuilding/run` | ✅ 已有 |
| 2 | 叙事结构 | `POST /api/narrative/run` | ✅ 已有 |
| 3 | 风格提取 | `POST /api/style/run` | ⚠️ 需新增 |
| 4 | 配音角色 | `POST /api/voice/run` | ⚠️ 需新增 |

---

## 二、前端组件拆分

### 2.1 组件树结构

```
pages/Workspace/
├── index.tsx                    # 主入口
├── components/
│   ├── WorkflowSidebar/         # 左侧工作流导航
│   │   ├── index.tsx
│   │   ├── ProjectInfo.tsx      # 项目信息区
│   │   ├── WorkflowStep.tsx     # 工作流步骤组件
│   │   └── SubTask.tsx          # 子任务组件
│   │
│   ├── ChapterGrid/             # 章节网格区
│   │   ├── index.tsx
│   │   ├── ChapterToolbar.tsx   # 搜索/操作工具栏
│   │   ├── ChapterCard.tsx      # 章节卡片
│   │   └── ChapterEmptyState.tsx# 空状态
│   │
│   ├── ChapterSlidePanel/       # 右侧推拉门面板
│   │   ├── index.tsx
│   │   ├── PanelHeader.tsx      # 头部导航
│   │   ├── PanelActions.tsx     # 操作按钮
│   │   ├── PanelContent.tsx     # 内容预览
│   │   └── PanelFooter.tsx      # 底部统计
│   │
│   └── ProcessingOverlay/       # AI处理蒙层
│       ├── index.tsx
│       ├── ProgressBar.tsx      # 总进度条
│       ├── TaskCard.tsx         # 当前任务卡片
│       └── LogViewer.tsx        # 日志查看器
│
├── hooks/
│   ├── useWorkflow.ts           # 工作流状态管理
│   ├── useChapters.ts           # 章节数据管理
│   ├── useSlidePanel.ts         # 推拉门状态
│   └── useTaskProgress.ts       # 任务进度SSE订阅
│
└── types/
    └── workflow.ts              # 类型定义
```

### 2.2 核心组件说明

#### 2.2.1 WorkflowSidebar（左侧导航）

```typescript
// 数据结构
interface WorkflowState {
  steps: WorkflowStep[];
  currentStep: number;
  overallProgress: number;
}

interface WorkflowStep {
  id: string;
  name: string;
  status: 'pending' | 'in_progress' | 'completed' | 'error';
  progress?: number;
  result?: {
    count?: number;
    stats?: string;
  };
  subTasks?: SubTask[];
}

interface SubTask {
  id: string;
  name: string;
  status: 'pending' | 'in_progress' | 'completed' | 'error';
  progress?: number;
  canRerun: boolean;
}
```

#### 2.2.2 ChapterSlidePanel（推拉门面板）

```typescript
// 动画配置 (使用 framer-motion)
const slideAnimation = {
  initial: { x: '100%' },
  animate: { x: 0 },
  exit: { x: '100%' },
  transition: { type: 'spring', damping: 25, stiffness: 300 }
};

// 状态管理
interface SlidePanelState {
  isOpen: boolean;
  selectedChapterId: number | null;
  chapterData: ChapterDetail | null;
}
```

#### 2.2.3 ProcessingOverlay（AI处理蒙层）

```typescript
interface ProcessingState {
  isProcessing: boolean;
  overallProgress: number;
  currentTask: {
    name: string;
    description: string;
    progress: number;
    estimatedTimeLeft?: number;
  } | null;
  logs: LogEntry[];
}

interface LogEntry {
  timestamp: string;
  message: string;
  level: 'info' | 'warn' | 'error';
}
```

---

## 三、后端API适配

### 3.1 现有API汇总

| 端点 | 方法 | 功能 | 返回 |
|------|------|------|------|
| `/api/projects/current` | GET | 获取当前项目 | ProjectResponse |
| `/api/projects/chapters` | GET | 获取章节列表 | ChaptersListResponse |
| `/api/projects/chapters/{idx}` | GET | 获取章节详情 | ChapterDetailResponse |
| `/api/projects/split-chapters` | POST | 切割章节 | SplitChaptersResponse |
| `/api/projects/resplit-chapters` | POST | 重新切割 | SplitChaptersResponse |
| `/api/characters/run` | POST | 角色提取(异步) | TaskCreateResponse |
| `/api/characters/status` | GET | 角色分析状态 | AnalysisStatus |
| `/api/worldbuilding/run` | POST | 世界观分析(异步) | TaskCreateResponse |
| `/api/worldbuilding/status` | GET | 世界观状态 | AnalysisStatus |
| `/api/narrative/run` | POST | 叙事分析(异步) | TaskCreateResponse |
| `/api/narrative/status` | GET | 叙事状态 | AnalysisStatus |
| `/api/tasks/{task_id}` | GET | 获取任务状态 | TaskStatusResponse |
| `/api/tasks/{task_id}/stream` | GET | SSE进度流 | EventSource |
| `/api/tasks/{task_id}/cancel` | POST | 取消任务 | TaskCancelResponse |

### 3.2 需要新增的API

#### 3.2.1 风格提取API

```python
# backend/api/style.py

@router.post("/run", response_model=TaskCreateResponse)
async def run_style_extraction():
    """
    运行风格提取分析（异步任务）
    
    分析内容包括：
    - 文风特征（叙述视角、语言风格、句式特点）
    - 情感基调
    - 节奏把控
    - 修辞手法
    - 参考作品风格
    """
    pass

@router.get("/status")
async def get_style_status():
    """获取风格分析状态"""
    pass

@router.get("")
async def get_style_analysis():
    """获取风格分析结果"""
    pass
```

#### 3.2.2 配音角色API

```python
# backend/api/voice.py

@router.post("/run", response_model=TaskCreateResponse)
async def run_voice_character_extraction():
    """
    运行配音角色提取（异步任务）
    
    分析内容包括：
    - 角色配音需求
    - 语音特征建议
    - 情感表达要求
    - 音色参考
    """
    pass

@router.get("/status")
async def get_voice_status():
    """获取配音角色分析状态"""
    pass

@router.get("")
async def get_voice_characters():
    """获取配音角色列表"""
    pass
```

### 3.3 前端API服务扩展

```typescript
// services/api.ts 需要添加的方法

// ========== 工作流相关 ==========

/**
 * 获取项目工作流状态
 */
async getWorkflowStatus() {
  const [chapters, characters, worldbuilding, narrative] = await Promise.all([
    this.client.get('/projects/chapters').catch(() => ({ data: { success: false } })),
    this.client.get('/characters/status').catch(() => ({ data: { exists: false } })),
    this.client.get('/worldbuilding/status').catch(() => ({ data: { exists: false } })),
    this.client.get('/narrative/status').catch(() => ({ data: { exists: false } })),
  ]);
  
  return {
    chapters: chapters.data,
    characters: characters.data,
    worldbuilding: worldbuilding.data,
    narrative: narrative.data,
  };
}

/**
 * 运行角色提取
 */
async runCharacterExtraction() {
  const { data } = await this.client.post('/characters/run');
  return data;
}

/**
 * 运行世界观分析
 */
async runWorldbuildingExtraction() {
  const { data } = await this.client.post('/worldbuilding/run');
  return data;
}

/**
 * 运行叙事分析
 */
async runNarrativeExtraction() {
  const { data } = await this.client.post('/narrative/run');
  return data;
}

/**
 * 订阅任务进度（SSE）
 */
subscribeTaskProgress(taskId: string, callbacks: {
  onProgress: (data: ProgressData) => void;
  onComplete: (data: any) => void;
  onError: (error: string) => void;
}) {
  const eventSource = new EventSource(`${API_BASE}/api/tasks/${taskId}/stream`);
  
  eventSource.addEventListener('progress', (e) => {
    callbacks.onProgress(JSON.parse(e.data));
  });
  
  eventSource.addEventListener('completed', (e) => {
    callbacks.onComplete(JSON.parse(e.data));
    eventSource.close();
  });
  
  eventSource.addEventListener('error', (e) => {
    callbacks.onError(e.data ? JSON.parse(e.data).error : '连接错误');
    eventSource.close();
  });
  
  return () => eventSource.close();
}
```

---

## 四、开发阶段划分

### 阶段一：基础布局（预计 2 天）

#### 任务清单

1. **创建基础页面结构**
   - [ ] 创建 `pages/Workspace/` 目录结构
   - [ ] 实现三栏布局（左侧导航 + 主内容 + 右侧面板占位）
   - [ ] 应用设计稿色彩系统和样式

2. **实现 WorkflowSidebar**
   - [ ] 项目信息展示组件
   - [ ] 工作流步骤列表（静态UI）
   - [ ] 步骤状态样式（pending/in_progress/completed/error）
   - [ ] 子任务展示（第二步的并行任务）
   - [ ] 重新提取按钮

3. **实现 ChapterGrid**
   - [ ] 工具栏（搜索框、视图切换、操作按钮）
   - [ ] 章节卡片网格布局（响应式）
   - [ ] 卡片状态样式（普通/选中/警告）
   - [ ] 空状态展示

#### 关键代码示例

```tsx
// pages/Workspace/index.tsx
export default function WorkspacePage() {
  return (
    <div className="h-full flex bg-bg-primary">
      {/* 左侧工作流导航 */}
      <WorkflowSidebar />
      
      {/* 主内容区 */}
      <main className="flex-1 flex flex-col overflow-hidden">
        <ChapterGrid />
      </main>
      
      {/* 右侧推拉门面板 */}
      <ChapterSlidePanel />
    </div>
  );
}
```

---

### 阶段二：推拉门面板（预计 1.5 天）

#### 任务清单

1. **推拉门状态管理**
   - [ ] 创建 `useSlidePanel` hook
   - [ ] 面板打开/关闭状态
   - [ ] 当前选中章节ID管理
   - [ ] ESC键关闭

2. **推拉门动画**
   - [ ] 使用 framer-motion 实现滑入/滑出
   - [ ] 遮罩层淡入/淡出
   - [ ] 把手位置切换动画

3. **面板内容**
   - [ ] 头部：章节标题 + 上/下一章导航
   - [ ] 操作按钮：编辑、合并、删除
   - [ ] 内容预览区（滚动）
   - [ ] 底部统计信息

#### 交互逻辑

```typescript
// hooks/useSlidePanel.ts
export function useSlidePanel() {
  const [isOpen, setIsOpen] = useState(false);
  const [selectedChapterId, setSelectedChapterId] = useState<number | null>(null);
  
  const openPanel = useCallback((chapterId: number) => {
    setSelectedChapterId(chapterId);
    setIsOpen(true);
  }, []);
  
  const closePanel = useCallback(() => {
    setIsOpen(false);
    // 延迟清除选中ID，等动画结束
    setTimeout(() => setSelectedChapterId(null), 300);
  }, []);
  
  const navigateChapter = useCallback((direction: 'prev' | 'next') => {
    // 实现上/下章节切换
  }, [selectedChapterId]);
  
  // ESC 关闭
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isOpen) closePanel();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, closePanel]);
  
  return { isOpen, selectedChapterId, openPanel, closePanel, navigateChapter };
}
```

---

### 阶段三：数据对接（预计 2 天）

#### 任务清单

1. **章节数据**
   - [ ] 使用 `@tanstack/react-query` 获取章节列表
   - [ ] 章节详情按需加载
   - [ ] 搜索过滤实现
   - [ ] 重新切割功能

2. **工作流状态**
   - [ ] 创建 `useWorkflow` hook
   - [ ] 聚合各分析任务状态
   - [ ] 计算整体进度

3. **API服务扩展**
   - [ ] 添加工作流状态聚合方法
   - [ ] 添加分析任务启动方法

#### 数据流示例

```typescript
// hooks/useWorkflow.ts
export function useWorkflow() {
  const { data: project } = useQuery({
    queryKey: ['currentProject'],
    queryFn: () => api.getCurrentProject(),
  });
  
  const { data: chapters } = useQuery({
    queryKey: ['chapters'],
    queryFn: () => api.getChaptersList(),
    enabled: !!project?.project,
  });
  
  const { data: workflowStatus, refetch: refetchStatus } = useQuery({
    queryKey: ['workflowStatus'],
    queryFn: () => api.getWorkflowStatus(),
    enabled: !!chapters?.success,
    refetchInterval: 5000, // 轮询（未来替换为SSE）
  });
  
  // 计算工作流步骤状态
  const steps = useMemo(() => computeWorkflowSteps(
    chapters, 
    workflowStatus
  ), [chapters, workflowStatus]);
  
  return { project, chapters, steps, refetchStatus };
}
```

---

### 阶段四：AI处理蒙层（预计 2 天）

#### 任务清单

1. **蒙层UI**
   - [ ] 顶部警告条
   - [ ] 总进度条（带光效）
   - [ ] 当前任务卡片
   - [ ] 日志查看器（等宽字体 + 滚动）

2. **SSE进度订阅**
   - [ ] 创建 `useTaskProgress` hook
   - [ ] EventSource 连接管理
   - [ ] 进度数据解析
   - [ ] 日志累积

3. **任务编排**
   - [ ] 多任务串行执行
   - [ ] 并行任务管理（第二步的三个子任务）
   - [ ] 错误处理和重试

#### 进度订阅示例

```typescript
// hooks/useTaskProgress.ts
export function useTaskProgress() {
  const [state, setState] = useState<ProcessingState>({
    isProcessing: false,
    overallProgress: 0,
    currentTask: null,
    logs: [],
  });
  
  const eventSourceRef = useRef<EventSource | null>(null);
  
  const startTask = useCallback(async (
    taskType: 'characters' | 'worldbuilding' | 'narrative',
    onComplete?: () => void
  ) => {
    // 1. 调用API启动任务
    const result = await api.startTask(taskType);
    const taskId = result.task_id;
    
    setState(prev => ({
      ...prev,
      isProcessing: true,
      currentTask: { name: TASK_NAMES[taskType], description: '启动中...', progress: 0 },
    }));
    
    // 2. 订阅SSE
    const es = new EventSource(`${API_BASE}/api/tasks/${taskId}/stream`);
    eventSourceRef.current = es;
    
    es.addEventListener('progress', (e) => {
      const data = JSON.parse(e.data);
      setState(prev => ({
        ...prev,
        currentTask: {
          name: TASK_NAMES[taskType],
          description: data.current_step,
          progress: data.progress,
        },
        logs: [...prev.logs, { timestamp: new Date().toISOString(), message: data.current_step, level: 'info' }],
      }));
    });
    
    es.addEventListener('completed', (e) => {
      setState(prev => ({ ...prev, isProcessing: false, currentTask: null }));
      es.close();
      onComplete?.();
    });
    
    es.addEventListener('error', () => {
      setState(prev => ({ ...prev, isProcessing: false }));
      es.close();
    });
  }, []);
  
  const cancelTask = useCallback(() => {
    eventSourceRef.current?.close();
    setState(prev => ({ ...prev, isProcessing: false, currentTask: null }));
  }, []);
  
  return { ...state, startTask, cancelTask };
}
```

---

### 阶段五：完整工作流（预计 2 天）

#### 任务清单

1. **创建项目后自动流程**
   - [ ] 项目创建成功后显示蒙层
   - [ ] 自动执行章节切割
   - [ ] 切割完成后提示开始内容分析

2. **内容分析编排**
   - [ ] 角色、世界观、叙事并行执行
   - [ ] 进度汇总计算
   - [ ] 全部完成后自动进入下一步

3. **重新提取功能**
   - [ ] 各步骤重新执行按钮
   - [ ] 确认对话框
   - [ ] 状态重置

4. **错误处理**
   - [ ] 任务失败显示
   - [ ] 重试机制
   - [ ] 跳过选项

#### 工作流编排示例

```typescript
// 完整工作流执行
async function executeFullWorkflow() {
  // 阶段1：章节切割
  showOverlay('章节提取');
  await executeTask('split-chapters');
  
  // 阶段2：内容分析（并行）
  showOverlay('内容分析');
  await Promise.all([
    executeTask('characters'),
    executeTask('worldbuilding'),
    executeTask('narrative'),
  ]);
  
  // 阶段3：风格提取（TODO）
  // 阶段4：配音角色（TODO）
  
  hideOverlay();
  showSuccessMessage('分析完成！');
}
```

---

## 五、后端开发任务

### 5.1 风格提取Agent（style_anchor_agent）

**现状**：✅ Agent 已完整实现 (`agents/style_anchor_agent/agent.py`)

- `StyleAnchorAgent.process()` - Agent模式
- `StyleAnchorAgent.process_quick()` - 快速模式

**需要添加**：

1. 添加 `backend/api/style.py` 路由

```python
# backend/api/style.py

"""风格提取 API"""
import asyncio
from fastapi import APIRouter, HTTPException
from ..services.project_service import get_project_service
from ..services.task_manager import get_task_manager, TaskType, create_progress_callback
from ..models.schemas import TaskCreateResponse, TaskTypeEnum

router = APIRouter()


def _run_style_extraction_sync(task_id: str, project_path: str) -> dict:
    """风格提取同步执行函数"""
    import asyncio
    from pathlib import Path
    from core.state import OutputManager
    from agents.style_anchor_agent import StyleAnchorAgent
    
    manager = get_task_manager()
    manager.start_task(task_id)
    
    try:
        output_manager = OutputManager(project_path)
        agent = StyleAnchorAgent(
            output_manager=output_manager,
            verbose=False
        )
        
        # 使用快速模式
        result = agent.process_quick()
        return result
        
    except Exception as e:
        return {"success": False, "error": str(e)}


async def _run_style_extraction_task(task_id: str, project_path: str):
    """风格提取任务执行函数"""
    manager = get_task_manager()
    
    try:
        result = await asyncio.to_thread(
            _run_style_extraction_sync,
            task_id,
            project_path
        )
        
        if manager.is_cancelled(task_id):
            return
        
        if not result.get("success"):
            manager.fail_task(task_id, result.get("error", "风格提取失败"))
            return
        
        manager.complete_task(task_id, {
            "output_file": result.get("output_file"),
            "output_md_file": result.get("output_md_file"),
        })
        
    except asyncio.CancelledError:
        manager.cancel_task(task_id)
    except Exception as e:
        manager.fail_task(task_id, str(e))


@router.post("/run", response_model=TaskCreateResponse, summary="运行风格提取")
async def run_style_extraction():
    """运行风格提取分析（异步任务）"""
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目")
    
    project_path = current_project["project_path"]
    manager = get_task_manager()
    
    # 检查是否有同类型任务正在运行
    running_task = manager.get_running_task(project_path, TaskType.STYLE_EXTRACTION)
    if running_task:
        raise HTTPException(status_code=409, detail=f"已有风格提取任务正在运行")
    
    # 创建任务
    task_id = manager.create_task(
        task_type=TaskType.STYLE_EXTRACTION,
        project_path=project_path
    )
    
    # 启动后台任务
    task = asyncio.create_task(_run_style_extraction_task(task_id, project_path))
    manager.register_running_task(task_id, task)
    
    return TaskCreateResponse(
        success=True,
        message="风格提取任务已创建",
        task_id=task_id,
        task_type="style_extraction"
    )


@router.get("/status", summary="获取风格提取状态")
async def get_style_status():
    """获取风格提取的状态"""
    from pathlib import Path
    import json
    
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目")
    
    style_file = Path(current_project["project_path"]) / "phase1_analysis" / "style_anchor.json"
    
    if not style_file.exists():
        return {"success": True, "exists": False, "message": "风格尚未提取"}
    
    with open(style_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    return {
        "success": True,
        "exists": True,
        "message": "风格已提取",
        "updated_at": data.get("updated_at")
    }


@router.get("", summary="获取风格数据")
async def get_style_data():
    """获取风格提取结果"""
    from pathlib import Path
    import json
    
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目")
    
    style_file = Path(current_project["project_path"]) / "phase1_analysis" / "style_anchor.json"
    
    if not style_file.exists():
        raise HTTPException(status_code=404, detail="风格数据不存在")
    
    with open(style_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    return {"success": True, "data": data}
```

2. 在 `AgentRunner` 中添加方法

```python
# backend/services/agent_runner.py 添加

async def run_style_extraction(self) -> Dict[str, Any]:
    """运行风格提取"""
    self._report_progress({
        "type": "progress",
        "phase": "analysis",
        "step": "style",
        "message": "正在启动风格提取 Agent...",
        "progress": 85
    })
    
    try:
        from agents.style_anchor_agent import StyleAnchorAgent
        
        agent = StyleAnchorAgent(
            output_manager=self.output_manager,
            llm_config=None,
            verbose=False
        )
        
        self._report_progress({
            "type": "progress",
            "phase": "analysis",
            "step": "style",
            "message": "正在抽取风格特征...",
            "progress": 88
        })
        
        result = agent.process_quick()
        
        if not result.get("success"):
            raise ValueError(result.get("error", "风格提取失败"))
        
        self._report_progress({
            "type": "progress",
            "phase": "analysis",
            "step": "style",
            "message": "风格提取完成",
            "progress": 92
        })
        
        return {
            "success": True,
            "output_file": result.get("output_file"),
            "output_md_file": result.get("output_md_file"),
        }
        
    except Exception as e:
        error_msg = f"风格提取失败: {str(e)}"
        self._report_progress({
            "type": "error",
            "code": "STYLE_EXTRACTION_ERROR",
            "message": error_msg,
            "recoverable": True
        })
        return {"success": False, "error": error_msg}
```

3. 添加任务类型

```python
# backend/services/task_manager.py 添加

class TaskType(str, Enum):
    # ... 已有类型
    STYLE_EXTRACTION = "style_extraction"
    VOICE_EXTRACTION = "voice_extraction"
```

### 5.2 配音角色Agent（voice_agent）

**现状**：✅ Agent 已完整实现 (`agents/voice_agent/agent.py`)

- `VoiceAgent.process_scene_a()` - 生成配音角色声线档案
- `VoiceAgent.process_scene_b()` - 生成配音台词描述词
- `VoiceAgent.process()` - Agent模式

**需要添加**：

1. 添加 `backend/api/voice.py` 路由

```python
# backend/api/voice.py

"""配音角色 API"""
import asyncio
from fastapi import APIRouter, HTTPException, Query
from ..services.project_service import get_project_service
from ..services.task_manager import get_task_manager, TaskType, create_progress_callback
from ..models.schemas import TaskCreateResponse

router = APIRouter()


def _run_voice_extraction_sync(task_id: str, project_path: str, scene: str) -> dict:
    """配音角色提取同步执行函数"""
    from pathlib import Path
    from core.state import OutputManager
    from agents.voice_agent import VoiceAgent
    
    manager = get_task_manager()
    manager.start_task(task_id)
    
    try:
        output_manager = OutputManager(project_path)
        agent = VoiceAgent(
            output_manager=output_manager,
            verbose=False
        )
        
        if scene == "a":
            result = agent.process_scene_a()
        else:
            result = agent.process_scene_b()
        
        return result
        
    except Exception as e:
        return {"success": False, "error": str(e)}


async def _run_voice_extraction_task(task_id: str, project_path: str, scene: str):
    """配音角色任务执行函数"""
    manager = get_task_manager()
    
    try:
        result = await asyncio.to_thread(
            _run_voice_extraction_sync,
            task_id,
            project_path,
            scene
        )
        
        if manager.is_cancelled(task_id):
            return
        
        if not result.get("success"):
            manager.fail_task(task_id, result.get("error", "配音角色提取失败"))
            return
        
        manager.complete_task(task_id, result.get("result", {}))
        
    except asyncio.CancelledError:
        manager.cancel_task(task_id)
    except Exception as e:
        manager.fail_task(task_id, str(e))


@router.post("/run", response_model=TaskCreateResponse, summary="运行配音角色提取")
async def run_voice_extraction(
    scene: str = Query("a", description="场景: a=生成声线档案, b=生成台词描述词")
):
    """
    运行配音角色提取（异步任务）
    
    - scene=a: 生成角色声线档案
    - scene=b: 生成配音台词描述词
    """
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目")
    
    project_path = current_project["project_path"]
    manager = get_task_manager()
    
    # 检查是否有同类型任务正在运行
    running_task = manager.get_running_task(project_path, TaskType.VOICE_EXTRACTION)
    if running_task:
        raise HTTPException(status_code=409, detail="已有配音角色任务正在运行")
    
    # 创建任务
    task_id = manager.create_task(
        task_type=TaskType.VOICE_EXTRACTION,
        project_path=project_path
    )
    
    # 启动后台任务
    task = asyncio.create_task(_run_voice_extraction_task(task_id, project_path, scene))
    manager.register_running_task(task_id, task)
    
    return TaskCreateResponse(
        success=True,
        message=f"配音角色任务(场景{scene.upper()})已创建",
        task_id=task_id,
        task_type="voice_extraction"
    )


@router.get("/status", summary="获取配音角色状态")
async def get_voice_status():
    """获取配音角色提取的状态"""
    from pathlib import Path
    import json
    
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目")
    
    profiles_file = Path(current_project["project_path"]) / "phase2_screenplay" / "voice_profiles.json"
    scripts_file = Path(current_project["project_path"]) / "phase2_screenplay" / "voice_scripts.json"
    
    return {
        "success": True,
        "has_profiles": profiles_file.exists(),
        "has_scripts": scripts_file.exists(),
    }


@router.get("/profiles", summary="获取声线档案")
async def get_voice_profiles():
    """获取所有角色声线档案"""
    from pathlib import Path
    import json
    
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目")
    
    profiles_file = Path(current_project["project_path"]) / "phase2_screenplay" / "voice_profiles.json"
    
    if not profiles_file.exists():
        raise HTTPException(status_code=404, detail="声线档案不存在")
    
    with open(profiles_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    return {"success": True, "profiles": data}
```

### 5.3 API路由注册

```python
# backend/api/__init__.py 需要添加

from .style import router as style_router
from .voice import router as voice_router

# 在 create_app() 中注册
app.include_router(style_router, prefix="/api/style", tags=["风格分析"])
app.include_router(voice_router, prefix="/api/voice", tags=["配音角色"])
```

### 5.4 任务类型枚举更新

```python
# backend/services/task_manager.py

class TaskType(str, Enum):
    CHARACTER_EXTRACTION = "character_extraction"
    WORLDBUILDING_EXTRACTION = "worldbuilding_extraction"
    NARRATIVE_EXTRACTION = "narrative_extraction"
    STYLE_EXTRACTION = "style_extraction"      # 新增
    VOICE_EXTRACTION = "voice_extraction"      # 新增

# backend/models/schemas.py

class TaskTypeEnum(str, Enum):
    CHARACTER_EXTRACTION = "character_extraction"
    WORLDBUILDING_EXTRACTION = "worldbuilding_extraction"
    NARRATIVE_EXTRACTION = "narrative_extraction"
    STYLE_EXTRACTION = "style_extraction"      # 新增
    VOICE_EXTRACTION = "voice_extraction"      # 新增
```

---

## 六、测试计划

### 6.1 单元测试

- [ ] WorkflowSidebar 组件渲染测试
- [ ] ChapterCard 状态切换测试
- [ ] useSlidePanel hook 状态管理测试
- [ ] useTaskProgress SSE 订阅测试

### 6.2 集成测试

- [ ] 章节列表加载和显示
- [ ] 推拉门打开/关闭/导航
- [ ] 工作流状态同步
- [ ] 任务执行和进度更新

### 6.3 E2E测试

- [ ] 完整工作流执行（从项目创建到分析完成）
- [ ] 重新提取功能
- [ ] 错误恢复场景

---

## 七、时间估算

| 阶段 | 任务 | 预计时间 |
|------|------|----------|
| 1 | 基础布局 | 2 天 |
| 2 | 推拉门面板 | 1.5 天 |
| 3 | 数据对接 | 2 天 |
| 4 | AI处理蒙层 | 2 天 |
| 5 | 完整工作流 | 2 天 |
| - | 后端API补充 | 1 天 |
| - | 测试和调试 | 1.5 天 |
| **总计** | | **12 天** |

---

## 八、依赖项

### 8.1 前端依赖

```json
{
  "dependencies": {
    "@tanstack/react-query": "^5.x",    // 已有
    "framer-motion": "^11.x",           // 已有
    "lucide-react": "^0.x",             // 已有
    "tailwindcss": "^3.x"               // 已有
  }
}
```

### 8.2 后端依赖

```txt
fastapi>=0.109.0      # 已有
sse-starlette>=1.0    # 已有（用于SSE）
```

---

## 九、风险点

1. **SSE连接稳定性**：长时间任务可能导致连接断开，需要实现重连机制
2. **并行任务协调**：多个任务同时执行时的状态管理复杂度
3. **风格/配音Agent完整性**：需要确认现有实现是否满足需求
4. **性能优化**：大量章节时的虚拟列表优化

---

## 十、后续迭代

- 章节编辑功能
- 章节合并/拆分功能
- 批量操作
- 导出功能
- 更多分析维度

