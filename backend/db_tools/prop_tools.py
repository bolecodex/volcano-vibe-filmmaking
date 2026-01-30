# -*- coding: utf-8 -*-
"""
🗡️ 道具管理工具

道具的增删改查工具
"""

import json
from typing import Optional

from langchain_core.tools import tool

from .base_tools import (
    get_db_session, get_current_db_id, get_current_project_id,
    now_datetime, Prop, PublicProp, Character
)


@tool
def create_prop(
    name: str,
    category: str = "other",
    description: str = "",
    significance: str = "normal",
    abilities: str = "",
    origin: str = "",
    prompt: str = "",
    owner_character_id: Optional[int] = None,
    name_aliases: Optional[str] = None
) -> str:
    """
    创建新道具
    
    Args:
        name: 道具名称（必填）
        category: 类型 (weapon/equipment/artifact/tool/consumable/vehicle/other)
        description: 道具描述
        significance: 重要程度 (key/important/normal)
        abilities: 能力/功效
        origin: 来源/出处
        prompt: 绘画提示词
        owner_character_id: 所属角色ID（可选）
        name_aliases: 别名列表，JSON 格式如 ["别名1", "别名2"]（可选）
        
    Returns:
        创建结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        # 检查是否存在同名道具
        existing = session.query(Prop).filter(
            Prop.project_id == db_id,
            Prop.name == name
        ).first()
        
        if existing:
            return f"[WARN]️ 道具 '{name}' 已存在 (ID: {existing.id})，请使用 update_prop 更新"
        
        # 如果有 owner_character_id，验证角色存在
        if owner_character_id:
            char = session.query(Character).filter(
                Character.id == owner_character_id,
                Character.project_id == db_id
            ).first()
            if not char:
                return f"[WARN]️ 未找到ID为 {owner_character_id} 的角色"
        
        now = now_datetime()
        
        # 合并 abilities 和 origin 到 description
        full_desc = description
        if abilities:
            full_desc += f"\n\n【能力/功效】\n{abilities}"
        if origin:
            full_desc += f"\n\n【来源/出处】\n{origin}"
        
        # 解析别名
        aliases_list = None
        if name_aliases:
            try:
                aliases_list = json.loads(name_aliases) if isinstance(name_aliases, str) else name_aliases
            except json.JSONDecodeError:
                # 如果不是 JSON 格式，尝试按逗号分隔
                aliases_list = [a.strip() for a in name_aliases.split(",") if a.strip()]
        
        prop = Prop(
            project_id=db_id,
            name=name,
            category=category,
            description=full_desc if full_desc else None,
            significance=significance,
            owner_character_id=owner_character_id,
            prompt=prompt if prompt else None,
            sort_order=0,
            is_visible=True,
            created_at=now,
            updated_at=now
        )
        
        # 设置别名
        if aliases_list:
            prop.name_aliases = aliases_list
        
        session.add(prop)
        session.commit()
        
        category_labels = {
            "weapon": "武器",
            "equipment": "装备",
            "artifact": "神器/法宝",
            "tool": "工具",
            "consumable": "消耗品",
            "vehicle": "载具",
            "other": "其他"
        }
        
        aliases_info = f"别名: {', '.join(aliases_list)}" if aliases_list else ""
        
        return f"""[OK] 道具创建成功！

🗡️ **{name}**
   ID: {prop.id}
   类型: {category_labels.get(category, category)}
   重要程度: {significance}
   持有者: {char.name if owner_character_id and char else '无'}
   {aliases_info}

[TIP] 提示: 道具已保存，可以为道具生成形象图。
"""
    except Exception as e:
        session.rollback()
        return f"❌ 创建失败: {str(e)}"
    finally:
        session.close()


@tool
def get_prop(prop_id: int) -> str:
    """
    获取道具详细信息
    
    Args:
        prop_id: 道具ID（数据库主键）
        
    Returns:
        道具详情
    """
    session = get_db_session()
    
    try:
        prop = session.query(Prop).filter(
            Prop.id == prop_id
        ).first()
        
        if not prop:
            return f"❌ 未找到ID为 {prop_id} 的道具"
        
        # 获取持有者信息
        owner_name = None
        if prop.owner_character_id:
            owner = session.query(Character).filter(
                Character.id == prop.owner_character_id
            ).first()
            owner_name = owner.name if owner else None
        
        output = f"🗡️ 道具详情: {prop.name}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 ID: {prop.id}\n"
        output += f"🏷️ 类型: {prop.category or '未设置'}\n"
        output += f"⭐ 重要程度: {prop.significance or '未设置'}\n"
        
        # 显示别名
        if prop.name_aliases:
            output += f"📛 别名: {', '.join(prop.name_aliases)}\n"
        
        if owner_name:
            output += f"👤 持有者: {owner_name}\n"
        
        output += f"\n[LOG] 描述:\n{prop.description or '未设置'}\n"
        
        if prop.prompt:
            output += f"\n🎨 绘画提示词:\n```\n{prop.prompt}\n```\n"
        
        return output
    finally:
        session.close()


@tool
def update_prop(
    prop_id: int,
    name: Optional[str] = None,
    category: Optional[str] = None,
    description: Optional[str] = None,
    significance: Optional[str] = None,
    prompt: Optional[str] = None,
    owner_character_id: Optional[int] = None,
    name_aliases: Optional[str] = None
) -> str:
    """
    更新道具信息
    
    Args:
        prop_id: 道具ID（数据库主键）
        name: 新名称（可选）
        category: 新类型（可选）
        description: 新描述（可选）
        significance: 新重要程度（可选）
        prompt: 新提示词（可选）
        owner_character_id: 新持有者ID（可选，传 0 清除）
        name_aliases: 别名列表，JSON 格式如 ["别名1", "别名2"]（可选）
        
    Returns:
        更新结果
    """
    session = get_db_session()
    
    try:
        prop = session.query(Prop).filter(
            Prop.id == prop_id
        ).first()
        
        if not prop:
            return f"❌ 未找到ID为 {prop_id} 的道具"
        
        old_name = prop.name
        updated = False
        
        if name is not None:
            prop.name = name
            updated = True
        if category is not None:
            prop.category = category
            updated = True
        if description is not None:
            prop.description = description
            updated = True
        if significance is not None:
            prop.significance = significance
            updated = True
        if prompt is not None:
            prop.prompt = prompt
            updated = True
        if owner_character_id is not None:
            if owner_character_id == 0:
                prop.owner_character_id = None
            else:
                prop.owner_character_id = owner_character_id
            updated = True
        if name_aliases is not None:
            try:
                aliases_list = json.loads(name_aliases) if isinstance(name_aliases, str) else name_aliases
            except json.JSONDecodeError:
                aliases_list = [a.strip() for a in name_aliases.split(",") if a.strip()]
            prop.name_aliases = aliases_list
            updated = True
        
        if not updated:
            return "[WARN]️ 没有提供要更新的字段"
        
        prop.updated_at = now_datetime()
        session.commit()
        
        return f"[OK] 道具 '{old_name}' (ID: {prop_id}) 更新成功"
    except Exception as e:
        session.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        session.close()


@tool
def delete_prop(prop_id: int, confirm: bool = False) -> str:
    """
    删除道具
    
    Args:
        prop_id: 道具ID
        confirm: 确认删除
        
    Returns:
        删除结果
    """
    session = get_db_session()
    
    try:
        prop = session.query(Prop).filter(
            Prop.id == prop_id
        ).first()
        
        if not prop:
            return f"❌ 未找到ID为 {prop_id} 的道具"
        
        if not confirm:
            return f"[WARN]️ 确认删除道具 '{prop.name}'？请设置 confirm=True"
        
        prop_name = prop.name
        session.delete(prop)
        session.commit()
        
        return f"[OK] 道具 '{prop_name}' 已删除"
    except Exception as e:
        session.rollback()
        return f"❌ 删除失败: {str(e)}"
    finally:
        session.close()


@tool
def query_props(
    name: Optional[str] = None,
    category: Optional[str] = None,
    significance: Optional[str] = None,
    owner_character_id: Optional[int] = None,
    limit: int = 20
) -> str:
    """
    查询道具列表
    
    Args:
        name: 道具名（模糊匹配）
        category: 类型筛选
        significance: 重要程度筛选
        owner_character_id: 持有者筛选
        limit: 返回数量限制
        
    Returns:
        道具列表
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        query = session.query(Prop).filter(
            Prop.project_id == db_id,
            Prop.is_visible == True
        )
        
        if name:
            query = query.filter(Prop.name.like(f"%{name}%"))
        if category:
            query = query.filter(Prop.category == category)
        if significance:
            query = query.filter(Prop.significance == significance)
        if owner_character_id:
            query = query.filter(Prop.owner_character_id == owner_character_id)
        
        query = query.order_by(Prop.sort_order, Prop.id).limit(limit)
        results = query.all()
        
        if not results:
            return "📭 暂无道具数据"
        
        category_emoji = {
            "weapon": "⚔️",
            "equipment": "🛡️",
            "artifact": "💎",
            "tool": "[TOOL]",
            "consumable": "🧪",
            "vehicle": "🚗",
            "other": "📦"
        }
        
        output = f"🗡️ 道具列表 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for prop in results:
            emoji = category_emoji.get(prop.category, "📦")
            output += f"{emoji} **{prop.name}** (ID: {prop.id})\n"
            output += f"   类型: {prop.category or '未设置'} | 重要程度: {prop.significance or '未设置'}\n"
            if prop.description:
                d = prop.description[:30] + '...' if len(prop.description) > 30 else prop.description
                output += f"   描述: {d}\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def count_props(
    category: Optional[str] = None,
    significance: Optional[str] = None
) -> str:
    """
    统计道具数量
    
    Args:
        category: 按类型筛选
        significance: 按重要程度筛选
        
    Returns:
        道具统计
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        from sqlalchemy import func
        
        # 按类型统计
        cat_stats = session.query(
            Prop.category,
            func.count(Prop.id)
        ).filter(
            Prop.project_id == db_id
        ).group_by(Prop.category).all()
        
        cat_dict = {cat or '未设置': count for cat, count in cat_stats}
        
        # 按重要程度统计
        sig_stats = session.query(
            Prop.significance,
            func.count(Prop.id)
        ).filter(
            Prop.project_id == db_id
        ).group_by(Prop.significance).all()
        
        sig_dict = {sig or '未设置': count for sig, count in sig_stats}
        
        total = sum(cat_dict.values())
        
        output = f"[CHART] 道具统计\n"
        output += "=" * 50 + "\n\n"
        output += f"🗡️ 总数: {total}\n\n"
        
        output += "🏷️ 按类型:\n"
        category_labels = {
            "weapon": "武器",
            "equipment": "装备",
            "artifact": "神器",
            "tool": "工具",
            "consumable": "消耗品",
            "vehicle": "载具",
            "other": "其他"
        }
        for cat, count in cat_dict.items():
            label = category_labels.get(cat, cat)
            output += f"   • {label}: {count}\n"
        
        output += "\n⭐ 按重要程度:\n"
        sig_labels = {"key": "关键", "important": "重要", "normal": "普通"}
        for sig, count in sig_dict.items():
            label = sig_labels.get(sig, sig)
            output += f"   • {label}: {count}\n"
        
        return output
    finally:
        session.close()


@tool
def set_prop_owner(prop_id: int, character_id: int) -> str:
    """
    设置道具持有者
    
    Args:
        prop_id: 道具ID
        character_id: 角色ID（传 0 清除持有者）
        
    Returns:
        操作结果
    """
    session = get_db_session()
    
    try:
        prop = session.query(Prop).filter(
            Prop.id == prop_id
        ).first()
        
        if not prop:
            return f"❌ 未找到ID为 {prop_id} 的道具"
        
        if character_id == 0:
            prop.owner_character_id = None
            prop.updated_at = now_datetime()
            session.commit()
            return f"[OK] 已清除道具 '{prop.name}' 的持有者"
        
        # 验证角色存在
        char = session.query(Character).filter(
            Character.id == character_id,
            Character.project_id == prop.project_id
        ).first()
        
        if not char:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        prop.owner_character_id = character_id
        prop.updated_at = now_datetime()
        session.commit()
        
        return f"[OK] 已设置道具 '{prop.name}' 的持有者为 '{char.name}'"
    except Exception as e:
        session.rollback()
        return f"❌ 设置失败: {str(e)}"
    finally:
        session.close()


@tool
def get_character_props(character_id: int) -> str:
    """
    获取角色拥有的所有道具
    
    Args:
        character_id: 角色ID
        
    Returns:
        道具列表
    """
    session = get_db_session()
    
    try:
        char = session.query(Character).filter(
            Character.id == character_id
        ).first()
        
        if not char:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        props = session.query(Prop).filter(
            Prop.owner_character_id == character_id,
            Prop.is_visible == True
        ).all()
        
        if not props:
            return f"📭 角色 '{char.name}' 暂无道具"
        
        category_emoji = {
            "weapon": "⚔️",
            "equipment": "🛡️",
            "artifact": "💎",
            "tool": "[TOOL]",
            "other": "📦"
        }
        
        output = f"👤 {char.name} 的道具 (共 {len(props)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for prop in props:
            emoji = category_emoji.get(prop.category, "📦")
            output += f"{emoji} **{prop.name}** (ID: {prop.id})\n"
            if prop.description:
                d = prop.description[:40] + '...' if len(prop.description) > 40 else prop.description
                output += f"   {d}\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def import_from_public_prop(public_prop_id: int) -> str:
    """
    从公共道具库导入道具到当前项目
    
    Args:
        public_prop_id: 公共库道具ID
        
    Returns:
        导入结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        # 获取公共道具信息
        pub = session.query(PublicProp).filter(
            PublicProp.id == public_prop_id
        ).first()
        
        if not pub:
            return f"❌ 公共库中未找到ID为 {public_prop_id} 的道具"
        
        now = now_datetime()
        
        # 导入到项目
        prop = Prop(
            project_id=db_id,
            source_public_id=public_prop_id,
            name=pub.name,
            category=pub.category,
            description=pub.description,
            significance=pub.significance,
            prompt=pub.prompt,
            is_visible=True,
            created_at=now,
            updated_at=now
        )
        session.add(prop)
        
        # 更新使用次数
        pub.usage_count = (pub.usage_count or 0) + 1
        
        session.commit()
        
        return f"[OK] 已从公共库导入道具 '{pub.name}' (新ID: {prop.id})"
    except Exception as e:
        session.rollback()
        return f"❌ 导入失败: {str(e)}"
    finally:
        session.close()


@tool
def publish_prop_to_public(prop_id: int, tags: str = "") -> str:
    """
    将项目道具发布到公共库
    
    Args:
        prop_id: 道具ID
        tags: 标签（逗号分隔，如：武器,神器,玄幻）
        
    Returns:
        发布结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        prop = session.query(Prop).filter(Prop.id == prop_id).first()
        
        if not prop:
            return f"❌ 未找到ID为 {prop_id} 的道具"
        
        # 处理标签
        tags_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
        
        now = now_datetime()
        
        pub_prop = PublicProp(
            name=prop.name,
            category=prop.category,
            description=prop.description,
            significance=prop.significance,
            prompt=prop.prompt,
            source_project_id=db_id,
            source_prop_id=prop_id,
            is_public=True,
            created_at=now,
            updated_at=now
        )
        pub_prop.tags = tags_list
        
        session.add(pub_prop)
        session.commit()
        
        return f"[OK] 道具 '{prop.name}' 已发布到公共库 (公共ID: {pub_prop.id})"
    except Exception as e:
        session.rollback()
        return f"❌ 发布失败: {str(e)}"
    finally:
        session.close()


# 工具列表导出
PROP_TOOLS = [
    create_prop,
    get_prop,
    update_prop,
    delete_prop,
    query_props,
    count_props,
    set_prop_owner,
    get_character_props,
    import_from_public_prop,
    publish_prop_to_public,
]
