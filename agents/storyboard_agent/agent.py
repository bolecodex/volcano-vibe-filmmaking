"""
🎬 StoryboardAgent 主类

分镜设计 Agent 的核心实现:
- 将剧本场景转化为动漫分镜脚本
- 支持并发处理多集/多场景
- 自动验证和保存输出
"""

import asyncio
from pathlib import Path
from typing import Optional, Dict, Any, Generator

from langsmith import traceable

from agents.llm_config import LLMConfig, get_llm_config, create_llm
from schemas import OutputManager, ArtifactType

from .models import StoryboardState, StoryboardConfig
from .generator import StoryboardGenerator
from .validator import StoryboardValidator, validate_storyboard
from .tools import set_agent, STORYBOARD_TOOLS
from .prompts import AGENT_SYSTEM_PROMPT


class StoryboardAgent:
    """
    分镜设计 Agent
    
    将剧本场景转化为动漫分镜脚本。
    
    核心功能:
    - 分镜拆解: 识别节拍点、划分帧边界、预估时长
    - 镜头设计: 设计景别、机位、运动、构图
    - 画面描述: 生成可视化的画面描述
    
    工作流程:
    1. load_inputs - 加载剧本、角色、风格锚点
    2. generate_all_storyboards - 并发生成所有场景分镜
    3. validate_storyboard - 验证分镜规范性
    4. save_storyboard - 保存输出文件
    
    使用示例:
        # 基础用法
        agent = StoryboardAgent(work_dir="/path/to/project")
        result = agent.process_quick()
        
        # 带配置
        config = StoryboardConfig(
            max_concurrent_episodes=5,
            output_markdown=True
        )
        agent = StoryboardAgent(work_dir="/path/to/project")
        result = agent.process_quick(config=config)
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
        初始化分镜设计 Agent
        
        Args:
            output_manager: 统一输出管理器（可选，优先使用）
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
        
        # 创建生成器并设置 LLM
        self.generator = StoryboardGenerator(output_manager=self.output_manager)
        self.generator.set_llm(self.llm)
        
        # 创建验证器
        self.validator = StoryboardValidator()
        
        # 设置全局 agent（供工具函数使用）
        set_agent(self)
        
        # 消息日志
        self.messages: list = []
        
        # DeepAgent 实例
        self.agent = None
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    def _create_agent(self) -> bool:
        """创建 DeepAgent"""
        try:
            from deepagents import create_deep_agent
            from deepagents.backends import FilesystemBackend
            
            # 配置后端
            backend = FilesystemBackend(root_dir=str(self.output_manager.root_dir))
            
            # 创建 agent
            self.agent = create_deep_agent(
                model=self.llm,
                tools=STORYBOARD_TOOLS,
                system_prompt=AGENT_SYSTEM_PROMPT,
                backend=backend
            )
            return True
        except ImportError:
            self._log("⚠️ deepagents 未安装，将使用直接执行模式")
            return False
    
    # ========================================================================
    # 直接执行模式（快速模式）
    # ========================================================================
    
    @traceable(name="StoryboardAgent.process_quick", run_type="chain")
    def process_quick(
        self,
        config: Optional[StoryboardConfig] = None
    ) -> Dict[str, Any]:
        """
        快速模式（直接执行，不使用 DeepAgent）
        
        Args:
            config: 分镜配置
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("🎬 分镜设计 Agent 启动 (快速模式)")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先完成剧本创作 (Phase2)"
            }
        
        # 重置状态
        self.generator.state = StoryboardState()
        if config:
            self.generator.set_config(config)
        
        self.messages = []
        
        try:
            # 1. 加载输入
            self._log("\n📂 Step 1: 加载输入文件...")
            load_result = self.generator.load_inputs()
            if "error" in load_result:
                return {"success": False, "error": load_result["error"]}
            self._log(f"   ✅ 已加载 {load_result['episodes_count']} 集, {load_result['scenes_count']} 场景")
            
            # 2. 生成分镜
            self._log("\n🎬 Step 2: 生成分镜脚本...")
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self.generator.generate_all_storyboards())
            finally:
                loop.close()
            
            state = self.generator.state
            self._log(f"   ✅ 已生成 {len(state.episode_storyboards)} 集, {state.total_frames} 帧")
            
            # 3. 验证分镜
            self._log("\n🔍 Step 3: 验证分镜...")
            validation = validate_storyboard(state.episode_storyboards, state.config)
            if validation["is_valid"]:
                self._log("   ✅ 验证通过")
            else:
                self._log(f"   ⚠️ 验证发现问题: {len(validation['errors'])} 错误, {len(validation['warnings'])} 警告")
            
            # 4. 保存输出
            self._log("\n💾 Step 4: 保存分镜脚本...")
            save_result = self.generator.save_storyboard()
            if "error" in save_result:
                return {"success": False, "error": save_result["error"]}
            
            for f in save_result["files"]:
                self._log(f"   ✅ {Path(f).name}")
            
            self._log("\n" + "=" * 60)
            self._log("✅ 分镜设计完成")
            self._log(f"   - 总集数: {len(state.episode_storyboards)}")
            self._log(f"   - 总帧数: {state.total_frames}")
            self._log(f"   - 输出文件: {len(save_result['files'])} 个")
            self._log("=" * 60)
            
            return {
                "success": True,
                "summary": state.get_summary(),
                "validation": validation,
                "files": save_result["files"],
            }
            
        except Exception as e:
            self._log(f"❌ 处理失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": str(e),
                "state": self.generator.state.get_summary(),
            }
    
    # ========================================================================
    # DeepAgent 模式
    # ========================================================================
    
    @traceable(name="StoryboardAgent.process", run_type="chain")
    def process(
        self,
        config: Optional[StoryboardConfig] = None,
        use_agent: bool = False
    ) -> Dict[str, Any]:
        """
        处理分镜设计
        
        Args:
            config: 分镜配置（可选）
            use_agent: 是否使用 DeepAgent 模式（默认直接执行）
            
        Returns:
            处理结果
        """
        if not use_agent:
            return self.process_quick(config)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先完成剧本创作 (Phase2)"
            }
        
        # 尝试创建 DeepAgent
        if not self.agent:
            if not self._create_agent():
                return self.process_quick(config)
        
        return self._process_with_agent(config)
    
    @traceable(name="StoryboardAgent.process_with_agent", run_type="chain")
    def _process_with_agent(
        self,
        config: Optional[StoryboardConfig] = None
    ) -> Dict[str, Any]:
        """
        使用 DeepAgent 执行
        
        Args:
            config: 分镜配置
            
        Returns:
            处理结果
        """
        from langchain_core.messages import HumanMessage
        
        self._log("\n" + "=" * 60)
        self._log("🎬 分镜设计 DeepAgent 启动")
        self._log("=" * 60)
        
        # 重置状态
        self.generator.state = StoryboardState()
        if config:
            self.generator.set_config(config)
        
        # 构建任务描述
        task = """将剧本场景转化为动漫分镜脚本。

执行步骤:
1. load_inputs - 加载剧本、角色信息、风格锚点
2. generate_all_storyboards - 并发生成所有场景的分镜
3. validate_storyboard - 验证分镜规范性
4. save_storyboard - 保存输出文件

开始处理。"""
        
        # 调用 Agent
        messages = [HumanMessage(content=task)]
        result = self.agent.invoke({"messages": messages})
        
        self._log("\n" + "=" * 60)
        self._log("✅ 分镜设计完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "state": self.generator.state.get_summary(),
            "agent_response": result
        }
    
    # ========================================================================
    # 流式处理
    # ========================================================================
    
    def stream_process(
        self,
        config: Optional[StoryboardConfig] = None
    ) -> Generator[Dict[str, Any], None, None]:
        """
        流式处理模式
        
        Args:
            config: 分镜配置
            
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
                result = self.process_quick(config)
                yield result
                return
        
        from langchain_core.messages import HumanMessage
        
        # 重置状态
        self.generator.state = StoryboardState()
        if config:
            self.generator.set_config(config)
        
        task = """将剧本场景转化为动漫分镜脚本:
1. load_inputs 加载数据
2. generate_all_storyboards 生成分镜
3. validate_storyboard 验证
4. save_storyboard 保存"""
        
        messages = [HumanMessage(content=task)]
        
        for chunk in self.agent.stream({"messages": messages}, stream_mode="updates"):
            yield chunk
    
    # ========================================================================
    # 单场景处理
    # ========================================================================
    
    @traceable(name="StoryboardAgent.process_scene", run_type="chain")
    def process_scene(
        self,
        episode_number: int,
        scene_number: int
    ) -> Dict[str, Any]:
        """
        处理单个场景
        
        Args:
            episode_number: 集数
            scene_number: 场景编号
            
        Returns:
            处理结果
        """
        self._log(f"\n🎬 处理场景: 第{episode_number}集 场景{scene_number}")
        
        # 加载输入
        if not self.generator.state.episodes_data:
            self.generator.load_inputs()
        
        # 查找场景数据
        scene_data = None
        for ep in self.generator.state.episodes_data:
            if ep.get("episode_number") == episode_number:
                for scene in ep.get("scenes", []):
                    if scene.get("scene_number") == scene_number:
                        scene_data = scene
                        break
        
        if not scene_data:
            return {"error": f"未找到场景: 第{episode_number}集 场景{scene_number}"}
        
        # 解析场景
        scene_info = self.generator._parse_scene(scene_data, episode_number)
        
        # 生成分镜
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(
                self.generator.generate_scene_storyboard(scene_info)
            )
        finally:
            loop.close()
        
        return {
            "success": True,
            "scene": result.to_dict(),
        }
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_state(self) -> StoryboardState:
        """获取当前状态"""
        return self.generator.state
    
    def get_summary(self) -> Dict[str, Any]:
        """获取处理摘要"""
        return self.generator.state.get_summary()
    
    def get_messages(self) -> list:
        """获取处理消息"""
        return self.generator.state.messages
    
    def get_errors(self) -> list:
        """获取错误列表"""
        return self.generator.state.errors


# ============================================================================
# 便捷函数
# ============================================================================

def create_storyboard_agent(
    work_dir: str,
    model: Optional[str] = None,
    verbose: bool = True
) -> StoryboardAgent:
    """
    创建分镜设计 Agent 的便捷函数
    
    Args:
        work_dir: 工作目录
        model: 模型名称
        verbose: 是否输出日志
        
    Returns:
        StoryboardAgent 实例
    """
    return StoryboardAgent(
        work_dir=work_dir,
        model=model,
        verbose=verbose
    )


def process_storyboard(
    work_dir: str,
    model: Optional[str] = None,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    一键执行分镜设计的便捷函数
    
    Args:
        work_dir: 工作目录
        model: 模型名称
        verbose: 是否输出日志
        
    Returns:
        处理结果
    """
    agent = StoryboardAgent(
        work_dir=work_dir,
        model=model,
        verbose=verbose
    )
    
    return agent.process_quick()

