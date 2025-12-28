"""
🤖 WorldbuildingAgent 主类

世界观构建 DeepAgent 的核心实现:
- 使用 LLM 进行三层分析
- 第一层：章节级线索提取（并行）
- 第二层：分组整合（并行）
- 第三层：全局合成
- 生成完整的世界观设定数据
"""

from pathlib import Path
from typing import Optional, Dict, Any

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.state import OutputManager, ArtifactType
from core.domain import WorldbuildingState
from .extractor import WorldbuildingExtractor
from .tools import create_agent_tools
from .prompts import AGENT_SYSTEM_PROMPT


class WorldbuildingAgent:
    """
    世界观构建 DeepAgent
    
    核心功能:
    - 三层分层分析策略（处理长文本）
    - 时空背景分析：时代、地理、历史
    - 社会体系分析：政治、阶层、文化
    - 力量体系分析：等级、能力、规则
    - 势力组织分析：宗门、势力关系
    - 视觉指南生成：风格、色彩、氛围
    
    工作流程:
    1. 加载章节和人物数据
    2. 检测小说类型
    3. 第一层：并发提取所有章节的世界观线索
    4. 第二层：并发整合所有分组
    5. 第三层：全局合成（生成完整世界观设定）
    6. 保存结果
    
    使用示例:
        agent = WorldbuildingAgent(work_dir="/path/to/project")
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
        初始化世界观构建 Agent
        
        Args:
            output_manager: 统一输出管理器（可选，优先使用）
            work_dir: 工作目录路径（可选，默认使用当前工作目录）
            model: 模型名称（可选，优先使用 llm_config）
            llm_config: LLM 配置（可选，默认使用全局配置）
            verbose: 是否输出详细日志
            chapters_per_group: 每组章节数（默认 10）
            progress_callback: 进度回调函数，用于更新任务进度
        """
        print("[DEBUG] WorldbuildingAgent.__init__() 开始", flush=True)
        self.verbose = verbose
        self.progress_callback = progress_callback
        
        # 处理输出管理器
        print("[DEBUG] 设置 OutputManager...", flush=True)
        if output_manager:
            self.output_manager = output_manager
        else:
            self.output_manager = OutputManager(work_dir)
        print(f"[DEBUG] OutputManager root_dir: {self.output_manager.root_dir}", flush=True)
        
        # 创建 LLM
        print("[DEBUG] 创建 LLM...", flush=True)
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
        print(f"[DEBUG] LLM 创建完成: {type(self.llm).__name__}", flush=True)
        
        # 初始化状态
        print("[DEBUG] 初始化状态...", flush=True)
        self.state = WorldbuildingState()
        self.state.chapters_per_group = chapters_per_group
        
        # 创建提取器并设置 LLM 和进度回调
        print("[DEBUG] 创建 WorldbuildingExtractor...", flush=True)
        self.extractor = WorldbuildingExtractor(
            output_manager=self.output_manager,
            state=self.state,
            progress_callback=progress_callback
        )
        self.extractor.set_llm(self.llm)
        print("[DEBUG] Extractor 创建完成", flush=True)
        
        # 消息日志
        self.messages: list = []
        
        # 创建 DeepAgent
        print("[DEBUG] 创建 DeepAgent...", flush=True)
        self._create_agent()
        print("[DEBUG] WorldbuildingAgent.__init__() 完成", flush=True)
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
        self.state.messages.append(message)
    
    def _create_agent(self):
        """创建 DeepAgent"""
        import traceback
        
        print("[DEBUG] _create_agent() 开始", flush=True)
        try:
            print("[DEBUG]   导入 deepagents...", flush=True)
            from deepagents import create_deep_agent
            from deepagents.backends import FilesystemBackend
            print("[DEBUG]   deepagents 导入成功", flush=True)
            
            # 创建工具
            print("[DEBUG]   创建工具...", flush=True)
            tools = create_agent_tools(self)
            print(f"[DEBUG]   工具数量: {len(tools)}", flush=True)
            
            # 配置后端
            print("[DEBUG]   配置后端...", flush=True)
            backend = FilesystemBackend(root_dir=str(self.output_manager.root_dir))
            
            # 创建 agent
            print("[DEBUG]   创建 deep_agent...", flush=True)
            self.agent = create_deep_agent(
                model=self.llm,
                tools=tools,
                system_prompt=AGENT_SYSTEM_PROMPT,
                backend=backend
            )
            print("[DEBUG] _create_agent() 完成", flush=True)
        except Exception as e:
            print(f"[DEBUG] _create_agent() 异常: {e}", flush=True)
            print(f"[DEBUG] 完整错误:\n{traceback.format_exc()}", flush=True)
            raise
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    @traceable(name="WorldbuildingAgent.process", run_type="chain")
    def process(self) -> Dict[str, Any]:
        """
        处理章节，构建世界观设定（使用 Agent 模式）
        
        DeepAgent 会自动决策调用哪些工具。
            
        Returns:
            处理结果
        """
        from langchain_core.messages import HumanMessage
        
        self._log("\n" + "=" * 60)
        self._log("🌍 世界观构建 DeepAgent 启动")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"
            }
        
        # 重置状态
        self.state = WorldbuildingState()
        self.state.chapters_per_group = 10
        self.extractor.state = self.state
        self.extractor._chapter_list = []  # 重置章节列表缓存
        self.extractor._chapters_cache = {}  # 重置章节内容缓存
        self.messages = []
        
        # 构建任务描述
        task = """构建小说的世界观设定。

执行步骤:
1. load_chapters 加载章节
2. load_characters 加载人物数据
3. detect_novel_type 检测小说类型
4. analyze_all_chapters 并发提取所有章节线索（第一层）
5. analyze_all_groups 并发整合所有分组（第二层）
6. synthesize_worldbuilding 全局合成（第三层）
7. save_results 保存结果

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
        import traceback
        
        print("[DEBUG] process_direct() 开始执行", flush=True)
        
        self._log("\n" + "=" * 60)
        self._log("🌍 世界观构建 - 直接模式")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        print(f"[DEBUG] 检查项目初始化状态: {self.output_manager.is_initialized}", flush=True)
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"
            }
        
        # 重置状态
        print("[DEBUG] 重置状态...", flush=True)
        self.state = WorldbuildingState()
        self.state.chapters_per_group = 10
        self.extractor.state = self.state
        self.extractor._chapter_list = []  # 重置章节列表缓存
        self.extractor._chapters_cache = {}  # 重置章节内容缓存
        self.messages = []
        
        try:
            # 1. 加载章节
            print("[DEBUG] 步骤1: 加载章节...", flush=True)
            self._log("\n📂 加载章节...")
            load_result = self.extractor.load_chapters_from_project()
            self._log(f"   共 {load_result['chapter_count']} 个章节，分 {load_result['num_groups']} 组")
            print(f"[DEBUG] 章节加载完成: {load_result}", flush=True)
            
            # 2. 加载人物数据
            print("[DEBUG] 步骤2: 加载人物数据...", flush=True)
            self._log("\n👤 加载人物数据...")
            char_result = self.extractor.load_characters()
            self._log(f"   共 {char_result['character_count']} 个角色")
            print(f"[DEBUG] 人物加载完成: {char_result.get('character_count')} 个角色", flush=True)
            
            # 3. 加载叙事数据（可选）
            print("[DEBUG] 步骤3: 加载叙事数据...", flush=True)
            self._log("\n📖 加载叙事数据...")
            narr_result = self.extractor.load_narrative()
            self._log(f"   叙事数据: {'已加载' if narr_result.get('has_narrative') else '未找到'}")
            print(f"[DEBUG] 叙事数据: has_narrative={narr_result.get('has_narrative')}", flush=True)
            
            # 4. 执行完整分析
            print("[DEBUG] 步骤4: 执行分层分析...", flush=True)
            self._log("\n🔄 执行分层分析...")
            analysis_result = self.extractor.run_full_analysis()
            print(f"[DEBUG] 分析结果: success={analysis_result.get('success')}", flush=True)
            
            if analysis_result.get("success"):
                self._log("\n✅ 分析完成！")
                summary = analysis_result.get("summary", {})
                if summary.get("has_result"):
                    result_info = summary.get("result", {})
                    self._log(f"   小说类型: {summary.get('detected_novel_type', '未知')}")
                    self._log(f"   势力数: {result_info.get('factions_count', 0)}")
                    self._log(f"   地点数: {result_info.get('locations_count', 0)}")
                    self._log(f"   物品数: {result_info.get('artifacts_count', 0)}")
                    self._log(f"   力量等级数: {result_info.get('power_levels_count', 0)}")
                    self._log(f"   历史事件数: {result_info.get('historical_events_count', 0)}")
                    self._log(f"   美学关键词数: {result_info.get('visual_keywords_count', 0)}")
            else:
                self._log(f"\n❌ 分析失败: {analysis_result.get('error', '未知错误')}")
            
            self._log("\n" + "=" * 60)
            
            print("[DEBUG] process_direct() 执行完成", flush=True)
            return {
                "success": analysis_result.get("success", False),
                "state": self.state.to_dict(),
                "analysis_result": analysis_result
            }
            
        except Exception as e:
            print(f"[DEBUG] process_direct() 异常: {e}", flush=True)
            print(f"[DEBUG] 完整错误信息:\n{traceback.format_exc()}", flush=True)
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
        self.state = WorldbuildingState()
        self.state.chapters_per_group = 10
        self.extractor.state = self.state
        self.extractor._chapter_list = []
        self.extractor._chapters_cache = {}
        self.messages = []
        
        task = """构建小说的世界观设定:
1. load_chapters 加载章节
2. load_characters 加载人物
3. detect_novel_type 检测类型
4. analyze_all_chapters 提取线索
5. analyze_all_groups 整合分组
6. synthesize_worldbuilding 合成
7. save_results 保存"""
        
        messages = [HumanMessage(content=task)]
        
        for chunk in self.agent.stream({"messages": messages}, stream_mode="updates"):
            yield chunk
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_worldbuilding_data(self) -> Optional[Dict]:
        """获取世界观设定"""
        if self.state.worldbuilding_data:
            return self.state.worldbuilding_data.to_dict()
        return None
    
    def get_chapter_clues(self) -> list:
        """获取所有章节线索"""
        return [c.to_dict() for c in self.state.chapter_clues]
    
    def get_group_data(self) -> list:
        """获取所有分组数据"""
        return [g.to_dict() for g in self.state.group_data]
    
    def get_summary(self) -> dict:
        """获取摘要"""
        return self.state.get_summary()
    
    def get_era(self) -> Optional[dict]:
        """获取时代设定"""
        if self.state.worldbuilding_data:
            return self.state.worldbuilding_data.era.to_dict()
        return None
    
    def get_geography(self) -> Optional[dict]:
        """获取地理设定"""
        if self.state.worldbuilding_data:
            return self.state.worldbuilding_data.geography.to_dict()
        return None
    
    def get_society(self) -> Optional[dict]:
        """获取社会体系"""
        if self.state.worldbuilding_data:
            return self.state.worldbuilding_data.society.to_dict()
        return None
    
    def get_power_system(self) -> Optional[dict]:
        """获取力量体系"""
        if self.state.worldbuilding_data:
            return self.state.worldbuilding_data.power_system.to_dict()
        return None
    
    def get_factions(self) -> list:
        """获取势力组织"""
        if self.state.worldbuilding_data:
            return [f.to_dict() for f in self.state.worldbuilding_data.factions]
        return []
    
    def get_locations(self) -> list:
        """获取重要地点"""
        if self.state.worldbuilding_data:
            return [l.to_dict() for l in self.state.worldbuilding_data.locations]
        return []
    
    def get_artifacts(self) -> list:
        """获取重要物品"""
        if self.state.worldbuilding_data:
            return [a.to_dict() for a in self.state.worldbuilding_data.artifacts]
        return []
    
    def get_creatures(self) -> list:
        """获取生物种族"""
        if self.state.worldbuilding_data:
            return [c.to_dict() for c in self.state.worldbuilding_data.creatures]
        return []
    
    def get_visual_guidelines(self) -> Optional[dict]:
        """获取视觉指南"""
        if self.state.worldbuilding_data:
            return self.state.worldbuilding_data.visual_guidelines.to_dict()
        return None
    
    def get_language_terms(self) -> Optional[dict]:
        """获取语言术语"""
        if self.state.worldbuilding_data:
            return self.state.worldbuilding_data.language_and_terms.to_dict()
        return None

