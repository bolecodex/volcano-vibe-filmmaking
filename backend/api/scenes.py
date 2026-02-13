# -*- coding: utf-8 -*-
"""
🎬 场景管理 API

提供场景的增删改查接口
遵循 API 开发规范：通过 db_tools 操作数据库
"""

import json
from pathlib import Path as FilePath
from typing import Optional, List, Dict
from fastapi import APIRouter, HTTPException, Query, Path, UploadFile, File, Form
from pydantic import BaseModel, Field

from backend.db_tools.base_tools import (
    set_project_context,
    get_db_session,
    get_current_db_id,
    Scene,
    SceneCameraAngle,
    StyleAnchor,
    now_datetime,
    generate_uuid,
)
from backend.models.project_db import ProjectAsset

# 导入统一路径服务
from backend.services.path_service import path_service

from backend.db_tools.scene_tools import (
    create_scene as db_create_scene,
    get_scene as db_get_scene,
    update_scene as db_update_scene,
    delete_scene as db_delete_scene,
    query_scenes as db_query_scenes,
    reorder_scenes as db_reorder_scenes,
    # 多角度镜头工具
    create_scene_camera_angle as db_create_camera_angle,
    get_scene_camera_angles as db_get_camera_angles,
    update_scene_camera_angle as db_update_camera_angle,
    delete_scene_camera_angle as db_delete_camera_angle,
    batch_create_scene_camera_angles as db_batch_create_camera_angles,
    import_from_public_scene as db_import_from_public_scene,
    publish_scene_to_public as db_publish_scene_to_public,
)
from backend.db_tools.base_tools import PublicScene
from sqlalchemy import func

router = APIRouter()


# ========== 请求/响应模型 ==========

class CreateSceneRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)
    scene_number: int = Field(0)  # 0 表示自动分配
    location: str = Field("")
    time_period: str = Field("")
    time_of_day: str = Field("")  # dawn/morning/noon/afternoon/dusk/night
    weather: str = Field("")
    atmosphere: str = Field("")
    description: str = Field("")
    prompt: str = Field("")


class UpdateSceneRequest(BaseModel):
    name: Optional[str] = None
    scene_number: Optional[int] = None
    location: Optional[str] = None
    time_period: Optional[str] = None
    time_of_day: Optional[str] = None
    weather: Optional[str] = None
    atmosphere: Optional[str] = None
    description: Optional[str] = None
    prompt: Optional[str] = None


class ReorderScenesRequest(BaseModel):
    scene_orders: dict  # {"scene_id": new_number, ...}


class CameraAngleItem(BaseModel):
    """场景镜头角度简要信息（用于列表返回）"""
    id: int
    angle_index: int
    angle_name: str
    shot_type: Optional[str] = None
    prompt: Optional[str] = None
    image_url: Optional[str] = None
    status: str = "none"  # none: 从未生成, pending: 队列等待中, generating: 生成中, completed: 已完成, failed: 失败


class SceneResponse(BaseModel):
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
    image_path: Optional[str] = None
    image_url: Optional[str] = None
    image_status: str = "none"  # none: 从未生成, pending: 队列等待中, generating: 生成中, completed: 已完成, failed: 失败
    thumbnail_url: Optional[str] = None  # 兼容旧版
    thumbnails: Optional[Dict[str, Optional[str]]] = None  # 多尺寸缩略图 { blur, small, medium, large }
    shot_count: int = 0
    is_visible: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    # 多角度镜头列表
    camera_angles: List[CameraAngleItem] = []


class SceneListResponse(BaseModel):
    success: bool
    message: str = ""
    total: int = 0
    data: List[SceneResponse] = []  # 统一使用 data 字段，与前端 ProjectSceneListResponse 一致


class SceneDetailResponse(BaseModel):
    success: bool
    message: str = ""
    scene: Optional[SceneResponse] = None


class OperationResponse(BaseModel):
    success: bool
    message: str
    scene_id: Optional[int] = None


class CreateSceneWithImageResponse(BaseModel):
    """添加场景（带图片）响应"""
    success: bool
    message: str = ""
    scene_id: Optional[int] = None
    is_redrawing: bool = False
    image_url: Optional[str] = None


# ========== 工具函数 ==========

def _get_scene_asset_storage_path(project_id: str, scene_id: int) -> FilePath:
    """获取场景素材存储路径（使用统一路径服务）"""
    return path_service.get_asset_storage_path(
        project_id=project_id,
        owner_type="scene",
        owner_id=scene_id
    )

def scene_to_response(scene: Scene, session=None) -> SceneResponse:
    """将 ORM 模型转换为响应模型
    
    Args:
        scene: 场景 ORM 对象
        session: 可选的数据库会话，用于查询关联的图片资源
    """
    image_path: Optional[str] = None
    image_url: Optional[str] = None
    image_status: str = "none"  # 默认为 none（从未生成过）
    thumbnail_url: Optional[str] = None
    thumbnails: Dict[str, Optional[str]] = {}  # 多尺寸缩略图
    camera_angles_list: List[CameraAngleItem] = []
    main_angle_image_url: Optional[str] = None  # 主视角角度图 URL
    
    # 从 ProjectAsset 表查询场景的当前图片
    if session:
        try:
            # 查询最新的已完成主图（不管 is_current，这样重绘期间也能显示旧图）
            # 兼容 'wide' 和 'main' 两种 view_type（历史数据可能使用 'main'）
            asset = session.query(ProjectAsset).filter(
                ProjectAsset.owner_type == 'scene',
                ProjectAsset.owner_id == scene.id,
                ProjectAsset.asset_type == 'image',
                ProjectAsset.view_type.in_(['wide', 'main']),
                ProjectAsset.status == 'completed'
            ).order_by(ProjectAsset.updated_at.desc()).first()
            
            if asset:
                image_path = asset.file_path
                image_url = asset.file_url
                image_status = "completed"
                
                # 如果没有远程 URL 但有本地路径，生成静态文件 URL
                if not image_url and image_path:
                    image_url = path_service.path_to_static_url(image_path)
                
                # 处理缩略图 URL (兼容旧版)
                if asset.thumbnail_path:
                    thumbnail_url = path_service.path_to_static_url(asset.thumbnail_path)
                
                # 多尺寸缩略图 (新版)
                thumbnails = {}
                if hasattr(asset, 'thumbnail_blur') and asset.thumbnail_blur:
                    thumbnails['blur'] = asset.thumbnail_blur  # base64 直接使用
                if hasattr(asset, 'thumbnail_small') and asset.thumbnail_small:
                    thumbnails['small'] = path_service.path_to_static_url(asset.thumbnail_small)
                if hasattr(asset, 'thumbnail_medium') and asset.thumbnail_medium:
                    thumbnails['medium'] = path_service.path_to_static_url(asset.thumbnail_medium)
                if hasattr(asset, 'thumbnail_large') and asset.thumbnail_large:
                    thumbnails['large'] = path_service.path_to_static_url(asset.thumbnail_large)
            
            # 查询多角度镜头数据
            angles = session.query(SceneCameraAngle).filter(
                SceneCameraAngle.scene_id == scene.id
            ).order_by(SceneCameraAngle.angle_index).all()
            
            for angle in angles:
                camera_angles_list.append(CameraAngleItem(
                    id=angle.id,
                    angle_index=angle.angle_index,
                    angle_name=angle.angle_name or "",
                    shot_type=angle.shot_type,
                    prompt=angle.prompt,
                    image_url=angle.image_url,
                    status=angle.status or "none",  # 默认为 none（从未生成过）
                ))
                # 记录主视角的图片 URL
                if angle.angle_index == 0 and angle.status == 'completed' and angle.image_url:
                    main_angle_image_url = angle.image_url
            
            # 确定最终的主图 URL 和状态
            # 优先级：ProjectAsset 主图 > 主视角角度图 > generating > none
            if not image_url and main_angle_image_url:
                # 没有 ProjectAsset 主图，但有已完成的主视角角度图
                image_url = main_angle_image_url
                image_status = "completed"
            elif not image_url:
                # 检查是否有正在生成或等待中的主图
                # 兼容 'wide' 和 'main' 两种 view_type
                pending_or_generating = session.query(ProjectAsset).filter(
                    ProjectAsset.owner_type == 'scene',
                    ProjectAsset.owner_id == scene.id,
                    ProjectAsset.asset_type == 'image',
                    ProjectAsset.view_type.in_(['wide', 'main']),
                    ProjectAsset.status.in_(['pending', 'generating'])
                ).first()
                
                if pending_or_generating:
                    image_status = "generating"
        except Exception as e:
            # 查询失败时不影响返回
            pass
    
    return SceneResponse(
        id=scene.id,
        scene_number=scene.scene_number or 0,
        name=scene.name,
        location=scene.location,
        time_period=scene.time_period,
        time_of_day=scene.time_of_day,
        weather=scene.weather,
        atmosphere=scene.atmosphere,
        description=scene.description,
        prompt=scene.prompt,
        image_path=image_path,
        image_url=image_url,
        image_status=image_status,
        thumbnail_url=thumbnail_url,
        thumbnails=thumbnails if thumbnails else None,
        shot_count=len(scene.shots) if scene.shots else 0,
        is_visible=scene.is_visible if scene.is_visible is not None else True,
        created_at=scene.created_at.isoformat() if scene.created_at else None,
        updated_at=scene.updated_at.isoformat() if scene.updated_at else None,
        camera_angles=camera_angles_list,
    )


# ========== API 路由 ==========

@router.get("/{project_id}/scenes", response_model=SceneListResponse)
async def get_project_scenes(
    project_id: str = Path(..., description="项目 UUID"),
    time_of_day: Optional[str] = Query(None, description="时间段筛选"),
    weather: Optional[str] = Query(None, description="天气筛选"),
    name: Optional[str] = Query(None, description="名称模糊匹配"),
    limit: int = Query(100, ge=1, le=500, description="返回数量限制"),
):
    """获取项目场景列表"""
    # 设置项目上下文
    if not set_project_context(project_id):
        return SceneListResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
            total=0,
            data=[],
        )
    
    session = get_db_session()
    try:
        db_id = get_current_db_id()
        query = session.query(Scene).filter(
            Scene.project_id == db_id,
            Scene.is_visible == True
        )
        
        if name:
            query = query.filter(Scene.name.like(f"%{name}%"))
        if time_of_day:
            query = query.filter(Scene.time_of_day == time_of_day)
        if weather:
            query = query.filter(Scene.weather == weather)
        
        query = query.order_by(Scene.scene_number).limit(limit)
        results = query.all()
        
        scenes = [scene_to_response(s, session) for s in results]
        
        return SceneListResponse(
            success=True,
            message="查询成功",
            total=len(scenes),
            data=scenes,
        )
    except Exception as e:
        return SceneListResponse(
            success=False,
            message=f"查询失败: {str(e)}",
            total=0,
            data=[],
        )
    finally:
        session.close()


@router.post("/{project_id}/scenes", response_model=OperationResponse)
async def create_scene(
    project_id: str = Path(..., description="项目 UUID"),
    request: CreateSceneRequest = ...,
):
    """创建场景"""
    # 设置项目上下文
    if not set_project_context(project_id):
        return OperationResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
        )
    
    # 调用 db_tools
    result = db_create_scene.invoke({
        "name": request.name,
        "scene_number": request.scene_number,
        "location": request.location,
        "time_period": request.time_period,
        "time_of_day": request.time_of_day,
        "weather": request.weather,
        "atmosphere": request.atmosphere,
        "description": request.description,
        "prompt": request.prompt,
    })
    
    success = result.startswith("[OK]")
    
    # 尝试从结果中提取 ID
    scene_id = None
    if success:
        import re
        match = re.search(r'ID:\s*(\d+)', result)
        if match:
            scene_id = int(match.group(1))
    
    return OperationResponse(
        success=success,
        message=result,
        scene_id=scene_id,
    )


@router.post("/{project_id}/scenes/with-image", response_model=CreateSceneWithImageResponse)
async def create_scene_with_image(
    project_id: str = Path(..., description="项目 UUID"),
    name: str = Form(..., description="场景名称"),
    use_project_style: bool = Form(False, description="是否使用项目风格重绘"),
    file: UploadFile = File(..., description="场景图片文件"),
):
    """
    创建场景并上传图片
    
    - **name**: 场景名称（必填）
    - **use_project_style**: 是否使用项目风格重绘
      - True: 根据项目风格重绘图片（异步进行）
      - False: 直接使用上传的原图
    - **file**: 场景图片文件（16:9 比例最佳）
    
    返回：
    - 如果 use_project_style=False，图片立即可用
    - 如果 use_project_style=True，返回 is_redrawing=True，图片将在后台重绘
    """
    # 设置项目上下文
    if not set_project_context(project_id):
        return CreateSceneWithImageResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
        )
    
    session = get_db_session()
    
    try:
        db_id = get_current_db_id()
        
        # 检查文件类型
        if file.content_type not in ["image/jpeg", "image/png", "image/webp"]:
            return CreateSceneWithImageResponse(
                success=False,
                message="只支持 JPG、PNG、WebP 格式的图片",
            )
        
        # 获取项目风格锚点（用于获取风格提示词）
        style_anchor = session.query(StyleAnchor).filter(
            StyleAnchor.project_id == db_id
        ).first()
        
        # 确定 prompt
        db_prompt = ""
        task_prompt = ""
        
        if use_project_style and style_anchor:
            # 获取项目风格
            project_style = style_anchor.style_prompt or ""
            
            # 保存到数据库的描述词
            if project_style:
                db_prompt = f"风格：{project_style}"
            
            # 提交任务的 prompt
            if project_style:
                task_prompt = f"帮我把参考图生成以下风格：{project_style}"
        
        # 获取当前最大 scene_number
        max_scene_number = session.query(Scene.scene_number).filter(
            Scene.project_id == db_id
        ).order_by(Scene.scene_number.desc()).first()
        next_scene_number = (max_scene_number[0] + 1) if max_scene_number else 1
        
        # 创建场景记录
        now = now_datetime()
        scene = Scene(
            project_id=db_id,
            scene_number=next_scene_number,
            name=name,
            prompt=db_prompt,
            is_visible=True,
            created_at=now,
            updated_at=now,
        )
        session.add(scene)
        session.flush()  # 获取 scene.id
        
        scene_id = scene.id
        
        # 保存上传的图片
        storage_dir = _get_scene_asset_storage_path(project_id, scene_id)
        file_ext = file.filename.split(".")[-1] if file.filename else "png"
        if file_ext.lower() not in ["jpg", "jpeg", "png", "webp"]:
            file_ext = "png"
        
        # 生成文件名
        asset_id = generate_uuid()
        saved_filename = f"{asset_id}.{file_ext}"
        saved_path = storage_dir / saved_filename
        
        # 保存文件
        with open(saved_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        saved_path_str = str(saved_path)
        
        # 生成访问 URL
        relative_path = saved_path.relative_to(PROJECT_ROOT)
        image_url = f"http://127.0.0.1:8765/static/{str(relative_path).replace(chr(92), '/')}"
        
        if use_project_style and style_anchor:
            # 需要重绘：创建 pending 状态的 asset，提交图生图任务
            asset = ProjectAsset(
                id=asset_id,
                project_id=db_id,
                owner_type="scene",
                owner_id=scene_id,
                asset_type="image",
                asset_category="background",
                view_type="wide",
                file_path=saved_path_str,
                generation_mode="img2img",
                model_id="seedream-4.5",
                prompt_used=task_prompt,
                version=1,
                is_current=True,
                status="pending",
                created_at=now,
                updated_at=now,
            )
            session.add(asset)
            session.commit()
            
            # 提交图生图任务到队列
            from backend.db_tools.queue_tools import create_task
            task_result = create_task.invoke({
                "task_type": "image",
                "task_subtype": "img2img",
                "entity_type": "scene",
                "entity_id": scene_id,
                "project_id": project_id,
                "priority": 3,
                "input_params": json.dumps({
                    "prompt": task_prompt,
                    "reference_image": saved_path_str,
                    "model": "seedream-4.5",
                    "size": "2K",
                    "aspect_ratio": "16:9",
                    "strength": 0.65,
                    "sync": False,
                }, ensure_ascii=False),
            })
            
            return CreateSceneWithImageResponse(
                success=True,
                message="场景创建成功，图片正在重绘中",
                scene_id=scene_id,
                is_redrawing=True,
                image_url=image_url,
            )
        else:
            # 不需要重绘：直接创建 completed 状态的 asset
            asset = ProjectAsset(
                id=asset_id,
                project_id=db_id,
                owner_type="scene",
                owner_id=scene_id,
                asset_type="image",
                asset_category="background",
                view_type="wide",
                file_path=saved_path_str,
                file_url=image_url,
                generation_mode="upload",
                version=1,
                is_current=True,
                status="completed",
                created_at=now,
                updated_at=now,
            )
            session.add(asset)
            session.commit()
            
            return CreateSceneWithImageResponse(
                success=True,
                message="场景创建成功",
                scene_id=scene_id,
                is_redrawing=False,
                image_url=image_url,
            )
            
    except Exception as e:
        session.rollback()
        return CreateSceneWithImageResponse(
            success=False,
            message=f"创建失败: {str(e)}",
        )
    finally:
        session.close()


@router.post("/{project_id}/scenes/reorder", response_model=OperationResponse)
async def reorder_scenes(
    project_id: str = Path(..., description="项目 UUID"),
    request: ReorderScenesRequest = ...,
):
    """重排场景顺序"""
    # 设置项目上下文
    if not set_project_context(project_id):
        return OperationResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
        )
    
    result = db_reorder_scenes.invoke({
        "scene_orders": json.dumps(request.scene_orders),
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
    )


@router.get("/scenes/{scene_id}", response_model=SceneDetailResponse)
async def get_scene_detail(
    scene_id: int = Path(..., description="场景 ID"),
    include_shots: bool = Query(True, description="是否包含分镜列表"),
):
    """获取场景详情"""
    session = get_db_session()
    try:
        scene = session.query(Scene).filter(
            Scene.id == scene_id
        ).first()
        
        if not scene:
            return SceneDetailResponse(
                success=False,
                message=f"未找到 ID 为 {scene_id} 的场景",
            )
        
        return SceneDetailResponse(
            success=True,
            message="查询成功",
            scene=scene_to_response(scene, session),
        )
    finally:
        session.close()


@router.put("/scenes/{scene_id}", response_model=OperationResponse)
async def update_scene(
    scene_id: int = Path(..., description="场景 ID"),
    request: UpdateSceneRequest = ...,
):
    """更新场景信息"""
    result = db_update_scene.invoke({
        "scene_id": scene_id,
        "name": request.name,
        "scene_number": request.scene_number,
        "location": request.location,
        "time_period": request.time_period,
        "time_of_day": request.time_of_day,
        "weather": request.weather,
        "atmosphere": request.atmosphere,
        "description": request.description,
        "prompt": request.prompt,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
        scene_id=scene_id if success else None,
    )


@router.delete("/scenes/{scene_id}", response_model=OperationResponse)
async def delete_scene(
    scene_id: int = Path(..., description="场景 ID"),
    confirm: bool = Query(True, description="确认删除"),
):
    """删除场景（会同时删除所有分镜）"""
    result = db_delete_scene.invoke({
        "scene_id": scene_id,
        "confirm": confirm,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
    )


# ========== 多角度镜头请求/响应模型 ==========

class CameraAngleRequest(BaseModel):
    angle_index: int = Field(0, description="角度序号（0为主视角）")
    angle_name: str = Field(..., min_length=1, max_length=128, description="角度名称")
    shot_type: str = Field("wide", description="景别")
    camera_position: str = Field("", description="机位方位")
    camera_height: str = Field("", description="机位高度")
    focal_length: str = Field("", description="焦段")
    shooting_distance: str = Field("", description="拍摄距离")
    depth_of_field: str = Field("", description="景深")
    focus_point: str = Field("", description="对焦点")
    camera_angle_sentence: str = Field("", description="镜头角度句")
    composition_description: str = Field("", description="构图描述")
    prompt: str = Field("", description="四段式绘图提示词")


class UpdateCameraAngleRequest(BaseModel):
    angle_name: Optional[str] = None
    shot_type: Optional[str] = None
    camera_position: Optional[str] = None
    camera_height: Optional[str] = None
    focal_length: Optional[str] = None
    shooting_distance: Optional[str] = None
    depth_of_field: Optional[str] = None
    focus_point: Optional[str] = None
    camera_angle_sentence: Optional[str] = None
    composition_description: Optional[str] = None
    prompt: Optional[str] = None
    image_url: Optional[str] = None


class BatchCameraAnglesRequest(BaseModel):
    angles: List[CameraAngleRequest] = Field(..., description="角度列表")


class CameraAngleResponse(BaseModel):
    id: int
    scene_id: int
    angle_index: int
    angle_name: str
    shot_type: Optional[str] = None
    camera_position: Optional[str] = None
    camera_height: Optional[str] = None
    focal_length: Optional[str] = None
    shooting_distance: Optional[str] = None
    depth_of_field: Optional[str] = None
    focus_point: Optional[str] = None
    camera_angle_sentence: Optional[str] = None
    composition_description: Optional[str] = None
    prompt: Optional[str] = None
    image_url: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class CameraAngleListResponse(BaseModel):
    success: bool
    message: str = ""
    scene_id: int = 0
    count: int = 0
    camera_angles: List[CameraAngleResponse] = []


# ========== 多角度镜头 API 路由 ==========

@router.get("/scenes/{scene_id}/camera-angles", response_model=CameraAngleListResponse)
async def get_scene_camera_angles(
    scene_id: int = Path(..., description="场景 ID"),
):
    """获取场景的所有镜头角度"""
    result = db_get_camera_angles.invoke({"scene_id": scene_id})
    
    try:
        data = json.loads(result)
        if data.get("success"):
            return CameraAngleListResponse(
                success=True,
                message="查询成功",
                scene_id=scene_id,
                count=data.get("count", 0),
                camera_angles=[CameraAngleResponse(**a) for a in data.get("camera_angles", [])],
            )
        else:
            return CameraAngleListResponse(
                success=False,
                message=data.get("error", "查询失败"),
                scene_id=scene_id,
            )
    except json.JSONDecodeError:
        return CameraAngleListResponse(
            success=False,
            message="解析响应失败",
            scene_id=scene_id,
        )


@router.post("/scenes/{scene_id}/camera-angles", response_model=OperationResponse)
async def create_camera_angle(
    scene_id: int = Path(..., description="场景 ID"),
    request: CameraAngleRequest = ...,
):
    """为场景创建一个镜头角度"""
    result = db_create_camera_angle.invoke({
        "scene_id": scene_id,
        "angle_index": request.angle_index,
        "angle_name": request.angle_name,
        "shot_type": request.shot_type,
        "camera_position": request.camera_position,
        "camera_height": request.camera_height,
        "focal_length": request.focal_length,
        "shooting_distance": request.shooting_distance,
        "depth_of_field": request.depth_of_field,
        "focus_point": request.focus_point,
        "camera_angle_sentence": request.camera_angle_sentence,
        "composition_description": request.composition_description,
        "prompt": request.prompt,
    })
    
    try:
        data = json.loads(result)
        return OperationResponse(
            success=data.get("success", False),
            message=data.get("error", "创建成功") if not data.get("success") else "创建成功",
            scene_id=data.get("id"),
        )
    except json.JSONDecodeError:
        return OperationResponse(
            success=False,
            message="解析响应失败",
        )


@router.post("/scenes/{scene_id}/camera-angles/batch", response_model=OperationResponse)
async def batch_create_camera_angles(
    scene_id: int = Path(..., description="场景 ID"),
    request: BatchCameraAnglesRequest = ...,
):
    """批量创建场景的多角度镜头（会先删除旧的角度）"""
    angles_data = [
        {
            "angle_index": a.angle_index,
            "angle_name": a.angle_name,
            "shot_type": a.shot_type,
            "camera_position": a.camera_position,
            "camera_height": a.camera_height,
            "focal_length": a.focal_length,
            "shooting_distance": a.shooting_distance,
            "depth_of_field": a.depth_of_field,
            "focus_point": a.focus_point,
            "camera_angle_sentence": a.camera_angle_sentence,
            "composition_description": a.composition_description,
            "prompt": a.prompt,
        }
        for a in request.angles
    ]
    
    result = db_batch_create_camera_angles.invoke({
        "scene_id": scene_id,
        "angles_json": json.dumps(angles_data, ensure_ascii=False),
    })
    
    try:
        data = json.loads(result)
        return OperationResponse(
            success=data.get("success", False),
            message=f"成功创建 {data.get('count', 0)} 个镜头角度" if data.get("success") else data.get("error", "创建失败"),
            scene_id=scene_id if data.get("success") else None,
        )
    except json.JSONDecodeError:
        return OperationResponse(
            success=False,
            message="解析响应失败",
        )


@router.put("/scenes/{scene_id}/angles/{angle_index}", response_model=OperationResponse)
async def update_scene_angle_by_index(
    scene_id: int = Path(..., description="场景 ID"),
    angle_index: int = Path(..., description="角度索引"),
    request: UpdateCameraAngleRequest = ...,
):
    """根据场景 ID 和角度索引更新镜头角度信息"""
    session = get_db_session()
    try:
        # 查找对应的角度记录
        angle = session.query(SceneCameraAngle).filter(
            SceneCameraAngle.scene_id == scene_id,
            SceneCameraAngle.angle_index == angle_index
        ).first()
        
        if not angle:
            return OperationResponse(
                success=False,
                message=f"未找到场景 {scene_id} 的角度 {angle_index}",
            )
        
        # 更新字段
        if request.angle_name is not None:
            angle.angle_name = request.angle_name
        if request.shot_type is not None:
            angle.shot_type = request.shot_type
        if request.camera_position is not None:
            angle.camera_position = request.camera_position
        if request.camera_height is not None:
            angle.camera_height = request.camera_height
        if request.focal_length is not None:
            angle.focal_length = request.focal_length
        if request.shooting_distance is not None:
            angle.shooting_distance = request.shooting_distance
        if request.depth_of_field is not None:
            angle.depth_of_field = request.depth_of_field
        if request.focus_point is not None:
            angle.focus_point = request.focus_point
        if request.camera_angle_sentence is not None:
            angle.camera_angle_sentence = request.camera_angle_sentence
        if request.composition_description is not None:
            angle.composition_description = request.composition_description
        if request.prompt is not None:
            angle.prompt = request.prompt
        if request.image_url is not None:
            angle.image_url = request.image_url
        
        angle.updated_at = now_datetime()
        session.commit()
        
        return OperationResponse(
            success=True,
            message="更新成功",
            scene_id=scene_id,
        )
    except Exception as e:
        session.rollback()
        return OperationResponse(
            success=False,
            message=f"更新失败: {str(e)}",
        )
    finally:
        session.close()


@router.put("/camera-angles/{angle_id}", response_model=OperationResponse)
async def update_camera_angle(
    angle_id: int = Path(..., description="角度 ID"),
    request: UpdateCameraAngleRequest = ...,
):
    """更新镜头角度信息"""
    result = db_update_camera_angle.invoke({
        "angle_id": angle_id,
        "angle_name": request.angle_name,
        "shot_type": request.shot_type,
        "camera_position": request.camera_position,
        "camera_height": request.camera_height,
        "focal_length": request.focal_length,
        "shooting_distance": request.shooting_distance,
        "depth_of_field": request.depth_of_field,
        "focus_point": request.focus_point,
        "camera_angle_sentence": request.camera_angle_sentence,
        "composition_description": request.composition_description,
        "prompt": request.prompt,
        "image_url": request.image_url,
    })
    
    try:
        data = json.loads(result)
        return OperationResponse(
            success=data.get("success", False),
            message="更新成功" if data.get("success") else data.get("error", "更新失败"),
            scene_id=angle_id if data.get("success") else None,
        )
    except json.JSONDecodeError:
        return OperationResponse(
            success=False,
            message="解析响应失败",
        )


@router.delete("/camera-angles/{angle_id}", response_model=OperationResponse)
async def delete_camera_angle(
    angle_id: int = Path(..., description="角度 ID"),
):
    """删除镜头角度"""
    result = db_delete_camera_angle.invoke({"angle_id": angle_id})
    
    try:
        data = json.loads(result)
        return OperationResponse(
            success=data.get("success", False),
            message="删除成功" if data.get("success") else data.get("error", "删除失败"),
        )
    except json.JSONDecodeError:
        return OperationResponse(
            success=False,
            message="解析响应失败",
        )


# ============ 公共资源库导入/发布 API ============

class ImportFromPublicRequest(BaseModel):
    """从公共库导入请求"""
    public_id: int = Field(..., description="公共库资源 ID")


class PublishToPublicRequest(BaseModel):
    """发布到公共库请求"""
    tags: str = Field("", description="标签（逗号分隔，如：室内,现代,都市）")


class PublicLibraryOperationResponse(BaseModel):
    """公共库操作响应"""
    success: bool
    message: str
    new_id: Optional[int] = None  # 导入后的新ID或发布后的公共ID


@router.post("/{project_id}/scenes/import-from-public", response_model=PublicLibraryOperationResponse, summary="从公共库导入场景")
async def import_scene_from_public(
    project_id: str = Path(..., description="项目 UUID"),
    request: ImportFromPublicRequest = ...,
):
    """
    从公共场景库导入场景到项目
    
    - **project_id**: 项目 UUID
    - **public_id**: 公共库场景 ID
    """
    import shutil
    from pathlib import Path as FilePath
    
    session = get_db_session()
    
    try:
        # 验证项目
        if not set_project_context(project_id):
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        db_id = get_current_db_id()
        
        # 获取公共场景信息
        pub = session.query(PublicScene).filter(
            PublicScene.id == request.public_id
        ).first()
        
        if not pub:
            raise HTTPException(status_code=404, detail=f"公共库中未找到ID为 {request.public_id} 的场景")
        
        # 获取新的场景序号
        max_num = session.query(func.max(Scene.scene_number)).filter(
            Scene.project_id == db_id
        ).scalar()
        scene_number = (max_num or 0) + 1
        
        now = now_datetime()
        
        # 导入到项目
        scene = Scene(
            project_id=db_id,
            source_public_id=request.public_id,
            scene_number=scene_number,
            name=pub.name,
            location=pub.location,
            time_of_day=pub.time_of_day,
            weather=pub.weather,
            atmosphere=pub.atmosphere,
            description=pub.description,
            prompt=pub.prompt,
            is_visible=True,
            created_at=now,
            updated_at=now
        )
        session.add(scene)
        session.flush()  # 获取新场景ID
        
        # 如果公共场景有预览图，复制到项目并创建素材记录
        if pub.preview_image_path:
            preview_path = pub.preview_image_path
            file_path = None
            file_url = None
            
            # 判断是远程 URL 还是本地路径
            if preview_path.startswith("http://") or preview_path.startswith("https://"):
                # 远程 URL，直接保存为 file_url
                file_url = preview_path
            else:
                # 本地路径，复制文件
                source_path = FilePath(preview_path)
                if source_path.exists():
                    # 创建目标目录（使用统一路径服务）
                    target_dir = path_service.get_asset_storage_path(
                        project_id=project_id,
                        owner_type="scene",
                        owner_id=scene.id
                    )
                    
                    # 生成新文件名
                    new_filename = f"{generate_uuid()}_{source_path.name}"
                    target_path = target_dir / new_filename
                    
                    # 复制文件
                    shutil.copy2(source_path, target_path)
                    file_path = str(target_path)
            
            # 只要有 file_path 或 file_url，就创建素材记录
            if file_path or file_url:
                asset = ProjectAsset(
                    project_id=db_id,
                    owner_type="scene",
                    owner_id=scene.id,
                    asset_type="image",
                    view_type="wide",
                    asset_category="preview",
                    file_path=file_path,
                    file_url=file_url,
                    prompt_used=pub.prompt,
                    status="completed",
                    is_current=True,
                    version=1,
                    created_at=now,
                    updated_at=now
                )
                session.add(asset)
        
        # 更新使用次数
        pub.usage_count = (pub.usage_count or 0) + 1
        
        session.commit()
        
        return PublicLibraryOperationResponse(
            success=True,
            message=f"已从公共库导入场景 '{pub.name}' (序号: {scene_number})",
            new_id=scene.id
        )
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"导入失败: {str(e)}")
    finally:
        session.close()


@router.post("/{project_id}/scenes/{scene_id}/publish", response_model=PublicLibraryOperationResponse, summary="发布场景到公共库")
async def publish_scene_to_public(
    project_id: str = Path(..., description="项目 UUID"),
    scene_id: int = Path(..., description="场景 ID"),
    request: PublishToPublicRequest = ...,
):
    """
    将项目场景发布到公共库
    
    - **project_id**: 项目 UUID
    - **scene_id**: 场景 ID
    - **tags**: 标签（逗号分隔）
    """
    session = get_db_session()
    
    try:
        # 验证项目
        if not set_project_context(project_id):
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        db_id = get_current_db_id()
        
        # 获取场景信息
        scene = session.query(Scene).filter(
            Scene.id == scene_id,
            Scene.project_id == db_id
        ).first()
        
        if not scene:
            raise HTTPException(status_code=404, detail=f"未找到ID为 {scene_id} 的场景")
        
        # 处理标签
        tags_list = [t.strip() for t in request.tags.split(",") if t.strip()] if request.tags else []
        
        now = now_datetime()
        
        # 查询场景的当前图片
        preview_image_path = None
        # 兼容 'wide' 和 'main' 两种 view_type
        asset = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'scene',
            ProjectAsset.owner_id == scene_id,
            ProjectAsset.asset_type == 'image',
            ProjectAsset.view_type.in_(['wide', 'main']),
            ProjectAsset.status == 'completed'
        ).order_by(ProjectAsset.updated_at.desc()).first()
        
        if asset:
            # 优先使用远程 URL，否则使用本地路径
            preview_image_path = asset.file_url or asset.file_path
        
        # 创建公共场景
        pub_scene = PublicScene(
            name=scene.name,
            location=scene.location,
            time_of_day=scene.time_of_day,
            weather=scene.weather,
            atmosphere=scene.atmosphere,
            description=scene.description,
            prompt=scene.prompt,
            preview_image_path=preview_image_path,  # 复制场景图片路径
            source_project_id=db_id,
            source_scene_id=scene_id,
            is_public=True,
            created_at=now,
            updated_at=now
        )
        pub_scene.tags = tags_list
        
        session.add(pub_scene)
        session.commit()
        
        return PublicLibraryOperationResponse(
            success=True,
            message=f"场景 '{scene.name}' 已发布到公共库",
            new_id=pub_scene.id
        )
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"发布失败: {str(e)}")
    finally:
        session.close()

