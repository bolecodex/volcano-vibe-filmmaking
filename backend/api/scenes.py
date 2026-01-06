# -*- coding: utf-8 -*-
"""
🎬 场景管理 API

提供场景的增删改查接口
遵循 API 开发规范：通过 db_tools 操作数据库
"""

import json
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Query, Path
from pydantic import BaseModel, Field

from backend.db_tools.base_tools import (
    set_project_context,
    get_db_session,
    get_current_db_id,
    Scene,
    now_datetime,
)
from backend.models.project_db import ProjectAsset
from backend.db_tools.scene_tools import (
    create_scene as db_create_scene,
    get_scene as db_get_scene,
    update_scene as db_update_scene,
    delete_scene as db_delete_scene,
    query_scenes as db_query_scenes,
    reorder_scenes as db_reorder_scenes,
)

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
    thumbnail_url: Optional[str] = None
    shot_count: int = 0
    is_visible: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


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


# ========== 工具函数 ==========

def scene_to_response(scene: Scene, session=None) -> SceneResponse:
    """将 ORM 模型转换为响应模型
    
    Args:
        scene: 场景 ORM 对象
        session: 可选的数据库会话，用于查询关联的图片资源
    """
    image_path: Optional[str] = None
    image_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    
    # 从 ProjectAsset 表查询场景的当前图片
    if session:
        try:
            asset = session.query(ProjectAsset).filter(
                ProjectAsset.owner_type == 'scene',
                ProjectAsset.owner_id == scene.id,
                ProjectAsset.asset_type == 'image',
                ProjectAsset.is_current == True,
                ProjectAsset.status == 'completed'
            ).order_by(ProjectAsset.updated_at.desc()).first()
            
            if asset:
                image_path = asset.file_path
                image_url = asset.file_url
                
                # 处理缩略图 URL
                if asset.thumbnail_path:
                    # 将本地路径转换为静态资源 URL
                    # 假设 file_path 也是类似的结构，转换逻辑由前端或本函数处理
                    # 这里的转换逻辑需要与 image_url 保持一致
                    # 简单的做法是：如果有 image_url，通常缩略图在同一目录下
                    if image_url:
                        import os
                        base_url = os.path.dirname(image_url)
                        thumb_filename = os.path.basename(asset.thumbnail_path)
                        thumbnail_url = f"{base_url}/{thumb_filename}"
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
        thumbnail_url=thumbnail_url,
        shot_count=len(scene.shots) if scene.shots else 0,
        is_visible=scene.is_visible if scene.is_visible is not None else True,
        created_at=scene.created_at.isoformat() if scene.created_at else None,
        updated_at=scene.updated_at.isoformat() if scene.updated_at else None,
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
    
    success = result.startswith("✅")
    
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
    
    success = result.startswith("✅")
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
    
    success = result.startswith("✅")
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
    
    success = result.startswith("✅")
    return OperationResponse(
        success=success,
        message=result,
    )

