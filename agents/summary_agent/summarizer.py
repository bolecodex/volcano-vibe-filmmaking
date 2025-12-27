"""
🔍 概要生成器

核心概要生成逻辑：
- 使用 LLM 从章节内容生成概要
- 并发处理多个章节
- 分层聚合生成总概要
"""

import re
import json
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

from langsmith import traceable
from langchain_core.messages import HumanMessage, SystemMessage

from core.state import OutputManager, ArtifactType
from core.domain import (
    ChapterSummary,
    OverallSummary,
    SectionSummary,
    SummaryState,
)
from .prompts import (
    CHAPTER_SUMMARY_PROMPT,
    SECTION_SUMMARY_PROMPT,
    OVERALL_SUMMARY_PROMPT,
    KEY_ELEMENTS_PROMPT,
)


class Summarizer:
    """概要生成器"""
    
    def __init__(self, output_manager: OutputManager, llm: Any = None):
        """
        初始化概要生成器
        
        Args:
            output_manager: 统一输出管理器
            llm: LLM 实例
        """
        self.output_manager = output_manager
        self.llm = llm
        self.state = SummaryState()
        
        # 配置
        self.max_chapter_chars = 8000  # 章节内容最大字符数
        self.chapters_per_section = 10  # 每个段落包含的章节数
        self.max_direct_chapters = 20   # 直接聚合的最大章节数
    
    def set_llm(self, llm: Any):
        """设置 LLM 实例"""
        self.llm = llm
    
    def _ensure_llm(self):
        """确保 LLM 已设置"""
        if self.llm is None:
            raise ValueError("LLM 未设置，请先调用 set_llm()")
    
    # ========================================================================
    # 章节加载
    # ========================================================================
    
    def load_chapters_from_project(self) -> Dict[str, Any]:
        """从当前项目加载章节目录"""
        chapters_dir = self.output_manager.root_dir / "phase1_analysis" / "chapters"
        
        if not chapters_dir.exists():
            raise ValueError(f"章节目录不存在: {chapters_dir}")
        
        return self.load_chapters_dir(str(chapters_dir))
    
    def load_chapters_dir(self, chapters_dir: str) -> Dict[str, Any]:
        """加载章节目录"""
        path = Path(chapters_dir)
        if not path.exists():
            raise ValueError(f"目录不存在: {chapters_dir}")
        
        # 支持 .txt 和 .md 两种格式
        chapter_files = sorted(path.glob("chapter_*.txt"))
        if not chapter_files:
            chapter_files = sorted(path.glob("chapter_*.md"))
        if not chapter_files:
            raise ValueError(f"未找到章节文件: {chapters_dir}")
        
        self.state.chapters_dir = str(path)
        self.state.chapter_count = len(chapter_files)
        
        return {
            "chapters_dir": str(path),
            "chapter_count": len(chapter_files),
        }
    
    def read_chapter(self, chapter_index: int) -> Optional[str]:
        """读取单个章节内容"""
        if not self.state.chapters_dir:
            return None
        
        # 支持 .txt 和 .md 两种格式
        chapter_file = Path(self.state.chapters_dir) / f"chapter_{chapter_index:03d}.txt"
        if not chapter_file.exists():
            chapter_file = Path(self.state.chapters_dir) / f"chapter_{chapter_index:03d}.md"
        if not chapter_file.exists():
            return None
        
        with open(chapter_file, 'r', encoding='utf-8') as f:
            return f.read()
    
    def read_all_chapters(self) -> List[Tuple[int, str]]:
        """读取所有章节"""
        if not self.state.chapters_dir:
            return []
        
        chapters = []
        path = Path(self.state.chapters_dir)
        
        # 支持 .txt 和 .md 两种格式
        chapter_files = sorted(path.glob("chapter_*.txt"))
        if not chapter_files:
            chapter_files = sorted(path.glob("chapter_*.md"))
        for chapter_file in chapter_files:
            match = re.search(r'chapter_(\d+)\.(txt|md)', chapter_file.name)
            if match:
                index = int(match.group(1))
                with open(chapter_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                chapters.append((index, content))
        
        return chapters

    # ========================================================================
    # LLM 调用辅助
    # ========================================================================
    
    @traceable(name="Summarizer._call_llm", run_type="llm")
    def _call_llm(self, prompt: str, system_prompt: str = None) -> str:
        """调用 LLM 并返回响应文本"""
        self._ensure_llm()
        
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        
        response = self.llm.invoke(messages)
        return response.content
    
    def _parse_json_response(self, response: str) -> Any:
        """解析 LLM 返回的 JSON"""
        if response is None:
            return {}
        
        if isinstance(response, (list, dict)):
            return response
        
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
    
    def _truncate_content(self, content: str, max_chars: int = None) -> str:
        """截断内容到指定长度"""
        if max_chars is None:
            max_chars = self.max_chapter_chars
            
        if len(content) <= max_chars:
            return content
        
        half = max_chars // 2
        return content[:half] + "\n\n... [内容过长已截断] ...\n\n" + content[-half:]
    
    # ========================================================================
    # 单章节概要生成
    # ========================================================================
    
    @traceable(name="summarize_chapter", run_type="chain")
    def summarize_chapter(self, chapter_index: int, content: str = None) -> Dict[str, Any]:
        """
        生成单个章节的概要
        
        Args:
            chapter_index: 章节索引
            content: 章节内容（可选）
            
        Returns:
            概要结果
        """
        if content is None:
            content = self.read_chapter(chapter_index)
            if not content:
                return {"error": f"无法读取章节 {chapter_index}"}
        
        word_count = len(content)
        truncated = self._truncate_content(content)
        
        prompt = CHAPTER_SUMMARY_PROMPT.format(chapter_content=truncated)
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            summary = ChapterSummary(
                chapter_index=chapter_index,
                title=data.get("title", f"第{chapter_index + 1}章"),
                summary=data.get("summary", ""),
                key_events=data.get("key_events", []),
                characters_involved=data.get("characters_involved", []),
                location=data.get("location", ""),
                time_period=data.get("time_period", ""),
                mood=data.get("mood", ""),
                word_count=word_count,
            )
            
            self.state.add_chapter_summary(summary)
            
            return {
                "chapter_index": chapter_index,
                "success": True,
                "summary": summary.to_dict(),
            }
            
        except Exception as e:
            self.state.errors.append(f"章节 {chapter_index} 概要生成失败: {str(e)}")
            return {
                "chapter_index": chapter_index,
                "success": False,
                "error": str(e),
            }
    
    # ========================================================================
    # 并发概要生成
    # ========================================================================
    
    def summarize_all_chapters_concurrent(
        self, 
        max_concurrency: int = 50,
        max_retries: int = 3
    ) -> Dict[str, Any]:
        """
        并发生成所有章节概要
        
        Args:
            max_concurrency: 最大并发数
            max_retries: 失败重试次数
            
        Returns:
            处理结果
        """
        chapters = self.read_all_chapters()
        if not chapters:
            return {"error": "没有章节可处理", "success": False}
        
        results = {
            "total_chapters": len(chapters),
            "processed": 0,
            "failed": 0,
            "retried": 0,
            "failed_chapters": [],
        }
        
        def summarize_with_retry(chapter_data, retries_left):
            """带重试的单章节概要生成"""
            index, content = chapter_data
            last_error = None
            
            for attempt in range(retries_left + 1):
                try:
                    result = self.summarize_chapter(index, content)
                    if result.get("success"):
                        return index, result, attempt > 0
                    last_error = result.get("error", "未知错误")
                    
                    if attempt < retries_left:
                        time.sleep(1)
                        
                except Exception as e:
                    last_error = str(e)
                    if attempt < retries_left:
                        time.sleep(1)
            
            return index, {"error": last_error, "success": False}, False
        
        # 并发执行
        with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
            future_to_chapter = {
                executor.submit(summarize_with_retry, (idx, content), max_retries): idx
                for idx, content in chapters
            }
            
            for future in as_completed(future_to_chapter):
                chapter_index = future_to_chapter[future]
                try:
                    index, result, was_retry = future.result()
                    if result.get("success"):
                        results["processed"] += 1
                        if was_retry:
                            results["retried"] += 1
                    else:
                        results["failed"] += 1
                        results["failed_chapters"].append(index)
                except Exception as e:
                    results["failed"] += 1
                    results["failed_chapters"].append(chapter_index)
        
        results["success"] = results["failed"] == 0
        return results

    # ========================================================================
    # 分层聚合 - 段落概要
    # ========================================================================
    
    @traceable(name="generate_section_summary", run_type="chain")
    def generate_section_summary(
        self, 
        start_chapter: int, 
        end_chapter: int,
        section_index: int = 0
    ) -> Dict[str, Any]:
        """
        生成段落概要（多章节聚合）
        
        Args:
            start_chapter: 起始章节索引
            end_chapter: 结束章节索引
            section_index: 段落索引
            
        Returns:
            段落概要结果
        """
        summaries = self.state.get_summaries_range(start_chapter, end_chapter)
        if not summaries:
            return {"error": f"未找到章节 {start_chapter}-{end_chapter} 的概要"}
        
        # 构建章节概要文本
        summaries_text = "\n\n".join([
            f"第{s.chapter_index + 1}章 {s.title}:\n{s.summary}"
            for s in summaries
        ])
        
        prompt = SECTION_SUMMARY_PROMPT.format(
            start_chapter=start_chapter + 1,
            end_chapter=end_chapter + 1,
            chapter_summaries=summaries_text
        )
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            section = SectionSummary(
                section_index=section_index,
                start_chapter=start_chapter,
                end_chapter=end_chapter,
                summary=data.get("summary", ""),
                key_events=data.get("key_events", []),
            )
            
            self.state.section_summaries.append(section)
            
            return {
                "success": True,
                "section": section.to_dict(),
            }
            
        except Exception as e:
            self.state.errors.append(f"段落 {start_chapter}-{end_chapter} 概要生成失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def generate_all_section_summaries(self) -> Dict[str, Any]:
        """生成所有段落概要"""
        chapter_count = len(self.state.chapter_summaries)
        if chapter_count == 0:
            return {"error": "没有章节概要可聚合"}
        
        # 清空旧的段落概要
        self.state.section_summaries = []
        
        # 按 chapters_per_section 分组
        section_index = 0
        results = {"sections": [], "errors": []}
        
        for start in range(0, chapter_count, self.chapters_per_section):
            end = min(start + self.chapters_per_section - 1, chapter_count - 1)
            
            result = self.generate_section_summary(start, end, section_index)
            
            if result.get("success"):
                results["sections"].append(result["section"])
            else:
                results["errors"].append(result.get("error"))
            
            section_index += 1
        
        results["total_sections"] = len(results["sections"])
        results["success"] = len(results["errors"]) == 0
        return results
    
    # ========================================================================
    # 总概要生成
    # ========================================================================
    
    @traceable(name="generate_overall_summary", run_type="chain")
    def generate_overall_summary(self) -> Dict[str, Any]:
        """
        生成全书总概要
        
        策略:
        - 章节数 <= max_direct_chapters: 直接聚合所有章节概要
        - 章节数 > max_direct_chapters: 先生成段落概要，再聚合
        """
        chapter_count = len(self.state.chapter_summaries)
        if chapter_count == 0:
            return {"error": "没有章节概要可聚合"}
        
        # 决定聚合策略
        if chapter_count <= self.max_direct_chapters:
            # 直接聚合
            summaries = self.state.get_all_summaries_ordered()
            summaries_content = "章节概要列表:\n\n" + "\n\n".join([
                f"第{s.chapter_index + 1}章 {s.title}:\n{s.summary}"
                for s in summaries
            ])
        else:
            # 分层聚合 - 先生成段落概要
            if not self.state.section_summaries:
                section_result = self.generate_all_section_summaries()
                if not section_result.get("success"):
                    return {"error": "段落概要生成失败", "details": section_result}
            
            summaries_content = "段落概要列表:\n\n" + "\n\n".join([
                f"第{s.start_chapter + 1}-{s.end_chapter + 1}章:\n{s.summary}"
                for s in self.state.section_summaries
            ])
        
        prompt = OVERALL_SUMMARY_PROMPT.format(summaries_content=summaries_content)
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            # 计算总字数
            total_words = sum(s.word_count for s in self.state.chapter_summaries.values())
            
            overall = OverallSummary(
                title=data.get("title", "未命名小说"),
                genre=data.get("genre", "未知"),
                summary=data.get("summary", ""),
                main_plot=data.get("main_plot", ""),
                turning_points=data.get("turning_points", []),
                climax=data.get("climax", ""),
                ending=data.get("ending", ""),
                themes=data.get("themes", []),
                total_chapters=chapter_count,
                total_words=total_words,
            )
            
            self.state.overall_summary = overall
            
            return {
                "success": True,
                "overall_summary": overall.to_dict(),
            }
            
        except Exception as e:
            self.state.errors.append(f"总概要生成失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    # 关键元素提取
    # ========================================================================
    
    @traceable(name="extract_key_elements", run_type="chain")
    def extract_key_elements(self) -> Dict[str, Any]:
        """提取关键元素"""
        if not self.state.overall_summary:
            return {"error": "请先生成总概要"}
        
        # 构建章节概要列表
        summaries = self.state.get_all_summaries_ordered()
        chapter_summaries_text = "\n".join([
            f"第{s.chapter_index + 1}章: {s.summary[:100]}..."
            for s in summaries[:30]  # 限制数量
        ])
        
        prompt = KEY_ELEMENTS_PROMPT.format(
            overall_summary=self.state.overall_summary.summary,
            chapter_summaries=chapter_summaries_text
        )
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            return {
                "success": True,
                "key_elements": data,
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    # 保存结果
    # ========================================================================
    
    def save_results(self) -> Dict[str, Any]:
        """保存结果到文件"""
        output_data = self.state.to_dict()
        
        # 使用 OutputManager 统一保存
        artifact = self.output_manager.save_artifact(
            artifact_type=ArtifactType.STORYLINES,
            data=output_data,
            agent_name="summary_agent",
            metadata={
                "chapter_count": len(self.state.chapter_summaries),
                "has_overall_summary": self.state.overall_summary is not None
            }
        )
        
        output_file = self.output_manager.root_dir / artifact.filepath
        self.state.output_file = str(output_file)
        
        return {
            "output_file": str(output_file),
            "chapter_count": len(self.state.chapter_summaries),
            "has_overall_summary": self.state.overall_summary is not None,
        }
