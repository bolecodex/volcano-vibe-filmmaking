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
    now_datetime, Scene, Shot, PublicScene, SceneCameraAngle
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
    source_text: str = "",
    prompt: str = "",
    extra_data_json: str = ""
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
        source_text: 场景原文（剧本片段）
        prompt: 绘画提示词
        extra_data_json: 扩展数据 (JSON 字符串)
        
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
            source_text=source_text if source_text else None,
            prompt=prompt if prompt else None,
            extra_data_json=extra_data_json if extra_data_json else None,
            is_visible=True,
            created_at=now,
            updated_at=now
        )
        session.add(scene)
        session.commit()
        
        return f"""[OK] 场景创建成功！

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
        
        output += f"\n[LOG] 描述:\n{scene.description or '未设置'}\n"
        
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
    source_text: Optional[str] = None,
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
        source_text: 新场景原文（可选）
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
        if source_text is not None:
            scene.source_text = source_text
            updated = True
        if prompt is not None:
            scene.prompt = prompt
            updated = True
        
        if not updated:
            return "[WARN]️ 没有提供要更新的字段"
        
        scene.updated_at = now_datetime()
        session.commit()
        
        return f"[OK] 场景 '{old_name}' (ID: {scene_id}) 更新成功"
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
            return f"[WARN]️ 确认删除场景 '{scene.name}'？该场景包含 {shot_count} 个分镜，将一并删除！请设置 confirm=True"
        
        scene_name = scene.name
        session.delete(scene)
        session.commit()
        
        return f"[OK] 场景 '{scene_name}' 及其 {shot_count} 个分镜已删除"
    except Exception as e:
        session.rollback()
        return f"❌ 删除失败: {str(e)}"
    finally:
        session.close()


@tool
def clear_project_scenes() -> str:
    """
    清空当前项目的所有场景及其关联数据
    
    在重新分析时使用，删除所有场景、分镜、镜头角度等数据。
    
    Returns:
        清理结果 (JSON 格式)
    """
    db_id = get_current_db_id()
    if not db_id:
        return json.dumps({"success": False, "error": "未设置项目上下文"}, ensure_ascii=False)
    
    session = get_db_session()
    
    try:
        # 查询该项目的所有场景
        scenes = session.query(Scene).filter(Scene.project_id == db_id).all()
        scene_count = len(scenes)
        
        if scene_count == 0:
            return json.dumps({
                "success": True,
                "deleted_scenes": 0,
                "message": "项目中没有场景数据"
            }, ensure_ascii=False)
        
        # 统计关联数据
        shot_count = 0
        angle_count = 0
        for scene in scenes:
            shot_count += len(scene.shots) if scene.shots else 0
            # 镜头角度通过 scene_id 关联
            angles = session.query(SceneCameraAngle).filter(
                SceneCameraAngle.scene_id == scene.id
            ).all()
            angle_count += len(angles)
        
        # 删除所有场景（级联删除分镜和镜头角度）
        for scene in scenes:
            session.delete(scene)
        
        session.commit()
        
        return json.dumps({
            "success": True,
            "deleted_scenes": scene_count,
            "deleted_shots": shot_count,
            "deleted_angles": angle_count,
            "message": f"已清空 {scene_count} 个场景、{shot_count} 个分镜、{angle_count} 个镜头角度"
        }, ensure_ascii=False)
        
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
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
        return f"[OK] 已重排 {len(orders)} 个场景的顺序"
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
        
        return f"[OK] 已从公共库导入场景 '{pub.name}' (新ID: {scene.id}, 序号: {scene_number})"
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
        
        return f"[OK] 场景 '{scene.name}' 已发布到公共库 (公共ID: {pub_scene.id})"
    except Exception as e:
        session.rollback()
        return f"❌ 发布失败: {str(e)}"
    finally:
        session.close()


# ============================================================================
#                              多角度镜头工具
# ============================================================================

@tool
def create_scene_camera_angle(
    scene_id: int,
    angle_index: int,
    angle_name: str,
    shot_type: str = "wide",
    camera_position: str = "",
    camera_height: str = "",
    focal_length: str = "",
    shooting_distance: str = "",
    depth_of_field: str = "",
    focus_point: str = "",
    camera_angle_sentence: str = "",
    composition_description: str = "",
    prompt: str = ""
) -> str:
    """
    为场景创建一个镜头角度
    
    Args:
        scene_id: 场景ID
        angle_index: 角度序号（0为主视角）
        angle_name: 角度名称
        shot_type: 景别
        camera_position: 机位方位
        camera_height: 机位高度
        focal_length: 焦段
        shooting_distance: 拍摄距离
        depth_of_field: 景深
        focus_point: 对焦点
        camera_angle_sentence: 镜头角度句
        composition_description: 构图描述
        prompt: 四段式绘图提示词
        
    Returns:
        创建结果（JSON格式）
    """
    session = get_db_session()
    
    try:
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        if not scene:
            return json.dumps({"success": False, "error": f"未找到ID为 {scene_id} 的场景"}, ensure_ascii=False)
        
        now = now_datetime()
        angle = SceneCameraAngle(
            scene_id=scene_id,
            angle_index=angle_index,
            angle_name=angle_name,
            shot_type=shot_type,
            camera_position=camera_position if camera_position else None,
            camera_height=camera_height if camera_height else None,
            focal_length=focal_length if focal_length else None,
            shooting_distance=shooting_distance if shooting_distance else None,
            depth_of_field=depth_of_field if depth_of_field else None,
            focus_point=focus_point if focus_point else None,
            camera_angle_sentence=camera_angle_sentence if camera_angle_sentence else None,
            composition_description=composition_description if composition_description else None,
            prompt=prompt if prompt else None,
            created_at=now,
            updated_at=now
        )
        session.add(angle)
        session.commit()
        
        return json.dumps({
            "success": True,
            "id": angle.id,
            "scene_id": scene_id,
            "angle_index": angle_index,
            "angle_name": angle_name
        }, ensure_ascii=False)
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def get_scene_camera_angles(scene_id: int) -> str:
    """
    获取场景的所有镜头角度
    
    Args:
        scene_id: 场景ID
        
    Returns:
        镜头角度列表（JSON格式）
    """
    session = get_db_session()
    
    try:
        angles = session.query(SceneCameraAngle).filter(
            SceneCameraAngle.scene_id == scene_id
        ).order_by(SceneCameraAngle.angle_index).all()
        
        return json.dumps({
            "success": True,
            "scene_id": scene_id,
            "count": len(angles),
            "camera_angles": [angle.to_dict() for angle in angles]
        }, ensure_ascii=False)
    finally:
        session.close()


@tool
def update_scene_camera_angle(
    angle_id: int,
    angle_name: Optional[str] = None,
    shot_type: Optional[str] = None,
    camera_position: Optional[str] = None,
    camera_height: Optional[str] = None,
    focal_length: Optional[str] = None,
    shooting_distance: Optional[str] = None,
    depth_of_field: Optional[str] = None,
    focus_point: Optional[str] = None,
    camera_angle_sentence: Optional[str] = None,
    composition_description: Optional[str] = None,
    prompt: Optional[str] = None,
    image_url: Optional[str] = None
) -> str:
    """
    更新镜头角度信息
    """
    session = get_db_session()
    
    try:
        angle = session.query(SceneCameraAngle).filter(SceneCameraAngle.id == angle_id).first()
        
        if not angle:
            return json.dumps({"success": False, "error": f"未找到ID为 {angle_id} 的镜头角度"}, ensure_ascii=False)
        
        updated = False
        
        if angle_name is not None:
            angle.angle_name = angle_name
            updated = True
        if shot_type is not None:
            angle.shot_type = shot_type
            updated = True
        if camera_position is not None:
            angle.camera_position = camera_position
            updated = True
        if camera_height is not None:
            angle.camera_height = camera_height
            updated = True
        if focal_length is not None:
            angle.focal_length = focal_length
            updated = True
        if shooting_distance is not None:
            angle.shooting_distance = shooting_distance
            updated = True
        if depth_of_field is not None:
            angle.depth_of_field = depth_of_field
            updated = True
        if focus_point is not None:
            angle.focus_point = focus_point
            updated = True
        if camera_angle_sentence is not None:
            angle.camera_angle_sentence = camera_angle_sentence
            updated = True
        if composition_description is not None:
            angle.composition_description = composition_description
            updated = True
        if prompt is not None:
            angle.prompt = prompt
            updated = True
        if image_url is not None:
            angle.image_url = image_url
            updated = True
        
        if not updated:
            return json.dumps({"success": False, "error": "没有提供要更新的字段"}, ensure_ascii=False)
        
        angle.updated_at = now_datetime()
        session.commit()
        
        return json.dumps({"success": True, "id": angle_id, "updated": True}, ensure_ascii=False)
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def delete_scene_camera_angle(angle_id: int) -> str:
    """
    删除镜头角度
    """
    session = get_db_session()
    
    try:
        angle = session.query(SceneCameraAngle).filter(SceneCameraAngle.id == angle_id).first()
        
        if not angle:
            return json.dumps({"success": False, "error": f"未找到ID为 {angle_id} 的镜头角度"}, ensure_ascii=False)
        
        session.delete(angle)
        session.commit()
        
        return json.dumps({"success": True, "id": angle_id, "deleted": True}, ensure_ascii=False)
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def batch_create_scene_camera_angles(scene_id: int, angles_json: str) -> str:
    """
    批量创建场景的多角度镜头
    
    Args:
        scene_id: 场景ID
        angles_json: 角度列表JSON
        
    Returns:
        创建结果（JSON格式）
    """
    session = get_db_session()
    
    try:
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        if not scene:
            return json.dumps({"success": False, "error": f"未找到ID为 {scene_id} 的场景"}, ensure_ascii=False)
        
        angles_data = json.loads(angles_json)
        
        # 先删除旧的角度
        session.query(SceneCameraAngle).filter(
            SceneCameraAngle.scene_id == scene_id
        ).delete()
        
        now = now_datetime()
        created_ids = []
        
        for angle_data in angles_data:
            angle = SceneCameraAngle(
                scene_id=scene_id,
                angle_index=angle_data.get("angle_index", 0),
                angle_name=angle_data.get("angle_name", ""),
                shot_type=angle_data.get("shot_type", "wide"),
                camera_position=angle_data.get("camera_position"),
                camera_height=angle_data.get("camera_height"),
                focal_length=angle_data.get("focal_length"),
                shooting_distance=angle_data.get("shooting_distance"),
                depth_of_field=angle_data.get("depth_of_field"),
                focus_point=angle_data.get("focus_point"),
                camera_angle_sentence=angle_data.get("camera_angle_sentence"),
                composition_description=angle_data.get("composition_description"),
                prompt=angle_data.get("prompt"),
                image_url=angle_data.get("image_url"),
                created_at=now,
                updated_at=now
            )
            session.add(angle)
            session.flush()
            created_ids.append(angle.id)
        
        session.commit()
        
        return json.dumps({
            "success": True,
            "scene_id": scene_id,
            "count": len(created_ids),
            "ids": created_ids
        }, ensure_ascii=False)
    except json.JSONDecodeError:
        return json.dumps({"success": False, "error": "angles_json 格式错误"}, ensure_ascii=False)
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


# 工具列表导出
SCENE_TOOLS = [
    create_scene,
    get_scene,
    update_scene,
    delete_scene,
    clear_project_scenes,
    query_scenes,
    reorder_scenes,
    import_from_public_scene,
    publish_scene_to_public,
    # 多角度镜头工具
    create_scene_camera_angle,
    get_scene_camera_angles,
    update_scene_camera_angle,
    delete_scene_camera_angle,
    batch_create_scene_camera_angles,
]

