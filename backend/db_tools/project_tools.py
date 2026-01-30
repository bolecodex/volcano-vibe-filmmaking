# -*- coding: utf-8 -*-
"""
[FILE] 项目管理工具

项目的创建、查询、更新、删除
"""

import json
from typing import Optional, List

from langchain_core.tools import tool

from .base_tools import (
    get_db_session, db_session_scope,
    get_current_db_id, get_current_project_id,
    set_project_context, generate_uuid, now_datetime,
    Project, ProjectMeta, StyleAnchor, Character, Prop, Scene, Shot, ProjectAsset
)


@tool
def create_project(
    name: str,
    description: str = "",
    source_type: str = "original",
    source_file: str = "",
    source_content: str = ""
) -> str:
    """
    创建新项目
    
    Args:
        name: 项目名称
        description: 项目描述/概要
        source_type: 来源类型 (novel/original/import)
        source_file: 源文件路径（仅 novel/import 类型需要）
        source_content: 原始内容（小说文本等）
        
    Returns:
        创建结果（JSON格式）
    """
    session = get_db_session()
    
    try:
        project_id = generate_uuid()
        now = now_datetime()
        
        # 创建项目
        project = Project(
            project_id=project_id,
            name=name,
            description=description,
            source_type=source_type,
            source_file=source_file if source_file else None,
            source_content=source_content if source_content else None,
            status="draft",
            created_at=now,
            updated_at=now
        )
        session.add(project)
        session.flush()  # 获取 project.id
        
        # 创建默认的 project_meta 记录
        meta = ProjectMeta(
            project_id=project.id,
            created_at=now,
            updated_at=now
        )
        session.add(meta)
        
        # 创建默认的 style_anchors 记录
        style_anchor = StyleAnchor(
            project_id=project.id,
            created_at=now,
            updated_at=now
        )
        session.add(style_anchor)
        
        session.commit()
        
        # 设置为当前项目
        set_project_context(project_id)
        
        return json.dumps({
            "success": True,
            "message": f"项目 '{name}' 创建成功",
            "project_id": project_id,
            "db_id": project.id
        }, ensure_ascii=False)
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def get_project_info(project_id: Optional[str] = None) -> str:
    """
    获取项目基本信息
    
    Args:
        project_id: 项目 UUID（可选，默认使用当前项目）
        
    Returns:
        项目信息（Markdown格式）
    """
    # 确定要查询的项目
    if project_id:
        set_project_context(project_id)
    
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未指定项目"
    
    session = get_db_session()
    
    try:
        project = session.query(Project).filter(Project.id == db_id).first()
        if not project:
            return "❌ 项目不存在"
        
        # 获取关联数据
        meta = project.meta
        style_anchor = project.style_anchor
        
        output = f"📚 项目信息: {project.name}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 Project ID: {project.project_id}\n"
        output += f"[LOG] 描述: {project.description or '无'}\n"
        output += f"📂 来源: {project.source_type}\n"
        output += f"[CHART] 状态: {project.status}\n"
        
        output += f"\n📖 元数据:\n"
        if meta:
            output += f"   类型: {meta.genre or '未设置'}\n"
            output += f"   时代: {meta.era or '未设置'}\n"
            world_setting = meta.world_setting or '未设置'
            if len(world_setting) > 50:
                world_setting = world_setting[:50] + '...'
            output += f"   世界观: {world_setting}\n"
        else:
            output += "   未设置\n"
        
        output += f"\n🎨 风格:\n"
        if style_anchor:
            output += f"   基础风格: {style_anchor.base_style or '未设置'}\n"
        else:
            output += "   未设置\n"
        
        output += f"\n⏰ 创建时间: {project.created_at}\n"
        output += f"⏰ 更新时间: {project.updated_at}\n"
        
        return output
    finally:
        session.close()


@tool
def update_project(
    name: Optional[str] = None,
    description: Optional[str] = None,
    status: Optional[str] = None,
    cover_image_url: Optional[str] = None,
    cover_image_path: Optional[str] = None
) -> str:
    """
    更新项目信息
    
    Args:
        name: 新名称（可选）
        description: 新描述（可选）
        status: 新状态 draft/active/completed/archived（可选）
        cover_image_url: 封面图URL（可选）
        cover_image_path: 封面图本地路径（可选）
        
    Returns:
        更新结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        project = session.query(Project).filter(Project.id == db_id).first()
        if not project:
            return "❌ 项目不存在"
        
        updated = False
        
        if name is not None:
            project.name = name
            updated = True
        if description is not None:
            project.description = description
            updated = True
        if status is not None:
            if status not in ("draft", "active", "completed", "archived"):
                return "❌ status 必须是 draft/active/completed/archived"
            project.status = status
            updated = True
        if cover_image_url is not None:
            project.cover_image_url = cover_image_url
            updated = True
        if cover_image_path is not None:
            project.cover_image_path = cover_image_path
            updated = True
        
        if not updated:
            return "[WARN]️ 没有提供要更新的字段"
        
        project.updated_at = now_datetime()
        session.commit()
        
        return "[OK] 项目信息更新成功"
    except Exception as e:
        session.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        session.close()


@tool
def delete_project(project_id: str, confirm: bool = False) -> str:
    """
    删除项目（会同时删除所有关联数据）
    
    Args:
        project_id: 项目 UUID
        confirm: 确认删除（必须为 True 才能删除）
        
    Returns:
        删除结果
    """
    session = get_db_session()
    
    try:
        project = session.query(Project).filter(
            Project.project_id == project_id
        ).first()
        
        if not project:
            return f"❌ 未找到项目: {project_id}"
        
        if not confirm:
            return f"[WARN]️ 确认删除项目 '{project.name}'？此操作不可逆！请设置 confirm=True"
        
        project_name = project.name
        # 级联删除会自动处理关联表
        session.delete(project)
        session.commit()
        
        return f"[OK] 项目 '{project_name}' 已删除"
    except Exception as e:
        session.rollback()
        return f"❌ 删除失败: {str(e)}"
    finally:
        session.close()


@tool
def list_projects(
    status: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    列出所有项目
    
    Args:
        status: 状态筛选 draft/active/completed/archived
        limit: 返回数量限制
        
    Returns:
        项目列表
    """
    session = get_db_session()
    
    try:
        query = session.query(Project)
        
        if status:
            query = query.filter(Project.status == status)
        
        query = query.order_by(Project.updated_at.desc()).limit(limit)
        results = query.all()
        
        if not results:
            return "📭 暂无项目"
        
        output = f"📚 项目列表 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        status_emoji = {
            "draft": "[LOG]",
            "active": "[START]",
            "completed": "[OK]",
            "archived": "📦"
        }
        
        for project in results:
            emoji = status_emoji.get(project.status, "📄")
            output += f"{emoji} **{project.name}**\n"
            output += f"   ID: {project.project_id[:8]}...\n"
            output += f"   状态: {project.status} | 来源: {project.source_type}\n"
            if project.description:
                desc = project.description[:40] + '...' if len(project.description) > 40 else project.description
                output += f"   [LOG] {desc}\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def get_project_stats() -> str:
    """
    获取当前项目的统计信息
    
    Returns:
        统计数据
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        # 角色数量
        char_count = session.query(Character).filter(
            Character.project_id == db_id
        ).count()
        
        # 道具数量
        prop_count = session.query(Prop).filter(
            Prop.project_id == db_id
        ).count()
        
        # 场景数量
        scene_count = session.query(Scene).filter(
            Scene.project_id == db_id
        ).count()
        
        # 分镜数量
        shot_count = session.query(Shot).join(Scene).filter(
            Scene.project_id == db_id
        ).count()
        
        # 素材统计
        from sqlalchemy import func
        asset_stats = session.query(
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
        
        asset_dict = {}
        for asset_type, status, count in asset_stats:
            key = f"{asset_type}_{status}"
            asset_dict[key] = count
        
        output = "[CHART] 项目统计\n"
        output += "=" * 50 + "\n\n"
        output += f"🎭 角色: {char_count}\n"
        output += f"[TOOL] 道具: {prop_count}\n"
        output += f"🎬 场景: {scene_count}\n"
        output += f"🎞️ 分镜: {shot_count}\n"
        output += f"\n[PHOTO] 素材统计:\n"
        output += f"   图片 [OK]完成: {asset_dict.get('image_completed', 0)}\n"
        output += f"   图片 ⏳生成中: {asset_dict.get('image_generating', 0)}\n"
        output += f"   图片 ⏸待生成: {asset_dict.get('image_pending', 0)}\n"
        output += f"   视频 [OK]完成: {asset_dict.get('video_completed', 0)}\n"
        output += f"   音频 [OK]完成: {asset_dict.get('audio_completed', 0)}\n"
        
        return output
    finally:
        session.close()


@tool
def update_project_meta(
    genre: Optional[str] = None,
    target_audience: Optional[str] = None,
    tone: Optional[str] = None,
    era: Optional[str] = None,
    world_setting: Optional[str] = None,
    synopsis: Optional[str] = None,
    themes: Optional[str] = None,
    default_aspect_ratio: Optional[str] = None
) -> str:
    """
    更新项目元数据
    
    Args:
        genre: 题材类型（如：玄幻/武侠/都市/科幻）
        target_audience: 目标受众
        tone: 基调（如：热血/轻松/黑暗/治愈）
        era: 时代背景
        world_setting: 世界观设定
        synopsis: 故事概要
        themes: 主题标签（逗号分隔）
        default_aspect_ratio: 默认画面比例 (16:9/9:16/1:1/4:3/3:4)
        
    Returns:
        更新结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        meta = session.query(ProjectMeta).filter(
            ProjectMeta.project_id == db_id
        ).first()
        
        if not meta:
            # 创建新的 meta 记录
            meta = ProjectMeta(project_id=db_id)
            session.add(meta)
        
        updated = False
        
        if genre is not None:
            meta.genre = genre
            updated = True
        if target_audience is not None:
            meta.target_audience = target_audience
            updated = True
        if tone is not None:
            meta.tone = tone
            updated = True
        if era is not None:
            meta.era = era
            updated = True
        if world_setting is not None:
            meta.world_setting = world_setting
            updated = True
        if synopsis is not None:
            meta.synopsis = synopsis
            updated = True
        if themes is not None:
            # 转换为 JSON 数组
            themes_list = [t.strip() for t in themes.split(",")]
            meta.themes = themes_list
            updated = True
        if default_aspect_ratio is not None:
            if default_aspect_ratio not in ("16:9", "9:16", "1:1", "4:3", "3:4"):
                return "❌ default_aspect_ratio 必须是 16:9/9:16/1:1/4:3/3:4"
            meta.default_aspect_ratio = default_aspect_ratio
            updated = True
        
        if not updated:
            return "[WARN]️ 没有提供要更新的字段"
        
        meta.updated_at = now_datetime()
        session.commit()
        
        return "[OK] 项目元数据更新成功"
    except Exception as e:
        session.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        session.close()


# 工具列表导出
PROJECT_TOOLS = [
    create_project,
    get_project_info,
    update_project,
    delete_project,
    list_projects,
    get_project_stats,
    update_project_meta,
]

