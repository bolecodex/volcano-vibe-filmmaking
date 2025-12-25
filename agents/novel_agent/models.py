"""
📖 数据模型定义

定义小说章节整理所需的数据结构：
- InputType: 输入类型枚举
- ChapterStatus: 章节状态枚举
- ChapterInfo: 章节信息数据类
- SplitState: 切割状态数据类
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


class InputType(Enum):
    """输入类型枚举"""
    SINGLE_TXT = "single_txt"           # 单个 txt 文件
    MULTIPLE_TXT = "multiple_txt"       # 多个 txt 文件
    RAW_TEXT = "raw_text"               # 纯文本
    DIRECTORY = "directory"             # 目录


class ChapterStatus(Enum):
    """章节状态"""
    PENDING = "pending"          # 待处理
    SPLIT = "split"              # 已切割
    REVIEWED = "reviewed"        # 已审核
    MODIFIED = "modified"        # 已修改
    FINALIZED = "finalized"      # 已完成


@dataclass
class ChapterInfo:
    """章节信息"""
    index: int                              # 章节序号
    title: str                              # 章节标题
    content: str                            # 章节内容
    char_count: int = 0                     # 字符数
    start_position: int = 0                 # 在原文中的起始位置
    end_position: int = 0                   # 在原文中的结束位置
    status: ChapterStatus = ChapterStatus.PENDING
    issues: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        if self.char_count == 0:
            self.char_count = len(self.content)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "index": self.index,
            "title": self.title,
            "char_count": self.char_count,
            "content_preview": self.content[:100] + "..." if len(self.content) > 100 else self.content,
            "status": self.status.value,
            "issues": self.issues
        }


@dataclass
class SplitState:
    """切割状态（用于 Agent 工具共享）"""
    input_type: Optional[str] = None
    input_info: Dict[str, Any] = field(default_factory=dict)
    raw_content: str = ""
    chapters: List[ChapterInfo] = field(default_factory=list)
    review_result: Dict[str, Any] = field(default_factory=dict)
    revision_count: int = 0
    messages: List[str] = field(default_factory=list)
    output_dir: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "input_type": self.input_type,
            "input_info": self.input_info,
            "total_chars": len(self.raw_content),
            "chapter_count": len(self.chapters),
            "chapters": [ch.to_dict() for ch in self.chapters],
            "review_result": self.review_result,
            "revision_count": self.revision_count,
            "messages": self.messages,
            "output_dir": self.output_dir
        }
    
    def reset(self):
        """重置状态"""
        self.input_type = None
        self.input_info = {}
        self.raw_content = ""
        self.chapters = []
        self.review_result = {}
        self.revision_count = 0
        self.messages = []
        self.output_dir = None

