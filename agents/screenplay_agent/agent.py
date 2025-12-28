"""
🎬 ScreenplayAgent 主类

剧本编剧 DeepAgent 的核心实现:
- 将小说章节转换为动漫剧本
- 动态策略选择 (COMPRESSED/STANDARD/EXPANDED)
- 分层处理 (章节提取 → 全局优化 → 集数划分)
- 生成标准格式剧本输出
"""

from pathlib import Path
from typing import Optional, Dict, Any, Generator, Callable

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.state import OutputManager, ArtifactType
from core.domain import ScreenplayConfig, ScreenplayState
from .extractor import ScreenplayExtractor
from .tools import set_extractor, SCREENPLAY_TOOLS
from .prompts import AGENT_SYSTEM_PROMPT


class ScreenplayAgent:
    """
    剧本编剧 DeepAgent
    
    将小说分析结果转换为动漫剧本格式。
    
    核心功能:
    - 动态策略选择: 根据章节数量和目标集数选择处理策略
    - 章节到场景转换: 将小说内容转为剧本场景
    - 全局优化: 场景编号、转场设计、节奏控制
    - 集数划分: 按时长和叙事结构划分集数
    - 标准输出: 生成JSON格式剧本
    
    工作流程:
    1. load_input_data - 加载Phase1分析数据
    2. select_strategy - 选择处理策略
    3. plan_processing_batches - 规划分批（如需要）
    4. extract_scenes_from_all_chapters - 提取场景
    5. optimize_scenes_globally - 全局优化
    6. divide_into_episodes - 划分集数
    7. save_screenplay - 保存剧本
    
    使用示例:
        # 基础用法
        agent = ScreenplayAgent(work_dir="/path/to/project")
        result = agent.process()
        
        # 带配置
        config = ScreenplayConfig(
            target_episodes=12,
            episode_duration=24,
            adaptation_style="condensed"
        )
        agent = ScreenplayAgent(work_dir="/path/to/project")
        result = agent.process(config=config)
    """
    
    def __init__(
        self,
        output_manager: Optional[OutputManager] = None,
        work_dir: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
        progress_callback: Optional[Callable[[Dict], None]] = None
    ):
        """
        初始化剧本编剧 Agent
        
        Args:
            output_manager: 统一输出管理器（可选，优先使用）
            work_dir: 工作目录路径（可选）
            model: 模型名称（可选）
            llm_config: LLM 配置（可选）
            verbose: 是否输出详细日志
            progress_callback: 进度回调函数，接收 Dict 参数 {"progress": int, "message": str}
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
        
        # 创建提取器并设置 LLM 和进度回调
        self.extractor = ScreenplayExtractor(
            output_manager=self.output_manager,
            progress_callback=progress_callback
        )
        self.extractor.set_llm(self.llm)
        
        # 设置全局提取器（供工具函数使用）
        set_extractor(self.extractor)
        
        # 消息日志
        self.messages: list = []
        
        # DeepAgent 实例
        self.agent = None
    
    def set_progress_callback(self, callback: Callable[[Dict], None]):
        """设置进度回调函数"""
        self.progress_callback = callback
        self.extractor.set_progress_callback(callback)
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    def _create_agent(self):
        """创建 DeepAgent"""
        try:
            from deepagents import create_deep_agent
            from deepagents.backends import FilesystemBackend
            
            # 配置后端
            backend = FilesystemBackend(root_dir=str(self.output_manager.root_dir))
            
            # 创建 agent
            self.agent = create_deep_agent(
                model=self.llm,
                tools=SCREENPLAY_TOOLS,
                system_prompt=AGENT_SYSTEM_PROMPT,
                backend=backend
            )
            return True
        except ImportError:
            self._log("⚠️ deepagents 未安装，将使用直接执行模式")
            return False
    
    # ========================================================================
    # 直接执行模式（不使用 DeepAgent）
    # ========================================================================
    
    @traceable(name="ScreenplayAgent.process_direct", run_type="chain")
    def _process_direct(self, screenplay_config: Optional[ScreenplayConfig] = None) -> Dict[str, Any]:
        """
        直接执行模式（不依赖 DeepAgent）
        
        Args:
            screenplay_config: 剧本配置
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("🎬 剧本编剧 Agent 启动 (直接执行模式)")
        self._log("=" * 60)
        
        # 重置状态
        self.extractor.state = ScreenplayState()
        
        # 执行完整流程
        try:
            result = self.extractor.process_all(screenplay_config)
            
            self._log("\n" + "=" * 60)
            self._log("✅ 剧本创作完成")
            self._log(f"   - 总集数: {len(self.extractor.state.episodes)}")
            self._log(f"   - 总场景: {len(self.extractor.state.optimized_scenes)}")
            self._log("=" * 60)
            
            return {
                "success": True,
                "result": result,
                "state": self.extractor.state.get_summary(),
            }
            
        except Exception as e:
            self._log(f"❌ 处理失败: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "state": self.extractor.state.get_summary(),
            }
    
    # ========================================================================
    # DeepAgent 模式
    # ========================================================================
    
    @traceable(name="ScreenplayAgent.process_with_agent", run_type="chain")
    def _process_with_agent(self, screenplay_config: Optional[ScreenplayConfig] = None) -> Dict[str, Any]:
        """
        使用 DeepAgent 执行
        
        Args:
            screenplay_config: 剧本配置
            
        Returns:
            处理结果
        """
        from langchain_core.messages import HumanMessage
        
        self._log("\n" + "=" * 60)
        self._log("🎬 剧本编剧 DeepAgent 启动")
        self._log("=" * 60)
        
        # 重置状态
        self.extractor.state = ScreenplayState()
        
        # 如果有配置，先设置
        if screenplay_config:
            self.extractor.set_config(screenplay_config)
        
        # 构建任务描述
        config_str = ""
        if screenplay_config:
            config_str = f"""
用户配置:
- 目标集数: {screenplay_config.target_episodes}
- 单集时长: {screenplay_config.episode_duration} 分钟
- 改编风格: {screenplay_config.adaptation_style}
- 基调: {screenplay_config.tone}
- 节奏: {screenplay_config.pacing_preference}
"""
        
        task = f"""将小说转换为动漫剧本。
{config_str}
执行步骤:
1. load_input_data - 加载Phase1分析数据（章节、人物、世界观）
2. select_processing_strategy - 根据章节数选择策略
3. evaluate_context_requirements - 评估是否需要分批
4. plan_processing_batches - 规划分批（如需要）
5. extract_scenes_from_all_chapters - 从所有章节提取场景
6. optimize_scenes_globally - 全局场景优化
7. divide_into_episodes - 划分集数
8. save_screenplay - 保存剧本
9. generate_screenplay_report - 生成报告

开始处理。"""
        
        # 调用 Agent
        messages = [HumanMessage(content=task)]
        result = self.agent.invoke({"messages": messages})
        
        self._log("\n" + "=" * 60)
        self._log("✅ 剧本创作完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "state": self.extractor.state.get_summary(),
            "agent_response": result
        }
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    @traceable(name="ScreenplayAgent.process", run_type="chain")
    def process(
        self, 
        screenplay_config: Optional[ScreenplayConfig] = None,
        use_agent: bool = False
    ) -> Dict[str, Any]:
        """
        处理剧本创作
        
        Args:
            screenplay_config: 剧本配置（可选）
            use_agent: 是否使用 DeepAgent 模式（默认直接执行）
            
        Returns:
            处理结果
        """
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节并运行 Phase1 分析"
            }
        
        self.messages = []
        
        if use_agent:
            if not self.agent:
                if not self._create_agent():
                    # 如果 DeepAgent 创建失败，回退到直接执行
                    return self._process_direct(screenplay_config)
            return self._process_with_agent(screenplay_config)
        else:
            return self._process_direct(screenplay_config)
    
    def stream_process(
        self, 
        screenplay_config: Optional[ScreenplayConfig] = None
    ) -> Generator[Dict[str, Any], None, None]:
        """
        流式处理模式（仅 DeepAgent 模式支持）
        
        Args:
            screenplay_config: 剧本配置
            
        Yields:
            处理过程中的更新
        """
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            yield {"error": "项目未初始化"}
            return
        
        # 尝试创建 DeepAgent
        if not self.agent:
            if not self._create_agent():
                # 不支持流式，直接返回结果
                result = self._process_direct(screenplay_config)
                yield result
                return
        
        from langchain_core.messages import HumanMessage
        
        # 重置状态
        self.extractor.state = ScreenplayState()
        
        # 设置配置
        if screenplay_config:
            self.extractor.set_config(screenplay_config)
        
        task = """将小说转换为动漫剧本:
1. load_input_data 加载数据
2. select_processing_strategy 选择策略
3. extract_scenes_from_all_chapters 提取场景
4. optimize_scenes_globally 全局优化
5. divide_into_episodes 划分集数
6. save_screenplay 保存"""
        
        messages = [HumanMessage(content=task)]
        
        for chunk in self.agent.stream({"messages": messages}, stream_mode="updates"):
            yield chunk
    
    # ========================================================================
    # 步骤式执行接口（手动控制）
    # ========================================================================
    
    def step_load_data(self) -> Dict[str, Any]:
        """步骤1: 加载数据"""
        return self.extractor.load_input_data()
    
    def step_select_strategy(self, screenplay_config: Optional[ScreenplayConfig] = None) -> Dict[str, Any]:
        """步骤2: 选择策略"""
        if screenplay_config:
            self.extractor.set_config(screenplay_config)
        return self.extractor.select_strategy()
    
    def step_evaluate_context(self) -> Dict[str, Any]:
        """步骤3: 评估上下文"""
        return self.extractor.evaluate_context_size()
    
    def step_plan_batches(self) -> Dict[str, Any]:
        """步骤4: 规划分批"""
        batches = self.extractor.plan_processing_batches()
        return {"batch_count": len(batches)}
    
    def step_extract_scenes(self, max_concurrency: int = 20) -> Dict[str, Any]:
        """步骤5: 提取场景"""
        return self.extractor.extract_all_chapters(max_concurrency)
    
    def step_optimize(self) -> Dict[str, Any]:
        """步骤6: 全局优化"""
        return self.extractor.optimize_scenes_globally()
    
    def step_divide_episodes(self) -> Dict[str, Any]:
        """步骤7: 划分集数"""
        return self.extractor.divide_into_episodes()
    
    def step_save(self) -> Dict[str, Any]:
        """步骤8: 保存"""
        return self.extractor.save_screenplay()
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_state(self) -> ScreenplayState:
        """获取当前状态"""
        return self.extractor.state
    
    def get_summary(self) -> Dict[str, Any]:
        """获取处理摘要"""
        return self.extractor.state.get_summary()
    
    def get_episodes(self) -> list:
        """获取所有集数"""
        return self.extractor.state.episodes
    
    def get_episode(self, episode_number: int):
        """获取指定集"""
        for ep in self.extractor.state.episodes:
            if ep.episode_number == episode_number:
                return ep
        return None
    
    def get_scenes(self) -> list:
        """获取所有优化后的场景"""
        return self.extractor.state.optimized_scenes
    
    def get_scene(self, global_scene_number: int):
        """获取指定场景"""
        for scene in self.extractor.state.optimized_scenes:
            if scene.global_scene_number == global_scene_number:
                return scene
        return None
    
    def get_characters_in_screenplay(self) -> Dict[str, Any]:
        """获取剧本中的角色统计"""
        return {
            name: char.to_dict() 
            for name, char in self.extractor.state.characters_in_screenplay.items()
        }
    
    def get_locations_used(self) -> list:
        """获取使用的地点"""
        return [loc.to_dict() for loc in self.extractor.state.locations_used]
    
    def get_messages(self) -> list:
        """获取处理消息"""
        return self.extractor.state.messages
    
    def get_errors(self) -> list:
        """获取错误列表"""
        return self.extractor.state.errors


# ============================================================================
# 便捷函数
# ============================================================================

def create_screenplay_agent(
    work_dir: str,
    model: Optional[str] = None,
    verbose: bool = True
) -> ScreenplayAgent:
    """
    创建剧本编剧 Agent 的便捷函数
    
    Args:
        work_dir: 工作目录
        model: 模型名称
        verbose: 是否输出日志
        
    Returns:
        ScreenplayAgent 实例
    """
    return ScreenplayAgent(
        work_dir=work_dir,
        model=model,
        verbose=verbose
    )


def process_screenplay(
    work_dir: str,
    target_episodes: int = 12,
    episode_duration: int = 24,
    adaptation_style: str = "condensed",
    model: Optional[str] = None,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    一键执行剧本创作的便捷函数
    
    Args:
        work_dir: 工作目录
        target_episodes: 目标集数
        episode_duration: 单集时长
        adaptation_style: 改编风格
        model: 模型名称
        verbose: 是否输出日志
        
    Returns:
        处理结果
    """
    config = ScreenplayConfig(
        target_episodes=target_episodes,
        episode_duration=episode_duration,
        adaptation_style=adaptation_style,
    )
    
    agent = ScreenplayAgent(
        work_dir=work_dir,
        model=model,
        verbose=verbose
    )
    
    return agent.process(config=config)

