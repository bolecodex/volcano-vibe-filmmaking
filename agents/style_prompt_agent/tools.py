"""
StylePromptAgent 工具定义

为 Agent 框架提供的工具函数，支持数据库集成

工具可以独立使用，也可以集成到其他 Agent 中。
"""

from __future__ import annotations

from typing import List, Optional

from langchain_core.tools import tool


# ============================================================================
# 从 agent.py 导入核心工具
# ============================================================================

from .agent import (
    # 核心工具
    load_novel_content,
    load_novel_file,
    analyze_style_lite,
    match_style,
    run_style_matching,
    get_style_result,
    get_style_anchor_data,
    list_style_templates,
    save_style_to_database,
    # 工具获取函数
    get_style_prompt_tools,
    # 上下文
    StylePromptContext,
)


# ============================================================================
# 额外的数据库工具
# ============================================================================

@tool
def get_style_template_by_id(template_id: int) -> str:
    """获取风格模版详情
    
    Args:
        template_id: 模版 ID
        
    Returns:
        模版详情
    """
    try:
        from backend.models.project_db import StyleTemplate, get_project_database
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            template = session.query(StyleTemplate).filter(
                StyleTemplate.id == template_id
            ).first()
            
            if not template:
                return f"未找到 ID 为 {template_id} 的风格模版"
            
            lines = [
                f"风格模版: {template.name}",
                f"  ID: {template.id}",
                f"  分类: {template.category or '未分类'}",
                f"  内置: {'是' if template.is_builtin else '否'}",
                f"  使用次数: {template.usage_count or 0}",
            ]
            
            if template.description:
                lines.append(f"  描述: {template.description}")
            if template.style_prompt:
                lines.append(f"  风格提示词: {template.style_prompt[:100]}...")
            if template.negative_prompt:
                lines.append(f"  负向提示词: {template.negative_prompt[:50]}...")
            if template.lighting_style:
                lines.append(f"  光影风格: {template.lighting_style}")
            
            return "\n".join(lines)
        finally:
            session.close()
    except Exception as e:
        return f"查询失败: {str(e)}"


@tool
def get_project_style_anchor(project_id: str) -> str:
    """获取项目的风格锚点
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        风格锚点信息
    """
    try:
        from backend.models.project_db import (
            Project, StyleAnchor, StyleTemplate, get_project_database
        )
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            # 查找项目
            project = session.query(Project).filter(
                Project.project_id == project_id
            ).first()
            
            if not project:
                return f"未找到项目: {project_id}"
            
            # 查找风格锚点
            anchor = session.query(StyleAnchor).filter(
                StyleAnchor.project_id == project.id
            ).first()
            
            if not anchor:
                return f"项目 '{project.name}' 暂无风格设置"
            
            # 获取关联的模版名称
            template_name = None
            if anchor.template_id:
                template = session.query(StyleTemplate).filter(
                    StyleTemplate.id == anchor.template_id
                ).first()
                template_name = template.name if template else None
            
            lines = [
                f"项目风格锚点: {project.name}",
                f"  基础风格: {anchor.base_style or '未设置'}",
                f"  来源模版: {template_name or '无'}",
                f"  光影风格: {anchor.lighting_style or '未设置'}",
            ]
            
            if anchor.style_prompt:
                lines.append(f"  风格提示词: {anchor.style_prompt[:100]}...")
            if anchor.negative_prompt:
                lines.append(f"  负向提示词: {anchor.negative_prompt[:50]}...")
            if anchor.color_palette:
                colors = anchor.color_palette
                if isinstance(colors, list):
                    lines.append(f"  色彩方案: {', '.join(colors)}")
            
            return "\n".join(lines)
        finally:
            session.close()
    except Exception as e:
        return f"查询失败: {str(e)}"


# ============================================================================
# 工具集合函数
# ============================================================================

def create_db_tools() -> List:
    """
    创建数据库操作工具列表
    
    Returns:
        数据库操作工具列表
    """
    return [
        list_style_templates,
        get_style_template_by_id,
        get_project_style_anchor,
        save_style_to_database,
    ]


def create_all_tools() -> List:
    """
    创建所有风格提示词相关工具
    
    Returns:
        完整的工具列表
    """
    return [
        # 核心工具
        load_novel_content,
        load_novel_file,
        analyze_style_lite,
        match_style,
        run_style_matching,
        get_style_result,
        get_style_anchor_data,
        # 数据库工具
        list_style_templates,
        get_style_template_by_id,
        get_project_style_anchor,
        save_style_to_database,
    ]
