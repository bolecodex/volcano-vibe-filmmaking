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

from agents.llm_config import LLMConfig, get_llm_config, create_llm
from schemas import OutputManager, ArtifactType

from .models import CharacterState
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
        # 方式1: 快速模式（推荐）
        agent = CharacterAgent(work_dir="/path/to/project")
        result = agent.process_quick()
        
        # 方式2: Agent 模式（使用 DeepAgent 自动决策）
        agent = CharacterAgent(work_dir="/path/to/project")
        result = agent.process()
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
        初始化人物提取 Agent
        
        Args:
            output_manager: 统一输出管理器（可选，优先使用）
            work_dir: 工作目录路径（可选，默认使用当前工作目录）
            model: 模型名称（可选，优先使用 llm_config）
            llm_config: LLM 配置（可选，默认使用全局配置）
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
        
        # 创建提取器并设置 LLM
        self.extractor = CharacterExtractor(output_manager=self.output_manager)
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
    
    def process(self) -> Dict[str, Any]:
        """
        处理章节，提取角色信息（使用 Agent 模式）
        
        DeepAgent 会自动决策调用哪些工具。
            
        Returns:
            处理结果
        """
        from langchain_core.messages import HumanMessage
        
        self._log("\n" + "=" * 60)
        self._log("👤 人物信息提取 DeepAgent 启动 (LLM 驱动)")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先使用 NovelChapterAgent 分割章节"
            }
        
        # 重置状态
        self.extractor.state = CharacterState()
        self.messages = []
        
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
    
    def process_quick(self) -> Dict[str, Any]:
        """
        快速处理模式（不使用 Agent 决策，直接执行标准流程）
        
        执行流程:
        1. 加载章节
        2. 逐章节 LLM 提取角色
        3. 过滤一次性角色
        4. LLM 精炼角色描述
        5. 最终去重检查
        6. 角色分类
        7. 关系分析
        8. 保存结果
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("👤 人物信息提取 - 快速模式 (LLM 驱动)")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            self._log("❌ 项目未初始化，请先使用 NovelChapterAgent 分割章节")
            return {
                "success": False,
                "error": "项目未初始化，请先使用 NovelChapterAgent 分割章节"
            }
        
        # 重置状态
        self.extractor.state = CharacterState()
        self.messages = []
        
        try:
            # Step 1: 加载章节
            self._log("\n📂 Step 1: 加载章节...")
            load_result = self.extractor.load_chapters_from_project()
            self._log(f"   ✅ 已加载 {load_result['chapter_count']} 个章节")
            
            # Step 2: 逐章节 LLM 提取
            self._log("\n🔍 Step 2: 逐章节 LLM 提取角色...")
            chapters = self.extractor.read_all_chapters()
            
            for index, content in chapters:
                result = self.extractor.extract_chapter_characters(index, content)
                if "error" not in result:
                    self._log(f"   章节 {index}: {result['characters_found']} 角色 "
                             f"(新增 {result['new_characters']}, 合并 {result['merged_characters']})")
                else:
                    self._log(f"   章节 {index}: ❌ {result['error']}")
            
            self._log(f"   ✅ 共发现 {len(self.extractor.state.characters)} 个角色")
            
            # Step 3: 过滤一次性角色
            self._log("\n🗑️ Step 3: 过滤一次性角色...")
            filter_result = self.extractor.filter_one_time_characters()
            self._log(f"   ✅ 过滤 {filter_result['filtered_count']} 个一次性角色")
            self._log(f"   ✅ 保留 {filter_result['after_count']} 个角色")
            
            # Step 4: LLM 精炼描述
            self._log("\n✨ Step 4: LLM 精炼角色描述...")
            refine_result = self.extractor.refine_all_characters()
            self._log(f"   ✅ 精炼 {refine_result['refined']} 个角色")
            if refine_result['errors'] > 0:
                self._log(f"   ⚠️ {refine_result['errors']} 个失败")
            
            # Step 5: 最终去重检查
            self._log("\n🔍 Step 5: 最终去重检查...")
            dedup_result = self.extractor.final_dedup_check()
            if dedup_result.get('duplicates_found', 0) > 0:
                self._log(f"   ✅ 合并 {dedup_result['duplicates_found']} 对重复角色")
            else:
                self._log("   ✅ 未发现重复")
            
            # Step 6: 角色分类
            self._log("\n🏷️ Step 6: 角色分类...")
            classify_result = self.extractor.classify_characters()
            self._log(f"   ✅ 分类 {classify_result.get('classified_count', 0)} 个角色")
            
            # Step 7: 关系分析
            self._log("\n🔗 Step 7: 关系分析...")
            rel_result = self.extractor.analyze_relationships()
            self._log(f"   ✅ 发现 {rel_result.get('relationships_found', 0)} 个关系")
            
            # Step 8: 保存结果
            self._log("\n💾 Step 8: 保存结果...")
            save_result = self.extractor.save_results()
            self._log(f"   ✅ 已保存到: {save_result['output_file']}")
            
            # 生成摘要
            summary = self.extractor.state.get_summary()
            
            self._log("\n📊 提取摘要:")
            self._log(f"   • 总角色数: {summary['total_characters']}")
            self._log(f"   • 总关系数: {summary['total_relationships']}")
            self._log(f"   • 处理章节: {summary['processed_chapters']}")
            self._log(f"   • 过滤角色: {summary['filtered_one_time']}")
            self._log(f"   • 合并次数: {summary['merge_count']}")
            
            if summary['top_characters']:
                self._log("\n👥 主要角色:")
                for char in summary['top_characters'][:10]:
                    refined_mark = "✓" if char['is_refined'] else "○"
                    self._log(f"   {refined_mark} {char['name']} ({char['type']}): "
                             f"出场{char['appearances']}章, 对白{char['dialogues']}条")
            
            self._log("\n" + "=" * 60)
            self._log("✅ 角色提取完成!")
            self._log("=" * 60)
            
            return {
                "success": True,
                "summary": summary,
                "output_file": save_result['output_file'],
                "state": self.extractor.state.to_dict()
            }
            
        except Exception as e:
            self._log(f"\n❌ 处理失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": str(e),
                "state": self.extractor.state.to_dict()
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
            yield {"error": "项目未初始化，请先使用 NovelChapterAgent 分割章节"}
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
    # 单步处理接口
    # ========================================================================
    
    def step_load_chapters(self) -> Dict[str, Any]:
        """Step 1: 加载章节"""
        try:
            result = self.extractor.load_chapters_from_project()
            return {"success": True, **result}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def step_extract_chapter(self, chapter_index: int) -> Dict[str, Any]:
        """Step 2: 提取单个章节"""
        result = self.extractor.extract_chapter_characters(chapter_index)
        return {"success": "error" not in result, **result}
    
    def step_filter(self, min_appearances: int = 2, min_dialogues: int = 3) -> Dict[str, Any]:
        """Step 3: 过滤一次性角色"""
        result = self.extractor.filter_one_time_characters(min_appearances, min_dialogues)
        return {"success": True, **result}
    
    def step_refine_all(self) -> Dict[str, Any]:
        """Step 4: 精炼所有角色"""
        result = self.extractor.refine_all_characters()
        return {"success": True, **result}
    
    def step_dedup(self) -> Dict[str, Any]:
        """Step 5: 最终去重"""
        result = self.extractor.final_dedup_check()
        return {"success": True, **result}
    
    def step_classify(self) -> Dict[str, Any]:
        """Step 6: 角色分类"""
        result = self.extractor.classify_characters()
        return {"success": "error" not in result, **result}
    
    def step_save(self) -> Dict[str, Any]:
        """Step 7: 保存结果"""
        result = self.extractor.save_results()
        return {"success": True, **result}
    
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
