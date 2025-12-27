"""
🔄 SummaryAgent - LangGraph 图并发实现

使用 LangGraph 的 Send API 实现真正的图并发章节概要提取：
- 并发生成所有章节概要
- 分层聚合生成全书总概要
- 支持流式输出
"""

import json
import operator
from pathlib import Path
from typing import Optional, Dict, Any, List, Annotated, TypedDict
from dataclasses import dataclass, field

from langsmith import traceable
from langgraph.graph import StateGraph, START, END
from langgraph.types import Send

from core.config import LLMConfig, get_llm_config
from core.state import OutputManager, ArtifactType
from core.domain import ChapterSummary, OverallSummary, SummaryState
from .prompts import CHAPTER_SUMMARY_PROMPT, OVERALL_SUMMARY_PROMPT


# ============================================================================
# 状态定义
# ============================================================================

class ChapterTask(TypedDict):
    """单个章节任务"""
    chapter_index: int
    content: str


class ChapterResult(TypedDict):
    """章节处理结果"""
    chapter_index: int
    success: bool
    summary: Optional[Dict[str, Any]]
    error: Optional[str]


class GraphState(TypedDict):
    """图状态"""
    # 输入
    chapters_dir: str
    chapter_count: int
    
    # 章节内容 (加载后填充)
    chapters: List[tuple]  # [(index, content), ...]
    
    # 章节概要结果 (使用 operator.add 聚合)
    chapter_results: Annotated[List[ChapterResult], operator.add]
    
    # 总概要
    overall_summary: Optional[Dict[str, Any]]
    
    # 输出文件
    output_file: Optional[str]
    
    # 错误
    errors: List[str]


# ============================================================================
# LangGraph 图并发 Agent
# ============================================================================

class SummaryGraphAgent:
    """
    章节概要分析 - LangGraph 图并发实现
    
    工作流程:
    1. load_chapters: 加载所有章节
    2. continue_to_chapters: 为每个章节创建并发任务 (Send)
    3. summarize_chapter: 并发处理每个章节 (图并发)
    4. aggregate_summaries: 聚合所有章节概要
    5. generate_overall: 生成全书总概要
    6. save_results: 保存结果
    
    使用示例:
        agent = SummaryGraphAgent(work_dir="/path/to/project")
        result = agent.run()
    """
    
    def __init__(
        self,
        output_manager: Optional[OutputManager] = None,
        work_dir: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True
    ):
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
            self.llm_config = llm_config
        elif model:
            config = get_llm_config()
            config.model = model
            self.llm = config.create_llm()
            self.llm_config = config
        else:
            self.llm_config = get_llm_config()
            self.llm = self.llm_config.create_llm()
        
        # 消息日志
        self.messages: list = []
        
        # 构建图
        self.graph = self._build_graph()
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    # ========================================================================
    # 图节点
    # ========================================================================
    
    def _load_chapters(self, state: GraphState) -> Dict[str, Any]:
        """节点: 加载章节"""
        self._log("\n📂 加载章节...")
        
        chapters_dir = self.output_manager.root_dir / "phase1_analysis" / "chapters"
        
        if not chapters_dir.exists():
            return {
                "errors": [f"章节目录不存在: {chapters_dir}"]
            }
        
        # 读取所有章节 - 支持 .txt 和 .md 两种格式
        chapters = []
        import re
        chapter_files = sorted(chapters_dir.glob("chapter_*.txt"))
        if not chapter_files:
            chapter_files = sorted(chapters_dir.glob("chapter_*.md"))
        for chapter_file in chapter_files:
            match = re.search(r'chapter_(\d+)\.(txt|md)', chapter_file.name)
            if match:
                index = int(match.group(1))
                with open(chapter_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                chapters.append((index, content))
        
        self._log(f"✅ 加载了 {len(chapters)} 个章节")
        
        return {
            "chapters_dir": str(chapters_dir),
            "chapter_count": len(chapters),
            "chapters": chapters,
            "chapter_results": [],
            "errors": []
        }
    
    def _continue_to_chapters(self, state: GraphState) -> List[Send]:
        """条件边: 为每个章节创建并发任务"""
        chapters = state.get("chapters", [])
        
        if not chapters:
            return []
        
        self._log(f"\n🚀 创建 {len(chapters)} 个并发任务...")
        
        # 为每个章节创建 Send 任务
        return [
            Send("summarize_chapter", {
                "chapter_index": index,
                "content": content,
                "state": state
            })
            for index, content in chapters
        ]
    
    def _summarize_chapter(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """节点: 处理单个章节 (并发执行)"""
        chapter_index = task["chapter_index"]
        content = task["content"]
        
        try:
            # 截断过长内容
            max_chars = 8000
            if len(content) > max_chars:
                half = max_chars // 2
                content = content[:half] + "\n\n... [内容过长已截断] ...\n\n" + content[-half:]
            
            # 调用 LLM
            prompt = CHAPTER_SUMMARY_PROMPT.format(chapter_content=content)
            
            from langchain_core.messages import HumanMessage
            response = self.llm.invoke([HumanMessage(content=prompt)])
            
            # 解析 JSON
            data = self._parse_json_response(response.content)
            
            result = ChapterResult(
                chapter_index=chapter_index,
                success=True,
                summary={
                    "chapter_index": chapter_index,
                    "title": data.get("title", f"第{chapter_index + 1}章"),
                    "summary": data.get("summary", ""),
                    "key_events": data.get("key_events", []),
                    "characters_involved": data.get("characters_involved", []),
                    "location": data.get("location", ""),
                    "time_period": data.get("time_period", ""),
                    "mood": data.get("mood", ""),
                    "word_count": len(content),
                },
                error=None
            )
            
            if self.verbose:
                print(f"  ✅ 章节 {chapter_index + 1} 完成")
            
            return {"chapter_results": [result]}
            
        except Exception as e:
            if self.verbose:
                print(f"  ❌ 章节 {chapter_index + 1} 失败: {str(e)}")
            
            return {
                "chapter_results": [ChapterResult(
                    chapter_index=chapter_index,
                    success=False,
                    summary=None,
                    error=str(e)
                )]
            }
    
    def _aggregate_summaries(self, state: GraphState) -> Dict[str, Any]:
        """节点: 聚合所有章节概要"""
        self._log("\n📊 聚合章节概要...")
        
        results = state.get("chapter_results", [])
        
        success_count = sum(1 for r in results if r["success"])
        fail_count = len(results) - success_count
        
        self._log(f"  成功: {success_count}, 失败: {fail_count}")
        
        # 收集错误
        errors = [r["error"] for r in results if r["error"]]
        
        return {
            "errors": state.get("errors", []) + errors
        }
    
    def _generate_overall(self, state: GraphState) -> Dict[str, Any]:
        """节点: 生成全书总概要"""
        self._log("\n📝 生成全书总概要...")
        
        results = state.get("chapter_results", [])
        
        # 按章节顺序排序
        sorted_results = sorted(
            [r for r in results if r["success"]],
            key=lambda x: x["chapter_index"]
        )
        
        if not sorted_results:
            return {"overall_summary": None}
        
        # 构建概要文本
        summaries_text = "\n\n".join([
            f"第{r['summary']['chapter_index'] + 1}章 {r['summary']['title']}:\n{r['summary']['summary']}"
            for r in sorted_results
        ])
        
        # 如果章节太多，使用分层聚合
        if len(sorted_results) > 20:
            self._log("  使用分层聚合策略...")
            summaries_text = self._hierarchical_aggregate(sorted_results)
        
        prompt = OVERALL_SUMMARY_PROMPT.format(summaries_content=f"章节概要列表:\n\n{summaries_text}")
        
        try:
            from langchain_core.messages import HumanMessage
            response = self.llm.invoke([HumanMessage(content=prompt)])
            data = self._parse_json_response(response.content)
            
            # 计算总字数
            total_words = sum(
                r["summary"]["word_count"] 
                for r in sorted_results 
                if r["summary"]
            )
            
            overall = {
                "title": data.get("title", "未命名小说"),
                "genre": data.get("genre", "未知"),
                "summary": data.get("summary", ""),
                "main_plot": data.get("main_plot", ""),
                "turning_points": data.get("turning_points", []),
                "climax": data.get("climax", ""),
                "ending": data.get("ending", ""),
                "themes": data.get("themes", []),
                "total_chapters": len(sorted_results),
                "total_words": total_words,
            }
            
            self._log(f"✅ 总概要生成完成")
            self._log(f"  标题: {overall['title']}")
            self._log(f"  类型: {overall['genre']}")
            
            return {"overall_summary": overall}
            
        except Exception as e:
            self._log(f"❌ 总概要生成失败: {str(e)}")
            return {
                "overall_summary": None,
                "errors": state.get("errors", []) + [f"总概要生成失败: {str(e)}"]
            }
    
    def _hierarchical_aggregate(self, sorted_results: List[ChapterResult]) -> str:
        """分层聚合 - 每10章生成一个段落概要"""
        section_summaries = []
        
        for i in range(0, len(sorted_results), 10):
            section = sorted_results[i:i+10]
            section_text = "\n".join([
                f"第{r['summary']['chapter_index'] + 1}章: {r['summary']['summary'][:100]}..."
                for r in section
            ])
            section_summaries.append(
                f"第{i+1}-{min(i+10, len(sorted_results))}章:\n{section_text}"
            )
        
        return "\n\n".join(section_summaries)
    
    def _save_results(self, state: GraphState) -> Dict[str, Any]:
        """节点: 保存结果"""
        self._log("\n💾 保存结果...")
        
        results = state.get("chapter_results", [])
        
        # 构建输出数据
        output_data = {
            "chapters_dir": state.get("chapters_dir"),
            "chapter_count": state.get("chapter_count"),
            "processed_chapters": sum(1 for r in results if r["success"]),
            "chapter_summaries": {
                str(r["chapter_index"]): r["summary"]
                for r in results if r["success"]
            },
            "overall_summary": state.get("overall_summary"),
            "errors": state.get("errors", []),
        }
        
        # 使用 OutputManager 统一保存
        artifact = self.output_manager.save_artifact(
            artifact_type=ArtifactType.STORYLINES,
            data=output_data,
            agent_name="summary_agent",
            metadata={
                "chapter_count": state.get("chapter_count"),
                "processed_chapters": sum(1 for r in results if r["success"])
            }
        )
        
        output_file = self.output_manager.root_dir / artifact.filepath
        self._log(f"✅ 结果已保存到: {output_file}")
        
        return {"output_file": str(output_file)}
    
    # ========================================================================
    # 辅助方法
    # ========================================================================
    
    def _parse_json_response(self, response: str) -> Dict[str, Any]:
        """解析 LLM 返回的 JSON"""
        import re
        
        if response is None:
            return {}
        
        content = str(response).strip()
        if not content:
            return {}
        
        try:
            # 提取 JSON 块
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            # 找到 JSON 对象
            start_brace = content.find('{')
            if start_brace >= 0:
                end = content.rfind('}') + 1
                if end > start_brace:
                    content = content[start_brace:end]
            
            return json.loads(content)
            
        except (json.JSONDecodeError, IndexError, ValueError) as e:
            # 尝试修复常见错误
            try:
                fixed = re.sub(r',(\s*[}\]])', r'\1', content)
                return json.loads(fixed)
            except Exception:
                raise ValueError(f"JSON 解析失败: {str(e)}")
    
    # ========================================================================
    # 构建图
    # ========================================================================
    
    def _build_graph(self) -> StateGraph:
        """构建 LangGraph 图"""
        
        # 创建图
        graph = StateGraph(GraphState)
        
        # 添加节点
        graph.add_node("load_chapters", self._load_chapters)
        graph.add_node("summarize_chapter", self._summarize_chapter)
        graph.add_node("aggregate_summaries", self._aggregate_summaries)
        graph.add_node("generate_overall", self._generate_overall)
        graph.add_node("save_results", self._save_results)
        
        # 添加边
        graph.add_edge(START, "load_chapters")
        
        # 条件边: 为每个章节创建并发任务
        graph.add_conditional_edges(
            "load_chapters",
            self._continue_to_chapters,
            ["summarize_chapter"]
        )
        
        # 所有章节处理完成后聚合
        graph.add_edge("summarize_chapter", "aggregate_summaries")
        
        # 聚合后生成总概要
        graph.add_edge("aggregate_summaries", "generate_overall")
        
        # 生成总概要后保存
        graph.add_edge("generate_overall", "save_results")
        
        # 保存后结束
        graph.add_edge("save_results", END)
        
        return graph.compile()
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    @traceable(name="SummaryGraphAgent.run", run_type="chain")
    def run(self) -> Dict[str, Any]:
        """
        运行图并发处理
        
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("📝 章节概要分析 - LangGraph 图并发模式")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"
            }
        
        # 初始状态
        initial_state = GraphState(
            chapters_dir="",
            chapter_count=0,
            chapters=[],
            chapter_results=[],
            overall_summary=None,
            output_file=None,
            errors=[]
        )
        
        # 运行图
        result = self.graph.invoke(initial_state)
        
        self._log("\n" + "=" * 60)
        self._log("✅ 处理完成")
        self._log("=" * 60)
        
        # 统计
        chapter_results = result.get("chapter_results", [])
        success_count = sum(1 for r in chapter_results if r["success"])
        
        return {
            "success": True,
            "chapter_count": result.get("chapter_count", 0),
            "processed": success_count,
            "failed": len(chapter_results) - success_count,
            "overall_summary": result.get("overall_summary"),
            "output_file": result.get("output_file"),
            "errors": result.get("errors", [])
        }
    
    def stream(self):
        """
        流式运行
        
        Yields:
            处理过程中的状态更新
        """
        if not self.output_manager.is_initialized:
            yield {"error": "项目未初始化"}
            return
        
        initial_state = GraphState(
            chapters_dir="",
            chapter_count=0,
            chapters=[],
            chapter_results=[],
            overall_summary=None,
            output_file=None,
            errors=[]
        )
        
        for chunk in self.graph.stream(initial_state, stream_mode="updates"):
            yield chunk
    
    def get_graph_image(self) -> bytes:
        """获取图的可视化图片"""
        return self.graph.get_graph().draw_mermaid_png()
    
    def print_graph(self):
        """打印图结构"""
        print(self.graph.get_graph().draw_mermaid())
