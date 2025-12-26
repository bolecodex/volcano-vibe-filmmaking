"""
🔧 Agent 工具定义

定义 SummaryAgent 使用的所有工具函数
"""

import json
from typing import TYPE_CHECKING

from langchain.tools import tool

if TYPE_CHECKING:
    from .agent import SummaryAgent


def create_agent_tools(agent: "SummaryAgent"):
    """
    创建 Agent 工具集
    
    Args:
        agent: SummaryAgent 实例
        
    Returns:
        工具列表
    """
    
    # ========================================================================
    # Phase 1: 章节加载
    # ========================================================================
    
    @tool
    def load_chapters() -> str:
        """
        加载章节目录
        
        自动从当前项目加载所有章节文件。
        
        Returns:
            加载结果信息（JSON格式）
        """
        try:
            result = agent.summarizer.load_chapters_from_project()
            agent._log(f"📂 已加载章节目录: {result['chapters_dir']}")
            agent._log(f"   共 {result['chapter_count']} 个章节")
            return json.dumps(result, ensure_ascii=False, indent=2)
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
            "chapter_count": agent.summarizer.state.chapter_count,
            "processed_chapters": agent.summarizer.state.processed_chapters
        }, ensure_ascii=False)
    
    # ========================================================================
    # Phase 2: 概要生成
    # ========================================================================
    
    @tool
    def summarize_chapter(chapter_index: int) -> str:
        """
        生成单个章节的概要
        
        Args:
            chapter_index: 章节索引（从0开始）
            
        Returns:
            概要结果（JSON格式）
        """
        result = agent.summarizer.summarize_chapter(chapter_index)
        
        if result.get("success"):
            agent._log(f"✅ 章节 {chapter_index} 概要生成完成")
        else:
            agent._log(f"❌ 章节 {chapter_index} 概要生成失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def summarize_all_chapters(max_concurrency: int = 50, max_retries: int = 3) -> str:
        """
        并发生成所有章节概要 ⭐
        
        使用 ThreadPoolExecutor 并发调用 LLM 生成概要。
        默认 50 并发，失败自动重试 3 次。
        
        Args:
            max_concurrency: 最大并发数（默认 50）
            max_retries: 失败重试次数（默认 3）
            
        Returns:
            处理结果摘要（JSON格式）
        """
        agent._log(f"🚀 开始并发生成章节概要 (并发数: {max_concurrency})...")
        
        result = agent.summarizer.summarize_all_chapters_concurrent(
            max_concurrency=max_concurrency,
            max_retries=max_retries
        )
        
        agent._log(f"✅ 并发概要生成完成:")
        agent._log(f"   成功: {result.get('processed', 0)}/{result.get('total_chapters', 0)} 章")
        agent._log(f"   重试成功: {result.get('retried', 0)} 章")
        agent._log(f"   失败: {result.get('failed', 0)} 章")
        
        if result.get("failed_chapters"):
            agent._log(f"   失败章节: {result['failed_chapters']}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # Phase 3: 总概要生成
    # ========================================================================
    
    @tool
    def generate_section_summary(start_chapter: int, end_chapter: int) -> str:
        """
        生成段落概要（多章节聚合）
        
        将指定范围的章节概要聚合成一个段落概要。
        用于分层聚合策略。
        
        Args:
            start_chapter: 起始章节索引
            end_chapter: 结束章节索引
            
        Returns:
            段落概要结果（JSON格式）
        """
        result = agent.summarizer.generate_section_summary(start_chapter, end_chapter)
        
        if result.get("success"):
            agent._log(f"✅ 段落 {start_chapter}-{end_chapter} 概要生成完成")
        else:
            agent._log(f"❌ 段落概要生成失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def generate_overall_summary() -> str:
        """
        生成全书总概要
        
        基于所有章节概要生成全书总概要。
        - 章节数 <= 20: 直接聚合
        - 章节数 > 20: 分层聚合（先生成段落概要）
        
        Returns:
            总概要结果（JSON格式）
        """
        agent._log("📝 开始生成全书总概要...")
        
        result = agent.summarizer.generate_overall_summary()
        
        if result.get("success"):
            agent._log("✅ 全书总概要生成完成")
            overall = result.get("overall_summary", {})
            agent._log(f"   标题: {overall.get('title')}")
            agent._log(f"   类型: {overall.get('genre')}")
        else:
            agent._log(f"❌ 总概要生成失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)

    # ========================================================================
    # Phase 4: 关键元素提取
    # ========================================================================
    
    @tool
    def extract_key_elements() -> str:
        """
        提取关键元素
        
        基于总概要提取：
        - 剧情结构（开端、发展、高潮、结局）
        - 角色发展弧线
        - 主要冲突
        - 象征元素
        - 叙事风格
        
        Returns:
            关键元素分析（JSON格式）
        """
        agent._log("🔍 开始提取关键元素...")
        
        result = agent.summarizer.extract_key_elements()
        
        if result.get("success"):
            agent._log("✅ 关键元素提取完成")
        else:
            agent._log(f"❌ 关键元素提取失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 查询工具
    # ========================================================================
    
    @tool
    def get_chapter_summary(chapter_index: int) -> str:
        """
        获取单章概要
        
        Args:
            chapter_index: 章节索引
            
        Returns:
            章节概要（JSON格式）
        """
        summary = agent.summarizer.state.get_chapter_summary(chapter_index)
        if summary:
            return json.dumps(summary.to_dict(), ensure_ascii=False, indent=2)
        return json.dumps({"error": f"未找到章节 {chapter_index} 的概要"}, ensure_ascii=False)
    
    @tool
    def list_summaries(limit: int = 20) -> str:
        """
        列出所有章节概要
        
        Args:
            limit: 最大返回数量（默认 20）
            
        Returns:
            章节概要列表（JSON格式）
        """
        summaries = agent.summarizer.state.get_all_summaries_ordered()[:limit]
        result = [
            {
                "chapter_index": s.chapter_index,
                "title": s.title,
                "summary": s.summary[:100] + "..." if len(s.summary) > 100 else s.summary,
                "key_events_count": len(s.key_events),
                "characters_count": len(s.characters_involved),
            }
            for s in summaries
        ]
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_overall_summary() -> str:
        """
        获取总概要
        
        Returns:
            总概要（JSON格式）
        """
        if agent.summarizer.state.overall_summary:
            return json.dumps(
                agent.summarizer.state.overall_summary.to_dict(), 
                ensure_ascii=False, 
                indent=2
            )
        return json.dumps({"error": "总概要尚未生成"}, ensure_ascii=False)
    
    @tool
    def get_summary_stats() -> str:
        """
        获取统计信息
        
        Returns:
            统计信息（JSON格式）
        """
        stats = agent.summarizer.state.get_summary_stats()
        return json.dumps(stats, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 保存工具
    # ========================================================================
    
    @tool
    def save_results() -> str:
        """
        保存结果到文件
        
        Returns:
            保存结果信息（JSON格式）
        """
        result = agent.summarizer.save_results()
        agent._log(f"💾 保存结果到: {result['output_file']}")
        agent._log(f"   章节概要数: {result['chapter_count']}")
        agent._log(f"   总概要: {'已生成' if result['has_overall_summary'] else '未生成'}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 完整流程
    # ========================================================================
    
    @tool
    def run_full_summarization() -> str:
        """
        执行完整的概要生成流程
        
        自动执行以下步骤:
        1. 加载章节
        2. 并发生成所有章节概要
        3. 生成全书总概要
        4. 保存结果
        
        Returns:
            完整处理结果（JSON格式）
        """
        agent._log("\n" + "=" * 60)
        agent._log("🚀 开始完整概要生成流程")
        agent._log("=" * 60)
        
        results = {}
        
        # Step 1: 加载章节
        try:
            load_result = agent.summarizer.load_chapters_from_project()
            results["load"] = load_result
            agent._log(f"📂 加载 {load_result['chapter_count']} 个章节")
        except Exception as e:
            return json.dumps({"error": f"加载章节失败: {str(e)}"}, ensure_ascii=False)
        
        # Step 2: 并发生成概要
        summary_result = agent.summarizer.summarize_all_chapters_concurrent()
        results["summarize"] = summary_result
        agent._log(f"✅ 概要生成: {summary_result.get('processed', 0)}/{summary_result.get('total_chapters', 0)}")
        
        # Step 3: 生成总概要
        overall_result = agent.summarizer.generate_overall_summary()
        results["overall"] = overall_result
        if overall_result.get("success"):
            agent._log("✅ 总概要生成完成")
        
        # Step 4: 保存结果
        save_result = agent.summarizer.save_results()
        results["save"] = save_result
        agent._log(f"💾 结果已保存到: {save_result['output_file']}")
        
        agent._log("\n" + "=" * 60)
        agent._log("✅ 完整概要生成流程结束")
        agent._log("=" * 60)
        
        return json.dumps(results, ensure_ascii=False, indent=2)
    
    # 返回所有工具
    return [
        # Phase 1: 加载
        load_chapters,
        get_chapter_count,
        
        # Phase 2: 概要生成
        summarize_chapter,
        summarize_all_chapters,  # ⭐ 并发
        
        # Phase 3: 总概要
        generate_section_summary,
        generate_overall_summary,
        
        # Phase 4: 关键元素
        extract_key_elements,
        
        # 查询
        get_chapter_summary,
        list_summaries,
        get_overall_summary,
        get_summary_stats,
        
        # 保存
        save_results,
        
        # 完整流程
        run_full_summarization,
    ]
