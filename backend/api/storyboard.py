"""
分镜管理 API

提供分镜脚本的查询、编辑、管理接口

功能：
- 获取分镜数据（集/场景/帧）
- 编辑分镜帧（更新/删除/添加/复制）
- 重排序帧
- 拆分/合并帧
- 更新场景元数据
- 运行分镜生成 Agent
"""
import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, HTTPException, Query, Path as PathParam
from pydantic import BaseModel, Field

from ..services.project_service import get_project_service
from ..services.task_manager import get_task_manager, TaskType, create_progress_callback

# 添加父目录到路径以导入 agents
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core.state import OutputManager, ArtifactType
from core.domain import StoryboardFrame, SceneStoryboard, EpisodeStoryboard

router = APIRouter()


# ============================================================================
# Pydantic 模型定义
# ============================================================================

class FrameInfo(BaseModel):
    """帧信息"""
    frame_id: str
    frame_number: int
    scene_number: int
    episode_number: int
    shot_type: str
    camera_movement: str
    camera_angle: str
    visual_description: str
    duration: float
    frame_type: str
    dialogue: Optional[str] = None
    dialogue_character: Optional[str] = None
    has_dialogue: bool = False


class FrameDetailInfo(BaseModel):
    """帧详细信息"""
    frame_id: str
    frame_number: int
    scene_number: int
    episode_number: int
    shot_type: str
    camera_movement: str
    movement_direction: str
    camera_angle: str
    composition_notes: str
    visual_description: str
    characters_in_frame: List[str]
    character_positions: Dict[str, str]
    action_description: str
    background_description: str
    lighting: str
    mood: str
    dialogue: Optional[str]
    dialogue_character: Optional[str]
    sound_effects: List[str]
    music_note: Optional[str]
    duration: float
    timing_note: str
    frame_type: str
    notes: Optional[str]


class SceneInfo(BaseModel):
    """场景概览信息"""
    scene_id: str
    scene_number: int
    episode_number: int
    scene_heading: str
    total_frames: int
    total_duration: float
    characters: List[str]


class SceneDetailInfo(BaseModel):
    """场景详细信息"""
    scene_id: str
    scene_number: int
    episode_number: int
    scene_heading: str
    scene_description: str
    frames: List[FrameDetailInfo]
    total_frames: int
    total_duration: float
    characters: List[str]
    key_emotions: List[str]
    transition_in: str
    transition_out: str


class EpisodeInfo(BaseModel):
    """集概览信息"""
    episode_number: int
    title: str
    scene_count: int
    total_frames: int
    total_duration: float


class EpisodeDetailInfo(BaseModel):
    """集详细信息"""
    episode_number: int
    title: str
    scenes: List[SceneInfo]
    total_frames: int
    total_duration: float


class StoryboardSummary(BaseModel):
    """分镜汇总信息"""
    total_episodes: int
    total_scenes: int
    total_frames: int
    total_duration: float
    total_duration_minutes: float


# 请求模型
class FrameCreate(BaseModel):
    """创建帧请求"""
    shot_type: str = Field(..., description="景别")
    visual_description: str = Field(..., description="画面描述")
    camera_movement: str = Field(default="静止", description="镜头运动")
    camera_angle: str = Field(default="平视", description="机位角度")
    duration: float = Field(default=2.0, description="时长(秒)")
    dialogue: Optional[str] = Field(default=None, description="对白")
    dialogue_character: Optional[str] = Field(default=None, description="说话角色")
    action_description: Optional[str] = Field(default="", description="动作描述")
    characters_in_frame: Optional[List[str]] = Field(default=[], description="出镜角色")
    sound_effects: Optional[List[str]] = Field(default=[], description="音效")
    music_note: Optional[str] = Field(default=None, description="配乐提示")
    lighting: Optional[str] = Field(default="", description="光影效果")
    mood: Optional[str] = Field(default="", description="情绪氛围")
    frame_type: Optional[str] = Field(default="对话", description="帧类型")
    notes: Optional[str] = Field(default=None, description="备注")


class FrameUpdate(BaseModel):
    """更新帧请求"""
    shot_type: Optional[str] = None
    camera_movement: Optional[str] = None
    movement_direction: Optional[str] = None
    camera_angle: Optional[str] = None
    composition_notes: Optional[str] = None
    visual_description: Optional[str] = None
    characters_in_frame: Optional[List[str]] = None
    character_positions: Optional[Dict[str, str]] = None
    action_description: Optional[str] = None
    background_description: Optional[str] = None
    lighting: Optional[str] = None
    mood: Optional[str] = None
    dialogue: Optional[str] = None
    dialogue_character: Optional[str] = None
    sound_effects: Optional[List[str]] = None
    music_note: Optional[str] = None
    duration: Optional[float] = None
    timing_note: Optional[str] = None
    frame_type: Optional[str] = None
    notes: Optional[str] = None


class SceneMetadataUpdate(BaseModel):
    """更新场景元数据请求"""
    scene_heading: Optional[str] = None
    scene_description: Optional[str] = None
    characters: Optional[List[str]] = None
    key_emotions: Optional[List[str]] = None
    transition_in: Optional[str] = None
    transition_out: Optional[str] = None


class FrameReorderRequest(BaseModel):
    """帧重排序请求"""
    frame_order: List[int] = Field(..., description="新的帧顺序列表")


class FrameMergeRequest(BaseModel):
    """帧合并请求"""
    frame_numbers: List[int] = Field(..., description="要合并的帧编号列表")


class FrameSplitRequest(BaseModel):
    """帧拆分请求"""
    split_at_duration: Optional[float] = Field(default=None, description="拆分位置(秒)")


class BatchFrameUpdate(BaseModel):
    """批量帧更新项"""
    frame_number: int
    updates: FrameUpdate


class BatchFrameUpdateRequest(BaseModel):
    """批量帧更新请求"""
    updates: List[BatchFrameUpdate]


# 响应模型
class StoryboardResponse(BaseModel):
    """分镜响应基类"""
    success: bool
    message: Optional[str] = None


class StoryboardSummaryResponse(StoryboardResponse):
    """分镜汇总响应"""
    data: Optional[StoryboardSummary] = None


class EpisodesListResponse(StoryboardResponse):
    """集列表响应"""
    episodes: List[EpisodeInfo] = []


class EpisodeDetailResponse(StoryboardResponse):
    """集详情响应"""
    episode: Optional[EpisodeDetailInfo] = None


class ScenesListResponse(StoryboardResponse):
    """场景列表响应"""
    scenes: List[SceneInfo] = []


class SceneDetailResponse(StoryboardResponse):
    """场景详情响应"""
    scene: Optional[SceneDetailInfo] = None


class FramesListResponse(StoryboardResponse):
    """帧列表响应"""
    scene_id: str
    scene_heading: str
    total_frames: int
    total_duration: float
    frames: List[FrameInfo] = []


class FrameDetailResponse(StoryboardResponse):
    """帧详情响应"""
    frame: Optional[FrameDetailInfo] = None


class FrameOperationResponse(StoryboardResponse):
    """帧操作响应"""
    frame: Optional[FrameDetailInfo] = None
    total_frames: Optional[int] = None


class FrameSplitResponse(StoryboardResponse):
    """帧拆分响应"""
    first_frame: Optional[FrameDetailInfo] = None
    second_frame: Optional[FrameDetailInfo] = None
    total_frames: Optional[int] = None


class FrameMergeResponse(StoryboardResponse):
    """帧合并响应"""
    merged_frame: Optional[FrameDetailInfo] = None
    total_frames: Optional[int] = None


class TaskCreateResponse(BaseModel):
    """任务创建响应"""
    success: bool
    task_id: str
    message: str


# ============================================================================
# 辅助函数
# ============================================================================

def _get_project_path() -> Path:
    """获取当前项目路径"""
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    return Path(current_project["project_path"])


def _get_storyboard_file_path() -> Path:
    """获取分镜文件路径"""
    project_path = _get_project_path()
    return project_path / "phase3_visual" / "storyboards" / "storyboard.json"


def _load_storyboard_data() -> Dict[str, Any]:
    """加载分镜数据"""
    storyboard_file = _get_storyboard_file_path()
    
    if not storyboard_file.exists():
        raise HTTPException(
            status_code=404,
            detail="分镜数据不存在，请先运行分镜生成"
        )
    
    try:
        with open(storyboard_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"读取分镜数据失败: {str(e)}"
        )


def _save_storyboard_data(data: Dict[str, Any]):
    """保存分镜数据"""
    storyboard_file = _get_storyboard_file_path()
    
    try:
        data["updated_at"] = datetime.now().isoformat()
        
        with open(storyboard_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        # 同时更新分集文件
        episodes_dir = storyboard_file.parent / "episodes"
        if episodes_dir.exists():
            for ep_data in data.get("episodes", []):
                ep_number = ep_data.get("episode_number", 0)
                ep_file = episodes_dir / f"episode_{ep_number:02d}.json"
                with open(ep_file, 'w', encoding='utf-8') as f:
                    json.dump(ep_data, f, ensure_ascii=False, indent=2)
                    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"保存分镜数据失败: {str(e)}"
        )


def _find_episode(data: Dict, episode_number: int) -> Optional[Dict]:
    """查找指定集"""
    for ep in data.get("episodes", []):
        if ep.get("episode_number") == episode_number:
            return ep
    return None


def _find_scene(data: Dict, episode_number: int, scene_number: int) -> Optional[Dict]:
    """查找指定场景"""
    episode = _find_episode(data, episode_number)
    if episode:
        for scene in episode.get("scenes", []):
            if scene.get("scene_number") == scene_number:
                return scene
    return None


def _find_frame(data: Dict, episode_number: int, scene_number: int, frame_number: int) -> Optional[Dict]:
    """查找指定帧"""
    scene = _find_scene(data, episode_number, scene_number)
    if scene:
        for frame in scene.get("frames", []):
            if frame.get("frame_number") == frame_number:
                return frame
    return None


def _recalculate_totals(data: Dict):
    """重新计算所有统计数据"""
    total_frames = 0
    total_duration = 0.0
    total_scenes = 0
    
    for ep in data.get("episodes", []):
        ep_frames = 0
        ep_duration = 0.0
        
        for scene in ep.get("scenes", []):
            scene_frames = len(scene.get("frames", []))
            scene_duration = sum(f.get("duration", 2.0) for f in scene.get("frames", []))
            
            scene["total_frames"] = scene_frames
            scene["total_duration"] = scene_duration
            
            ep_frames += scene_frames
            ep_duration += scene_duration
            total_scenes += 1
        
        ep["total_frames"] = ep_frames
        ep["total_duration"] = ep_duration
        ep["scene_count"] = len(ep.get("scenes", []))
        
        total_frames += ep_frames
        total_duration += ep_duration
    
    data["total_episodes"] = len(data.get("episodes", []))
    data["total_frames"] = total_frames
    data["total_duration"] = total_duration


def _renumber_frames(scene: Dict):
    """重新编号场景中的帧"""
    scene_number = scene.get("scene_number", 0)
    for i, frame in enumerate(scene.get("frames", []), 1):
        frame["frame_number"] = i
        frame["frame_id"] = f"S{scene_number:02d}-{i:03d}"


def _frame_to_info(frame: Dict) -> FrameInfo:
    """转换帧为概览信息"""
    return FrameInfo(
        frame_id=frame.get("frame_id", ""),
        frame_number=frame.get("frame_number", 0),
        scene_number=frame.get("scene_number", 0),
        episode_number=frame.get("episode_number", 0),
        shot_type=frame.get("shot_type", "MS"),
        camera_movement=frame.get("camera_movement", "静止"),
        camera_angle=frame.get("camera_angle", "平视"),
        visual_description=frame.get("visual_description", "")[:100],
        duration=frame.get("duration", 2.0),
        frame_type=frame.get("frame_type", "对话"),
        dialogue=frame.get("dialogue"),
        dialogue_character=frame.get("dialogue_character"),
        has_dialogue=frame.get("dialogue") is not None,
    )


def _frame_to_detail(frame: Dict) -> FrameDetailInfo:
    """转换帧为详细信息"""
    return FrameDetailInfo(
        frame_id=frame.get("frame_id", ""),
        frame_number=frame.get("frame_number", 0),
        scene_number=frame.get("scene_number", 0),
        episode_number=frame.get("episode_number", 0),
        shot_type=frame.get("shot_type", "MS"),
        camera_movement=frame.get("camera_movement", "静止"),
        movement_direction=frame.get("movement_direction", ""),
        camera_angle=frame.get("camera_angle", "平视"),
        composition_notes=frame.get("composition_notes", ""),
        visual_description=frame.get("visual_description", ""),
        characters_in_frame=frame.get("characters_in_frame", []),
        character_positions=frame.get("character_positions", {}),
        action_description=frame.get("action_description", ""),
        background_description=frame.get("background_description", ""),
        lighting=frame.get("lighting", ""),
        mood=frame.get("mood", ""),
        dialogue=frame.get("dialogue"),
        dialogue_character=frame.get("dialogue_character"),
        sound_effects=frame.get("sound_effects", []),
        music_note=frame.get("music_note"),
        duration=frame.get("duration", 2.0),
        timing_note=frame.get("timing_note", ""),
        frame_type=frame.get("frame_type", "对话"),
        notes=frame.get("notes"),
    )


# ============================================================================
# API 端点
# ============================================================================

# ---------------------- 查询接口 ----------------------

@router.get("/summary")
async def get_storyboard_summary():
    """
    获取分镜汇总信息
    
    如果分镜数据不存在，返回 exists=False，而不是 404 错误
    """
    try:
        storyboard_file = _get_storyboard_file_path()
        
        # 检查文件是否存在，不存在时返回"未生成"状态
        if not storyboard_file.exists():
            return {
                "success": True,
                "exists": False,
                "message": "分镜尚未生成",
                "data": None
            }
        
        # 文件存在，加载数据
        try:
            with open(storyboard_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"读取分镜数据失败: {str(e)}"
            )
        
        total_scenes = sum(len(ep.get("scenes", [])) for ep in data.get("episodes", []))
        total_duration = data.get("total_duration", 0)
        
        return {
            "success": True,
            "exists": True,
            "message": "分镜已生成",
            "data": {
                "total_episodes": data.get("total_episodes", 0),
                "total_scenes": total_scenes,
                "total_frames": data.get("total_frames", 0),
                "total_duration": total_duration,
                "total_duration_minutes": total_duration / 60 if total_duration else 0,
            },
            "updated_at": data.get("updated_at"),
            "created_at": data.get("created_at")
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/episodes", response_model=EpisodesListResponse)
async def list_episodes():
    """
    获取所有集的列表
    """
    try:
        data = _load_storyboard_data()
        
        episodes = []
        for ep in data.get("episodes", []):
            episodes.append(EpisodeInfo(
                episode_number=ep.get("episode_number", 0),
                title=ep.get("title", ""),
                scene_count=len(ep.get("scenes", [])),
                total_frames=ep.get("total_frames", 0),
                total_duration=ep.get("total_duration", 0),
            ))
        
        return EpisodesListResponse(
            success=True,
            episodes=episodes,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/episodes/{episode_number}", response_model=EpisodeDetailResponse)
async def get_episode(
    episode_number: int = PathParam(..., description="集数", ge=1)
):
    """
    获取指定集的详细信息
    """
    try:
        data = _load_storyboard_data()
        episode = _find_episode(data, episode_number)
        
        if not episode:
            raise HTTPException(status_code=404, detail=f"未找到第 {episode_number} 集")
        
        scenes = []
        for scene in episode.get("scenes", []):
            scenes.append(SceneInfo(
                scene_id=scene.get("scene_id", ""),
                scene_number=scene.get("scene_number", 0),
                episode_number=episode_number,
                scene_heading=scene.get("scene_heading", ""),
                total_frames=len(scene.get("frames", [])),
                total_duration=scene.get("total_duration", 0),
                characters=scene.get("characters", []),
            ))
        
        return EpisodeDetailResponse(
            success=True,
            episode=EpisodeDetailInfo(
                episode_number=episode.get("episode_number", 0),
                title=episode.get("title", ""),
                scenes=scenes,
                total_frames=episode.get("total_frames", 0),
                total_duration=episode.get("total_duration", 0),
            )
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/episodes/{episode_number}/scenes", response_model=ScenesListResponse)
async def list_scenes(
    episode_number: int = PathParam(..., description="集数", ge=1)
):
    """
    获取指定集的场景列表
    """
    try:
        data = _load_storyboard_data()
        episode = _find_episode(data, episode_number)
        
        if not episode:
            raise HTTPException(status_code=404, detail=f"未找到第 {episode_number} 集")
        
        scenes = []
        for scene in episode.get("scenes", []):
            scenes.append(SceneInfo(
                scene_id=scene.get("scene_id", ""),
                scene_number=scene.get("scene_number", 0),
                episode_number=episode_number,
                scene_heading=scene.get("scene_heading", ""),
                total_frames=len(scene.get("frames", [])),
                total_duration=scene.get("total_duration", 0),
                characters=scene.get("characters", []),
            ))
        
        return ScenesListResponse(
            success=True,
            scenes=scenes,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/episodes/{episode_number}/scenes/{scene_number}", response_model=SceneDetailResponse)
async def get_scene(
    episode_number: int = PathParam(..., description="集数", ge=1),
    scene_number: int = PathParam(..., description="场景编号", ge=1)
):
    """
    获取指定场景的详细信息
    """
    try:
        data = _load_storyboard_data()
        scene = _find_scene(data, episode_number, scene_number)
        
        if not scene:
            raise HTTPException(
                status_code=404,
                detail=f"未找到场景: 第{episode_number}集 场景{scene_number}"
            )
        
        frames = [_frame_to_detail(f) for f in scene.get("frames", [])]
        
        return SceneDetailResponse(
            success=True,
            scene=SceneDetailInfo(
                scene_id=scene.get("scene_id", ""),
                scene_number=scene.get("scene_number", 0),
                episode_number=episode_number,
                scene_heading=scene.get("scene_heading", ""),
                scene_description=scene.get("scene_description", ""),
                frames=frames,
                total_frames=len(frames),
                total_duration=scene.get("total_duration", 0),
                characters=scene.get("characters", []),
                key_emotions=scene.get("key_emotions", []),
                transition_in=scene.get("transition_in", "CUT TO"),
                transition_out=scene.get("transition_out", "CUT TO"),
            )
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/episodes/{episode_number}/scenes/{scene_number}/frames", response_model=FramesListResponse)
async def list_frames(
    episode_number: int = PathParam(..., description="集数", ge=1),
    scene_number: int = PathParam(..., description="场景编号", ge=1)
):
    """
    获取场景中的帧列表（简化版本）
    """
    try:
        data = _load_storyboard_data()
        scene = _find_scene(data, episode_number, scene_number)
        
        if not scene:
            raise HTTPException(
                status_code=404,
                detail=f"未找到场景: 第{episode_number}集 场景{scene_number}"
            )
        
        frames = [_frame_to_info(f) for f in scene.get("frames", [])]
        
        return FramesListResponse(
            success=True,
            scene_id=scene.get("scene_id", ""),
            scene_heading=scene.get("scene_heading", ""),
            total_frames=len(frames),
            total_duration=scene.get("total_duration", 0),
            frames=frames,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/episodes/{episode_number}/scenes/{scene_number}/frames/{frame_number}", response_model=FrameDetailResponse)
async def get_frame(
    episode_number: int = PathParam(..., description="集数", ge=1),
    scene_number: int = PathParam(..., description="场景编号", ge=1),
    frame_number: int = PathParam(..., description="帧编号", ge=1)
):
    """
    获取指定帧的详细信息
    """
    try:
        data = _load_storyboard_data()
        frame = _find_frame(data, episode_number, scene_number, frame_number)
        
        if not frame:
            raise HTTPException(
                status_code=404,
                detail=f"未找到帧: 第{episode_number}集 场景{scene_number} 帧{frame_number}"
            )
        
        return FrameDetailResponse(
            success=True,
            frame=_frame_to_detail(frame),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------- 编辑接口 ----------------------

@router.put("/episodes/{episode_number}/scenes/{scene_number}/frames/{frame_number}", response_model=FrameOperationResponse)
async def update_frame(
    frame_update: FrameUpdate,
    episode_number: int = PathParam(..., description="集数", ge=1),
    scene_number: int = PathParam(..., description="场景编号", ge=1),
    frame_number: int = PathParam(..., description="帧编号", ge=1)
):
    """
    更新指定帧的数据
    """
    try:
        data = _load_storyboard_data()
        scene = _find_scene(data, episode_number, scene_number)
        
        if not scene:
            raise HTTPException(
                status_code=404,
                detail=f"未找到场景: 第{episode_number}集 场景{scene_number}"
            )
        
        # 查找帧
        frame = None
        for f in scene.get("frames", []):
            if f.get("frame_number") == frame_number:
                frame = f
                break
        
        if not frame:
            raise HTTPException(
                status_code=404,
                detail=f"未找到帧: 第{episode_number}集 场景{scene_number} 帧{frame_number}"
            )
        
        # 更新字段
        update_dict = frame_update.model_dump(exclude_unset=True)
        for key, value in update_dict.items():
            if value is not None:
                frame[key] = value
        
        # 重新计算统计
        _recalculate_totals(data)
        
        # 保存
        _save_storyboard_data(data)
        
        return FrameOperationResponse(
            success=True,
            message=f"已更新帧 {frame_number}",
            frame=_frame_to_detail(frame),
            total_frames=len(scene.get("frames", [])),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/episodes/{episode_number}/scenes/{scene_number}/frames/{frame_number}", response_model=FrameOperationResponse)
async def delete_frame(
    episode_number: int = PathParam(..., description="集数", ge=1),
    scene_number: int = PathParam(..., description="场景编号", ge=1),
    frame_number: int = PathParam(..., description="帧编号", ge=1)
):
    """
    删除指定帧
    """
    try:
        data = _load_storyboard_data()
        scene = _find_scene(data, episode_number, scene_number)
        
        if not scene:
            raise HTTPException(
                status_code=404,
                detail=f"未找到场景: 第{episode_number}集 场景{scene_number}"
            )
        
        # 查找并删除帧
        frames = scene.get("frames", [])
        deleted_frame = None
        for i, f in enumerate(frames):
            if f.get("frame_number") == frame_number:
                deleted_frame = frames.pop(i)
                break
        
        if not deleted_frame:
            raise HTTPException(
                status_code=404,
                detail=f"未找到帧: 第{episode_number}集 场景{scene_number} 帧{frame_number}"
            )
        
        # 重新编号
        _renumber_frames(scene)
        
        # 重新计算统计
        _recalculate_totals(data)
        
        # 保存
        _save_storyboard_data(data)
        
        return FrameOperationResponse(
            success=True,
            message=f"已删除帧 {frame_number}",
            frame=_frame_to_detail(deleted_frame),
            total_frames=len(frames),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/episodes/{episode_number}/scenes/{scene_number}/frames", response_model=FrameOperationResponse)
async def create_frame(
    frame_create: FrameCreate,
    episode_number: int = PathParam(..., description="集数", ge=1),
    scene_number: int = PathParam(..., description="场景编号", ge=1),
    position: Optional[int] = Query(default=None, description="插入位置(1-based)，不填则添加到末尾")
):
    """
    添加新帧到场景
    """
    try:
        data = _load_storyboard_data()
        scene = _find_scene(data, episode_number, scene_number)
        
        if not scene:
            raise HTTPException(
                status_code=404,
                detail=f"未找到场景: 第{episode_number}集 场景{scene_number}"
            )
        
        frames = scene.get("frames", [])
        
        # 确定插入位置
        if position is None:
            insert_index = len(frames)
        else:
            insert_index = max(0, min(position - 1, len(frames)))
        
        # 创建新帧
        new_frame = {
            "frame_id": "",
            "frame_number": 0,
            "scene_number": scene_number,
            "episode_number": episode_number,
            "shot_type": frame_create.shot_type,
            "camera_movement": frame_create.camera_movement,
            "movement_direction": "",
            "camera_angle": frame_create.camera_angle,
            "composition_notes": "",
            "visual_description": frame_create.visual_description,
            "characters_in_frame": frame_create.characters_in_frame or [],
            "character_positions": {},
            "action_description": frame_create.action_description or "",
            "background_description": "",
            "lighting": frame_create.lighting or "",
            "mood": frame_create.mood or "",
            "dialogue": frame_create.dialogue,
            "dialogue_character": frame_create.dialogue_character,
            "sound_effects": frame_create.sound_effects or [],
            "music_note": frame_create.music_note,
            "duration": frame_create.duration,
            "timing_note": "",
            "frame_type": frame_create.frame_type or "对话",
            "notes": frame_create.notes,
        }
        
        # 插入
        frames.insert(insert_index, new_frame)
        scene["frames"] = frames
        
        # 重新编号
        _renumber_frames(scene)
        
        # 重新计算统计
        _recalculate_totals(data)
        
        # 保存
        _save_storyboard_data(data)
        
        return FrameOperationResponse(
            success=True,
            message=f"已在位置 {insert_index + 1} 添加新帧",
            frame=_frame_to_detail(new_frame),
            total_frames=len(frames),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/episodes/{episode_number}/scenes/{scene_number}/frames/{frame_number}/copy", response_model=FrameOperationResponse)
async def copy_frame(
    episode_number: int = PathParam(..., description="集数", ge=1),
    scene_number: int = PathParam(..., description="场景编号", ge=1),
    frame_number: int = PathParam(..., description="要复制的帧编号", ge=1),
    target_position: Optional[int] = Query(default=None, description="复制到的位置(1-based)")
):
    """
    复制指定帧
    """
    try:
        data = _load_storyboard_data()
        scene = _find_scene(data, episode_number, scene_number)
        
        if not scene:
            raise HTTPException(
                status_code=404,
                detail=f"未找到场景: 第{episode_number}集 场景{scene_number}"
            )
        
        # 查找源帧
        frames = scene.get("frames", [])
        source_frame = None
        source_index = None
        for i, f in enumerate(frames):
            if f.get("frame_number") == frame_number:
                source_frame = f
                source_index = i
                break
        
        if not source_frame:
            raise HTTPException(
                status_code=404,
                detail=f"未找到帧: 第{episode_number}集 场景{scene_number} 帧{frame_number}"
            )
        
        # 创建副本
        import copy
        copied_frame = copy.deepcopy(source_frame)
        copied_frame["notes"] = f"(复制自帧{frame_number}) " + (copied_frame.get("notes") or "")
        
        # 确定插入位置
        if target_position is None:
            insert_index = source_index + 1
        else:
            insert_index = max(0, min(target_position - 1, len(frames)))
        
        # 插入
        frames.insert(insert_index, copied_frame)
        
        # 重新编号
        _renumber_frames(scene)
        
        # 重新计算统计
        _recalculate_totals(data)
        
        # 保存
        _save_storyboard_data(data)
        
        return FrameOperationResponse(
            success=True,
            message=f"已复制帧 {frame_number} 到位置 {insert_index + 1}",
            frame=_frame_to_detail(copied_frame),
            total_frames=len(frames),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/episodes/{episode_number}/scenes/{scene_number}/frames/reorder", response_model=StoryboardResponse)
async def reorder_frames(
    request: FrameReorderRequest,
    episode_number: int = PathParam(..., description="集数", ge=1),
    scene_number: int = PathParam(..., description="场景编号", ge=1)
):
    """
    重新排序场景中的帧
    """
    try:
        data = _load_storyboard_data()
        scene = _find_scene(data, episode_number, scene_number)
        
        if not scene:
            raise HTTPException(
                status_code=404,
                detail=f"未找到场景: 第{episode_number}集 场景{scene_number}"
            )
        
        frames = scene.get("frames", [])
        
        # 验证
        if len(request.frame_order) != len(frames):
            raise HTTPException(
                status_code=400,
                detail=f"帧顺序列表长度 ({len(request.frame_order)}) 与实际帧数 ({len(frames)}) 不匹配"
            )
        
        current_numbers = {f.get("frame_number") for f in frames}
        if set(request.frame_order) != current_numbers:
            raise HTTPException(
                status_code=400,
                detail="帧顺序列表包含无效的帧编号"
            )
        
        # 创建映射并重排
        frame_map = {f.get("frame_number"): f for f in frames}
        scene["frames"] = [frame_map[num] for num in request.frame_order]
        
        # 重新编号
        _renumber_frames(scene)
        
        # 保存
        _save_storyboard_data(data)
        
        return StoryboardResponse(
            success=True,
            message=f"已重新排序 {len(frames)} 个帧",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/episodes/{episode_number}/scenes/{scene_number}/frames/{frame_number}/split", response_model=FrameSplitResponse)
async def split_frame(
    request: FrameSplitRequest,
    episode_number: int = PathParam(..., description="集数", ge=1),
    scene_number: int = PathParam(..., description="场景编号", ge=1),
    frame_number: int = PathParam(..., description="要拆分的帧编号", ge=1)
):
    """
    将一帧拆分为两帧
    """
    try:
        data = _load_storyboard_data()
        scene = _find_scene(data, episode_number, scene_number)
        
        if not scene:
            raise HTTPException(
                status_code=404,
                detail=f"未找到场景: 第{episode_number}集 场景{scene_number}"
            )
        
        # 查找帧
        frames = scene.get("frames", [])
        source_frame = None
        source_index = None
        for i, f in enumerate(frames):
            if f.get("frame_number") == frame_number:
                source_frame = f
                source_index = i
                break
        
        if not source_frame:
            raise HTTPException(
                status_code=404,
                detail=f"未找到帧: 第{episode_number}集 场景{scene_number} 帧{frame_number}"
            )
        
        # 计算拆分时长
        original_duration = source_frame.get("duration", 2.0)
        split_at = request.split_at_duration if request.split_at_duration else original_duration / 2
        
        if split_at <= 0 or split_at >= original_duration:
            raise HTTPException(
                status_code=400,
                detail=f"拆分时长 {split_at} 无效，必须在 0 到 {original_duration} 之间"
            )
        
        # 创建第二帧
        import copy
        second_frame = copy.deepcopy(source_frame)
        second_frame["visual_description"] = source_frame.get("visual_description", "") + " (续)"
        second_frame["dialogue"] = None
        second_frame["dialogue_character"] = None
        second_frame["sound_effects"] = []
        second_frame["duration"] = original_duration - split_at
        second_frame["notes"] = "(从帧拆分)"
        
        # 更新原帧
        source_frame["duration"] = split_at
        
        # 插入
        frames.insert(source_index + 1, second_frame)
        
        # 重新编号
        _renumber_frames(scene)
        
        # 重新计算统计
        _recalculate_totals(data)
        
        # 保存
        _save_storyboard_data(data)
        
        return FrameSplitResponse(
            success=True,
            message=f"已将帧 {frame_number} 拆分为两帧",
            first_frame=_frame_to_detail(source_frame),
            second_frame=_frame_to_detail(second_frame),
            total_frames=len(frames),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/episodes/{episode_number}/scenes/{scene_number}/frames/merge", response_model=FrameMergeResponse)
async def merge_frames(
    request: FrameMergeRequest,
    episode_number: int = PathParam(..., description="集数", ge=1),
    scene_number: int = PathParam(..., description="场景编号", ge=1)
):
    """
    合并多个连续帧为一帧
    """
    try:
        data = _load_storyboard_data()
        scene = _find_scene(data, episode_number, scene_number)
        
        if not scene:
            raise HTTPException(
                status_code=404,
                detail=f"未找到场景: 第{episode_number}集 场景{scene_number}"
            )
        
        if len(request.frame_numbers) < 2:
            raise HTTPException(
                status_code=400,
                detail="至少需要选择2个帧进行合并"
            )
        
        # 排序并检查连续性
        frame_numbers = sorted(request.frame_numbers)
        for i in range(1, len(frame_numbers)):
            if frame_numbers[i] - frame_numbers[i-1] != 1:
                raise HTTPException(
                    status_code=400,
                    detail="只能合并连续的帧"
                )
        
        # 查找所有帧
        frames = scene.get("frames", [])
        frames_to_merge = []
        indices_to_remove = []
        
        for i, f in enumerate(frames):
            if f.get("frame_number") in frame_numbers:
                frames_to_merge.append(f)
                indices_to_remove.append(i)
        
        if len(frames_to_merge) != len(frame_numbers):
            raise HTTPException(
                status_code=400,
                detail="部分帧不存在"
            )
        
        # 合并数据
        first_frame = frames_to_merge[0]
        
        # 合并时长
        total_duration = sum(f.get("duration", 2.0) for f in frames_to_merge)
        
        # 合并描述
        visual_descriptions = [f.get("visual_description", "") for f in frames_to_merge if f.get("visual_description")]
        merged_visual = " → ".join(visual_descriptions)
        
        action_descriptions = [f.get("action_description", "") for f in frames_to_merge if f.get("action_description")]
        merged_action = " → ".join(action_descriptions)
        
        # 合并对白
        dialogues = []
        for f in frames_to_merge:
            if f.get("dialogue") and f.get("dialogue_character"):
                dialogues.append(f"【{f['dialogue_character']}】{f['dialogue']}")
        merged_dialogue = " ".join(dialogues) if dialogues else None
        
        # 合并音效
        merged_sfx = []
        for f in frames_to_merge:
            merged_sfx.extend(f.get("sound_effects", []))
        
        # 更新第一帧
        first_frame["duration"] = total_duration
        first_frame["visual_description"] = merged_visual
        first_frame["action_description"] = merged_action
        first_frame["dialogue"] = merged_dialogue
        first_frame["sound_effects"] = merged_sfx
        first_frame["notes"] = f"(由 {len(frame_numbers)} 帧合并)"
        
        # 删除其他帧
        for i in reversed(indices_to_remove[1:]):
            frames.pop(i)
        
        # 重新编号
        _renumber_frames(scene)
        
        # 重新计算统计
        _recalculate_totals(data)
        
        # 保存
        _save_storyboard_data(data)
        
        return FrameMergeResponse(
            success=True,
            message=f"已合并 {len(frame_numbers)} 帧为 1 帧",
            merged_frame=_frame_to_detail(first_frame),
            total_frames=len(frames),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/episodes/{episode_number}/scenes/{scene_number}/metadata", response_model=StoryboardResponse)
async def update_scene_metadata(
    update: SceneMetadataUpdate,
    episode_number: int = PathParam(..., description="集数", ge=1),
    scene_number: int = PathParam(..., description="场景编号", ge=1)
):
    """
    更新场景元数据
    """
    try:
        data = _load_storyboard_data()
        scene = _find_scene(data, episode_number, scene_number)
        
        if not scene:
            raise HTTPException(
                status_code=404,
                detail=f"未找到场景: 第{episode_number}集 场景{scene_number}"
            )
        
        # 更新字段
        update_dict = update.model_dump(exclude_unset=True)
        updated_fields = []
        for key, value in update_dict.items():
            if value is not None:
                scene[key] = value
                updated_fields.append(key)
        
        # 保存
        _save_storyboard_data(data)
        
        return StoryboardResponse(
            success=True,
            message=f"已更新场景 {scene_number} 的 {len(updated_fields)} 个字段: {', '.join(updated_fields)}",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/episodes/{episode_number}/scenes/{scene_number}/frames/batch-update", response_model=StoryboardResponse)
async def batch_update_frames(
    request: BatchFrameUpdateRequest,
    episode_number: int = PathParam(..., description="集数", ge=1),
    scene_number: int = PathParam(..., description="场景编号", ge=1)
):
    """
    批量更新多个帧
    """
    try:
        data = _load_storyboard_data()
        scene = _find_scene(data, episode_number, scene_number)
        
        if not scene:
            raise HTTPException(
                status_code=404,
                detail=f"未找到场景: 第{episode_number}集 场景{scene_number}"
            )
        
        frames = scene.get("frames", [])
        frame_map = {f.get("frame_number"): f for f in frames}
        
        success_count = 0
        errors = []
        
        for item in request.updates:
            frame = frame_map.get(item.frame_number)
            if not frame:
                errors.append(f"帧 {item.frame_number} 不存在")
                continue
            
            update_dict = item.updates.model_dump(exclude_unset=True)
            for key, value in update_dict.items():
                if value is not None:
                    frame[key] = value
            success_count += 1
        
        # 重新计算统计
        _recalculate_totals(data)
        
        # 保存
        _save_storyboard_data(data)
        
        message = f"成功更新 {success_count}/{len(request.updates)} 个帧"
        if errors:
            message += f"，错误: {'; '.join(errors)}"
        
        return StoryboardResponse(
            success=success_count > 0,
            message=message,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------- Agent 运行接口 ----------------------

async def _run_storyboard_task(task_id: str, project_path: str):
    """
    分镜生成任务执行函数（后台运行）
    
    添加详细的进度更新和调试日志，支持细粒度进度回调
    """
    import logging
    import traceback as tb_module
    import threading
    
    logger = logging.getLogger(__name__)
    manager = get_task_manager()
    
    # 用于线程安全的进度更新
    _main_loop = asyncio.get_event_loop()
    _progress_lock = threading.Lock()
    _last_progress = {"value": 0, "message": ""}
    
    def log_and_update(progress: int, message: str):
        """记录日志并更新进度（线程安全）"""
        with _progress_lock:
            # 避免重复更新相同进度
            if progress == _last_progress["value"] and message == _last_progress["message"]:
                return
            _last_progress["value"] = progress
            _last_progress["message"] = message
        
        log_msg = f"[Task {task_id}] {progress}% - {message}"
        logger.info(log_msg)
        print(log_msg)  # 同时输出到控制台
        
        # 在主事件循环中安全更新
        try:
            _main_loop.call_soon_threadsafe(
                lambda: manager.update_progress(task_id, progress, message)
            )
        except RuntimeError:
            # 如果事件循环已关闭，直接更新
            manager.update_progress(task_id, progress, message)
    
    def generator_progress_callback(progress: int, message: str):
        """generator 的进度回调（从工作线程调用）"""
        log_and_update(progress, message)
    
    try:
        manager.start_task(task_id)
        log_and_update(5, "任务已启动...")
        
        from agents.storyboard_agent import StoryboardAgent
        
        log_and_update(10, "初始化分镜 Agent...")
        
        agent = StoryboardAgent(
            work_dir=str(project_path),
            verbose=True
        )
        
        # 设置进度回调
        agent.generator.set_progress_callback(generator_progress_callback)
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            logger.info(f"[Task {task_id}] 任务被取消（初始化后）")
            return
        
        log_and_update(15, "检查项目状态...")
        
        # 检查项目是否已初始化
        if not agent.output_manager.is_initialized:
            error_msg = "项目未初始化，请先完成剧本创作 (Phase2)"
            logger.error(f"[Task {task_id}] {error_msg}")
            manager.fail_task(task_id, error_msg)
            return
        
        # ========== Step 1: 加载输入 ==========
        log_and_update(20, "正在加载输入文件...")
        
        try:
            load_result = await asyncio.to_thread(agent.generator.load_inputs)
            if "error" in load_result:
                manager.fail_task(task_id, load_result["error"])
                return
            
            episodes_count = load_result.get('episodes_count', 0)
            scenes_count = load_result.get('scenes_count', 0)
            has_characters = load_result.get('has_characters', False)
            has_style = load_result.get('has_style_anchor', False)
            
            extra_info = []
            if has_characters:
                extra_info.append("角色数据")
            if has_style:
                extra_info.append("风格锚点")
            extra_str = f", 附加: {', '.join(extra_info)}" if extra_info else ""
            
            log_and_update(30, f"已加载 {episodes_count} 集, {scenes_count} 场景{extra_str}")
        except Exception as e:
            error_msg = f"加载输入文件失败: {str(e)}"
            logger.error(f"[Task {task_id}] {error_msg}\n{tb_module.format_exc()}")
            manager.fail_task(task_id, error_msg)
            return
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            return
        
        # ========== Step 2: 生成分镜（细粒度进度由 generator 回调）==========
        log_and_update(35, f"开始生成分镜: {episodes_count} 集, {scenes_count} 场景...")
        
        try:
            # 在线程中运行分镜生成（包含内部异步）
            def run_generate():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    loop.run_until_complete(agent.generator.generate_all_storyboards())
                    return {"success": True}
                except Exception as e:
                    return {"success": False, "error": str(e), "traceback": tb_module.format_exc()}
                finally:
                    loop.close()
            
            gen_result = await asyncio.to_thread(run_generate)
            
            if not gen_result.get("success"):
                error_msg = gen_result.get("error", "分镜生成失败")
                logger.error(f"[Task {task_id}] {error_msg}\n{gen_result.get('traceback', '')}")
                manager.fail_task(task_id, error_msg)
                return
            
            state = agent.generator.state
            total_frames = state.total_frames
            episodes_count = len(state.episode_storyboards)
            log_and_update(70, f"生成完成: {episodes_count} 集, {total_frames} 帧")
        except Exception as e:
            error_msg = f"生成分镜失败: {str(e)}"
            logger.error(f"[Task {task_id}] {error_msg}\n{tb_module.format_exc()}")
            manager.fail_task(task_id, error_msg)
            return
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            return
        
        # ========== Step 3: 验证 ==========
        log_and_update(75, "正在验证分镜规范...")
        
        try:
            from agents.storyboard_agent.validator import validate_storyboard
            
            validation = await asyncio.to_thread(
                validate_storyboard, 
                state.episode_storyboards, 
                state.config
            )
            
            if validation["is_valid"]:
                log_and_update(85, "✅ 验证通过，所有分镜符合规范")
            else:
                error_count = len(validation.get('errors', []))
                warning_count = len(validation.get('warnings', []))
                log_and_update(85, f"⚠️ 验证完成: {error_count} 错误, {warning_count} 警告")
        except Exception as e:
            # 验证失败不阻止继续，只记录警告
            logger.warning(f"[Task {task_id}] 验证过程出错: {str(e)}")
            validation = {"is_valid": False, "errors": [str(e)], "warnings": []}
            log_and_update(85, "验证过程出错，继续保存...")
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            return
        
        # ========== Step 4: 保存 ==========
        log_and_update(90, "正在保存分镜脚本到文件...")
        
        try:
            save_result = await asyncio.to_thread(agent.generator.save_storyboard)
            
            if "error" in save_result:
                manager.fail_task(task_id, save_result["error"])
                return
            
            files_count = len(save_result.get('files', []))
            log_and_update(95, f"✅ 已保存 {files_count} 个文件")
        except Exception as e:
            error_msg = f"保存分镜失败: {str(e)}"
            logger.error(f"[Task {task_id}] {error_msg}\n{tb_module.format_exc()}")
            manager.fail_task(task_id, error_msg)
            return
        
        # ========== 完成 ==========
        output_files = save_result.get("files", [])
        log_and_update(100, f"🎬 分镜生成完成! {episodes_count} 集, {total_frames} 帧")
        logger.info(f"[Task {task_id}] 任务完成成功")
        
        manager.complete_task(task_id, {
            "output_file": output_files[0] if output_files else "",
            "episodes_count": episodes_count,
            "total_frames": total_frames,
            "files": output_files,
            "summary": state.get_summary(),
            "validation": validation
        })
        
    except asyncio.CancelledError:
        logger.info(f"[Task {task_id}] 任务被取消（CancelledError）")
        manager.cancel_task(task_id)
    except Exception as e:
        error_msg = str(e)
        logger.error(f"[Task {task_id}] 未预期的异常: {error_msg}\n{tb_module.format_exc()}")
        manager.fail_task(task_id, error_msg)


@router.post("/run", response_model=TaskCreateResponse)
async def run_storyboard_agent():
    """
    运行分镜生成 Agent（异步任务）
    """
    try:
        project_path = _get_project_path()
        task_manager = get_task_manager()
        
        # 创建任务
        task_id = task_manager.create_task(
            task_type=TaskType.STORYBOARD,
            project_path=str(project_path)
        )
        
        # 在后台启动任务
        task = asyncio.create_task(
            _run_storyboard_task(task_id, str(project_path))
        )
        task_manager.register_running_task(task_id, task)
        
        return TaskCreateResponse(
            success=True,
            task_id=task_id,
            message="分镜生成任务已启动"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/validate", response_model=StoryboardResponse)
async def validate_storyboard():
    """
    验证分镜数据
    """
    try:
        data = _load_storyboard_data()
        
        from agents.storyboard_agent.validator import StoryboardValidator
        from core.domain import EpisodeStoryboard
        
        # 重建领域对象
        episodes = [EpisodeStoryboard.from_dict(ep) for ep in data.get("episodes", [])]
        
        validator = StoryboardValidator()
        results = validator.validate_all(episodes)
        
        overall = results.get("overall")
        
        return StoryboardResponse(
            success=overall.is_valid if overall else True,
            message=validator.get_validation_summary(results),
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

