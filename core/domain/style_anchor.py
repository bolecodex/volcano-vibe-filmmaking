from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class StyleAnchor:
    anchor_line: str
    dimensions: Dict[str, str] = field(default_factory=dict)
    confidence: Optional[float] = None
    source_scope: Optional[str] = None
    violations: List[str] = field(default_factory=list)
    fix_suggestions: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "anchor_line": self.anchor_line,
            "dimensions": self.dimensions,
            "confidence": self.confidence,
            "source_scope": self.source_scope,
            "violations": self.violations,
            "fix_suggestions": self.fix_suggestions,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StyleAnchor":
        return cls(
            anchor_line=data.get("anchor_line", ""),
            dimensions=data.get("dimensions") or {},
            confidence=data.get("confidence"),
            source_scope=data.get("source_scope"),
            violations=data.get("violations") or [],
            fix_suggestions=data.get("fix_suggestions") or [],
        )


@dataclass
class StyleAnchorState:
    # 章节抽样模式相关
    chapters_dir: Optional[str] = None
    chapter_count: int = 0
    processed_chapters: int = 0
    samples: List[Dict[str, Any]] = field(default_factory=list)

    # 世界观模式相关（方案 A+C）
    worldbuilding_data: Optional[Dict[str, Any]] = None
    character_visuals: List[Dict[str, Any]] = field(default_factory=list)
    source_mode: str = "legacy"  # "legacy" or "worldbuilding"

    # 结果
    style_anchor: Optional[StyleAnchor] = None
    output_file: Optional[str] = None
    output_md_file: Optional[str] = None

    # 日志
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chapters_dir": self.chapters_dir,
            "chapter_count": self.chapter_count,
            "processed_chapters": self.processed_chapters,
            "samples": self.samples,
            "worldbuilding_loaded": self.worldbuilding_data is not None,
            "character_visuals_count": len(self.character_visuals),
            "source_mode": self.source_mode,
            "style_anchor": self.style_anchor.to_dict() if self.style_anchor else None,
            "output_file": self.output_file,
            "output_md_file": self.output_md_file,
            "messages": self.messages,
            "errors": self.errors,
        }

    def reset(self):
        self.chapters_dir = None
        self.chapter_count = 0
        self.processed_chapters = 0
        self.samples = []
        self.worldbuilding_data = None
        self.character_visuals = []
        self.source_mode = "legacy"
        self.style_anchor = None
        self.output_file = None
        self.output_md_file = None
        self.messages = []
        self.errors = []
