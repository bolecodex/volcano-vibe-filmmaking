"""
🤖 CharacterAgent 主类

人物信息提取 DeepAgent 的核心实现
"""

from pathlib import Path
from typing import Optional, Dict, Any

from agents.llm_config import LLMConfig, get_llm_config, create_llm
from schemas import OutputManager

from .models import CharacterState
from .extractor import CharacterExtractor
from .tools import create_agent_tools
from .prompts import AGENT_SYSTEM_PROMPT


class CharacterAgent:
    """
    人物信息提取 DeepAgent
    
    使用 DeepAgent 的能力来智能提取和分析角色信息：
    - 从章节内容识别角色
    - 提取角色属性（姓名、性别、种族等）
    - 分析角色关系
    - 追踪角色发展
    
    使用示例:
        from schemas import OutputManager
        
        # 创建 OutputManager 并初始化项目
        output_mgr = OutputManager("./output")
        output_mgr.create_project("my_novel")
        
        # 创建 Agent
        agent = CharacterAgent(output_manager=output_mgr)
        result = agent.process_quick("./data/chapters/dog")
    """
    
    def __init__(
        self,
        output_manager: Optional[OutputManager] = None,
        output_dir: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
        chapters_dir: Optional[str] = None
    ):
        """
        初始化人物提取 Agent
        
        Args:
            output_manager: 统一输出管理器（可选，优先使用）
            output_dir: 输出目录路径（可选，当没有 output_manager 时使用）
            model: 模型名称（可选，优先使用 llm_config）
            llm_config: LLM 配置（可选，默认使用全局配置）
            verbose: 是否输出详细日志
            chapters_dir: 章节目录路径（用于自动检测项目）
        """
        self.verbose = verbose
        
        # 处理输出管理器
        if output_manager:
            self.output_manager = output_manager
            project_dir = output_manager.get_project_dir()
            self.output_dir = project_dir if project_dir else Path("./output")
        else:
            # 从 output_dir 创建默认的 OutputManager
            base_dir = Path(output_dir) if output_dir else Path("./output")
            self.output_manager = OutputManager(str(base_dir))
            
            # 尝试从 chapters_dir 检测已有项目
            project_name = self._detect_project_from_path(chapters_dir)
            if project_name:
                # 使用 load_project 加载已有项目
                try:
                    self.output_manager.load_project(project_name)
                    if self.verbose:
                        print(f"✅ 使用已有项目: {project_name}")
                except ValueError:
                    # 项目不存在，创建新的
                    self.output_manager.create_project("characters")
            else:
                self.output_manager.create_project("characters")
            self.output_dir = base_dir
        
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
        self.extractor = CharacterExtractor(output_manager=self.output_manager)
        
        # 消息日志
        self.messages: list = []
        
        # 创建 DeepAgent
        self._create_agent()
    
    def _detect_project_from_path(self, chapters_dir: Optional[str]) -> Optional[str]:
        """
        从章节目录路径检测所属项目
        
        例如: ./data/chapters/novel_20251225_151935/phase1_analysis/chapters
        会检测到项目名 novel_20251225_151935
        
        Args:
            chapters_dir: 章节目录路径
            
        Returns:
            项目名称，如果无法检测则返回 None
        """
        import re
        
        if not chapters_dir:
            return None
        
        path = Path(chapters_dir).resolve()
        
        # 向上查找，寻找包含 manifest.json 的项目目录
        for parent in path.parents:
            manifest_file = parent / "manifest.json"
            if manifest_file.exists():
                # 找到项目目录，返回项目名（目录名）
                return parent.name
        
        # 备选方案：从路径中匹配项目名模式 (如 novel_YYYYMMDD_HHMMSS)
        path_str = str(path)
        match = re.search(r'(novel_\d{8}_\d{6}|characters_\d{8}_\d{6})', path_str)
        if match:
            return match.group(1)
        
        return None
    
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
    
    def process(self, chapters_dir: str) -> Dict[str, Any]:
        """
        处理章节目录，提取角色信息（使用 Agent 模式）
        
        Args:
            chapters_dir: 章节目录路径（如: "./data/chapters/dog"）
            
        Returns:
            处理结果
        """
        from langchain_core.messages import HumanMessage
        
        self._log("\n" + "=" * 60)
        self._log("👤 人物信息提取 DeepAgent 启动")
        self._log("=" * 60)
        
        # 重置状态
        self.extractor.state = CharacterState()
        self.messages = []
        
        # 构建任务描述
        task = f"""请帮我从以下章节目录中提取角色信息。

章节目录: {chapters_dir}

请按以下步骤操作：
1. 加载章节目录
2. 从所有章节批量提取角色
3. 查看识别出的角色列表
4. 对主要角色（出场次数最多的前5-10个）进行深度分析：
   
   【重要】外貌描述收集：
   - 使用 `analyze_character_appearance` 从所有章节收集外貌描述片段
   - 基于收集到的片段综合生成完整外貌描述
   
   使用 `update_character` 补充完整信息：
   - gender: 性别
   - species: 种族
   - affiliation: 所属势力
   - title: 头衔
   - appearance_desc: 【必填】外貌描述（基于收集的片段综合）
   - personality: 性格特点
   - abilities: 能力技能
   - background: 【必填】背景故事
   - character_arc: 【必填】角色发展弧线

5. 设置角色类型（主角/配角/反派），检查是否需要合并别名
6. 分析角色关系，添加重要的关系
7. 保存提取结果

⚠️ 注意：
- 必须对主角和重要配角使用 `analyze_character_appearance` 收集外貌信息！
- appearance_desc、background、character_arc 必须填写！

请开始处理。"""
        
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
    
    def process_quick(self, chapters_dir: str) -> Dict[str, Any]:
        """
        快速处理模式（不使用 Agent 决策，直接执行标准流程）
        
        Args:
            chapters_dir: 章节目录路径
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("👤 人物信息提取 - 快速模式")
        self._log("=" * 60)
        
        # 重置状态
        self.extractor.state = CharacterState()
        self.messages = []
        
        try:
            # Step 1: 加载章节目录
            self._log("\n📂 Step 1: 加载章节目录...")
            load_result = self.extractor.load_chapters_dir(chapters_dir)
            self._log(f"   ✅ 已加载 {load_result['chapter_count']} 个章节")
            
            # Step 2: 批量提取角色
            self._log("\n🔍 Step 2: 批量提取角色...")
            extract_result = self.extractor.extract_all()
            self._log(f"   ✅ 发现 {extract_result['total_characters']} 个角色")
            self._log(f"   ✅ 提取 {extract_result['total_dialogues']} 条对白")
            
            # Step 3: 分析关系
            self._log("\n🔗 Step 3: 分析角色关系...")
            self.extractor.analyze_all_relationships()
            self._log(f"   ✅ 发现 {len(self.extractor.state.relationships)} 个关系")
            
            # Step 4: 保存结果
            self._log("\n💾 Step 4: 保存结果...")
            save_result = self.extractor.save_results()
            self._log(f"   ✅ 已保存到: {save_result['output_file']}")
            
            # 生成摘要
            summary = self.extractor.state.get_summary()
            
            self._log("\n📊 提取摘要:")
            self._log(f"   • 总角色数: {summary['total_characters']}")
            self._log(f"   • 总关系数: {summary['total_relationships']}")
            self._log(f"   • 处理章节: {summary['processed_chapters']}")
            self._log(f"   • 对白总数: {summary['total_dialogues']}")
            
            if summary['top_characters']:
                self._log("\n👥 主要角色:")
                for char in summary['top_characters'][:10]:
                    self._log(f"   • {char['name']} ({char['type']}): "
                             f"出场{char['appearances']}次, 对白{char['dialogues']}条")
            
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
    
    def stream_process(self, chapters_dir: str):
        """
        流式处理模式
        
        Args:
            chapters_dir: 章节目录路径
            
        Yields:
            处理过程中的更新
        """
        from langchain_core.messages import HumanMessage
        
        # 重置状态
        self.extractor.state = CharacterState()
        self.messages = []
        
        task = f"""请帮我从以下章节目录中提取角色信息。

章节目录: {chapters_dir}

请按以下步骤操作：
1. 加载章节目录
2. 从所有章节批量提取角色
3. 查看识别出的角色列表
4. 对主要角色进行详细分析
5. 分析角色关系
6. 保存提取结果

请开始处理。"""
        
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

