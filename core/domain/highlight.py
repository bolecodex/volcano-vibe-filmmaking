"""
🌟 亮点分析领域模型

定义小说内容梗概和亮点分析的数据结构。
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum


class HighlightType(str, Enum):
    """亮点类型"""
    VISUAL = "visual"           # 视觉表现亮点
    PLOT_TWIST = "plot_twist"   # 情节反转亮点
    TENSION = "tension"         # 紧张冲突亮点
    EMOTION = "emotion"         # 情感共鸣亮点
    MYSTERY = "mystery"         # 悬疑神秘亮点
    ACTION = "action"           # 动作场景亮点
    DIALOGUE = "dialogue"       # 对白亮点
    ATMOSPHERE = "atmosphere"   # 氛围营造亮点


@dataclass
class Highlight:
    """单个亮点"""
    index: int                          # 亮点序号（从1开始）
    title: str                          # 亮点标题（如：美式卡通下的诡异温情）
    description: str                    # 亮点详细描述
    highlight_type: HighlightType = HighlightType.VISUAL  # 亮点类型
    scene_description: str = ""         # 场景描述
    key_elements: List[str] = field(default_factory=list)  # 关键元素
    emotional_impact: str = ""          # 情感冲击力描述
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "title": self.title,
            "description": self.description,
            "highlight_type": self.highlight_type.value if isinstance(self.highlight_type, HighlightType) else self.highlight_type,
            "scene_description": self.scene_description,
            "key_elements": self.key_elements,
            "emotional_impact": self.emotional_impact,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Highlight":
        highlight_type = data.get("highlight_type", "visual")
        if isinstance(highlight_type, str):
            try:
                highlight_type = HighlightType(highlight_type)
            except ValueError:
                highlight_type = HighlightType.VISUAL
        
        return cls(
            index=data.get("index", 0),
            title=data.get("title", ""),
            description=data.get("description", ""),
            highlight_type=highlight_type,
            scene_description=data.get("scene_description", ""),
            key_elements=data.get("key_elements", []),
            emotional_impact=data.get("emotional_impact", ""),
        )


@dataclass
class Synopsis:
    """内容梗概"""
    title: str = ""                     # 小说/剧本标题
    genre: str = ""                     # 类型（如：悬疑、恐怖、言情等）
    summary: str = ""                   # 内容梗概（200-500字）
    core_conflict: str = ""             # 核心冲突
    main_characters: List[str] = field(default_factory=list)  # 主要角色
    setting: str = ""                   # 故事背景/设定
    tone: str = ""                      # 整体基调（如：紧张、温馨、悲伤等）
    target_audience: str = ""           # 目标受众
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "genre": self.genre,
            "summary": self.summary,
            "core_conflict": self.core_conflict,
            "main_characters": self.main_characters,
            "setting": self.setting,
            "tone": self.tone,
            "target_audience": self.target_audience,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Synopsis":
        return cls(
            title=data.get("title", ""),
            genre=data.get("genre", ""),
            summary=data.get("summary", ""),
            core_conflict=data.get("core_conflict", ""),
            main_characters=data.get("main_characters", []),
            setting=data.get("setting", ""),
            tone=data.get("tone", ""),
            target_audience=data.get("target_audience", ""),
        )


@dataclass
class HighlightAnalysis:
    """完整的亮点分析结果"""
    synopsis: Synopsis = field(default_factory=Synopsis)  # 内容梗概
    highlights: List[Highlight] = field(default_factory=list)  # 亮点列表
    word_count: int = 0                 # 原文字数
    highlight_count: int = 0            # 亮点数量
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "synopsis": self.synopsis.to_dict(),
            "highlights": [h.to_dict() for h in self.highlights],
            "word_count": self.word_count,
            "highlight_count": len(self.highlights),
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HighlightAnalysis":
        synopsis = Synopsis.from_dict(data.get("synopsis", {}))
        highlights = [Highlight.from_dict(h) for h in data.get("highlights", [])]
        
        return cls(
            synopsis=synopsis,
            highlights=highlights,
            word_count=data.get("word_count", 0),
            highlight_count=len(highlights),
        )
    
    def get_highlight(self, index: int) -> Optional[Highlight]:
        """获取指定序号的亮点"""
        for h in self.highlights:
            if h.index == index:
                return h
        return None
    
    def format_output(self) -> str:
        """格式化输出"""
        lines = []
        
        # 内容梗概
        lines.append("内容梗概：" + self.synopsis.summary)
        lines.append("")
        
        # 剧本亮点
        lines.append("剧本亮点")
        for h in self.highlights:
            lines.append(f"亮点{h.index}：{h.title}")
            lines.append(h.description)
            lines.append("")
        
        return "\n".join(lines)


@dataclass
class HighlightState:
    """亮点分析状态"""
    novel_content: str = ""             # 输入的小说内容
    word_count: int = 0                 # 字数
    analysis: Optional[HighlightAnalysis] = None  # 分析结果
    errors: List[str] = field(default_factory=list)  # 错误记录
    output_file: str = ""               # 输出文件路径
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "word_count": self.word_count,
            "analysis": self.analysis.to_dict() if self.analysis else None,
            "errors": self.errors,
            "output_file": self.output_file,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HighlightState":
        analysis = None
        if data.get("analysis"):
            analysis = HighlightAnalysis.from_dict(data["analysis"])
        
        return cls(
            novel_content=data.get("novel_content", ""),
            word_count=data.get("word_count", 0),
            analysis=analysis,
            errors=data.get("errors", []),
            output_file=data.get("output_file", ""),
        )
    
    def reset(self):
        """重置状态"""
        self.novel_content = ""
        self.word_count = 0
        self.analysis = None
        self.errors = []
        self.output_file = ""

