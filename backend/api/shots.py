# -*- coding: utf-8 -*-
"""
🎞️ 分镜管理 API

提供分镜的增删改查接口
遵循 API 开发规范：通过 db_tools 操作数据库
"""

import json
from typing import Optional, List, Any
from fastapi import APIRouter, HTTPException, Query, Path
from pydantic import BaseModel, Field

from backend.db_tools.base_tools import (
    set_project_context,
    get_db_session,
    get_current_db_id,
    Scene,
    Shot,
    now_datetime,
)
from backend.models.project_db import ProjectAsset, TaskQueue
from backend.db_tools.shot_tools import (
    create_shot as db_create_shot,
    get_shot as db_get_shot,
    update_shot as db_update_shot,
    delete_shot as db_delete_shot,
    query_shots as db_query_shots,
    reorder_shots as db_reorder_shots,
    insert_shot_after as db_insert_shot_after,
    batch_create_shots as db_batch_create_shots,
    set_shot_dialogue as db_set_shot_dialogue,
    set_shot_audio_hints as db_set_shot_audio_hints,
)

# 导入统一路径服务
from backend.services.path_service import path_service

router = APIRouter()


# ========== 请求/响应模型 ==========

class DialogueItem(BaseModel):
    speaker: Optional[str] = None
    text: str
    type: str = "dialogue"  # narration/inner/dialogue/off_screen


class CreateShotRequest(BaseModel):
    shot_type: str = Field("medium")
    camera_angle: str = Field("eye_level")
    camera_movement: str = Field("static")
    composition: str = Field("")
    action_description: str = Field("")
    dialogue: str = Field("")
    dialogue_speaker: str = Field("")
    dialogue_type: str = Field("dialogue")
    image_prompt: str = Field("")
    video_prompt: str = Field("")
    duration_seconds: float = Field(3.0)
    position: Optional[int] = None


class UpdateShotRequest(BaseModel):
    shot_type: Optional[str] = None
    camera_angle: Optional[str] = None
    camera_movement: Optional[str] = None
    composition: Optional[str] = None
    action_description: Optional[str] = None
    dialogue: Optional[str] = None
    dialogue_speaker: Optional[str] = None
    dialogue_type: Optional[str] = None
    image_prompt: Optional[str] = None
    video_prompt: Optional[str] = None
    duration_seconds: Optional[float] = None
    # 模型配置（保存到 extra_data）
    image_model: Optional[str] = None
    video_model: Optional[str] = None


class ReorderShotsRequest(BaseModel):
    shot_orders: dict  # {"shot_id": new_number, ...}


class BatchCreateShotsRequest(BaseModel):
    shots: List[CreateShotRequest]


class SetDialogueRequest(BaseModel):
    dialogue: str
    speaker: str = ""
    dialogue_type: str = "dialogue"


class SetAudioHintsRequest(BaseModel):
    sound_effects: str = ""
    bgm_hint: str = ""


class MatchedSceneAngle(BaseModel):
    """匹配的场景角度信息"""
    id: int
    angle_name: str
    shot_type: Optional[str] = None
    camera_position: Optional[str] = None
    image_url: Optional[str] = None
    has_reference_image: bool = False


class MediaHistoryItem(BaseModel):
    """媒体素材历史记录项"""
    asset_id: str = Field(..., description="素材 ID")
    asset_type: str = Field(..., description="素材类型: image/video")
    status: str = Field(..., description="状态: pending/generating/completed/failed")
    is_current: bool = Field(False, description="是否为当前版本")
    file_path: Optional[str] = Field(None, description="本地文件路径")
    file_url: Optional[str] = Field(None, description="远程文件 URL")
    prompt_used: Optional[str] = Field(None, description="使用的提示词")
    model_id: Optional[str] = Field(None, description="使用的模型")
    generation_mode: Optional[str] = Field(None, description="生成模式")
    duration_seconds: Optional[float] = Field(None, description="视频时长（秒）")
    created_at: Optional[str] = Field(None, description="创建时间")
    updated_at: Optional[str] = Field(None, description="更新时间")


class SceneBasicInfo(BaseModel):
    """场景基础信息（用于分镜详情返回）"""
    id: int
    scene_number: int
    name: str
    location: Optional[str] = None
    time_period: Optional[str] = None
    time_of_day: Optional[str] = None
    weather: Optional[str] = None
    atmosphere: Optional[str] = None
    description: Optional[str] = None
    prompt: Optional[str] = None
    image_url: Optional[str] = None


class TaskStatusInfo(BaseModel):
    """任务状态信息"""
    task_id: Optional[str] = Field(None, description="任务 ID")
    status: str = Field("none", description="状态: none/pending/queued/running/completed/failed/cancelled")
    is_processing: bool = Field(False, description="是否正在处理中（pending/queued/running）")
    created_at: Optional[str] = Field(None, description="任务创建时间")
    started_at: Optional[str] = Field(None, description="开始执行时间")
    error_message: Optional[str] = Field(None, description="错误信息（如果失败）")


class ShotResponse(BaseModel):
    id: int
    scene_id: int
    shot_number: int
    shot_type: Optional[str] = None
    camera_angle: Optional[str] = None
    camera_movement: Optional[str] = None
    composition: Optional[str] = None
    action_description: Optional[str] = None
    dialogue: Optional[str] = None
    dialogue_speaker: Optional[str] = None
    dialogue_type: Optional[str] = None
    dialogues: List[DialogueItem] = []
    characters: List[str] = []
    props: List[str] = []  # 新增：道具列表
    matched_scene_angle: Optional[MatchedSceneAngle] = None  # 新增：匹配的场景角度
    image_prompt: Optional[str] = None
    video_prompt: Optional[str] = None
    image_path: Optional[str] = None
    image_url: Optional[str] = None
    video_path: Optional[str] = None
    video_url: Optional[str] = None
    image_status: str = "none"  # none: 从未生成, pending: 队列等待中, generating: 生成中, completed: 已完成, failed: 失败
    video_status: str = "none"  # none: 从未生成, pending: 队列等待中, generating: 生成中, completed: 已完成, failed: 失败
    image_task: Optional[TaskStatusInfo] = None  # 图片任务状态
    video_task: Optional[TaskStatusInfo] = None  # 视频任务状态
    sound_effects: Optional[str] = None
    bgm_hint: Optional[str] = None
    duration_seconds: float = 3.0
    is_visible: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class StoryboardSceneResponse(BaseModel):
    id: int
    scene_id: int
    scene_number: int
    scene_name: Optional[str] = None
    shots: List[ShotResponse] = []


class ShotListResponse(BaseModel):
    success: bool
    message: str = ""
    total: int = 0
    shots: List[ShotResponse] = []


class StoryboardListResponse(BaseModel):
    success: bool
    message: str = ""
    data: Optional[dict] = None


class ShotDetailResponse(BaseModel):
    success: bool
    message: str = ""
    shot: Optional[ShotResponse] = None
    scene: Optional[SceneBasicInfo] = None  # 所属场景信息
    image_history: List[MediaHistoryItem] = []  # 历史图片素材列表
    video_history: List[MediaHistoryItem] = []  # 历史视频素材列表


class OperationResponse(BaseModel):
    success: bool
    message: str
    shot_id: Optional[int] = None


# ========== 分镜关联元素参考图 ==========

class ReferenceCharacterItem(BaseModel):
    """关联角色参考图信息"""
    id: int = Field(..., description="角色 ID")
    name: str = Field(..., description="角色名称")
    is_main_focus: bool = Field(False, description="是否为主焦点")
    has_image: bool = Field(False, description="是否有图片")
    image_path: Optional[str] = Field(None, description="本地图片路径（优先使用）")
    image_url: Optional[str] = Field(None, description="远程图片 URL（用于前端预览）")
    description: Optional[str] = Field(None, description="角色描述（无图时使用）")


class ReferenceSceneItem(BaseModel):
    """关联场景参考图信息"""
    id: int = Field(..., description="场景 ID")
    scene_name: str = Field(..., description="场景名称")
    matched_angle_id: Optional[int] = Field(None, description="匹配的场景角度 ID")
    matched_angle_name: Optional[str] = Field(None, description="匹配的场景角度名称")
    has_image: bool = Field(False, description="是否有图片")
    image_path: Optional[str] = Field(None, description="本地图片路径（优先使用）")
    image_url: Optional[str] = Field(None, description="远程图片 URL（用于前端预览）")


class ReferencePropItem(BaseModel):
    """关联道具参考图信息"""
    id: int = Field(..., description="道具 ID")
    name: str = Field(..., description="道具名称")
    is_main_focus: bool = Field(False, description="是否为主焦点")
    has_image: bool = Field(False, description="是否有图片")
    image_path: Optional[str] = Field(None, description="本地图片路径（优先使用）")
    image_url: Optional[str] = Field(None, description="远程图片 URL（用于前端预览）")
    description: Optional[str] = Field(None, description="道具描述（无图时使用）")


class ShotReferencesData(BaseModel):
    """分镜关联元素参考图数据"""
    characters: List[ReferenceCharacterItem] = Field(default_factory=list, description="关联角色列表")
    scenes: List[ReferenceSceneItem] = Field(default_factory=list, description="关联场景列表")
    props: List[ReferencePropItem] = Field(default_factory=list, description="关联道具列表")


class ShotReferencesResponse(BaseModel):
    """分镜关联元素参考图响应"""
    success: bool
    message: str = ""
    shot_id: int
    references: Optional[ShotReferencesData] = None


# ========== 工具函数 ==========

def shot_to_response(shot: Shot, session=None) -> ShotResponse:
    """将 ORM 模型转换为响应模型"""
    from backend.models.project_db import SceneCameraAngle
    
    # 解析 dialogues JSON
    dialogues = []
    if shot.dialogue:
        dialogues.append(DialogueItem(
            speaker=shot.dialogue_speaker,
            text=shot.dialogue,
            type=shot.dialogue_type or "dialogue",
        ))
    
    # 获取关联角色
    characters = []
    if shot.shot_characters:
        for sc in shot.shot_characters:
            if sc.character and sc.character.name:
                characters.append(sc.character.name)
    
    # 获取关联道具
    props = []
    if shot.shot_props:
        for sp in shot.shot_props:
            if sp.prop and sp.prop.name:
                props.append(sp.prop.name)
    
    # 从 ProjectAsset 表获取图片和视频信息
    image_path = None
    image_url = None
    video_path = None
    video_url = None
    image_status = "none"  # 默认为 none（从未生成过）
    video_status = "none"  # 默认为 none（从未生成过）
    matched_scene_angle = None
    
    if session:
        # 查询图片资产（取当前版本的第一个）
        image_asset = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == "shot",
            ProjectAsset.owner_id == shot.id,
            ProjectAsset.asset_type == "image",
            ProjectAsset.is_current == True,
        ).order_by(ProjectAsset.created_at.desc()).first()
        
        if image_asset:
            image_path = image_asset.file_path
            image_url = image_asset.file_url
            image_status = image_asset.status or "none"  # 如果 status 为空，默认为 none
            
            # 如果没有远程 URL 但有本地路径，生成静态文件 URL
            if not image_url and image_path:
                image_url = path_service.path_to_static_url(image_path)
        
        # 查询视频资产
        video_asset = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == "shot",
            ProjectAsset.owner_id == shot.id,
            ProjectAsset.asset_type == "video",
            ProjectAsset.is_current == True,
        ).order_by(ProjectAsset.created_at.desc()).first()
        
        if video_asset:
            video_path = video_asset.file_path
            video_url = video_asset.file_url
            video_status = video_asset.status or "none"  # 如果 status 为空，默认为 none
            
            # 如果没有远程 URL 但有本地路径，生成静态文件 URL
            if not video_url and video_path:
                video_url = path_service.path_to_static_url(video_path)
        
        # 获取匹配的场景角度
        extra_data = {}
        if shot.extra_data_json:
            try:
                extra_data = json.loads(shot.extra_data_json)
            except:
                pass
        
        matched_angle_id = extra_data.get("matched_scene_angle_id")
        if matched_angle_id:
            angle = session.query(SceneCameraAngle).filter(
                SceneCameraAngle.id == matched_angle_id
            ).first()
            
            if angle:
                matched_scene_angle = MatchedSceneAngle(
                    id=angle.id,
                    angle_name=angle.angle_name or "",
                    shot_type=angle.shot_type,
                    camera_position=angle.camera_position,
                    image_url=angle.image_url,
                    has_reference_image=bool(angle.image_url and angle.status == "completed"),
                )
    
    # 查询任务状态
    image_task = None
    video_task = None
    
    if session:
        # 查询图片任务（最新的未完成或最近完成的任务）
        image_task_record = session.query(TaskQueue).filter(
            TaskQueue.entity_type == "shot",
            TaskQueue.entity_id == shot.id,
            TaskQueue.task_type == "image",
        ).order_by(TaskQueue.created_at.desc()).first()
        
        if image_task_record:
            task_status = image_task_record.status or "none"
            is_processing = task_status in ("pending", "queued", "running")
            image_task = TaskStatusInfo(
                task_id=image_task_record.id,
                status=task_status,
                is_processing=is_processing,
                created_at=image_task_record.created_at.isoformat() if image_task_record.created_at else None,
                started_at=image_task_record.started_at.isoformat() if image_task_record.started_at else None,
                error_message=image_task_record.error_message if task_status == "failed" else None,
            )
        
        # 查询视频任务
        video_task_record = session.query(TaskQueue).filter(
            TaskQueue.entity_type == "shot",
            TaskQueue.entity_id == shot.id,
            TaskQueue.task_type == "video",
        ).order_by(TaskQueue.created_at.desc()).first()
        
        if video_task_record:
            task_status = video_task_record.status or "none"
            is_processing = task_status in ("pending", "queued", "running")
            video_task = TaskStatusInfo(
                task_id=video_task_record.id,
                status=task_status,
                is_processing=is_processing,
                created_at=video_task_record.created_at.isoformat() if video_task_record.created_at else None,
                started_at=video_task_record.started_at.isoformat() if video_task_record.started_at else None,
                error_message=video_task_record.error_message if task_status == "failed" else None,
            )
    
    return ShotResponse(
        id=shot.id,
        scene_id=shot.scene_id,
        shot_number=shot.shot_number or 0,
        shot_type=shot.shot_type,
        camera_angle=shot.camera_angle,
        camera_movement=shot.camera_movement,
        composition=shot.composition,
        action_description=shot.action_description,
        dialogue=shot.dialogue,
        dialogue_speaker=shot.dialogue_speaker,
        dialogue_type=shot.dialogue_type,
        dialogues=dialogues,
        characters=characters,
        props=props,
        matched_scene_angle=matched_scene_angle,
        image_prompt=shot.image_prompt,
        video_prompt=shot.video_prompt,
        image_path=image_path,
        image_url=image_url,
        video_path=video_path,
        video_url=video_url,
        image_status=image_status,
        video_status=video_status,
        image_task=image_task,
        video_task=video_task,
        sound_effects=shot.sound_effects,
        bgm_hint=shot.bgm_hint,
        duration_seconds=shot.duration_seconds or 3.0,
        is_visible=shot.is_visible if shot.is_visible is not None else True,
        created_at=shot.created_at.isoformat() if shot.created_at else None,
        updated_at=shot.updated_at.isoformat() if shot.updated_at else None,
    )


# ========== API 路由 ==========

@router.get("/{project_id}/scenes/{scene_id}/shots", response_model=ShotListResponse)
async def get_scene_shots(
    project_id: str = Path(..., description="项目 UUID"),
    scene_id: int = Path(..., description="场景 ID"),
    shot_type: Optional[str] = Query(None, description="镜头类型筛选"),
    has_dialogue: Optional[bool] = Query(None, description="是否有台词"),
    limit: int = Query(100, ge=1, le=500, description="返回数量限制"),
):
    """获取场景的分镜列表"""
    # 设置项目上下文
    if not set_project_context(project_id):
        return ShotListResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
            total=0,
            shots=[],
        )
    
    session = get_db_session()
    try:
        query = session.query(Shot).filter(
            Shot.scene_id == scene_id,
            Shot.is_visible == True
        )
        
        if shot_type:
            query = query.filter(Shot.shot_type == shot_type)
        if has_dialogue is not None:
            if has_dialogue:
                query = query.filter(Shot.dialogue != None, Shot.dialogue != "")
            else:
                query = query.filter((Shot.dialogue == None) | (Shot.dialogue == ""))
        
        query = query.order_by(Shot.shot_number).limit(limit)
        results = query.all()
        
        shots = [shot_to_response(s, session) for s in results]
        
        return ShotListResponse(
            success=True,
            message="查询成功",
            total=len(shots),
            shots=shots,
        )
    except Exception as e:
        return ShotListResponse(
            success=False,
            message=f"查询失败: {str(e)}",
            total=0,
            shots=[],
        )
    finally:
        session.close()


@router.get("/{project_id}/storyboard", response_model=StoryboardListResponse)
async def get_project_storyboard(
    project_id: str = Path(..., description="项目 UUID"),
):
    """获取项目完整分镜头列表（按场景分组）"""
    # 设置项目上下文
    if not set_project_context(project_id):
        return StoryboardListResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
        )
    
    session = get_db_session()
    try:
        db_id = get_current_db_id()
        
        # 查询所有场景
        scenes = session.query(Scene).filter(
            Scene.project_id == db_id,
            Scene.is_visible == True
        ).order_by(Scene.scene_number).all()
        
        storyboard_scenes = []
        for scene in scenes:
            # 查询场景下的分镜
            shots = session.query(Shot).filter(
                Shot.scene_id == scene.id,
                Shot.is_visible == True
            ).order_by(Shot.shot_number).all()
            
            scene_data = {
                "id": scene.id,
                "scene_id": scene.scene_number,
                "scene_number": scene.scene_number,
                "scene_name": scene.name,
                "shots": [shot_to_response(s, session).model_dump() for s in shots],
            }
            storyboard_scenes.append(scene_data)
        
        return StoryboardListResponse(
            success=True,
            message="查询成功",
            data={"scenes": storyboard_scenes},
        )
    except Exception as e:
        return StoryboardListResponse(
            success=False,
            message=f"查询失败: {str(e)}",
        )
    finally:
        session.close()


@router.post("/{project_id}/scenes/{scene_id}/shots", response_model=OperationResponse)
async def create_shot(
    project_id: str = Path(..., description="项目 UUID"),
    scene_id: int = Path(..., description="场景 ID"),
    request: CreateShotRequest = ...,
):
    """创建分镜"""
    # 设置项目上下文
    if not set_project_context(project_id):
        return OperationResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
        )
    
    # 调用 db_tools
    result = db_create_shot.invoke({
        "scene_id": scene_id,
        "shot_type": request.shot_type,
        "camera_angle": request.camera_angle,
        "camera_movement": request.camera_movement,
        "composition": request.composition,
        "action_description": request.action_description,
        "dialogue": request.dialogue,
        "dialogue_speaker": request.dialogue_speaker,
        "dialogue_type": request.dialogue_type,
        "image_prompt": request.image_prompt,
        "video_prompt": request.video_prompt,
        "duration_seconds": request.duration_seconds,
        "position": request.position,
    })
    
    success = result.startswith("[OK]")
    
    # 尝试从结果中提取 ID
    shot_id = None
    if success:
        import re
        match = re.search(r'ID:\s*(\d+)', result)
        if match:
            shot_id = int(match.group(1))
    
    return OperationResponse(
        success=success,
        message=result,
        shot_id=shot_id,
    )


@router.post("/{project_id}/scenes/{scene_id}/shots/batch", response_model=OperationResponse)
async def batch_create_shots(
    project_id: str = Path(..., description="项目 UUID"),
    scene_id: int = Path(..., description="场景 ID"),
    request: BatchCreateShotsRequest = ...,
):
    """批量创建分镜"""
    # 设置项目上下文
    if not set_project_context(project_id):
        return OperationResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
        )
    
    # 转换为 JSON 格式
    shots_json = json.dumps([s.model_dump() for s in request.shots])
    
    result = db_batch_create_shots.invoke({
        "scene_id": scene_id,
        "shots_json": shots_json,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
    )


@router.post("/{project_id}/scenes/{scene_id}/shots/reorder", response_model=OperationResponse)
async def reorder_shots(
    project_id: str = Path(..., description="项目 UUID"),
    scene_id: int = Path(..., description="场景 ID"),
    request: ReorderShotsRequest = ...,
):
    """重排分镜顺序"""
    # 设置项目上下文
    if not set_project_context(project_id):
        return OperationResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
        )
    
    result = db_reorder_shots.invoke({
        "scene_id": scene_id,
        "shot_orders": json.dumps(request.shot_orders),
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
    )


@router.post("/{project_id}/scenes/{scene_id}/shots/insert", response_model=OperationResponse)
async def insert_shot_after(
    project_id: str = Path(..., description="项目 UUID"),
    scene_id: int = Path(..., description="场景 ID"),
    after_shot_number: int = Query(..., description="在此分镜序号后插入"),
    shot_type: str = Query("medium", description="镜头类型"),
    camera_angle: str = Query("eye_level", description="相机角度"),
    action_description: str = Query("", description="动作描述"),
):
    """在指定分镜后插入新分镜"""
    # 设置项目上下文
    if not set_project_context(project_id):
        return OperationResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
        )
    
    result = db_insert_shot_after.invoke({
        "scene_id": scene_id,
        "after_shot_number": after_shot_number,
        "shot_type": shot_type,
        "camera_angle": camera_angle,
        "action_description": action_description,
    })
    
    success = result.startswith("[OK]")
    
    # 尝试从结果中提取 ID
    shot_id = None
    if success:
        import re
        match = re.search(r'ID:\s*(\d+)', result)
        if match:
            shot_id = int(match.group(1))
    
    return OperationResponse(
        success=success,
        message=result,
        shot_id=shot_id,
    )


@router.get("/shots/{shot_id}", response_model=ShotDetailResponse)
async def get_shot_detail(
    shot_id: int = Path(..., description="分镜 ID"),
    include_scene: bool = Query(True, description="是否包含所属场景信息"),
    include_history: bool = Query(True, description="是否包含历史素材"),
    history_limit: int = Query(20, ge=1, le=100, description="历史素材数量限制"),
):
    """
    获取分镜详情
    
    返回分镜的完整信息，包括：
    - 分镜基本信息（类型、角度、动作描述、对白等）
    - 所属场景信息（可选）
    - 历史图片素材列表（可选）
    - 历史视频素材列表（可选）
    """
    session = get_db_session()
    try:
        shot = session.query(Shot).filter(
            Shot.id == shot_id
        ).first()
        
        if not shot:
            return ShotDetailResponse(
                success=False,
                message=f"未找到 ID 为 {shot_id} 的分镜",
            )
        
        # 获取所属场景信息
        scene_info = None
        if include_scene and shot.scene:
            scene = shot.scene
            # 获取场景图片
            scene_image_url = None
            scene_asset = session.query(ProjectAsset).filter(
                ProjectAsset.owner_type == "scene",
                ProjectAsset.owner_id == scene.id,
                ProjectAsset.asset_type == "image",
                ProjectAsset.status == "completed",
            ).order_by(ProjectAsset.updated_at.desc()).first()
            if scene_asset:
                scene_image_url = scene_asset.file_url
            
            scene_info = SceneBasicInfo(
                id=scene.id,
                scene_number=scene.scene_number or 0,
                name=scene.name or f"场景 {scene.scene_number}",
                location=scene.location,
                time_period=scene.time_period,
                time_of_day=scene.time_of_day,
                weather=scene.weather,
                atmosphere=scene.atmosphere,
                description=scene.description,
                prompt=scene.prompt,
                image_url=scene_image_url,
            )
        
        # 获取历史图片素材
        image_history = []
        video_history = []
        if include_history:
            # 查询图片历史
            image_assets = session.query(ProjectAsset).filter(
                ProjectAsset.owner_type == "shot",
                ProjectAsset.owner_id == shot_id,
                ProjectAsset.asset_type == "image",
            ).order_by(ProjectAsset.created_at.desc()).limit(history_limit).all()
            
            for asset in image_assets:
                image_history.append(MediaHistoryItem(
                    asset_id=asset.id,
                    asset_type="image",
                    status=asset.status or "pending",
                    is_current=asset.is_current or False,
                    file_path=asset.file_path,
                    file_url=asset.file_url,
                    prompt_used=asset.prompt_used,
                    model_id=asset.model_id,
                    generation_mode=asset.generation_mode,
                    created_at=asset.created_at.isoformat() if asset.created_at else None,
                    updated_at=asset.updated_at.isoformat() if asset.updated_at else None,
                ))
            
            # 查询视频历史
            video_assets = session.query(ProjectAsset).filter(
                ProjectAsset.owner_type == "shot",
                ProjectAsset.owner_id == shot_id,
                ProjectAsset.asset_type == "video",
            ).order_by(ProjectAsset.created_at.desc()).limit(history_limit).all()
            
            for asset in video_assets:
                # 尝试从 extra_data_json 获取视频时长
                duration = None
                if asset.extra_data_json:
                    try:
                        extra = json.loads(asset.extra_data_json)
                        duration = extra.get("duration_seconds")
                    except:
                        pass
                
                video_history.append(MediaHistoryItem(
                    asset_id=asset.id,
                    asset_type="video",
                    status=asset.status or "pending",
                    is_current=asset.is_current or False,
                    file_path=asset.file_path,
                    file_url=asset.file_url,
                    prompt_used=asset.prompt_used,
                    model_id=asset.model_id,
                    generation_mode=asset.generation_mode,
                    duration_seconds=duration,
                    created_at=asset.created_at.isoformat() if asset.created_at else None,
                    updated_at=asset.updated_at.isoformat() if asset.updated_at else None,
                ))
        
        return ShotDetailResponse(
            success=True,
            message="查询成功",
            shot=shot_to_response(shot, session),
            scene=scene_info,
            image_history=image_history,
            video_history=video_history,
        )
    finally:
        session.close()


@router.put("/shots/{shot_id}", response_model=OperationResponse)
async def update_shot(
    shot_id: int = Path(..., description="分镜 ID"),
    request: UpdateShotRequest = ...,
):
    """更新分镜信息"""
    result = db_update_shot.invoke({
        "shot_id": shot_id,
        "shot_type": request.shot_type,
        "camera_angle": request.camera_angle,
        "camera_movement": request.camera_movement,
        "composition": request.composition,
        "action_description": request.action_description,
        "dialogue": request.dialogue,
        "dialogue_speaker": request.dialogue_speaker,
        "dialogue_type": request.dialogue_type,
        "image_prompt": request.image_prompt,
        "video_prompt": request.video_prompt,
        "duration_seconds": request.duration_seconds,
        "image_model": request.image_model,
        "video_model": request.video_model,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
        shot_id=shot_id if success else None,
    )


@router.delete("/shots/{shot_id}", response_model=OperationResponse)
async def delete_shot(
    shot_id: int = Path(..., description="分镜 ID"),
    confirm: bool = Query(True, description="确认删除"),
):
    """删除分镜"""
    result = db_delete_shot.invoke({
        "shot_id": shot_id,
        "confirm": confirm,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
    )


@router.put("/shots/{shot_id}/dialogue", response_model=OperationResponse)
async def set_shot_dialogue(
    shot_id: int = Path(..., description="分镜 ID"),
    request: SetDialogueRequest = ...,
):
    """设置分镜台词"""
    result = db_set_shot_dialogue.invoke({
        "shot_id": shot_id,
        "dialogue": request.dialogue,
        "speaker": request.speaker,
        "dialogue_type": request.dialogue_type,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
        shot_id=shot_id if success else None,
    )


@router.put("/shots/{shot_id}/audio", response_model=OperationResponse)
async def set_shot_audio_hints(
    shot_id: int = Path(..., description="分镜 ID"),
    request: SetAudioHintsRequest = ...,
):
    """设置分镜音效/BGM提示"""
    result = db_set_shot_audio_hints.invoke({
        "shot_id": shot_id,
        "sound_effects": request.sound_effects,
        "bgm_hint": request.bgm_hint,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
        shot_id=shot_id if success else None,
    )


@router.get("/shots/{shot_id}/references", response_model=ShotReferencesResponse)
async def get_shot_references(
    shot_id: int = Path(..., description="分镜 ID"),
):
    """
    获取分镜的关联元素参考图信息
    
    返回分镜关联的所有元素及其图片状态，包括：
    - 关联角色及其图片（优先返回 image_path 本地路径）
    - 关联场景及匹配的场景角度图片
    - 关联道具及其图片
    
    注意：
    - image_path 为本地绝对路径，用于生成时传递给后端
    - image_url 为远程 URL，用于前端预览展示
    """
    from backend.models.project_db import (
        Character, Prop, SceneCameraAngle,
        ShotCharacter, ShotProp,
    )
    
    session = get_db_session()
    try:
        # 获取分镜信息
        shot = session.query(Shot).filter(Shot.id == shot_id).first()
        
        if not shot:
            return ShotReferencesResponse(
                success=False,
                message=f"未找到 ID 为 {shot_id} 的分镜",
                shot_id=shot_id,
            )
        
        characters_list: List[ReferenceCharacterItem] = []
        scenes_list: List[ReferenceSceneItem] = []
        props_list: List[ReferencePropItem] = []
        
        # 1. 获取关联角色及其图片
        shot_characters = session.query(ShotCharacter).filter(
            ShotCharacter.shot_id == shot_id
        ).order_by(ShotCharacter.is_main_focus.desc()).all()
        
        for sc in shot_characters:
            char = session.query(Character).filter(Character.id == sc.character_id).first()
            if not char:
                continue
            
            # 查询角色图片（优先使用 front 视角）
            char_asset = session.query(ProjectAsset).filter(
                ProjectAsset.owner_type == 'character',
                ProjectAsset.owner_id == char.id,
                ProjectAsset.asset_type == 'image',
                ProjectAsset.view_type == 'front',
                ProjectAsset.status == 'completed',
            ).order_by(ProjectAsset.updated_at.desc()).first()
            
            # 如果没有 front 视角，尝试获取任意已完成的图片
            if not char_asset:
                char_asset = session.query(ProjectAsset).filter(
                    ProjectAsset.owner_type == 'character',
                    ProjectAsset.owner_id == char.id,
                    ProjectAsset.asset_type == 'image',
                    ProjectAsset.status == 'completed',
                ).order_by(ProjectAsset.updated_at.desc()).first()
            
            has_image = bool(char_asset and (char_asset.file_path or char_asset.file_url))
            image_path = char_asset.file_path if char_asset else None
            image_url = char_asset.file_url if char_asset else None
            
            # 如果没有远程 URL 但有本地路径，生成静态文件 URL
            if not image_url and image_path:
                image_url = path_service.path_to_static_url(image_path)
            
            # 获取描述（无图时使用）
            description = char.appearance or char.prompt or ""
            
            characters_list.append(ReferenceCharacterItem(
                id=char.id,
                name=char.name or f"角色{char.id}",
                is_main_focus=sc.is_main_focus or False,
                has_image=has_image,
                image_path=image_path,
                image_url=image_url,
                description=description if not has_image else None,
            ))
        
        # 2. 获取关联场景及匹配的场景角度图片
        if shot.scene:
            scene = shot.scene
            
            # 解析 extra_data 获取匹配的场景角度
            extra_data = {}
            if shot.extra_data_json:
                try:
                    extra_data = json.loads(shot.extra_data_json)
                except:
                    pass
            
            matched_angle_id = extra_data.get("matched_scene_angle_id")
            matched_angle_name = None
            has_image = False
            image_path = None
            image_url = None
            
            if matched_angle_id:
                angle = session.query(SceneCameraAngle).filter(
                    SceneCameraAngle.id == matched_angle_id
                ).first()
                
                if angle:
                    matched_angle_name = angle.angle_name or f"角度{angle.angle_index}"
                    
                    # SceneCameraAngle 只有 image_url 字段，没有 image_path
                    if angle.image_url:
                        image_url = angle.image_url
                        has_image = bool(angle.status == "completed")
                        
                        # 如果 image_url 是本地路径格式，也设置到 image_path
                        if image_url and not image_url.startswith(("http://", "https://")):
                            image_path = image_url
            
            # 如果没有匹配的角度，尝试获取场景主图
            if not has_image:
                scene_asset = session.query(ProjectAsset).filter(
                    ProjectAsset.owner_type == 'scene',
                    ProjectAsset.owner_id == scene.id,
                    ProjectAsset.asset_type == 'image',
                    ProjectAsset.status == 'completed',
                ).order_by(ProjectAsset.updated_at.desc()).first()
                
                if scene_asset:
                    has_image = bool(scene_asset.file_path or scene_asset.file_url)
                    image_path = scene_asset.file_path
                    image_url = scene_asset.file_url
                    
                    if not image_url and image_path:
                        image_url = path_service.path_to_static_url(image_path)
            
            scenes_list.append(ReferenceSceneItem(
                id=scene.id,
                scene_name=scene.name or f"场景{scene.scene_number}",
                matched_angle_id=matched_angle_id,
                matched_angle_name=matched_angle_name,
                has_image=has_image,
                image_path=image_path,
                image_url=image_url,
            ))
        
        # 3. 获取关联道具及其图片
        shot_props = session.query(ShotProp).filter(
            ShotProp.shot_id == shot_id
        ).order_by(ShotProp.is_main_focus.desc()).all()
        
        for sp in shot_props:
            prop = session.query(Prop).filter(Prop.id == sp.prop_id).first()
            if not prop:
                continue
            
            # 查询道具图片
            prop_asset = session.query(ProjectAsset).filter(
                ProjectAsset.owner_type == 'prop',
                ProjectAsset.owner_id == prop.id,
                ProjectAsset.asset_type == 'image',
                ProjectAsset.status == 'completed',
            ).order_by(ProjectAsset.updated_at.desc()).first()
            
            has_image = bool(prop_asset and (prop_asset.file_path or prop_asset.file_url))
            image_path = prop_asset.file_path if prop_asset else None
            image_url = prop_asset.file_url if prop_asset else None
            
            # 如果没有远程 URL 但有本地路径，生成静态文件 URL
            if not image_url and image_path:
                image_url = path_service.path_to_static_url(image_path)
            
            # 获取描述（无图时使用）
            description = prop.description or prop.prompt or ""
            
            props_list.append(ReferencePropItem(
                id=prop.id,
                name=prop.name or f"道具{prop.id}",
                is_main_focus=sp.is_main_focus or False,
                has_image=has_image,
                image_path=image_path,
                image_url=image_url,
                description=description if not has_image else None,
            ))
        
        return ShotReferencesResponse(
            success=True,
            message="查询成功",
            shot_id=shot_id,
            references=ShotReferencesData(
                characters=characters_list,
                scenes=scenes_list,
                props=props_list,
            ),
        )
    except Exception as e:
        return ShotReferencesResponse(
            success=False,
            message=f"查询失败: {str(e)}",
            shot_id=shot_id,
        )
    finally:
        session.close()


# ========== 分镜关联管理 API ==========

class AddShotCharacterRequest(BaseModel):
    character_id: int = Field(..., description="角色ID")
    is_main_focus: bool = Field(False, description="是否为主焦点")


class AddShotPropRequest(BaseModel):
    prop_id: int = Field(..., description="道具ID")
    is_main_focus: bool = Field(False, description="是否为主焦点")


@router.post("/shots/{shot_id}/characters", response_model=OperationResponse)
async def add_shot_character(
    shot_id: int = Path(..., description="分镜 ID"),
    request: AddShotCharacterRequest = ...,
):
    """添加分镜角色关联"""
    from backend.db_tools.relation_tools import add_shot_character as db_add_shot_character
    
    result = db_add_shot_character.invoke({
        "shot_id": shot_id,
        "character_id": request.character_id,
        "is_main_focus": request.is_main_focus,
    })
    
    success = result.startswith("[OK]") or result.startswith("[WARN]️")
    return OperationResponse(
        success=success,
        message=result,
    )


@router.delete("/shots/{shot_id}/characters/{character_id}", response_model=OperationResponse)
async def remove_shot_character(
    shot_id: int = Path(..., description="分镜 ID"),
    character_id: int = Path(..., description="角色 ID"),
):
    """移除分镜角色关联"""
    from backend.db_tools.relation_tools import remove_shot_character as db_remove_shot_character
    
    result = db_remove_shot_character.invoke({
        "shot_id": shot_id,
        "character_id": character_id,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
    )


@router.post("/shots/{shot_id}/props", response_model=OperationResponse)
async def add_shot_prop(
    shot_id: int = Path(..., description="分镜 ID"),
    request: AddShotPropRequest = ...,
):
    """添加分镜道具关联"""
    from backend.db_tools.relation_tools import add_shot_prop as db_add_shot_prop
    
    result = db_add_shot_prop.invoke({
        "shot_id": shot_id,
        "prop_id": request.prop_id,
        "is_main_focus": request.is_main_focus,
    })
    
    success = result.startswith("[OK]") or result.startswith("[WARN]️")
    return OperationResponse(
        success=success,
        message=result,
    )


@router.delete("/shots/{shot_id}/props/{prop_id}", response_model=OperationResponse)
async def remove_shot_prop(
    shot_id: int = Path(..., description="分镜 ID"),
    prop_id: int = Path(..., description="道具 ID"),
):
    """移除分镜道具关联"""
    from backend.db_tools.relation_tools import remove_shot_prop as db_remove_shot_prop
    
    result = db_remove_shot_prop.invoke({
        "shot_id": shot_id,
        "prop_id": prop_id,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
    )

