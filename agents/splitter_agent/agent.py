"""
🤖 ChapterSplitterAgent 主类

小说章节分割 DeepAgent 的核心实现
"""

from pathlib import Path
from typing import Optional, Dict, Any, Union

from core.config import LLMConfig, get_llm_config, create_llm
from core.state import OutputManager
from core.domain import SplitState
from .splitter import ChapterSplitter
from .tools import create_agent_tools
from .prompts import AGENT_SYSTEM_PROMPT


class ChapterSplitterAgent:
    """
    小说章节分割 DeepAgent
    
    使用 DeepAgent 的能力来智能分割小说章节：
    - 自动识别输入格式
    - 正则切割章节
    - Agent 审核切割质量
    - 自动修正问题
    - 输出分割报告
    
    使用示例:
        # 方式1: 使用工作目录（推荐）
        agent = ChapterSplitterAgent()  # 使用当前工作目录
        result = agent.process_quick(novel_content="小说内容...")
        
        # 方式2: 指定工作目录
        agent = ChapterSplitterAgent(work_dir="/path/to/project")
        result = agent.process_quick(novel_file="./novel.txt")
        
        # 方式3: 传入已有的 OutputManager
        output_mgr = OutputManager("/path/to/project")
        output_mgr.init_project("我的小说")
        agent = ChapterSplitterAgent(output_manager=output_mgr)
    """
    
    def __init__(
        self,
        output_manager: Optional[OutputManager] = None,
        work_dir: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        max_revisions: int = 3,
        verbose: bool = True
    ):
        """
        初始化小说章节分割 Agent
        
        Args:
            output_manager: 统一输出管理器（可选，优先使用）
            work_dir: 工作目录路径（可选，默认使用当前工作目录）
            model: 模型名称（可选，优先使用 llm_config）
            llm_config: LLM 配置（可选，默认使用全局配置）
            max_revisions: 最大修改次数
            verbose: 是否输出详细日志
        """
        self.max_revisions = max_revisions
        self.verbose = verbose
        
        # 处理输出管理器
        if output_manager:
            self.output_manager = output_manager
        else:
            # 创建 OutputManager，使用指定目录或当前工作目录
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
        
        # 创建切割器
        self.splitter = ChapterSplitter(output_manager=self.output_manager)
        
        # 切割状态
        self.state = SplitState()
        
        # DeepAgent 延迟创建（仅在非快速模式使用）
        self.agent = None
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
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
    
    def process(
        self, 
        novel_content: Optional[str] = None,
        novel_file: Optional[str] = None,
        project_name: str = "novel"
    ) -> Dict[str, Any]:
        """
        处理小说内容（使用 Agent 模式）
        
        Args:
            novel_content: 小说文本内容（与 novel_file 二选一）
            novel_file: 小说文件路径（与 novel_content 二选一）
            project_name: 项目名称
            
        Returns:
            处理结果
        """
        from langchain_core.messages import HumanMessage
        
        # 确定输入源
        if novel_file:
            input_source = novel_file
        elif novel_content:
            input_source = novel_content[:500] + '...' if len(novel_content) > 500 else novel_content
        else:
            raise ValueError("请提供 novel_content 或 novel_file")
        
        self._log("\n" + "=" * 60)
        self._log("📖 小说章节分割 DeepAgent 启动")
        self._log("=" * 60)
        
        # 确保项目已初始化
        source_novel = novel_file if novel_file else ""
        self.output_manager.ensure_initialized(project_name, source_novel=source_novel)
        
        # 重置状态
        self.state = SplitState()
        
        # 构建任务描述
        task = f"""分割小说为章节文件。

输入: {input_source}

步骤：
1. detect_input_type 检测
2. load_novel_content 加载
3. split_into_chapters 切割
4. review_chapters 审核
5. 修正问题
6. save_chapters 保存
7. generate_summary 总结"""
        
        # 延迟创建 Agent
        if self.agent is None:
            self._create_agent()
        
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
    
    def process_quick(
        self, 
        novel_content: Optional[str] = None,
        novel_file: Optional[str] = None,
        project_name: str = "novel"
    ) -> Dict[str, Any]:
        """
        快速处理模式（不使用 Agent 决策，直接执行标准流程）
        
        Args:
            novel_content: 小说文本内容（与 novel_file 二选一）
            novel_file: 小说文件路径（与 novel_content 二选一）
            project_name: 项目名称
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("📖 小说章节分割 - 快速模式")
        self._log("=" * 60)
        
        # 确定输入源
        if novel_file:
            input_source = novel_file
        elif novel_content:
            input_source = novel_content
        else:
            raise ValueError("请提供 novel_content 或 novel_file")
        
        # 确保项目已初始化
        source_novel = novel_file if novel_file else ""
        self.output_manager.ensure_initialized(project_name, source_novel=source_novel)
        
        # 重置状态
        self.state = SplitState()
        
        try:
            # Step 1: 检测输入类型
            self._log("\n📂 Step 1: 检测输入类型...")
            input_info = self.splitter.detect_input_type(input_source)
            self.state.input_type = input_info["type"]
            self.state.input_info = input_info
            self._log(f"   ✅ 输入类型: {input_info['type']}")
            
            # Step 2: 加载内容
            self._log("\n📂 Step 2: 加载内容...")
            content, load_info = self.splitter.load_content(input_source)
            self.state.raw_content = content
            self.state.input_info.update(load_info)
            self._log(f"   ✅ 已加载 {len(content):,} 字符")
            
            # Step 3: 切割章节
            self._log("\n✂️ Step 3: 切割章节...")
            chapters = self.splitter.split_chapters(content)
            self.state.chapters = chapters
            self._log(f"   ✅ 切割为 {len(chapters)} 个章节")
            
            # Step 4: 审核
            self._log("\n🔍 Step 4: 审核切割结果...")
            review = self.splitter.review_chapters(chapters)
            self.state.review_result = review
            if review['passed']:
                self._log("   ✅ 审核通过")
            else:
                self._log(f"   ⚠️ 发现 {review['issues_count']} 个问题")
            
            # Step 5: 自动修正
            if not review['passed'] and self.state.revision_count < self.max_revisions:
                self._log("\n🔧 Step 5: 自动修正...")
                
                # 处理合并建议
                for pair in review.get('merge_suggestions', []):
                    if self.state.revision_count >= self.max_revisions:
                        break
                    new_chapters, result = self.splitter.merge_chapters(self.state.chapters, pair)
                    self.state.chapters = new_chapters
                    self.state.revision_count += 1
                    self._log(f"   {result}")
                
                # 处理拆分建议
                for idx in review.get('split_suggestions', []):
                    if self.state.revision_count >= self.max_revisions:
                        break
                    new_chapters, result = self.splitter.split_long_chapter(self.state.chapters, idx)
                    self.state.chapters = new_chapters
                    self.state.revision_count += 1
                    self._log(f"   {result}")
            
            # Step 6: 保存
            self._log("\n💾 Step 6: 保存章节...")
            save_result = self.splitter.save_chapters(
                chapters=self.state.chapters,
                raw_content=self.state.raw_content,
                input_info=self.state.input_info,
                revision_count=self.state.revision_count
            )
            self.state.output_dir = save_result["output_dir"]
            self._log(f"   ✅ 已保存到: {save_result['output_dir']}")
            self._log(f"   📁 共 {save_result['total_files']} 个文件")
            
            # Step 7: 生成总结
            self._log("\n📊 分割总结:")
            self._log(f"   • 总字符数: {len(content):,}")
            self._log(f"   • 章节数量: {len(self.state.chapters)}")
            self._log(f"   • 修改次数: {self.state.revision_count}")
            self._log(f"   • 输出目录: {save_result['output_dir']}")
            
            self._log("\n📑 章节列表:")
            for ch in self.state.chapters[:10]:
                self._log(f"   {ch.index:3d}. {ch.title[:40]:<40} ({ch.char_count:,} 字)")
            if len(self.state.chapters) > 10:
                self._log(f"   ... 还有 {len(self.state.chapters) - 10} 章")
            
            self._log("\n" + "=" * 60)
            self._log("✅ 章节分割完成!")
            self._log("=" * 60)
            
            return {
                "success": True,
                "state": self.state.to_dict(),
                "output": save_result
            }
            
        except Exception as e:
            self._log(f"\n❌ 处理失败: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "state": self.state.to_dict()
            }
    
    def stream_process(
        self, 
        novel_content: Optional[str] = None,
        novel_file: Optional[str] = None,
        project_name: str = "novel"
    ):
        """
        流式处理模式
        
        Args:
            novel_content: 小说文本内容
            novel_file: 小说文件路径
            project_name: 项目名称
            
        Yields:
            处理过程中的更新
        """
        from langchain_core.messages import HumanMessage
        
        # 确定输入源
        if novel_file:
            input_source = novel_file
        elif novel_content:
            input_source = novel_content[:500] + '...' if len(novel_content) > 500 else novel_content
        else:
            raise ValueError("请提供 novel_content 或 novel_file")
        
        # 确保项目已初始化
        source_novel = novel_file if novel_file else ""
        self.output_manager.ensure_initialized(project_name, source_novel=source_novel)
        
        # 重置状态
        self.state = SplitState()
        
        task = f"""分割小说为章节文件。

输入: {input_source}

步骤：detect_input_type → load_novel_content → split_into_chapters → review_chapters → 修正 → save_chapters → generate_summary"""
        
        # 延迟创建 Agent
        if self.agent is None:
            self._create_agent()
        
        messages = [HumanMessage(content=task)]
        
        for chunk in self.agent.stream({"messages": messages}, stream_mode="updates"):
            yield chunk

