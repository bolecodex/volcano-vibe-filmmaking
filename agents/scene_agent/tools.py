"""
🔧 Agent 工具定义

定义 SceneAgent 使用的所有工具函数
"""

import json
from typing import TYPE_CHECKING

from langchain_core.tools import tool

if TYPE_CHECKING:
    from .agent import SceneAgent


def create_agent_tools(agent: "SceneAgent"):
    """
    创建 Agent 工具集
    
    Args:
        agent: SceneAgent 实例
        
    Returns:
        工具列表
    """
    
    @tool
    def load_chapters() -> str:
        """
        加载章节目录
        
        自动从当前项目加载所有章节文件。
        
        Returns:
            加载结果信息（JSON格式）
        """
        try:
            result = agent.extractor.load_chapters_from_project()
            agent._log(f"📂 加载 {result['chapter_count']} 个章节")
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
    
    @tool
    def get_chapter_count() -> str:
        """
        获取章节总数
        
        Returns:
            章节数量信息
        """
        return json.dumps({
            "chapter_count": agent.extractor.state.chapter_count
        }, ensure_ascii=False)
    
    @tool
    def set_style(style: str) -> str:
        """
        设置场景风格
        
        Args:
            style: 风格描述（如：写实、唯美、奇幻等）
            
        Returns:
            设置结果
        """
        agent.extractor.set_style(style)
        agent._log(f"🎨 设置风格: {style}")
        return json.dumps({
            "success": True,
            "style": style
        }, ensure_ascii=False)
    
    @tool
    def extract_scenes_from_chapter(chapter_index: int) -> str:
        """
        从单个章节提取场景
        
        Args:
            chapter_index: 章节索引（从0开始）
            
        Returns:
            场景提取结果（JSON格式）
        """
        result = agent.extractor.extract_scenes_from_chapter(chapter_index)
        return json.dumps(result, ensure_ascii=False)
    
    @tool
    def extract_all_scenes(max_concurrency: int = 50, max_retries: int = 3) -> str:
        """
        并发从所有章节提取场景 ⭐
        
        使用 ThreadPoolExecutor 并发调用 LLM 提取场景。
        默认 20 并发，失败自动重试 3 次。
        
        Args:
            max_concurrency: 最大并发数（默认 20）
            max_retries: 失败重试次数（默认 3）
            
        Returns:
            处理结果摘要（JSON格式）
        """
        agent._log(f"🚀 开始并发提取场景 (并发数: {max_concurrency})...")
        result = agent.extractor.extract_all_scenes_concurrent(
            max_concurrency=max_concurrency,
            max_retries=max_retries
        )
        
        if result.get("success"):
            agent._log(f"✅ 场景提取完成: {result['processed']}/{result['total_chapters']} 章节, 共 {result['total_scenes']} 个场景")
        else:
            agent._log(f"⚠️ 场景提取部分失败: {result['failed']} 个章节失败")
        
        return json.dumps(result, ensure_ascii=False)
    
    @tool
    def merge_similar_scenes() -> str:
        """
        合并相似场景
        
        分析已提取的所有场景，将相似或重复的场景合并。
        
        Returns:
            合并结果（JSON格式）
        """
        agent._log("🔄 开始合并相似场景...")
        result = agent.extractor.merge_similar_scenes()
        
        if result.get("success"):
            agent._log(f"✅ 场景合并完成: {result['original_count']} → {result['merged_count']}")
        else:
            agent._log(f"⚠️ 场景合并失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False)
    
    @tool
    def get_chapter_scenes(chapter_index: int) -> str:
        """
        获取单章场景列表
        
        Args:
            chapter_index: 章节索引
            
        Returns:
            章节场景列表（JSON格式）
        """
        scenes = agent.extractor.state.get_chapter_scenes(chapter_index)
        return json.dumps({
            "chapter_index": chapter_index,
            "scene_count": len(scenes),
            "scenes": [s.to_dict() for s in scenes]
        }, ensure_ascii=False)
    
    @tool
    def get_all_scenes() -> str:
        """
        获取所有场景列表
        
        Returns:
            所有场景列表（JSON格式）
        """
        scenes = agent.extractor.state.get_all_scenes()
        return json.dumps({
            "scene_count": len(scenes),
            "scenes": [s.to_dict() for s in scenes]
        }, ensure_ascii=False)
    
    @tool
    def get_merged_scenes() -> str:
        """
        获取合并后的场景列表
        
        Returns:
            合并后的场景列表（JSON格式）
        """
        scenes = agent.extractor.state.merged_scenes
        return json.dumps({
            "scene_count": len(scenes),
            "scenes": [s.to_dict() for s in scenes]
        }, ensure_ascii=False)
    
    @tool
    def get_scene_stats() -> str:
        """
        获取统计信息
        
        Returns:
            统计信息（JSON格式）
        """
        return json.dumps(agent.extractor.state.get_stats(), ensure_ascii=False)
    
    @tool
    def save_results() -> str:
        """
        保存结果到文件
        
        Returns:
            保存结果信息（JSON格式）
        """
        result = agent.extractor.save_results()
        agent._log(f"💾 结果已保存到: {result['output_file']}")
        return json.dumps(result, ensure_ascii=False)
    
    @tool
    def run_full_extraction() -> str:
        """
        执行完整的场景提取流程
        
        自动执行以下步骤:
        1. 加载章节
        2. 并发提取所有场景
        3. 合并相似场景
        4. 保存结果
        
        Returns:
            完整处理结果（JSON格式）
        """
        results = {}
        
        # Step 1: 加载章节
        try:
            load_result = agent.extractor.load_chapters_from_project()
            results["load"] = load_result
            agent._log(f"📂 加载 {load_result['chapter_count']} 个章节")
        except Exception as e:
            return json.dumps({"success": False, "error": f"加载章节失败: {str(e)}"}, ensure_ascii=False)
        
        # Step 2: 并发提取场景
        agent._log("🚀 开始并发提取场景...")
        extract_result = agent.extractor.extract_all_scenes_concurrent()
        results["extract"] = extract_result
        agent._log(f"✅ 提取完成: {extract_result.get('total_scenes', 0)} 个场景")
        
        # Step 3: 合并场景
        agent._log("🔄 合并相似场景...")
        merge_result = agent.extractor.merge_similar_scenes()
        results["merge"] = merge_result
        if merge_result.get("success"):
            agent._log(f"✅ 合并完成: {merge_result['original_count']} → {merge_result['merged_count']}")
        
        # Step 4: 保存结果
        save_result = agent.extractor.save_results()
        results["save"] = save_result
        agent._log(f"💾 已保存: {save_result['output_file']}")
        
        results["success"] = True
        return json.dumps(results, ensure_ascii=False)
    
    return [
        load_chapters,
        get_chapter_count,
        set_style,
        extract_scenes_from_chapter,
        extract_all_scenes,
        merge_similar_scenes,
        get_chapter_scenes,
        get_all_scenes,
        get_merged_scenes,
        get_scene_stats,
        save_results,
        run_full_extraction,
    ]
