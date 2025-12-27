"""
🔧 Agent 工具定义

定义 ChapterSplitterAgent 使用的所有工具函数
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
    from .agent import ChapterSplitterAgent


def create_agent_tools(agent: "ChapterSplitterAgent"):
    """
    创建 Agent 工具集
    
    Args:
        agent: ChapterSplitterAgent 实例
        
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
    def save_chapters() -> str:
        """
        保存章节到文件
            
        Returns:
            保存结果
        """
        if not agent.state.chapters:
            return "错误：请先切割章节"
        
        result = agent.splitter.save_chapters(
            chapters=agent.state.chapters,
            raw_content=agent.state.raw_content,
            input_info=agent.state.input_info,
            revision_count=agent.state.revision_count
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
        生成分割总结报告
        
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
    
    # ========================================================================
    # 章节产物管理工具（增删改查）
    # ========================================================================
    
    @tool
    def list_saved_chapters() -> str:
        """
        列出所有已保存的章节文件
        
        返回章节目录中所有 .md 文件的信息，包括：
        - 章节序号
        - 文件名
        - 标题
        - 字符数
        
        Returns:
            章节列表（JSON格式）
        """
        result = agent.splitter.list_saved_chapters()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def read_saved_chapter(index: int) -> str:
        """
        读取指定章节文件的完整内容
        
        Args:
            index: 章节序号（从0开始）
            
        Returns:
            章节内容（JSON格式，包含标题和正文）
        """
        result = agent.splitter.read_saved_chapter(index)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def update_saved_chapter(index: int, new_title: str = "", new_content: str = "") -> str:
        """
        更新已保存的章节内容或标题
        
        可以单独更新标题或内容，也可以同时更新两者。
        留空的参数表示不修改。
        
        Args:
            index: 章节序号（从0开始）
            new_title: 新标题（留空表示不修改）
            new_content: 新内容（留空表示不修改）
            
        Returns:
            更新结果（JSON格式）
        """
        result = agent.splitter.update_saved_chapter(
            index,
            new_title=new_title if new_title else None,
            new_content=new_content if new_content else None
        )
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def delete_saved_chapter(index: int, renumber: bool = True) -> str:
        """
        删除已保存的章节文件
        
        Args:
            index: 章节序号（从0开始）
            renumber: 是否重新编号后续章节（默认True）
            
        Returns:
            删除结果（JSON格式）
        """
        result = agent.splitter.delete_saved_chapter(index, renumber=renumber)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def add_saved_chapter(title: str, content: str, position: int = -1) -> str:
        """
        添加新的章节文件
        
        可以在指定位置插入章节，或追加到末尾。
        
        Args:
            title: 章节标题
            content: 章节内容
            position: 插入位置（-1表示追加到末尾）
            
        Returns:
            添加结果（JSON格式）
        """
        pos = None if position < 0 else position
        result = agent.splitter.add_saved_chapter(title, content, position=pos)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def rename_saved_chapter(index: int, new_title: str) -> str:
        """
        重命名章节标题
        
        Args:
            index: 章节序号（从0开始）
            new_title: 新标题
            
        Returns:
            重命名结果（JSON格式）
        """
        result = agent.splitter.rename_saved_chapter(index, new_title)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def merge_saved_chapters(indices: str, new_title: str = "") -> str:
        """
        合并多个已保存的相邻章节文件
        
        将多个相邻的章节合并为一个章节，内容按顺序拼接。
        注意：要合并的章节必须是相邻的（序号连续）。
        
        Args:
            indices: 要合并的章节序号，逗号分隔，如 "1,2,3"
            new_title: 合并后的新标题（留空则使用第一个章节的标题）
            
        Returns:
            合并结果（JSON格式）
        """
        try:
            idx_list = [int(x.strip()) for x in indices.split(",")]
            if len(idx_list) < 2:
                return json.dumps({
                    "success": False,
                    "error": "至少需要2个章节序号，如 '1,2'"
                }, ensure_ascii=False)
            
            result = agent.splitter.merge_saved_chapters(
                idx_list,
                new_title=new_title if new_title else None
            )
            return json.dumps(result, ensure_ascii=False, indent=2)
        except ValueError:
            return json.dumps({
                "success": False,
                "error": "请输入有效的章节序号，如 '1,2,3'"
            }, ensure_ascii=False)
    
    @tool
    def merge_adjacent_chapters(start_index: int, count: int = 2) -> str:
        """
        合并指定位置开始的连续章节（便捷方法）
        
        从指定序号开始，合并连续的多个章节。
        
        示例：
        - merge_adjacent_chapters(5, 2) 合并第5、6章
        - merge_adjacent_chapters(10, 3) 合并第10、11、12章
        
        Args:
            start_index: 起始章节序号
            count: 要合并的章节数量（默认2个）
            
        Returns:
            合并结果（JSON格式）
        """
        result = agent.splitter.merge_adjacent_chapters(start_index, count)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def search_chapters(keyword: str) -> str:
        """
        在已保存的章节中搜索关键词
        
        搜索所有章节文件，返回包含关键词的章节及上下文。
        
        Args:
            keyword: 搜索关键词
            
        Returns:
            搜索结果（JSON格式）
        """
        result = agent.splitter.search_chapters(keyword)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_chapter_statistics() -> str:
        """
        获取章节统计信息
        
        统计所有已保存章节的数据，包括：
        - 总章节数
        - 总字符数
        - 平均/最小/最大字符数
        - 最短/最长章节信息
        
        Returns:
            统计信息（JSON格式）
        """
        result = agent.splitter.get_chapter_statistics()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # 返回所有工具
    return [
        # 切割流程工具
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
        resplit_with_pattern,
        # 产物管理工具（增删改查）
        list_saved_chapters,
        read_saved_chapter,
        update_saved_chapter,
        delete_saved_chapter,
        add_saved_chapter,
        rename_saved_chapter,
        merge_saved_chapters,
        merge_adjacent_chapters,
        search_chapters,
        get_chapter_statistics,
    ]

