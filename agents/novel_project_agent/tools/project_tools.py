# -*- coding: utf-8 -*-
"""
📁 项目基础工具

项目信息查询和管理工具

注意：本模块使用 analysis_id (UUID) 作为项目标识符，
内部会转换为数据库的数字 id 进行查询。
"""

import os
import sqlite3
from typing import Optional, Tuple
from datetime import datetime
from dataclasses import dataclass

from langchain_core.tools import tool


# ============================================================================
# 数据库配置
# ============================================================================

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "novel_analysis.db")
DB_PATH = os.path.abspath(DB_PATH)


def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ============================================================================
# 项目上下文（模块级别）
# ============================================================================

@dataclass
class ProjectContext:
    """项目上下文信息"""
    analysis_id: str  # UUID 字符串
    db_id: int        # 数据库主键 ID
    title: Optional[str] = None


_current_context: Optional[ProjectContext] = None


def resolve_analysis_id(analysis_id: str) -> Optional[Tuple[int, str]]:
    """
    将 analysis_id (UUID) 解析为数据库 ID
    
    Args:
        analysis_id: UUID 字符串
        
    Returns:
        (db_id, title) 元组，如果不存在返回 None
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT na.id, s.title
            FROM novel_analyses na
            LEFT JOIN synopses s ON na.id = s.analysis_id
            WHERE na.analysis_id = ?
        """, (analysis_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return (row['id'], row['title'])
        return None
    except Exception:
        conn.close()
        return None


def set_project_context(analysis_id: str) -> bool:
    """
    设置当前项目上下文
    
    Args:
        analysis_id: UUID 字符串
        
    Returns:
        是否设置成功
    """
    global _current_context
    
    result = resolve_analysis_id(analysis_id)
    if result:
        db_id, title = result
        _current_context = ProjectContext(
            analysis_id=analysis_id,
            db_id=db_id,
            title=title
        )
        return True
    return False


def get_project_context() -> Optional[ProjectContext]:
    """获取当前项目上下文"""
    return _current_context


def get_current_db_id() -> Optional[int]:
    """获取当前项目的数据库 ID"""
    if _current_context:
        return _current_context.db_id
    return None


def get_current_analysis_id() -> Optional[str]:
    """获取当前项目的 analysis_id (UUID)"""
    if _current_context:
        return _current_context.analysis_id
    return None


# ============================================================================
# 工具定义
# ============================================================================

@tool
def get_project_info(analysis_id: Optional[str] = None) -> str:
    """
    获取项目基本信息
    
    Args:
        analysis_id: 项目 UUID（可选，默认使用当前项目）
        
    Returns:
        项目信息
    """
    # 确定要查询的项目
    if analysis_id:
        result = resolve_analysis_id(analysis_id)
        if not result:
            return f"❌ 未找到项目: {analysis_id}"
        db_id, _ = result
    elif _current_context:
        db_id = _current_context.db_id
        analysis_id = _current_context.analysis_id
    else:
        return "❌ 未指定项目，请先设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 查询项目主表和 synopses
        cursor.execute("""
            SELECT na.id, na.analysis_id, na.source_file, na.import_status,
                   na.created_at, na.updated_at, na.novel_title, na.author,
                   s.title, s.genre
            FROM novel_analyses na
            LEFT JOIN synopses s ON na.id = s.analysis_id
            WHERE na.id = ?
        """, (db_id,))
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return f"❌ 未找到项目"
        
        # 优先使用 novel_analyses 表中的 title，如果没有则用 synopses 表的
        title = row['novel_title'] or row['title'] or '未设置'
        
        output = f"📚 项目信息\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 Analysis ID: {row['analysis_id']}\n"
        output += f"📖 小说标题: {title}\n"
        output += f"✍️ 作者: {row['author'] or '未知'}\n"
        output += f"📚 类型: {row['genre'] or '未设置'}\n"
        output += f"📄 源文件: {row['source_file'] or '未上传'}\n"
        output += f"📊 状态: {row['import_status']}\n"
        output += f"🕐 创建时间: {row['created_at']}\n"
        output += f"🕐 更新时间: {row['updated_at']}\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def get_project_stats(analysis_id: Optional[str] = None) -> str:
    """
    获取项目统计信息（角色数、场景数、分镜数等）
    
    Args:
        analysis_id: 项目 UUID（可选，默认使用当前项目）
        
    Returns:
        项目统计
    """
    # 确定要查询的项目
    if analysis_id:
        result = resolve_analysis_id(analysis_id)
        if not result:
            return f"❌ 未找到项目: {analysis_id}"
        db_id, title = result
    elif _current_context:
        db_id = _current_context.db_id
        title = _current_context.title
    else:
        return "❌ 未指定项目，请先设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 如果没有 title，查询一下
        if not title:
            cursor.execute("SELECT title FROM synopses WHERE analysis_id = ?", (db_id,))
            row = cursor.fetchone()
            title = row['title'] if row else '未命名'
        
        stats = {'title': title or '未命名'}
        
        # 角色数量
        cursor.execute("SELECT COUNT(*) as count FROM characters WHERE analysis_id = ?", (db_id,))
        stats['characters'] = cursor.fetchone()['count']
        
        # 场景数量（storyboard_scenes 表）
        cursor.execute("SELECT COUNT(*) as count FROM storyboard_scenes WHERE analysis_id = ?", (db_id,))
        stats['scenes'] = cursor.fetchone()['count']
        
        # 分镜数量（storyboard_shots 表，通过 storyboard_scenes JOIN）
        cursor.execute("""
            SELECT COUNT(*) as count FROM storyboard_shots ss
            JOIN storyboard_scenes sc ON ss.storyboard_scene_id = sc.id
            WHERE sc.analysis_id = ?
        """, (db_id,))
        stats['shots'] = cursor.fetchone()['count']
        
        # 亮点数量
        cursor.execute("SELECT COUNT(*) as count FROM highlights WHERE analysis_id = ?", (db_id,))
        stats['highlights'] = cursor.fetchone()['count']
        
        # 图片状态统计 - 角色
        cursor.execute("""
            SELECT image_status, COUNT(*) as count 
            FROM characters 
            WHERE analysis_id = ?
            GROUP BY image_status
        """, (db_id,))
        char_images = {row['image_status']: row['count'] for row in cursor.fetchall()}
        
        # 图片状态统计 - 分镜
        cursor.execute("""
            SELECT ss.image_status, COUNT(*) as count 
            FROM storyboard_shots ss
            JOIN storyboard_scenes sc ON ss.storyboard_scene_id = sc.id
            WHERE sc.analysis_id = ?
            GROUP BY ss.image_status
        """, (db_id,))
        shot_images = {row['image_status']: row['count'] for row in cursor.fetchall()}
        
        conn.close()
        
        output = f"📊 项目统计: {stats['title']}\n"
        output += "=" * 50 + "\n\n"
        output += f"🎭 角色数: {stats['characters']}\n"
        output += f"🎬 场景数: {stats['scenes']}\n"
        output += f"🎞️ 分镜数: {stats['shots']}\n"
        output += f"⭐ 亮点数: {stats['highlights']}\n\n"
        
        output += "📸 图片状态:\n"
        output += f"  • 角色头像:\n"
        output += f"    ✅ 已完成: {char_images.get('completed', 0)}\n"
        output += f"    ⏳ 待生成: {char_images.get('pending', 0)}\n"
        output += f"    ❌ 失败: {char_images.get('failed', 0)}\n"
        output += f"  • 分镜图片:\n"
        output += f"    ✅ 已完成: {shot_images.get('completed', 0)}\n"
        output += f"    ⏳ 待生成: {shot_images.get('pending', 0)}\n"
        output += f"    ❌ 失败: {shot_images.get('failed', 0)}\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 统计错误: {str(e)}"


@tool
def list_highlights(analysis_id: Optional[str] = None, limit: int = 20) -> str:
    """
    列出项目的精彩片段/亮点
    
    Args:
        analysis_id: 项目 UUID（可选，默认使用当前项目）
        limit: 返回数量限制
        
    Returns:
        亮点列表
    """
    # 确定要查询的项目
    if analysis_id:
        result = resolve_analysis_id(analysis_id)
        if not result:
            return f"❌ 未找到项目: {analysis_id}"
        db_id, _ = result
    elif _current_context:
        db_id = _current_context.db_id
    else:
        return "❌ 未指定项目，请先设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT id, "index" as highlight_index, title, description, highlight_type
            FROM highlights
            WHERE analysis_id = ?
            ORDER BY "index"
            LIMIT ?
        """, (db_id, limit))
        
        results = cursor.fetchall()
        conn.close()
        
        if not results:
            return f"📭 项目暂无亮点数据"
        
        output = f"⭐ 亮点列表 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for row in results:
            hl_type = row['highlight_type'] or '未知'
            output += f"  {row['highlight_index']}. **{row['title'] or '无标题'}** [{hl_type}]\n"
            output += f"     ID: {row['id']}\n"
            if row['description']:
                desc = row['description'][:60] + '...' if len(row['description']) > 60 else row['description']
                output += f"     {desc}\n"
            output += "\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def validate_project(analysis_id: Optional[str] = None) -> str:
    """
    验证项目数据完整性
    
    Args:
        analysis_id: 项目 UUID（可选，默认使用当前项目）
        
    Returns:
        验证结果
    """
    # 确定要查询的项目
    if analysis_id:
        result = resolve_analysis_id(analysis_id)
        if not result:
            return f"❌ 未找到项目: {analysis_id}"
        db_id, title = result
    elif _current_context:
        db_id = _current_context.db_id
        title = _current_context.title
        analysis_id = _current_context.analysis_id
    else:
        return "❌ 未指定项目，请先设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    issues = []
    warnings = []
    
    try:
        # 检查是否有角色
        cursor.execute("SELECT COUNT(*) as count FROM characters WHERE analysis_id = ?", (db_id,))
        char_count = cursor.fetchone()['count']
        if char_count == 0:
            warnings.append("⚠️ 项目暂无角色数据")
        
        # 检查角色是否有缺失信息
        cursor.execute("""
            SELECT COUNT(*) as count FROM characters 
            WHERE analysis_id = ? AND (name IS NULL OR name = '')
        """, (db_id,))
        if cursor.fetchone()['count'] > 0:
            issues.append("❌ 存在无名称的角色")
        
        # 检查场景
        cursor.execute("SELECT COUNT(*) as count FROM storyboard_scenes WHERE analysis_id = ?", (db_id,))
        scene_count = cursor.fetchone()['count']
        if scene_count == 0:
            warnings.append("⚠️ 项目暂无场景数据")
        
        # 检查分镜（通过 storyboard_scenes JOIN）
        cursor.execute("""
            SELECT COUNT(*) as count FROM storyboard_shots ss
            JOIN storyboard_scenes sc ON ss.storyboard_scene_id = sc.id
            WHERE sc.analysis_id = ?
        """, (db_id,))
        shot_count = cursor.fetchone()['count']
        if shot_count == 0:
            warnings.append("⚠️ 项目暂无分镜数据")
        
        # 检查孤立分镜（无关联场景）- storyboard_shots 通过 storyboard_scene_id 关联
        cursor.execute("""
            SELECT COUNT(*) as count FROM storyboard_shots 
            WHERE storyboard_scene_id IS NULL
        """)
        orphan_shots = cursor.fetchone()['count']
        if orphan_shots > 0:
            warnings.append(f"⚠️ 有 {orphan_shots} 个分镜未关联场景")
        
        conn.close()
        
        output = f"🔍 项目验证: {title or analysis_id}\n"
        output += "=" * 50 + "\n\n"
        
        if not issues and not warnings:
            output += "✅ 项目数据完整，无问题！\n"
        else:
            if issues:
                output += "❌ 错误:\n"
                for issue in issues:
                    output += f"  {issue}\n"
                output += "\n"
            
            if warnings:
                output += "⚠️ 警告:\n"
                for warning in warnings:
                    output += f"  {warning}\n"
        
        output += f"\n📊 数据概览: {char_count} 角色 | {scene_count} 场景 | {shot_count} 分镜"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 验证错误: {str(e)}"


# ============================================================================
# 工具工厂
# ============================================================================

def create_project_tools(analysis_id: str):
    """
    创建绑定项目上下文的工具
    
    Args:
        analysis_id: 项目 UUID
        
    Returns:
        工具列表
    """
    # 设置全局项目上下文
    if not set_project_context(analysis_id):
        raise ValueError(f"项目不存在: {analysis_id}")
    
    @tool
    def get_project_info_bound() -> str:
        """获取当前项目的基本信息"""
        return get_project_info.invoke({})
    
    @tool
    def get_project_stats_bound() -> str:
        """获取当前项目的统计信息（角色数、场景数、分镜数等）"""
        return get_project_stats.invoke({})
    
    @tool
    def list_highlights_bound(limit: int = 20) -> str:
        """
        列出当前项目的精彩片段/亮点
        
        Args:
            limit: 返回数量限制
        """
        return list_highlights.invoke({"limit": limit})
    
    @tool
    def validate_project_bound() -> str:
        """验证当前项目的数据完整性"""
        return validate_project.invoke({})
    
    return [
        get_project_info_bound,
        get_project_stats_bound,
        list_highlights_bound,
        validate_project_bound,
    ]


# ============================================================================
# 工具列表
# ============================================================================

PROJECT_TOOLS = [
    get_project_info,
    get_project_stats,
    list_highlights,
    validate_project,
]
