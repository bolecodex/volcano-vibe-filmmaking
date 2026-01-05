# -*- coding: utf-8 -*-
"""
🎭 角色管理工具

角色的增删改查工具

实际数据库字段:
- name, gender, age_group, character_type, style, tone, prompt
- image_status, front_image_url, front_image_path
"""

import os
import sqlite3
import hashlib
from typing import Optional
from datetime import datetime

from langchain_core.tools import tool

from .project_tools import get_db, get_current_db_id, get_current_analysis_id, set_project_context


# ============================================================================
# 工具定义
# ============================================================================

@tool
def query_characters(
    name: Optional[str] = None,
    gender: Optional[str] = None,
    character_type: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    查询项目的角色列表
    
    Args:
        name: 角色名（模糊匹配）
        gender: 性别筛选
        character_type: 类型筛选（human/non-human）
        limit: 返回数量限制
        
    Returns:
        角色列表
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        conditions = ["analysis_id = ?"]
        params = [db_id]
        
        if name:
            conditions.append("name LIKE ?")
            params.append(f"%{name}%")
        if gender:
            conditions.append("gender = ?")
            params.append(gender)
        if character_type:
            conditions.append("character_type = ?")
            params.append(character_type)
        
        where_clause = " AND ".join(conditions)
        
        cursor.execute(f"""
            SELECT id, name, gender, age_group, character_type, style, tone,
                   image_status, front_image_path, created_at
            FROM characters
            WHERE {where_clause}
            ORDER BY created_at DESC
            LIMIT ?
        """, params + [limit])
        
        results = cursor.fetchall()
        conn.close()
        
        if not results:
            return f"📭 项目暂无符合条件的角色"
        
        output = f"🎭 角色列表 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for row in results:
            status_emoji = "✅" if row['image_status'] == 'completed' else "⏳"
            output += f"{status_emoji} **{row['name']}** (ID: {row['id']})\n"
            output += f"   性别: {row['gender'] or '未知'} | 年龄段: {row['age_group'] or '未知'}\n"
            output += f"   类型: {row['character_type'] or '未知'} | 风格: {row['style'] or '未设定'}\n"
            if row['tone']:
                tone_display = row['tone'][:30] + '...' if len(row['tone']) > 30 else row['tone']
                output += f"   基调: {tone_display}\n"
            output += "\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def get_character_detail(character_id: int) -> str:
    """
    获取角色详细信息
    
    Args:
        character_id: 角色ID
        
    Returns:
        角色详情
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT * FROM characters WHERE id = ?", (character_id,))
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        output = f"🎭 角色详情: {row['name']}\n"
        output += "=" * 50 + "\n\n"
        output += f"📝 基础信息:\n"
        output += f"   ID: {row['id']}\n"
        output += f"   元素ID: {row['element_id'] or '无'}\n"
        output += f"   名称: {row['name']}\n"
        output += f"   性别: {row['gender'] or '未设定'}\n"
        output += f"   年龄段: {row['age_group'] or '未设定'}\n"
        output += f"   类型: {row['character_type'] or '未设定'}\n"
        output += f"\n🎨 外观设定:\n"
        output += f"   风格: {row['style'] or '未设定'}\n"
        output += f"   基调: {row['tone'] or '未设定'}\n"
        
        output += f"\n📸 图片信息:\n"
        output += f"   状态: {row['image_status']}\n"
        if row['prompt']:
            prompt_display = row['prompt'][:100] + '...' if len(row['prompt']) > 100 else row['prompt']
            output += f"   提示词: {prompt_display}\n"
        if row['front_image_path']:
            output += f"   图片路径: {row['front_image_path']}\n"
        if row['front_image_url']:
            output += f"   图片URL: {row['front_image_url']}\n"
        
        output += f"\n⏰ 时间:\n"
        output += f"   创建时间: {row['created_at']}\n"
        output += f"   更新时间: {row['updated_at']}\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def create_character(
    name: str,
    gender: str = "未知",
    age_group: str = "青年",
    style: str = "",
    tone: str = "",
    prompt: str = "",
    character_type: str = "human"
) -> str:
    """
    创建新角色
    
    Args:
        name: 角色名称
        gender: 性别（男性/女性/未知）
        age_group: 年龄段（儿童/青少年/青年/中年/老年）
        style: 绘画风格
        tone: 角色基调
        prompt: 绘画提示词
        character_type: 角色类型（human/non-human）
        
    Returns:
        创建结果
    """
    db_id = get_current_db_id()
    analysis_id = get_current_analysis_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查是否存在同名角色
        cursor.execute(
            "SELECT id FROM characters WHERE analysis_id = ? AND name = ?",
            (db_id, name)
        )
        existing = cursor.fetchone()
        if existing:
            return f"⚠️ 角色 '{name}' 已存在（ID: {existing['id']}）。如需更新，请使用 update_character。"
        
        # 生成元素ID
        element_id = f"char_{hashlib.md5(f'{analysis_id}_{name}'.encode('utf-8')).hexdigest()[:8]}"
        
        # 插入角色
        now = datetime.now().isoformat()
        cursor.execute("""
            INSERT INTO characters (
                analysis_id, element_id, name, gender, age_group,
                style, tone, prompt, 
                character_type, image_status,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            db_id, element_id, name, gender, age_group,
            style, tone, prompt,
            character_type, "pending",
            now, now
        ))
        
        new_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return f"""✅ 角色创建成功！

🎭 **{name}**
   ID: {new_id}
   元素ID: {element_id}
   性别: {gender}
   年龄段: {age_group}
   类型: {character_type}
   风格: {style or '未设定'}
   图片状态: pending（等待生成）

💡 提示: 角色已保存，可以使用图像生成功能为角色生成形象图。
"""
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 创建失败: {str(e)}"


@tool
def update_character(
    character_id: int,
    name: Optional[str] = None,
    gender: Optional[str] = None,
    age_group: Optional[str] = None,
    style: Optional[str] = None,
    tone: Optional[str] = None,
    prompt: Optional[str] = None,
    character_type: Optional[str] = None
) -> str:
    """
    更新角色信息
    
    Args:
        character_id: 角色ID
        name: 新名称（可选）
        gender: 新性别（可选）
        age_group: 新年龄段（可选）
        style: 新风格（可选）
        tone: 新基调（可选）
        prompt: 新提示词（可选）
        character_type: 新类型（可选）
        
    Returns:
        更新结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查角色是否存在
        cursor.execute("SELECT name FROM characters WHERE id = ?", (character_id,))
        existing = cursor.fetchone()
        if not existing:
            conn.close()
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        # 构建更新语句
        updates = []
        params = []
        
        if name is not None:
            updates.append("name = ?")
            params.append(name)
        if gender is not None:
            updates.append("gender = ?")
            params.append(gender)
        if age_group is not None:
            updates.append("age_group = ?")
            params.append(age_group)
        if style is not None:
            updates.append("style = ?")
            params.append(style)
        if tone is not None:
            updates.append("tone = ?")
            params.append(tone)
        if prompt is not None:
            updates.append("prompt = ?")
            params.append(prompt)
        if character_type is not None:
            updates.append("character_type = ?")
            params.append(character_type)
        
        if not updates:
            conn.close()
            return "⚠️ 没有提供要更新的字段"
        
        updates.append("updated_at = ?")
        params.append(datetime.now().isoformat())
        params.append(character_id)
        
        sql = f"UPDATE characters SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(sql, params)
        conn.commit()
        conn.close()
        
        return f"✅ 角色 '{existing['name']}' (ID: {character_id}) 更新成功！"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 更新失败: {str(e)}"


@tool
def delete_character(character_id: int, confirm: bool = False) -> str:
    """
    删除角色
    
    Args:
        character_id: 角色ID
        confirm: 确认删除
        
    Returns:
        删除结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查角色是否存在
        cursor.execute("SELECT name FROM characters WHERE id = ?", (character_id,))
        existing = cursor.fetchone()
        if not existing:
            conn.close()
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        if not confirm:
            conn.close()
            return f"⚠️ 确认要删除角色 '{existing['name']}' (ID: {character_id})？请设置 confirm=True 确认删除。"
        
        # 删除角色
        cursor.execute("DELETE FROM characters WHERE id = ?", (character_id,))
        conn.commit()
        conn.close()
        
        return f"✅ 角色 '{existing['name']}' (ID: {character_id}) 已删除"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 删除失败: {str(e)}"


@tool
def count_characters(
    character_type: Optional[str] = None,
    gender: Optional[str] = None
) -> str:
    """
    统计角色数量
    
    Args:
        character_type: 按类型筛选
        gender: 按性别筛选
        
    Returns:
        角色统计
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        conditions = ["analysis_id = ?"]
        params = [db_id]
        
        if character_type:
            conditions.append("character_type = ?")
            params.append(character_type)
        if gender:
            conditions.append("gender = ?")
            params.append(gender)
        
        where_clause = " AND ".join(conditions)
        
        # 总数
        cursor.execute(f"SELECT COUNT(*) as count FROM characters WHERE {where_clause}", params)
        total = cursor.fetchone()['count']
        
        # 按类型统计
        cursor.execute(f"""
            SELECT character_type, COUNT(*) as count 
            FROM characters 
            WHERE analysis_id = ?
            GROUP BY character_type
        """, (db_id,))
        type_stats = cursor.fetchall()
        
        # 按性别统计
        cursor.execute(f"""
            SELECT gender, COUNT(*) as count 
            FROM characters 
            WHERE analysis_id = ?
            GROUP BY gender
        """, (db_id,))
        gender_stats = cursor.fetchall()
        
        # 按图片状态统计
        cursor.execute(f"""
            SELECT image_status, COUNT(*) as count 
            FROM characters 
            WHERE analysis_id = ?
            GROUP BY image_status
        """, (db_id,))
        status_stats = cursor.fetchall()
        
        conn.close()
        
        filter_desc = ""
        if character_type or gender:
            filters = []
            if character_type:
                filters.append(f"类型={character_type}")
            if gender:
                filters.append(f"性别={gender}")
            filter_desc = f" (筛选: {', '.join(filters)})"
        
        output = f"📊 角色统计{filter_desc}\n"
        output += "=" * 50 + "\n\n"
        output += f"🎭 总角色数: {total}\n\n"
        
        output += "🏷️ 按类型:\n"
        for row in type_stats:
            ctype = row['character_type'] or '未设定'
            output += f"   • {ctype}: {row['count']}\n"
        
        output += "\n👤 按性别:\n"
        for row in gender_stats:
            g = row['gender'] or '未设定'
            output += f"   • {g}: {row['count']}\n"
        
        output += "\n📸 按图片状态:\n"
        for row in status_stats:
            status = row['image_status'] or '未知'
            emoji = "✅" if status == 'completed' else "⏳" if status == 'pending' else "❌"
            output += f"   {emoji} {status}: {row['count']}\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 统计错误: {str(e)}"


# ============================================================================
# 工具工厂
# ============================================================================

def create_character_tools(analysis_id: str):
    """
    创建绑定项目上下文的角色工具
    
    Args:
        analysis_id: 项目 UUID
        
    Returns:
        工具列表
    """
    # 确保项目上下文已设置
    set_project_context(analysis_id)
    
    @tool
    def query_characters_bound(
        name: Optional[str] = None,
        gender: Optional[str] = None,
        character_type: Optional[str] = None,
        limit: int = 20
    ) -> str:
        """
        查询当前项目的角色列表
        
        Args:
            name: 角色名（模糊匹配）
            gender: 性别筛选
            character_type: 类型筛选（human/non-human）
            limit: 返回数量限制
        """
        return query_characters.invoke({
            "name": name,
            "gender": gender,
            "character_type": character_type,
            "limit": limit
        })
    
    @tool
    def get_character_detail_bound(character_id: int) -> str:
        """
        获取角色详细信息
        
        Args:
            character_id: 角色ID
        """
        return get_character_detail.invoke({"character_id": character_id})
    
    @tool
    def create_character_bound(
        name: str,
        gender: str = "未知",
        age_group: str = "青年",
        style: str = "",
        tone: str = "",
        prompt: str = "",
        character_type: str = "human"
    ) -> str:
        """
        在当前项目创建新角色
        
        Args:
            name: 角色名称
            gender: 性别（男性/女性/未知）
            age_group: 年龄段（儿童/青少年/青年/中年/老年）
            style: 绘画风格
            tone: 角色基调
            prompt: 绘画提示词
            character_type: 角色类型（human/non-human）
        """
        return create_character.invoke({
            "name": name,
            "gender": gender,
            "age_group": age_group,
            "style": style,
            "tone": tone,
            "prompt": prompt,
            "character_type": character_type
        })
    
    @tool
    def update_character_bound(
        character_id: int,
        name: Optional[str] = None,
        gender: Optional[str] = None,
        age_group: Optional[str] = None,
        style: Optional[str] = None,
        tone: Optional[str] = None,
        prompt: Optional[str] = None,
        character_type: Optional[str] = None
    ) -> str:
        """
        更新角色信息
        
        Args:
            character_id: 角色ID
            name: 新名称（可选）
            gender: 新性别（可选）
            age_group: 新年龄段（可选）
            style: 新风格（可选）
            tone: 新基调（可选）
            prompt: 新提示词（可选）
            character_type: 新类型（可选）
        """
        return update_character.invoke({
            "character_id": character_id,
            "name": name,
            "gender": gender,
            "age_group": age_group,
            "style": style,
            "tone": tone,
            "prompt": prompt,
            "character_type": character_type
        })
    
    @tool
    def delete_character_bound(character_id: int, confirm: bool = False) -> str:
        """
        删除角色
        
        Args:
            character_id: 角色ID
            confirm: 确认删除
        """
        return delete_character.invoke({
            "character_id": character_id,
            "confirm": confirm
        })
    
    @tool
    def count_characters_bound(
        character_type: Optional[str] = None,
        gender: Optional[str] = None
    ) -> str:
        """
        统计当前项目的角色数量
        
        Args:
            character_type: 按类型筛选
            gender: 按性别筛选
        """
        return count_characters.invoke({
            "character_type": character_type,
            "gender": gender
        })
    
    return [
        query_characters_bound,
        get_character_detail_bound,
        create_character_bound,
        update_character_bound,
        delete_character_bound,
        count_characters_bound,
    ]


# ============================================================================
# 工具列表
# ============================================================================

CHARACTER_TOOLS = [
    query_characters,
    get_character_detail,
    create_character,
    update_character,
    delete_character,
    count_characters,
]
