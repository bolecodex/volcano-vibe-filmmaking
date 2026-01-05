# -*- coding: utf-8 -*-
"""
🎨 风格管理工具

风格的查询和更新工具

实际数据库结构 (art_styles):
- matched_style_id, matched_style_name, matched_style_desc, matched_style_image
- match_reason, match_confidence
- base_style, genre, mood, era, visual_direction
"""

import os
import sqlite3
from typing import Optional
from datetime import datetime

from langchain_core.tools import tool

from .project_tools import get_db, get_project_context, get_current_db_id, set_project_context


# ============================================================================
# 工具定义
# ============================================================================

@tool
def get_art_style() -> str:
    """
    获取项目的艺术风格设置
        
    Returns:
        艺术风格信息
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT * FROM art_styles WHERE analysis_id = ?
        """, (db_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return f"📭 项目暂无艺术风格设置"
        
        output = f"🎨 项目艺术风格\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 ID: {row['id']}\n"
        output += f"📝 匹配风格名称: {row['matched_style_name'] or '未设置'}\n"
        output += f"📄 匹配风格描述: {row['matched_style_desc'] or '无描述'}\n"
        output += f"💯 匹配置信度: {row['match_confidence'] or 0:.2%}\n"
        output += f"📝 匹配原因: {row['match_reason'] or '无'}\n"
        
        output += f"\n📌 风格设置:\n"
        output += f"   基础风格: {row['base_style'] or '未设置'}\n"
        output += f"   类型: {row['genre'] or '未设置'}\n"
        output += f"   情绪: {row['mood'] or '未设置'}\n"
        output += f"   时代: {row['era'] or '未设置'}\n"
        output += f"   视觉方向: {row['visual_direction'] or '未设置'}\n"
        
        if row['matched_style_image']:
            output += f"\n🖼️ 风格参考图: {row['matched_style_image']}\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def update_art_style(
    base_style: Optional[str] = None,
    genre: Optional[str] = None,
    mood: Optional[str] = None,
    era: Optional[str] = None,
    visual_direction: Optional[str] = None,
    matched_style_name: Optional[str] = None,
    matched_style_desc: Optional[str] = None
) -> str:
    """
    更新项目的艺术风格设置
    
    Args:
        base_style: 基础风格（如：2D动画/3D渲染/水彩/油画）
        genre: 类型（如：奇幻/科幻/现实/浪漫）
        mood: 情绪（如：明亮/黑暗/温馨/紧张）
        era: 时代（如：现代/古代/未来/中世纪）
        visual_direction: 视觉方向（如：日系/国风/欧美）
        matched_style_name: 匹配的风格名称
        matched_style_desc: 匹配的风格描述
        
    Returns:
        更新结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查是否存在记录
        cursor.execute("SELECT id FROM art_styles WHERE analysis_id = ?", (db_id,))
        existing = cursor.fetchone()
        
        if not existing:
            # 创建新记录
            now = datetime.now().isoformat()
            cursor.execute("""
                INSERT INTO art_styles (
                    analysis_id, base_style, genre, mood, era, 
                    visual_direction, matched_style_name, matched_style_desc, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                db_id, base_style or '', genre or '', mood or '', era or '',
                visual_direction or '', matched_style_name or '', matched_style_desc or '', now
            ))
            conn.commit()
            conn.close()
            return "✅ 艺术风格已创建！"
        
        # 构建更新语句
        updates = []
        params = []
        
        if base_style is not None:
            updates.append("base_style = ?")
            params.append(base_style)
        if genre is not None:
            updates.append("genre = ?")
            params.append(genre)
        if mood is not None:
            updates.append("mood = ?")
            params.append(mood)
        if era is not None:
            updates.append("era = ?")
            params.append(era)
        if visual_direction is not None:
            updates.append("visual_direction = ?")
            params.append(visual_direction)
        if matched_style_name is not None:
            updates.append("matched_style_name = ?")
            params.append(matched_style_name)
        if matched_style_desc is not None:
            updates.append("matched_style_desc = ?")
            params.append(matched_style_desc)
        
        if not updates:
            conn.close()
            return "⚠️ 没有提供要更新的字段"
        
        params.append(db_id)
        
        sql = f"UPDATE art_styles SET {', '.join(updates)} WHERE analysis_id = ?"
        cursor.execute(sql, params)
        conn.commit()
        conn.close()
        
        return "✅ 艺术风格更新成功！"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 更新失败: {str(e)}"


@tool
def list_style_keywords() -> str:
    """
    列出可用的风格关键词（用于图像生成）
        
    Returns:
        风格关键词列表
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # style_keywords 表结构: id, art_style_id, keyword
        # 通过 art_styles 表获取当前项目的关键词
        cursor.execute("""
            SELECT sk.keyword 
            FROM style_keywords sk
            JOIN art_styles ast ON sk.art_style_id = ast.id
            WHERE ast.analysis_id = ?
            ORDER BY sk.keyword
        """, (db_id,))
        
        results = cursor.fetchall()
        conn.close()
        
        if not results:
            return "📭 当前项目暂无风格关键词数据"
        
        output = "🎨 风格关键词列表\n"
        output += "=" * 50 + "\n\n"
        
        for row in results:
            output += f"  • {row['keyword']}\n"
        
        output += f"\n总计: {len(results)} 个关键词"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def list_prompt_templates(
    asset_type: Optional[str] = None
) -> str:
    """
    列出可用的提示词模板
    
    Args:
        asset_type: 资产类型筛选（character/scene/shot 等）
        
    Returns:
        模板列表
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # prompt_templates 表结构: id, name, asset_type, asset_subtype, template_cn, template_en 等
        if asset_type:
            cursor.execute("""
                SELECT id, name, asset_type, asset_subtype, template_cn
                FROM prompt_templates 
                WHERE asset_type = ? AND is_active = 1
                ORDER BY name
            """, (asset_type,))
        else:
            cursor.execute("""
                SELECT id, name, asset_type, asset_subtype, template_cn
                FROM prompt_templates 
                WHERE is_active = 1
                ORDER BY asset_type, name
            """)
        
        results = cursor.fetchall()
        conn.close()
        
        if not results:
            filter_desc = f" (类型: {asset_type})" if asset_type else ""
            return f"📭 暂无提示词模板{filter_desc}"
        
        output = "📋 提示词模板列表\n"
        output += "=" * 50 + "\n\n"
        
        current_type = None
        for row in results:
            if row['asset_type'] != current_type:
                current_type = row['asset_type']
                output += f"\n📂 {current_type}\n"
                output += "-" * 30 + "\n"
            
            output += f"  📄 **{row['name']}** (ID: {row['id']})\n"
            if row['asset_subtype']:
                output += f"     子类型: {row['asset_subtype']}\n"
            if row['template_cn']:
                template_preview = row['template_cn'][:50] + '...' if len(row['template_cn']) > 50 else row['template_cn']
                output += f"     模板: {template_preview}\n"
            output += "\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def get_prompt_template(template_id: str) -> str:
    """
    获取提示词模板详情
    
    Args:
        template_id: 模板ID（字符串类型）
        
    Returns:
        模板详情
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT * FROM prompt_templates WHERE id = ?", (template_id,))
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return f"❌ 未找到ID为 {template_id} 的模板"
        
        output = f"📋 模板详情: {row['name']}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 ID: {row['id']}\n"
        output += f"📂 资产类型: {row['asset_type']}\n"
        output += f"📂 子类型: {row['asset_subtype'] or '无'}\n"
        output += f"📂 分类: {row['asset_category'] or '无'}\n"
        output += f"🤖 推荐模型: {row['recommended_model'] or '无'}\n"
        output += f"\n📄 中文模板:\n```\n{row['template_cn'] or '无'}\n```\n"
        if row['template_en']:
            output += f"\n📄 英文模板:\n```\n{row['template_en']}\n```\n"
        if row['negative_template']:
            output += f"\n🚫 负面模板:\n```\n{row['negative_template']}\n```\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


# ============================================================================
# 工具工厂
# ============================================================================

def create_style_tools(analysis_id: str):
    """
    创建绑定项目上下文的风格工具
    
    Args:
        analysis_id: 项目 UUID
        
    Returns:
        工具列表
    """
    # 确保项目上下文已设置
    set_project_context(analysis_id)
    
    @tool
    def get_art_style_bound() -> str:
        """获取当前项目的艺术风格设置"""
        return get_art_style.invoke({})
    
    @tool
    def update_art_style_bound(
        base_style: Optional[str] = None,
        genre: Optional[str] = None,
        mood: Optional[str] = None,
        era: Optional[str] = None,
        visual_direction: Optional[str] = None,
        matched_style_name: Optional[str] = None,
        matched_style_desc: Optional[str] = None
    ) -> str:
        """
        更新当前项目的艺术风格设置
        
        Args:
            base_style: 基础风格（2D动画/3D渲染/水彩/油画）
            genre: 类型（奇幻/科幻/现实/浪漫）
            mood: 情绪（明亮/黑暗/温馨/紧张）
            era: 时代（现代/古代/未来/中世纪）
            visual_direction: 视觉方向（日系/国风/欧美）
            matched_style_name: 匹配的风格名称
            matched_style_desc: 匹配的风格描述
        """
        return update_art_style.invoke({
            "base_style": base_style,
            "genre": genre,
            "mood": mood,
            "era": era,
            "visual_direction": visual_direction,
            "matched_style_name": matched_style_name,
            "matched_style_desc": matched_style_desc
        })
    
    @tool
    def list_style_keywords_bound() -> str:
        """列出可用的风格关键词（用于图像生成）"""
        return list_style_keywords.invoke({})
    
    @tool
    def list_prompt_templates_bound(asset_type: Optional[str] = None) -> str:
        """
        列出可用的提示词模板
        
        Args:
            asset_type: 资产类型筛选（character/scene/shot 等）
        """
        return list_prompt_templates.invoke({"asset_type": asset_type})
    
    @tool
    def get_prompt_template_bound(template_id: str) -> str:
        """
        获取提示词模板详情
        
        Args:
            template_id: 模板ID（字符串类型）
        """
        return get_prompt_template.invoke({"template_id": template_id})
    
    return [
        get_art_style_bound,
        update_art_style_bound,
        list_style_keywords_bound,
        list_prompt_templates_bound,
        get_prompt_template_bound,
    ]


# ============================================================================
# 工具列表
# ============================================================================

STYLE_TOOLS = [
    get_art_style,
    update_art_style,
    list_style_keywords,
    list_prompt_templates,
    get_prompt_template,
]
