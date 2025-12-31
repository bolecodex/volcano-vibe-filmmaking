"""
🤖 HighlightAgent 主类

小说亮点分析 Agent 的核心实现:
- 分析小说/剧本内容
- 生成内容梗概
- 提取剧本亮点
"""

from typing import Optional, Dict, Any

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.domain.highlight import HighlightState
from .extractor import HighlightExtractor
from .tools import create_agent_tools
from .prompts import AGENT_SYSTEM_PROMPT


class HighlightAgent:
    """
    小说亮点分析 Agent
    
    工作流程:
    1. 加载小说/剧本内容
    2. 分析内容生成梗概
    3. 提取精彩亮点
    4. 输出格式化结果
    
    使用示例:
        agent = HighlightAgent()
        result = agent.analyze_content(novel_content)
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
        初始化亮点分析 Agent
        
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
        
        # 创建 LLM（启用流式输出时设置 streaming=True）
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
        
        # 创建亮点提取器并设置 LLM 和流式输出
        self.extractor = HighlightExtractor(
            llm=self.llm,
            streaming=streaming,
            on_token=on_token
        )
        
        # 消息日志
        self.messages: list = []
        
        # 创建 Agent（可选，用于复杂交互场景）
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
            self._log("⚠️ DeepAgent 未安装，将使用直接调用模式")
            self._agent = None
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    @traceable(name="HighlightAgent.analyze_content", run_type="chain")
    def analyze_content(self, content: str) -> Dict[str, Any]:
        """
        分析小说/剧本内容，生成梗概和亮点
        
        这是最常用的接口，一次性完成所有分析。
        
        Args:
            content: 小说/剧本文本内容
            
        Returns:
            分析结果，包含:
            - success: 是否成功
            - analysis: 分析结果对象
            - formatted_output: 格式化的输出文本
        """
        self._log("\n" + "=" * 60)
        self._log("🌟 小说亮点分析 Agent 启动")
        self._log("=" * 60)
        
        # 重置状态
        self.extractor.state = HighlightState()
        self.messages = []
        
        # Step 1: 加载内容
        load_result = self.extractor.load_content(content)
        if not load_result.get("success"):
            return {
                "success": False,
                "error": f"加载内容失败: {load_result.get('error')}"
            }
        
        self._log(f"📄 已加载内容，共 {load_result['word_count']} 字")
        
        # Step 2: 分析
        self._log("🔍 正在分析内容...")
        analysis_result = self.extractor.analyze()
        
        if not analysis_result.get("success"):
            return {
                "success": False,
                "error": f"分析失败: {analysis_result.get('error')}"
            }
        
        self._log("✅ 分析完成")
        
        # 输出结果摘要
        analysis = analysis_result.get("analysis", {})
        synopsis = analysis.get("synopsis", {})
        highlights = analysis.get("highlights", [])
        
        self._log(f"   标题: {synopsis.get('title')}")
        self._log(f"   类型: {synopsis.get('genre')}")
        self._log(f"   亮点数: {len(highlights)}")
        
        for h in highlights:
            self._log(f"   亮点{h.get('index')}: {h.get('title')}")
        
        self._log("\n" + "=" * 60)
        self._log("✅ 分析完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "analysis": analysis,
            "formatted_output": analysis_result.get("formatted_output", ""),
        }
    
    @traceable(name="HighlightAgent.analyze_file", run_type="chain")
    def analyze_file(self, file_path: str) -> Dict[str, Any]:
        """
        分析文件内容
        
        Args:
            file_path: 文件路径
            
        Returns:
            分析结果
        """
        self._log("\n" + "=" * 60)
        self._log("🌟 小说亮点分析 Agent 启动")
        self._log("=" * 60)
        
        # 重置状态
        self.extractor.state = HighlightState()
        self.messages = []
        
        # Step 1: 加载文件
        load_result = self.extractor.load_file(file_path)
        if not load_result.get("success"):
            return {
                "success": False,
                "error": f"加载文件失败: {load_result.get('error')}"
            }
        
        self._log(f"📂 已加载文件: {file_path}")
        self._log(f"   共 {load_result['word_count']} 字")
        
        # Step 2: 分析
        self._log("🔍 正在分析内容...")
        analysis_result = self.extractor.analyze()
        
        if not analysis_result.get("success"):
            return {
                "success": False,
                "error": f"分析失败: {analysis_result.get('error')}"
            }
        
        self._log("✅ 分析完成")
        
        self._log("\n" + "=" * 60)
        self._log("✅ 分析完成")
        self._log("=" * 60)
        
        return {
            "success": True,
            "analysis": analysis_result.get("analysis"),
            "formatted_output": analysis_result.get("formatted_output", ""),
        }
    
    def process_with_agent(self, content: str) -> Dict[str, Any]:
        """
        使用 Agent 模式处理（支持更复杂的交互）
        
        Args:
            content: 小说/剧本内容
            
        Returns:
            处理结果
        """
        from langchain_core.messages import HumanMessage
        
        self._create_agent()
        
        if self._agent is None:
            # 回退到直接调用模式
            return self.analyze_content(content)
        
        # 重置状态
        self.extractor.state = HighlightState()
        self.messages = []
        
        # 构建任务描述
        task = f"""请分析以下小说/剧本内容，生成内容梗概和剧本亮点。

内容如下：
{content[:8000]}{'...' if len(content) > 8000 else ''}

执行步骤:
1. load_content 加载内容
2. analyze 分析生成梗概和亮点
3. get_formatted_output 获取格式化输出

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
    
    def get_synopsis(self) -> Optional[Dict[str, Any]]:
        """获取内容梗概"""
        if self.extractor.state.analysis:
            return self.extractor.state.analysis.synopsis.to_dict()
        return None
    
    def get_highlights(self) -> list:
        """获取亮点列表"""
        if self.extractor.state.analysis:
            return [h.to_dict() for h in self.extractor.state.analysis.highlights]
        return []
    
    def get_formatted_output(self) -> str:
        """获取格式化输出"""
        return self.extractor.get_formatted_output()
    
    def save_result(self, output_path: str) -> Dict[str, Any]:
        """保存结果到文件"""
        return self.extractor.save_result(output_path)


# ============================================================================
# 便捷函数
# ============================================================================

def analyze_novel_highlights(
    content: str,
    model: Optional[str] = None,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    分析小说内容，提取梗概和亮点（便捷函数）
    
    Args:
        content: 小说/剧本内容
        model: 模型名称（可选）
        verbose: 是否输出日志
        
    Returns:
        分析结果
        
    使用示例:
        result = analyze_novel_highlights(novel_text)
        print(result["formatted_output"])
    """
    agent = HighlightAgent(model=model, verbose=verbose)
    return agent.analyze_content(content)

