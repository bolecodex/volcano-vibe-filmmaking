# TTS Agent 框架设计方案

> 基于现有 TTS Agent 后端架构，增加产物管理、会话接口设计和前端 UI 交互的完整方案。

---

## 一、现有架构概览

### 1.1 后端组件现状

| 组件 | 位置 | 状态 |
|-----|------|------|
| `TTSPipelineController` | `agents/tts_agent/controller.py` | ✅ 已实现 - 三阶段流水线控制器 |
| `TTSSessionService` | `agents/tts_agent/db_service.py` | ✅ 已实现 - 数据库持久化服务 |
| `DialogueAnalyzerAgent` | `agents/tts_agent/dialogue_analyzer.py` | ✅ 已实现 - 对话分析 Agent |
| `VoiceMatcherAgent` | `agents/tts_agent/voice_matcher.py` | ✅ 已实现 - 音色匹配 Agent |
| `tts_router.py` | `backend/doubao_tts_v2/tts_router.py` | ⚠️ 基础实现 - 需完善 |

### 1.2 三阶段流水线架构

```
用户输入 (主题 / 长文 / 对话)
         │
         ▼
╔═══════════════════════════════════════════════════════════════════════════╗
║                    DeepAgent 1: DialogueAnalyzerAgent                      ║
║                           (对话分析 Agent)                                 ║
║  上下文: 豆包2.0指令与上下文使用指南.md                                    ║
║  输出: DialogueList → tts_dialogue_items 表                                ║
╚═══════════════════════════════════════════════════════════════════════════╝
         │
         ▼ [用户确认/编辑对话列表]
╔═══════════════════════════════════════════════════════════════════════════╗
║                     DeepAgent 2: VoiceMatcherAgent                         ║
║                           (音色匹配 Agent)                                 ║
║  上下文: 音色数据库.md                                                     ║
║  输出: VoiceMappingList → tts_voice_mappings 表 + 试听音频                 ║
╚═══════════════════════════════════════════════════════════════════════════╝
         │
         ▼ [用户确认音色选择]
┌─────────────────────────────────────────────────────────────────────────────┐
│  🔄 批量语音合成 (工具直接调用)                                             │
│  输出: 分句音频 + 合并音频                                                  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 二、产物管理设计（复用 ProjectAsset 统一素材表）

### 2.1 设计原则

**不新建独立的 `tts_artifacts` 表**，而是复用现有的 `ProjectAsset` 统一素材表。

### 2.2 现有 ProjectAsset 表结构

```python
class ProjectAsset(ProjectBase):
    """统一素材表 - 管理所有类型素材：图片、视频、音频"""
    
    id = Column(String(64), primary_key=True)
    project_id = Column(Integer, ForeignKey('projects.id'))
    owner_type = Column(String(32))      # character/prop/scene/shot
    owner_id = Column(Integer)           # 所属实体ID
    asset_type = Column(String(20))      # image/video/audio
    asset_category = Column(String(32))  # portrait/full_body/keyframe/dialogue...
    file_path = Column(Text)
    file_url = Column(Text)
    file_format = Column(String(20))     # png/jpg/mp4/mp3
    file_size = Column(Integer)
    duration_ms = Column(Integer)        # 时长(毫秒) - 适用于音频
    generation_mode = Column(String(32)) # txt2img/img2img/txt2video
    model_id = Column(String(128))       # 使用的模型
    status = Column(String(20))          # pending/generating/completed/failed
    metadata_json = Column(Text)         # 扩展元数据 (JSON)
    version = Column(Integer)            # 版本号
    is_current = Column(Boolean)         # 是否当前版本
    ...
```

### 2.3 TTS 产物存储方案

**扩展 `owner_type` 枚举值（无需改表结构）：**

| owner_type | 说明 |
|------------|------|
| `tts_session` | TTS 会话产物（合并音频） |
| `tts_dialogue` | TTS 对话条目产物（单句音频） |

**扩展 `asset_category` 枚举值：**

| asset_category | 说明 |
|----------------|------|
| `preview` | 试听音频（音色匹配阶段生成） |
| `dialogue` | 单句合成音频 |
| `merged` | 合并后的完整音频 |

**扩展 `generation_mode` 枚举值：**

| generation_mode | 说明 |
|-----------------|------|
| `tts` | 文字转语音 |

### 2.4 数据库关联关系修改

```python
# tts_dialogue_items 表 - 修改 audio_path 为 asset_id
class TTSDialogueItem(ProjectBase):
    # 原有字段...
    # audio_path = Column(String(512), ...)  # 移除
    asset_id = Column(String(64), ForeignKey('project_assets.id'), nullable=True)  # 新增

# tts_voice_mappings 表 - 修改 preview_audio 为 preview_asset_id
class TTSVoiceMapping(ProjectBase):
    # 原有字段...
    # preview_audio = Column(String(512), ...)  # 移除
    preview_asset_id = Column(String(64), ForeignKey('project_assets.id'), nullable=True)  # 新增

# tts_sessions 表 - 修改 merged_audio_path 为 merged_asset_id
class TTSSession(ProjectBase):
    # 原有字段...
    # merged_audio_path = Column(String(512), ...)  # 移除
    merged_asset_id = Column(String(64), ForeignKey('project_assets.id'), nullable=True)  # 新增
```

### 2.5 产物关联关系图

```
TTSSession (tts_sessions 表)
    │
    ├── merged_asset_id ──────────────────────► ProjectAsset
    │                                            (asset_category='merged')
    │
    ├── TTSDialogueItem (tts_dialogue_items 表)
    │       └── asset_id ─────────────────────► ProjectAsset
    │                                            (asset_category='dialogue')
    │
    └── TTSVoiceMapping (tts_voice_mappings 表)
            └── preview_asset_id ─────────────► ProjectAsset
                                                 (asset_category='preview')
```

### 2.6 保存 TTS 音频资源示例

```python
async def save_tts_audio(
    session: TTSSession,
    audio_data: bytes,
    duration_ms: int,
    category: str,  # "preview" / "dialogue" / "merged"
    dialogue_item_id: Optional[int] = None,
    voice_id: Optional[str] = None,
    character: Optional[str] = None,
) -> ProjectAsset:
    """保存 TTS 音频到统一素材表"""
    
    asset_id = generate_uuid()
    file_path = f"output/tts/{session.session_id}/{asset_id}.mp3"
    
    # 保存文件到磁盘
    Path(file_path).parent.mkdir(parents=True, exist_ok=True)
    Path(file_path).write_bytes(audio_data)
    
    # 创建素材记录
    asset = ProjectAsset(
        id=asset_id,
        project_id=session.project_id,
        owner_type="tts_session" if category == "merged" else "tts_dialogue",
        owner_id=session.id if category == "merged" else dialogue_item_id,
        asset_type="audio",
        asset_category=category,
        file_path=file_path,
        file_format="mp3",
        file_size=len(audio_data),
        duration_ms=duration_ms,
        generation_mode="tts",
        status="completed",
        metadata_json=json.dumps({
            "session_id": session.session_id,
            "dialogue_item_id": dialogue_item_id,
            "voice_id": voice_id,
            "character": character,
        }),
    )
    
    db.add(asset)
    return asset
```

### 2.7 查询 TTS 产物示例

```python
# 获取 TTS 会话的所有音频产物
def get_session_assets(session_id: int) -> Dict[str, Any]:
    assets = db.query(ProjectAsset).filter(
        or_(
            and_(ProjectAsset.owner_type == "tts_session", ProjectAsset.owner_id == session_id),
            and_(ProjectAsset.owner_type == "tts_dialogue", 
                 ProjectAsset.metadata_json.contains(f'"session_id": "{session_uuid}"'))
        ),
        ProjectAsset.asset_type == "audio",
    ).all()
    
    return {
        "preview_assets": [a.to_dict() for a in assets if a.asset_category == "preview"],
        "dialogue_assets": [a.to_dict() for a in assets if a.asset_category == "dialogue"],
        "merged_asset": next((a.to_dict() for a in assets if a.asset_category == "merged"), None),
    }
```

---

## 三、后端 API 设计

### 3.1 API 路由结构

```
/api/tts/
├── sessions/                          # 会话管理
│   ├── POST   /                       # 创建会话
│   ├── GET    /                       # 列出会话（分页、筛选）
│   ├── GET    /{id}                   # 获取会话详情
│   ├── DELETE /{id}                   # 删除会话
│   └── GET    /{id}/stream            # SSE 事件流
│
├── sessions/{id}/                     # 阶段一：对话分析
│   ├── POST   /analyze                # 分析输入 (analyze 模式)
│   ├── POST   /dialogue/refine        # 对话式修改 (refine 模式)
│   ├── PUT    /dialogue               # 手动更新对话列表
│   └── POST   /dialogue/confirm       # 确认对话
│
├── sessions/{id}/                     # 阶段二：音色匹配
│   ├── POST   /match                  # 匹配音色 (match 模式)
│   ├── POST   /voice/rematch          # 重新匹配 (rematch 模式)
│   ├── PUT    /voice/{character}      # 更换音色
│   └── POST   /voice/confirm          # 确认音色
│
├── sessions/{id}/                     # 阶段三：合成
│   └── POST   /synthesize             # 批量合成
│
└── voices/                            # 音色查询
    ├── GET    /                       # 列表（支持筛选）
    └── GET    /categories             # 分类列表
```

**产物管理复用统一素材 API：**

```
/api/assets?owner_type=tts_session&owner_id={session_id}  # 获取会话产物
/api/assets/{asset_id}                                     # 获取/下载单个产物
/api/assets/{asset_id}                                     # DELETE 删除产物
```

### 3.2 会话列表增强

```python
class ListSessionsParams(BaseModel):
    """列表请求参数"""
    project_id: Optional[int] = None      # 关联项目
    status: Optional[str] = None          # 状态筛选
    created_after: Optional[datetime]     # 时间筛选
    created_before: Optional[datetime]
    search: Optional[str] = None          # 关键词搜索
    sort_by: str = "created_at"           # 排序字段
    sort_order: str = "desc"
    page: int = 1
    page_size: int = 20

class SessionListResponse(BaseModel):
    """列表响应"""
    success: bool
    sessions: List[SessionSummary]
    total: int
    page: int
    page_size: int
    has_more: bool
```

### 3.3 SSE 事件定义

```python
SSE_EVENTS = {
    # 会话级别
    "tts:session:created",       # 会话创建
    "tts:session:connected",     # SSE 连接建立
    "tts:session:ended",         # 会话结束
    
    # 阶段一：对话分析
    "tts:analyze:start",         # 开始分析
    "tts:analyze:chunk",         # 流式输出（LLM 生成中）
    "tts:analyze:complete",      # 分析完成
    
    # 阶段二：音色匹配
    "tts:match:start",           # 开始匹配
    "tts:match:character",       # 单角色匹配完成
    "tts:preview:generating",    # 试听生成中
    "tts:preview:ready",         # 试听就绪
    "tts:match:complete",        # 匹配完成
    
    # 阶段三：批量合成
    "tts:synth:start",           # 开始合成
    "tts:synth:item",            # 单句合成进度
    "tts:synth:merge",           # 合并中
    "tts:synth:complete",        # 合成完成
    
    # 错误
    "tts:error",                 # 任何阶段错误
}
```

### 3.4 会话状态机

```
                          ┌─────────────────┐
                          │ refine (修改对话) │
                          └────────┬────────┘
                                   ▼
CREATED → ANALYZING → DIALOGUE_READY → MATCHING → VOICE_READY → SYNTHESIZING → COMPLETED
                          ▲                           │
                          │                    ┌──────┴──────┐
                          │                    │ rematch     │
                          │                    │ (重匹配音色) │
                          │                    └──────┬──────┘
                          │                           ▼
                          └───────── 返回修改 ─────────┘
```

---

## 四、前端 UI 设计

### 4.1 入口集成

在首页 `Home/index.tsx` 的功能按钮区增加 TTS Agent 入口：

```tsx
// 更新 featureButtons 配置
const featureButtons = [
  { icon: Users, label: '角色库', color: 'from-indigo-500 to-purple-600', path: '/character-library' },
  { icon: Package, label: '道具库', color: 'from-amber-500 to-orange-600', path: '/prop-library' },
  { icon: LayoutGrid, label: '场景库', color: 'from-blue-500 to-cyan-600', path: '/scene-library' },
  { icon: Mic, label: '语音合成', color: 'from-pink-500 to-rose-600', path: '/tts-agent' },  // 🆕
];
```

### 4.2 路由配置

```tsx
// App.tsx 新增路由
<Route path="/tts-agent" element={<TTSAgentPage />} />
<Route path="/tts-agent/:sessionId" element={<TTSAgentPage />} />
```

### 4.3 页面目录结构

```
frontend/src/pages/TTSAgent/
├── index.tsx                    # 主页面（会话列表 / 工作区切换）
│
├── components/
│   ├── SessionList.tsx          # 会话列表（左侧边栏）
│   ├── StageIndicator.tsx       # 阶段进度指示器
│   │
│   ├── Stage1/                  # 阶段一：对话分析
│   │   ├── InputPanel.tsx       # 输入面板
│   │   ├── DialogueList.tsx     # 对话列表展示/编辑
│   │   ├── DialogueItem.tsx     # 单条对话编辑
│   │   └── RefineInput.tsx      # 对话式修改输入
│   │
│   ├── Stage2/                  # 阶段二：音色匹配
│   │   ├── VoiceMappingList.tsx # 音色映射列表
│   │   ├── VoiceCard.tsx        # 单角色音色卡片
│   │   ├── VoiceSelector.tsx    # 音色选择器（下拉）
│   │   ├── AudioPlayer.tsx      # 试听播放器
│   │   └── RematchInput.tsx     # 对话式重匹配输入
│   │
│   ├── Stage3/                  # 阶段三：合成
│   │   ├── SynthesisProgress.tsx # 合成进度
│   │   └── ResultPanel.tsx      # 结果展示
│   │
│   └── Artifacts/               # 产物管理（复用素材组件）
│       ├── ArtifactList.tsx     # 产物列表
│       ├── AudioPreview.tsx     # 音频预览播放
│       └── ExportButton.tsx     # 导出按钮
│
├── hooks/
│   ├── useTTSSession.ts         # 会话状态管理
│   ├── useTTSSSE.ts             # SSE 事件订阅
│   └── useTTSArtifacts.ts       # 产物管理
│
└── types/
    └── tts.ts                   # TypeScript 类型定义
```

### 4.4 主界面布局（三栏式）

**布局说明：**
- **左栏**：会话列表（固定宽度）
- **中栏**：主内容区（输入/流式日志/结果列表）
- **右栏**：Agent 修改面板（常驻，用于对话式修改）

**交互流程：**
1. 点击"开始分析" → 中栏显示流式日志输出
2. 流式完成 → 中栏切换为结果列表展示
3. 用户在右栏 Agent 面板输入修改指令 → 中栏再次显示流式日志 → 完成后更新列表

```
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    TTS Agent - 语音合成工作台                                  │
├────────────┬─────────────────────────────────────────────────────────┬────────────────────────┤
│            │  ┌─────────────────── 阶段进度 ───────────────────┐     │                        │
│ 📋 会话列表 │  │  ● 对话分析  ───►  ○ 音色匹配  ───►  ○ 合成    │     │  🤖 对话分析 Agent     │
│            │  └────────────────────────────────────────────────┘     │                        │
│ ┌────────┐ │                                                         │  ┌──────────────────┐  │
│ │职场面试│ │  ┌─────────────────────────────────────────────────┐   │  │ 💬 修改对话       │  │
│ │3分钟前 │ │  │              输入面板 (初始状态)                 │   │  │                  │  │
│ │● 进行中│ │  │  ┌───────────────────────────────────────────┐  │   │  │ 用户: 第二句改   │  │
│ └────────┘ │  │  │ 请输入主题、对话或长文...                 │  │   │  │ 紧张点，加结巴   │  │
│            │  │  │                                           │  │   │  │                  │  │
│ ┌────────┐ │  │  │ 例如：职场面试、恋人分手、悬疑探案        │  │   │  │ Agent: 好的，    │  │
│ │恋人分手│ │  │  └───────────────────────────────────────────┘  │   │  │ 我来修改第二句   │  │
│ │昨天    │ │  │                              [开始分析]         │   │  │ 的语气...        │  │
│ │✓ 已完成│ │  └─────────────────────────────────────────────────┘   │  │                  │  │
│ └────────┘ │                                                         │  └──────────────────┘  │
│            │  ┌─────────────────────────────────────────────────┐   │                        │
│            │  │           流式日志输出 (分析中)                  │   │  ┌──────────────────┐  │
│            │  │  ───────────────────────────────────────────    │   │  │ [输入修改指令...]│  │
│ [+ 新建]   │  │  🔄 正在分析对话结构...                         │   │  │                  │  │
│            │  │  ✓ 识别到 2 个角色                              │   │  │ [发送]           │  │
│            │  │  ✓ 解析对话 1/5...                              │   │  └──────────────────┘  │
│            │  │  ● 解析对话 2/5...                              │   │                        │
│            │  │  ▌                                              │   │  ────────────────────  │
│            │  └─────────────────────────────────────────────────┘   │  [✅ 确认进入下一阶段] │
│            │                                                         │                        │
└────────────┴─────────────────────────────────────────────────────────┴────────────────────────┘
```

**流式完成后 → 切换为结果列表：**

```
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    TTS Agent - 语音合成工作台                                  │
├────────────┬─────────────────────────────────────────────────────────┬────────────────────────┤
│            │  ┌─────────────────── 阶段进度 ───────────────────┐     │                        │
│ 📋 会话列表 │  │  ● 对话分析  ───►  ○ 音色匹配  ───►  ○ 合成    │     │  🤖 对话分析 Agent     │
│            │  └────────────────────────────────────────────────┘     │                        │
│ ┌────────┐ │                                                         │  ┌──────────────────┐  │
│ │职场面试│ │  ┌─────────────────────────────────────────────────┐   │  │ 💬 修改对话       │  │
│ │3分钟前 │ │  │                   对话列表                       │   │  │                  │  │
│ │● 进行中│ │  │  ┌───────────────────────────────────────────┐  │   │  │ 可用指令示例:    │  │
│ └────────┘ │  │  │ ☑ #1 面试官 (沉稳专业男性)                 │  │   │  │ • 第二句加结巴   │  │
│            │  │  │    [#正式专业语气]                         │  │   │  │ • 删除第3句      │  │
│ ┌────────┐ │  │  │    请先做一下自我介绍吧。                  │  │   │  │ • 加一句旁白     │  │
│ │恋人分手│ │  │  ├───────────────────────────────────────────┤  │   │  │ • 面试官语气     │  │
│ │昨天    │ │  │  │ ☐ #2 求职者 (紧张年轻女性)                 │  │   │  │   更严厉一些     │  │
│ │✓ 已完成│ │  │  │    [#略带紧张语气]                         │  │   │  │                  │  │
│ └────────┘ │  │  │    好的，我叫李明，毕业于...               │  │   │  └──────────────────┘  │
│            │  │  └───────────────────────────────────────────┘  │   │                        │
│            │  │                                                   │   │  ┌──────────────────┐  │
│ [+ 新建]   │  │  [✏️ 手动编辑]  [➕ 添加对话]  [🗑️ 批量删除]      │   │  │ [输入修改指令...]│  │
│            │  └─────────────────────────────────────────────────┘   │  │                  │  │
│            │                                                         │  │ [发送]           │  │
│            │  ┌─────────────────────────────────────────────────┐   │  └──────────────────┘  │
│            │  │ 📊 统计: 5 句对话 | 2 个角色 | 预计时长 45秒     │   │                        │
│            │  └─────────────────────────────────────────────────┘   │  ────────────────────  │
│            │                                                         │  [✅ 确认进入下一阶段] │
└────────────┴─────────────────────────────────────────────────────────┴────────────────────────┘
```

### 4.5 阶段二：音色匹配界面

**交互流程：**
1. 进入阶段二 → 自动开始匹配 → 中栏显示流式日志
2. 流式完成 → 中栏切换为音色卡片列表
3. 用户在右栏 Agent 面板输入重匹配指令 → 流式日志 → 更新结果

**匹配中 - 流式日志：**

```
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    TTS Agent - 语音合成工作台                                  │
├────────────┬─────────────────────────────────────────────────────────┬────────────────────────┤
│            │  ┌─────────────────── 阶段进度 ───────────────────┐     │                        │
│ 📋 会话列表 │  │  ✓ 对话分析  ───►  ● 音色匹配  ───►  ○ 合成    │     │  🤖 音色匹配 Agent     │
│            │  └────────────────────────────────────────────────┘     │                        │
│ ┌────────┐ │                                                         │  ┌──────────────────┐  │
│ │职场面试│ │  ┌─────────────────────────────────────────────────┐   │  │ 💬 调整音色       │  │
│ │3分钟前 │ │  │           流式日志输出 (匹配中)                  │   │  │                  │  │
│ │● 进行中│ │  │  ───────────────────────────────────────────    │   │  │ 匹配完成后可用:  │  │
│ └────────┘ │  │  🔄 正在分析角色特征...                         │   │  │ • 换个更年轻的   │  │
│            │  │  ✓ 面试官: 沉稳专业男性                         │   │  │   男声           │  │
│ ┌────────┐ │  │  ● 正在匹配音色...                              │   │  │ • 求职者声音     │  │
│ │恋人分手│ │  │    - 候选: 通用男声-沉稳 (匹配度 92%)           │   │  │   太成熟了       │  │
│ │昨天    │ │  │  ○ 求职者: 待匹配                               │   │  │ • 面试官用方言   │  │
│ │✓ 已完成│ │  │  ▌                                              │   │  │                  │  │
│ └────────┘ │  └─────────────────────────────────────────────────┘   │  └──────────────────┘  │
│            │                                                         │                        │
│ [+ 新建]   │                                                         │  ┌──────────────────┐  │
│            │                                                         │  │ [等待匹配完成...]│  │
│            │                                                         │  └──────────────────┘  │
└────────────┴─────────────────────────────────────────────────────────┴────────────────────────┘
```

**匹配完成 - 音色卡片列表：**

```
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    TTS Agent - 语音合成工作台                                  │
├────────────┬─────────────────────────────────────────────────────────┬────────────────────────┤
│            │  ┌─────────────────── 阶段进度 ───────────────────┐     │                        │
│ 📋 会话列表 │  │  ✓ 对话分析  ───►  ● 音色匹配  ───►  ○ 合成    │     │  🤖 音色匹配 Agent     │
│            │  └────────────────────────────────────────────────┘     │                        │
│ ┌────────┐ │                                                         │  ┌──────────────────┐  │
│ │职场面试│ │  ┌─────────────────────────────────────────────────┐   │  │ 💬 调整音色       │  │
│ │3分钟前 │ │  │                  音色匹配结果                    │   │  │                  │  │
│ │● 进行中│ │  │  ┌───────────────────────────────────────────┐  │   │  │ 用户: 面试官声音 │  │
│ └────────┘ │  │  │ 👤 面试官 (沉稳专业男性)                   │  │   │  │ 太老气了，换年   │  │
│            │  │  │    音色: 通用男声-沉稳                     │  │   │  │ 轻点的           │  │
│ ┌────────┐ │  │  │    理由: 沉稳专业，适合权威人物            │  │   │  │                  │  │
│ │恋人分手│ │  │  │    [▶ 00:00 ━━━○━━━ 00:05] [🔄 更换 ▼]    │  │   │  │ Agent: 好的，    │  │
│ │昨天    │ │  │  └───────────────────────────────────────────┘  │   │  │ 我来为面试官匹   │  │
│ │✓ 已完成│ │  │  ┌───────────────────────────────────────────┐  │   │  │ 配更年轻的声音.. │  │
│ └────────┘ │  │  │ 👤 求职者 (紧张年轻女性)                   │  │   │  │                  │  │
│            │  │  │    音色: Vivi 2.0                          │  │   │  └──────────────────┘  │
│ [+ 新建]   │  │  │    理由: 年轻自然，情感表达丰富            │  │   │                        │
│            │  │  │    [▶ 00:00 ━━━○━━━ 00:08] [🔄 更换 ▼]    │  │   │  ┌──────────────────┐  │
│            │  │  └───────────────────────────────────────────┘  │   │  │ [输入修改指令...]│  │
│            │  │                                                   │   │  │                  │  │
│            │  │  [🔙 返回修改对话]                                │   │  │ [发送]           │  │
│            │  └─────────────────────────────────────────────────┘   │  └──────────────────┘  │
│            │                                                         │                        │
│            │                                                         │  ────────────────────  │
│            │                                                         │  [✅ 确认进入合成阶段] │
└────────────┴─────────────────────────────────────────────────────────┴────────────────────────┘
```

### 4.6 阶段三：合成与结果界面

**交互流程：**
1. 进入阶段三 → 点击开始合成 → 中栏显示合成进度日志
2. 合成完成 → 中栏显示结果（完整音频 + 分句音频列表）
3. 右栏显示合成控制面板

**合成中 - 进度日志：**

```
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    TTS Agent - 语音合成工作台                                  │
├────────────┬─────────────────────────────────────────────────────────┬────────────────────────┤
│            │  ┌─────────────────── 阶段进度 ───────────────────┐     │                        │
│ 📋 会话列表 │  │  ✓ 对话分析  ───►  ✓ 音色匹配  ───►  ● 合成    │     │  🔊 合成控制          │
│            │  └────────────────────────────────────────────────┘     │                        │
│ ┌────────┐ │                                                         │  ┌──────────────────┐  │
│ │职场面试│ │  ┌─────────────────────────────────────────────────┐   │  │ 📊 合成统计       │  │
│ │3分钟前 │ │  │              批量合成进度                        │   │  │                  │  │
│ │● 进行中│ │  │  ───────────────────────────────────────────    │   │  │ 总句数: 12       │  │
│ └────────┘ │  │  合成进度: 8 / 12  [66%]                        │   │  │ 已完成: 8        │  │
│            │  │  [━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━○━━━━━━━━━]  │   │  │ 进行中: 1        │  │
│ ┌────────┐ │  │                                                   │   │  │ 待处理: 3        │  │
│ │恋人分手│ │  │  ✓ #1 面试官: 请先做一下自我介绍吧。            │   │  │                  │  │
│ │昨天    │ │  │  ✓ #2 求职者: 好的，我叫李明...                 │   │  │ 预计剩余: 15秒   │  │
│ │✓ 已完成│ │  │  ✓ #3 面试官: 你为什么选择我们公司?             │   │  └──────────────────┘  │
│ └────────┘ │  │  ...                                              │   │                        │
│            │  │  ✓ #7 求职者: 我有三年的相关经验...              │   │  ┌──────────────────┐  │
│ [+ 新建]   │  │  ● #8 求职者: 我相信我能胜任... (合成中)         │   │  │ ⏸️ 暂停           │  │
│            │  │  ○ #9 面试官: 你对薪资有什么期望?                │   │  │ ❌ 取消           │  │
│            │  │  ○ #10 求职者: ...                               │   │  └──────────────────┘  │
│            │  └─────────────────────────────────────────────────┘   │                        │
└────────────┴─────────────────────────────────────────────────────────┴────────────────────────┘
```

**合成完成 - 结果展示：**

```
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    TTS Agent - 语音合成工作台                                  │
├────────────┬─────────────────────────────────────────────────────────┬────────────────────────┤
│            │  ┌─────────────────── 阶段进度 ───────────────────┐     │                        │
│ 📋 会话列表 │  │  ✓ 对话分析  ───►  ✓ 音色匹配  ───►  ✓ 合成    │     │  🔊 合成结果          │
│            │  └────────────────────────────────────────────────┘     │                        │
│ ┌────────┐ │                                                         │  ┌──────────────────┐  │
│ │职场面试│ │  ┌─────────────────────────────────────────────────┐   │  │ 📊 完成统计       │  │
│ │3分钟前 │ │  │                  合成结果                        │   │  │                  │  │
│ │✓ 已完成│ │  │                                                   │   │  │ 总句数: 12       │  │
│ └────────┘ │  │  🎵 完整音频                                      │   │  │ 总时长: 2:35     │  │
│            │  │  [▶ 00:00 ━━━━━━━━━━━━━━━━━━━━━━━━━━ 02:35]       │   │  │ 文件大小: 2.3MB  │  │
│ ┌────────┐ │  │                                                   │   │  │                  │  │
│ │恋人分手│ │  │  📁 分句音频 (12个)                               │   │  │ 生成时间: 45秒   │  │
│ │昨天    │ │  │  ┌─────────────────────────────────────────────┐ │   │  └──────────────────┘  │
│ │✓ 已完成│ │  │  │ 001_面试官.mp3  [▶] 0:05                    │ │   │                        │
│ └────────┘ │  │  │ 002_求职者.mp3  [▶] 0:08                    │ │   │  ┌──────────────────┐  │
│            │  │  │ 003_面试官.mp3  [▶] 0:12                    │ │   │  │ [📥 下载完整音频]│  │
│ [+ 新建]   │  │  │ ...                                         │ │   │  │ [📦 打包下载全部]│  │
│            │  │  └─────────────────────────────────────────────┘ │   │  │ [🔄 重新合成]    │  │
│            │  │                                                   │   │  │ [🔙 返回修改]    │  │
│            │  └─────────────────────────────────────────────────┘   │  └──────────────────┘  │
└────────────┴─────────────────────────────────────────────────────────┴────────────────────────┘
```

---

## 五、核心 Hooks 设计

### 5.1 useTTSSession

```typescript
// hooks/useTTSSession.ts
interface UseTTSSessionResult {
  session: TTSSession | null;
  isLoading: boolean;
  error: string | null;
  
  // 阶段一
  analyze: (userInput: string) => Promise<void>;
  refineDialogue: (instruction: string, targetIndices?: number[]) => Promise<void>;
  updateDialogue: (dialogueList: DialogueItem[]) => Promise<void>;
  confirmDialogue: () => Promise<void>;
  
  // 阶段二
  matchVoices: () => Promise<void>;
  rematchVoice: (instruction: string, targetCharacters?: string[]) => Promise<void>;
  changeVoice: (character: string, voiceId: string) => Promise<void>;
  confirmVoices: () => Promise<void>;
  
  // 阶段三
  synthesize: () => Promise<void>;
  
  // 会话管理
  createSession: () => Promise<string>;
  loadSession: (sessionId: string) => Promise<void>;
  deleteSession: () => Promise<void>;
}

export function useTTSSession(sessionId?: string): UseTTSSessionResult {
  // 实现...
}
```

### 5.2 useTTSSSE

```typescript
// hooks/useTTSSSE.ts
interface TTSEvent {
  type: string;
  data: any;
}

export function useTTSSSE(
  sessionId: string,
  onEvent: (event: TTSEvent) => void,
): {
  isConnected: boolean;
  error: string | null;
} {
  useEffect(() => {
    const eventSource = new EventSource(`/api/tts/sessions/${sessionId}/stream`);
    
    eventSource.addEventListener('tts:analyze:complete', (e) => {
      onEvent({ type: 'analyze:complete', data: JSON.parse(e.data) });
    });
    
    eventSource.addEventListener('tts:synth:progress', (e) => {
      onEvent({ type: 'synth:progress', data: JSON.parse(e.data) });
    });
    
    // ... 其他事件监听
    
    return () => eventSource.close();
  }, [sessionId, onEvent]);
  
  // ...
}
```

---

## 六、服务层架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              FastAPI Router                                  │
│                           (tts_router.py)                                    │
└───────────────────────────────────┬─────────────────────────────────────────┘
                                    │
                    ┌───────────────┼───────────────┐
                    ▼               ▼               ▼
┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐
│  TTSSessionService  │  │   TTSVoiceService   │  │  (复用 AssetService) │
│                     │  │                     │  │                     │
│ - create_session    │  │ - list_voices       │  │ - get_assets        │
│ - get_session       │  │ - get_categories    │  │ - download_asset    │
│ - list_sessions     │  │ - recommend_voice   │  │ - delete_asset      │
│ - update_session    │  │                     │  │                     │
│ - delete_session    │  │                     │  │                     │
└──────────┬──────────┘  └─────────────────────┘  └─────────────────────┘
           │
           ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         TTSPipelineController                                │
│                                                                              │
│  stage1_analyze() → stage1_refine() → stage2_match() → stage3_synthesize()  │
└──────────────────────────────────┬──────────────────────────────────────────┘
                                   │
                    ┌──────────────┴──────────────┐
                    ▼                             ▼
        ┌───────────────────────┐     ┌───────────────────────┐
        │ DialogueAnalyzerAgent │     │  VoiceMatcherAgent    │
        │   (LangGraph Agent)   │     │   (LangGraph Agent)   │
        └───────────────────────┘     └───────────────────────┘
```

---

## 七、实施计划

### 第一阶段：数据库修改

| 任务 | 文件 | 说明 |
|-----|------|------|
| 修改 TTSDialogueItem | `tts_db_models.py` | `audio_path` → `asset_id` |
| 修改 TTSVoiceMapping | `tts_db_models.py` | `preview_audio` → `preview_asset_id` |
| 修改 TTSSession | `tts_db_models.py` | `merged_audio_path` → `merged_asset_id` |
| 数据库迁移脚本 | `migrations/` | 迁移现有数据 |

### 第二阶段：后端 API 完善

| 任务 | 文件 | 说明 |
|-----|------|------|
| 产物保存逻辑 | `controller.py` | 使用 ProjectAsset 保存音频 |
| 会话列表增强 | `tts_router.py` | 分页、筛选、搜索 |
| SSE 事件完善 | `tts_router.py` | 流式进度通知 |
| 音色查询 API | `tts_router.py` | 音色列表和分类 |

### 第三阶段：前端基础页面

| 任务 | 文件 | 说明 |
|-----|------|------|
| 入口集成 | `Home/index.tsx` | 功能按钮增加入口 |
| 路由配置 | `App.tsx` | 新增路由 |
| 主页面框架 | `TTSAgent/index.tsx` | 左右布局 + 阶段切换 |
| 会话列表 | `SessionList.tsx` | 会话管理 |
| 类型定义 | `types/tts.ts` | TypeScript 类型 |

### 第四阶段：阶段一 UI

| 任务 | 文件 | 说明 |
|-----|------|------|
| 输入面板 | `Stage1/InputPanel.tsx` | 输入框 + 示例 |
| 对话列表 | `Stage1/DialogueList.tsx` | 展示/编辑列表 |
| 对话式修改 | `Stage1/RefineInput.tsx` | 自然语言修改 |
| 状态管理 | `hooks/useTTSSession.ts` | React 状态 Hook |

### 第五阶段：阶段二 UI

| 任务 | 文件 | 说明 |
|-----|------|------|
| 音色卡片 | `Stage2/VoiceCard.tsx` | 角色音色展示 |
| 音频播放器 | `Stage2/AudioPlayer.tsx` | 试听播放 |
| 音色选择器 | `Stage2/VoiceSelector.tsx` | 下拉选择 |
| 重匹配输入 | `Stage2/RematchInput.tsx` | 对话式重匹配 |

### 第六阶段：阶段三 UI + 产物管理

| 任务 | 文件 | 说明 |
|-----|------|------|
| 合成进度 | `Stage3/SynthesisProgress.tsx` | 进度展示 |
| 结果面板 | `Stage3/ResultPanel.tsx` | 音频播放/下载 |
| SSE 事件 Hook | `hooks/useTTSSSE.ts` | 实时进度订阅 |
| 导出功能 | `Artifacts/ExportButton.tsx` | 打包下载 |

---

## 八、关键代码示例

### 8.1 音频播放器组件

```tsx
// components/Stage2/AudioPlayer.tsx
interface AudioPlayerProps {
  src: string;
  title?: string;
}

export function AudioPlayer({ src, title }: AudioPlayerProps) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  
  const togglePlay = async () => {
    if (!audioRef.current) return;
    
    if (isPlaying) {
      audioRef.current.pause();
    } else {
      await audioRef.current.play();
    }
    setIsPlaying(!isPlaying);
  };
  
  return (
    <div className="flex items-center gap-3 p-3 bg-white/5 rounded-lg">
      <button onClick={togglePlay} className="...">
        {isPlaying ? <Pause size={16} /> : <Play size={16} />}
      </button>
      
      <div className="flex-1">
        <div className="text-xs text-gray-400 mb-1">{title}</div>
        <div className="h-1 bg-white/10 rounded-full">
          <div 
            className="h-full bg-purple-500 rounded-full" 
            style={{ width: `${(currentTime / duration) * 100}%` }}
          />
        </div>
      </div>
      
      <span className="text-xs text-gray-500">
        {formatTime(currentTime)} / {formatTime(duration)}
      </span>
      
      <audio
        ref={audioRef}
        src={src}
        onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
        onLoadedMetadata={(e) => setDuration(e.currentTarget.duration)}
        onEnded={() => setIsPlaying(false)}
      />
    </div>
  );
}
```

### 8.2 下载音频

```typescript
// 下载单个音频
const downloadAudio = async (assetId: string, filename: string) => {
  const response = await fetch(`/api/assets/${assetId}/download`);
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  
  URL.revokeObjectURL(url);
};

// 打包下载所有
const downloadAll = async (sessionId: string) => {
  const response = await fetch(
    `/api/assets/export?owner_type=tts_session&owner_id=${sessionId}`
  );
  const blob = await response.blob();
  // ...
};
```

---

## 九、优势总结

1. **统一资源管理** - 所有媒体资源在 `ProjectAsset` 一张表，便于全局查询和管理
2. **复用现有 API** - `/api/assets` 接口可直接用于 TTS 产物的增删查
3. **版本管理** - `ProjectAsset` 支持 `version`、`parent_id`、`is_current` 字段
4. **生成追溯** - 记录 `model_id`、`generation_mode`、`metadata` 等信息
5. **任务队列集成** - `TaskQueue` 已支持 audio 类型任务，可无缝集成
6. **缩略图/波形图** - 可复用缩略图字段存储音频波形图（未来扩展）

---

## 参考文档

- [TTS Agent 架构设计](../backend/doubao_tts_v2/docs/TTS_Agent架构设计.md)
- [豆包2.0指令与上下文使用指南](../backend/doubao_tts_v2/docs/豆包2.0指令与上下文使用指南.md)
- [音色数据库](../backend/doubao_tts_v2/docs/音色数据库.md)
- [数据库结构概览](./database_structure_overview.md)
