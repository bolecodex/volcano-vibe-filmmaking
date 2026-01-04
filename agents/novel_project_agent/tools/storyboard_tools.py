# -*- coding: utf-8 -*-
"""
🎬 场景分镜管理工具

场景和分镜的增删改查工具

实际数据库结构:
- storyboard_scenes: scene_id, scene_name, location, time_of_day, description, atmosphere
- storyboard_shots: storyboard_scene_id, shot_number, shot_type, camera_angle, camera_movement,
                    composition, image_prompt, video_prompt, image_status, image_path...
"""

import os
import sqlite3
import hashlib
from typing import Optional, List
from datetime import datetime

from langchain_core.tools import tool

from .project_tools import get_db, get_current_db_id, get_current_analysis_id, set_project_context


# ============================================================================
# 场景工具
# ============================================================================

@tool
def query_scenes(
    limit: int = 20
) -> str:
    """
    查询项目的场景列表
    
    Args:
        limit: 返回数量限制
        
    Returns:
        场景列表
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT id, scene_id, scene_name, location, time_of_day, 
                   description, atmosphere, created_at
            FROM storyboard_scenes
            WHERE analysis_id = ?
            ORDER BY scene_id
            LIMIT ?
        """, (db_id, limit))
        
        results = cursor.fetchall()
        conn.close()
        
        if not results:
            return f"📭 项目暂无场景数据"
        
        output = f"🎬 场景列表 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for row in results:
            output += f"📍 **{row['scene_name'] or '未命名场景'}** (ID: {row['id']})\n"
            output += f"   场景编号: {row['scene_id']}\n"
            if row['location']:
                output += f"   地点: {row['location']}\n"
            if row['time_of_day']:
                output += f"   时间: {row['time_of_day']}\n"
            if row['atmosphere']:
                output += f"   氛围: {row['atmosphere']}\n"
            if row['description']:
                desc = row['description'][:50] + '...' if len(row['description']) > 50 else row['description']
                output += f"   📝 {desc}\n"
            output += "\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def get_scene_detail(scene_id: int) -> str:
    """
    获取场景详细信息（包含分镜列表）
    
    Args:
        scene_id: 场景 ID (数据库主键)
        
    Returns:
        场景详情
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 获取场景信息
        cursor.execute("""
            SELECT * FROM storyboard_scenes WHERE id = ?
        """, (scene_id,))
        scene = cursor.fetchone()
        
        if not scene:
            conn.close()
            return f"❌ 未找到ID为 {scene_id} 的场景"
        
        # 获取场景下的分镜
        cursor.execute("""
            SELECT id, shot_number, shot_type, camera_angle, camera_movement,
                   composition, image_prompt, image_status
            FROM storyboard_shots
            WHERE storyboard_scene_id = ?
            ORDER BY shot_number
        """, (scene_id,))
        shots = cursor.fetchall()
        
        conn.close()
        
        output = f"🎬 场景详情: {scene['scene_name'] or '未命名'}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 ID: {scene['id']}\n"
        output += f"📍 场景编号: {scene['scene_id']}\n"
        output += f"📍 地点: {scene['location'] or '未设定'}\n"
        output += f"🕐 时间: {scene['time_of_day'] or '未设定'}\n"
        output += f"🌤️ 氛围: {scene['atmosphere'] or '未设定'}\n"
        output += f"\n📝 描述:\n{scene['description'] or '无描述'}\n"
        
        # 显示分镜列表
        output += f"\n🎞️ 分镜列表 ({len(shots)} 个):\n"
        output += "-" * 30 + "\n"
        
        if shots:
            for shot in shots:
                status_emoji = "✅" if shot['image_status'] == 'completed' else "⏳"
                output += f"  {shot['shot_number']}. {status_emoji} (ID: {shot['id']})\n"
                if shot['shot_type']:
                    output += f"      类型: {shot['shot_type']}\n"
                if shot['camera_angle']:
                    output += f"      📷 角度: {shot['camera_angle']}"
                    if shot['camera_movement']:
                        output += f" | 运动: {shot['camera_movement']}"
                    output += "\n"
                if shot['composition']:
                    comp = shot['composition'][:40] + '...' if len(shot['composition']) > 40 else shot['composition']
                    output += f"      构图: {comp}\n"
        else:
            output += "  暂无分镜\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def create_scene(
    scene_name: str,
    scene_number: int = 0,
    location: str = "",
    time_of_day: str = "",
    atmosphere: str = "",
    description: str = ""
) -> str:
    """
    创建新场景
    
    Args:
        scene_name: 场景名称
        scene_number: 场景编号（0表示自动分配）
        location: 地点
        time_of_day: 时间段（如：黎明/上午/中午/下午/黄昏/夜晚）
        atmosphere: 氛围描述
        description: 场景描述
        
    Returns:
        创建结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 如果 scene_number 为 0，自动分配
        if scene_number == 0:
            cursor.execute(
                "SELECT COALESCE(MAX(scene_id), 0) as max_id FROM storyboard_scenes WHERE analysis_id = ?",
                (db_id,)
            )
            scene_number = cursor.fetchone()['max_id'] + 1
        
        # 插入场景
        now = datetime.now().isoformat()
        cursor.execute("""
            INSERT INTO storyboard_scenes (
                analysis_id, scene_id, scene_name, location, 
                time_of_day, atmosphere, description, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            db_id, scene_number, scene_name, location,
            time_of_day, atmosphere, description, now
        ))
        
        new_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return f"""✅ 场景创建成功！

🎬 **{scene_name}**
   ID: {new_id}
   场景编号: {scene_number}
   地点: {location or '未设定'}
   时间: {time_of_day or '未设定'}
   氛围: {atmosphere or '未设定'}

💡 提示: 场景已保存，可以为此场景添加分镜。
"""
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 创建失败: {str(e)}"


@tool
def update_scene(
    scene_id: int,
    scene_name: Optional[str] = None,
    location: Optional[str] = None,
    time_of_day: Optional[str] = None,
    atmosphere: Optional[str] = None,
    description: Optional[str] = None
) -> str:
    """
    更新场景信息
    
    Args:
        scene_id: 场景 ID (数据库主键)
        scene_name: 新名称（可选）
        location: 新地点（可选）
        time_of_day: 新时间段（可选）
        atmosphere: 新氛围（可选）
        description: 新描述（可选）
        
    Returns:
        更新结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查场景是否存在
        cursor.execute("SELECT scene_name FROM storyboard_scenes WHERE id = ?", (scene_id,))
        existing = cursor.fetchone()
        if not existing:
            conn.close()
            return f"❌ 未找到ID为 {scene_id} 的场景"
        
        # 构建更新语句
        updates = []
        params = []
        
        if scene_name is not None:
            updates.append("scene_name = ?")
            params.append(scene_name)
        if location is not None:
            updates.append("location = ?")
            params.append(location)
        if time_of_day is not None:
            updates.append("time_of_day = ?")
            params.append(time_of_day)
        if atmosphere is not None:
            updates.append("atmosphere = ?")
            params.append(atmosphere)
        if description is not None:
            updates.append("description = ?")
            params.append(description)
        
        if not updates:
            conn.close()
            return "⚠️ 没有提供要更新的字段"
        
        params.append(scene_id)
        
        sql = f"UPDATE storyboard_scenes SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(sql, params)
        conn.commit()
        conn.close()
        
        return f"✅ 场景 '{existing['scene_name']}' (ID: {scene_id}) 更新成功！"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 更新失败: {str(e)}"


@tool
def delete_scene(scene_id: int, confirm: bool = False) -> str:
    """
    删除场景（会同时删除场景下的所有分镜）
    
    Args:
        scene_id: 场景 ID (数据库主键)
        confirm: 确认删除
        
    Returns:
        删除结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查场景是否存在
        cursor.execute("SELECT scene_name FROM storyboard_scenes WHERE id = ?", (scene_id,))
        existing = cursor.fetchone()
        if not existing:
            conn.close()
            return f"❌ 未找到ID为 {scene_id} 的场景"
        
        # 检查是否有分镜
        cursor.execute("SELECT COUNT(*) as count FROM storyboard_shots WHERE storyboard_scene_id = ?", (scene_id,))
        shot_count = cursor.fetchone()['count']
        
        if not confirm:
            warning = f"⚠️ 确认要删除场景 '{existing['scene_name']}' (ID: {scene_id})？"
            if shot_count > 0:
                warning += f"\n⚠️ 警告: 该场景下有 {shot_count} 个分镜，将一并删除！"
            warning += "\n请设置 confirm=True 确认删除。"
            conn.close()
            return warning
        
        # 删除关联的分镜（级联删除会自动处理，但手动删除更安全）
        cursor.execute("DELETE FROM storyboard_shots WHERE storyboard_scene_id = ?", (scene_id,))
        deleted_shots = cursor.rowcount
        
        # 删除场景
        cursor.execute("DELETE FROM storyboard_scenes WHERE id = ?", (scene_id,))
        conn.commit()
        conn.close()
        
        result = f"✅ 场景 '{existing['scene_name']}' (ID: {scene_id}) 已删除"
        if deleted_shots > 0:
            result += f"\n   同时删除了 {deleted_shots} 个分镜"
        
        return result
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 删除失败: {str(e)}"


# ============================================================================
# 分镜工具
# ============================================================================

@tool
def query_shots(
    scene_id: Optional[int] = None,
    limit: int = 50
) -> str:
    """
    查询分镜列表
    
    Args:
        scene_id: 场景 ID 筛选（可选）
        limit: 返回数量限制
        
    Returns:
        分镜列表
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        if scene_id:
            # 按场景筛选
            cursor.execute("""
                SELECT s.id, s.shot_number, s.shot_type, s.camera_angle,
                       s.camera_movement, s.composition, s.image_status, s.storyboard_scene_id,
                       sc.scene_name
                FROM storyboard_shots s
                JOIN storyboard_scenes sc ON s.storyboard_scene_id = sc.id
                WHERE sc.id = ?
                ORDER BY s.shot_number
                LIMIT ?
            """, (scene_id, limit))
        else:
            # 查询项目所有分镜
            cursor.execute("""
                SELECT s.id, s.shot_number, s.shot_type, s.camera_angle,
                       s.camera_movement, s.composition, s.image_status, s.storyboard_scene_id,
                       sc.scene_name
                FROM storyboard_shots s
                JOIN storyboard_scenes sc ON s.storyboard_scene_id = sc.id
                WHERE sc.analysis_id = ?
                ORDER BY sc.scene_id, s.shot_number
                LIMIT ?
            """, (db_id, limit))
        
        results = cursor.fetchall()
        conn.close()
        
        if not results:
            msg = "项目"
            if scene_id:
                msg = f"场景 {scene_id}"
            return f"📭 {msg} 暂无分镜数据"
        
        output = f"🎞️ 分镜列表 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        current_scene = None
        for row in results:
            # 显示场景分组
            if row['storyboard_scene_id'] != current_scene:
                current_scene = row['storyboard_scene_id']
                scene_name = row['scene_name'] or f"场景 {current_scene}"
                output += f"🎬 {scene_name}\n"
                output += "-" * 30 + "\n"
            
            status_emoji = "✅" if row['image_status'] == 'completed' else "⏳"
            output += f"  {row['shot_number']}. {status_emoji} (ID: {row['id']})\n"
            if row['shot_type']:
                output += f"     类型: {row['shot_type']}\n"
            if row['camera_angle']:
                output += f"     📷 镜头: {row['camera_angle']}"
                if row['camera_movement']:
                    output += f" | 运动: {row['camera_movement']}"
                output += "\n"
            if row['composition']:
                comp = row['composition'][:40] + '...' if len(row['composition']) > 40 else row['composition']
                output += f"     构图: {comp}\n"
            output += "\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def get_shot_detail(shot_id: int) -> str:
    """
    获取分镜详细信息
    
    Args:
        shot_id: 分镜ID
        
    Returns:
        分镜详情
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT s.*, sc.scene_name
            FROM storyboard_shots s
            LEFT JOIN storyboard_scenes sc ON s.storyboard_scene_id = sc.id
            WHERE s.id = ?
        """, (shot_id,))
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return f"❌ 未找到ID为 {shot_id} 的分镜"
        
        output = f"🎞️ 分镜详情 #{row['shot_number']}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 ID: {row['id']}\n"
        output += f"🎬 所属场景: {row['scene_name'] or row['storyboard_scene_id'] or '未关联'}\n"
        output += f"📊 序号: {row['shot_number']}\n"
        output += f"🎭 类型: {row['shot_type'] or '未设定'}\n"
        
        output += f"\n📷 镜头信息:\n"
        output += f"   角度: {row['camera_angle'] or '未设定'}\n"
        output += f"   运动: {row['camera_movement'] or '未设定'}\n"
        
        if row['composition']:
            output += f"\n📐 构图:\n{row['composition']}\n"
        
        if row['image_prompt']:
            output += f"\n🎯 图像提示词:\n```\n{row['image_prompt']}\n```\n"
        
        if row['video_prompt']:
            output += f"\n🎬 视频提示词:\n```\n{row['video_prompt']}\n```\n"
        
        output += f"\n📸 图片状态: {row['image_status']}\n"
        if row['image_path']:
            output += f"🖼️ 图片路径: {row['image_path']}\n"
        if row['image_url']:
            output += f"🔗 图片URL: {row['image_url']}\n"
        
        output += f"\n🎬 视频状态: {row['video_status'] or '未生成'}\n"
        if row['video_path']:
            output += f"📹 视频路径: {row['video_path']}\n"
        
        output += f"\n⏰ 创建时间: {row['created_at']}\n"
        output += f"⏰ 更新时间: {row['updated_at']}\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def create_shot(
    scene_id: int,
    shot_type: str = "",
    camera_angle: str = "",
    camera_movement: str = "",
    composition: str = "",
    image_prompt: str = "",
    video_prompt: str = "",
    position: Optional[int] = None,
    after_shot_id: Optional[int] = None
) -> str:
    """
    创建新分镜（支持在指定位置插入）
    
    Args:
        scene_id: 场景 ID (数据库主键)
        shot_type: 分镜类型（如：establishing/action/dialogue/reaction）
        camera_angle: 镜头角度（远景/中景/近景/特写）
        camera_movement: 镜头运动（推/拉/摇/移/跟）
        composition: 构图描述
        image_prompt: 图像生成提示词
        video_prompt: 视频生成提示词
        position: 插入位置（可选，不指定则添加到末尾）
        after_shot_id: 在此分镜之后插入（可选，优先于 position）
        
    Returns:
        创建结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查场景是否存在
        cursor.execute("SELECT scene_name FROM storyboard_scenes WHERE id = ?", (scene_id,))
        scene = cursor.fetchone()
        if not scene:
            conn.close()
            return f"❌ 未找到ID为 {scene_id} 的场景"
        
        # 确定插入位置
        insert_position = None
        
        if after_shot_id:
            # 在指定分镜之后插入
            cursor.execute(
                "SELECT shot_number FROM storyboard_shots WHERE id = ? AND storyboard_scene_id = ?",
                (after_shot_id, scene_id)
            )
            target = cursor.fetchone()
            if not target:
                conn.close()
                return f"❌ 未找到ID为 {after_shot_id} 的分镜，或该分镜不属于场景 {scene_id}"
            insert_position = target['shot_number'] + 1
        elif position is not None:
            insert_position = position
        
        if insert_position is not None:
            # 插入模式：将后续分镜的序号 +1
            cursor.execute("""
                UPDATE storyboard_shots 
                SET shot_number = shot_number + 1, updated_at = ?
                WHERE storyboard_scene_id = ? AND shot_number >= ?
            """, (datetime.now().isoformat(), scene_id, insert_position))
            new_number = insert_position
        else:
            # 追加模式：获取最大序号 +1
            cursor.execute(
                "SELECT COALESCE(MAX(shot_number), 0) as max_num FROM storyboard_shots WHERE storyboard_scene_id = ?",
                (scene_id,)
            )
            new_number = cursor.fetchone()['max_num'] + 1
        
        # 插入分镜
        now = datetime.now().isoformat()
        cursor.execute("""
            INSERT INTO storyboard_shots (
                storyboard_scene_id, shot_number,
                shot_type, camera_angle, camera_movement,
                composition, image_prompt, video_prompt,
                image_status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            scene_id, new_number,
            shot_type, camera_angle, camera_movement,
            composition, image_prompt, video_prompt,
            "pending", now, now
        ))
        
        new_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        insert_msg = ""
        if after_shot_id:
            insert_msg = f"（插入到分镜 {after_shot_id} 之后）"
        elif position is not None:
            insert_msg = f"（插入到位置 {position}）"
        
        return f"""✅ 分镜创建成功！{insert_msg}

🎞️ **分镜 #{new_number}**
   ID: {new_id}
   场景: {scene['scene_name'] or scene_id}
   类型: {shot_type or '未设定'}
   镜头: {camera_angle or '未设定'}

💡 提示: 分镜已保存，可以为此分镜生成图片。
"""
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 创建失败: {str(e)}"


@tool
def update_shot(
    shot_id: int,
    shot_type: Optional[str] = None,
    camera_angle: Optional[str] = None,
    camera_movement: Optional[str] = None,
    composition: Optional[str] = None,
    image_prompt: Optional[str] = None,
    video_prompt: Optional[str] = None
) -> str:
    """
    更新分镜信息
    
    Args:
        shot_id: 分镜ID
        shot_type: 新类型（可选）
        camera_angle: 新镜头角度（可选）
        camera_movement: 新镜头运动（可选）
        composition: 新构图描述（可选）
        image_prompt: 新图像提示词（可选）
        video_prompt: 新视频提示词（可选）
        
    Returns:
        更新结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查分镜是否存在
        cursor.execute("SELECT shot_number, storyboard_scene_id FROM storyboard_shots WHERE id = ?", (shot_id,))
        existing = cursor.fetchone()
        if not existing:
            conn.close()
            return f"❌ 未找到ID为 {shot_id} 的分镜"
        
        # 构建更新语句
        updates = []
        params = []
        
        if shot_type is not None:
            updates.append("shot_type = ?")
            params.append(shot_type)
        if camera_angle is not None:
            updates.append("camera_angle = ?")
            params.append(camera_angle)
        if camera_movement is not None:
            updates.append("camera_movement = ?")
            params.append(camera_movement)
        if composition is not None:
            updates.append("composition = ?")
            params.append(composition)
        if image_prompt is not None:
            updates.append("image_prompt = ?")
            params.append(image_prompt)
        if video_prompt is not None:
            updates.append("video_prompt = ?")
            params.append(video_prompt)
        
        if not updates:
            conn.close()
            return "⚠️ 没有提供要更新的字段"
        
        updates.append("updated_at = ?")
        params.append(datetime.now().isoformat())
        params.append(shot_id)
        
        sql = f"UPDATE storyboard_shots SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(sql, params)
        conn.commit()
        conn.close()
        
        return f"✅ 分镜 #{existing['shot_number']} (ID: {shot_id}) 更新成功！"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 更新失败: {str(e)}"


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
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查分镜是否存在
        cursor.execute("SELECT shot_number, storyboard_scene_id FROM storyboard_shots WHERE id = ?", (shot_id,))
        existing = cursor.fetchone()
        if not existing:
            conn.close()
            return f"❌ 未找到ID为 {shot_id} 的分镜"
        
        if not confirm:
            conn.close()
            return f"⚠️ 确认要删除分镜 #{existing['shot_number']} (ID: {shot_id})？请设置 confirm=True 确认删除。"
        
        scene_id = existing['storyboard_scene_id']
        deleted_number = existing['shot_number']
        
        # 删除分镜
        cursor.execute("DELETE FROM storyboard_shots WHERE id = ?", (shot_id,))
        
        # 更新后续分镜的序号
        cursor.execute("""
            UPDATE storyboard_shots 
            SET shot_number = shot_number - 1, updated_at = ?
            WHERE storyboard_scene_id = ? AND shot_number > ?
        """, (datetime.now().isoformat(), scene_id, deleted_number))
        
        conn.commit()
        conn.close()
        
        return f"✅ 分镜 #{deleted_number} (ID: {shot_id}) 已删除，后续分镜序号已自动调整"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 删除失败: {str(e)}"


@tool
def reorder_shots(scene_id: int, shot_ids: str) -> str:
    """
    重新排列分镜顺序
    
    Args:
        scene_id: 场景 ID (数据库主键)
        shot_ids: 分镜ID列表，按新顺序排列（逗号分隔，如 "5,3,7,2"）
        
    Returns:
        重排结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 解析分镜ID列表
        try:
            id_list = [int(x.strip()) for x in shot_ids.split(',')]
        except ValueError:
            conn.close()
            return "❌ shot_ids 格式错误，请使用逗号分隔的数字列表，如 '5,3,7,2'"
        
        # 验证所有分镜都属于该场景
        cursor.execute(
            "SELECT id FROM storyboard_shots WHERE storyboard_scene_id = ?",
            (scene_id,)
        )
        existing_ids = {row['id'] for row in cursor.fetchall()}
        
        invalid_ids = set(id_list) - existing_ids
        if invalid_ids:
            conn.close()
            return f"❌ 以下分镜ID不属于场景 {scene_id}: {invalid_ids}"
        
        # 更新顺序
        now = datetime.now().isoformat()
        for new_number, shot_id in enumerate(id_list, 1):
            cursor.execute(
                "UPDATE storyboard_shots SET shot_number = ?, updated_at = ? WHERE id = ?",
                (new_number, now, shot_id)
            )
        
        conn.commit()
        conn.close()
        
        return f"✅ 已重新排列 {len(id_list)} 个分镜的顺序"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 重排失败: {str(e)}"


# ============================================================================
# 工具工厂
# ============================================================================

def create_storyboard_tools(analysis_id: str):
    """
    创建绑定项目上下文的分镜工具
    
    Args:
        analysis_id: 项目 UUID
        
    Returns:
        工具列表
    """
    # 确保项目上下文已设置
    set_project_context(analysis_id)
    
    @tool
    def query_scenes_bound(limit: int = 20) -> str:
        """
        查询当前项目的场景列表
        
        Args:
            limit: 返回数量限制
        """
        return query_scenes.invoke({"limit": limit})
    
    @tool
    def get_scene_detail_bound(scene_id: int) -> str:
        """
        获取场景详细信息（包含分镜列表）
        
        Args:
            scene_id: 场景 ID
        """
        return get_scene_detail.invoke({"scene_id": scene_id})
    
    @tool
    def create_scene_bound(
        scene_name: str,
        scene_number: int = 0,
        location: str = "",
        time_of_day: str = "",
        atmosphere: str = "",
        description: str = ""
    ) -> str:
        """
        在当前项目创建新场景
        
        Args:
            scene_name: 场景名称
            scene_number: 场景编号（0表示自动分配）
            location: 地点
            time_of_day: 时间段（黎明/上午/中午/下午/黄昏/夜晚）
            atmosphere: 氛围描述
            description: 场景描述
        """
        return create_scene.invoke({
            "scene_name": scene_name,
            "scene_number": scene_number,
            "location": location,
            "time_of_day": time_of_day,
            "atmosphere": atmosphere,
            "description": description
        })
    
    @tool
    def update_scene_bound(
        scene_id: int,
        scene_name: Optional[str] = None,
        location: Optional[str] = None,
        time_of_day: Optional[str] = None,
        atmosphere: Optional[str] = None,
        description: Optional[str] = None
    ) -> str:
        """
        更新场景信息
        
        Args:
            scene_id: 场景 ID
            scene_name: 新名称（可选）
            location: 新地点（可选）
            time_of_day: 新时间段（可选）
            atmosphere: 新氛围（可选）
            description: 新描述（可选）
        """
        return update_scene.invoke({
            "scene_id": scene_id,
            "scene_name": scene_name,
            "location": location,
            "time_of_day": time_of_day,
            "atmosphere": atmosphere,
            "description": description
        })
    
    @tool
    def delete_scene_bound(scene_id: int, confirm: bool = False) -> str:
        """
        删除场景（会同时删除场景下的所有分镜）
        
        Args:
            scene_id: 场景 ID
            confirm: 确认删除
        """
        return delete_scene.invoke({"scene_id": scene_id, "confirm": confirm})
    
    @tool
    def query_shots_bound(scene_id: Optional[int] = None, limit: int = 50) -> str:
        """
        查询分镜列表
        
        Args:
            scene_id: 场景 ID 筛选（可选）
            limit: 返回数量限制
        """
        return query_shots.invoke({
            "scene_id": scene_id,
            "limit": limit
        })
    
    @tool
    def get_shot_detail_bound(shot_id: int) -> str:
        """
        获取分镜详细信息
        
        Args:
            shot_id: 分镜ID
        """
        return get_shot_detail.invoke({"shot_id": shot_id})
    
    @tool
    def create_shot_bound(
        scene_id: int,
        shot_type: str = "",
        camera_angle: str = "",
        camera_movement: str = "",
        composition: str = "",
        image_prompt: str = "",
        video_prompt: str = "",
        position: Optional[int] = None,
        after_shot_id: Optional[int] = None
    ) -> str:
        """
        创建新分镜（支持在指定位置插入）
        
        Args:
            scene_id: 场景 ID
            shot_type: 分镜类型
            camera_angle: 镜头角度（远景/中景/近景/特写）
            camera_movement: 镜头运动（推/拉/摇/移/跟）
            composition: 构图描述
            image_prompt: 图像生成提示词
            video_prompt: 视频生成提示词
            position: 插入位置（可选，不指定则添加到末尾）
            after_shot_id: 在此分镜之后插入（可选）
        """
        return create_shot.invoke({
            "scene_id": scene_id,
            "shot_type": shot_type,
            "camera_angle": camera_angle,
            "camera_movement": camera_movement,
            "composition": composition,
            "image_prompt": image_prompt,
            "video_prompt": video_prompt,
            "position": position,
            "after_shot_id": after_shot_id
        })
    
    @tool
    def update_shot_bound(
        shot_id: int,
        shot_type: Optional[str] = None,
        camera_angle: Optional[str] = None,
        camera_movement: Optional[str] = None,
        composition: Optional[str] = None,
        image_prompt: Optional[str] = None,
        video_prompt: Optional[str] = None
    ) -> str:
        """
        更新分镜信息
        
        Args:
            shot_id: 分镜ID
            shot_type: 新类型（可选）
            camera_angle: 新镜头角度（可选）
            camera_movement: 新镜头运动（可选）
            composition: 新构图描述（可选）
            image_prompt: 新图像提示词（可选）
            video_prompt: 新视频提示词（可选）
        """
        return update_shot.invoke({
            "shot_id": shot_id,
            "shot_type": shot_type,
            "camera_angle": camera_angle,
            "camera_movement": camera_movement,
            "composition": composition,
            "image_prompt": image_prompt,
            "video_prompt": video_prompt
        })
    
    @tool
    def delete_shot_bound(shot_id: int, confirm: bool = False) -> str:
        """
        删除分镜
        
        Args:
            shot_id: 分镜ID
            confirm: 确认删除
        """
        return delete_shot.invoke({"shot_id": shot_id, "confirm": confirm})
    
    @tool
    def reorder_shots_bound(scene_id: int, shot_ids: str) -> str:
        """
        重新排列分镜顺序
        
        Args:
            scene_id: 场景 ID
            shot_ids: 分镜ID列表，按新顺序排列（逗号分隔，如 "5,3,7,2"）
        """
        return reorder_shots.invoke({"scene_id": scene_id, "shot_ids": shot_ids})
    
    return [
        query_scenes_bound,
        get_scene_detail_bound,
        create_scene_bound,
        update_scene_bound,
        delete_scene_bound,
        query_shots_bound,
        get_shot_detail_bound,
        create_shot_bound,
        update_shot_bound,
        delete_shot_bound,
        reorder_shots_bound,
    ]


# ============================================================================
# 工具列表
# ============================================================================

STORYBOARD_TOOLS = [
    query_scenes,
    get_scene_detail,
    create_scene,
    update_scene,
    delete_scene,
    query_shots,
    get_shot_detail,
    create_shot,
    update_shot,
    delete_shot,
    reorder_shots,
]
