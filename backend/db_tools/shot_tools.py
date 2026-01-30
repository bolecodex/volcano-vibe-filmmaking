# -*- coding: utf-8 -*-
"""
🎞️ 分镜管理工具

分镜的增删改查工具
"""

import json
from typing import Optional, List

from langchain_core.tools import tool

from .base_tools import (
    get_db_session, get_current_db_id,
    now_datetime, Scene, Shot
)


@tool
def create_shot(
    scene_id: int,
    shot_type: str = "medium",
    camera_angle: str = "eye_level",
    camera_movement: str = "static",
    composition: str = "",
    action_description: str = "",
    dialogue: str = "",
    dialogue_speaker: str = "",
    dialogue_type: str = "dialogue",
    image_prompt: str = "",
    video_prompt: str = "",
    duration_seconds: float = 3.0,
    position: Optional[int] = None
) -> str:
    """
    创建新分镜
    
    Args:
        scene_id: 场景ID（必填）
        shot_type: 镜头类型 extreme_wide/wide/full/medium/medium_close/close_up/extreme_close/insert/pov
        camera_angle: 相机角度 eye_level/high_angle/low_angle/dutch_angle/bird_eye/worm_eye
        camera_movement: 相机运动 static/pan/tilt/zoom_in/zoom_out/dolly/tracking/crane/handheld
        composition: 构图描述
        action_description: 动作描述
        dialogue: 台词/旁白
        dialogue_speaker: 说话人
        dialogue_type: 类型 narration/inner/dialogue
        image_prompt: 图片提示词
        video_prompt: 视频提示词
        duration_seconds: 时长（秒）
        position: 插入位置（可选，默认追加到末尾）
        
    Returns:
        创建结果
    """
    session = get_db_session()
    
    try:
        # 验证场景存在
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        if not scene:
            return f"❌ 未找到ID为 {scene_id} 的场景"
        
        # 确定分镜序号
        from sqlalchemy import func
        if position is not None:
            shot_number = position
            # 将现有序号 >= position 的分镜后移
            session.query(Shot).filter(
                Shot.scene_id == scene_id,
                Shot.shot_number >= position
            ).update({Shot.shot_number: Shot.shot_number + 1})
        else:
            max_num = session.query(func.max(Shot.shot_number)).filter(
                Shot.scene_id == scene_id
            ).scalar()
            shot_number = (max_num or 0) + 1
        
        now = now_datetime()
        shot = Shot(
            scene_id=scene_id,
            shot_number=shot_number,
            shot_type=shot_type,
            camera_angle=camera_angle,
            camera_movement=camera_movement,
            composition=composition if composition else None,
            action_description=action_description if action_description else None,
            dialogue=dialogue if dialogue else None,
            dialogue_speaker=dialogue_speaker if dialogue_speaker else None,
            dialogue_type=dialogue_type if dialogue else None,
            image_prompt=image_prompt if image_prompt else None,
            video_prompt=video_prompt if video_prompt else None,
            duration_seconds=duration_seconds,
            is_visible=True,
            created_at=now,
            updated_at=now
        )
        session.add(shot)
        session.commit()
        
        return f"""[OK] 分镜创建成功！

🎞️ 分镜 #{shot_number}
   ID: {shot.id}
   场景: {scene.name}
   镜头: {shot_type} | 角度: {camera_angle}
   时长: {duration_seconds}s
"""
    except Exception as e:
        session.rollback()
        return f"❌ 创建失败: {str(e)}"
    finally:
        session.close()


@tool
def get_shot(shot_id: int) -> str:
    """
    获取分镜详细信息
    
    Args:
        shot_id: 分镜ID
        
    Returns:
        分镜详情
    """
    session = get_db_session()
    
    try:
        shot = session.query(Shot).filter(Shot.id == shot_id).first()
        
        if not shot:
            return f"❌ 未找到ID为 {shot_id} 的分镜"
        
        scene = shot.scene
        
        output = f"🎞️ 分镜详情 #{shot.shot_number}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 ID: {shot.id}\n"
        output += f"🎬 所属场景: {scene.name if scene else '未知'} (ID: {shot.scene_id})\n"
        output += f"⏱️ 时长: {shot.duration_seconds}s\n"
        output += f"\n📹 镜头设置:\n"
        output += f"   类型: {shot.shot_type or '未设置'}\n"
        output += f"   角度: {shot.camera_angle or '未设置'}\n"
        output += f"   运动: {shot.camera_movement or '未设置'}\n"
        
        if shot.composition:
            output += f"\n[IMG] 构图:\n{shot.composition}\n"
        
        if shot.action_description:
            output += f"\n🎭 动作描述:\n{shot.action_description}\n"
        
        if shot.dialogue:
            dtype = {"narration": "旁白", "inner": "内心独白", "dialogue": "对话"}
            output += f"\n💬 台词 ({dtype.get(shot.dialogue_type, shot.dialogue_type)}):\n"
            if shot.dialogue_speaker:
                output += f"   说话人: {shot.dialogue_speaker}\n"
            output += f"   \"{shot.dialogue}\"\n"
        
        if shot.sound_effects:
            output += f"\n🔊 音效: {shot.sound_effects}\n"
        if shot.bgm_hint:
            output += f"🎵 BGM提示: {shot.bgm_hint}\n"
        
        if shot.image_prompt:
            output += f"\n🎨 图片提示词:\n```\n{shot.image_prompt}\n```\n"
        if shot.video_prompt:
            output += f"\n🎬 视频提示词:\n```\n{shot.video_prompt}\n```\n"
        
        return output
    finally:
        session.close()


@tool
def update_shot(
    shot_id: int,
    shot_type: Optional[str] = None,
    camera_angle: Optional[str] = None,
    camera_movement: Optional[str] = None,
    composition: Optional[str] = None,
    action_description: Optional[str] = None,
    dialogue: Optional[str] = None,
    dialogue_speaker: Optional[str] = None,
    dialogue_type: Optional[str] = None,
    image_prompt: Optional[str] = None,
    video_prompt: Optional[str] = None,
    duration_seconds: Optional[float] = None,
    image_model: Optional[str] = None,
    video_model: Optional[str] = None
) -> str:
    """
    更新分镜信息
    
    Args:
        shot_id: 分镜ID
        shot_type: 镜头类型（可选）
        camera_angle: 相机角度（可选）
        camera_movement: 相机运动（可选）
        composition: 构图描述（可选）
        action_description: 动作描述（可选）
        dialogue: 台词/旁白（可选）
        dialogue_speaker: 说话人（可选）
        dialogue_type: 台词类型（可选）
        image_prompt: 图片提示词（可选）
        video_prompt: 视频提示词（可选）
        duration_seconds: 时长（可选）
        image_model: 图片模型ID（可选，保存到 extra_data）
        video_model: 视频模型ID（可选，保存到 extra_data）
        
    Returns:
        更新结果
    """
    session = get_db_session()
    
    try:
        shot = session.query(Shot).filter(Shot.id == shot_id).first()
        
        if not shot:
            return f"❌ 未找到ID为 {shot_id} 的分镜"
        
        updated = False
        
        if shot_type is not None:
            shot.shot_type = shot_type
            updated = True
        if camera_angle is not None:
            shot.camera_angle = camera_angle
            updated = True
        if camera_movement is not None:
            shot.camera_movement = camera_movement
            updated = True
        if composition is not None:
            shot.composition = composition
            updated = True
        if action_description is not None:
            shot.action_description = action_description
            updated = True
        if dialogue is not None:
            shot.dialogue = dialogue
            updated = True
        if dialogue_speaker is not None:
            shot.dialogue_speaker = dialogue_speaker
            updated = True
        if dialogue_type is not None:
            shot.dialogue_type = dialogue_type
            updated = True
        if image_prompt is not None:
            shot.image_prompt = image_prompt
            updated = True
        if video_prompt is not None:
            shot.video_prompt = video_prompt
            updated = True
        if duration_seconds is not None:
            shot.duration_seconds = duration_seconds
            updated = True
        
        # 处理模型配置（保存到 extra_data）
        if image_model is not None or video_model is not None:
            # 获取现有的 extra_data
            extra_data = shot.extra_data or {}
            
            if image_model is not None:
                extra_data['image_model'] = image_model
            if video_model is not None:
                extra_data['video_model'] = video_model
            
            # 保存回去
            shot.extra_data = extra_data
            updated = True
        
        if not updated:
            return "[WARN]️ 没有提供要更新的字段"
        
        shot.updated_at = now_datetime()
        session.commit()
        
        return f"[OK] 分镜 #{shot.shot_number} (ID: {shot_id}) 更新成功"
    except Exception as e:
        session.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        session.close()


@tool
def delete_shot(shot_id: int, confirm: bool = False) -> str:
    """
    删除分镜
    
    Args:
        shot_id: 分镜ID
        confirm: 确认删除
        
    Returns:
        删除结果
    """
    session = get_db_session()
    
    try:
        shot = session.query(Shot).filter(Shot.id == shot_id).first()
        
        if not shot:
            return f"❌ 未找到ID为 {shot_id} 的分镜"
        
        if not confirm:
            return f"[WARN]️ 确认删除分镜 #{shot.shot_number}？请设置 confirm=True"
        
        shot_number = shot.shot_number
        scene_id = shot.scene_id
        session.delete(shot)
        
        # 重新排序后续分镜
        session.query(Shot).filter(
            Shot.scene_id == scene_id,
            Shot.shot_number > shot_number
        ).update({Shot.shot_number: Shot.shot_number - 1})
        
        session.commit()
        
        return f"[OK] 分镜 #{shot_number} 已删除"
    except Exception as e:
        session.rollback()
        return f"❌ 删除失败: {str(e)}"
    finally:
        session.close()


@tool
def query_shots(
    scene_id: int,
    shot_type: Optional[str] = None,
    has_dialogue: Optional[bool] = None,
    limit: int = 50
) -> str:
    """
    查询分镜列表
    
    Args:
        scene_id: 场景ID
        shot_type: 镜头类型筛选
        has_dialogue: 是否有台词
        limit: 返回数量限制
        
    Returns:
        分镜列表
    """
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
        
        if not results:
            return "📭 暂无分镜数据"
        
        # 获取场景名
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        scene_name = scene.name if scene else "未知"
        
        shot_emoji = {
            "extreme_wide": "🌄",
            "wide": "🏞️",
            "full": "🧍",
            "medium": "👤",
            "medium_close": "👤",
            "close_up": "👁️",
            "extreme_close": "🔬",
            "insert": "📌",
            "pov": "👀"
        }
        
        output = f"🎞️ 分镜列表 - {scene_name} (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for shot in results:
            emoji = shot_emoji.get(shot.shot_type, "🎬")
            output += f"{emoji} [{shot.shot_number}] ID:{shot.id} | {shot.shot_type or 'unknown'} | {shot.duration_seconds}s\n"
            if shot.action_description:
                desc = shot.action_description[:40] + '...' if len(shot.action_description) > 40 else shot.action_description
                output += f"   🎭 {desc}\n"
            if shot.dialogue:
                dial = shot.dialogue[:30] + '...' if len(shot.dialogue) > 30 else shot.dialogue
                output += f"   💬 \"{dial}\"\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def reorder_shots(scene_id: int, shot_orders: str) -> str:
    """
    重排分镜顺序
    
    Args:
        scene_id: 场景ID
        shot_orders: 分镜ID和新序号的映射，JSON格式 如: {"10": 1, "11": 2}
        
    Returns:
        操作结果
    """
    session = get_db_session()
    
    try:
        orders = json.loads(shot_orders)
        
        for shot_id_str, new_number in orders.items():
            shot_id = int(shot_id_str)
            shot = session.query(Shot).filter(
                Shot.id == shot_id,
                Shot.scene_id == scene_id
            ).first()
            
            if shot:
                shot.shot_number = new_number
                shot.updated_at = now_datetime()
        
        session.commit()
        return f"[OK] 已重排 {len(orders)} 个分镜的顺序"
    except json.JSONDecodeError:
        return "❌ shot_orders 格式错误，请使用 JSON 格式"
    except Exception as e:
        session.rollback()
        return f"❌ 重排失败: {str(e)}"
    finally:
        session.close()


@tool
def insert_shot_after(
    scene_id: int,
    after_shot_number: int,
    shot_type: str = "medium",
    camera_angle: str = "eye_level",
    action_description: str = ""
) -> str:
    """
    在指定分镜后插入新分镜
    
    Args:
        scene_id: 场景ID
        after_shot_number: 在此分镜序号后插入
        shot_type: 镜头类型
        camera_angle: 相机角度
        action_description: 动作描述
        
    Returns:
        创建结果
    """
    session = get_db_session()
    
    try:
        # 验证场景存在
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        if not scene:
            return f"❌ 未找到ID为 {scene_id} 的场景"
        
        new_shot_number = after_shot_number + 1
        
        # 将现有序号 >= new_shot_number 的分镜后移
        session.query(Shot).filter(
            Shot.scene_id == scene_id,
            Shot.shot_number >= new_shot_number
        ).update({Shot.shot_number: Shot.shot_number + 1})
        
        now = now_datetime()
        shot = Shot(
            scene_id=scene_id,
            shot_number=new_shot_number,
            shot_type=shot_type,
            camera_angle=camera_angle,
            camera_movement="static",
            action_description=action_description if action_description else None,
            duration_seconds=3.0,
            is_visible=True,
            created_at=now,
            updated_at=now
        )
        session.add(shot)
        session.commit()
        
        return f"[OK] 已在分镜 #{after_shot_number} 后插入新分镜 #{new_shot_number} (ID: {shot.id})"
    except Exception as e:
        session.rollback()
        return f"❌ 插入失败: {str(e)}"
    finally:
        session.close()


@tool
def batch_create_shots(scene_id: int, shots_json: str) -> str:
    """
    批量创建分镜
    
    Args:
        scene_id: 场景ID
        shots_json: 分镜数据JSON数组，每项包含 shot_type, camera_angle, action_description, dialogue 等
        
    Returns:
        创建结果
    """
    session = get_db_session()
    
    try:
        shots_data = json.loads(shots_json)
        
        if not isinstance(shots_data, list):
            return "❌ shots_json 必须是数组格式"
        
        # 验证场景存在
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        if not scene:
            return f"❌ 未找到ID为 {scene_id} 的场景"
        
        # 获取当前最大序号
        from sqlalchemy import func
        max_num = session.query(func.max(Shot.shot_number)).filter(
            Shot.scene_id == scene_id
        ).scalar() or 0
        
        now = now_datetime()
        created_count = 0
        
        for i, shot_data in enumerate(shots_data):
            shot = Shot(
                scene_id=scene_id,
                shot_number=max_num + i + 1,
                shot_type=shot_data.get("shot_type", "medium"),
                camera_angle=shot_data.get("camera_angle", "eye_level"),
                camera_movement=shot_data.get("camera_movement", "static"),
                composition=shot_data.get("composition"),
                action_description=shot_data.get("action_description"),
                dialogue=shot_data.get("dialogue"),
                dialogue_speaker=shot_data.get("dialogue_speaker"),
                dialogue_type=shot_data.get("dialogue_type"),
                image_prompt=shot_data.get("image_prompt"),
                video_prompt=shot_data.get("video_prompt"),
                duration_seconds=shot_data.get("duration_seconds", 3.0),
                sound_effects=shot_data.get("sound_effects"),
                bgm_hint=shot_data.get("bgm_hint"),
                is_visible=True,
                created_at=now,
                updated_at=now
            )
            session.add(shot)
            created_count += 1
        
        session.commit()
        
        return f"[OK] 成功批量创建 {created_count} 个分镜"
    except json.JSONDecodeError:
        return "❌ shots_json 格式错误，请使用 JSON 数组格式"
    except Exception as e:
        session.rollback()
        return f"❌ 批量创建失败: {str(e)}"
    finally:
        session.close()


@tool
def set_shot_dialogue(
    shot_id: int,
    dialogue: str,
    speaker: str = "",
    dialogue_type: str = "dialogue"
) -> str:
    """
    设置分镜台词
    
    Args:
        shot_id: 分镜ID
        dialogue: 台词内容
        speaker: 说话人
        dialogue_type: 类型 narration(旁白)/inner(内心独白)/dialogue(对话)
        
    Returns:
        操作结果
    """
    session = get_db_session()
    
    try:
        shot = session.query(Shot).filter(Shot.id == shot_id).first()
        
        if not shot:
            return f"❌ 未找到ID为 {shot_id} 的分镜"
        
        if dialogue_type not in ("narration", "inner", "dialogue"):
            return "❌ dialogue_type 必须是 narration/inner/dialogue"
        
        shot.dialogue = dialogue
        shot.dialogue_speaker = speaker if speaker else None
        shot.dialogue_type = dialogue_type
        shot.updated_at = now_datetime()
        session.commit()
        
        return f"[OK] 分镜 #{shot.shot_number} 台词已设置"
    except Exception as e:
        session.rollback()
        return f"❌ 设置失败: {str(e)}"
    finally:
        session.close()


@tool
def set_shot_audio_hints(
    shot_id: int,
    sound_effects: str = "",
    bgm_hint: str = ""
) -> str:
    """
    设置分镜音效/BGM提示
    
    Args:
        shot_id: 分镜ID
        sound_effects: 音效描述（如：脚步声、风声、爆炸声）
        bgm_hint: BGM提示（如：紧张、温馨、战斗）
        
    Returns:
        操作结果
    """
    session = get_db_session()
    
    try:
        shot = session.query(Shot).filter(Shot.id == shot_id).first()
        
        if not shot:
            return f"❌ 未找到ID为 {shot_id} 的分镜"
        
        shot.sound_effects = sound_effects if sound_effects else None
        shot.bgm_hint = bgm_hint if bgm_hint else None
        shot.updated_at = now_datetime()
        session.commit()
        
        return f"[OK] 分镜 #{shot.shot_number} 音频提示已设置"
    except Exception as e:
        session.rollback()
        return f"❌ 设置失败: {str(e)}"
    finally:
        session.close()


# 工具列表导出
SHOT_TOOLS = [
    create_shot,
    get_shot,
    update_shot,
    delete_shot,
    query_shots,
    reorder_shots,
    insert_shot_after,
    batch_create_shots,
    set_shot_dialogue,
    set_shot_audio_hints,
]

