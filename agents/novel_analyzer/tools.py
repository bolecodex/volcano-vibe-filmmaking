"""
[TOOL] NovelAnalyzer 工具函数

编排Agent的工具集定义。
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List

from langchain_core.tools import tool

if TYPE_CHECKING:
    from .agent import NovelAnalyzerOrchestrator


def create_orchestrator_tools(orchestrator: "NovelAnalyzerOrchestrator") -> List:
    """
    创建编排器工具集
    
    Args:
        orchestrator: NovelAnalyzerOrchestrator 实例
        
    Returns:
        工具列表
    """
    
    @tool
    def load_novel_content(file_path: str = None, content: str = None) -> Dict[str, Any]:
        """
        加载小说内容
        
        Args:
            file_path: 小说文件路径 (与 content 二选一)
            content: 小说文本内容 (与 file_path 二选一)
        
        Returns:
            { success: bool, content_length: int, preview: str }
        """
        return orchestrator._tool_load_content(file_path=file_path, content=content)
    
    @tool
    def analyze_highlights() -> Dict[str, Any]:
        """
        分析故事梗概和亮点 (调用 HighlightAgent)
        
        Returns:
            { 
                success: bool, 
                synopsis: { title, genre, summary, core_conflict, ... },
                highlights: [{ index, title, description, type }, ...]
            }
        """
        return orchestrator._tool_analyze_highlights()
    
    @tool
    def analyze_style() -> Dict[str, Any]:
        """
        分析美术风格 (调用 StylePromptAgent)
        
        Returns:
            {
                success: bool,
                base_style: str,
                style_keywords: [...],
                detailed_prompt: str,
                mood: str,
                genre: str
            }
        """
        return orchestrator._tool_analyze_style()
    
    @tool
    def extract_entities(style: str = None) -> Dict[str, Any]:
        """
        提取角色和场景实体 (调用 EntityAgent)
        
        Args:
            style: 画风设定 (可选，默认使用 StyleAgent 分析的风格)
        
        Returns:
            {
                success: bool,
                characters: [...],
                scenes: [...],
                character_count: int,
                scene_count: int
            }
        """
        return orchestrator._tool_extract_entities(style=style)
    
    @tool
    def aggregate_results() -> Dict[str, Any]:
        """
        聚合所有分析结果
        
        Returns:
            {
                success: bool,
                synopsis: {...},
                art_style: {...},
                entities: {...}
            }
        """
        return orchestrator._tool_aggregate_results()
    
    @tool
    def get_formatted_output() -> str:
        """
        获取格式化的最终输出 (Markdown格式)
        
        Returns:
            格式化的分析报告
        """
        return orchestrator._tool_get_formatted_output()
    
    return [
        load_novel_content,
        analyze_highlights,
        analyze_style,
        extract_entities,
        aggregate_results,
        get_formatted_output,
    ]

