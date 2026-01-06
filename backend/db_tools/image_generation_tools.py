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

重构说明:
- 所有工具内部调用 ImageGenerationService
- 消除了与 API 层的重复代码
"""

import json
from typing import Optional

from langchain_core.tools import tool

from .base_tools import (
    get_db_session, get_current_project_id,
    ProjectAsset
)


def _get_image_service():
    """延迟导入并获取 ImageGenerationService"""
    from backend.services.image_service import get_image_service
    return get_image_service()


# ============================================================================
#                              角色图像生成
# ============================================================================

@tool
def generate_character_image(
    character_id: int,
    prompt: str = "",
    view_type: str = "front",
    model: str = "seedream-4.5",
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
        model: 模型 - seedream-4.5(风格一致性强) / seedream-4.0(速度快)
        size: 尺寸 - 2K / 4K
        aspect_ratio: 宽高比 - 3:4(头像) / 9:16(全身) / 1:1(方形)
        sync: 是否同步执行（True=等待生成完成，False=异步后台生成）
        
    Returns:
        JSON 格式结果: {"success": true, "asset_id": "...", "task_id": "...", ...}
    """
    service = _get_image_service()
    result = service.generate_single(
        entity_type="character",
        entity_id=character_id,
        prompt=prompt,
        view_type=view_type,
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
        sync=sync,
        project_id=get_current_project_id() or "",
    )
    
    # 添加友好消息
    if result.get("success"):
        entity_info = service._get_entity_info("character", character_id)
        name = entity_info.get("name", f"角色#{character_id}") if entity_info else f"角色#{character_id}"
        if sync:
            result["message"] = f"✅ 角色「{name}」的图片已生成！"
        else:
            result["message"] = f"⏳ 角色「{name}」的图片生成任务已创建，正在后台处理"
        result["character_name"] = name
    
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
    model: str = "seedream-4.5",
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
        model: 模型 - seedream-4.5 / seedream-4.0
        size: 尺寸 - 2K / 4K
        aspect_ratio: 宽高比 - 16:9(横屏) / 9:16(竖屏) / 4:3
        sync: 是否同步执行
        
    Returns:
        JSON 格式结果
    """
    service = _get_image_service()
    result = service.generate_single(
        entity_type="scene",
        entity_id=scene_id,
        prompt=prompt,
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
        sync=sync,
        project_id=get_current_project_id() or "",
        extra_params={
            "time_of_day": time_of_day,
            "weather": weather,
        },
    )
    
    # 添加友好消息
    if result.get("success"):
        entity_info = service._get_entity_info("scene", scene_id)
        name = entity_info.get("name", f"场景#{scene_id}") if entity_info else f"场景#{scene_id}"
        if sync:
            result["message"] = f"✅ 场景「{name}」的图片已生成！"
        else:
            result["message"] = f"⏳ 场景「{name}」的图片生成任务已创建，正在后台处理"
        result["scene_name"] = name
    
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
#                              分镜图像生成
# ============================================================================

@tool
def generate_shot_image(
    shot_id: int,
    prompt: str = "",
    camera_angle: str = "",
    model: str = "seedream-4.5",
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
        model: 模型 - seedream-4.5 / seedream-4.0
        size: 尺寸 - 2K / 4K
        aspect_ratio: 宽高比 - 16:9(电影) / 4:3 / 1:1
        sync: 是否同步执行
        
    Returns:
        JSON 格式结果
    """
    service = _get_image_service()
    result = service.generate_single(
        entity_type="shot",
        entity_id=shot_id,
        prompt=prompt,
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
        sync=sync,
        project_id=get_current_project_id() or "",
        extra_params={"camera_angle": camera_angle},
    )
    
    # 添加友好消息
    if result.get("success"):
        entity_info = service._get_entity_info("shot", shot_id)
        shot_number = entity_info.get("name", shot_id) if entity_info else shot_id
        shot_label = f"分镜 #{shot_number}"
        if sync:
            result["message"] = f"✅ {shot_label} 的图片已生成！"
        else:
            result["message"] = f"⏳ {shot_label} 的图片生成任务已创建，正在后台处理"
    
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
#                              道具图像生成
# ============================================================================

@tool
def generate_prop_image(
    prop_id: int,
    prompt: str = "",
    view_type: str = "front",
    model: str = "seedream-4.5",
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
        model: 模型 - seedream-4.5 / seedream-4.0
        size: 尺寸 - 2K / 4K
        aspect_ratio: 宽高比 - 1:1(方形) / 4:3
        sync: 是否同步执行
        
    Returns:
        JSON 格式结果
    """
    service = _get_image_service()
    result = service.generate_single(
        entity_type="prop",
        entity_id=prop_id,
        prompt=prompt,
        view_type=view_type,
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
        sync=sync,
        project_id=get_current_project_id() or "",
    )
    
    # 添加友好消息
    if result.get("success"):
        entity_info = service._get_entity_info("prop", prop_id)
        name = entity_info.get("name", f"道具#{prop_id}") if entity_info else f"道具#{prop_id}"
        if sync:
            result["message"] = f"✅ 道具「{name}」的图片已生成！"
        else:
            result["message"] = f"⏳ 道具「{name}」的图片生成任务已创建，正在后台处理"
        result["prop_name"] = name
    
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
            "completed": "✅",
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
        use_model = model if model else (old_asset.model_id or "seedream-4.5")
        view_type = old_asset.view_type or "front"
        
        # 标记旧版本为非当前
        old_asset.is_current = False
        session.commit()
    finally:
        session.close()
    
    # 使用 Service 创建新的生成任务
    service = _get_image_service()
    result = service.generate_single(
        entity_type=entity_type,
        entity_id=entity_id,
        prompt=prompt,
        view_type=view_type,
        model=use_model,
        sync=sync,
        project_id=get_current_project_id() or "",
    )
    
    if result.get("success"):
        if sync:
            result["message"] = "✅ 图片已重新生成！"
        else:
            result["message"] = "⏳ 重新生成任务已创建，正在后台处理"
        result["old_asset_id"] = asset_id
    
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
#                              批量生成工具
# ============================================================================

@tool
def batch_generate_character_images(
    character_ids: str = "",
    view_type: str = "front",
    model: str = "seedream-4.5",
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
    service = _get_image_service()
    
    # 解析 ID 列表
    ids = None
    if character_ids:
        ids = [int(x.strip()) for x in character_ids.split(",") if x.strip().isdigit()]
    
    result = service.generate_batch(
        entity_type="character",
        entity_ids=ids,
        pending_only=pending_only,
        view_type=view_type,
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
        project_id=get_current_project_id() or "",
    )
    
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def batch_generate_scene_images(
    scene_ids: str = "",
    model: str = "seedream-4.5",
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
    service = _get_image_service()
    
    ids = None
    if scene_ids:
        ids = [int(x.strip()) for x in scene_ids.split(",") if x.strip().isdigit()]
    
    result = service.generate_batch(
        entity_type="scene",
        entity_ids=ids,
        pending_only=pending_only,
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
        project_id=get_current_project_id() or "",
    )
    
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def batch_generate_shot_images(
    shot_ids: str = "",
    model: str = "seedream-4.5",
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
    service = _get_image_service()
    
    ids = None
    if shot_ids:
        ids = [int(x.strip()) for x in shot_ids.split(",") if x.strip().isdigit()]
    
    result = service.generate_batch(
        entity_type="shot",
        entity_ids=ids,
        pending_only=pending_only,
        model=model,
        size=size,
        aspect_ratio=aspect_ratio,
        project_id=get_current_project_id() or "",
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
    "IMAGE_GENERATION_TOOLS",
]
