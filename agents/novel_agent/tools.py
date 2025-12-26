"""
🔧 Agent 工具定义

定义 NovelChapterAgent 使用的所有工具函数
"""

import json
from typing import TYPE_CHECKING

try:
    from langchain_core.tools import tool  # type: ignore
except Exception:  # pragma: no cover
    def tool(func=None, **_kwargs):
        if func is None:
            def decorator(f):
                return f
            return decorator
        return func

if TYPE_CHECKING:
    from .agent import NovelChapterAgent


def create_agent_tools(agent: "NovelChapterAgent"):
    """
    创建 Agent 工具集
    
    Args:
        agent: NovelChapterAgent 实例
        
    Returns:
        工具列表
    """
    
    @tool
    def detect_input_type(input_source: str) -> str:
        """
        检测输入源的类型
        
        Args:
            input_source: 输入源（文件路径、目录路径或纯文本）
            
        Returns:
            JSON 格式的检测结果
        """
        result = agent.splitter.detect_input_type(input_source)
        agent.state.input_type = result["type"]
        agent.state.input_info = result
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def load_novel_content(input_source: str) -> str:
        """
        加载小说内容
        
        Args:
            input_source: 输入源
            
        Returns:
            加载结果信息
        """
        content, info = agent.splitter.load_content(input_source)
        agent.state.raw_content = content
        agent.state.input_info.update(info)
        return f"成功加载 {len(content):,} 字符。输入类型: {info.get('type', 'unknown')}"
    
    @tool
    def split_into_chapters(pattern: str = "") -> str:
        """
        使用正则表达式切割章节
        
        ⚠️ 重要提示：
        - 建议不传 pattern 参数或传空字符串，让系统自动检测章节格式
        - 系统支持：第X章、第X集、第X回、第X节、Chapter X 等多种格式
        - 如果自动检测失败，章节标题会变成通用的"第X节"格式
        
        Args:
            pattern: 自定义正则表达式（强烈建议留空，使用自动检测）
            
        Returns:
            切割结果摘要，包含检测到的模式信息
        """
        if not agent.state.raw_content:
            return "错误：请先加载内容"
        
        chapters = agent.splitter.split_chapters(
            agent.state.raw_content,
            pattern if pattern else None
        )
        agent.state.chapters = chapters
        
        # 获取切割信息
        split_info = agent.splitter.get_split_info()
        
        # 生成摘要
        summary = {
            "chapter_count": len(chapters),
            "detected_pattern": split_info.get("detected_pattern"),
            "detected_pattern_name": split_info.get("detected_pattern_name"),
            "used_fallback": split_info.get("used_fallback", False),
            "chapters": [
                {
                    "index": ch.index,
                    "title": ch.title[:50],
                    "char_count": ch.char_count,
                    "content_start": ch.content[:80] + "..." if len(ch.content) > 80 else ch.content
                }
                for ch in chapters
            ]
        }
        
        # 如果使用了 fallback，添加警告
        if split_info.get("used_fallback"):
            summary["warning"] = "⚠️ 未检测到标准章节格式，使用了按段落切割的备选方案"
            if split_info.get("potential_markers"):
                summary["potential_markers"] = split_info["potential_markers"]
                summary["suggestion"] = "发现潜在的章节标记，请查看 potential_markers 并考虑手动指定正则"
        
        return json.dumps(summary, ensure_ascii=False, indent=2)
    
    @tool
    def review_chapters() -> str:
        """
        审核章节切割结果
        
        检查：
        - 章节字数是否合理
        - 章节开头是否正确
        - 是否有异常章节需要处理
        - 是否存在未识别的章节标记（重要！）
        
        ⚠️ 注意查看返回结果中的：
        - fallback_used: 是否使用了备选切割方案
        - unrecognized_markers: 原文中未被识别的章节格式
        
        Returns:
            审核结果（JSON格式）
        """
        if not agent.state.chapters:
            return "错误：请先切割章节"
        
        # 传入原始内容用于检测未识别的章节标记
        review = agent.splitter.review_chapters(
            agent.state.chapters,
            agent.state.raw_content
        )
        agent.state.review_result = review
        return json.dumps(review, ensure_ascii=False, indent=2)
    
    @tool
    def merge_chapters(indices: str) -> str:
        """
        合并指定的章节
        
        Args:
            indices: 要合并的章节序号，逗号分隔，如 "1,2" 表示合并第1和第2章
            
        Returns:
            合并结果
        """
        if not agent.state.chapters:
            return "错误：请先切割章节"
        
        try:
            idx_list = [int(x.strip()) for x in indices.split(",")]
            if len(idx_list) < 2:
                return "错误：至少需要2个章节序号"
            
            new_chapters, result = agent.splitter.merge_chapters(agent.state.chapters, idx_list)
            agent.state.chapters = new_chapters
            agent.state.revision_count += 1
            return result
        except ValueError:
            return "错误：请输入有效的章节序号，如 '1,2'"
    
    @tool
    def split_chapter(index: int, position: int = 0) -> str:
        """
        拆分过长的章节
        
        Args:
            index: 要拆分的章节序号
            position: 拆分位置（字符位置，0表示自动在段落边界拆分）
            
        Returns:
            拆分结果
        """
        if not agent.state.chapters:
            return "错误：请先切割章节"
        
        new_chapters, result = agent.splitter.split_long_chapter(agent.state.chapters, index, position)
        agent.state.chapters = new_chapters
        agent.state.revision_count += 1
        return result
    
    @tool
    def delete_chapter(index: int) -> str:
        """
        删除指定章节
        
        Args:
            index: 要删除的章节序号
            
        Returns:
            删除结果
        """
        if not agent.state.chapters:
            return "错误：请先切割章节"
        
        new_chapters, result = agent.splitter.delete_chapter(agent.state.chapters, index)
        agent.state.chapters = new_chapters
        agent.state.revision_count += 1
        return result
    
    @tool
    def reorder_chapters() -> str:
        """
        重新排序章节（按序号重新编号）
        
        Returns:
            重排序结果
        """
        if not agent.state.chapters:
            return "错误：请先切割章节"
        
        agent.state.chapters = agent.splitter.reorder_chapters(agent.state.chapters)
        return f"已重新排序 {len(agent.state.chapters)} 个章节"
    
    @tool
    def save_chapters(subdir: str = "") -> str:
        """
        保存章节到文件
        
        Args:
            subdir: 子目录名称（可选，留空使用时间戳）
            
        Returns:
            保存结果
        """
        if not agent.state.chapters:
            return "错误：请先切割章节"
        
        result = agent.splitter.save_chapters(
            chapters=agent.state.chapters,
            raw_content=agent.state.raw_content,
            input_info=agent.state.input_info,
            revision_count=agent.state.revision_count,
            subdir=subdir if subdir else None
        )
        agent.state.output_dir = result["output_dir"]
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_chapter_detail(index: int) -> str:
        """
        获取指定章节的详细信息
        
        Args:
            index: 章节序号
            
        Returns:
            章节详情（JSON格式）
        """
        if not agent.state.chapters:
            return "错误：请先切割章节"
        
        for ch in agent.state.chapters:
            if ch.index == index:
                return json.dumps({
                    "index": ch.index,
                    "title": ch.title,
                    "char_count": ch.char_count,
                    "status": ch.status.value,
                    "issues": ch.issues,
                    "content_preview": ch.content[:500] + "..." if len(ch.content) > 500 else ch.content
                }, ensure_ascii=False, indent=2)
        
        return f"错误：未找到序号为 {index} 的章节"
    
    @tool
    def generate_summary() -> str:
        """
        生成整理总结报告
        
        Returns:
            总结报告（JSON格式）
        """
        # 获取切割信息
        split_info = agent.splitter.get_split_info()
        
        summary = {
            "input_info": agent.state.input_info,
            "total_chars": len(agent.state.raw_content),
            "chapter_count": len(agent.state.chapters),
            "revision_count": agent.state.revision_count,
            "output_dir": agent.state.output_dir,
            "detected_pattern": split_info.get("detected_pattern"),
            "detected_pattern_name": split_info.get("detected_pattern_name"),
            "chapters": [
                {
                    "index": ch.index,
                    "title": ch.title,
                    "char_count": ch.char_count,
                    "status": ch.status.value
                }
                for ch in agent.state.chapters
            ],
            "statistics": {
                "avg_length": sum(ch.char_count for ch in agent.state.chapters) // max(len(agent.state.chapters), 1),
                "min_length": min((ch.char_count for ch in agent.state.chapters), default=0),
                "max_length": max((ch.char_count for ch in agent.state.chapters), default=0),
            },
            "process_log": agent.state.messages
        }
        return json.dumps(summary, ensure_ascii=False, indent=2)
    
    @tool
    def resplit_with_pattern(pattern: str) -> str:
        """
        使用指定的正则表达式重新切割章节
        
        当自动检测失败或检测结果不正确时使用此工具。
        
        常用模式示例：
        - 第X集: "^第[一二三四五六七八九十百千万零〇]+集"
        - 第X回: "^第[一二三四五六七八九十百千万零〇]+回"
        - 第X章: "^第[一二三四五六七八九十百千万零〇]+章"
        - Chapter X: "^[Cc]hapter\\s*\\d+"
        
        Args:
            pattern: 正则表达式模式
            
        Returns:
            重新切割的结果
        """
        if not agent.state.raw_content:
            return "错误：请先加载内容"
        
        chapters = agent.splitter.split_chapters(
            agent.state.raw_content,
            pattern
        )
        agent.state.chapters = chapters
        agent.state.revision_count += 1
        
        # 获取切割信息
        split_info = agent.splitter.get_split_info()
        
        summary = {
            "message": "重新切割完成",
            "chapter_count": len(chapters),
            "detected_pattern": split_info.get("detected_pattern"),
            "detected_pattern_name": split_info.get("detected_pattern_name"),
            "chapters": [
                {
                    "index": ch.index,
                    "title": ch.title[:50],
                    "char_count": ch.char_count,
                }
                for ch in chapters
            ]
        }
        
        return json.dumps(summary, ensure_ascii=False, indent=2)
    
    # 返回所有工具
    return [
        detect_input_type,
        load_novel_content,
        split_into_chapters,
        review_chapters,
        merge_chapters,
        split_chapter,
        delete_chapter,
        reorder_chapters,
        save_chapters,
        get_chapter_detail,
        generate_summary,
        resplit_with_pattern,  # 新增：重新切割工具
    ]
