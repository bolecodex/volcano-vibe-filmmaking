"""
🤖 VoiceAgent 主类

配音描述词生成 DeepAgent 的核心实现:
- 场景A：生成角色声线档案
- 场景B：生成配音台词描述词
"""

from pathlib import Path
from typing import Optional, Dict, Any

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.state import OutputManager
from core.domain import VoiceState
from .extractor import VoiceExtractor
from .tools import create_agent_tools
from .prompts import AGENT_SYSTEM_PROMPT


class VoiceAgent:
    """
    配音描述词生成 DeepAgent
    
    核心功能:
    - 场景A：根据剧本和角色信息生成角色声线档案
    - 场景B：为每条台词生成完整的配音描述词
    
    使用示例:
        agent = VoiceAgent(work_dir="/path/to/project")
        
        # 场景A：生成配音角色
        result = agent.process_scene_a()
        
        # 场景B：生成台词描述词
        result = agent.process_scene_b()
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
        初始化配音 Agent
        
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
        
        # 创建提取器
        self.extractor = VoiceExtractor(output_manager=self.output_manager)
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
        try:
            from deepagents import create_deep_agent
            from deepagents.backends import FilesystemBackend
            
            tools = create_agent_tools(self)
            backend = FilesystemBackend(root_dir=str(self.output_manager.root_dir))
            
            self.agent = create_deep_agent(
                model=self.llm,
                tools=tools,
                system_prompt=AGENT_SYSTEM_PROMPT,
                backend=backend
            )
        except ImportError:
            # 如果没有 deepagents，使用简单的工具调用模式
            self.agent = None
            self._log("⚠️ deepagents 未安装，将使用快速模式")
    
    # ========================================================================
    # 场景A：生成配音角色
    # ========================================================================
    
    @traceable(name="VoiceAgent.process_scene_a", run_type="chain")
    def process_scene_a(self, screenplay_path: str = None) -> Dict[str, Any]:
        """
        场景A：生成配音角色（快速模式）
        
        Args:
            screenplay_path: 剧本路径（可选）
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("🎙️ 配音 Agent - 场景A：生成配音角色")
        self._log("=" * 60)
        
        # 重置状态
        self.extractor.state = VoiceState()
        self.messages = []
        
        try:
            result = self.extractor.process_scene_a(screenplay_path)
            
            self._log("\n" + "=" * 60)
            self._log("✅ 场景A完成")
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
            }

    # ========================================================================
    # 场景B：生成配音台词描述词
    # ========================================================================
    
    @traceable(name="VoiceAgent.process_scene_b", run_type="chain")
    def process_scene_b(
        self,
        screenplay_path: str = None,
        profiles_path: str = None,
        concurrent: bool = False,
        max_dialogues: int = 100,
    ) -> Dict[str, Any]:
        """
        场景B：生成配音台词描述词（快速模式）
        
        Args:
            screenplay_path: 剧本路径（可选）
            profiles_path: 声线档案路径（可选）
            concurrent: 是否使用并发模式（更快但消耗更多API）
            max_dialogues: 最大处理台词数（默认100，避免超时）
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("🎙️ 配音 Agent - 场景B：生成配音台词描述词")
        self._log(f"   模式: {'并发' if concurrent else '串行'}, 最大台词数: {max_dialogues}")
        self._log("=" * 60)
        
        # 重置状态（保留声线档案）
        old_profiles = self.extractor.state.voice_profiles.copy()
        self.extractor.state = VoiceState()
        self.extractor.state.voice_profiles = old_profiles
        self.messages = []
        
        try:
            result = self.extractor.process_scene_b(
                screenplay_path, 
                profiles_path,
                concurrent=concurrent,
                max_dialogues=max_dialogues,
            )
            
            self._log("\n" + "=" * 60)
            self._log("✅ 场景B完成")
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
            }
    
    # ========================================================================
    # Agent 模式
    # ========================================================================
    
    @traceable(name="VoiceAgent.process", run_type="chain")
    def process(self, task: str = "scene_a") -> Dict[str, Any]:
        """
        使用 Agent 模式处理
        
        Args:
            task: 任务类型 - "scene_a" 或 "scene_b"
            
        Returns:
            处理结果
        """
        if self.agent is None:
            # 回退到快速模式
            if task == "scene_a":
                return self.process_scene_a()
            else:
                return self.process_scene_b()
        
        from langchain_core.messages import HumanMessage
        
        self._log("\n" + "=" * 60)
        self._log(f"🎙️ 配音 Agent 启动 (任务: {task})")
        self._log("=" * 60)
        
        # 重置状态
        self.extractor.state = VoiceState()
        self.messages = []
        
        # 构建任务描述
        if task == "scene_a":
            task_desc = """执行场景A：生成配音角色

步骤:
1. load_screenplay - 加载剧本
2. load_character_info - 加载角色信息
3. generate_all_voice_profiles - 生成所有角色声线档案
4. save_voice_profiles - 保存到 配音角色.md

开始处理。"""
        else:
            task_desc = """执行场景B：生成配音台词描述词

步骤:
1. load_screenplay - 加载剧本
2. load_voice_profiles - 加载角色声线档案
3. load_style_anchor - 加载整体风格
4. extract_dialogues - 提取所有台词
5. generate_all_voice_scripts - 生成所有配音描述词
6. save_voice_scripts - 保存到 配音角色台词描述词.md

开始处理。"""
        
        # 调用 Agent
        messages = [HumanMessage(content=task_desc)]
        result = self.agent.invoke({"messages": messages})
        
        self._log("\n" + "=" * 60)
        self._log("✅ 处理完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "state": self.extractor.state.to_dict(),
            "agent_response": result,
        }
    
    def stream_process(self, task: str = "scene_a"):
        """
        流式处理模式
        
        Args:
            task: 任务类型
            
        Yields:
            处理过程中的更新
        """
        if self.agent is None:
            yield {"error": "Agent 模式不可用"}
            return
        
        from langchain_core.messages import HumanMessage
        
        self.extractor.state = VoiceState()
        self.messages = []
        
        if task == "scene_a":
            task_desc = "执行 run_scene_a 生成配音角色"
        else:
            task_desc = "执行 run_scene_b 生成配音台词描述词"
        
        messages = [HumanMessage(content=task_desc)]
        
        for chunk in self.agent.stream({"messages": messages}, stream_mode="updates"):
            yield chunk
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_voice_profiles(self) -> list:
        """获取所有声线档案"""
        return list(self.extractor.state.voice_profiles.values())
    
    def get_voice_profile(self, name: str):
        """获取指定角色的声线档案"""
        return self.extractor.state.get_voice_profile(name)
    
    def get_voice_scripts(self) -> list:
        """获取所有配音描述词"""
        return self.extractor.state.voice_scripts
    
    def get_summary(self) -> dict:
        """获取摘要"""
        return self.extractor.state.get_summary()
