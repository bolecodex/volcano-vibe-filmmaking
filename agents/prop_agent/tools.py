"""
🛠️ PropAgent 工具定义

为 DeepAgent 提供的工具函数
"""

from typing import TYPE_CHECKING
from langchain_core.tools import tool

if TYPE_CHECKING:
    from .agent import PropAgent


def create_agent_tools(agent: "PropAgent"):
    """创建 Agent 工具"""
    
    @tool
    def load_chapters() -> str:
        """加载所有章节内容"""
        result = agent.extractor.load_chapters_from_project()
        if result["success"]:
            return f"✅ 加载了 {result['chapter_count']} 个章节"
        return f"❌ 加载失败: {result.get('error', '未知错误')}"
    
    @tool
    def extract_props() -> str:
        """从所有章节中提取道具信息"""
        result = agent.extractor.extract_props()
        if result["success"]:
            return f"✅ 提取了 {result['prop_count']} 个道具"
        return f"❌ 提取失败: {result.get('error', '未知错误')}"
    
    @tool
    def deduplicate_props() -> str:
        """对提取的道具进行去重处理"""
        result = agent.extractor.deduplicate_props()
        if result["success"]:
            return f"✅ 去重完成: {result['original_count']} -> {result['deduped_count']} (合并了 {result['merged_count']} 个)"
        return f"❌ 去重失败: {result.get('error', '未知错误')}"
    
    @tool
    def generate_prompts(style: str) -> str:
        """
        根据指定画风生成生图提示词
        
        Args:
            style: 用户指定的画风，如"水墨画"、"赛博朋克"、"日系动漫"等
        """
        result = agent.extractor.generate_prompts(style)
        if result["success"]:
            return f"✅ 生成了 {result['prompt_count']} 个提示词"
        return f"❌ 生成失败: {result.get('error', '未知错误')}"
    
    @tool
    def save_results() -> str:
        """保存提取结果和生成的提示词"""
        result = agent.extractor.save_results()
        if result["success"]:
            return f"✅ 保存到: {result['output_file']}"
        return f"❌ 保存失败: {result.get('error', '未知错误')}"
    
    @tool
    def get_output() -> str:
        """获取格式化的输出结果"""
        return agent.extractor.get_formatted_output()
    
    return [
        load_chapters,
        extract_props,
        deduplicate_props,
        generate_prompts,
        save_results,
        get_output,
    ]
