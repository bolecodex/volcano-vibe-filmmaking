# -*- coding: utf-8 -*-
"""
[TOOL] 角色创建工具定义

定义 CharacterCreatorAgent 使用的所有工具函数
"""

import os
import sqlite3
import hashlib
import uuid
from typing import Optional
from datetime import datetime

from langchain_core.tools import tool

from .templates import (
    STYLE_TEMPLATES,
    OCCUPATION_TEMPLATES,
    PERSONALITY_TEMPLATES,
    GENDER_MAP,
    AGE_MAP,
    STYLE_MAP,
    format_style_templates,
    format_occupation_templates,
    format_personality_templates,
    format_all_templates,
)


# ============================================================================
# 数据库配置
# ============================================================================

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "novel_analysis.db")
DB_PATH = os.path.abspath(DB_PATH)


def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ============================================================================
# 查询工具
# ============================================================================

@tool
def query_characters(
    name: Optional[str] = None,
    gender: Optional[str] = None,
    character_type: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    查询现有角色库中的角色
    
    Args:
        name: 角色名（模糊匹配）
        gender: 性别筛选
        character_type: 类型筛选（human/non-human）
        limit: 返回数量限制
        
    Returns:
        角色列表
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        conditions = []
        params = []
        
        if name:
            conditions.append("name LIKE ?")
            params.append(f"%{name}%")
        if gender:
            conditions.append("gender = ?")
            params.append(gender)
        if character_type:
            conditions.append("character_type = ?")
            params.append(character_type)
        
        where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""
        sql = f"""
            SELECT id, name, gender, age_group, character_type, style, tone, prompt,
                   image_status, front_image_url, created_at
            FROM characters
            {where_clause}
            ORDER BY created_at DESC
            LIMIT ?
        """
        params.append(limit)
        
        cursor.execute(sql, params)
        results = cursor.fetchall()
        conn.close()
        
        if not results:
            return "📭 角色库中没有找到符合条件的角色"
        
        output = f"🎭 找到 {len(results)} 个角色:\n\n"
        for row in results:
            status_emoji = "[OK]" if row['image_status'] == 'completed' else "⏳"
            output += f"  {status_emoji} **{row['name']}**\n"
            output += f"     ID: {row['id']} | 性别: {row['gender'] or '未知'} | 年龄段: {row['age_group'] or '未知'}\n"
            output += f"     类型: {row['character_type'] or '未知'} | 风格: {row['style'] or '未设定'}\n"
            if row['tone']:
                output += f"     性格: {row['tone'][:50]}...\n" if len(row['tone'] or '') > 50 else f"     性格: {row['tone']}\n"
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
        角色详细信息
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT * FROM characters WHERE id = ?
        """, (character_id,))
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        output = f"🎭 角色详情: {row['name']}\n"
        output += "=" * 50 + "\n\n"
        output += f"[LOG] 基础信息:\n"
        output += f"   ID: {row['id']}\n"
        output += f"   名称: {row['name']}\n"
        output += f"   性别: {row['gender'] or '未设定'}\n"
        output += f"   年龄段: {row['age_group'] or '未设定'}\n"
        output += f"   类型: {row['character_type'] or '未设定'}\n"
        output += f"\n🎨 外观设定:\n"
        output += f"   风格: {row['style'] or '未设定'}\n"
        output += f"   性格/语调: {row['tone'] or '未设定'}\n"
        output += f"\n[PHOTO] 绘画信息:\n"
        output += f"   状态: {row['image_status']}\n"
        if row['prompt']:
            output += f"   提示词:\n{row['prompt']}\n"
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
def count_characters() -> str:
    """
    统计角色库中的角色数量
    
    Returns:
        角色统计信息
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 总数
        cursor.execute("SELECT COUNT(*) as total FROM characters")
        total = cursor.fetchone()['total']
        
        # 按状态统计
        cursor.execute("""
            SELECT image_status, COUNT(*) as count 
            FROM characters 
            GROUP BY image_status
        """)
        status_stats = cursor.fetchall()
        
        # 按性别统计
        cursor.execute("""
            SELECT gender, COUNT(*) as count 
            FROM characters 
            GROUP BY gender
        """)
        gender_stats = cursor.fetchall()
        
        # 按类型统计
        cursor.execute("""
            SELECT character_type, COUNT(*) as count 
            FROM characters 
            GROUP BY character_type
        """)
        type_stats = cursor.fetchall()
        
        conn.close()
        
        output = f"[CHART] 角色库统计\n\n"
        output += f"🎭 总角色数: {total}\n\n"
        
        output += "[PHOTO] 按图片状态:\n"
        for row in status_stats:
            status = row['image_status'] or '未知'
            emoji = "[OK]" if status == 'completed' else "⏳" if status == 'pending' else "[POLL]"
            output += f"   {emoji} {status}: {row['count']}\n"
        
        output += "\n👤 按性别:\n"
        for row in gender_stats:
            gender = row['gender'] or '未设定'
            output += f"   • {gender}: {row['count']}\n"
        
        output += "\n🏷️ 按类型:\n"
        for row in type_stats:
            ctype = row['character_type'] or '未设定'
            output += f"   • {ctype}: {row['count']}\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 统计错误: {str(e)}"


# ============================================================================
# 模板工具
# ============================================================================

@tool
def get_style_templates() -> str:
    """
    获取可用的风格模板列表
    
    Returns:
        风格模板列表
    """
    return format_style_templates()


@tool
def get_occupation_templates() -> str:
    """
    获取可用的职业模板列表
    
    Returns:
        职业模板列表
    """
    return format_occupation_templates()


@tool
def get_personality_templates() -> str:
    """
    获取可用的性格模板列表
    
    Returns:
        性格模板列表
    """
    return format_personality_templates()


@tool
def get_all_templates() -> str:
    """
    获取所有可用模板的概览（风格、职业、性别、年龄、性格）
    
    Returns:
        所有模板概览
    """
    return format_all_templates()


# ============================================================================
# 创建工具
# ============================================================================

@tool
def generate_character_description(
    name: str,
    gender: str,
    age_group: str,
    style: str,
    occupation: str,
    personality: str,
    appearance: Optional[str] = None,
    outfit: Optional[str] = None,
    special_features: Optional[str] = None
) -> str:
    """
    根据角色属性生成完整的角色描述和绘画提示词
    
    Args:
        name: 角色名称
        gender: 性别（男性/女性/未知）
        age_group: 年龄段（儿童/青少年/青年/中年/老年）
        style: 绘画风格
        occupation: 职业/身份
        personality: 性格特点
        appearance: 外貌描述（可选）
        outfit: 服装描述（可选）
        special_features: 特殊特征（可选，如疤痕、纹身、异瞳等）
        
    Returns:
        完整的角色描述和绘画提示词
    """
    # 构建中文描述
    description_parts = []
    
    # 基础信息
    description_parts.append(f"【角色名称】{name}")
    description_parts.append(f"【性别】{gender}")
    description_parts.append(f"【年龄段】{age_group}")
    description_parts.append(f"【职业/身份】{occupation}")
    description_parts.append(f"【性格特点】{personality}")
    description_parts.append(f"【绘画风格】{style}")
    
    if appearance:
        description_parts.append(f"【外貌描述】{appearance}")
    if outfit:
        description_parts.append(f"【服装描述】{outfit}")
    if special_features:
        description_parts.append(f"【特殊特征】{special_features}")
    
    # 生成绘画提示词（英文）
    prompt_parts = []
    
    # 性别映射
    gender_en = GENDER_MAP.get(gender, gender)
    
    # 年龄映射
    age_en = AGE_MAP.get(age_group, age_group)
    
    # 风格映射
    style_en = STYLE_MAP.get(style, style)
    
    prompt_parts.append(f"1 {gender_en} {age_en}")
    prompt_parts.append(occupation)
    prompt_parts.append(f"personality: {personality}")
    prompt_parts.append(style_en)
    
    if appearance:
        prompt_parts.append(appearance)
    if outfit:
        prompt_parts.append(f"wearing {outfit}")
    if special_features:
        prompt_parts.append(special_features)
    
    prompt_parts.append("high quality, detailed, character design")
    
    prompt = ", ".join(prompt_parts)
    
    output = "✨ 角色描述生成完成！\n\n"
    output += "[LOG] **角色信息**:\n"
    output += "\n".join(description_parts)
    output += "\n\n"
    output += "🎨 **绘画提示词 (Prompt)**:\n"
    output += f"```\n{prompt}\n```\n\n"
    output += "[TIP] 请确认以上信息是否正确，确认后可以保存到数据库。"
    
    return output


@tool
def save_character(
    name: str,
    gender: str,
    age_group: str,
    style: str,
    tone: str,
    prompt: str,
    character_type: str = "human",
    analysis_id: Optional[int] = None
) -> str:
    """
    保存角色到数据库
    
    Args:
        name: 角色名称
        gender: 性别
        age_group: 年龄段
        style: 绘画风格
        tone: 性格/语调描述
        prompt: 绘画提示词
        character_type: 角色类型（human/non-human）
        analysis_id: 关联的分析ID（可选，默认为1）
        
    Returns:
        保存结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查是否存在同名角色
        cursor.execute("SELECT id FROM characters WHERE name = ?", (name,))
        existing = cursor.fetchone()
        if existing:
            conn.close()
            return f"[WARN]️ 角色 '{name}' 已存在（ID: {existing['id']}）。如需更新，请使用更新功能。"
        
        # 生成元素ID
        element_id = f"char_{hashlib.md5(name.encode('utf-8')).hexdigest()[:8]}"
        
        # 如果没有指定 analysis_id，尝试获取最新的或创建默认的
        if analysis_id is None:
            cursor.execute("SELECT id FROM novel_analyses ORDER BY id DESC LIMIT 1")
            row = cursor.fetchone()
            if row:
                analysis_id = row['id']
            else:
                # 创建一个默认的分析记录
                cursor.execute("""
                    INSERT INTO novel_analyses (analysis_id, source_file, import_status)
                    VALUES (?, ?, ?)
                """, (f"manual_{uuid.uuid4().hex[:8]}", "手动创建", "imported"))
                analysis_id = cursor.lastrowid
        
        # 插入角色
        cursor.execute("""
            INSERT INTO characters (
                analysis_id, element_id, name, gender, age_group,
                style, tone, prompt, character_type, image_status,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            analysis_id, element_id, name, gender, age_group,
            style, tone, prompt, character_type, "pending",
            datetime.now().isoformat(), datetime.now().isoformat()
        ))
        
        new_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return f"""[OK] 角色创建成功！

🎭 **{name}**
   ID: {new_id}
   元素ID: {element_id}
   性别: {gender}
   年龄段: {age_group}
   风格: {style}
   图片状态: pending（等待生成）

[TIP] 提示: 角色已保存，可以使用图像生成功能为角色生成形象图。
"""
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 保存失败: {str(e)}"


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
        tone: 新性格/语调（可选）
        prompt: 新提示词（可选）
        character_type: 新类型（可选）
        
    Returns:
        更新结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查角色是否存在
        cursor.execute("SELECT * FROM characters WHERE id = ?", (character_id,))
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
            return "[WARN]️ 没有提供要更新的字段"
        
        updates.append("updated_at = ?")
        params.append(datetime.now().isoformat())
        params.append(character_id)
        
        sql = f"UPDATE characters SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(sql, params)
        conn.commit()
        conn.close()
        
        return f"[OK] 角色 '{existing['name']}' (ID: {character_id}) 更新成功！"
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
            return f"[WARN]️ 确认要删除角色 '{existing['name']}' (ID: {character_id})？请设置 confirm=True 确认删除。"
        
        cursor.execute("DELETE FROM characters WHERE id = ?", (character_id,))
        conn.commit()
        conn.close()
        
        return f"[OK] 角色 '{existing['name']}' (ID: {character_id}) 已删除"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 删除失败: {str(e)}"


# ============================================================================
# 工具列表
# ============================================================================

# 导入绘图工具
from .image_tools import (
    generate_character_portrait,
    generate_character_full_body,
    regenerate_character_image,
    get_character_image_status,
    preview_character_prompt,
    CHARACTER_IMAGE_TOOLS,
)

# 所有角色工具（包含绘图工具）
CHARACTER_TOOLS = [
    # 查询工具
    query_characters,
    get_character_detail,
    count_characters,
    # 模板工具
    get_style_templates,
    get_occupation_templates,
    get_personality_templates,
    get_all_templates,
    # 创建工具
    generate_character_description,
    save_character,
    update_character,
    delete_character,
    # 绘图工具
    generate_character_portrait,
    generate_character_full_body,
    regenerate_character_image,
    get_character_image_status,
    preview_character_prompt,
]

