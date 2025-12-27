"""
🤖 SummaryAgent 主类

章节概要分析 DeepAgent 的核心实现:
- 并发生成所有章节概要
- 分层聚合生成全书总概要
- 提取关键元素
"""

from pathlib import Path
from typing import Optional, Dict, Any

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.state import OutputManager, ArtifactType
from core.domain import SummaryState
from .summarizer import Summarizer
from .tools import create_agent_tools
from .prompts import AGENT_SYSTEM_PROMPT


class SummaryAgent:
    """
    章节概要分析 DeepAgent
    
    工作流程:
    1. 加载章节
    2. 并发生成所有章节概要
    3. 生成全书总概要（分层聚合）
    4. 提取关键元素（可选）
    5. 保存结果
    
    使用示例:
        agent = SummaryAgent(work_dir="/path/to/project")
        result = agent.process()
    """
    
    def __init__(
        self,
        output_manager: Optional[OutputManager] = None,
        work_dir: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True
    ):
        """
        初始化概要分析 Agent
        
        Args:
            output_manager: 统一输出管理器（可选）
            work_dir: 工作目录路径（可选）
            model: 模型名称（可选）
            llm_config: LLM 配置（可选）
            verbose: 是否输出详细日志
        """
        self.verbose = verbose
        
        # 处理输出管理器
        if output_manager:
            self.output_manager = output_manager
        else:
            self.output_manager = OutputManager(work_dir)
        
        # 创建 LLM
        if llm_config:
            if model:
                llm_config.model = model
            self.llm = llm_config.create_llm()
        elif model:
            config = get_llm_config()
            config.model = model
            self.llm = config.create_llm()
        else:
            self.llm = create_llm()
        
        # 创建概要生成器并设置 LLM
        self.summarizer = Summarizer(output_manager=self.output_manager)
        self.summarizer.set_llm(self.llm)
        
        # 消息日志
        self.messages: list = []
        
        # 创建 DeepAgent
        self._create_agent()
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    def _create_agent(self):
        """创建 DeepAgent"""
        from deepagents import create_deep_agent
        from deepagents.backends import FilesystemBackend
        
        # 创建工具
        tools = create_agent_tools(self)
        
        # 配置后端
        backend = FilesystemBackend(root_dir=str(self.output_manager.root_dir))
        
        # 创建 agent
        self.agent = create_deep_agent(
            model=self.llm,
            tools=tools,
            system_prompt=AGENT_SYSTEM_PROMPT,
            backend=backend
        )
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    @traceable(name="SummaryAgent.process", run_type="chain")
    def process(self) -> Dict[str, Any]:
        """
        处理章节，生成概要（使用 Agent 模式）
        
        Returns:
            处理结果
        """
        from langchain_core.messages import HumanMessage
        
        self._log("\n" + "=" * 60)
        self._log("📝 章节概要分析 DeepAgent 启动")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"
            }
        
        # 重置状态
        self.summarizer.state = SummaryState()
        self.messages = []
        
        # 构建任务描述
        task = """生成小说章节概要。

执行步骤:
1. load_chapters 加载章节
2. summarize_all_chapters 并发生成所有章节概要
3. generate_overall_summary 生成全书总概要
4. save_results 保存结果

开始处理。"""
        
        # 调用 Agent
        messages = [HumanMessage(content=task)]
        result = self.agent.invoke({"messages": messages})
        
        self._log("\n" + "=" * 60)
        self._log("✅ 处理完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "state": self.summarizer.state.to_dict(),
            "agent_response": result
        }
    
    def stream_process(self):
        """
        流式处理模式
        
        Yields:
            处理过程中的更新
        """
        from langchain_core.messages import HumanMessage
        
        if not self.output_manager.is_initialized:
            yield {"error": "项目未初始化"}
            return
        
        self.summarizer.state = SummaryState()
        self.messages = []
        
        task = """生成小说章节概要:
1. load_chapters 加载
2. summarize_all_chapters 并发概要
3. generate_overall_summary 总概要
4. save_results 保存"""
        
        messages = [HumanMessage(content=task)]
        
        for chunk in self.agent.stream({"messages": messages}, stream_mode="updates"):
            yield chunk

    # ========================================================================
    # 直接调用方法（不使用 Agent 模式）
    # ========================================================================
    
    def run_direct(self, max_concurrency: int = 50) -> Dict[str, Any]:
        """
        直接执行完整流程（不使用 Agent 模式）
        
        Args:
            max_concurrency: 最大并发数
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("📝 章节概要分析 直接模式启动")
        self._log("=" * 60)
        
        # 检查项目
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化"
            }
        
        # 重置状态
        self.summarizer.state = SummaryState()
        
        results = {}
        
        # Step 1: 加载章节
        try:
            load_result = self.summarizer.load_chapters_from_project()
            results["load"] = load_result
            self._log(f"📂 加载 {load_result['chapter_count']} 个章节")
        except Exception as e:
            return {"success": False, "error": f"加载章节失败: {str(e)}"}
        
        # Step 2: 并发生成概要
        self._log(f"🚀 开始并发生成概要 (并发数: {max_concurrency})...")
        summary_result = self.summarizer.summarize_all_chapters_concurrent(
            max_concurrency=max_concurrency
        )
        results["summarize"] = summary_result
        self._log(f"✅ 概要生成: {summary_result.get('processed', 0)}/{summary_result.get('total_chapters', 0)}")
        
        # Step 3: 生成总概要
        self._log("📝 生成全书总概要...")
        overall_result = self.summarizer.generate_overall_summary()
        results["overall"] = overall_result
        if overall_result.get("success"):
            self._log("✅ 总概要生成完成")
        else:
            self._log(f"⚠️ 总概要生成失败: {overall_result.get('error')}")
        
        # Step 4: 保存结果
        save_result = self.summarizer.save_results()
        results["save"] = save_result
        self._log(f"💾 结果已保存到: {save_result['output_file']}")
        
        self._log("\n" + "=" * 60)
        self._log("✅ 处理完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "results": results,
            "state": self.summarizer.state.to_dict()
        }
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_chapter_summaries(self) -> list:
        """获取所有章节概要"""
        return self.summarizer.state.get_all_summaries_ordered()
    
    def get_chapter_summary(self, chapter_index: int):
        """获取指定章节概要"""
        return self.summarizer.state.get_chapter_summary(chapter_index)
    
    def get_overall_summary(self):
        """获取总概要"""
        return self.summarizer.state.overall_summary
    
    def get_stats(self) -> dict:
        """获取统计信息"""
        return self.summarizer.state.get_summary_stats()
