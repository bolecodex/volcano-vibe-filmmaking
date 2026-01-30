# -*- coding: utf-8 -*-
"""
🎭 角色管理工具

角色的增删改查工具
"""

import json
from typing import Optional

from langchain_core.tools import tool

from .base_tools import (
    get_db_session, get_current_db_id, get_current_project_id,
    now_datetime, Character, PublicCharacter
)


@tool
def create_character(
    name: str,
    gender: str = "未知",
    age: str = "",
    role_type: str = "minor",
    personality: str = "",
    appearance: str = "",
    background: str = "",
    abilities: str = "",
    prompt: str = ""
) -> str:
    """
    创建新角色
    
    Args:
        name: 角色名称（必填）
        gender: 性别（男/女/未知）
        age: 年龄/年龄段（如：18岁/青年/少年）
        role_type: 角色类型 (protagonist/supporting/minor/extra)
        personality: 性格特点
        appearance: 外貌描述
        background: 背景故事
        abilities: 能力/技能
        prompt: 绘画提示词
        
    Returns:
        创建结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        # 检查是否存在同名角色
        existing = session.query(Character).filter(
            Character.project_id == db_id,
            Character.name == name
        ).first()
        
        if existing:
            return f"[WARN]️ 角色 '{name}' 已存在，请使用 update_character 更新"
        
        now = now_datetime()
        character = Character(
            project_id=db_id,
            name=name,
            gender=gender,
            age=age if age else None,
            role_type=role_type,
            personality=personality if personality else None,
            appearance=appearance if appearance else None,
            background=background if background else None,
            abilities=abilities if abilities else None,
            prompt=prompt if prompt else None,
            sort_order=0,
            is_visible=True,
            created_at=now,
            updated_at=now
        )
        session.add(character)
        session.commit()
        
        role_labels = {
            "protagonist": "主角",
            "supporting": "配角",
            "minor": "次要角色",
            "extra": "群演"
        }
        
        return f"""[OK] 角色创建成功！

🎭 **{name}**
   ID: {character.id}
   类型: {role_labels.get(role_type, role_type)}
   性别: {gender}
   年龄: {age or '未设置'}

[TIP] 提示: 角色已保存，可以为角色生成形象图。
"""
    except Exception as e:
        session.rollback()
        return f"❌ 创建失败: {str(e)}"
    finally:
        session.close()


@tool
def get_character(character_id: int) -> str:
    """
    获取角色详细信息
    
    Args:
        character_id: 角色ID（数据库主键）
        
    Returns:
        角色详情
    """
    session = get_db_session()
    
    try:
        character = session.query(Character).filter(
            Character.id == character_id
        ).first()
        
        if not character:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        output = f"🎭 角色详情: {character.name}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 ID: {character.id}\n"
        output += f"👤 性别: {character.gender or '未设置'}\n"
        output += f"📅 年龄: {character.age or '未设置'}\n"
        output += f"🏷️ 类型: {character.role_type or '未设置'}\n"
        
        if character.name_aliases:
            output += f"📛 别名: {', '.join(character.name_aliases)}\n"
        
        output += f"\n💬 性格特点:\n{character.personality or '未设置'}\n"
        output += f"\n👁️ 外貌描述:\n{character.appearance or '未设置'}\n"
        output += f"\n📖 背景故事:\n{character.background or '未设置'}\n"
        
        if character.abilities:
            output += f"\n⚡ 能力/技能:\n{character.abilities}\n"
        
        if character.prompt:
            output += f"\n🎨 绘画提示词:\n```\n{character.prompt}\n```\n"
        
        if character.voice_description:
            output += f"\n🎤 声音描述: {character.voice_description}\n"
        if character.voice_id:
            output += f"🔊 语音ID: {character.voice_id}\n"
        
        return output
    finally:
        session.close()


@tool
def update_character(
    character_id: int,
    name: Optional[str] = None,
    gender: Optional[str] = None,
    age: Optional[str] = None,
    role_type: Optional[str] = None,
    personality: Optional[str] = None,
    appearance: Optional[str] = None,
    background: Optional[str] = None,
    abilities: Optional[str] = None,
    prompt: Optional[str] = None
) -> str:
    """
    更新角色信息
    
    Args:
        character_id: 角色ID（数据库主键）
        name: 新名称（可选）
        gender: 新性别（可选）
        age: 新年龄（可选）
        role_type: 新类型 protagonist/supporting/minor/extra（可选）
        personality: 新性格（可选）
        appearance: 新外貌（可选）
        background: 新背景（可选）
        abilities: 新能力（可选）
        prompt: 新提示词（可选）
        
    Returns:
        更新结果
    """
    session = get_db_session()
    
    try:
        character = session.query(Character).filter(
            Character.id == character_id
        ).first()
        
        if not character:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        old_name = character.name
        updated = False
        
        if name is not None:
            character.name = name
            updated = True
        if gender is not None:
            character.gender = gender
            updated = True
        if age is not None:
            character.age = age
            updated = True
        if role_type is not None:
            character.role_type = role_type
            updated = True
        if personality is not None:
            character.personality = personality
            updated = True
        if appearance is not None:
            character.appearance = appearance
            updated = True
        if background is not None:
            character.background = background
            updated = True
        if abilities is not None:
            character.abilities = abilities
            updated = True
        if prompt is not None:
            character.prompt = prompt
            updated = True
        
        if not updated:
            return "[WARN]️ 没有提供要更新的字段"
        
        character.updated_at = now_datetime()
        session.commit()
        
        return f"[OK] 角色 '{old_name}' (ID: {character_id}) 更新成功"
    except Exception as e:
        session.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        session.close()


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
    session = get_db_session()
    
    try:
        character = session.query(Character).filter(
            Character.id == character_id
        ).first()
        
        if not character:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        if not confirm:
            return f"[WARN]️ 确认删除角色 '{character.name}'？请设置 confirm=True"
        
        char_name = character.name
        session.delete(character)
        session.commit()
        
        return f"[OK] 角色 '{char_name}' 已删除"
    except Exception as e:
        session.rollback()
        return f"❌ 删除失败: {str(e)}"
    finally:
        session.close()


@tool
def query_characters(
    name: Optional[str] = None,
    role_type: Optional[str] = None,
    gender: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    查询角色列表
    
    Args:
        name: 角色名（模糊匹配）
        role_type: 类型筛选 protagonist/supporting/minor/extra
        gender: 性别筛选
        limit: 返回数量限制
        
    Returns:
        角色列表
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        query = session.query(Character).filter(
            Character.project_id == db_id,
            Character.is_visible == True
        )
        
        if name:
            query = query.filter(Character.name.like(f"%{name}%"))
        if role_type:
            query = query.filter(Character.role_type == role_type)
        if gender:
            query = query.filter(Character.gender == gender)
        
        query = query.order_by(Character.sort_order, Character.id).limit(limit)
        results = query.all()
        
        if not results:
            return "📭 暂无角色数据"
        
        role_emoji = {
            "protagonist": "⭐",
            "supporting": "🌟",
            "minor": "👤",
            "extra": "👥"
        }
        
        output = f"🎭 角色列表 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for char in results:
            emoji = role_emoji.get(char.role_type, "👤")
            output += f"{emoji} **{char.name}** (ID: {char.id})\n"
            output += f"   性别: {char.gender or '未知'} | 年龄: {char.age or '未知'}\n"
            if char.personality:
                p = char.personality[:30] + '...' if len(char.personality) > 30 else char.personality
                output += f"   性格: {p}\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def count_characters(
    role_type: Optional[str] = None,
    gender: Optional[str] = None
) -> str:
    """
    统计角色数量
    
    Args:
        role_type: 按类型筛选
        gender: 按性别筛选
        
    Returns:
        角色统计
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        from sqlalchemy import func
        
        # 按类型统计
        type_stats = session.query(
            Character.role_type,
            func.count(Character.id)
        ).filter(
            Character.project_id == db_id
        ).group_by(Character.role_type).all()
        
        type_dict = {role or '未设置': count for role, count in type_stats}
        
        # 按性别统计
        gender_stats = session.query(
            Character.gender,
            func.count(Character.id)
        ).filter(
            Character.project_id == db_id
        ).group_by(Character.gender).all()
        
        gender_dict = {g or '未设置': count for g, count in gender_stats}
        
        total = sum(type_dict.values())
        
        output = f"[CHART] 角色统计\n"
        output += "=" * 50 + "\n\n"
        output += f"🎭 总数: {total}\n\n"
        
        output += "🏷️ 按类型:\n"
        role_labels = {"protagonist": "主角", "supporting": "配角", "minor": "次要", "extra": "群演"}
        for role, count in type_dict.items():
            label = role_labels.get(role, role)
            output += f"   • {label}: {count}\n"
        
        output += "\n👤 按性别:\n"
        for g, count in gender_dict.items():
            output += f"   • {g}: {count}\n"
        
        return output
    finally:
        session.close()


@tool
def add_character_alias(character_id: int, alias: str) -> str:
    """
    为角色添加别名
    
    Args:
        character_id: 角色ID
        alias: 别名
        
    Returns:
        操作结果
    """
    session = get_db_session()
    
    try:
        character = session.query(Character).filter(
            Character.id == character_id
        ).first()
        
        if not character:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        # 获取现有别名
        aliases = character.name_aliases or []
        
        if alias in aliases:
            return f"[WARN]️ 别名 '{alias}' 已存在"
        
        aliases.append(alias)
        character.name_aliases = aliases
        character.updated_at = now_datetime()
        session.commit()
        
        return f"[OK] 已为角色 '{character.name}' 添加别名 '{alias}'"
    except Exception as e:
        session.rollback()
        return f"❌ 添加失败: {str(e)}"
    finally:
        session.close()


@tool
def set_character_voice(
    character_id: int,
    voice_id: str = "",
    voice_description: str = "",
    voice_sample_url: str = ""
) -> str:
    """
    设置角色语音信息
    
    Args:
        character_id: 角色ID
        voice_id: 语音合成ID
        voice_description: 声音描述（如：低沉沙哑/清脆甜美）
        voice_sample_url: 语音样本URL
        
    Returns:
        操作结果
    """
    session = get_db_session()
    
    try:
        character = session.query(Character).filter(
            Character.id == character_id
        ).first()
        
        if not character:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        character.voice_id = voice_id if voice_id else None
        character.voice_description = voice_description if voice_description else None
        character.voice_sample_url = voice_sample_url if voice_sample_url else None
        character.updated_at = now_datetime()
        session.commit()
        
        return f"[OK] 角色 '{character.name}' 语音信息已更新"
    except Exception as e:
        session.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        session.close()


@tool
def import_from_public_character(public_character_id: int) -> str:
    """
    从公共角色库导入角色到当前项目
    
    Args:
        public_character_id: 公共库角色ID
        
    Returns:
        导入结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        # 获取公共角色信息
        pub = session.query(PublicCharacter).filter(
            PublicCharacter.id == public_character_id
        ).first()
        
        if not pub:
            return f"❌ 公共库中未找到ID为 {public_character_id} 的角色"
        
        now = now_datetime()
        
        # 导入到项目
        character = Character(
            project_id=db_id,
            source_public_id=public_character_id,
            name=pub.name,
            gender=pub.gender,
            age=pub.age,
            personality=pub.personality,
            appearance=pub.appearance,
            background=pub.background,
            abilities=pub.abilities,
            prompt=pub.prompt,
            voice_description=pub.voice_description,
            is_visible=True,
            created_at=now,
            updated_at=now
        )
        session.add(character)
        
        # 更新使用次数
        pub.usage_count = (pub.usage_count or 0) + 1
        
        session.commit()
        
        return f"[OK] 已从公共库导入角色 '{pub.name}' (新ID: {character.id})"
    except Exception as e:
        session.rollback()
        return f"❌ 导入失败: {str(e)}"
    finally:
        session.close()


@tool
def publish_character_to_public(character_id: int, tags: str = "") -> str:
    """
    将项目角色发布到公共库
    
    Args:
        character_id: 角色ID
        tags: 标签（逗号分隔，如：男主,热血,玄幻）
        
    Returns:
        发布结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        character = session.query(Character).filter(
            Character.id == character_id
        ).first()
        
        if not character:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        # 处理标签
        tags_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
        
        now = now_datetime()
        
        pub_char = PublicCharacter(
            name=character.name,
            gender=character.gender,
            age=character.age,
            personality=character.personality,
            appearance=character.appearance,
            background=character.background,
            abilities=character.abilities,
            prompt=character.prompt,
            voice_description=character.voice_description,
            source_project_id=db_id,
            source_character_id=character_id,
            is_public=True,
            created_at=now,
            updated_at=now
        )
        pub_char.tags = tags_list
        
        session.add(pub_char)
        session.commit()
        
        return f"[OK] 角色 '{character.name}' 已发布到公共库 (公共ID: {pub_char.id})"
    except Exception as e:
        session.rollback()
        return f"❌ 发布失败: {str(e)}"
    finally:
        session.close()


# 工具列表导出
CHARACTER_TOOLS = [
    create_character,
    get_character,
    update_character,
    delete_character,
    query_characters,
    count_characters,
    add_character_alias,
    set_character_voice,
    import_from_public_character,
    publish_character_to_public,
]

