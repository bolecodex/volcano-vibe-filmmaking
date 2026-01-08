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
from backend.models.project_db import ProjectAsset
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


class OperationResponse(BaseModel):
    success: bool
    message: str
    shot_id: Optional[int] = None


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
    
    success = result.startswith("✅")
    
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
    
    success = result.startswith("✅")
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
    
    success = result.startswith("✅")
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
    
    success = result.startswith("✅")
    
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
):
    """获取分镜详情"""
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
        
        return ShotDetailResponse(
            success=True,
            message="查询成功",
            shot=shot_to_response(shot, session),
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
    })
    
    success = result.startswith("✅")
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
    
    success = result.startswith("✅")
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
    
    success = result.startswith("✅")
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
    
    success = result.startswith("✅")
    return OperationResponse(
        success=success,
        message=result,
        shot_id=shot_id if success else None,
    )

