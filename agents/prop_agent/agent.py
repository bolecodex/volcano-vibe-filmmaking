"""
🎭 PropAgent 主类

道具信息提取与生图提示词生成 Agent 的核心实现:
- 从小说文本中精准提取道具信息
- 自动去重处理
- 根据用户指定画风生成生图提示词
"""

from typing import Optional, Dict, Any

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.state import OutputManager
from .extractor import PropExtractor
from .models import PropState
from .tools import create_agent_tools
from .prompts import AGENT_SYSTEM_PROMPT


class PropAgent:
    """
    道具信息提取与生图提示词生成 Agent
    
    核心功能:
    - 从小说文本中精准提取道具信息
    - 自动去重处理
    - 根据用户指定画风生成生图提示词
    
    工作流程:
    1. 加载章节/文本
    2. 提取道具信息
    3. 道具去重
    4. 生成生图提示词
    5. 保存结果
    
    使用示例:
        # 方式1: 从项目加载
        agent = PropAgent(work_dir="/path/to/project")
        result = agent.process(style="水墨画")
        
        # 方式2: 直接处理文本
        agent = PropAgent()
        result = agent.process_text(text="小说内容...", style="赛博朋克")
    """
    
    def __init__(
        self,
        output_manager: Optional[OutputManager] = None,
        work_dir: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
        progress_callback: Optional[callable] = None
    ):
        """
        初始化道具提取 Agent
        
        Args:
            output_manager: 统一输出管理器（可选，优先使用）
            work_dir: 工作目录路径（可选）
            model: 模型名称（可选，优先使用 llm_config）
            llm_config: LLM 配置（可选，默认使用全局配置）
            verbose: 是否输出详细日志
            progress_callback: 进度回调函数
        """
        self.verbose = verbose
        self.progress_callback = progress_callback
        
        # 处理输出管理器
        if output_manager:
            self.output_manager = output_manager
        elif work_dir:
            self.output_manager = OutputManager(work_dir)
        else:
            self.output_manager = None
        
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
        self.extractor = PropExtractor(
            output_manager=self.output_manager,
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
    
    def _create_agent(self):
        """创建 DeepAgent"""
        self._log("   [DEBUG] 正在导入 deepagents...")
        try:
            from deepagents import create_deep_agent
            from deepagents.backends import FilesystemBackend
            self._log("   [DEBUG] deepagents 导入成功")
        except ImportError as e:
            self._log(f"   ⚠️ deepagents 未安装: {e}")
            self._log("   将使用直接执行模式（无 Agent）")
            self.agent = None
            return
        
        # 创建工具
        self._log("   [DEBUG] 正在创建工具...")
        tools = create_agent_tools(self)
        
        # 配置后端
        if self.output_manager:
            self._log("   [DEBUG] 正在配置后端...")
            backend = FilesystemBackend(root_dir=str(self.output_manager.root_dir))
        else:
            backend = None
        
        # 创建 agent
        self._log("   [DEBUG] 正在创建 DeepAgent...")
        self.agent = create_deep_agent(
            model=self.llm,
            tools=tools,
            system_prompt=AGENT_SYSTEM_PROMPT,
            backend=backend
        )
        self._log("   [DEBUG] DeepAgent 创建完成")
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    @traceable(name="PropAgent.process", run_type="chain")
    def process(self, style: str) -> Dict[str, Any]:
        """
        处理章节，提取道具并生成提示词
        
        Args:
            style: 用户指定的画风
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("🎭 道具提取 Agent 启动")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if self.output_manager and not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"
            }
        
        # 重置状态
        self.extractor.state = PropState()
        self.messages = []
        
        # 使用直接执行模式
        return self._process_direct(style)
    
    @traceable(name="PropAgent.process_text", run_type="chain")
    def process_text(self, text: str, style: str) -> Dict[str, Any]:
        """
        直接处理文本，提取道具并生成提示词
        
        Args:
            text: 小说文本内容
            style: 用户指定的画风
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("🎭 道具提取 Agent 启动 (文本模式)")
        self._log("=" * 60)
        
        # 重置状态
        self.extractor.state = PropState()
        self.messages = []
        
        return self._process_text_direct(text, style)
    
    def _process_direct(self, style: str) -> Dict[str, Any]:
        """直接执行模式（从项目加载）"""
        self._log("📂 Step 1: 加载章节...")
        load_result = self.extractor.load_chapters_from_project()
        if not load_result["success"]:
            return load_result
        self._log(f"   加载了 {load_result['chapter_count']} 个章节")
        
        self._log("🔍 Step 2: 提取道具...")
        extract_result = self.extractor.extract_props()
        if not extract_result["success"]:
            return extract_result
        self._log(f"   发现 {extract_result['prop_count']} 个道具")
        
        self._log("🔄 Step 3: 道具去重...")
        dedup_result = self.extractor.deduplicate_props()
        self._log(f"   去重后剩余 {dedup_result['deduped_count']} 个道具")
        
        self._log(f"✨ Step 4: 生成提示词 (画风: {style})...")
        prompt_result = self.extractor.generate_prompts(style)
        self._log(f"   生成了 {prompt_result['prompt_count']} 个提示词")
        
        if self.output_manager:
            self._log("💾 Step 5: 保存结果...")
            save_result = self.extractor.save_results()
            self._log(f"   保存到: {save_result.get('output_file', 'N/A')}")
        
        self._log("\n" + "=" * 60)
        self._log("✅ 处理完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "state": self.extractor.state.to_dict(),
            "output": self.extractor.get_formatted_output(),
            "mode": "direct"
        }
    
    def _process_text_direct(self, text: str, style: str) -> Dict[str, Any]:
        """直接执行模式（从文本）"""
        self._log("📝 Step 1: 提取道具...")
        extract_result = self.extractor.extract_from_text(text)
        if not extract_result["success"]:
            return extract_result
        self._log(f"   发现 {extract_result['prop_count']} 个道具")
        
        self._log("🔄 Step 2: 道具去重...")
        dedup_result = self.extractor.deduplicate_props()
        self._log(f"   去重后剩余 {dedup_result['deduped_count']} 个道具")
        
        self._log(f"✨ Step 3: 生成提示词 (画风: {style})...")
        prompt_result = self.extractor.generate_prompts(style)
        self._log(f"   生成了 {prompt_result['prompt_count']} 个提示词")
        
        self._log("\n" + "=" * 60)
        self._log("✅ 处理完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "state": self.extractor.state.to_dict(),
            "output": self.extractor.get_formatted_output(),
            "mode": "text"
        }
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_props(self) -> list:
        """获取所有道具列表"""
        return self.extractor.state.props
    
    def get_prompts(self) -> list:
        """获取所有生成的提示词"""
        return self.extractor.state.prompts
    
    def get_formatted_output(self) -> str:
        """获取格式化的输出"""
        return self.extractor.get_formatted_output()
    
    def get_summary(self) -> dict:
        """获取摘要"""
        return self.extractor.state.get_summary()
