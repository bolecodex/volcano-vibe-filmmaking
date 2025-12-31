"""
🤖 SceneAgent 主类

场景提取分析 DeepAgent 的核心实现:
- 从小说章节提取环境场景
- 并发处理多章节
- 合并相似场景
"""

from pathlib import Path
from typing import Optional, Dict, Any

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.state import OutputManager, ArtifactType
from core.domain import SceneState
from .extractor import SceneExtractor
from .tools import create_agent_tools
from .prompts import AGENT_SYSTEM_PROMPT


class SceneAgent:
    """
    场景提取分析 DeepAgent
    
    工作流程:
    1. 加载章节
    2. 并发提取所有章节的场景
    3. 合并相似场景
    4. 保存结果
    
    使用示例:
        agent = SceneAgent(work_dir="/path/to/project", style="写实奇幻风格")
        result = agent.run_direct()
    """
    
    def __init__(
        self,
        output_manager: Optional[OutputManager] = None,
        work_dir: Optional[str] = None,
        style: str = "写实风格",
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True
    ):
        """
        初始化场景提取 Agent
        
        Args:
            output_manager: 统一输出管理器（可选）
            work_dir: 工作目录路径（可选）
            style: 场景风格（如：写实、唯美、奇幻等）
            model: 模型名称（可选）
            llm_config: LLM 配置（可选）
            verbose: 是否输出详细日志
        """
        self.verbose = verbose
        self.style = style
        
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
        
        # 创建场景提取器并设置 LLM 和风格
        self.extractor = SceneExtractor(
            output_manager=self.output_manager,
            style=style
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
    
    @traceable(name="SceneAgent.process", run_type="chain")
    def process(self) -> Dict[str, Any]:
        """
        处理章节，提取场景（使用 Agent 模式）
        
        Returns:
            处理结果
        """
        from langchain_core.messages import HumanMessage
        
        self._log("\n" + "=" * 60)
        self._log("🎬 场景提取分析 DeepAgent 启动")
        self._log(f"🎨 风格: {self.style}")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"
            }
        
        # 重置状态
        self.extractor.state = SceneState()
        self.extractor.state.style = self.style
        self.messages = []
        
        # 构建任务描述
        task = f"""从小说章节中提取环境场景。

风格要求: {self.style}

执行步骤:
1. load_chapters 加载章节
2. extract_all_scenes 并发提取所有场景
3. merge_similar_scenes 合并相似场景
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
            "state": self.extractor.state.to_dict(),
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
        
        self.extractor.state = SceneState()
        self.extractor.state.style = self.style
        self.messages = []
        
        task = f"""从小说章节中提取环境场景。
风格: {self.style}
1. load_chapters 加载
2. extract_all_scenes 并发提取
3. merge_similar_scenes 合并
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
        self._log("🎬 场景提取分析 直接模式启动")
        self._log(f"🎨 风格: {self.style}")
        self._log("=" * 60)
        
        # 检查项目
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化"
            }
        
        # 重置状态
        self.extractor.state = SceneState()
        self.extractor.state.style = self.style
        
        results = {}
        
        # Step 1: 加载章节
        try:
            load_result = self.extractor.load_chapters_from_project()
            results["load"] = load_result
            self._log(f"📂 加载 {load_result['chapter_count']} 个章节")
        except Exception as e:
            return {"success": False, "error": f"加载章节失败: {str(e)}"}
        
        # Step 2: 并发提取场景
        self._log(f"🚀 开始并发提取场景 (并发数: {max_concurrency})...")
        extract_result = self.extractor.extract_all_scenes_concurrent(
            max_concurrency=max_concurrency
        )
        results["extract"] = extract_result
        self._log(f"✅ 场景提取: {extract_result.get('processed', 0)}/{extract_result.get('total_chapters', 0)} 章节, 共 {extract_result.get('total_scenes', 0)} 个场景")
        
        # Step 3: 合并场景
        self._log("🔄 合并相似场景...")
        merge_result = self.extractor.merge_similar_scenes()
        results["merge"] = merge_result
        if merge_result.get("success"):
            self._log(f"✅ 合并完成: {merge_result['original_count']} → {merge_result['merged_count']}")
        else:
            self._log(f"⚠️ 合并失败: {merge_result.get('error')}")
        
        # Step 4: 保存结果
        save_result = self.extractor.save_results()
        results["save"] = save_result
        self._log(f"💾 结果已保存到: {save_result['output_file']}")
        
        self._log("\n" + "=" * 60)
        self._log("✅ 处理完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "results": results,
            "state": self.extractor.state.to_dict()
        }
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_all_scenes(self) -> list:
        """获取所有场景"""
        return self.extractor.state.get_all_scenes()
    
    def get_merged_scenes(self) -> list:
        """获取合并后的场景"""
        return self.extractor.state.merged_scenes
    
    def get_chapter_scenes(self, chapter_index: int) -> list:
        """获取指定章节的场景"""
        return self.extractor.state.get_chapter_scenes(chapter_index)
    
    def get_stats(self) -> dict:
        """获取统计信息"""
        return self.extractor.state.get_stats()
