"""
🤖 ProjectSummaryAgent 主类

项目概要提取 Agent 的核心实现:
- 从项目 source_content 分析内容
- 提取项目信息和元数据
- 使用 backend/db_tools 更新数据库中的 Project 和 ProjectMeta 表
"""

from typing import Optional, Dict, Any

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from .extractor import ProjectSummaryExtractor, ProjectSummaryState
from .tools import create_agent_tools
from .prompts import AGENT_SYSTEM_PROMPT


class ProjectSummaryAgent:
    """
    项目概要提取 Agent
    
    工作流程:
    1. 通过项目ID加载项目
    2. 分析 source_content 内容
    3. 提取项目信息和元数据
    4. 使用 db_tools 保存到数据库
    
    使用示例:
        agent = ProjectSummaryAgent()
        result = agent.run(project_id="xxx-xxx-xxx")
        print(result["formatted_output"])
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
        streaming: bool = False,
        on_token: Optional[callable] = None,
    ):
        """
        初始化项目概要提取 Agent
        
        Args:
            model: 模型名称（可选）
            llm_config: LLM 配置（可选）
            verbose: 是否输出详细日志
            streaming: 是否启用流式输出
            on_token: 流式输出时的 token 回调函数
        """
        self.verbose = verbose
        self.streaming = streaming
        self.on_token = on_token
        
        # 创建 LLM
        if llm_config:
            if model:
                llm_config.model = model
            if streaming:
                llm_config.streaming = True
            self.llm = llm_config.create_llm()
        elif model:
            config = get_llm_config()
            config.model = model
            if streaming:
                config.streaming = True
            self.llm = config.create_llm()
        else:
            config = get_llm_config()
            if streaming:
                config.streaming = True
            self.llm = config.create_llm()
        
        # 创建提取器
        self.extractor = ProjectSummaryExtractor(
            llm=self.llm,
            streaming=streaming,
            on_token=on_token
        )
        
        # 消息日志
        self.messages: list = []
        
        # Agent（懒加载）
        self._agent = None
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    def _create_agent(self):
        """创建 DeepAgent（懒加载）"""
        if self._agent is not None:
            return
        
        try:
            from deepagents import create_deep_agent
            
            # 创建工具
            tools = create_agent_tools(self)
            
            # 创建 agent
            self._agent = create_deep_agent(
                model=self.llm,
                tools=tools,
                system_prompt=AGENT_SYSTEM_PROMPT,
            )
        except ImportError:
            self._log("[WARN]️ DeepAgent 未安装，将使用直接调用模式")
            self._agent = None
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    @traceable(name="ProjectSummaryAgent.run", run_type="chain")
    def run(self, project_id: str, save_to_db: bool = True, use_tools: bool = False) -> Dict[str, Any]:
        """
        运行项目概要提取流程
        
        这是主要入口，通过项目ID启动分析流程。
        
        Args:
            project_id: 项目的 UUID
            save_to_db: 是否保存到数据库（默认True）
            use_tools: 是否使用 db_tools 工具函数保存（默认False使用直接ORM）
            
        Returns:
            处理结果，包含:
            - success: 是否成功
            - project: 项目信息
            - meta: 元数据
            - formatted_output: 格式化输出
        """
        self._log("\n" + "=" * 60)
        self._log("[QUEUE] 项目概要提取 Agent 启动")
        self._log(f"📌 项目ID: {project_id}")
        self._log("=" * 60)
        
        # 重置状态
        self.extractor.state = ProjectSummaryState()
        self.messages = []
        
        # Step 1: 加载项目（使用 db_tools）
        load_result = self.extractor.load_project(project_id)
        if not load_result.get("success"):
            return {
                "success": False,
                "error": f"加载项目失败: {load_result.get('error')}"
            }
        
        self._log(f"📂 已加载项目，共 {load_result['word_count']} 字")
        
        # Step 2: 提取信息
        self._log("🔍 正在分析内容...")
        extract_result = self.extractor.extract()
        
        if not extract_result.get("success"):
            return {
                "success": False,
                "error": f"分析失败: {extract_result.get('error')}"
            }
        
        self._log("[OK] 分析完成")
        
        # 输出结果摘要
        project = extract_result.get("project", {})
        meta = extract_result.get("meta", {})
        
        self._log(f"   名称: {project.get('name')}")
        self._log(f"   类型: {meta.get('genre')}")
        self._log(f"   基调: {meta.get('tone')}")
        self._log(f"   时代: {meta.get('era')}")
        
        # Step 3: 保存到数据库（使用 db_tools）
        if save_to_db:
            self._log("[SAVE] 正在保存到数据库...")
            
            if use_tools:
                # 使用 db_tools 工具函数
                save_result = self.extractor.save_using_tools()
            else:
                # 使用直接 ORM 操作
                save_result = self.extractor.save_to_database()
            
            if not save_result.get("success"):
                self._log(f"[WARN]️ 保存失败: {save_result.get('error') or save_result.get('errors')}")
            else:
                self._log("[OK] 已保存到数据库")
        
        self._log("\n" + "=" * 60)
        self._log("[OK] 处理完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "project": project,
            "meta": meta,
            "formatted_output": self.extractor.get_formatted_output(),
            "saved": save_to_db and self.extractor.state.is_saved,
        }
    
    @traceable(name="ProjectSummaryAgent.analyze_content", run_type="chain")
    def analyze_content(self, content: str) -> Dict[str, Any]:
        """
        直接分析内容（不从数据库加载）
        
        Args:
            content: 小说/剧本内容
            
        Returns:
            分析结果
        """
        self._log("\n" + "=" * 60)
        self._log("[QUEUE] 项目概要提取 Agent 启动（内容模式）")
        self._log("=" * 60)
        
        # 重置状态
        self.extractor.state = ProjectSummaryState()
        self.messages = []
        
        # Step 1: 加载内容
        load_result = self.extractor.load_content(content)
        if not load_result.get("success"):
            return {
                "success": False,
                "error": f"加载内容失败: {load_result.get('error')}"
            }
        
        self._log(f"📄 已加载内容，共 {load_result['word_count']} 字")
        
        # Step 2: 提取
        self._log("🔍 正在分析内容...")
        extract_result = self.extractor.extract()
        
        if not extract_result.get("success"):
            return {
                "success": False,
                "error": f"分析失败: {extract_result.get('error')}"
            }
        
        self._log("[OK] 分析完成")
        
        self._log("\n" + "=" * 60)
        self._log("[OK] 处理完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "project": extract_result.get("project"),
            "meta": extract_result.get("meta"),
            "formatted_output": self.extractor.get_formatted_output(),
        }
    
    def process_with_agent(self, project_id: str) -> Dict[str, Any]:
        """
        使用 Agent 模式处理（支持更复杂的交互）
        
        Args:
            project_id: 项目ID
            
        Returns:
            处理结果
        """
        from langchain_core.messages import HumanMessage
        
        self._create_agent()
        
        if self._agent is None:
            # 回退到直接调用模式
            return self.run(project_id)
        
        # 重置状态
        self.extractor.state = ProjectSummaryState()
        self.messages = []
        
        # 构建任务描述
        task = f"""请分析项目 {project_id} 的内容，提取项目信息和元数据。

执行步骤:
1. load_project 加载项目
2. extract 提取项目信息和元数据
3. save_to_database 保存到数据库
4. get_formatted_output 获取格式化输出

开始处理。"""
        
        # 调用 Agent
        messages = [HumanMessage(content=task)]
        result = self._agent.invoke({"messages": messages})
        
        return {
            "success": True,
            "state": self.extractor.state.to_dict(),
            "agent_response": result
        }
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_project_info(self) -> Optional[Dict[str, Any]]:
        """获取项目信息"""
        if self.extractor.state.is_extracted:
            return {
                "name": self.extractor.state.name,
                "description": self.extractor.state.description,
            }
        return None
    
    def get_project_meta(self) -> Optional[Dict[str, Any]]:
        """获取元数据"""
        if self.extractor.state.is_extracted:
            return {
                "genre": self.extractor.state.genre,
                "target_audience": self.extractor.state.target_audience,
                "tone": self.extractor.state.tone,
                "era": self.extractor.state.era,
                "world_setting": self.extractor.state.world_setting,
                "synopsis": self.extractor.state.synopsis,
                "themes": self.extractor.state.themes,
            }
        return None
    
    def get_formatted_output(self) -> str:
        """获取格式化输出"""
        return self.extractor.get_formatted_output()
    
    def run_stream(
        self,
        project_id: str,
        save_to_db: bool = True,
    ):
        """
        流式运行项目概要提取流程
        
        使用 Deep Agent 的 stream_mode="messages" 实现 token 级别流式输出。
        
        Args:
            project_id: 项目的 UUID
            save_to_db: 是否保存到数据库（默认True）
            
        Yields:
            Dict 包含:
                - mode="token": {"mode": "token", "content": "..."}
                - mode="log": {"mode": "log", "message": "..."}
                - mode="complete": {"mode": "complete", "result": {...}}
        """
        self._log("\n" + "=" * 60)
        self._log("[QUEUE] 项目概要提取 Agent 启动 (流式模式)")
        self._log(f"📌 项目ID: {project_id}")
        self._log("=" * 60)
        
        yield {"mode": "log", "message": "[QUEUE] 项目概要提取 Agent 启动 (流式模式)"}
        
        # 重置状态
        self.extractor.state = ProjectSummaryState()
        self.messages = []
        
        # Step 1: 加载项目
        yield {"mode": "log", "message": "📂 正在加载项目..."}
        load_result = self.extractor.load_project(project_id)
        if not load_result.get("success"):
            yield {"mode": "error", "error": f"加载项目失败: {load_result.get('error')}"}
            return
        
        yield {"mode": "log", "message": f"📂 已加载项目，共 {load_result['word_count']} 字"}
        
        # Step 2: 流式提取信息
        yield {"mode": "log", "message": "🔍 正在分析内容..."}
        
        # 使用流式 LLM 调用
        if self.streaming and self.on_token:
            # 如果已配置流式，使用回调模式
            extract_result = self.extractor.extract()
            
            if not extract_result.get("success"):
                yield {"mode": "error", "error": f"分析失败: {extract_result.get('error')}"}
                return
        else:
            # 使用直接流式输出
            from langchain_core.messages import HumanMessage, SystemMessage
            from .prompts import EXTRACTION_PROMPT, EXTRACTION_SYSTEM_PROMPT
            
            content = self.extractor.state.content
            prompt = EXTRACTION_PROMPT.format(content=content[:10000])
            
            messages = [
                SystemMessage(content=EXTRACTION_SYSTEM_PROMPT),
                HumanMessage(content=prompt),
            ]
            
            response_text = ""
            for chunk in self.llm.stream(messages):
                if hasattr(chunk, "content") and chunk.content:
                    response_text += chunk.content
                    yield {"mode": "token", "content": chunk.content}
            
            # 解析结果
            self.extractor._parse_extraction_result(response_text)
        
        yield {"mode": "log", "message": "[OK] 分析完成"}
        
        # 获取结果
        project = {
            "name": self.extractor.state.name,
            "description": self.extractor.state.description,
        }
        meta = {
            "genre": self.extractor.state.genre,
            "target_audience": self.extractor.state.target_audience,
            "tone": self.extractor.state.tone,
            "era": self.extractor.state.era,
            "world_setting": self.extractor.state.world_setting,
            "synopsis": self.extractor.state.synopsis,
            "themes": self.extractor.state.themes,
        }
        
        yield {"mode": "log", "message": f"   名称: {project.get('name')}"}
        yield {"mode": "log", "message": f"   类型: {meta.get('genre')}"}
        
        # Step 3: 保存到数据库
        if save_to_db:
            yield {"mode": "log", "message": "[SAVE] 正在保存到数据库..."}
            save_result = self.extractor.save_to_database()
            
            if not save_result.get("success"):
                yield {"mode": "log", "message": f"[WARN]️ 保存失败: {save_result.get('error')}"}
            else:
                yield {"mode": "log", "message": "[OK] 已保存到数据库"}
        
        yield {"mode": "log", "message": "[OK] 处理完成"}
        
        # 返回完整结果
        yield {
            "mode": "complete",
            "result": {
                "success": True,
                "project": project,
                "meta": meta,
                "formatted_output": self.extractor.get_formatted_output(),
                "saved": save_to_db and self.extractor.state.is_saved,
            }
        }


# ============================================================================
# 便捷函数
# ============================================================================

def extract_project_summary(
    project_id: str,
    model: Optional[str] = None,
    save_to_db: bool = True,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    提取项目概要信息（便捷函数）
    
    Args:
        project_id: 项目的 UUID
        model: 模型名称（可选）
        save_to_db: 是否保存到数据库
        verbose: 是否输出日志
        
    Returns:
        提取结果
        
    使用示例:
        result = extract_project_summary("xxx-xxx-xxx")
        print(result["formatted_output"])
    """
    agent = ProjectSummaryAgent(model=model, verbose=verbose)
    return agent.run(project_id, save_to_db=save_to_db)


def analyze_novel_for_project(
    content: str,
    model: Optional[str] = None,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    分析小说内容，提取项目信息（便捷函数）
    
    Args:
        content: 小说/剧本内容
        model: 模型名称（可选）
        verbose: 是否输出日志
        
    Returns:
        分析结果
        
    使用示例:
        result = analyze_novel_for_project(novel_text)
        print(result["meta"]["genre"])
    """
    agent = ProjectSummaryAgent(model=model, verbose=verbose)
    return agent.analyze_content(content)


def extract_project_summary_stream(
    project_id: str,
    model: Optional[str] = None,
    save_to_db: bool = True,
    verbose: bool = False,
    on_token: Optional[callable] = None,
):
    """
    流式提取项目概要信息（便捷函数）
    
    使用 LLM 流式输出实时获取 token。
    
    Args:
        project_id: 项目的 UUID
        model: 模型名称（可选）
        save_to_db: 是否保存到数据库
        verbose: 是否输出日志
        on_token: Token 回调函数
        
    Yields:
        Dict 包含:
            - mode="token": {"mode": "token", "content": "..."}
            - mode="log": {"mode": "log", "message": "..."}
            - mode="complete": {"mode": "complete", "result": {...}}
            
    使用示例:
        for chunk in extract_project_summary_stream("xxx-xxx-xxx"):
            if chunk["mode"] == "token":
                print(chunk["content"], end="", flush=True)
            elif chunk["mode"] == "complete":
                result = chunk["result"]
                print(f"\\n完成: {result['project']['name']}")
    """
    agent = ProjectSummaryAgent(
        model=model,
        verbose=verbose,
        streaming=True,
        on_token=on_token,
    )
    yield from agent.run_stream(project_id, save_to_db=save_to_db)
