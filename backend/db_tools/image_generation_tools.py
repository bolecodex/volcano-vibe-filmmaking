# -*- coding: utf-8 -*-
"""
🎨 图像生成工具

为 Agent 提供角色、场景、分镜、道具的图像生成能力。

工具列表:
- generate_character_image: 生成角色图片
- generate_scene_image: 生成场景图片
- generate_shot_image: 生成分镜图片
- generate_prop_image: 生成道具图片
- get_entity_image_status: 获取实体的图片状态
- regenerate_image: 重新生成图片
- batch_generate_character_images: 批量生成角色图
- batch_generate_scene_images: 批量生成场景图
- batch_generate_shot_images: 批量生成分镜图
- batch_generate_prop_images: 批量生成道具图

重构说明 (2024-01):
- 所有工具统一使用 MediaGenerationService
- 与 API 层使用相同的生成服务，消除代码重复
- 保持工具接口向后兼容
"""

import json
from typing import Optional, Dict, Any, List

from langchain_core.tools import tool
from sqlalchemy import and_, exists

from .base_tools import (
    get_db_session, get_current_project_id, get_current_db_id,
    ProjectAsset, set_project_context
)
from backend.models.project_db import Character, Scene, Shot, Prop


# ============================================================================
#                              配置与辅助函数
# ============================================================================

# 实体类型配置
ENTITY_CONFIG = {
    "character": {
        "model_class": Character,
        "asset_category": "portrait",
        "default_view_type": "front",
        "default_aspect_ratio": "3:4",
        "name_field": "name",
        "prompt_field": "prompt",
        "description_fields": ["appearance"],
    },
    "scene": {
        "model_class": Scene,
        "asset_category": "background",
        "default_view_type": "wide",
        "default_aspect_ratio": "16:9",
        "name_field": "name",
        "prompt_field": "prompt",
        "description_fields": ["description"],
    },
    "shot": {
        "model_class": Shot,
        "asset_category": "keyframe",
        "default_view_type": "wide",
        "default_aspect_ratio": "16:9",
        "name_field": "shot_number",
        "prompt_field": "image_prompt",
        "description_fields": ["action_description"],
    },
    "prop": {
        "model_class": Prop,
        "asset_category": "item",
        "default_view_type": "front",
        "default_aspect_ratio": "1:1",
        "name_field": "name",
        "prompt_field": "prompt",
        "description_fields": ["description"],
    },
}

# 视角提示词映射
VIEW_TYPE_PROMPTS = {
    # 角色视角
    "front": "portrait, upper body, face focus, looking at viewer",
    "side": "side view, profile, looking away",
    "back": "from behind, back view",
    "full_body": "full body, standing, dynamic pose",
    # 道具视角
    "detail": "close-up, detailed",
    # 场景角度
    "wide": "wide shot, panoramic view",
    "main": "wide shot, panoramic view",
    "left_view": "from left side view, slight left angle perspective",
    "right_view": "from right side view, slight right angle perspective",
    "top_view": "elevated aerial top-down view, bird's eye perspective",
    "depth_focus": "enhanced depth of field, shallow focus on foreground with bokeh background blur",
}


def _get_media_service():
    """获取媒体生成服务"""
    from backend.services.media import get_media_service
    return get_media_service()


def _get_entity_info(entity_type: str, entity_id: int) -> Optional[Dict[str, Any]]:
    """获取实体信息"""
    config = ENTITY_CONFIG.get(entity_type)
    if not config:
        return None
    
    session = get_db_session()
    try:
        model_class = config["model_class"]
        entity = session.query(model_class).filter(model_class.id == entity_id).first()
        if not entity:
            return None
        
        # 提取通用字段
        info = {"id": entity.id}
        
        # 名称字段
        name_field = config["name_field"]
        info["name"] = getattr(entity, name_field, "")
        
        # 提示词字段
        prompt_field = config["prompt_field"]
        info["prompt"] = getattr(entity, prompt_field, "") or ""
        
        # 描述字段
        for field in config.get("description_fields", []):
            info[field] = getattr(entity, field, "") or ""
        
        # 特殊字段
        if entity_type == "character":
            info["appearance"] = getattr(entity, "appearance", "") or ""
        elif entity_type == "scene":
            info["time_of_day"] = getattr(entity, "time_of_day", "") or ""
            info["weather"] = getattr(entity, "weather", "") or ""
        elif entity_type == "shot":
            info["camera_angle"] = getattr(entity, "camera_angle", "") or ""
            info["action_description"] = getattr(entity, "action_description", "") or ""
        
        return info
    finally:
        session.close()


def _build_prompt(
    entity_type: str,
    entity_info: Dict[str, Any],
    user_prompt: str,
    view_type: str,
    extra_params: Dict[str, Any],
) -> str:
    """
    构建完整提示词
    
    优先级: 用户提供 > 实体 prompt 字段 > 自动构建
    """
    # 1. 用户提供的 prompt 优先
    if user_prompt:
        full_prompt = user_prompt
    else:
        # 2. 使用实体的 prompt 字段
        full_prompt = entity_info.get("prompt", "")
        
        if not full_prompt:
            # 3. 自动构建
            full_prompt = _auto_build_prompt(entity_type, entity_info, view_type)
    
    # 追加额外参数
    if entity_type == "character":
        style_prompt = extra_params.get("style_prompt", "")
        if style_prompt:
            full_prompt = f"{full_prompt}, {style_prompt}"
    
    elif entity_type == "scene":
        time_of_day = extra_params.get("time_of_day", "")
        weather = extra_params.get("weather", "")
        if time_of_day:
            full_prompt = f"{full_prompt}, {time_of_day} time"
        if weather:
            full_prompt = f"{full_prompt}, {weather} weather"
    
    elif entity_type == "shot":
        camera_angle = extra_params.get("camera_angle", "")
        if camera_angle:
            full_prompt = f"{full_prompt}, {camera_angle} shot"
        elif entity_info.get("camera_angle"):
            full_prompt = f"{full_prompt}, {entity_info['camera_angle']} shot"
    
    return full_prompt


def _auto_build_prompt(
    entity_type: str,
    entity_info: Dict[str, Any],
    view_type: str,
) -> str:
    """根据实体类型自动构建提示词"""
    parts = ["masterpiece, best quality, highly detailed"]
    
    if entity_type == "character":
        if entity_info.get("appearance"):
            parts.append(entity_info["appearance"])
        if entity_info.get("name"):
            parts.append(f"character: {entity_info['name']}")
        # 添加视角提示
        view_prompt = VIEW_TYPE_PROMPTS.get(view_type, VIEW_TYPE_PROMPTS["front"])
        parts.append(view_prompt)
    
    elif entity_type == "scene":
        parts.append("background art")
        if entity_info.get("name"):
            parts.append(entity_info["name"])
        if entity_info.get("description"):
            parts.append(entity_info["description"])
    
    elif entity_type == "shot":
        parts = ["A cinematic shot, masterpiece, best quality"]
        if entity_info.get("action_description"):
            parts.append(entity_info["action_description"])
    
    elif entity_type == "prop":
        parts.append("item, object")
        if entity_info.get("name"):
            parts.append(entity_info["name"])
        if entity_info.get("description"):
            parts.append(entity_info["description"])
        view_prompt = VIEW_TYPE_PROMPTS.get(view_type, "front view")
        parts.append(view_prompt)
        parts.append("white background, simple background")
    
    return ", ".join(parts)


def _get_entity_display_name(entity_type: str) -> str:
    """获取实体类型显示名称"""
    names = {
        "character": "角色",
        "scene": "场景",
        "shot": "分镜",
        "prop": "道具",
    }
    return names.get(entity_type, entity_type)


def _generate_single(
    entity_type: str,
    entity_id: int,
    prompt: str = "",
    view_type: str = "",
    model: str = "seedream-5.0",
    size: str = "2K",
    aspect_ratio: str = "",
    sync: bool = False,
    extra_params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    统一的单实体图片生成（内部函数）
    
    使用 MediaGenerationService 执行生成
    """
    from backend.services.media import (
        MediaGenerationRequest,
        GenerationMode,
        ExecutionMode,
    )
    
    config = ENTITY_CONFIG.get(entity_type)
    if not config:
        return {"success": False, "error": f"不支持的实体类型: {entity_type}"}
    
    project_id = get_current_project_id() or ""
    db_id = get_current_db_id()
    if not db_id:
        return {"success": False, "error": "未设置项目上下文"}
    
    # 使用默认值
    if not view_type:
        view_type = config["default_view_type"]
    if not aspect_ratio:
        aspect_ratio = config["default_aspect_ratio"]
    
    extra_params = extra_params or {}
    
    # 获取实体信息并构建提示词
    entity_info = _get_entity_info(entity_type, entity_id)
    if not entity_info:
        return {"success": False, "error": f"未找到 {entity_type} ID:{entity_id}"}
    
    # 构建完整提示词
    full_prompt = _build_prompt(
        entity_type=entity_type,
        entity_info=entity_info,
        user_prompt=prompt,
        view_type=view_type,
        extra_params=extra_params,
    )
    
    # 构建 MediaGenerationRequest
    request = MediaGenerationRequest(
        prompt=full_prompt,
        model=model,
        mode=GenerationMode.TEXT_TO_IMAGE,
        aspect_ratio=aspect_ratio,
        size=size,
        execution_mode=ExecutionMode.SYNC if sync else ExecutionMode.QUEUE,
        project_id=project_id,
        entity_type=entity_type,
        entity_id=entity_id,
        extra_params={
            "view_type": view_type,
            "priority": extra_params.get("priority", 5),
            **{k: v for k, v in extra_params.items() if k not in ["priority", "view_type"]},
        },
    )
    
    # 调用 MediaGenerationService
    service = _get_media_service()
    result = service.generate(request)
    
    # 转换结果格式（保持向后兼容）
    if result.success:
        response = {
            "success": True,
            "task_id": result.task_id,
            "status": result.status,
        }
        
        # 同步模式下返回更多信息
        if sync and result.assets:
            response["urls"] = [asset.url for asset in result.assets if asset.url]
            response["files"] = [asset.local_path for asset in result.assets if asset.local_path]
            response["asset_id"] = result.assets[0].id if result.assets else ""
        
        # 添加友好消息
        name = entity_info.get("name", f"{entity_type}#{entity_id}")
        display_name = _get_entity_display_name(entity_type)
        if sync:
            response["message"] = f"[OK] {display_name}「{name}」的图片已生成！"
        else:
            response["message"] = f"⏳ {display_name}「{name}」的图片生成任务已创建，正在后台处理"
        
        return response
    else:
        return {
            "success": False,
            "error": result.error_message or "生成失败",
            "error_code": result.error_code,
        }


def _generate_batch(
    entity_type: str,
    entity_ids: Optional[List[int]] = None,
    pending_only: bool = True,
    view_type: str = "",
    model: str = "seedream-5.0",
    size: str = "2K",
    aspect_ratio: str = "",
    priority: int = 5,
    max_count: int = 500,
) -> Dict[str, Any]:
    """
    统一的批量图片生成（内部函数）
    
    使用 MediaGenerationService 执行生成
    """
    import uuid
    from backend.services.media import (
        MediaGenerationRequest,
        GenerationMode,
        ExecutionMode,
    )
    
    config = ENTITY_CONFIG.get(entity_type)
    if not config:
        return {"success": False, "error": f"不支持的实体类型: {entity_type}"}
    
    project_id = get_current_project_id() or ""
    db_id = get_current_db_id()
    if not db_id:
        return {"success": False, "error": "未设置项目上下文"}
    
    # 使用默认值
    if not view_type:
        view_type = config["default_view_type"]
    if not aspect_ratio:
        aspect_ratio = config["default_aspect_ratio"]
    
    # 查询待生成的实体
    session = get_db_session()
    try:
        model_class = config["model_class"]
        query = session.query(model_class).filter(model_class.is_visible == True)
        
        # 按项目 ID 筛选
        if entity_type == "shot":
            # Shot 没有直接的 project_id，需要通过 Scene 关联
            query = query.join(Scene, Shot.scene_id == Scene.id).filter(Scene.project_id == db_id)
        else:
            query = query.filter(model_class.project_id == db_id)
        
        # 按 ID 筛选
        if entity_ids:
            query = query.filter(model_class.id.in_(entity_ids))
        
        # 排除已有 completed 素材的实体
        if pending_only:
            completed_exists = exists().where(
                and_(
                    ProjectAsset.owner_type == entity_type,
                    ProjectAsset.owner_id == model_class.id,
                    ProjectAsset.asset_type == 'image',
                    ProjectAsset.view_type == view_type,
                    ProjectAsset.status == 'completed',
                    ProjectAsset.is_current == True
                )
            )
            query = query.filter(~completed_exists)
        
        # 排序和限制
        if entity_type == "shot":
            query = query.order_by(model_class.scene_id, model_class.shot_number)
        else:
            query = query.order_by(model_class.id)
        
        entities = query.limit(max_count).all()
        
        if not entities:
            display_name = _get_entity_display_name(entity_type)
            return {
                "success": True,
                "batch_id": "",
                "total_count": 0,
                "task_ids": [],
                "message": f"没有需要生成的{display_name}"
            }
        
        # 为每个实体创建生成任务
        batch_id = str(uuid.uuid4())[:8]
        task_ids = []
        service = _get_media_service()
        
        for entity in entities:
            # 获取实体信息
            entity_info = {
                "id": entity.id,
                "name": getattr(entity, config["name_field"], ""),
                "prompt": getattr(entity, config["prompt_field"], "") or "",
            }
            for field in config.get("description_fields", []):
                entity_info[field] = getattr(entity, field, "") or ""
            
            # 构建提示词
            full_prompt = _build_prompt(
                entity_type=entity_type,
                entity_info=entity_info,
                user_prompt="",
                view_type=view_type,
                extra_params={},
            )
            
            # 构建请求
            request = MediaGenerationRequest(
                prompt=full_prompt,
                model=model,
                mode=GenerationMode.TEXT_TO_IMAGE,
                aspect_ratio=aspect_ratio,
                size=size,
                execution_mode=ExecutionMode.QUEUE,  # 批量总是异步
                project_id=project_id,
                entity_type=entity_type,
                entity_id=entity.id,
                extra_params={
                    "view_type": view_type,
                    "priority": priority,
                    "batch_id": batch_id,
                },
            )
            
            # 调用服务
            result = service.generate(request)
            
            if result.success and result.task_id:
                task_ids.append(result.task_id)
        
        display_name = _get_entity_display_name(entity_type)
        return {
            "success": True,
            "batch_id": batch_id,
            "total_count": len(task_ids),
            "task_ids": task_ids,
            "message": f"已创建 {len(task_ids)} 个{display_name}图片生成任务",
        }
    
    finally:
        session.close()


# ============================================================================
#                              角色图像生成
# ============================================================================

@tool
def generate_character_image(
    character_id: int,
    prompt: str = "",
    view_type: str = "front",
    model: str = "seedream-5.0",
    size: str = "2K",
    aspect_ratio: str = "3:4",
    sync: bool = False,
) -> str:
    """
    为角色生成图片
    
    如果不提供 prompt，会自动使用角色的 prompt 字段或根据角色属性生成。
    
    Args:
        character_id: 角色 ID
        prompt: 生成提示词（可选，留空则自动生成）
        view_type: 视角类型 - front(正面)/side(侧面)/back(背面)/full_body(全身)
        model: 模型 - seedream-5.0(质量更高) / seedream-4.5(风格一致性强) / seedream-4.0(速度快)
        size: 尺寸 - 2K / 4K
        aspect_ratio: 宽高比 - 3:4(头像) / 9:16(全身) / 1:1(方形)
        sync: 是否同步执行（True=等待生成完成，False=异步后台生成）
        
    Returns:
        JSON 格式结果: {"success": true, "task_id": "...", ...}
    """
    result = _generate_single(
        entity_type="character",
        entity_id=character_id,
        prompt=prompt,
        view_type=view_type,
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
        sync=sync,
    )
    
    if result.get("success"):
        result["character_id"] = character_id
    
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
#                              场景图像生成
# ============================================================================

@tool
def generate_scene_image(
    scene_id: int,
    prompt: str = "",
    time_of_day: str = "",
    weather: str = "",
    model: str = "seedream-5.0",
    size: str = "2K",
    aspect_ratio: str = "16:9",
    sync: bool = False,
) -> str:
    """
    为场景生成图片
    
    如果不提供 prompt，会自动使用场景的 prompt 字段或根据场景属性生成。
    
    Args:
        scene_id: 场景 ID
        prompt: 生成提示词（可选，留空则自动生成）
        time_of_day: 时间 - day/night/sunset/dawn（可选，会追加到提示词）
        weather: 天气 - sunny/rainy/cloudy/snowy（可选，会追加到提示词）
        model: 模型 - seedream-5.0 / seedream-4.5 / seedream-4.0
        size: 尺寸 - 2K / 4K
        aspect_ratio: 宽高比 - 16:9(横屏) / 9:16(竖屏) / 4:3
        sync: 是否同步执行
        
    Returns:
        JSON 格式结果
    """
    result = _generate_single(
        entity_type="scene",
        entity_id=scene_id,
        prompt=prompt,
        view_type="wide",
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
        sync=sync,
        extra_params={
            "time_of_day": time_of_day,
            "weather": weather,
        },
    )
    
    if result.get("success"):
        result["scene_id"] = scene_id
    
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
#                              分镜图像生成
# ============================================================================

@tool
def generate_shot_image(
    shot_id: int,
    prompt: str = "",
    camera_angle: str = "",
    model: str = "seedream-5.0",
    size: str = "2K",
    aspect_ratio: str = "16:9",
    sync: bool = False,
) -> str:
    """
    为分镜生成图片
    
    如果不提供 prompt，会自动使用分镜的 image_prompt 或 action_description。
    
    Args:
        shot_id: 分镜 ID
        prompt: 生成提示词（可选，留空则自动生成）
        camera_angle: 镜头角度（可选，会追加到提示词）
        model: 模型 - seedream-5.0 / seedream-4.5 / seedream-4.0
        size: 尺寸 - 2K / 4K
        aspect_ratio: 宽高比 - 16:9(电影) / 4:3 / 1:1
        sync: 是否同步执行
        
    Returns:
        JSON 格式结果
    """
    result = _generate_single(
        entity_type="shot",
        entity_id=shot_id,
        prompt=prompt,
        view_type="wide",
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
        sync=sync,
        extra_params={"camera_angle": camera_angle},
    )
    
    if result.get("success"):
        result["shot_id"] = shot_id
    
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
#                              道具图像生成
# ============================================================================

@tool
def generate_prop_image(
    prop_id: int,
    prompt: str = "",
    view_type: str = "front",
    model: str = "seedream-5.0",
    size: str = "2K",
    aspect_ratio: str = "1:1",
    sync: bool = False,
) -> str:
    """
    为道具生成图片
    
    如果不提供 prompt，会自动使用道具的 prompt 字段或根据道具属性生成。
    
    Args:
        prop_id: 道具 ID
        prompt: 生成提示词（可选，留空则自动生成）
        view_type: 视角类型 - front(正面)/side(侧面)/detail(细节)
        model: 模型 - seedream-5.0 / seedream-4.5 / seedream-4.0
        size: 尺寸 - 2K / 4K
        aspect_ratio: 宽高比 - 1:1(方形) / 4:3
        sync: 是否同步执行
        
    Returns:
        JSON 格式结果
    """
    result = _generate_single(
        entity_type="prop",
        entity_id=prop_id,
        prompt=prompt,
        view_type=view_type,
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
        sync=sync,
    )
    
    if result.get("success"):
        result["prop_id"] = prop_id
    
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
#                              辅助工具
# ============================================================================

@tool
def get_entity_image_status(
    entity_type: str,
    entity_id: int,
) -> str:
    """
    获取实体的图片状态
    
    Args:
        entity_type: 实体类型 - character/scene/shot/prop
        entity_id: 实体 ID
        
    Returns:
        实体的图片状态列表
    """
    if entity_type not in ("character", "scene", "shot", "prop"):
        return json.dumps({
            "success": False,
            "error": f"不支持的实体类型: {entity_type}"
        }, ensure_ascii=False)
    
    session = get_db_session()
    try:
        # 查询该实体的所有图片素材
        assets = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == entity_type,
            ProjectAsset.owner_id == entity_id,
            ProjectAsset.asset_type == "image",
            ProjectAsset.is_current == True
        ).order_by(ProjectAsset.created_at.desc()).all()
        
        status_emoji = {
            "pending": "⏸",
            "generating": "⏳",
            "running": "⏳",
            "completed": "[OK]",
            "failed": "❌"
        }
        
        images = []
        for asset in assets:
            images.append({
                "asset_id": asset.id,
                "view_type": asset.view_type,
                "status": asset.status,
                "status_display": f"{status_emoji.get(asset.status, '❓')} {asset.status}",
                "file_url": asset.file_url,
                "file_path": asset.file_path,
                "prompt_used": asset.prompt_used[:50] + "..." if asset.prompt_used and len(asset.prompt_used) > 50 else asset.prompt_used,
                "created_at": asset.created_at.isoformat() if asset.created_at else None,
            })
        
        # 统计各状态数量
        status_counts = {}
        for img in images:
            status = img["status"]
            status_counts[status] = status_counts.get(status, 0) + 1
        
        return json.dumps({
            "success": True,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "total_images": len(images),
            "status_counts": status_counts,
            "images": images,
        }, ensure_ascii=False, indent=2)
    finally:
        session.close()


@tool
def regenerate_image(
    asset_id: str,
    new_prompt: str = "",
    model: str = "",
    sync: bool = False,
) -> str:
    """
    重新生成图片
    
    基于现有素材创建新版本并重新生成。
    
    Args:
        asset_id: 素材 ID
        new_prompt: 新的提示词（可选，留空则使用原提示词）
        model: 模型（可选，留空则使用原模型）
        sync: 是否同步执行
        
    Returns:
        JSON 格式结果
    """
    from backend.services.media import (
        MediaGenerationRequest,
        GenerationMode,
        ExecutionMode,
    )
    
    session = get_db_session()
    try:
        # 获取原素材信息
        old_asset = session.query(ProjectAsset).filter(
            ProjectAsset.id == asset_id
        ).first()
        
        if not old_asset:
            return json.dumps({
                "success": False,
                "error": f"未找到 ID 为 {asset_id} 的素材"
            }, ensure_ascii=False)
        
        # 获取参数
        entity_type = old_asset.owner_type
        entity_id = old_asset.owner_id
        prompt = new_prompt if new_prompt else (old_asset.prompt_used or "")
        use_model = model if model else (old_asset.model_id or "seedream-5.0")
        view_type = old_asset.view_type or "front"
        
        # 获取默认宽高比
        config = ENTITY_CONFIG.get(entity_type, {})
        aspect_ratio = config.get("default_aspect_ratio", "1:1")
        
        # 标记旧版本为非当前
        old_asset.is_current = False
        session.commit()
    finally:
        session.close()
    
    # 使用 MediaGenerationService 创建新的生成任务
    project_id = get_current_project_id() or ""
    
    request = MediaGenerationRequest(
        prompt=prompt,
        model=use_model,
        mode=GenerationMode.TEXT_TO_IMAGE,
        aspect_ratio=aspect_ratio,
        execution_mode=ExecutionMode.SYNC if sync else ExecutionMode.QUEUE,
        project_id=project_id,
        entity_type=entity_type,
        entity_id=entity_id,
        extra_params={"view_type": view_type},
    )
    
    service = _get_media_service()
    result = service.generate(request)
    
    if result.success:
        response = {
            "success": True,
            "task_id": result.task_id,
            "old_asset_id": asset_id,
            "status": result.status,
        }
        
        if sync and result.assets:
            response["urls"] = [asset.url for asset in result.assets if asset.url]
            response["files"] = [asset.local_path for asset in result.assets if asset.local_path]
            response["new_asset_id"] = result.assets[0].id if result.assets else ""
            response["message"] = "[OK] 图片已重新生成！"
        else:
            response["message"] = "⏳ 重新生成任务已创建，正在后台处理"
        
        return json.dumps(response, ensure_ascii=False, indent=2)
    else:
        return json.dumps({
            "success": False,
            "error": result.error_message or "重新生成失败",
        }, ensure_ascii=False, indent=2)


# ============================================================================
#                              批量生成工具
# ============================================================================

@tool
def batch_generate_character_images(
    character_ids: str = "",
    view_type: str = "front",
    model: str = "seedream-5.0",
    size: str = "2K",
    aspect_ratio: str = "3:4",
    pending_only: bool = True,
) -> str:
    """
    批量生成角色图片
    
    Args:
        character_ids: 角色 ID 列表，逗号分隔（留空则生成所有待生成角色）
        view_type: 视角类型
        model: 模型
        size: 尺寸
        aspect_ratio: 宽高比
        pending_only: 是否只生成待生成状态的角色
        
    Returns:
        批次创建结果
    """
    # 解析 ID 列表
    ids = None
    if character_ids:
        ids = [int(x.strip()) for x in character_ids.split(",") if x.strip().isdigit()]
    
    result = _generate_batch(
        entity_type="character",
        entity_ids=ids,
        pending_only=pending_only,
        view_type=view_type,
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
    )
    
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def batch_generate_scene_images(
    scene_ids: str = "",
    model: str = "seedream-5.0",
    size: str = "2K",
    aspect_ratio: str = "16:9",
    pending_only: bool = True,
) -> str:
    """
    批量生成场景图片
    
    Args:
        scene_ids: 场景 ID 列表，逗号分隔（留空则生成所有待生成场景）
        model: 模型
        size: 尺寸
        aspect_ratio: 宽高比
        pending_only: 是否只生成待生成状态的场景
        
    Returns:
        批次创建结果
    """
    ids = None
    if scene_ids:
        ids = [int(x.strip()) for x in scene_ids.split(",") if x.strip().isdigit()]
    
    result = _generate_batch(
        entity_type="scene",
        entity_ids=ids,
        pending_only=pending_only,
        view_type="wide",
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
    )
    
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def batch_generate_shot_images(
    shot_ids: str = "",
    model: str = "seedream-5.0",
    size: str = "2K",
    aspect_ratio: str = "16:9",
    pending_only: bool = True,
) -> str:
    """
    批量生成分镜图片
    
    Args:
        shot_ids: 分镜 ID 列表，逗号分隔（留空则生成所有待生成分镜）
        model: 模型
        size: 尺寸
        aspect_ratio: 宽高比
        pending_only: 是否只生成待生成状态的分镜
        
    Returns:
        批次创建结果
    """
    ids = None
    if shot_ids:
        ids = [int(x.strip()) for x in shot_ids.split(",") if x.strip().isdigit()]
    
    result = _generate_batch(
        entity_type="shot",
        entity_ids=ids,
        pending_only=pending_only,
        view_type="wide",
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
    )
    
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def batch_generate_prop_images(
    prop_ids: str = "",
    view_type: str = "front",
    model: str = "seedream-5.0",
    size: str = "2K",
    aspect_ratio: str = "1:1",
    pending_only: bool = True,
) -> str:
    """
    批量生成道具图片
    
    Args:
        prop_ids: 道具 ID 列表，逗号分隔（留空则生成所有待生成道具）
        view_type: 视角类型
        model: 模型
        size: 尺寸
        aspect_ratio: 宽高比
        pending_only: 是否只生成待生成状态的道具
        
    Returns:
        批次创建结果
    """
    ids = None
    if prop_ids:
        ids = [int(x.strip()) for x in prop_ids.split(",") if x.strip().isdigit()]
    
    result = _generate_batch(
        entity_type="prop",
        entity_ids=ids,
        pending_only=pending_only,
        view_type=view_type,
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
    )
    
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
#                              工具列表导出
# ============================================================================

IMAGE_GENERATION_TOOLS = [
    generate_character_image,
    generate_scene_image,
    generate_shot_image,
    generate_prop_image,
    get_entity_image_status,
    regenerate_image,
    batch_generate_character_images,
    batch_generate_scene_images,
    batch_generate_shot_images,
    batch_generate_prop_images,  # 新增：道具批量生成
]

__all__ = [
    "generate_character_image",
    "generate_scene_image",
    "generate_shot_image",
    "generate_prop_image",
    "get_entity_image_status",
    "regenerate_image",
    "batch_generate_character_images",
    "batch_generate_scene_images",
    "batch_generate_shot_images",
    "batch_generate_prop_images",
    "IMAGE_GENERATION_TOOLS",
]
