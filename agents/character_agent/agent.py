"""
🤖 CharacterAgent 主类 (LLM 驱动版)

人物信息提取 DeepAgent 的核心实现:
- 使用 LLM 从章节中智能提取角色
- 自动合并同一角色的不同称呼
- 过滤一次性角色
- 精炼整合角色描述
"""

from pathlib import Path
from typing import Optional, Dict, Any

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.state import OutputManager, ArtifactType
from core.domain import CharacterState
from .extractor import CharacterExtractor
from .tools import create_agent_tools
from .prompts import AGENT_SYSTEM_PROMPT


class CharacterAgent:
    """
    人物信息提取 DeepAgent (LLM 驱动版)
    
    核心变化:
    - 使用 LLM 提取角色（而非正则表达式）
    - 智能合并同一角色的不同称呼
    - 过滤一次性角色（只保留重要角色）
    - LLM 精炼描述（不是简单堆砌）
    
    工作流程:
    1. 加载章节
    2. 逐章节 LLM 提取角色
    3. 过滤一次性角色
    4. LLM 精炼角色描述
    5. 最终去重检查
    6. 分类与保存
    
    使用示例:
        agent = CharacterAgent(work_dir="/path/to/project")
        result = agent.process()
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
        初始化人物提取 Agent
        
        Args:
            output_manager: 统一输出管理器（可选，优先使用）
            work_dir: 工作目录路径（可选，默认使用当前工作目录）
            model: 模型名称（可选，优先使用 llm_config）
            llm_config: LLM 配置（可选，默认使用全局配置）
            verbose: 是否输出详细日志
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
        
        # 创建提取器并设置 LLM 和进度回调
        self.extractor = CharacterExtractor(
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
        self._log("   [DEBUG] 正在配置后端...")
        backend = FilesystemBackend(root_dir=str(self.output_manager.root_dir))
        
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
    
    @traceable(name="CharacterAgent.process", run_type="chain")
    def process(self) -> Dict[str, Any]:
        """
        处理章节，提取角色信息（使用 Agent 模式）
        
        DeepAgent 会自动决策调用哪些工具。
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("👤 人物信息提取 DeepAgent 启动 (LLM 驱动)")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"
            }
        
        # 重置状态
        self.extractor.state = CharacterState()
        self.messages = []
        
        # 如果 deepagents 未安装，使用直接执行模式
        if self.agent is None:
            self._log("⚠️ 使用直接执行模式（无 DeepAgent）")
            return self._process_direct()
        
        from langchain_core.messages import HumanMessage
        
        # 构建任务描述
        task = """从章节中提取角色信息。

执行步骤:
1. load_chapters 加载章节
2. extract_all_chapters 逐章节 LLM 提取角色
3. filter_one_time_characters 过滤一次性角色
4. refine_all_characters LLM 精炼所有角色描述
5. final_dedup_check 最终去重检查
6. classify_characters 角色分类
7. analyze_relationships 分析关系
8. save_results 保存结果

开始处理。"""
        
        self._log("📤 正在调用 DeepAgent...")
        # 调用 Agent
        messages = [HumanMessage(content=task)]
        result = self.agent.invoke({"messages": messages})
        
        # 确保保存结果（LLM Agent 可能提前停止）
        if self.extractor.state.characters and not self.extractor.state.output_file:
            self._log("\n💾 自动保存结果...")
            try:
                save_info = self.extractor.save_results()
                self._log(f"   保存到: {save_info.get('output_file', 'N/A')}")
            except Exception as e:
                self._log(f"   保存失败: {e}")
        
        self._log("\n" + "=" * 60)
        self._log("✅ 处理完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "state": self.extractor.state.to_dict(),
            "agent_response": result
        }
    
    def _process_direct(self) -> Dict[str, Any]:
        """
        直接执行模式（无 DeepAgent）
        
        按顺序执行所有提取步骤。
        
        Returns:
            处理结果
        """
        self._log("📂 Step 1: 加载章节...")
        load_result = self.extractor.load_chapters_from_project()
        self._log(f"   加载了 {load_result['chapter_count']} 个章节")
        
        self._log("📝 Step 2: 逐章节提取角色...")
        extract_result = self.extractor.extract_all()
        self._log(f"   发现 {len(self.extractor.state.characters)} 个角色")
        
        self._log("🔍 Step 3: 过滤一次性角色...")
        filter_result = self.extractor.filter_one_time_characters()
        self._log(f"   过滤了 {filter_result['filtered_count']} 个角色")
        
        self._log("✨ Step 4: 精炼角色描述...")
        refine_result = self.extractor.refine_all_characters()
        self._log(f"   精炼了 {refine_result.get('refined', 0)} 个角色")
        
        self._log("🔄 Step 5: 最终去重检查...")
        dedup_result = self.extractor.final_dedup_check()
        self._log(f"   合并了 {dedup_result.get('duplicates_found', 0)} 对重复角色")
        
        self._log("🏷️ Step 6: 角色分类...")
        classify_result = self.extractor.classify_characters()
        self._log(f"   分类了 {classify_result.get('classified_count', 0)} 个角色")
        
        self._log("🔗 Step 7: 分析关系...")
        rel_result = self.extractor.analyze_relationships()
        self._log(f"   发现 {rel_result.get('relationships_found', 0)} 个关系")
        
        self._log("💾 Step 8: 保存结果...")
        save_result = self.extractor.save_results()
        self._log(f"   保存到: {save_result.get('output_file', 'N/A')}")
        
        self._log("\n" + "=" * 60)
        self._log("✅ 处理完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "state": self.extractor.state.to_dict(),
            "mode": "direct"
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
        self.extractor.state = CharacterState()
        self.messages = []
        
        task = """从章节提取角色信息:
1. load_chapters 加载
2. extract_all_chapters 逐章节提取
3. filter_one_time_characters 过滤
4. refine_all_characters 精炼
5. final_dedup_check 去重
6. classify_characters 分类
7. save_results 保存"""
        
        messages = [HumanMessage(content=task)]
        
        for chunk in self.agent.stream({"messages": messages}, stream_mode="updates"):
            yield chunk
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_characters(self) -> list:
        """获取所有角色列表"""
        return list(self.extractor.state.characters.values())
    
    def get_character(self, name: str):
        """获取指定角色"""
        return self.extractor.state.get_character_by_name(name)
    
    def get_relationships(self) -> list:
        """获取所有关系"""
        return self.extractor.state.relationships
    
    def get_summary(self) -> dict:
        """获取摘要"""
        return self.extractor.state.get_summary()
    
    def get_filtered_characters(self) -> list:
        """获取被过滤的角色列表"""
        return self.extractor.state.filtered_characters
    
    def get_merge_logs(self) -> list:
        """获取合并日志"""
        return self.extractor.state.merge_logs
