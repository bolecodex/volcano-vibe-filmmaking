# -*- coding: utf-8 -*-
"""
📍 页面上下文模型

提供通用的页面上下文模型，用于前端传递用户当前所在页面、聚焦实体等信息，
帮助 Agent 快速理解用户意图，减少反问。

使用方式：
1. 在 API 的 ChatRequest 中添加 page_context 字段
2. 调用 enhance_message_with_page_context() 将上下文注入到用户消息中
3. Agent 的系统提示词中需包含对 <page_context> 标签的解析指南
"""

from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, Field


# ============================================================================
# 页面上下文模型
# ============================================================================

class EntityFocus(BaseModel):
    """
    聚焦的实体信息
    
    当用户在前端选中或查看某个实体时，记录该实体的类型和 ID。
    """
    type: Literal[
        'character', 'scene', 'shot', 'prop', 'style', 'screenplay',  # 项目内实体
        'public_character',  # 公共角色库实体
    ]
    id: int
    name: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


class SelectedEntity(BaseModel):
    """
    选中的实体（用于批量操作）
    """
    type: str
    id: int
    name: Optional[str] = None


class PageState(BaseModel):
    """页面状态"""
    editing: Optional[bool] = None
    modal: Optional[str] = None
    expanded: Optional[List[str]] = None


class PageContext(BaseModel):
    """
    页面上下文信息
    
    用于前端传递用户当前所在页面、聚焦实体等信息，
    帮助 Agent 快速理解用户意图，减少反问。
    
    Attributes:
        page: 当前页面标识 (workbench, character-library, etc.)
        tab: 当前 Tab 标识 (characters, scenes, public-characters, etc.)
        focus: 当前聚焦的实体
        selected: 选中的实体列表（批量操作）
        state: 页面状态（编辑中、弹窗等）
    """
    page: str = Field(..., description="当前页面标识")
    tab: Optional[str] = Field(None, description="当前 Tab 标识")
    focus: Optional[EntityFocus] = Field(None, description="当前聚焦的实体")
    selected: Optional[List[SelectedEntity]] = Field(None, description="选中的实体列表（批量操作）")
    state: Optional[PageState] = Field(None, description="页面状态")
    
    def to_prompt_text(self) -> str:
        """
        转换为适合注入提示词的文本格式
        
        Returns:
            格式化的页面上下文文本，用于注入到用户消息前
        """
        lines = []
        
        # 页面位置
        page_display = self._get_page_display()
        lines.append(f"📍 页面: {page_display}")
        
        # 聚焦实体
        if self.focus:
            lines.append(f"🎯 聚焦: {self._format_focus()}")
        
        # 选中实体（包含详细 ID 列表）
        if self.selected and len(self.selected) > 0:
            entity_types = set(e.type for e in self.selected)
            type_display = self._get_entity_type_display(list(entity_types)[0]) if len(entity_types) == 1 else "实体"
            # 构建选中实体的详细列表
            selected_items = []
            for e in self.selected:
                e_type = self._get_entity_type_display(e.type)
                e_name = e.name or f"ID:{e.id}"
                selected_items.append(f"{e_type}「{e_name}」(ID:{e.id})")
            lines.append(f"☑️ 已选: {len(self.selected)} 个{type_display} → {', '.join(selected_items)}")
        
        # 编辑状态
        if self.state and self.state.editing:
            lines.append("✏️ 编辑中")
        
        return "\n".join(lines)
    
    def _get_page_display(self) -> str:
        """获取页面的友好显示名称"""
        page_names = {
            "workbench": "项目工作台",
            "home": "首页",
            "library": "素材库",
            "settings": "设置",
            "character-library": "公共角色库",
        }
        tab_names = {
            "characters": "角色列表",
            "scenes": "场景列表",
            "storyboard": "分镜头列表",
            "shots": "分镜列表",
            "props": "道具列表",
            "style": "风格设置",
            "screenplay": "剧本",
            "overview": "概览",
            "public-characters": "公共角色列表",
        }
        
        page_display = page_names.get(self.page, self.page)
        if self.tab:
            tab_display = tab_names.get(self.tab, self.tab)
            return f"{page_display} > {tab_display}"
        return page_display
    
    def _get_entity_type_display(self, entity_type: str) -> str:
        """获取实体类型的中文名称"""
        type_names = {
            "character": "角色",
            "scene": "场景",
            "shot": "分镜",
            "prop": "道具",
            "style": "风格",
            "screenplay": "剧本",
            "public_character": "公共角色",
        }
        return type_names.get(entity_type, entity_type)
    
    def _format_focus(self) -> str:
        """格式化聚焦实体信息"""
        if not self.focus:
            return ""
        
        type_display = self._get_entity_type_display(self.focus.type)
        name = self.focus.name or f"ID:{self.focus.id}"
        result = f"{type_display}「{name}」(ID:{self.focus.id})"
        
        # 添加附加信息
        if self.focus.context:
            extras = []
            if "role_type" in self.focus.context:
                role_types = {
                    "protagonist": "主角",
                    "supporting": "配角",
                    "minor": "次要角色",
                    "extra": "群演",
                }
                role_display = role_types.get(self.focus.context["role_type"], self.focus.context["role_type"])
                extras.append(role_display)
            if "gender" in self.focus.context:
                extras.append(self.focus.context["gender"])
            if "category" in self.focus.context:
                extras.append(self.focus.context["category"])
            if extras:
                result += f" [{'/'.join(extras)}]"
        
        return result


# ============================================================================
# 消息增强函数
# ============================================================================

def enhance_message_with_page_context(message: str, page_context: Optional[PageContext]) -> str:
    """
    用页面上下文增强用户消息
    
    将 page_context 转换为 <page_context> 标签，注入到用户消息前面。
    这样 Agent 可以从消息中解析上下文，快速理解用户意图。
    
    Args:
        message: 原始用户消息
        page_context: 页面上下文（可选）
        
    Returns:
        增强后的消息（如果有上下文）或原始消息
        
    Example:
        >>> ctx = PageContext(page="character-library", focus=EntityFocus(type="public_character", id=42, name="白衣剑客"))
        >>> enhance_message_with_page_context("生成预览图", ctx)
        '''<page_context>
        📍 页面: 公共角色库
        🎯 聚焦: 公共角色「白衣剑客」(ID:42)
        </page_context>
        
        生成预览图'''
    """
    if not page_context:
        return message
    
    context_text = page_context.to_prompt_text()
    if not context_text:
        return message
    
    # 用 <page_context> 标签包裹上下文，便于 Agent 解析
    enhanced_message = f"""<page_context>
{context_text}
</page_context>

{message}"""
    
    return enhanced_message


# ============================================================================
# 导出
# ============================================================================

__all__ = [
    'PageContext',
    'EntityFocus',
    'SelectedEntity',
    'PageState',
    'enhance_message_with_page_context',
]
