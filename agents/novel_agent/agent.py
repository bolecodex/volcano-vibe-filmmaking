"""
🤖 NovelChapterAgent 主类

小说章节整理 DeepAgent 的核心实现
"""

from pathlib import Path
from typing import Optional, Dict, Any

from agents.llm_config import LLMConfig, get_llm_config, create_llm
from schemas import OutputManager

from .models import SplitState
from .splitter import ChapterSplitter
from .tools import create_agent_tools
from .prompts import AGENT_SYSTEM_PROMPT


class NovelChapterAgent:
    """
    小说章节整理 DeepAgent
    
    使用 DeepAgent 的能力来智能整理小说章节：
    - 自动识别输入格式
    - 正则切割章节
    - Agent 审核切割质量
    - 自动修正问题
    - 输出整理报告
    
    使用示例:
        from schemas import OutputManager
        
        # 创建 OutputManager 并初始化项目
        output_mgr = OutputManager("./output")
        output_mgr.create_project("my_novel", source_novel="novel.txt")
        
        # 创建 Agent
        agent = NovelChapterAgent(output_manager=output_mgr)
        result = agent.process_quick("./novel.txt")
    """
    
    def __init__(
        self,
        output_manager: Optional[OutputManager] = None,
        output_dir: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        max_revisions: int = 3,
        verbose: bool = True
    ):
        """
        初始化小说章节整理 Agent
        
        Args:
            output_manager: 统一输出管理器（可选，优先使用）
            output_dir: 输出目录路径（可选，当没有 output_manager 时使用）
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
            project_dir = output_manager.get_project_dir()
            self.output_dir = project_dir if project_dir else Path("./output")
        else:
            # 从 output_dir 创建默认的 OutputManager
            base_dir = Path(output_dir) if output_dir else Path("./data/chapters")
            self.output_manager = OutputManager(str(base_dir))
            self.output_manager.create_project("novel")
            self.output_dir = base_dir
        
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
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
        
        # 创建 DeepAgent
        self._create_agent()
    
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
        backend = FilesystemBackend(root_dir=str(self.output_dir))
        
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
    
    def process(self, input_source: str, output_subdir: Optional[str] = None) -> Dict[str, Any]:
        """
        处理小说内容（使用 Agent 模式）
        
        Args:
            input_source: 输入源（文件路径或纯文本）
            output_subdir: 输出子目录名称（可选）
            
        Returns:
            处理结果
        """
        from langchain_core.messages import HumanMessage
        
        self._log("\n" + "=" * 60)
        self._log("📖 小说章节整理 DeepAgent 启动")
        self._log("=" * 60)
        
        # 重置状态
        self.state = SplitState()
        
        # 构建任务描述
        task = f"""请帮我整理以下小说内容为规范的章节文件。

输入源: {input_source[:500] + '...' if len(input_source) > 500 else input_source}

请按以下步骤操作：
1. 首先检测输入类型
2. 加载小说内容
3. 使用正则切割章节
4. 审核切割结果
5. 如果有问题，进行修正（合并过短章节、拆分过长章节等）
6. 保存章节到文件{f'（目录名: {output_subdir}）' if output_subdir else ''}
7. 生成整理总结报告

请开始处理。"""
        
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
    
    def process_quick(self, input_source: str, output_subdir: Optional[str] = None) -> Dict[str, Any]:
        """
        快速处理模式（不使用 Agent 决策，直接执行标准流程）
        
        Args:
            input_source: 输入源
            output_subdir: 输出子目录名称
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("📖 小说章节整理 - 快速模式")
        self._log("=" * 60)
        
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
                revision_count=self.state.revision_count,
                subdir=output_subdir
            )
            self.state.output_dir = save_result["output_dir"]
            self._log(f"   ✅ 已保存到: {save_result['output_dir']}")
            self._log(f"   📁 共 {save_result['total_files']} 个文件")
            
            # Step 7: 生成总结
            self._log("\n📊 整理总结:")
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
            self._log("✅ 章节整理完成!")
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
    
    def stream_process(self, input_source: str, output_subdir: Optional[str] = None):
        """
        流式处理模式
        
        Args:
            input_source: 输入源
            output_subdir: 输出子目录名称
            
        Yields:
            处理过程中的更新
        """
        from langchain_core.messages import HumanMessage
        
        # 重置状态
        self.state = SplitState()
        
        task = f"""请帮我整理以下小说内容为规范的章节文件。

输入源: {input_source[:500] + '...' if len(input_source) > 500 else input_source}

请按以下步骤操作：
1. 首先检测输入类型
2. 加载小说内容
3. 使用正则切割章节
4. 审核切割结果
5. 如果有问题，进行修正
6. 保存章节到文件{f'（目录名: {output_subdir}）' if output_subdir else ''}
7. 生成整理总结报告

请开始处理。"""
        
        messages = [HumanMessage(content=task)]
        
        for chunk in self.agent.stream({"messages": messages}, stream_mode="updates"):
            yield chunk

