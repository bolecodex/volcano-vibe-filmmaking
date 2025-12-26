# 🎬 StoryboardAgent 分镜设计 Agent 架构设计

## 概述

StoryboardAgent 是一个分镜设计智能体，负责将剧本场景转化为动漫分镜脚本。

**核心功能**：一次性生成完整分镜脚本，同步完成：
- 分镜拆解 - 识别节拍点、划分帧边界、预估时长
- 镜头设计 - 设计景别、机位、运动、构图
- 画面描述 - 生成可视化的画面描述

> **设计理念**：分镜拆解与镜头设计高度关联（如情绪高潮既需单独成帧也需特写镜头），
> 采用合并流程可避免信息丢失，提升生成质量和效率。

## 在系统中的位置

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          Phase 3: 视觉/配音阶段                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│    ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐     │
│    │ StyleAnchorAgent│────▶│ StoryboardAgent │────▶│ 角色设计Agent   │     │
│    │   (风格锚点)     │     │   (分镜设计) ⭐  │     │   (规划中)      │     │
│    └─────────────────┘     └─────────────────┘     └─────────────────┘     │
│                                    │                                        │
│                                    ▼                                        │
│                           ┌─────────────────┐                              │
│                           │  VoiceAgent     │                              │
│                           │  (配音描述词)    │                              │
│                           └─────────────────┘                              │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 数据流图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              StoryboardAgent                                 │
└─────────────────────────────────────────────────────────────────────────────┘

                              ┌──────────────────┐
                              │     输入源        │
                              │    (Input)       │
                              └────────┬─────────┘
                                       │
        ┌──────────────────────────────┼──────────────────────────────┐
        │                              │                              │
        ▼                              ▼                              ▼
┌───────────────────┐      ┌───────────────────┐      ┌───────────────────┐
│   剧本文件         │      │   角色信息文件     │      │   风格锚点文件     │
│   screenplay.md   │      │  characters.json  │      │  style_anchor.md  │
│   (必需)          │      │  (推荐)           │      │  (推荐)           │
└─────────┬─────────┘      └─────────┬─────────┘      └─────────┬─────────┘
          │                          │                          │
          └──────────────────────────┼──────────────────────────┘
                                     │
                                     ▼
                      ┌──────────────────────────┐
                      │   generate_storyboard()  │
                      │   分镜脚本生成            │
                      │   ┌────────────────────┐ │
                      │   │ 同步完成:          │ │
                      │   │ • 分镜拆解         │ │
                      │   │ • 镜头设计         │ │
                      │   │ • 画面描述         │ │
                      │   └────────────────────┘ │
                      └────────────┬─────────────┘
                                   │
                                   ▼
                      ┌──────────────────────────┐
                      │        输出文件           │
                      │  ┌────────────────────┐  │
                      │  │ • storyboard.json  │  │
                      │  │ • 分镜脚本.md       │  │
                      │  └────────────────────┘  │
                      └──────────────────────────┘
```

---

## 核心流程：分镜脚本生成

一次性完成分镜拆解与镜头设计，**并发生成**所有场景的分镜脚本（场景间无依赖）。

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      分镜脚本生成流程                                         │
└─────────────────────────────────────────────────────────────────────────────┘

┌───────────────────┐
│ 输入: 剧本 + 风格  │
└─────────┬─────────┘
          │
          ▼
┌──────────────────────────────────┐
│  load_inputs()                   │
│  加载输入文件                     │
│  ┌────────────────────────────┐  │
│  │ • 剧本 (screenplay.md)    │  │
│  │ • 角色信息 (characters)   │  │
│  │ • 风格锚点 (style_anchor) │  │
│  └────────────────────────────┘  │
└─────────────────┬────────────────┘
                  │
                  ▼
┌──────────────────────────────────┐
│  parse_scenes()                  │
│  解析场景结构                     │
│  ┌────────────────────────────┐  │
│  │ 提取内容:                   │  │
│  │ • 场景编号 (S01, S02...)   │  │
│  │ • 场景类型 (INT/EXT)       │  │
│  │ • 地点 + 时间              │  │
│  │ • 场景描述                 │  │
│  │ • 动作列表                 │  │
│  │ • 对白列表                 │  │
│  └────────────────────────────┘  │
└─────────────────┬────────────────┘
                  │
                  ▼
        ┌─────────┴─────────┐
        │   并发生成所有场景  │  ← 场景间无依赖，可并行处理
        └─────────┬─────────┘
                  │
          ┌───────┼───────┐
          ▼       ▼       ▼
       [S01]   [S02]   [S03] ...  ← asyncio.gather() 并发
          │       │       │
          └───────┼───────┘
                  ▼
┌──────────────────────────────────────────────────────────────────────────┐
│  generate_scene_storyboard()                                              │
│  生成单个场景的分镜脚本（同步完成拆解+设计）【并发执行】                      │
│  ┌──────────────────────────────────────────────────────────────────────┐│
│  │                                                                      ││
│  │  ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐    ││
│  │  │  识别节拍点      │   │  设计镜头语言    │   │  生成画面描述    │    ││
│  │  ├─────────────────┤   ├─────────────────┤   ├─────────────────┤    ││
│  │  │ • 开场/建立     │   │ • 景别选择      │   │ • 画面主体      │    ││
│  │  │ • 对话          │ + │ • 镜头运动      │ + │ • 角色位置/姿态 │    ││
│  │  │ • 动作/反应     │   │ • 机位角度      │   │ • 背景环境      │    ││
│  │  │ • 情绪转折      │   │ • 构图设计      │   │ • 光影/氛围     │    ││
│  │  │ • 高潮/结束     │   │                 │   │                 │    ││
│  │  └─────────────────┘   └─────────────────┘   └─────────────────┘    ││
│  │                              ↓                                       ││
│  │                    ┌─────────────────┐                               ││
│  │                    │  预估帧时长      │                               ││
│  │                    ├─────────────────┤                               ││
│  │                    │ • 对白: 字数×0.15秒                             ││
│  │                    │ • 动作: 复杂度×基准                             ││
│  │                    │ • 静止: 1-3秒                                   ││
│  │                    └─────────────────┘                               ││
│  │                                                                      ││
│  └──────────────────────────────────────────────────────────────────────┘│
└─────────────────┬────────────────────────────────────────────────────────┘
                  │
                  ▼
┌──────────────────────────────────┐
│  validate_storyboard()           │
│  验证分镜脚本                     │
│  ┌────────────────────────────┐  │
│  │ 检查项:                     │  │
│  │ • 帧编号连续性             │  │
│  │ • 时长合理性               │  │
│  │ • 对白完整性               │  │
│  │ • 180度规则                │  │
│  │ • 景别跳跃检测             │  │
│  └────────────────────────────┘  │
└─────────────────┬────────────────┘
                  │
                  ▼
┌──────────────────────────────────┐
│  save_storyboard()               │
│  保存分镜脚本                     │
│  ┌────────────────────────────┐  │
│  │ 输出格式:                   │  │
│  │ • storyboard.json          │  │
│  │ • 分镜脚本.md              │  │
│  └────────────────────────────┘  │
└──────────────────────────────────┘
```

---

## 设计规则参考

### 节拍识别与帧划分

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         节拍识别与帧划分                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  节拍类型              划分原则                  推荐景别                    │
│  ─────────────────────────────────────────────────────────────────────────  │
│  开场/建立      →     1-2帧                →    ELS/LS                      │
│  对话          →     每句1-2帧             →    MS/MCU + 越肩               │
│  动作          →     每动作1-3帧           →    MS/LS (全身) 或 CU (细节)    │
│  反应          →     单独1帧               →    CU/MCU                       │
│  情绪转折       →     单独1帧 + 停顿        →    CU/ECU                       │
│  高潮          →     2-4帧 (节奏加快)      →    多种景别快切                  │
│  结束/过渡      →     1-2帧                →    LS/ELS                       │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 景别选择逻辑

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         景别选择决策树                                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  帧类型是什么？                                                              │
│  │                                                                          │
│  ├─→ 建立镜头（场景开始）                                                    │
│  │   └─→ LS 或 ELS                                                         │
│  │                                                                          │
│  ├─→ 对话场景                                                               │
│  │   ├─→ 情绪平淡 → MS 或 MCU                                              │
│  │   ├─→ 情绪强烈 → CU 或 ECU                                              │
│  │   └─→ 多人对话 → MLS 或 MS (含多人)                                     │
│  │                                                                          │
│  ├─→ 动作场景                                                               │
│  │   ├─→ 全身动作 → LS 或 MLS                                              │
│  │   ├─→ 上半身动作 → MS                                                   │
│  │   └─→ 细节动作 → CU 或 ECU                                              │
│  │                                                                          │
│  ├─→ 反应镜头                                                               │
│  │   └─→ CU 或 MCU                                                         │
│  │                                                                          │
│  ├─→ 物品/细节展示                                                          │
│  │   └─→ ECU 或 CU                                                         │
│  │                                                                          │
│  └─→ 过渡/结束镜头                                                          │
│      └─→ LS 或 ELS                                                         │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 镜头运动选择逻辑

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        镜头运动决策树                                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  帧内容是什么？                                                              │
│  │                                                                          │
│  ├─→ 静态对话/思考                                                          │
│  │   └─→ STATIC                                                            │
│  │                                                                          │
│  ├─→ 角色移动                                                               │
│  │   ├─→ 水平移动 → TRACK 或 PAN                                           │
│  │   └─→ 垂直移动 → CRANE 或 TILT                                          │
│  │                                                                          │
│  ├─→ 环境展示                                                               │
│  │   └─→ PAN (水平) 或 TILT (垂直)                                         │
│  │                                                                          │
│  ├─→ 情绪强化                                                               │
│  │   ├─→ 靠近角色 → DOLLY IN                                               │
│  │   ├─→ 远离角色 → DOLLY OUT                                              │
│  │   └─→ 快速聚焦 → ZOOM                                                   │
│  │                                                                          │
│  ├─→ 紧张/不安场景                                                          │
│  │   └─→ HANDHELD                                                          │
│  │                                                                          │
│  └─→ 戏剧性揭示                                                             │
│      └─→ ARC 或 CRANE                                                      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 数据模型

### ShotType（景别类型）

```
┌─────────────────────────────────────┐
│            ShotType                 │
├─────────────────────────────────────┤
│ ECU  = "大特写"    # Extreme Close-Up│
│      面部局部、物品细节              │
│ CU   = "特写"      # Close-Up       │
│      头部、面部表情                  │
│ MCU  = "中近景"    # Medium Close-Up │
│      胸部以上                        │
│ MS   = "中景"      # Medium Shot    │
│      腰部以上                        │
│ MLS  = "中远景"    # Medium Long    │
│      膝盖以上                        │
│ LS   = "远景"      # Long Shot      │
│      全身 + 部分环境                 │
│ ELS  = "大远景"    # Extreme Long   │
│      场景全貌                        │
└─────────────────────────────────────┘
```

### CameraMovement（镜头运动）

```
┌─────────────────────────────────────┐
│         CameraMovement              │
├─────────────────────────────────────┤
│ STATIC  = "静止"   # 固定镜头       │
│ PAN     = "摇"     # 水平旋转       │
│ TILT    = "俯仰"   # 垂直旋转       │
│ DOLLY   = "推拉"   # 前进/后退      │
│ TRACK   = "跟"     # 跟随移动       │
│ CRANE   = "升降"   # 垂直移动       │
│ ZOOM    = "变焦"   # 焦距变化       │
│ HANDHELD = "手持"  # 手持晃动       │
│ ARC     = "弧线"   # 绕角色移动     │
└─────────────────────────────────────┘
```

### CameraAngle（机位角度）

```
┌─────────────────────────────────────┐
│          CameraAngle                │
├─────────────────────────────────────┤
│ EYE_LEVEL     = "平视"              │
│   标准视角，客观呈现                 │
│ HIGH_ANGLE    = "俯拍"              │
│   渺小、压迫感、全局观               │
│ LOW_ANGLE     = "仰拍"              │
│   威严、强大、英雄感                 │
│ BIRDS_EYE     = "鸟瞰"              │
│   神视角、场景全貌                   │
│ WORMS_EYE     = "蚁视"              │
│   极低角度、压迫感极强               │
│ DUTCH_ANGLE   = "荷兰角"            │
│   倾斜、不安、紧张                   │
│ POV           = "主观视角"           │
│   角色视角                          │
│ OVER_SHOULDER = "越肩"              │
│   对话场景常用                       │
└─────────────────────────────────────┘
```

### StoryboardFrame（分镜帧）

```
┌─────────────────────────────────────┐
│         StoryboardFrame             │
├─────────────────────────────────────┤
│ # 基础信息                          │
│ frame_id: str          # 帧唯一ID   │
│ frame_number: int      # 帧序号     │
│ scene_number: int      # 所属场景   │
│ episode_number: int    # 所属集数   │
├─────────────────────────────────────┤
│ # 镜头设计                          │
│ shot_type: ShotType    # 景别       │
│ camera_movement: CameraMovement     │
│                        # 镜头运动   │
│ camera_angle: CameraAngle           │
│                        # 机位角度   │
│ composition_notes: str # 构图说明   │
├─────────────────────────────────────┤
│ # 画面内容                          │
│ visual_description: str # 画面描述  │
│ characters_in_frame: List[str]      │
│                        # 出镜角色   │
│ character_positions: Dict[str, str] │
│                        # 角色位置   │
│ action_description: str # 动作描述  │
│ background_description: str         │
│                        # 背景描述   │
│ lighting: str          # 光影效果   │
│ mood: str              # 情绪氛围   │
├─────────────────────────────────────┤
│ # 声音设计                          │
│ dialogue: Optional[str]  # 对白     │
│ dialogue_character: Optional[str]   │
│                        # 说话角色   │
│ sound_effects: List[str] # 音效     │
│ music_note: Optional[str] # 配乐提示│
├─────────────────────────────────────┤
│ # 时间控制                          │
│ duration: float        # 时长(秒)   │
│ timing_note: str       # 节奏备注   │
├─────────────────────────────────────┤
│ # 元数据                            │
│ source_action: Optional[str]        │
│                        # 来源动作   │
│ source_dialogue_id: Optional[str]   │
│                        # 来源对白ID │
│ notes: Optional[str]   # 导演备注   │
└─────────────────────────────────────┘
```

### SceneStoryboard（场景分镜）

```
┌─────────────────────────────────────┐
│        SceneStoryboard              │
├─────────────────────────────────────┤
│ scene_id: str          # 场景ID     │
│ scene_number: int      # 场景编号   │
│ episode_number: int    # 集数       │
├─────────────────────────────────────┤
│ scene_heading: str     # 场景标题   │
│   例: "INT. 咖啡馆 - 日"            │
│ scene_description: str # 场景描述   │
├─────────────────────────────────────┤
│ frames: List[StoryboardFrame]       │
│                        # 分镜帧列表 │
│ total_frames: int      # 帧总数     │
│ total_duration: float  # 总时长(秒) │
├─────────────────────────────────────┤
│ characters: List[str]  # 出场角色   │
│ key_emotions: List[str] # 关键情绪  │
│ transition_in: str     # 入场转场   │
│ transition_out: str    # 出场转场   │
└─────────────────────────────────────┘
```

### StoryboardState（状态管理）

```
┌─────────────────────────────────────┐
│         StoryboardState             │
├─────────────────────────────────────┤
│ # 输入文件路径                       │
│ screenplay_path: str   # 剧本JSON   │
│ characters_path: Optional[str]      │
│                        # 角色文件   │
│ style_anchor_path: Optional[str]    │
│                        # 风格文件   │
├─────────────────────────────────────┤
│ # 处理结果                          │
│ scenes: List[Dict]     # 解析的场景 │
│ storyboards: List[SceneStoryboard]  │
│                        # 分镜脚本   │
├─────────────────────────────────────┤
│ # 进度跟踪                          │
│ current_scene: int     # 当前场景   │
│ current_frame: int     # 当前帧     │
│ processed_scenes: int  # 已处理场景 │
│ total_scenes: int      # 场景总数   │
│ processed_frames: int  # 已处理帧   │
│ total_frames: int      # 帧总数     │
├─────────────────────────────────────┤
│ # 日志                              │
│ messages: List[str]    # 处理日志   │
│ errors: List[str]      # 错误日志   │
│ warnings: List[str]    # 警告日志   │
└─────────────────────────────────────┘
```

---

## 核心组件

| 组件 | 职责 |
|------|------|
| `StoryboardAgent` | 主控制器，协调整个分镜设计流程 |
| `StoryboardGenerator` | 核心生成逻辑，同步完成拆解+设计 |
| `StoryboardValidator` | 分镜规范性验证 |
| `StoryboardState` | 状态管理 |
| `OutputManager` | 统一输出管理 |

---

## LangGraph 并发架构

参考 WorldbuildingAgent 的章节并发处理实现，使用 LangGraph 的 `Send` API 实现两层并发：

### 并发流程图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       LangGraph 并发处理流程                                  │
│                      （每集独立处理并立即保存）                                 │
└─────────────────────────────────────────────────────────────────────────────┘

                              ┌──────────────┐
                              │  load_inputs │
                              └──────┬───────┘
                                     │
                     ┌───────────────┼───────────────┐
                     │               │               │
                     ▼               ▼               ▼
              ┌─────────────┐ ┌─────────────┐ ┌─────────────┐
              │ Episode 1   │ │ Episode 2   │ │ Episode N   │  ← Send() 并发
              │ ┌─────────┐ │ │ ┌─────────┐ │ │ ┌─────────┐ │
              │ │Scene 1  │ │ │ │Scene 1  │ │ │ │Scene 1  │ │
              │ │Scene 2  │ │ │ │Scene 2  │ │ │ │Scene 2  │ │
              │ │  ...    │ │ │ │  ...    │ │ │ │  ...    │ │
              │ └─────────┘ │ │ └─────────┘ │ │ └─────────┘ │
              │      ↓      │ │      ↓      │ │      ↓      │
              │  validate   │ │  validate   │ │  validate   │  ← 每集独立验证
              │      ↓      │ │      ↓      │ │      ↓      │
              │    save     │ │    save     │ │    save     │  ← 立即保存
              │ episode_01  │ │ episode_02  │ │ episode_N   │
              │   .json     │ │   .json     │ │   .json     │
              └─────────────┘ └─────────────┘ └─────────────┘
                     │               │               │
                     └───────────────┼───────────────┘
                                     │
                                     ▼
                              ┌──────────────┐
                              │   complete   │  ← 所有集处理完成
                              └──────────────┘
```

**设计优势**：
- ✅ 每集处理完立即保存，快速看到结果
- ✅ 失败时不丢失已处理的数据
- ✅ 内存占用小（不需要缓存所有集）
- ✅ 无需合并步骤，简化流程

### LangGraph 实现代码示例

```python
from langgraph.graph import StateGraph, END
from langgraph.constants import Send
from typing import TypedDict, List, Annotated
import operator

class StoryboardState(TypedDict):
    episodes: List[dict]           # 所有集的剧本
    completed_count: int           # 已完成集数
    total_count: int               # 总集数
    
class EpisodeState(TypedDict):
    episode_number: int
    scenes: List[dict]
    output_dir: str

# 节点函数
def load_inputs(state: StoryboardState) -> StoryboardState:
    """加载所有集的剧本"""
    # 从 phase2_screenplay/episodes/*.json 加载
    episodes = load_all_episodes()
    return {
        "episodes": episodes,
        "completed_count": 0,
        "total_count": len(episodes)
    }

def process_episode(state: EpisodeState) -> dict:
    """处理单集：生成 → 验证 → 保存（并发执行）"""
    episode_num = state["episode_number"]
    scenes = state["scenes"]
    output_dir = state["output_dir"]
    
    # 1. 为该集的每个场景生成分镜
    scene_storyboards = []
    for scene in scenes:
        storyboard = generate_scene_storyboard(scene)
        scene_storyboards.append(storyboard)
    
    episode_storyboard = {
        "episode_number": episode_num,
        "scenes": scene_storyboards,
        "total_frames": sum(len(s["frames"]) for s in scene_storyboards)
    }
    
    # 2. 验证该集分镜
    validated = validate_episode_storyboard(episode_storyboard)
    
    # 3. 立即保存该集
    output_path = f"{output_dir}/episodes/episode_{episode_num:02d}.json"
    save_json(validated, output_path)
    
    return {"completed_count": 1}  # 累加计数

def continue_to_episodes(state: StoryboardState) -> List[Send]:
    """分发到各集并发处理"""
    return [
        Send("process_episode", {
            "episode_number": ep["episode_number"],
            "scenes": ep["scenes"],
            "output_dir": "phase3_visual/storyboard"
        })
        for ep in state["episodes"]
    ]

def on_complete(state: StoryboardState) -> dict:
    """所有集处理完成"""
    print(f"✅ 全部完成: {state['completed_count']}/{state['total_count']} 集")
    return {}

# 构建图
graph = StateGraph(StoryboardState)

graph.add_node("load_inputs", load_inputs)
graph.add_node("process_episode", process_episode)  # 包含验证+保存
graph.add_node("on_complete", on_complete)

graph.set_entry_point("load_inputs")
graph.add_conditional_edges("load_inputs", continue_to_episodes, ["process_episode"])
graph.add_edge("process_episode", "on_complete")
graph.add_edge("on_complete", END)

app = graph.compile()
```

### 并发控制参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `max_concurrent_episodes` | 10 | 最大并发处理集数 |
| `max_concurrent_scenes` | 5 | 单集内最大并发场景数 |
| `retry_on_failure` | 3 | 失败重试次数 |
| `timeout_per_scene` | 60s | 单场景处理超时 |

---

## 工具函数 (Tools)

| 工具 | 功能 | 说明 |
|------|------|------|
| `load_inputs` | 加载输入文件 | 剧本、角色、风格锚点 |
| `parse_scenes` | 解析场景结构 | 提取场景列表 |
| `generate_scene_storyboard` | 生成单场景分镜 | 核心工具，同步完成拆解+设计 |
| `generate_all_storyboards` | 并发生成分镜 | asyncio.gather() 并行处理所有场景 |
| `validate_storyboard` | 验证分镜脚本 | 检查规范性和完整性 |
| `save_storyboard` | 保存分镜脚本 | 输出 JSON + Markdown |
| `export_storyboard_pdf` | 导出分镜PDF | 可选导出格式 |
| `export_storyboard_html` | 导出分镜HTML | 可选导出格式 |
| `get_scene_storyboard` | 获取单场景分镜 | 查询已生成的分镜 |
| `update_frame` | 更新单帧 | 修改指定帧的内容 |

---

## 处理模式

| 模式 | 说明 |
|------|------|
| `process_quick` | 快速模式，直接执行标准流程 |
| `process` | Agent 模式，使用 DeepAgent 智能决策 |
| `stream_process` | 流式模式，流式输出处理过程 |
| `process_scene` | 单场景模式，处理指定场景 |

---

## 执行流程

### 快速模式 (process_quick)

```
[START]
    │
    ▼
load_inputs()
    │ 加载剧本 + 角色 + 风格锚点
    ▼
parse_scenes()
    │ 解析场景列表
    ▼
for each scene:
    │
    ▼
    generate_scene_storyboard()
    │ 一次性生成完整分镜
    │ ├── 识别节拍点
    │ ├── 划分帧 + 设计镜头
    │ ├── 生成画面描述
    │ └── 预估时长
    │
    ▼
validate_storyboard()
    │ 验证分镜规范性
    ▼
save_storyboard()
    │
    ▼
[END] → storyboard.json + 分镜脚本.md
```

### Agent 模式 (process)

```
[START]
    │
    ▼
构建任务描述
    │
    ▼
调用 DeepAgent
    │
    ▼
Agent 自主决策
    │
    ├─→ load_inputs()
    │   └─→ 加载所有输入
    │
    ├─→ parse_scenes()
    │   └─→ 理解剧本结构
    │
    ├─→ generate_scene_storyboard() × N  [并发执行]
    │   └─→ asyncio.gather() 并行生成所有场景分镜
    │
    ├─→ validate_storyboard()
    │   └─→ 检查并自动修正问题
    │
    └─→ save_storyboard()
        └─→ 保存输出
    │
    ▼
[END]
```

### 单场景模式 (process_scene)

```
[START]
    │
    ▼
指定场景编号 (如 S01)
    │
    ▼
generate_scene_storyboard(scene_id="S01")
    │
    ▼
validate_storyboard()
    │
    ▼
[END] → 单场景分镜
```

### 节奏控制规则

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         节奏控制规则                                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  动漫分镜节奏参考:                                                           │
│  │                                                                          │
│  ├─→ 日常/对话场景                                                          │
│  │   • 平均帧时长: 2-4秒                                                    │
│  │   • 镜头切换: 平稳、不频繁                                                │
│  │   • 运动: 多静止镜头                                                     │
│  │                                                                          │
│  ├─→ 情感/戏剧场景                                                          │
│  │   • 平均帧时长: 3-6秒                                                    │
│  │   • 镜头切换: 根据情绪变化                                                │
│  │   • 运动: 缓慢推拉、强调表情                                              │
│  │                                                                          │
│  ├─→ 动作场景                                                               │
│  │   • 平均帧时长: 0.5-2秒                                                  │
│  │   • 镜头切换: 快速、频繁                                                  │
│  │   • 运动: 跟踪、摇摄                                                     │
│  │                                                                          │
│  ├─→ 悬疑/紧张场景                                                          │
│  │   • 平均帧时长: 变化大 (0.5-5秒)                                         │
│  │   • 镜头切换: 不规则节奏                                                  │
│  │   • 运动: 手持、荷兰角                                                   │
│  │                                                                          │
│  └─→ 建立/过渡场景                                                          │
│      • 平均帧时长: 3-5秒                                                    │
│      • 镜头切换: 缓慢                                                       │
│      • 运动: 慢速摇摄/推拉                                                   │
│                                                                             │
│  时长计算公式:                                                               │
│  │                                                                          │
│  ├─→ 对白时长 = 字数 × 0.12~0.15秒 (取决于语速)                             │
│  ├─→ 动作时长 = 动作复杂度 × 基准时长                                        │
│  │   • 简单动作: 1-2秒                                                      │
│  │   • 中等动作: 2-4秒                                                      │
│  │   • 复杂动作: 4-8秒                                                      │
│  └─→ 静止画面 = 1-3秒 (用于强调或过渡)                                      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 文件结构

```
agents/storyboard_agent/
├── __init__.py           # 模块导出
├── __main__.py           # CLI 入口
├── agent.py              # StoryboardAgent 主类
├── generator.py          # StoryboardGenerator 核心生成逻辑
├── validator.py          # StoryboardValidator 分镜验证
├── models.py             # 数据模型定义
├── prompts.py            # LLM 提示词
└── tools.py              # Agent 工具函数
```

---

## 输入输出文件

### 输入文件

| 文件/目录 | 说明 | 必需 |
|----------|------|------|
| `phase2_screenplay/episodes/*.json` | 分集剧本文件（优先使用） | ✅ |
| `phase2_screenplay/screenplay.json` | 完整剧本文件（备选） | ✅ |
| `phase1_analysis/characters.json` | 角色信息（来自 CharacterAgent） | 推荐 |
| `phase3_visual/style_anchor.json` | 风格锚点（来自 StyleAnchorAgent） | 推荐 |

#### 处理策略

```
输入检测
    │
    ├─→ 优先读取 episodes/*.json（已分集）
    │   └─→ 并发处理所有集 → 每集内并发处理所有场景
    │
    └─→ 备选读取 screenplay.json（完整文件）
        └─→ 解析 episodes 数组 → 分集后同上处理
```

### 输出文件

输出到 `phase3_visual/storyboard/` 目录：

| 文件/目录 | 说明 | 格式 |
|----------|------|------|
| `episodes/episode_XX.json` | 分集分镜脚本（并发生成） | JSON |
| `storyboard.json` | 完整分镜脚本（合并所有集） | JSON |
| `分镜脚本.md` | 分镜脚本文档 | Markdown |
| `分镜脚本.pdf` | 分镜脚本PDF（可选） | PDF |

#### 输出目录结构

```
phase3_visual/storyboard/
├── episodes/                    # 分集分镜（并发生成）
│   ├── episode_01.json
│   ├── episode_02.json
│   └── ...
├── storyboard.json              # 完整分镜（合并）
└── 分镜脚本.md                   # Markdown 文档
```

---

## 输出格式示例

### Markdown 输出格式

```markdown
# 分镜脚本

## 第1集

### S01 - INT. 咖啡馆 - 日

**场景概述**: 主角与老友重逢的温馨场景

| 帧号 | 景别 | 运动 | 角度 | 时长 | 画面描述 | 对白/音效 |
|------|------|------|------|------|----------|-----------|
| 001 | ELS | PAN (左→右) | 平视 | 3s | 咖啡馆外景，阳光透过玻璃窗 | BGM: 轻快钢琴 |
| 002 | MS | STATIC | 平视 | 2s | 主角坐在窗边，望向门口 | - |
| 003 | MCU | DOLLY IN | 平视 | 2.5s | 主角脸部表情，期待中带着紧张 | 主角(OS): 他应该快到了... |
| 004 | LS | STATIC | 平视 | 1.5s | 咖啡馆大门推开，老友入画 | SE: 门铃声 |
| 005 | CU | STATIC | 平视 | 2s | 主角惊喜的表情 | - |
| 006 | MS | STATIC | 越肩 | 2s | 老友微笑着走向主角 | 老友: 好久不见！ |

**场景时长**: 13秒
**关键情绪**: 期待 → 惊喜 → 喜悦
**转场**: CUT TO

---

### S02 - ...
```

### JSON 输出格式

```json
{
  "project_name": "小说改编动漫",
  "episode_number": 1,
  "scenes": [
    {
      "scene_id": "S01",
      "scene_number": 1,
      "scene_heading": "INT. 咖啡馆 - 日",
      "scene_description": "主角与老友重逢的温馨场景",
      "frames": [
        {
          "frame_id": "S01-001",
          "frame_number": 1,
          "shot_type": "ELS",
          "camera_movement": "PAN",
          "movement_direction": "左→右",
          "camera_angle": "EYE_LEVEL",
          "duration": 3.0,
          "visual_description": "咖啡馆外景，阳光透过玻璃窗洒入室内",
          "characters_in_frame": [],
          "background_description": "温暖的街角咖啡馆，木质装修，绿植装饰",
          "lighting": "自然光，温暖色调",
          "mood": "温馨",
          "dialogue": null,
          "sound_effects": [],
          "music_note": "BGM: 轻快钢琴",
          "composition_notes": "三分法构图，咖啡馆位于右三分之一"
        }
      ],
      "total_frames": 6,
      "total_duration": 13.0,
      "characters": ["主角", "老友"],
      "key_emotions": ["期待", "惊喜", "喜悦"],
      "transition_in": "FADE IN",
      "transition_out": "CUT TO"
    }
  ],
  "metadata": {
    "total_scenes": 1,
    "total_frames": 6,
    "total_duration": 13.0,
    "generated_at": "2024-12-26T10:00:00Z",
    "style_anchor": "现代都市风格，明亮温暖的色调"
  }
}
```

---

## 与其他 Agent 的关系

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  ScreenplayAgent│────▶│ StoryboardAgent │────▶│  场景绘制Agent  │
│  (剧本)         │     │  (分镜设计) ⭐   │     │  (规划中)       │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                               │     │
        ┌──────────────────────┘     └──────────────────────┐
        │                                                    │
        ▼                                                    ▼
┌─────────────────┐                                 ┌─────────────────┐
│  VoiceAgent     │                                 │  动态生成Agent  │
│  (配音描述词)    │                                 │  (规划中)       │
│  • 台词对应帧号  │                                 │  • 动画时间轴   │
└─────────────────┘                                 └─────────────────┘
        
上游依赖:
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  CharacterAgent │────▶│ StoryboardAgent │◀────│StyleAnchorAgent │
│  (角色信息)      │     │                 │     │  (风格锚点)      │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

### 数据流转说明

| 来源 Agent | 输出 | StoryboardAgent 使用方式 |
|------------|------|--------------------------|
| ScreenplayAgent | 剧本场景、对白 | 作为分镜拆解的输入 |
| CharacterAgent | 角色信息 | 用于角色一致性和定位 |
| StyleAnchorAgent | 风格锚点 | 指导镜头语言和视觉风格 |

| StoryboardAgent 输出 | 下游 Agent | 使用方式 |
|---------------------|------------|----------|
| 分镜帧号 + 对白 | VoiceAgent | 台词与画面同步 |
| 分镜脚本 | 场景绘制Agent | 场景参考 |
| 时间轴信息 | 动态生成Agent | 动画时间控制 |

---

## 关键设计要点

### 1. 叙事节奏控制
- 根据场景情绪调整切镜频率
- 重要情节给予足够的画面时长
- 动作场景加快节奏，情感场景放慢节奏

### 2. 视觉连贯性
- 遵循 180度规则（轴线原则）
- 景别变化不宜过于跳跃（遵循30%规则）
- 镜头运动要有目的性

### 3. 与风格锚点一致
- 镜头语言风格与整体视觉风格保持一致
- 参考风格锚点中的"镜头语言偏好"
- 保持全剧统一的视觉节奏

### 4. 分镜帧与对白同步
- 每句对白对应明确的帧号
- 为 VoiceAgent 提供准确的时间参考
- 考虑口型动画的同步需求

### 5. 可执行性
- 分镜描述要具体、可视化
- 考虑动画制作的实际可行性
- 避免过于复杂的镜头运动

### 6. 情绪传达
- 景别选择服务于情绪表达
- 镜头运动强化情感效果
- 构图设计突出叙事焦点

---

## 扩展功能（规划中）

### 分镜图生成（未来扩展）
- 为分镜帧生成草图或参考图
- 支持多种图像生成API（Replicate、Midjourney、DALL-E等）
- 图像后处理：添加帧号水印、统一尺寸、边框标注
- 保持角色视觉一致性

### 分镜模板系统
- 预设常用场景类型的分镜模板
- 对话场景模板、动作场景模板、情感场景模板
- 支持用户自定义模板

### 智能节奏优化
- 基于全集时长自动调整帧时长
- 检测并提示节奏异常点
- 提供节奏优化建议

### 多风格适配
- 不同动漫风格的镜头语言预设
- 少年向、少女向、写实向等风格区分
- 与 StyleAnchorAgent 深度集成

### 分镜评审系统
- 自动检查分镜规范性
- 提示潜在的视觉问题
- 生成分镜质量报告

---

## 命令行接口

```bash
# 生成完整分镜脚本（自动检索项目文件）
python -m agents.storyboard_agent process --project ./my_novel_project/

# 快速模式（直接执行，无Agent决策）
python -m agents.storyboard_agent quick --project ./my_novel_project/

# 处理单个场景
python -m agents.storyboard_agent process-scene --project ./my_novel_project/ --scene S01

# 导出PDF
python -m agents.storyboard_agent export --project ./my_novel_project/ --format pdf

# 验证分镜脚本
python -m agents.storyboard_agent validate --project ./my_novel_project/
```

### 自动文件检索

指定 `--project` 项目目录后，Agent 会自动检索以下输入文件：

| 检索路径 | 文件 | 说明 |
|---------|------|------|
| `phase2_screenplay/` | `screenplay.json` | 剧本文件（必需） |
| `phase1_analysis/` | `characters.json` | 角色信息 |
| `phase3_visual/` | `style_anchor.json` | 风格锚点 |

输出自动保存到 `phase3_visual/storyboard/` 目录。

---

## 附录：景别参考图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              景别参考示意                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ELS (大远景)         LS (远景)           MLS (中远景)                      │
│   ┌─────────┐         ┌─────────┐         ┌─────────┐                       │
│   │ ·城市· │         │   ○     │         │   ○     │                       │
│   │ ·建筑· │         │  /|\    │         │  /|\    │                       │
│   │ ·街道· │         │  / \    │         │  / \    │                       │
│   │  .  .  │         │环境背景 │         │  ─┬─   │                       │
│   └─────────┘         └─────────┘         └─────────┘                       │
│    场景全貌             全身+环境           膝盖以上                          │
│                                                                             │
│   MS (中景)           MCU (中近景)         CU (特写)         ECU (大特写)    │
│   ┌─────────┐         ┌─────────┐         ┌─────────┐       ┌─────────┐    │
│   │         │         │         │         │         │       │  ____   │    │
│   │    ○    │         │    ○    │         │   ○○○   │       │ (    )  │    │
│   │   /|\   │         │   /|    │         │   (__   │       │  眼睛   │    │
│   │  ─┬─   │         │   ─┬    │         │         │       │         │    │
│   └─────────┘         └─────────┘         └─────────┘       └─────────┘    │
│    腰部以上             胸部以上            头部/面部          面部局部        │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

*本文档版本: v1.0.0*
*最后更新: 2024-12-26*
*状态: 架构设计阶段*

