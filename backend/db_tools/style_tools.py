# -*- coding: utf-8 -*-
"""
🎨 风格管理工具

风格锚点和风格模版的管理
"""

import json
from typing import Optional

from langchain_core.tools import tool

from .base_tools import (
    get_db_session, get_current_db_id,
    now_datetime, StyleAnchor, StyleTemplate
)


@tool
def get_style_anchor() -> str:
    """
    获取当前项目的风格锚点
    
    Returns:
        风格锚点信息
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        style_anchor = session.query(StyleAnchor).filter(
            StyleAnchor.project_id == db_id
        ).first()
        
        if not style_anchor:
            return "📭 项目暂无风格设置"
        
        # 获取关联的模版名称
        template_name = None
        if style_anchor.template_id:
            template = session.query(StyleTemplate).filter(
                StyleTemplate.id == style_anchor.template_id
            ).first()
            template_name = template.name if template else None
        
        output = "🎨 项目风格锚点\n"
        output += "=" * 50 + "\n\n"
        output += f"📌 基础风格: {style_anchor.base_style or '未设置'}\n"
        output += f"📌 来源模版: {template_name or '无'}\n"
        output += f"[TIP] 光影风格: {style_anchor.lighting_style or '未设置'}\n"
        
        if style_anchor.style_prompt:
            output += f"\n🎯 风格提示词:\n```\n{style_anchor.style_prompt}\n```\n"
        if style_anchor.negative_prompt:
            output += f"\n🚫 负向提示词:\n```\n{style_anchor.negative_prompt}\n```\n"
        
        if style_anchor.color_palette:
            palette = style_anchor.color_palette
            if isinstance(palette, list):
                output += f"\n🎨 色彩方案: {', '.join(palette)}\n"
            elif isinstance(palette, dict):
                output += f"\n🎨 色彩方案: {json.dumps(palette, ensure_ascii=False)}\n"
        
        if style_anchor.reference_images:
            output += f"\n[IMG] 参考图片:\n"
            for i, img in enumerate(style_anchor.reference_images[:5], 1):
                output += f"   {i}. {img}\n"
        
        return output
    finally:
        session.close()


@tool
def update_style_anchor(
    base_style: Optional[str] = None,
    style_prompt: Optional[str] = None,
    negative_prompt: Optional[str] = None,
    lighting_style: Optional[str] = None,
    color_palette: Optional[str] = None,
    reference_images: Optional[str] = None
) -> str:
    """
    更新项目风格锚点
    
    Args:
        base_style: 基础画风（如：anime/realistic/comic/watercolor/3d）
        style_prompt: 风格提示词
        negative_prompt: 负向提示词
        lighting_style: 光影风格（如：dramatic/soft/natural/neon）
        color_palette: 色彩方案（逗号分隔的颜色列表）
        reference_images: 参考图片URL（逗号分隔）
        
    Returns:
        更新结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        style_anchor = session.query(StyleAnchor).filter(
            StyleAnchor.project_id == db_id
        ).first()
        
        if not style_anchor:
            # 创建新的风格锚点
            style_anchor = StyleAnchor(project_id=db_id)
            session.add(style_anchor)
        
        updated = False
        
        if base_style is not None:
            style_anchor.base_style = base_style
            updated = True
        if style_prompt is not None:
            style_anchor.style_prompt = style_prompt
            updated = True
        if negative_prompt is not None:
            style_anchor.negative_prompt = negative_prompt
            updated = True
        if lighting_style is not None:
            style_anchor.lighting_style = lighting_style
            updated = True
        if color_palette is not None:
            # 解析颜色列表
            colors = [c.strip() for c in color_palette.split(",") if c.strip()]
            style_anchor.color_palette = colors
            updated = True
        if reference_images is not None:
            # 解析图片URL列表
            images = [img.strip() for img in reference_images.split(",") if img.strip()]
            style_anchor.reference_images = images
            updated = True
        
        if not updated:
            return "[WARN]️ 没有提供要更新的字段"
        
        style_anchor.updated_at = now_datetime()
        session.commit()
        
        return "[OK] 项目风格锚点更新成功"
    except Exception as e:
        session.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        session.close()


@tool
def apply_style_template(template_id: int) -> str:
    """
    应用风格模版到当前项目
    
    Args:
        template_id: 模版ID
        
    Returns:
        操作结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        # 获取模版
        template = session.query(StyleTemplate).filter(
            StyleTemplate.id == template_id
        ).first()
        
        if not template:
            return f"❌ 未找到ID为 {template_id} 的风格模版"
        
        # 获取或创建风格锚点
        style_anchor = session.query(StyleAnchor).filter(
            StyleAnchor.project_id == db_id
        ).first()
        
        if not style_anchor:
            style_anchor = StyleAnchor(project_id=db_id)
            session.add(style_anchor)
        
        # 应用模版内容
        style_anchor.template_id = template_id
        style_anchor.base_style = template.category
        style_anchor.style_prompt = template.style_prompt
        style_anchor.negative_prompt = template.negative_prompt
        style_anchor.lighting_style = template.lighting_style
        style_anchor.color_palette = template.color_palette
        style_anchor.reference_images = template.reference_images
        style_anchor.updated_at = now_datetime()
        
        # 更新模版使用次数
        template.usage_count = (template.usage_count or 0) + 1
        
        session.commit()
        
        return f"[OK] 已应用风格模版 '{template.name}'"
    except Exception as e:
        session.rollback()
        return f"❌ 应用失败: {str(e)}"
    finally:
        session.close()


@tool
def list_style_templates(
    category: Optional[str] = None,
    builtin_only: bool = False,
    limit: int = 20
) -> str:
    """
    列出可用的风格模版
    
    Args:
        category: 分类筛选 anime/realistic/comic/watercolor/3d/pixel/sketch
        builtin_only: 是否只显示内置模版
        limit: 返回数量限制
        
    Returns:
        模版列表
    """
    session = get_db_session()
    
    try:
        query = session.query(StyleTemplate).filter(
            StyleTemplate.is_public == True
        )
        
        if category:
            query = query.filter(StyleTemplate.category == category)
        if builtin_only:
            query = query.filter(StyleTemplate.is_builtin == True)
        
        query = query.order_by(StyleTemplate.usage_count.desc()).limit(limit)
        results = query.all()
        
        if not results:
            return "📭 暂无风格模版"
        
        category_emoji = {
            "anime": "🎌",
            "realistic": "📷",
            "comic": "💥",
            "watercolor": "🎨",
            "3d": "🎮",
            "pixel": "👾",
            "sketch": "✏️"
        }
        
        output = f"🎨 风格模版列表 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for template in results:
            emoji = category_emoji.get(template.category, "🎨")
            builtin_tag = " [内置]" if template.is_builtin else ""
            output += f"{emoji} **{template.name}**{builtin_tag} (ID: {template.id})\n"
            output += f"   分类: {template.category or '未分类'} | 使用次数: {template.usage_count or 0}\n"
            if template.description:
                desc = template.description[:50] + '...' if len(template.description) > 50 else template.description
                output += f"   [LOG] {desc}\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def get_style_template(template_id: int) -> str:
    """
    获取风格模版详情
    
    Args:
        template_id: 模版ID
        
    Returns:
        模版详情
    """
    session = get_db_session()
    
    try:
        template = session.query(StyleTemplate).filter(
            StyleTemplate.id == template_id
        ).first()
        
        if not template:
            return f"❌ 未找到ID为 {template_id} 的风格模版"
        
        category_emoji = {
            "anime": "🎌",
            "realistic": "📷",
            "comic": "💥",
            "watercolor": "🎨",
            "3d": "🎮",
            "pixel": "👾",
            "sketch": "✏️"
        }
        
        emoji = category_emoji.get(template.category, "🎨")
        
        output = f"{emoji} 风格模版详情: {template.name}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 ID: {template.id}\n"
        output += f"📂 分类: {template.category or '未分类'}\n"
        output += f"[CHART] 使用次数: {template.usage_count or 0}\n"
        output += f"🏷️ 内置: {'是' if template.is_builtin else '否'}\n"
        
        if template.description:
            output += f"\n[LOG] 描述:\n{template.description}\n"
        
        if template.style_prompt:
            output += f"\n🎯 风格提示词:\n```\n{template.style_prompt}\n```\n"
        if template.negative_prompt:
            output += f"\n🚫 负向提示词:\n```\n{template.negative_prompt}\n```\n"
        
        if template.lighting_style:
            output += f"\n[TIP] 光影风格: {template.lighting_style}\n"
        
        if template.color_palette:
            palette = template.color_palette
            if isinstance(palette, list):
                output += f"\n🎨 色彩方案: {', '.join(palette)}\n"
        
        if template.tags:
            output += f"\n🏷️ 标签: {', '.join(template.tags)}\n"
        
        if template.reference_images:
            output += f"\n[IMG] 参考图片:\n"
            for i, img in enumerate(template.reference_images[:5], 1):
                output += f"   {i}. {img}\n"
        
        return output
    finally:
        session.close()


@tool
def create_style_template(
    name: str,
    category: str = "anime",
    description: str = "",
    style_prompt: str = "",
    negative_prompt: str = "",
    lighting_style: str = "",
    color_palette: str = "",
    tags: str = ""
) -> str:
    """
    创建自定义风格模版
    
    Args:
        name: 模版名称
        category: 分类 anime/realistic/comic/watercolor/3d/pixel/sketch
        description: 描述
        style_prompt: 风格提示词
        negative_prompt: 负向提示词
        lighting_style: 光影风格
        color_palette: 色彩方案（逗号分隔）
        tags: 标签（逗号分隔）
        
    Returns:
        创建结果
    """
    session = get_db_session()
    
    try:
        # 检查名称是否已存在
        existing = session.query(StyleTemplate).filter(
            StyleTemplate.name == name
        ).first()
        
        if existing:
            return f"[WARN]️ 风格模版 '{name}' 已存在"
        
        now = now_datetime()
        
        # 解析列表字段
        color_list = [c.strip() for c in color_palette.split(",") if c.strip()] if color_palette else None
        tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else None
        
        template = StyleTemplate(
            name=name,
            category=category,
            description=description if description else None,
            style_prompt=style_prompt if style_prompt else None,
            negative_prompt=negative_prompt if negative_prompt else None,
            lighting_style=lighting_style if lighting_style else None,
            is_builtin=False,
            is_public=True,
            usage_count=0,
            created_at=now,
            updated_at=now
        )
        
        if color_list:
            template.color_palette = color_list
        if tag_list:
            template.tags = tag_list
        
        session.add(template)
        session.commit()
        
        return f"""[OK] 风格模版创建成功！

🎨 **{name}**
   ID: {template.id}
   分类: {category}
   描述: {description or '无'}
"""
    except Exception as e:
        session.rollback()
        return f"❌ 创建失败: {str(e)}"
    finally:
        session.close()


# 工具列表导出
STYLE_TOOLS = [
    get_style_anchor,
    update_style_anchor,
    apply_style_template,
    list_style_templates,
    get_style_template,
    create_style_template,
]

