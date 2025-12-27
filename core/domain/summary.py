"""
📖 数据模型定义

定义章节概要分析所需的数据结构：
- ChapterSummary: 章节概要
- OverallSummary: 全书总概要
- SummaryState: 全局状态
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime


@dataclass
class ChapterSummary:
    """章节概要"""
    chapter_index: int                              # 章节索引
    title: str = ""                                 # 章节标题
    summary: str = ""                               # 概要内容 (200-500字)
    key_events: List[str] = field(default_factory=list)  # 关键事件列表
    characters_involved: List[str] = field(default_factory=list)  # 涉及角色
    location: str = ""                              # 主要场景
    time_period: str = ""                           # 时间段
    mood: str = ""                                  # 氛围/基调
    word_count: int = 0                             # 原文字数
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "chapter_index": self.chapter_index,
            "title": self.title,
            "summary": self.summary,
            "key_events": self.key_events,
            "characters_involved": self.characters_involved,
            "location": self.location,
            "time_period": self.time_period,
            "mood": self.mood,
            "word_count": self.word_count,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ChapterSummary":
        return cls(
            chapter_index=data.get("chapter_index", 0),
            title=data.get("title", ""),
            summary=data.get("summary", ""),
            key_events=data.get("key_events", []),
            characters_involved=data.get("characters_involved", []),
            location=data.get("location", ""),
            time_period=data.get("time_period", ""),
            mood=data.get("mood", ""),
            word_count=data.get("word_count", 0),
        )
    
    def to_brief(self) -> str:
        """生成简短描述，用于聚合"""
        return f"第{self.chapter_index + 1}章 {self.title}: {self.summary[:100]}..."


@dataclass
class OverallSummary:
    """全书总概要"""
    title: str = ""                                 # 小说标题
    genre: str = ""                                 # 类型/题材
    summary: str = ""                               # 总概要 (500-1000字)
    main_plot: str = ""                             # 主线剧情
    turning_points: List[str] = field(default_factory=list)  # 重要转折点
    climax: str = ""                                # 高潮描述
    ending: str = ""                                # 结局描述
    themes: List[str] = field(default_factory=list)  # 主题/思想
    total_chapters: int = 0                         # 总章节数
    total_words: int = 0                            # 总字数
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "genre": self.genre,
            "summary": self.summary,
            "main_plot": self.main_plot,
            "turning_points": self.turning_points,
            "climax": self.climax,
            "ending": self.ending,
            "themes": self.themes,
            "total_chapters": self.total_chapters,
            "total_words": self.total_words,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "OverallSummary":
        return cls(
            title=data.get("title", ""),
            genre=data.get("genre", ""),
            summary=data.get("summary", ""),
            main_plot=data.get("main_plot", ""),
            turning_points=data.get("turning_points", []),
            climax=data.get("climax", ""),
            ending=data.get("ending", ""),
            themes=data.get("themes", []),
            total_chapters=data.get("total_chapters", 0),
            total_words=data.get("total_words", 0),
        )


@dataclass
class SectionSummary:
    """段落概要（用于分层聚合）"""
    section_index: int                              # 段落索引
    start_chapter: int                              # 起始章节
    end_chapter: int                                # 结束章节
    summary: str = ""                               # 段落概要
    key_events: List[str] = field(default_factory=list)  # 关键事件
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "section_index": self.section_index,
            "start_chapter": self.start_chapter,
            "end_chapter": self.end_chapter,
            "summary": self.summary,
            "key_events": self.key_events,
        }


@dataclass
class SummaryState:
    """概要分析全局状态"""
    # 输入信息
    chapters_dir: Optional[str] = None
    chapter_count: int = 0
    processed_chapters: int = 0
    
    # 章节概要
    chapter_summaries: Dict[int, ChapterSummary] = field(default_factory=dict)
    
    # 段落概要（分层聚合用）
    section_summaries: List[SectionSummary] = field(default_factory=list)
    
    # 总概要
    overall_summary: Optional[OverallSummary] = None
    
    # 处理日志
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    # 输出信息
    output_file: Optional[str] = None
    
    def add_chapter_summary(self, summary: ChapterSummary):
        """添加章节概要"""
        self.chapter_summaries[summary.chapter_index] = summary
        self.processed_chapters = len(self.chapter_summaries)
    
    def get_chapter_summary(self, chapter_index: int) -> Optional[ChapterSummary]:
        """获取章节概要"""
        return self.chapter_summaries.get(chapter_index)
    
    def get_all_summaries_ordered(self) -> List[ChapterSummary]:
        """按顺序获取所有章节概要"""
        return [
            self.chapter_summaries[i] 
            for i in sorted(self.chapter_summaries.keys())
        ]
    
    def get_summaries_range(self, start: int, end: int) -> List[ChapterSummary]:
        """获取指定范围的章节概要"""
        return [
            self.chapter_summaries[i]
            for i in range(start, end + 1)
            if i in self.chapter_summaries
        ]
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "chapters_dir": self.chapters_dir,
            "chapter_count": self.chapter_count,
            "processed_chapters": self.processed_chapters,
            "chapter_summaries": {
                str(k): v.to_dict() 
                for k, v in self.chapter_summaries.items()
            },
            "section_summaries": [s.to_dict() for s in self.section_summaries],
            "overall_summary": self.overall_summary.to_dict() if self.overall_summary else None,
            "output_file": self.output_file,
            "messages": self.messages,
            "errors": self.errors,
        }
    
    def get_summary_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        total_words = sum(s.word_count for s in self.chapter_summaries.values())
        return {
            "total_chapters": self.chapter_count,
            "processed_chapters": self.processed_chapters,
            "total_words": total_words,
            "section_count": len(self.section_summaries),
            "has_overall_summary": self.overall_summary is not None,
            "error_count": len(self.errors),
        }
    
    def reset(self):
        """重置状态"""
        self.chapters_dir = None
        self.chapter_count = 0
        self.processed_chapters = 0
        self.chapter_summaries = {}
        self.section_summaries = []
        self.overall_summary = None
        self.messages = []
        self.errors = []
        self.output_file = None
