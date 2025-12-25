"""
🤖 CharacterAgent 主类

人物信息提取 DeepAgent 的核心实现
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
    人物信息提取 DeepAgent
    
    使用 DeepAgent 的能力来智能提取和分析角色信息：
    - 从章节内容识别角色
    - 提取角色属性（姓名、性别、种族等）
    - 分析角色关系
    - 追踪角色发展
    
    使用示例:
        # 方式1: 使用工作目录（推荐）
        # 工作目录中已经有 NovelChapterAgent 生成的章节
        agent = CharacterAgent()  # 使用当前工作目录
        result = agent.process_quick()  # 自动加载章节
        
        # 方式2: 指定工作目录
        agent = CharacterAgent(work_dir="/path/to/project")
        result = agent.process_quick()
        
        # 方式3: 传入已有的 OutputManager
        output_mgr = OutputManager("/path/to/project")
        agent = CharacterAgent(output_manager=output_mgr)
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
        
        # 创建提取器
        self.extractor = CharacterExtractor(output_manager=self.output_manager)
        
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
        
        自动从当前项目加载章节列表。
            
        Returns:
            处理结果
        """
        from langchain_core.messages import HumanMessage
        
        self._log("\n" + "=" * 60)
        self._log("👤 人物信息提取 DeepAgent 启动")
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

步骤：
1. load_chapters 加载章节
2. extract_all_characters 批量提取
3. list_characters 查看结果
4. 对前5-10个主要角色：
   - analyze_character_appearance 收集外貌
   - update_character 补充: gender, species, appearance_desc(必填), background(必填), character_arc(必填)
5. set_character_type 设置类型，merge_characters 合并别名
6. analyze_relationships 分析关系
7. save_results 保存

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
        
        自动从当前项目加载章节列表。
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("👤 人物信息提取 - 快速模式")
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
            # Step 1: 从项目加载章节目录
            self._log("\n📂 Step 1: 加载章节目录...")
            load_result = self.extractor.load_chapters_from_project()
            self._log(f"   ✅ 已加载 {load_result['chapter_count']} 个章节")
            
            # Step 2: 批量提取角色
            self._log("\n🔍 Step 2: 批量提取角色...")
            extract_result = self.extractor.extract_all()
            self._log(f"   ✅ 发现 {extract_result['total_characters']} 个角色")
            self._log(f"   ✅ 提取 {extract_result['total_dialogues']} 条对白")
            
            # Step 3: 使用 LLM 清洗角色列表
            self._log("\n🧹 Step 3: 使用 LLM 清洗角色列表...")
            cleaned_count = self._llm_clean_characters()
            self._log(f"   ✅ 清洗后剩余 {len(self.extractor.state.characters)} 个有效角色")
            if cleaned_count > 0:
                self._log(f"   🗑️ 移除了 {cleaned_count} 个无效角色")
            
            # Step 4: 分析关系
            self._log("\n🔗 Step 4: 分析角色关系...")
            self.extractor.analyze_all_relationships()
            self._log(f"   ✅ 发现 {len(self.extractor.state.relationships)} 个关系")
            
            # Step 5: 保存结果
            self._log("\n💾 Step 5: 保存结果...")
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
    
    def _llm_clean_characters(self) -> int:
        """
        使用 LLM 清洗角色列表，移除误识别的非角色词
        
        Returns:
            移除的角色数量
        """
        from langchain_core.messages import HumanMessage, SystemMessage
        import json
        
        # 获取所有角色信息
        all_chars = list(self.extractor.state.characters.values())
        if not all_chars:
            return 0
        
        # 构建角色列表（包含名字和别名）
        char_info_list = []
        for char in all_chars:
            info = {"name": char.name, "aliases": char.aliases}
            char_info_list.append(info)
        
        # 构建提示词 - 只返回有效角色名，节省 token
        system_prompt = """你是小说角色识别专家。从候选列表中筛选出真正的角色名。

## 有效角色名：
- 人名（刘天铎、胡芳、张伟、王德发、苏瑶、周晓晓、钱铁成、刘欣）
- 称呼（老李、钱大爷、李大明、李大叔）

## 排除：
- 含动词短语（张伟立刻、胡芳紧跟、钱大爷开口）
- 句子片段（芳却鼓起勇气、对着虚空高）
- 通用词（医生、保安、老伴、夫妇、老娘、老子）

只返回有效角色名的 JSON 数组，如：["刘天铎", "胡芳", "老李"]"""

        # 分批处理
        batch_size = 50  # 增大批次，减少调用次数
        all_valid_names = set()
        
        for i in range(0, len(char_info_list), batch_size):
            batch = char_info_list[i:i + batch_size]
            # 只提取名字列表，简化输入
            names_in_batch = []
            for item in batch:
                names_in_batch.append(item["name"])
                names_in_batch.extend(item["aliases"])
            
            user_prompt = f"筛选有效角色名：{json.dumps(names_in_batch, ensure_ascii=False)}"
            
            try:
                messages = [
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt)
                ]
                
                response = self.llm.invoke(messages)
                content = response.content.strip()
                
                # 解析 JSON 数组
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()
                
                # 找到 JSON 数组
                start_idx = content.find("[")
                end_idx = content.rfind("]") + 1
                if start_idx >= 0 and end_idx > start_idx:
                    content = content[start_idx:end_idx]
                    result = json.loads(content)
                    if isinstance(result, list):
                        all_valid_names.update(result)
                        
            except Exception as e:
                self._log(f"   ⚠️ LLM 清洗批次 {i//batch_size + 1} 失败: {str(e)}")
                continue
        
        # 清洗角色
        removed_count = 0
        chars_to_remove = []
        
        for char_id, char in list(self.extractor.state.characters.items()):
            # 检查角色名是否有效
            if char.name not in all_valid_names:
                chars_to_remove.append(char_id)
                continue
            
            # 清洗别名 - 只保留在有效名单中的
            valid_aliases = [alias for alias in char.aliases if alias in all_valid_names]
            char.aliases = valid_aliases
        
        # 移除无效角色
        for char_id in chars_to_remove:
            del self.extractor.state.characters[char_id]
            removed_count += 1
        
        # 清洗关系（移除涉及无效角色的关系）
        valid_char_ids = set(self.extractor.state.characters.keys())
        self.extractor.state.relationships = [
            rel for rel in self.extractor.state.relationships
            if rel.from_character in valid_char_ids and rel.to_character in valid_char_ids
        ]
        
        # 重新分类角色
        self.extractor._classify_characters()
        
        return removed_count
    
    def stream_process(self):
        """
        流式处理模式
        
        自动从当前项目加载章节列表。
            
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
        
        task = """从章节提取角色信息：
1. load_chapters 加载
2. extract_all_characters 提取
3. list_characters 查看
4. 分析主要角色
5. analyze_relationships 关系
6. save_results 保存"""
        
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
