"""
🤖 NarrativeAgent 主类

叙事结构分析 DeepAgent 的核心实现:
- 使用 LLM 进行三层分析
- 第一层：章节级分析（并行）
- 第二层：分组分析（并行）
- 第三层：全局合成
- 生成完整的叙事结构数据
"""

from pathlib import Path
from typing import Optional, Dict, Any

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.state import OutputManager, ArtifactType
from core.domain import NarrativeState
from .extractor import NarrativeExtractor
from .tools import create_agent_tools
from .prompts import AGENT_SYSTEM_PROMPT


class NarrativeAgent:
    """
    叙事结构分析 DeepAgent
    
    核心功能:
    - 三层分层分析策略（处理长文本）
    - 情节分析：幕结构、冲突、情节节点
    - 故事线分析：主线、支线、人物弧光
    - 时间线和视角分析
    
    工作流程:
    1. 加载章节和人物数据
    2. 第一层：并发分析所有章节（生成摘要）
    3. 第二层：并发分析所有分组（识别结构）
    4. 第三层：全局合成（生成完整叙事结构）
    5. 保存结果
    
    使用示例:
        agent = NarrativeAgent(work_dir="/path/to/project")
        result = agent.process()
    """
    
    def __init__(
        self,
        output_manager: Optional[OutputManager] = None,
        work_dir: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
        chapters_per_group: int = 10,
        progress_callback: Optional[callable] = None
    ):
        """
        初始化叙事分析 Agent
        
        Args:
            output_manager: 统一输出管理器（可选，优先使用）
            work_dir: 工作目录路径（可选，默认使用当前工作目录）
            model: 模型名称（可选，优先使用 llm_config）
            llm_config: LLM 配置（可选，默认使用全局配置）
            verbose: 是否输出详细日志
            chapters_per_group: 每组章节数（默认 10）
            progress_callback: 进度回调函数，用于更新任务进度
        """
        self.verbose = verbose
        self.progress_callback = progress_callback
        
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
        
        # 初始化状态
        self.state = NarrativeState()
        self.state.chapters_per_group = chapters_per_group
        
        # 创建提取器并设置 LLM 和进度回调
        self.extractor = NarrativeExtractor(
            output_manager=self.output_manager,
            state=self.state,
            progress_callback=progress_callback
        )
        self.extractor.set_llm(self.llm)
        
        # 消息日志
        self.messages: list = []
        
        # 创建 DeepAgent
        self._create_agent()
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
        self.state.messages.append(message)
    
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
    
    @traceable(name="NarrativeAgent.process", run_type="chain")
    def process(self) -> Dict[str, Any]:
        """
        处理章节，分析叙事结构（使用 Agent 模式）
        
        DeepAgent 会自动决策调用哪些工具。
            
        Returns:
            处理结果
        """
        from langchain_core.messages import HumanMessage
        
        self._log("\n" + "=" * 60)
        self._log("📖 叙事结构分析 DeepAgent 启动")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"
            }
        
        # 重置状态
        self.state = NarrativeState()
        self.state.chapters_per_group = 10
        self.extractor.state = self.state
        self.extractor._chapter_list = []  # 重置章节列表缓存
        self.extractor._chapters_cache = {}  # 重置章节内容缓存
        self.messages = []
        
        # 构建任务描述
        task = """分析小说的叙事结构。

执行步骤:
1. load_chapters 加载章节
2. load_characters 加载人物数据
3. analyze_all_chapters 并发分析所有章节（第一层）
4. analyze_all_groups 并发分析所有分组（第二层）
5. synthesize_narrative 全局合成（第三层）
6. save_results 保存结果

开始处理。"""
        
        # 调用 Agent
        messages = [HumanMessage(content=task)]
        result = self.agent.invoke({"messages": messages})
        
        self._log("\n" + "=" * 60)
        self._log("✅ 处理完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "state": self.state.to_dict(),
            "agent_response": result
        }
    
    def process_direct(self) -> Dict[str, Any]:
        """
        直接执行完整分析流程（不使用 Agent）
        
        这是一个更快速的模式，跳过 Agent 决策，
        直接按顺序执行所有分析步骤。
        
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("📖 叙事结构分析 - 直接模式")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"
            }
        
        # 重置状态
        self.state = NarrativeState()
        self.state.chapters_per_group = 10
        self.extractor.state = self.state
        self.extractor._chapter_list = []  # 重置章节列表缓存
        self.extractor._chapters_cache = {}  # 重置章节内容缓存
        self.messages = []
        
        try:
            # 1. 加载章节
            self._log("\n📂 加载章节...")
            load_result = self.extractor.load_chapters_from_project()
            self._log(f"   共 {load_result['chapter_count']} 个章节，分 {load_result['num_groups']} 组")
            
            # 2. 加载人物数据
            self._log("\n👤 加载人物数据...")
            char_result = self.extractor.load_characters()
            self._log(f"   共 {char_result['character_count']} 个角色")
            
            # 3. 执行完整分析
            self._log("\n🔄 执行分层分析...")
            analysis_result = self.extractor.run_full_analysis()
            
            if analysis_result.get("success"):
                self._log("\n✅ 分析完成！")
                summary = analysis_result.get("summary", {})
                if summary.get("has_result"):
                    result_info = summary.get("result", {})
                    self._log(f"   幕数: {result_info.get('acts_count', 0)}")
                    self._log(f"   冲突: {result_info.get('conflicts_count', 0)}")
                    self._log(f"   情节节点: {result_info.get('plot_points_count', 0)}")
                    self._log(f"   故事线: {result_info.get('storylines_count', 0)}")
                    self._log(f"   人物弧光: {result_info.get('character_arcs_count', 0)}")
            else:
                self._log(f"\n❌ 分析失败: {analysis_result.get('error', '未知错误')}")
            
            self._log("\n" + "=" * 60)
            
            return {
                "success": analysis_result.get("success", False),
                "state": self.state.to_dict(),
                "analysis_result": analysis_result
            }
            
        except Exception as e:
            self._log(f"\n❌ 执行出错: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def stream_process(self):
        """
        流式处理模式
        
        Yields:
            处理过程中的更新
        """
        from langchain_core.messages import HumanMessage
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            yield {"error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"}
            return
        
        # 重置状态
        self.state = NarrativeState()
        self.state.chapters_per_group = 10
        self.extractor.state = self.state
        self.extractor._chapter_list = []  # 重置章节列表缓存
        self.extractor._chapters_cache = {}  # 重置章节内容缓存
        self.messages = []
        
        task = """分析小说的叙事结构:
1. load_chapters 加载章节
2. load_characters 加载人物
3. analyze_all_chapters 分析章节
4. analyze_all_groups 分析分组
5. synthesize_narrative 合成
6. save_results 保存"""
        
        messages = [HumanMessage(content=task)]
        
        for chunk in self.agent.stream({"messages": messages}, stream_mode="updates"):
            yield chunk
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_narrative_structure(self) -> Optional[Dict]:
        """获取叙事结构"""
        if self.state.narrative_structure:
            return self.state.narrative_structure.to_dict()
        return None
    
    def get_chapter_analyses(self) -> list:
        """获取所有章节分析"""
        return [ca.to_dict() for ca in self.state.chapter_analyses]
    
    def get_group_analyses(self) -> list:
        """获取所有分组分析"""
        return [ga.to_dict() for ga in self.state.group_analyses]
    
    def get_summary(self) -> dict:
        """获取摘要"""
        return self.state.get_summary()
    
    def get_acts(self) -> list:
        """获取幕结构"""
        if self.state.narrative_structure:
            return [act.to_dict() for act in self.state.narrative_structure.acts]
        return []
    
    def get_storylines(self) -> dict:
        """获取故事线"""
        if self.state.narrative_structure:
            ns = self.state.narrative_structure
            return {
                "main": ns.main_storyline.to_dict() if ns.main_storyline else None,
                "sub": [sl.to_dict() for sl in ns.sub_storylines]
            }
        return {"main": None, "sub": []}
    
    def get_plot_points(self) -> list:
        """获取情节节点"""
        if self.state.narrative_structure:
            return [pp.to_dict() for pp in self.state.narrative_structure.plot_points]
        return []
    
    def get_character_arcs(self) -> list:
        """获取人物弧光"""
        if self.state.narrative_structure:
            return [ca.to_dict() for ca in self.state.narrative_structure.character_arcs]
        return []
    
    def get_timeline(self) -> list:
        """获取时间线"""
        if self.state.narrative_structure:
            return [te.to_dict() for te in self.state.narrative_structure.timeline]
        return []

