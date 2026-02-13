# -*- coding: utf-8 -*-
"""
[PHOTO] 素材管理工具

素材的创建、查询、状态管理、版本控制
"""

import json
from typing import Optional

from langchain_core.tools import tool

from .base_tools import (
    get_db_session, get_current_db_id,
    now_datetime, generate_uuid,
    ProjectAsset, Character, Prop, Scene, Shot, GenerationModel
)


@tool
def create_asset(
    owner_type: str,
    owner_id: int,
    asset_type: str,
    asset_category: str = "",
    view_type: str = "",
    prompt_used: str = "",
    generation_mode: str = "txt2img",
    model_id: str = ""
) -> str:
    """
    创建素材记录（状态为 pending）
    
    Args:
        owner_type: 所属实体类型 character/prop/scene/shot
        owner_id: 所属实体ID
        asset_type: 素材类型 image/video/audio
        asset_category: 素材分类 portrait/full_body/keyframe/dialogue...
        view_type: 视角类型 front/side/back/aerial...
        prompt_used: 生成使用的提示词
        generation_mode: 生成模式 txt2img/img2img/txt2video
        model_id: 使用的模型
        
    Returns:
        创建结果（含素材ID）
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    # 验证 owner_type
    if owner_type not in ("character", "prop", "scene", "shot"):
        return "❌ owner_type 必须是 character/prop/scene/shot"
    
    # 验证 asset_type
    if asset_type not in ("image", "video", "audio"):
        return "❌ asset_type 必须是 image/video/audio"
    
    session = get_db_session()
    
    try:
        # 验证实体存在
        entity_map = {
            "character": Character,
            "prop": Prop,
            "scene": Scene,
            "shot": Shot
        }
        entity_class = entity_map[owner_type]
        entity = session.query(entity_class).filter(entity_class.id == owner_id).first()
        if not entity:
            return f"❌ 未找到 {owner_type} ID:{owner_id}"
        
        # 如果提供了 model_id，确保模型存在（自动注册）
        validated_model_id = None
        if model_id:
            existing_model = session.query(GenerationModel).filter(
                GenerationModel.model_id == model_id
            ).first()
            
            if existing_model:
                validated_model_id = model_id
            else:
                # 自动注册新模型
                new_model = GenerationModel(
                    model_id=model_id,
                    name=model_id,  # 使用 model_id 作为显示名称
                    provider="unknown",  # 默认提供商
                    model_type="txt2img",  # 默认类型
                    is_available=True,
                    created_at=now_datetime(),
                    updated_at=now_datetime()
                )
                session.add(new_model)
                session.flush()  # 确保模型创建成功
                validated_model_id = model_id
        
        asset_id = generate_uuid()
        now = now_datetime()
        
        # 查找当前版本的 asset（用于版本号递增和 parent_id 链接）
        # 兼容 'wide' 和 'main' 作为场景/分镜主图（历史数据可能使用不同值）
        prev_query = session.query(ProjectAsset).filter(
            ProjectAsset.project_id == db_id,
            ProjectAsset.owner_type == owner_type,
            ProjectAsset.owner_id == owner_id,
            ProjectAsset.asset_type == asset_type,
            ProjectAsset.is_current == True
        )
        if view_type:
            if view_type in ("wide", "main"):
                prev_query = prev_query.filter(ProjectAsset.view_type.in_(["wide", "main"]))
            else:
                prev_query = prev_query.filter(ProjectAsset.view_type == view_type)
        prev_asset = prev_query.first()
        
        # 计算新版本号和父版本 ID
        new_version = 1
        parent_id = None
        if prev_asset:
            new_version = (prev_asset.version or 1) + 1
            parent_id = prev_asset.id
        
        # 将同类型的旧 asset 设为非当前（确保同一 view_type 只有一个 is_current=True）
        if prev_asset:
            prev_query.update({"is_current": False})
        
        asset = ProjectAsset(
            id=asset_id,
            project_id=db_id,
            owner_type=owner_type,
            owner_id=owner_id,
            asset_type=asset_type,
            asset_category=asset_category if asset_category else None,
            view_type=view_type if view_type else None,
            prompt_used=prompt_used if prompt_used else None,
            generation_mode=generation_mode,
            model_id=validated_model_id,
            version=new_version,
            is_current=True,
            parent_id=parent_id,
            status="pending",
            created_at=now,
            updated_at=now
        )
        session.add(asset)
        session.commit()
        
        return json.dumps({
            "success": True,
            "asset_id": asset_id,
            "version": new_version,
            "message": f"素材记录创建成功 (v{new_version})，等待生成"
        }, ensure_ascii=False)
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def get_asset(asset_id: str) -> str:
    """
    获取素材详细信息
    
    Args:
        asset_id: 素材ID (UUID)
        
    Returns:
        JSON 格式的素材详情
    """
    session = get_db_session()
    
    try:
        asset = session.query(ProjectAsset).filter(
            ProjectAsset.id == asset_id
        ).first()
        
        if not asset:
            return json.dumps({"success": False, "error": f"未找到ID为 {asset_id} 的素材"}, ensure_ascii=False)
        
        result = {
            "success": True,
            "asset": {
                "id": asset.id,
                "project_id": asset.project_id,
                "owner_type": asset.owner_type,
                "owner_id": asset.owner_id,
                "asset_type": asset.asset_type,
                "asset_category": asset.asset_category,
                "view_type": asset.view_type,
                "file_path": asset.file_path,
                "file_url": asset.file_url,
                "file_format": asset.file_format,
                "file_size": asset.file_size,
                "thumbnail_path": asset.thumbnail_path,
                "width": asset.width,
                "height": asset.height,
                "duration_ms": asset.duration_ms,
                "generation_mode": asset.generation_mode,
                "model_id": asset.model_id,
                "prompt_used": asset.prompt_used,
                "negative_prompt": asset.negative_prompt,
                "generation_params": asset.generation_params,
                "generation_time_ms": asset.generation_time_ms,
                "version": asset.version,
                "is_current": asset.is_current,
                "parent_id": asset.parent_id,
                "status": asset.status,
                "error_message": asset.error_message,
                "created_at": asset.created_at.isoformat() if asset.created_at else None,
                "updated_at": asset.updated_at.isoformat() if asset.updated_at else None,
            }
        }
        
        return json.dumps(result, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def update_asset(
    asset_id: str,
    file_path: Optional[str] = None,
    file_url: Optional[str] = None,
    prompt_used: Optional[str] = None,
    negative_prompt: Optional[str] = None,
    tags: Optional[str] = None
) -> str:
    """
    更新素材信息
    
    Args:
        asset_id: 素材ID
        file_path: 本地文件路径（可选）
        file_url: 远程URL（可选）
        prompt_used: 提示词（可选）
        negative_prompt: 负向提示词（可选）
        tags: 标签，逗号分隔（可选）
        
    Returns:
        更新结果
    """
    session = get_db_session()
    
    try:
        asset = session.query(ProjectAsset).filter(
            ProjectAsset.id == asset_id
        ).first()
        
        if not asset:
            return f"❌ 未找到ID为 {asset_id} 的素材"
        
        updated = False
        
        if file_path is not None:
            asset.file_path = file_path
            updated = True
        if file_url is not None:
            asset.file_url = file_url
            updated = True
        if prompt_used is not None:
            asset.prompt_used = prompt_used
            updated = True
        if negative_prompt is not None:
            asset.negative_prompt = negative_prompt
            updated = True
        if tags is not None:
            asset.tags = [t.strip() for t in tags.split(",") if t.strip()]
            updated = True
        
        if not updated:
            return "[WARN]️ 没有提供要更新的字段"
        
        asset.updated_at = now_datetime()
        session.commit()
        
        return f"[OK] 素材 {asset_id[:8]}... 更新成功"
    except Exception as e:
        session.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        session.close()


@tool
def delete_asset(asset_id: str, confirm: bool = False) -> str:
    """
    删除素材
    
    Args:
        asset_id: 素材ID
        confirm: 确认删除
        
    Returns:
        删除结果
    """
    session = get_db_session()
    
    try:
        asset = session.query(ProjectAsset).filter(
            ProjectAsset.id == asset_id
        ).first()
        
        if not asset:
            return f"❌ 未找到ID为 {asset_id} 的素材"
        
        if not confirm:
            return f"[WARN]️ 确认删除素材 {asset_id[:8]}...？请设置 confirm=True"
        
        session.delete(asset)
        session.commit()
        
        return f"[OK] 素材已删除"
    except Exception as e:
        session.rollback()
        return f"❌ 删除失败: {str(e)}"
    finally:
        session.close()


@tool
def query_assets(
    owner_type: Optional[str] = None,
    owner_id: Optional[int] = None,
    asset_type: Optional[str] = None,
    status: Optional[str] = None,
    current_only: bool = True,
    limit: int = 50
) -> str:
    """
    查询素材列表
    
    Args:
        owner_type: 实体类型筛选
        owner_id: 实体ID筛选
        asset_type: 素材类型筛选 image/video/audio
        status: 状态筛选 pending/generating/completed/failed
        current_only: 是否只返回当前版本
        limit: 返回数量限制
        
    Returns:
        JSON 格式的素材列表
    """
    db_id = get_current_db_id()
    if not db_id:
        return json.dumps({"success": False, "error": "未设置项目上下文"}, ensure_ascii=False)
    
    session = get_db_session()
    
    try:
        query = session.query(ProjectAsset).filter(
            ProjectAsset.project_id == db_id
        )
        
        if owner_type:
            query = query.filter(ProjectAsset.owner_type == owner_type)
        if owner_id:
            query = query.filter(ProjectAsset.owner_id == owner_id)
        if asset_type:
            query = query.filter(ProjectAsset.asset_type == asset_type)
        if status:
            query = query.filter(ProjectAsset.status == status)
        if current_only:
            query = query.filter(ProjectAsset.is_current == True)
        
        query = query.order_by(ProjectAsset.created_at.desc()).limit(limit)
        results = query.all()
        
        assets = []
        for asset in results:
            assets.append({
                "id": asset.id,
                "owner_type": asset.owner_type,
                "owner_id": asset.owner_id,
                "asset_type": asset.asset_type,
                "asset_category": asset.asset_category,
                "view_type": asset.view_type,
                "file_path": asset.file_path,
                "file_url": asset.file_url,
                "file_format": asset.file_format,
                "thumbnail_path": asset.thumbnail_path,
                "width": asset.width,
                "height": asset.height,
                "status": asset.status,
                "version": asset.version,
                "is_current": asset.is_current,
                "model_id": asset.model_id,
                "prompt_used": asset.prompt_used,
                "created_at": asset.created_at.isoformat() if asset.created_at else None,
                "updated_at": asset.updated_at.isoformat() if asset.updated_at else None,
            })
        
        return json.dumps({
            "success": True,
            "total": len(assets),
            "assets": assets
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def get_entity_assets(
    owner_type: str,
    owner_id: int,
    asset_type: Optional[str] = None,
    current_only: bool = True
) -> str:
    """
    获取实体的所有素材
    
    Args:
        owner_type: 实体类型 character/prop/scene/shot
        owner_id: 实体ID
        asset_type: 素材类型筛选 image/video/audio（可选）
        current_only: 是否只返回当前版本
        
    Returns:
        素材列表
    """
    session = get_db_session()
    
    try:
        query = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == owner_type,
            ProjectAsset.owner_id == owner_id
        )
        
        if asset_type:
            query = query.filter(ProjectAsset.asset_type == asset_type)
        if current_only:
            query = query.filter(ProjectAsset.is_current == True)
        
        query = query.order_by(ProjectAsset.asset_type, ProjectAsset.asset_category, ProjectAsset.version.desc())
        results = query.all()
        
        if not results:
            return f"📭 {owner_type} #{owner_id} 暂无素材"
        
        type_emoji = {"image": "[IMG]", "video": "🎬", "audio": "🔊"}
        status_emoji = {"completed": "[OK]", "generating": "⏳", "pending": "⏸", "failed": "❌"}
        
        output = f"📦 素材列表 ({owner_type} #{owner_id})\n"
        output += "=" * 50 + "\n\n"
        
        for asset in results:
            t_emoji = type_emoji.get(asset.asset_type, "📄")
            s_emoji = status_emoji.get(asset.status, "❓")
            output += f"{t_emoji} {s_emoji} [{asset.asset_category or asset.asset_type}]\n"
            output += f"   ID: {asset.id[:8]}... | v{asset.version}\n"
            if asset.view_type:
                output += f"   视角: {asset.view_type}\n"
            if asset.width:
                output += f"   尺寸: {asset.width}x{asset.height}\n"
            if asset.file_path:
                output += f"   路径: {asset.file_path}\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def set_asset_status(
    asset_id: str,
    status: str,
    file_path: str = "",
    file_url: str = "",
    file_format: str = "",
    file_size: int = 0,
    width: int = 0,
    height: int = 0,
    duration_ms: int = 0,
    generation_time_ms: int = 0,
    thumbnail_path: str = "",
    # 多尺寸缩略图 (新版)
    thumbnail_blur: str = "",
    thumbnail_small: str = "",
    thumbnail_medium: str = "",
    thumbnail_large: str = "",
    error_message: str = ""
) -> str:
    """
    更新素材状态（生成完成后调用）
    
    Args:
        asset_id: 素材ID
        status: 新状态 pending/generating/completed/failed
        file_path: 本地文件路径（completed时必填）
        file_url: 远程URL
        file_format: 文件格式 png/jpg/mp4/mp3
        file_size: 文件大小（bytes）
        width: 宽度（图片/视频）
        height: 高度（图片/视频）
        duration_ms: 时长毫秒（视频/音频）
        generation_time_ms: 生成耗时
        thumbnail_path: 缩略图本地路径 (兼容旧版)
        thumbnail_blur: 8x8 blur base64 占位图
        thumbnail_small: 100px 小缩略图路径
        thumbnail_medium: 300px 中缩略图路径
        thumbnail_large: 600px 大缩略图路径
        error_message: 错误信息（failed时填写）
        
    Returns:
        操作结果
    """
    if status not in ("pending", "generating", "generated", "completed", "failed"):
        return "❌ status 必须是 pending/generating/generated/completed/failed"
    
    session = get_db_session()
    
    try:
        asset = session.query(ProjectAsset).filter(
            ProjectAsset.id == asset_id
        ).first()
        
        if not asset:
            return f"❌ 未找到ID为 {asset_id} 的素材"
        
        asset.status = status
        
        if file_path:
            asset.file_path = file_path
        if file_url:
            asset.file_url = file_url
        if file_format:
            asset.file_format = file_format
        if file_size:
            asset.file_size = file_size
        if width:
            asset.width = width
        if height:
            asset.height = height
        if duration_ms:
            asset.duration_ms = duration_ms
        if generation_time_ms:
            asset.generation_time_ms = generation_time_ms
        if thumbnail_path:
            asset.thumbnail_path = thumbnail_path
        # 多尺寸缩略图
        if thumbnail_blur:
            asset.thumbnail_blur = thumbnail_blur
        if thumbnail_small:
            asset.thumbnail_small = thumbnail_small
        if thumbnail_medium:
            asset.thumbnail_medium = thumbnail_medium
        if thumbnail_large:
            asset.thumbnail_large = thumbnail_large
        if error_message:
            asset.error_message = error_message
        
        asset.updated_at = now_datetime()
        session.commit()
        
        status_emoji = {"completed": "[OK]", "generating": "⏳", "generated": "📦", "pending": "⏸", "failed": "❌"}
        return f"{status_emoji.get(status, '')} 素材状态已更新为: {status}"
    except Exception as e:
        session.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        session.close()


@tool
def create_asset_version(
    asset_id: str,
    prompt_used: str = "",
    generation_mode: str = "",
    model_id: str = ""
) -> str:
    """
    基于现有素材创建新版本
    
    Args:
        asset_id: 原素材ID
        prompt_used: 新的提示词
        generation_mode: 生成模式
        model_id: 使用的模型
        
    Returns:
        新版本素材ID
    """
    session = get_db_session()
    
    try:
        old_asset = session.query(ProjectAsset).filter(
            ProjectAsset.id == asset_id
        ).first()
        
        if not old_asset:
            return f"❌ 未找到ID为 {asset_id} 的素材"
        
        # 将旧版本设为非当前
        old_asset.is_current = False
        
        # 如果提供了新的 model_id，确保模型存在（自动注册）
        validated_model_id = old_asset.model_id  # 默认使用旧模型
        if model_id:
            existing_model = session.query(GenerationModel).filter(
                GenerationModel.model_id == model_id
            ).first()
            
            if existing_model:
                validated_model_id = model_id
            else:
                # 自动注册新模型
                new_model = GenerationModel(
                    model_id=model_id,
                    name=model_id,
                    provider="unknown",
                    model_type="txt2img",
                    is_available=True,
                    created_at=now_datetime(),
                    updated_at=now_datetime()
                )
                session.add(new_model)
                session.flush()
                validated_model_id = model_id
        
        new_asset_id = generate_uuid()
        now = now_datetime()
        
        new_asset = ProjectAsset(
            id=new_asset_id,
            project_id=old_asset.project_id,
            owner_type=old_asset.owner_type,
            owner_id=old_asset.owner_id,
            asset_type=old_asset.asset_type,
            asset_category=old_asset.asset_category,
            view_type=old_asset.view_type,
            prompt_used=prompt_used if prompt_used else old_asset.prompt_used,
            negative_prompt=old_asset.negative_prompt,
            generation_mode=generation_mode if generation_mode else old_asset.generation_mode,
            model_id=validated_model_id,
            version=old_asset.version + 1,
            is_current=True,
            parent_id=asset_id,
            status="pending",
            created_at=now,
            updated_at=now
        )
        session.add(new_asset)
        session.commit()
        
        return json.dumps({
            "success": True,
            "new_asset_id": new_asset_id,
            "version": new_asset.version,
            "message": f"已创建新版本 v{new_asset.version}"
        }, ensure_ascii=False)
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def rollback_asset_version(asset_id: str, target_version: int) -> str:
    """
    回滚到历史版本
    
    Args:
        asset_id: 当前素材ID
        target_version: 目标版本号
        
    Returns:
        操作结果
    """
    session = get_db_session()
    
    try:
        current_asset = session.query(ProjectAsset).filter(
            ProjectAsset.id == asset_id
        ).first()
        
        if not current_asset:
            return f"❌ 未找到ID为 {asset_id} 的素材"
        
        # 查找目标版本
        target_asset = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == current_asset.owner_type,
            ProjectAsset.owner_id == current_asset.owner_id,
            ProjectAsset.asset_type == current_asset.asset_type,
            ProjectAsset.asset_category == current_asset.asset_category,
            ProjectAsset.version == target_version
        ).first()
        
        if not target_asset:
            return f"❌ 未找到版本 v{target_version}"
        
        # 将当前版本设为非当前
        current_asset.is_current = False
        # 将目标版本设为当前
        target_asset.is_current = True
        
        session.commit()
        
        return f"[OK] 已回滚到版本 v{target_version} (ID: {target_asset.id[:8]}...)"
    except Exception as e:
        session.rollback()
        return f"❌ 回滚失败: {str(e)}"
    finally:
        session.close()


@tool
def get_asset_versions(
    owner_type: str,
    owner_id: int,
    asset_type: str,
    asset_category: str = ""
) -> str:
    """
    获取素材版本历史
    
    Args:
        owner_type: 实体类型
        owner_id: 实体ID
        asset_type: 素材类型
        asset_category: 素材分类（可选）
        
    Returns:
        版本历史列表
    """
    session = get_db_session()
    
    try:
        query = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == owner_type,
            ProjectAsset.owner_id == owner_id,
            ProjectAsset.asset_type == asset_type
        )
        
        if asset_category:
            query = query.filter(ProjectAsset.asset_category == asset_category)
        
        query = query.order_by(ProjectAsset.version.desc())
        results = query.all()
        
        if not results:
            return "📭 暂无版本历史"
        
        status_emoji = {"completed": "[OK]", "generating": "⏳", "pending": "⏸", "failed": "❌"}
        
        output = f"📜 版本历史 ({owner_type}#{owner_id} - {asset_type})\n"
        output += "=" * 50 + "\n\n"
        
        for asset in results:
            current_tag = " 👈 当前" if asset.is_current else ""
            s_emoji = status_emoji.get(asset.status, "❓")
            output += f"{s_emoji} v{asset.version}{current_tag}\n"
            output += f"   ID: {asset.id[:8]}...\n"
            output += f"   创建: {asset.created_at}\n"
            if asset.file_path:
                output += f"   [FILE] {asset.file_path}\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def get_pending_assets(
    owner_type: Optional[str] = None,
    limit: int = 50
) -> str:
    """
    获取待生成的素材列表
    
    Args:
        owner_type: 实体类型筛选（可选）
        limit: 返回数量限制
        
    Returns:
        待生成素材列表
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        query = session.query(ProjectAsset).filter(
            ProjectAsset.project_id == db_id,
            ProjectAsset.status == "pending",
            ProjectAsset.is_current == True
        )
        
        if owner_type:
            query = query.filter(ProjectAsset.owner_type == owner_type)
        
        query = query.order_by(ProjectAsset.created_at).limit(limit)
        results = query.all()
        
        if not results:
            return "[OK] 没有待生成的素材"
        
        type_emoji = {"image": "[IMG]", "video": "🎬", "audio": "🔊"}
        
        output = f"⏸ 待生成素材 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for asset in results:
            t_emoji = type_emoji.get(asset.asset_type, "📄")
            output += f"{t_emoji} {asset.id[:8]}...\n"
            output += f"   {asset.owner_type}#{asset.owner_id} | {asset.asset_category or asset.asset_type}\n"
            if asset.prompt_used:
                prompt = asset.prompt_used[:50] + '...' if len(asset.prompt_used) > 50 else asset.prompt_used
                output += f"   🎨 {prompt}\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def get_asset_stats() -> str:
    """
    获取素材统计信息
    
    Returns:
        素材统计数据
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        from sqlalchemy import func
        
        # 按类型和状态统计
        stats = session.query(
            ProjectAsset.asset_type,
            ProjectAsset.status,
            func.count(ProjectAsset.id)
        ).filter(
            ProjectAsset.project_id == db_id,
            ProjectAsset.is_current == True
        ).group_by(
            ProjectAsset.asset_type,
            ProjectAsset.status
        ).all()
        
        # 按实体类型统计
        owner_stats = session.query(
            ProjectAsset.owner_type,
            func.count(ProjectAsset.id)
        ).filter(
            ProjectAsset.project_id == db_id,
            ProjectAsset.is_current == True
        ).group_by(ProjectAsset.owner_type).all()
        
        # 整理数据
        type_status_dict = {}
        for asset_type, status, count in stats:
            key = f"{asset_type}_{status}"
            type_status_dict[key] = count
        
        owner_dict = {owner_type: count for owner_type, count in owner_stats}
        
        total = sum(owner_dict.values())
        
        output = "[CHART] 素材统计\n"
        output += "=" * 50 + "\n\n"
        output += f"📦 总素材数: {total}\n\n"
        
        output += "[IMG] 图片素材:\n"
        output += f"   [OK] 已完成: {type_status_dict.get('image_completed', 0)}\n"
        output += f"   ⏳ 生成中: {type_status_dict.get('image_generating', 0)}\n"
        output += f"   ⏸ 待生成: {type_status_dict.get('image_pending', 0)}\n"
        output += f"   ❌ 失败: {type_status_dict.get('image_failed', 0)}\n"
        
        output += "\n🎬 视频素材:\n"
        output += f"   [OK] 已完成: {type_status_dict.get('video_completed', 0)}\n"
        output += f"   ⏳ 生成中: {type_status_dict.get('video_generating', 0)}\n"
        output += f"   ⏸ 待生成: {type_status_dict.get('video_pending', 0)}\n"
        
        output += "\n🔊 音频素材:\n"
        output += f"   [OK] 已完成: {type_status_dict.get('audio_completed', 0)}\n"
        output += f"   ⏸ 待生成: {type_status_dict.get('audio_pending', 0)}\n"
        
        output += "\n📂 按实体类型:\n"
        output += f"   🎭 角色: {owner_dict.get('character', 0)}\n"
        output += f"   [TOOL] 道具: {owner_dict.get('prop', 0)}\n"
        output += f"   🎬 场景: {owner_dict.get('scene', 0)}\n"
        output += f"   🎞️ 分镜: {owner_dict.get('shot', 0)}\n"
        
        return output
    finally:
        session.close()


# 工具列表导出
ASSET_TOOLS = [
    create_asset,
    get_asset,
    update_asset,
    delete_asset,
    query_assets,
    get_entity_assets,
    set_asset_status,
    create_asset_version,
    rollback_asset_version,
    get_asset_versions,
    get_pending_assets,
    get_asset_stats,
]

