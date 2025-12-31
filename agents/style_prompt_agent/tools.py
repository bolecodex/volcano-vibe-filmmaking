"""
StylePromptAgent 工具定义

为 DeepAgent 框架提供的工具函数
"""

from __future__ import annotations

from typing import TYPE_CHECKING, List

if TYPE_CHECKING:
    from .agent import StylePromptAgent


def create_agent_tools(agent: "StylePromptAgent") -> List:
    """
    创建 Agent 工具列表
    
    Args:
        agent: StylePromptAgent 实例
        
    Returns:
        工具函数列表
    """
    from langchain_core.tools import tool
    
    @tool
    def load_novel_content(content: str) -> str:
        """加载小说内容进行分析
        
        Args:
            content: 小说文本内容
            
        Returns:
            加载结果说明
        """
        result = agent.extractor.load_novel_content(content)
        if result.get("success"):
            return f"成功加载小说内容，共 {result['content_length']} 字符"
        return f"加载失败: {result.get('error')}"
    
    @tool
    def load_novel_file(file_path: str) -> str:
        """从文件加载小说内容
        
        Args:
            file_path: 小说文件路径
            
        Returns:
            加载结果说明
        """
        result = agent.extractor.load_novel_file(file_path)
        if result.get("success"):
            return f"成功加载文件 {file_path}，共 {result['content_length']} 字符"
        return f"加载失败: {result.get('error')}"
    
    @tool
    def analyze_style() -> str:
        """分析小说的视觉风格特征
        
        Returns:
            风格分析结果
        """
        result = agent.extractor.analyze_style()
        if "error" in result:
            return f"分析失败: {result['error']}"
        
        analysis = result["analysis"]
        return (
            f"风格分析完成:\n"
            f"- 题材类型: {analysis.get('genre', '未知')}\n"
            f"- 情绪基调: {analysis.get('mood', '未知')}\n"
            f"- 视觉风格: {analysis.get('visual_style', {})}"
        )
    
    @tool
    def generate_style_prompt() -> str:
        """生成详细的风格提示词
        
        Returns:
            风格提示词生成结果
        """
        result = agent.extractor.generate_style_prompt()
        if "error" in result:
            return f"生成失败: {result['error']}"
        
        style_prompt = result["style_prompt"]
        return (
            f"风格提示词生成完成:\n"
            f"- 基础风格: {style_prompt.get('base_style', '未知')}\n"
            f"- 详细描述: {style_prompt.get('detailed_description', '')[:100]}..."
        )
    
    @tool
    def format_final_output() -> str:
        """格式化并输出最终的风格提示词
        
        Returns:
            格式化的风格提示词文本
        """
        result = agent.extractor.format_final_output()
        if "error" in result:
            return f"格式化失败: {result['error']}"
        
        return result["formatted_output"]
    
    @tool
    def run_full_extraction() -> str:
        """执行完整的风格提示词提取流程
        
        Returns:
            完整的风格提示词结果
        """
        result = agent.extractor.run_full_extraction()
        if "error" in result:
            return f"提取失败: {result['error']}"
        
        return result["formatted_output"]
    
    return [
        load_novel_content,
        load_novel_file,
        analyze_style,
        generate_style_prompt,
        format_final_output,
        run_full_extraction,
    ]

