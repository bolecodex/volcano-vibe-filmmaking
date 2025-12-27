"""
全局状态定义
使用 TypedDict 定义工作流状态，支持 LangGraph 状态管理
"""
from typing import TypedDict, List, Dict, Optional, Annotated, Any
from enum import Enum
import operator
from dataclasses import dataclass, field
from datetime import datetime


class WorkflowPhase(Enum):
    """工作流阶段"""
    INPUT = "input"
    ANALYSIS = "analysis"
    SCREENPLAY = "screenplay"
    VISUAL = "visual"
    REVIEW = "review"
    COMPLETE = "complete"


class ReviewStatus(Enum):
    """审核状态"""
    PENDING = "pending"
    APPROVED = "approved"
    REVISION_REQUESTED = "revision_requested"
    REJECTED = "rejected"


# ============ 子状态定义 ============

class ChapterInfo(TypedDict):
    """章节信息"""
    index: int
    title: str
    content: str
    char_count: int
    start_position: int
    end_position: int
    filepath: Optional[str]


class CharacterInfo(TypedDict):
    """角色信息（与 core.domain.Character 保持一致）"""
    id: str
    name: str
    aliases: List[str]                   # 别名列表
    type: str                            # 角色类型: protagonist/deuteragonist/antagonist/supporting/minor
    gender: Optional[str]                # 性别
    species: Optional[str]               # 种族
    affiliation: Optional[str]           # 所属势力
    title: Optional[str]                 # 头衔/职位
    appearance: Optional[str]            # 外貌描述
    personality: List[str]               # 性格特点（列表）
    abilities: List[str]                 # 技能/能力
    background: Optional[str]            # 背景故事
    is_refined: bool                     # 是否已精炼
    first_appearance: Optional[int]      # 首次出场章节
    last_appearance: Optional[int]       # 最后出场章节
    appearance_count: int                # 出场章节数
    appearance_chapters: List[int]       # 出场章节列表
    dialogue_count: int                  # 对白数量
    key_dialogues: List[Dict]            # 关键台词
    character_arc: Optional[str]         # 角色发展弧线
    design_prompt: Optional[str]         # 角色设计提示词
    design_notes: Optional[str]          # 设计备注


class PlotPoint(TypedDict):
    """情节点"""
    id: str
    chapter_index: int
    type: str                            # setup/rising/climax/falling/resolution
    description: str
    characters_involved: List[str]
    importance: int                      # 1-10


class Storyline(TypedDict):
    """故事线"""
    id: str
    name: str
    description: str
    plot_points: List[str]               # PlotPoint IDs
    characters: List[str]                # 相关角色
    start_chapter: int
    end_chapter: Optional[int]
    status: str                          # ongoing/resolved


class WorldElement(TypedDict):
    """世界观元素"""
    category: str                        # location/organization/item/concept/rule
    name: str
    description: str
    first_mention: int                   # 首次提及章节
    related_characters: List[str]


class SceneInfo(TypedDict):
    """场景信息"""
    scene_number: int
    episode: int
    location: str                        # INT/EXT. 地点
    time: str                            # 时间
    description: str                     # 场景描述
    characters: List[str]                # 出场角色
    actions: List[str]                   # 动作描述
    dialogues: List[Dict]                # 对白
    mood: str                            # 氛围
    camera_notes: str                    # 镜头备注
    source_chapter: int                  # 来源章节


class DialogueInfo(TypedDict):
    """对白信息"""
    id: str
    scene_id: str
    speaker: str
    content: str
    emotion: str
    action: Optional[str]                # 伴随动作
    original_text: Optional[str]         # 原文


class EpisodeInfo(TypedDict):
    """集数信息"""
    episode_number: int
    title: str
    synopsis: str
    scenes: List[str]                    # Scene IDs
    duration_estimate: int               # 预计时长（分钟）
    source_chapters: List[int]


class StoryboardFrame(TypedDict):
    """分镜帧"""
    frame_number: int
    scene_id: str
    shot_type: str                       # wide/medium/close-up/extreme-close-up
    camera_angle: str                    # eye-level/low/high/bird's-eye/worm's-eye
    camera_movement: Optional[str]       # pan/tilt/zoom/tracking/crane
    description: str
    dialogue: Optional[str]
    duration: float                      # 秒
    notes: str
    image_path: Optional[str]


class CharacterDesign(TypedDict):
    """角色设计"""
    character_id: str
    character_name: str
    design_version: int
    style: str                           # 画风
    prompt: str                          # 生成提示词
    image_paths: List[str]               # 设计图路径
    turnaround: Optional[str]            # 转面图路径
    expression_sheet: Optional[str]      # 表情图路径
    notes: str


class SceneRender(TypedDict):
    """场景渲染"""
    scene_id: str
    location: str
    time_of_day: str
    mood: str
    style: str
    prompt: str
    image_path: str
    concept_art_paths: List[str]


# ============ 报告类型 ============

class AnalysisReport(TypedDict):
    """分析报告"""
    total_chapters: int
    total_characters: int
    main_characters: int
    supporting_characters: int
    total_plot_points: int
    storylines_count: int
    world_elements_count: int
    estimated_episodes: int
    analysis_timestamp: str
    notes: List[str]


class ScreenplayReport(TypedDict):
    """剧本报告"""
    total_episodes: int
    total_scenes: int
    total_dialogues: int
    average_scene_duration: float
    character_screen_time: Dict[str, int]
    adaptation_notes: List[str]
    screenplay_timestamp: str


class VisualReport(TypedDict):
    """视觉报告"""
    total_storyboard_frames: int
    character_designs_count: int
    scene_renders_count: int
    style_guide: str
    visual_timestamp: str


# ============ 主状态定义 ============

class NovelToAnimeState(TypedDict):
    """
    主工作流状态
    
    所有Agent共享此状态，通过状态传递数据
    使用 Annotated 类型支持 LangGraph 的累加操作
    """
    # ========== 项目信息 ==========
    project_id: str                      # 项目ID
    project_name: str                    # 项目名称
    
    # ========== 输入相关 ==========
    input_source: str                    # 原始输入源
    input_type: str                      # 输入类型
    novel_content: str                   # 加载后的小说内容
    input_metadata: Dict                 # 输入元数据
    
    # ========== 阶段一: 分析结果 ==========
    chapters: List[ChapterInfo]          # 章节列表
    characters: List[CharacterInfo]      # 角色列表
    plot_structure: Dict                 # 情节结构
    plot_points: List[PlotPoint]         # 情节点列表
    storylines: List[Storyline]          # 故事线列表
    worldbuilding: Dict                  # 世界观设定
    world_elements: List[WorldElement]   # 世界观元素
    analysis_report: AnalysisReport      # 分析报告
    
    # ========== 阶段二: 剧本结果 ==========
    episodes: List[EpisodeInfo]          # 集数列表
    scenes: List[SceneInfo]              # 场景列表
    dialogues: List[DialogueInfo]        # 对白列表
    screenplay_report: ScreenplayReport  # 剧本报告
    
    # ========== 阶段三: 视觉结果 ==========
    storyboards: List[StoryboardFrame]   # 分镜列表
    character_designs: List[CharacterDesign]  # 角色设计列表
    scene_renders: List[SceneRender]     # 场景渲染列表
    visual_report: VisualReport          # 视觉报告
    
    # ========== 流程控制 ==========
    current_phase: str                   # 当前阶段
    review_status: str                   # 审核状态
    revision_count: int                  # 修改次数
    
    # ========== 人机交互 ==========
    user_feedback: str                   # 用户反馈
    pending_review: bool                 # 是否等待审核
    review_history: List[Dict]           # 审核历史
    
    # ========== 消息历史 (累加) ==========
    messages: Annotated[List[Dict], operator.add]
    
    # ========== 错误处理 ==========
    errors: List[str]                    # 错误列表
    warnings: List[str]                  # 警告列表


# ============ 子图状态 ============

class AnalysisState(TypedDict):
    """分析子图状态"""
    novel_content: str
    chapters: List[ChapterInfo]
    characters: List[CharacterInfo]
    plot_points: List[PlotPoint]
    storylines: List[Storyline]
    world_elements: List[WorldElement]
    current_step: str
    errors: List[str]


class ScreenplayState(TypedDict):
    """剧本子图状态"""
    chapters: List[ChapterInfo]
    characters: List[CharacterInfo]
    plot_structure: Dict
    episodes: List[EpisodeInfo]
    scenes: List[SceneInfo]
    dialogues: List[DialogueInfo]
    current_episode: int
    errors: List[str]


class VisualState(TypedDict):
    """视觉子图状态"""
    scenes: List[SceneInfo]
    characters: List[CharacterInfo]
    storyboards: List[StoryboardFrame]
    character_designs: List[CharacterDesign]
    scene_renders: List[SceneRender]
    current_scene: int
    style_guide: str
    errors: List[str]


# ============ 状态工厂函数 ============

def create_initial_state(
    project_id: str = "",
    project_name: str = "",
    input_source: str = ""
) -> NovelToAnimeState:
    """创建初始状态"""
    return NovelToAnimeState(
        # 项目信息
        project_id=project_id,
        project_name=project_name,
        
        # 输入
        input_source=input_source,
        input_type="",
        novel_content="",
        input_metadata={},
        
        # 分析结果
        chapters=[],
        characters=[],
        plot_structure={},
        plot_points=[],
        storylines=[],
        worldbuilding={},
        world_elements=[],
        analysis_report={},
        
        # 剧本结果
        episodes=[],
        scenes=[],
        dialogues=[],
        screenplay_report={},
        
        # 视觉结果
        storyboards=[],
        character_designs=[],
        scene_renders=[],
        visual_report={},
        
        # 流程控制
        current_phase=WorkflowPhase.INPUT.value,
        review_status=ReviewStatus.PENDING.value,
        revision_count=0,
        
        # 人机交互
        user_feedback="",
        pending_review=False,
        review_history=[],
        
        # 消息
        messages=[],
        
        # 错误
        errors=[],
        warnings=[]
    )


def create_analysis_state(novel_content: str = "") -> AnalysisState:
    """创建分析子图初始状态"""
    return AnalysisState(
        novel_content=novel_content,
        chapters=[],
        characters=[],
        plot_points=[],
        storylines=[],
        world_elements=[],
        current_step="init",
        errors=[]
    )


def create_screenplay_state() -> ScreenplayState:
    """创建剧本子图初始状态"""
    return ScreenplayState(
        chapters=[],
        characters=[],
        plot_structure={},
        episodes=[],
        scenes=[],
        dialogues=[],
        current_episode=0,
        errors=[]
    )


def create_visual_state() -> VisualState:
    """创建视觉子图初始状态"""
    return VisualState(
        scenes=[],
        characters=[],
        storyboards=[],
        character_designs=[],
        scene_renders=[],
        current_scene=0,
        style_guide="",
        errors=[]
    )


# ============ 状态操作辅助函数 ============

def add_message(state: NovelToAnimeState, role: str, content: str) -> Dict:
    """添加消息到状态"""
    return {
        "messages": [{
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        }]
    }


def add_error(state: NovelToAnimeState, error: str) -> Dict:
    """添加错误到状态"""
    return {
        "errors": state.get("errors", []) + [error]
    }


def add_warning(state: NovelToAnimeState, warning: str) -> Dict:
    """添加警告到状态"""
    return {
        "warnings": state.get("warnings", []) + [warning]
    }


def update_phase(state: NovelToAnimeState, phase: WorkflowPhase) -> Dict:
    """更新当前阶段"""
    return {
        "current_phase": phase.value
    }


def request_review(state: NovelToAnimeState) -> Dict:
    """请求人工审核"""
    return {
        "pending_review": True,
        "review_status": ReviewStatus.PENDING.value
    }


def complete_review(
    state: NovelToAnimeState, 
    status: ReviewStatus, 
    feedback: str
) -> Dict:
    """完成审核"""
    review_record = {
        "phase": state.get("current_phase"),
        "status": status.value,
        "feedback": feedback,
        "timestamp": datetime.now().isoformat()
    }
    
    return {
        "pending_review": False,
        "review_status": status.value,
        "user_feedback": feedback,
        "review_history": state.get("review_history", []) + [review_record],
        "revision_count": state.get("revision_count", 0) + (
            1 if status == ReviewStatus.REVISION_REQUESTED else 0
        )
    }

