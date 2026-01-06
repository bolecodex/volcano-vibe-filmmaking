# -*- coding: utf-8 -*-
"""
🎬 场景管理工具

场景的增删改查工具
"""

import json
from typing import Optional, List

from langchain_core.tools import tool

from .base_tools import (
    get_db_session, get_current_db_id,
    now_datetime, Scene, Shot, PublicScene
)


@tool
def create_scene(
    name: str,
    scene_number: int = 0,
    location: str = "",
    time_period: str = "",
    time_of_day: str = "",
    weather: str = "",
    atmosphere: str = "",
    description: str = "",
    prompt: str = ""
) -> str:
    """
    创建新场景
    
    Args:
        name: 场景名称
        scene_number: 场景序号（0表示自动分配）
        location: 地点描述
        time_period: 时代背景
        time_of_day: 时间段 dawn/morning/noon/afternoon/dusk/night
        weather: 天气
        atmosphere: 氛围
        description: 场景描述
        prompt: 绘画提示词
        
    Returns:
        创建结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        # 自动分配场景序号
        if scene_number == 0:
            from sqlalchemy import func
            max_num = session.query(func.max(Scene.scene_number)).filter(
                Scene.project_id == db_id
            ).scalar()
            scene_number = (max_num or 0) + 1
        
        now = now_datetime()
        scene = Scene(
            project_id=db_id,
            scene_number=scene_number,
            name=name,
            location=location if location else None,
            time_period=time_period if time_period else None,
            time_of_day=time_of_day if time_of_day else None,
            weather=weather if weather else None,
            atmosphere=atmosphere if atmosphere else None,
            description=description if description else None,
            prompt=prompt if prompt else None,
            is_visible=True,
            created_at=now,
            updated_at=now
        )
        session.add(scene)
        session.commit()
        
        return f"""✅ 场景创建成功！

🎬 **{name}**
   ID: {scene.id}
   序号: {scene_number}
   地点: {location or '未设置'}
   时间: {time_of_day or '未设置'}
   氛围: {atmosphere or '未设置'}
"""
    except Exception as e:
        session.rollback()
        return f"❌ 创建失败: {str(e)}"
    finally:
        session.close()


@tool
def get_scene(scene_id: int, include_shots: bool = True) -> str:
    """
    获取场景详细信息
    
    Args:
        scene_id: 场景ID
        include_shots: 是否包含分镜列表
        
    Returns:
        场景详情
    """
    session = get_db_session()
    
    try:
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        
        if not scene:
            return f"❌ 未找到ID为 {scene_id} 的场景"
        
        output = f"🎬 场景详情: {scene.name}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 ID: {scene.id}\n"
        output += f"🔢 序号: {scene.scene_number}\n"
        output += f"📍 地点: {scene.location or '未设置'}\n"
        output += f"🕐 时间段: {scene.time_of_day or '未设置'}\n"
        output += f"🌤️ 天气: {scene.weather or '未设置'}\n"
        output += f"✨ 氛围: {scene.atmosphere or '未设置'}\n"
        
        if scene.time_period:
            output += f"📅 时代: {scene.time_period}\n"
        
        output += f"\n📝 描述:\n{scene.description or '未设置'}\n"
        
        if scene.prompt:
            output += f"\n🎨 绘画提示词:\n```\n{scene.prompt}\n```\n"
        
        if include_shots and scene.shots:
            output += f"\n🎞️ 分镜列表 ({len(scene.shots)} 个):\n"
            for shot in scene.shots[:10]:  # 最多显示10个
                output += f"   [{shot.shot_number}] {shot.shot_type or 'unknown'} - {shot.action_description[:30] if shot.action_description else '无描述'}...\n"
            if len(scene.shots) > 10:
                output += f"   ... 还有 {len(scene.shots) - 10} 个分镜\n"
        
        return output
    finally:
        session.close()


@tool
def update_scene(
    scene_id: int,
    name: Optional[str] = None,
    scene_number: Optional[int] = None,
    location: Optional[str] = None,
    time_period: Optional[str] = None,
    time_of_day: Optional[str] = None,
    weather: Optional[str] = None,
    atmosphere: Optional[str] = None,
    description: Optional[str] = None,
    prompt: Optional[str] = None
) -> str:
    """
    更新场景信息
    
    Args:
        scene_id: 场景ID
        name: 新名称（可选）
        scene_number: 新序号（可选）
        location: 新地点（可选）
        time_period: 新时代背景（可选）
        time_of_day: 新时间段（可选）
        weather: 新天气（可选）
        atmosphere: 新氛围（可选）
        description: 新描述（可选）
        prompt: 新提示词（可选）
        
    Returns:
        更新结果
    """
    session = get_db_session()
    
    try:
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        
        if not scene:
            return f"❌ 未找到ID为 {scene_id} 的场景"
        
        old_name = scene.name
        updated = False
        
        if name is not None:
            scene.name = name
            updated = True
        if scene_number is not None:
            scene.scene_number = scene_number
            updated = True
        if location is not None:
            scene.location = location
            updated = True
        if time_period is not None:
            scene.time_period = time_period
            updated = True
        if time_of_day is not None:
            scene.time_of_day = time_of_day
            updated = True
        if weather is not None:
            scene.weather = weather
            updated = True
        if atmosphere is not None:
            scene.atmosphere = atmosphere
            updated = True
        if description is not None:
            scene.description = description
            updated = True
        if prompt is not None:
            scene.prompt = prompt
            updated = True
        
        if not updated:
            return "⚠️ 没有提供要更新的字段"
        
        scene.updated_at = now_datetime()
        session.commit()
        
        return f"✅ 场景 '{old_name}' (ID: {scene_id}) 更新成功"
    except Exception as e:
        session.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        session.close()


@tool
def delete_scene(scene_id: int, confirm: bool = False) -> str:
    """
    删除场景（会同时删除所有分镜）
    
    Args:
        scene_id: 场景ID
        confirm: 确认删除
        
    Returns:
        删除结果
    """
    session = get_db_session()
    
    try:
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        
        if not scene:
            return f"❌ 未找到ID为 {scene_id} 的场景"
        
        shot_count = len(scene.shots) if scene.shots else 0
        
        if not confirm:
            return f"⚠️ 确认删除场景 '{scene.name}'？该场景包含 {shot_count} 个分镜，将一并删除！请设置 confirm=True"
        
        scene_name = scene.name
        session.delete(scene)
        session.commit()
        
        return f"✅ 场景 '{scene_name}' 及其 {shot_count} 个分镜已删除"
    except Exception as e:
        session.rollback()
        return f"❌ 删除失败: {str(e)}"
    finally:
        session.close()


@tool
def query_scenes(
    name: Optional[str] = None,
    time_of_day: Optional[str] = None,
    weather: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    查询场景列表
    
    Args:
        name: 场景名（模糊匹配）
        time_of_day: 时间段筛选
        weather: 天气筛选
        limit: 返回数量限制
        
    Returns:
        场景列表
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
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
        
        if not results:
            return "📭 暂无场景数据"
        
        time_emoji = {
            "dawn": "🌅",
            "morning": "🌄",
            "noon": "☀️",
            "afternoon": "🌤️",
            "dusk": "🌆",
            "night": "🌙"
        }
        
        output = f"🎬 场景列表 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for scene in results:
            emoji = time_emoji.get(scene.time_of_day, "🎬")
            shot_count = len(scene.shots) if scene.shots else 0
            output += f"{emoji} [{scene.scene_number}] **{scene.name}** (ID: {scene.id})\n"
            output += f"   📍 {scene.location or '未知地点'} | 🎞️ {shot_count} 个分镜\n"
            if scene.atmosphere:
                output += f"   ✨ {scene.atmosphere}\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def reorder_scenes(scene_orders: str) -> str:
    """
    重排场景顺序
    
    Args:
        scene_orders: 场景ID和新序号的映射，JSON格式 如: {"1": 2, "2": 1}
        
    Returns:
        操作结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        orders = json.loads(scene_orders)
        
        for scene_id_str, new_number in orders.items():
            scene_id = int(scene_id_str)
            scene = session.query(Scene).filter(
                Scene.id == scene_id,
                Scene.project_id == db_id
            ).first()
            
            if scene:
                scene.scene_number = new_number
                scene.updated_at = now_datetime()
        
        session.commit()
        return f"✅ 已重排 {len(orders)} 个场景的顺序"
    except json.JSONDecodeError:
        return "❌ scene_orders 格式错误，请使用 JSON 格式"
    except Exception as e:
        session.rollback()
        return f"❌ 重排失败: {str(e)}"
    finally:
        session.close()


@tool
def import_from_public_scene(public_scene_id: int) -> str:
    """
    从公共场景库导入场景到当前项目
    
    Args:
        public_scene_id: 公共库场景ID
        
    Returns:
        导入结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        pub = session.query(PublicScene).filter(
            PublicScene.id == public_scene_id
        ).first()
        
        if not pub:
            return f"❌ 公共库中未找到ID为 {public_scene_id} 的场景"
        
        # 获取新的场景序号
        from sqlalchemy import func
        max_num = session.query(func.max(Scene.scene_number)).filter(
            Scene.project_id == db_id
        ).scalar()
        scene_number = (max_num or 0) + 1
        
        now = now_datetime()
        
        scene = Scene(
            project_id=db_id,
            source_public_id=public_scene_id,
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
        
        # 更新使用次数
        pub.usage_count = (pub.usage_count or 0) + 1
        
        session.commit()
        
        return f"✅ 已从公共库导入场景 '{pub.name}' (新ID: {scene.id}, 序号: {scene_number})"
    except Exception as e:
        session.rollback()
        return f"❌ 导入失败: {str(e)}"
    finally:
        session.close()


@tool
def publish_scene_to_public(scene_id: int, tags: str = "") -> str:
    """
    将项目场景发布到公共库
    
    Args:
        scene_id: 场景ID
        tags: 标签（逗号分隔）
        
    Returns:
        发布结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        
        if not scene:
            return f"❌ 未找到ID为 {scene_id} 的场景"
        
        tags_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
        
        now = now_datetime()
        
        pub_scene = PublicScene(
            name=scene.name,
            location=scene.location,
            time_of_day=scene.time_of_day,
            weather=scene.weather,
            atmosphere=scene.atmosphere,
            description=scene.description,
            prompt=scene.prompt,
            source_project_id=db_id,
            source_scene_id=scene_id,
            is_public=True,
            created_at=now,
            updated_at=now
        )
        pub_scene.tags = tags_list
        
        session.add(pub_scene)
        session.commit()
        
        return f"✅ 场景 '{scene.name}' 已发布到公共库 (公共ID: {pub_scene.id})"
    except Exception as e:
        session.rollback()
        return f"❌ 发布失败: {str(e)}"
    finally:
        session.close()


# 工具列表导出
SCENE_TOOLS = [
    create_scene,
    get_scene,
    update_scene,
    delete_scene,
    query_scenes,
    reorder_scenes,
    import_from_public_scene,
    publish_scene_to_public,
]

