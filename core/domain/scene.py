"""
🎬 场景数据模型定义

定义场景提取分析所需的数据结构：
- Scene: 单个场景
- SceneState: 场景提取全局状态
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


@dataclass
class Scene:
    """单个场景"""
    scene_name: str                             # 场景名称
    description: str                            # 场景描述
    style: str = ""                             # 风格
    chapter_index: int = 0                      # 来源章节索引
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_name": self.scene_name,
            "description": self.description,
            "style": self.style,
            "chapter_index": self.chapter_index,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Scene":
        return cls(
            scene_name=data.get("scene_name", ""),
            description=data.get("description", ""),
            style=data.get("style", ""),
            chapter_index=data.get("chapter_index", 0),
        )


@dataclass
class SceneState:
    """场景提取全局状态"""
    # 输入信息
    chapters_dir: Optional[str] = None
    chapter_count: int = 0
    processed_chapters: int = 0
    style: str = ""                             # 用户指定风格
    
    # 每章的场景
    chapter_scenes: Dict[int, List[Scene]] = field(default_factory=dict)
    
    # 合并后的场景
    merged_scenes: List[Scene] = field(default_factory=list)
    
    # 处理日志
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    # 输出信息
    output_file: Optional[str] = None
    
    def add_chapter_scenes(self, chapter_index: int, scenes: List[Scene]):
        """添加章节场景"""
        self.chapter_scenes[chapter_index] = scenes
        self.processed_chapters = len(self.chapter_scenes)
    
    def get_chapter_scenes(self, chapter_index: int) -> List[Scene]:
        """获取章节场景"""
        return self.chapter_scenes.get(chapter_index, [])
    
    def get_all_scenes(self) -> List[Scene]:
        """获取所有场景（按章节顺序）"""
        all_scenes = []
        for idx in sorted(self.chapter_scenes.keys()):
            all_scenes.extend(self.chapter_scenes[idx])
        return all_scenes
    
    def get_scene_count(self) -> int:
        """获取场景总数"""
        return sum(len(scenes) for scenes in self.chapter_scenes.values())
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "chapters_dir": self.chapters_dir,
            "chapter_count": self.chapter_count,
            "processed_chapters": self.processed_chapters,
            "style": self.style,
            "chapter_scenes": {
                str(k): [s.to_dict() for s in v]
                for k, v in self.chapter_scenes.items()
            },
            "merged_scenes": [s.to_dict() for s in self.merged_scenes],
            "output_file": self.output_file,
            "messages": self.messages,
            "errors": self.errors,
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "chapter_count": self.chapter_count,
            "processed_chapters": self.processed_chapters,
            "total_scenes_extracted": self.get_scene_count(),
            "merged_scenes_count": len(self.merged_scenes),
            "style": self.style,
            "error_count": len(self.errors),
        }
    
    def reset(self):
        """重置状态"""
        self.chapters_dir = None
        self.chapter_count = 0
        self.processed_chapters = 0
        self.style = ""
        self.chapter_scenes = {}
        self.merged_scenes = []
        self.messages = []
        self.errors = []
        self.output_file = None
