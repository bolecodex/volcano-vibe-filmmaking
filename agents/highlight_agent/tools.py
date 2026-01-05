"""
🔧 Agent 工具定义

定义 HighlightAgent 使用的所有工具函数
"""

import json
from typing import TYPE_CHECKING

from langchain_core.tools import tool

if TYPE_CHECKING:
    from .agent import HighlightAgent


def create_agent_tools(agent: "HighlightAgent"):
    """
    创建 Agent 工具集
    
    Args:
        agent: HighlightAgent 实例
        
    Returns:
        工具列表
    """
    
    # ========================================================================
    # 内容加载
    # ========================================================================
    
    @tool
    def load_content(content: str) -> str:
        """
        加载小说/剧本内容
        
        直接传入小说或剧本的文本内容进行分析。
        
        Args:
            content: 小说/剧本的文本内容
            
        Returns:
            加载结果信息（JSON格式）
        """
        result = agent.extractor.load_content(content)
        
        if result.get("success"):
            agent._log(f"📄 已加载内容，共 {result['word_count']} 字")
        else:
            agent._log(f"❌ 加载失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def load_file(file_path: str) -> str:
        """
        从文件加载小说/剧本内容
        
        Args:
            file_path: 文件路径
            
        Returns:
            加载结果信息（JSON格式）
        """
        result = agent.extractor.load_file(file_path)
        
        if result.get("success"):
            agent._log(f"📂 已从文件加载内容: {file_path}")
            agent._log(f"   共 {result['word_count']} 字")
        else:
            agent._log(f"❌ 加载失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 分析功能
    # ========================================================================
    
    @tool
    def analyze() -> str:
        """
        分析内容，生成梗概和亮点 ⭐
        
        一次性完成内容分析，生成：
        - 内容梗概（标题、类型、概要、核心冲突等）
        - 3-5个剧本亮点（标题、描述、类型、场景等）
        
        Returns:
            分析结果（JSON格式）
        """
        agent._log("🔍 开始分析内容...")
        
        result = agent.extractor.analyze()
        
        if result.get("success"):
            agent._log("✅ 分析完成")
            analysis = result.get("analysis", {})
            synopsis = analysis.get("synopsis", {})
            highlights = analysis.get("highlights", [])
            
            agent._log(f"   标题: {synopsis.get('title')}")
            agent._log(f"   类型: {synopsis.get('genre')}")
            agent._log(f"   亮点数: {len(highlights)}")
        else:
            agent._log(f"❌ 分析失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def generate_synopsis() -> str:
        """
        生成内容梗概
        
        单独生成内容梗概，包括：
        - 标题、类型、概要
        - 核心冲突、主要角色
        - 故事背景、基调
        
        Returns:
            梗概结果（JSON格式）
        """
        agent._log("📝 开始生成梗概...")
        
        result = agent.extractor.generate_synopsis()
        
        if result.get("success"):
            agent._log("✅ 梗概生成完成")
            synopsis = result.get("synopsis", {})
            agent._log(f"   标题: {synopsis.get('title')}")
            agent._log(f"   类型: {synopsis.get('genre')}")
        else:
            agent._log(f"❌ 梗概生成失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def extract_highlights() -> str:
        """
        提取剧本亮点
        
        提取3-5个最精彩的剧本亮点，每个亮点包括：
        - 亮点标题和详细描述
        - 亮点类型和场景描述
        - 关键元素和情感冲击
        
        Returns:
            亮点列表（JSON格式）
        """
        agent._log("🌟 开始提取亮点...")
        
        result = agent.extractor.extract_highlights()
        
        if result.get("success"):
            highlights = result.get("highlights", [])
            agent._log(f"✅ 提取到 {len(highlights)} 个亮点")
            for h in highlights:
                agent._log(f"   亮点{h.get('index')}: {h.get('title')}")
        else:
            agent._log(f"❌ 亮点提取失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 查询功能
    # ========================================================================
    
    @tool
    def get_result() -> str:
        """
        获取完整分析结果
        
        Returns:
            分析结果（JSON格式）
        """
        result = agent.extractor.get_result()
        
        if result:
            return json.dumps(result, ensure_ascii=False, indent=2)
        return json.dumps({"error": "尚未进行分析"}, ensure_ascii=False)
    
    @tool
    def get_formatted_output() -> str:
        """
        获取格式化输出
        
        以用户友好的格式输出分析结果，包括：
        - 内容梗概
        - 剧本亮点列表
        
        Returns:
            格式化的文本输出
        """
        output = agent.extractor.get_formatted_output()
        
        if output:
            return output
        return "尚未进行分析，请先调用 analyze 或分步骤调用 generate_synopsis 和 extract_highlights"
    
    @tool
    def get_synopsis() -> str:
        """
        获取内容梗概
        
        Returns:
            梗概信息（JSON格式）
        """
        if agent.extractor.state.analysis:
            return json.dumps(
                agent.extractor.state.analysis.synopsis.to_dict(),
                ensure_ascii=False,
                indent=2
            )
        return json.dumps({"error": "尚未生成梗概"}, ensure_ascii=False)
    
    @tool
    def get_highlights() -> str:
        """
        获取亮点列表
        
        Returns:
            亮点列表（JSON格式）
        """
        if agent.extractor.state.analysis:
            highlights = agent.extractor.state.analysis.highlights
            return json.dumps(
                [h.to_dict() for h in highlights],
                ensure_ascii=False,
                indent=2
            )
        return json.dumps({"error": "尚未提取亮点"}, ensure_ascii=False)
    
    @tool
    def get_highlight(index: int) -> str:
        """
        获取指定序号的亮点
        
        Args:
            index: 亮点序号（从1开始）
            
        Returns:
            亮点信息（JSON格式）
        """
        if agent.extractor.state.analysis:
            highlight = agent.extractor.state.analysis.get_highlight(index)
            if highlight:
                return json.dumps(highlight.to_dict(), ensure_ascii=False, indent=2)
            return json.dumps({"error": f"未找到序号为 {index} 的亮点"}, ensure_ascii=False)
        return json.dumps({"error": "尚未进行分析"}, ensure_ascii=False)
    
    # ========================================================================
    # 保存功能
    # ========================================================================
    
    @tool
    def save_result(output_path: str) -> str:
        """
        保存分析结果到文件
        
        Args:
            output_path: 输出文件路径
            
        Returns:
            保存结果信息（JSON格式）
        """
        result = agent.extractor.save_result(output_path)
        
        if result.get("success"):
            agent._log(f"💾 结果已保存到: {result['output_file']}")
        else:
            agent._log(f"❌ 保存失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 完整流程
    # ========================================================================
    
    @tool
    def run_full_analysis(content: str) -> str:
        """
        执行完整的亮点分析流程
        
        自动执行以下步骤:
        1. 加载内容
        2. 分析生成梗概和亮点
        3. 输出格式化结果
        
        Args:
            content: 小说/剧本内容
            
        Returns:
            完整分析结果（JSON格式）
        """
        agent._log("\n" + "=" * 60)
        agent._log("🚀 开始完整亮点分析流程")
        agent._log("=" * 60)
        
        # Step 1: 加载内容
        load_result = agent.extractor.load_content(content)
        if not load_result.get("success"):
            return json.dumps({"error": f"加载失败: {load_result.get('error')}"}, ensure_ascii=False)
        
        agent._log(f"📄 已加载内容，共 {load_result['word_count']} 字")
        
        # Step 2: 分析
        analysis_result = agent.extractor.analyze()
        if not analysis_result.get("success"):
            return json.dumps({"error": f"分析失败: {analysis_result.get('error')}"}, ensure_ascii=False)
        
        agent._log("✅ 分析完成")
        
        # Step 3: 格式化输出
        formatted = agent.extractor.get_formatted_output()
        
        agent._log("\n" + "=" * 60)
        agent._log("✅ 完整亮点分析流程结束")
        agent._log("=" * 60)
        
        return json.dumps({
            "success": True,
            "analysis": analysis_result.get("analysis"),
            "formatted_output": formatted,
        }, ensure_ascii=False, indent=2)
    
    # 返回所有工具
    return [
        # 内容加载
        load_content,
        load_file,
        
        # 分析功能
        analyze,
        generate_synopsis,
        extract_highlights,
        
        # 查询功能
        get_result,
        get_formatted_output,
        get_synopsis,
        get_highlights,
        get_highlight,
        
        # 保存功能
        save_result,
        
        # 完整流程
        run_full_analysis,
    ]

