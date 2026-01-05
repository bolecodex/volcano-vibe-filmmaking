"""
🚀 LangGraph 并发章节提取器

使用 LangGraph 的 @task + @entrypoint 实现章节的并发提取。
设计为 DeepAgent 的工具，内部并发执行，返回聚合结果。

特点：
- 50 并发执行章节提取
- 使用 LangGraph Functional API
- 自动聚合结果返回给 DeepAgent
"""

import json
import re
from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass

from langchain_core.messages import HumanMessage

from core.domain import ChapterCharacter
from .prompts import CHAPTER_EXTRACT_PROMPT


@dataclass
class ChapterExtractionResult:
    """单个章节的提取结果"""
    chapter_index: int
    success: bool
    characters: List[ChapterCharacter]
    error: Optional[str] = None
    
    def to_dict(self) -> dict:
        return {
            "chapter_index": self.chapter_index,
            "success": self.success,
            "characters_count": len(self.characters),
            "characters": [c.to_dict() for c in self.characters],
            "error": self.error
        }


class LangGraphConcurrentExtractor:
    """
    LangGraph 并发章节提取器
    
    使用 LangGraph Functional API 实现真正的并发执行。
    作为 DeepAgent 的工具使用。
    """
    
    def __init__(
        self,
        llm: Any,
        max_concurrency: int = 50,
        max_content_chars: int = 8000,
        verbose: bool = True
    ):
        """
        初始化并发提取器
        
        Args:
            llm: LLM 实例
            max_concurrency: 最大并发数（默认 50）
            max_content_chars: 章节内容最大字符数
            verbose: 是否输出日志
        """
        self.llm = llm
        self.max_concurrency = max_concurrency
        self.max_content_chars = max_content_chars
        self.verbose = verbose
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
    
    def _truncate_content(self, content: str) -> str:
        """截断过长内容"""
        if len(content) <= self.max_content_chars:
            return content
        half = self.max_content_chars // 2
        return content[:half] + "\n\n... [内容过长已截断] ...\n\n" + content[-half:]
    
    def _parse_json_response(self, response: str) -> Any:
        """解析 LLM 返回的 JSON"""
        content = response.strip()
        
        # 提取 JSON 块
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.split("```")[1].split("```")[0].strip()
        
        # 尝试找到 JSON 数组或对象
        start_bracket = content.find('[')
        start_brace = content.find('{')
        
        if start_bracket >= 0 and (start_brace < 0 or start_bracket < start_brace):
            end = content.rfind(']') + 1
            content = content[start_bracket:end]
        elif start_brace >= 0:
            end = content.rfind('}') + 1
            content = content[start_brace:end]
        
        return json.loads(content)
    
    def _extract_single_chapter_sync(
        self, 
        chapter_index: int, 
        content: str
    ) -> ChapterExtractionResult:
        """
        同步提取单个章节（供 LangGraph task 调用）
        
        Args:
            chapter_index: 章节索引
            content: 章节内容
            
        Returns:
            提取结果
        """
        try:
            # 截断过长内容
            truncated = self._truncate_content(content)
            
            # 构建 prompt
            prompt = CHAPTER_EXTRACT_PROMPT.format(chapter_content=truncated)
            
            # 调用 LLM
            response = self.llm.invoke([HumanMessage(content=prompt)])
            
            # 解析结果
            characters_data = self._parse_json_response(response.content)
            
            if not isinstance(characters_data, list):
                characters_data = [characters_data]
            
            # 转换为 ChapterCharacter 对象
            characters = []
            for char_data in characters_data:
                if char_data.get("name"):
                    characters.append(ChapterCharacter.from_dict(char_data))
            
            return ChapterExtractionResult(
                chapter_index=chapter_index,
                success=True,
                characters=characters
            )
            
        except Exception as e:
            return ChapterExtractionResult(
                chapter_index=chapter_index,
                success=False,
                characters=[],
                error=str(e)
            )
    
    def extract_all_concurrent(
        self, 
        chapters: List[Tuple[int, str]]
    ) -> Dict[str, Any]:
        """
        并发提取所有章节（使用 LangGraph）
        
        Args:
            chapters: [(章节索引, 章节内容), ...]
            
        Returns:
            {
                "success": bool,
                "total_chapters": int,
                "success_count": int,
                "failed_count": int,
                "total_characters": int,
                "results": List[dict],
                "all_characters": List[ChapterCharacter]
            }
        """
        from langgraph.func import entrypoint, task
        from langgraph.checkpoint.memory import InMemorySaver
        import uuid
        
        self._log(f"\n🚀 LangGraph 并发提取启动")
        self._log(f"   章节数: {len(chapters)}")
        self._log(f"   并发数: {self.max_concurrency}")
        
        # 保存 self 引用供 task 使用
        extractor = self
        
        # 定义 LangGraph task
        @task
        def extract_chapter_task(chapter_data: dict) -> dict:
            """单个章节提取任务"""
            chapter_index = chapter_data["index"]
            content = chapter_data["content"]
            result = extractor._extract_single_chapter_sync(chapter_index, content)
            return result.to_dict()
        
        # 创建 checkpointer
        checkpointer = InMemorySaver()
        
        # 定义 entrypoint
        @entrypoint(checkpointer=checkpointer)
        def concurrent_extraction_workflow(chapters_data: List[dict]) -> dict:
            """并发提取工作流"""
            # 创建所有任务的 futures
            futures = [
                extract_chapter_task(ch) 
                for ch in chapters_data
            ]
            
            # 等待所有结果
            results = [f.result() for f in futures]
            
            return {"results": results}
        
        # 准备输入数据
        chapters_data = [
            {"index": idx, "content": content}
            for idx, content in chapters
        ]
        
        # 执行工作流
        config = {
            "configurable": {
                "thread_id": str(uuid.uuid4()),
                "max_concurrency": self.max_concurrency
            }
        }
        
        try:
            workflow_result = concurrent_extraction_workflow.invoke(
                chapters_data, 
                config
            )
            
            results = workflow_result["results"]
            
            # 统计结果
            success_count = sum(1 for r in results if r["success"])
            failed_count = len(results) - success_count
            
            # 收集所有角色
            all_characters = []
            for r in results:
                if r["success"]:
                    for char_dict in r["characters"]:
                        all_characters.append(ChapterCharacter.from_dict(char_dict))
            
            # 按章节索引排序结果
            results.sort(key=lambda x: x["chapter_index"])
            
            self._log(f"\n✅ 并发提取完成:")
            self._log(f"   成功: {success_count}/{len(chapters)} 章")
            self._log(f"   失败: {failed_count} 章")
            self._log(f"   总角色: {len(all_characters)} 个")
            
            return {
                "success": True,
                "total_chapters": len(chapters),
                "success_count": success_count,
                "failed_count": failed_count,
                "total_characters": len(all_characters),
                "results": results,
                "all_characters": all_characters
            }
            
        except Exception as e:
            self._log(f"\n❌ 并发提取失败: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "total_chapters": len(chapters),
                "success_count": 0,
                "failed_count": len(chapters),
                "total_characters": 0,
                "results": [],
                "all_characters": []
            }
    
    def extract_all_concurrent_threadpool(
        self, 
        chapters: List[Tuple[int, str]]
    ) -> Dict[str, Any]:
        """
        并发提取所有章节（使用 ThreadPoolExecutor 备选方案）
        
        当 LangGraph Functional API 不可用时使用此方法。
        
        Args:
            chapters: [(章节索引, 章节内容), ...]
            
        Returns:
            提取结果
        """
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        self._log(f"\n🚀 ThreadPool 并发提取启动")
        self._log(f"   章节数: {len(chapters)}")
        self._log(f"   并发数: {self.max_concurrency}")
        
        results = []
        all_characters = []
        
        with ThreadPoolExecutor(max_workers=self.max_concurrency) as executor:
            # 提交所有任务
            future_to_chapter = {
                executor.submit(
                    self._extract_single_chapter_sync, 
                    idx, 
                    content
                ): idx
                for idx, content in chapters
            }
            
            # 收集结果
            for future in as_completed(future_to_chapter):
                chapter_index = future_to_chapter[future]
                try:
                    result = future.result()
                    results.append(result)
                    
                    if result.success:
                        all_characters.extend(result.characters)
                        self._log(f"   ✅ 章节 {chapter_index}: "
                                 f"{len(result.characters)} 个角色")
                    else:
                        self._log(f"   ❌ 章节 {chapter_index}: {result.error}")
                        
                except Exception as e:
                    self._log(f"   ❌ 章节 {chapter_index}: 执行异常 {str(e)}")
                    results.append(ChapterExtractionResult(
                        chapter_index=chapter_index,
                        success=False,
                        characters=[],
                        error=str(e)
                    ))
        
        # 按章节索引排序
        results.sort(key=lambda x: x.chapter_index)
        
        success_count = sum(1 for r in results if r.success)
        failed_count = len(results) - success_count
        
        self._log(f"\n✅ ThreadPool 并发提取完成:")
        self._log(f"   成功: {success_count}/{len(chapters)} 章")
        self._log(f"   失败: {failed_count} 章")
        self._log(f"   总角色: {len(all_characters)} 个")
        
        return {
            "success": True,
            "total_chapters": len(chapters),
            "success_count": success_count,
            "failed_count": failed_count,
            "total_characters": len(all_characters),
            "results": [r.to_dict() for r in results],
            "all_characters": all_characters
        }


def create_concurrent_extraction_tool(agent: "CharacterAgent"):
    """
    创建并发提取工具（供 DeepAgent 使用）
    
    Args:
        agent: CharacterAgent 实例
        
    Returns:
        LangChain tool
    """
    from langchain_core.tools import tool
    
    @tool
    def extract_chapters_concurrent(max_concurrency: int = 50) -> str:
        """
        🚀 并发提取所有章节的角色信息（LangGraph 驱动）
        
        使用 LangGraph 实现真正的并发执行，大幅提升提取速度。
        默认 50 并发，可根据 API 限制调整。
        
        **重要**: 这是推荐的章节提取方法，比串行快 10-20 倍。
        
        Args:
            max_concurrency: 最大并发数（默认 50，建议不超过 100）
            
        Returns:
            提取结果摘要（JSON格式），包含所有章节的角色信息
        """
        agent._log(f"\n🚀 启动 LangGraph 并发提取 (并发数: {max_concurrency})")
        
        # 确保章节已加载
        if not agent.extractor.state.chapters_dir:
            try:
                agent.extractor.load_chapters_from_project()
            except Exception as e:
                return json.dumps({
                    "success": False,
                    "error": f"加载章节失败: {str(e)}"
                }, ensure_ascii=False)
        
        # 读取所有章节
        chapters = agent.extractor.read_all_chapters()
        if not chapters:
            return json.dumps({
                "success": False,
                "error": "没有章节可处理"
            }, ensure_ascii=False)
        
        # 创建并发提取器
        concurrent_extractor = LangGraphConcurrentExtractor(
            llm=agent.llm,
            max_concurrency=max_concurrency,
            verbose=agent.verbose
        )
        
        # 尝试使用 LangGraph，失败则回退到 ThreadPool
        try:
            result = concurrent_extractor.extract_all_concurrent(chapters)
        except ImportError as e:
            agent._log(f"⚠️ LangGraph Functional API 不可用，使用 ThreadPool: {e}")
            result = concurrent_extractor.extract_all_concurrent_threadpool(chapters)
        except Exception as e:
            agent._log(f"⚠️ LangGraph 执行失败，回退到 ThreadPool: {e}")
            result = concurrent_extractor.extract_all_concurrent_threadpool(chapters)
        
        if not result["success"]:
            return json.dumps(result, ensure_ascii=False, indent=2)
        
        # 将提取的角色合并到全局状态
        agent._log("\n📥 聚合角色到全局状态...")
        
        for chapter_result in result["results"]:
            if chapter_result["success"]:
                chapter_index = chapter_result["chapter_index"]
                characters = [
                    ChapterCharacter.from_dict(c) 
                    for c in chapter_result["characters"]
                ]
                
                # 合并到全局角色库
                merge_result = agent.extractor._merge_chapter_characters(
                    chapter_index, 
                    characters
                )
                
                agent.extractor.state.processed_chapters += 1
        
        # 生成摘要
        summary = {
            "success": True,
            "mode": "concurrent",
            "max_concurrency": max_concurrency,
            "total_chapters": result["total_chapters"],
            "success_chapters": result["success_count"],
            "failed_chapters": result["failed_count"],
            "extracted_characters": result["total_characters"],
            "merged_characters": len(agent.extractor.state.characters),
            "message": f"并发提取完成！{result['success_count']}/{result['total_chapters']} 章成功，"
                      f"共提取 {result['total_characters']} 个角色，"
                      f"合并后 {len(agent.extractor.state.characters)} 个独立角色"
        }
        
        agent._log(f"\n✅ {summary['message']}")
        
        return json.dumps(summary, ensure_ascii=False, indent=2)
    
    return extract_chapters_concurrent

