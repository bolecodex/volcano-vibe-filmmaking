# -*- coding: utf-8 -*-
"""
📚 公共库管理工具

搜索和管理公共角色、道具、场景资源
"""

import json
from typing import Optional

from langchain_core.tools import tool

from .base_tools import (
    get_db_session,
    PublicCharacter, PublicProp, PublicScene, StyleTemplate
)


@tool
def search_public_characters(
    name: Optional[str] = None,
    category: Optional[str] = None,
    tags: Optional[str] = None,
    gender: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    搜索公共角色库
    
    Args:
        name: 角色名（模糊匹配）
        category: 分类筛选 protagonist/supporting/villain
        tags: 标签筛选（逗号分隔，任一匹配）
        gender: 性别筛选
        limit: 返回数量限制
        
    Returns:
        角色列表
    """
    session = get_db_session()
    
    try:
        query = session.query(PublicCharacter).filter(
            PublicCharacter.is_public == True
        )
        
        if name:
            query = query.filter(PublicCharacter.name.like(f"%{name}%"))
        if category:
            query = query.filter(PublicCharacter.category == category)
        if gender:
            query = query.filter(PublicCharacter.gender == gender)
        # 标签筛选需要特殊处理（JSON 字段）
        if tags:
            tag_list = [t.strip() for t in tags.split(",") if t.strip()]
            for tag in tag_list:
                query = query.filter(PublicCharacter.tags_json.like(f'%"{tag}"%'))
        
        query = query.order_by(PublicCharacter.usage_count.desc()).limit(limit)
        results = query.all()
        
        if not results:
            return "📭 未找到匹配的公共角色"
        
        output = f"🎭 公共角色库 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for char in results:
            builtin_tag = " [内置]" if char.is_builtin else ""
            output += f"⭐ **{char.name}**{builtin_tag} (ID: {char.id})\n"
            output += f"   性别: {char.gender or '未知'} | 使用次数: {char.usage_count or 0}\n"
            if char.personality:
                p = char.personality[:40] + '...' if len(char.personality) > 40 else char.personality
                output += f"   性格: {p}\n"
            if char.tags:
                output += f"   🏷️ {', '.join(char.tags[:5])}\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def get_public_character(public_character_id: int) -> str:
    """
    获取公共角色详情
    
    Args:
        public_character_id: 公共角色ID
        
    Returns:
        角色详情
    """
    session = get_db_session()
    
    try:
        char = session.query(PublicCharacter).filter(
            PublicCharacter.id == public_character_id
        ).first()
        
        if not char:
            return f"❌ 未找到ID为 {public_character_id} 的公共角色"
        
        output = f"🎭 公共角色详情: {char.name}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 ID: {char.id}\n"
        output += f"👤 性别: {char.gender or '未设置'}\n"
        output += f"📅 年龄: {char.age or '未设置'}\n"
        output += f"📂 分类: {char.category or '未分类'}\n"
        output += f"📊 使用次数: {char.usage_count or 0}\n"
        output += f"🏷️ 内置: {'是' if char.is_builtin else '否'}\n"
        
        if char.tags:
            output += f"🏷️ 标签: {', '.join(char.tags)}\n"
        
        output += f"\n💬 性格特点:\n{char.personality or '未设置'}\n"
        output += f"\n👁️ 外貌描述:\n{char.appearance or '未设置'}\n"
        output += f"\n📖 背景故事:\n{char.background or '未设置'}\n"
        
        if char.abilities:
            output += f"\n⚡ 能力/技能:\n{char.abilities}\n"
        
        if char.prompt:
            output += f"\n🎨 绘画提示词:\n```\n{char.prompt}\n```\n"
        
        if char.images:
            output += f"\n🖼️ 图片 ({len(char.images)} 张)\n"
        
        return output
    finally:
        session.close()


@tool
def search_public_props(
    name: Optional[str] = None,
    category: Optional[str] = None,
    tags: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    搜索公共道具库
    
    Args:
        name: 道具名（模糊匹配）
        category: 分类筛选 weapon/tool/artifact/vehicle
        tags: 标签筛选（逗号分隔）
        limit: 返回数量限制
        
    Returns:
        道具列表
    """
    session = get_db_session()
    
    try:
        query = session.query(PublicProp).filter(
            PublicProp.is_public == True
        )
        
        if name:
            query = query.filter(PublicProp.name.like(f"%{name}%"))
        if category:
            query = query.filter(PublicProp.category == category)
        if tags:
            tag_list = [t.strip() for t in tags.split(",") if t.strip()]
            for tag in tag_list:
                query = query.filter(PublicProp.tags_json.like(f'%"{tag}"%'))
        
        query = query.order_by(PublicProp.usage_count.desc()).limit(limit)
        results = query.all()
        
        if not results:
            return "📭 未找到匹配的公共道具"
        
        category_emoji = {
            "weapon": "⚔️",
            "tool": "🔧",
            "artifact": "💎",
            "vehicle": "🚗"
        }
        
        output = f"🔧 公共道具库 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for prop in results:
            emoji = category_emoji.get(prop.category, "📦")
            builtin_tag = " [内置]" if prop.is_builtin else ""
            output += f"{emoji} **{prop.name}**{builtin_tag} (ID: {prop.id})\n"
            output += f"   分类: {prop.category or '未知'} | 使用次数: {prop.usage_count or 0}\n"
            if prop.description:
                desc = prop.description[:40] + '...' if len(prop.description) > 40 else prop.description
                output += f"   📝 {desc}\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def get_public_prop(public_prop_id: int) -> str:
    """
    获取公共道具详情
    
    Args:
        public_prop_id: 公共道具ID
        
    Returns:
        道具详情
    """
    session = get_db_session()
    
    try:
        prop = session.query(PublicProp).filter(
            PublicProp.id == public_prop_id
        ).first()
        
        if not prop:
            return f"❌ 未找到ID为 {public_prop_id} 的公共道具"
        
        output = f"🔧 公共道具详情: {prop.name}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 ID: {prop.id}\n"
        output += f"📂 分类: {prop.category or '未分类'}\n"
        output += f"📊 使用次数: {prop.usage_count or 0}\n"
        output += f"🏷️ 内置: {'是' if prop.is_builtin else '否'}\n"
        
        if prop.tags:
            output += f"🏷️ 标签: {', '.join(prop.tags)}\n"
        
        output += f"\n📝 描述:\n{prop.description or '未设置'}\n"
        
        if prop.significance:
            output += f"\n⭐ 重要性: {prop.significance}\n"
        
        if prop.prompt:
            output += f"\n🎨 绘画提示词:\n```\n{prop.prompt}\n```\n"
        
        if prop.images:
            output += f"\n🖼️ 图片 ({len(prop.images)} 张)\n"
        
        return output
    finally:
        session.close()


@tool
def search_public_scenes(
    name: Optional[str] = None,
    category: Optional[str] = None,
    time_of_day: Optional[str] = None,
    weather: Optional[str] = None,
    tags: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    搜索公共场景库
    
    Args:
        name: 场景名（模糊匹配）
        category: 分类筛选 indoor/outdoor/urban/nature/fantasy
        time_of_day: 时段筛选 day/night/dawn/dusk
        weather: 天气筛选 sunny/rainy/snowy
        tags: 标签筛选（逗号分隔）
        limit: 返回数量限制
        
    Returns:
        场景列表
    """
    session = get_db_session()
    
    try:
        query = session.query(PublicScene).filter(
            PublicScene.is_public == True
        )
        
        if name:
            query = query.filter(PublicScene.name.like(f"%{name}%"))
        if category:
            query = query.filter(PublicScene.category == category)
        if time_of_day:
            query = query.filter(PublicScene.time_of_day == time_of_day)
        if weather:
            query = query.filter(PublicScene.weather == weather)
        if tags:
            tag_list = [t.strip() for t in tags.split(",") if t.strip()]
            for tag in tag_list:
                query = query.filter(PublicScene.tags_json.like(f'%"{tag}"%'))
        
        query = query.order_by(PublicScene.usage_count.desc()).limit(limit)
        results = query.all()
        
        if not results:
            return "📭 未找到匹配的公共场景"
        
        time_emoji = {
            "day": "☀️",
            "night": "🌙",
            "dawn": "🌅",
            "dusk": "🌆"
        }
        
        output = f"🎬 公共场景库 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for scene in results:
            emoji = time_emoji.get(scene.time_of_day, "🎬")
            builtin_tag = " [内置]" if scene.is_builtin else ""
            output += f"{emoji} **{scene.name}**{builtin_tag} (ID: {scene.id})\n"
            output += f"   分类: {scene.category or '未知'} | 使用次数: {scene.usage_count or 0}\n"
            if scene.location:
                loc = scene.location[:30] + '...' if len(scene.location) > 30 else scene.location
                output += f"   📍 {loc}\n"
            if scene.atmosphere:
                output += f"   ✨ {scene.atmosphere}\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def get_public_scene(public_scene_id: int) -> str:
    """
    获取公共场景详情
    
    Args:
        public_scene_id: 公共场景ID
        
    Returns:
        场景详情
    """
    session = get_db_session()
    
    try:
        scene = session.query(PublicScene).filter(
            PublicScene.id == public_scene_id
        ).first()
        
        if not scene:
            return f"❌ 未找到ID为 {public_scene_id} 的公共场景"
        
        output = f"🎬 公共场景详情: {scene.name}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 ID: {scene.id}\n"
        output += f"📂 分类: {scene.category or '未分类'}\n"
        output += f"📍 地点: {scene.location or '未设置'}\n"
        output += f"🕐 时段: {scene.time_of_day or '未设置'}\n"
        output += f"🌤️ 天气: {scene.weather or '未设置'}\n"
        output += f"✨ 氛围: {scene.atmosphere or '未设置'}\n"
        output += f"📊 使用次数: {scene.usage_count or 0}\n"
        output += f"🏷️ 内置: {'是' if scene.is_builtin else '否'}\n"
        
        if scene.tags:
            output += f"🏷️ 标签: {', '.join(scene.tags)}\n"
        
        output += f"\n📝 描述:\n{scene.description or '未设置'}\n"
        
        if scene.prompt:
            output += f"\n🎨 绘画提示词:\n```\n{scene.prompt}\n```\n"
        
        if scene.images:
            output += f"\n🖼️ 图片 ({len(scene.images)} 张)\n"
        
        return output
    finally:
        session.close()


@tool
def list_popular_resources(
    resource_type: str = "character",
    limit: int = 10
) -> str:
    """
    列出热门资源（按使用次数排序）
    
    Args:
        resource_type: 资源类型 character/prop/scene/style
        limit: 返回数量限制
        
    Returns:
        资源列表
    """
    session = get_db_session()
    
    try:
        if resource_type == "character":
            query = session.query(PublicCharacter).filter(
                PublicCharacter.is_public == True
            ).order_by(PublicCharacter.usage_count.desc()).limit(limit)
            results = query.all()
            
            if not results:
                return "📭 暂无热门角色"
            
            output = f"🔥 热门角色 TOP {len(results)}\n"
            output += "=" * 50 + "\n\n"
            
            for i, char in enumerate(results, 1):
                output += f"{i}. 🎭 **{char.name}** - 使用 {char.usage_count or 0} 次\n"
                if char.personality:
                    p = char.personality[:30] + '...' if len(char.personality) > 30 else char.personality
                    output += f"   {p}\n"
            
        elif resource_type == "prop":
            query = session.query(PublicProp).filter(
                PublicProp.is_public == True
            ).order_by(PublicProp.usage_count.desc()).limit(limit)
            results = query.all()
            
            if not results:
                return "📭 暂无热门道具"
            
            output = f"🔥 热门道具 TOP {len(results)}\n"
            output += "=" * 50 + "\n\n"
            
            for i, prop in enumerate(results, 1):
                output += f"{i}. 🔧 **{prop.name}** - 使用 {prop.usage_count or 0} 次\n"
            
        elif resource_type == "scene":
            query = session.query(PublicScene).filter(
                PublicScene.is_public == True
            ).order_by(PublicScene.usage_count.desc()).limit(limit)
            results = query.all()
            
            if not results:
                return "📭 暂无热门场景"
            
            output = f"🔥 热门场景 TOP {len(results)}\n"
            output += "=" * 50 + "\n\n"
            
            for i, scene in enumerate(results, 1):
                output += f"{i}. 🎬 **{scene.name}** - 使用 {scene.usage_count or 0} 次\n"
            
        elif resource_type == "style":
            query = session.query(StyleTemplate).filter(
                StyleTemplate.is_public == True
            ).order_by(StyleTemplate.usage_count.desc()).limit(limit)
            results = query.all()
            
            if not results:
                return "📭 暂无热门风格"
            
            output = f"🔥 热门风格 TOP {len(results)}\n"
            output += "=" * 50 + "\n\n"
            
            for i, style in enumerate(results, 1):
                output += f"{i}. 🎨 **{style.name}** - 使用 {style.usage_count or 0} 次\n"
        
        else:
            return "❌ resource_type 必须是 character/prop/scene/style"
        
        return output
    finally:
        session.close()


@tool
def list_builtin_resources(
    resource_type: str = "character",
    limit: int = 20
) -> str:
    """
    列出内置资源
    
    Args:
        resource_type: 资源类型 character/prop/scene/style
        limit: 返回数量限制
        
    Returns:
        资源列表
    """
    session = get_db_session()
    
    try:
        if resource_type == "character":
            query = session.query(PublicCharacter).filter(
                PublicCharacter.is_builtin == True
            ).limit(limit)
            results = query.all()
            
            if not results:
                return "📭 暂无内置角色"
            
            output = f"📦 内置角色 (共 {len(results)} 个)\n"
            output += "=" * 50 + "\n\n"
            
            for char in results:
                output += f"🎭 **{char.name}** (ID: {char.id})\n"
                output += f"   性别: {char.gender or '未知'} | 分类: {char.category or '未知'}\n\n"
            
        elif resource_type == "prop":
            query = session.query(PublicProp).filter(
                PublicProp.is_builtin == True
            ).limit(limit)
            results = query.all()
            
            if not results:
                return "📭 暂无内置道具"
            
            output = f"📦 内置道具 (共 {len(results)} 个)\n"
            output += "=" * 50 + "\n\n"
            
            for prop in results:
                output += f"🔧 **{prop.name}** (ID: {prop.id})\n"
                output += f"   分类: {prop.category or '未知'}\n\n"
            
        elif resource_type == "scene":
            query = session.query(PublicScene).filter(
                PublicScene.is_builtin == True
            ).limit(limit)
            results = query.all()
            
            if not results:
                return "📭 暂无内置场景"
            
            output = f"📦 内置场景 (共 {len(results)} 个)\n"
            output += "=" * 50 + "\n\n"
            
            for scene in results:
                output += f"🎬 **{scene.name}** (ID: {scene.id})\n"
                output += f"   分类: {scene.category or '未知'} | 时段: {scene.time_of_day or '未知'}\n\n"
            
        elif resource_type == "style":
            query = session.query(StyleTemplate).filter(
                StyleTemplate.is_builtin == True
            ).limit(limit)
            results = query.all()
            
            if not results:
                return "📭 暂无内置风格"
            
            output = f"📦 内置风格 (共 {len(results)} 个)\n"
            output += "=" * 50 + "\n\n"
            
            for style in results:
                output += f"🎨 **{style.name}** (ID: {style.id})\n"
                output += f"   分类: {style.category or '未知'}\n"
                if style.description:
                    output += f"   📝 {style.description[:50]}...\n"
                output += "\n"
        
        else:
            return "❌ resource_type 必须是 character/prop/scene/style"
        
        return output
    finally:
        session.close()


# 工具列表导出
PUBLIC_LIBRARY_TOOLS = [
    search_public_characters,
    get_public_character,
    search_public_props,
    get_public_prop,
    search_public_scenes,
    get_public_scene,
    list_popular_resources,
    list_builtin_resources,
]

