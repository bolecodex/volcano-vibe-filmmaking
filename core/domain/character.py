"""
📖 数据模型定义

定义人物提取所需的数据结构：
- CharacterType: 角色类型枚举
- RelationType: 关系类型枚举
- RawSnippet: 原始描述片段
- ChapterCharacter: 章节级角色提取结果
- Character: 角色信息数据类
- Relationship: 角色关系数据类
- CharacterState: 提取状态数据类
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime


class CharacterType(Enum):
    """角色类型"""
    PROTAGONIST = "protagonist"       # 主角
    DEUTERAGONIST = "deuteragonist"  # 第二主角
    ANTAGONIST = "antagonist"         # 反派
    SUPPORTING = "supporting"         # 配角
    MINOR = "minor"                   # 次要角色
    MENTIONED = "mentioned"           # 仅被提及


class RelationType(Enum):
    """关系类型"""
    # 正面关系
    LOVER = "lover"                   # 恋人
    SPOUSE = "spouse"                 # 配偶
    FAMILY = "family"                 # 家人
    FRIEND = "friend"                 # 朋友
    ALLY = "ally"                     # 盟友
    MASTER = "master"                 # 师父
    DISCIPLE = "disciple"             # 徒弟
    SUPERIOR = "superior"             # 上级
    SUBORDINATE = "subordinate"       # 下属
    
    # 负面关系
    ENEMY = "enemy"                   # 仇敌
    RIVAL = "rival"                   # 对手
    BETRAYER = "betrayer"             # 背叛者
    
    # 中性关系
    ACQUAINTANCE = "acquaintance"     # 相识
    STRANGER = "stranger"             # 陌生人
    FORMER = "former"                 # 曾经的关系


class SnippetType(Enum):
    """描述片段类型"""
    APPEARANCE = "appearance"         # 外貌描述
    PERSONALITY = "personality"       # 性格描述
    DIALOGUE = "dialogue"             # 对白
    ACTION = "action"                 # 行为动作
    BACKGROUND = "background"         # 背景信息


@dataclass
class RawSnippet:
    """
    原始描述片段
    
    用于存储从各章节提取的角色描述片段，
    后续由 LLM 精炼合并。
    """
    chapter: int                      # 章节索引
    snippet_type: SnippetType         # 片段类型
    text: str                         # 片段内容
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "chapter": self.chapter,
            "type": self.snippet_type.value,
            "text": self.text
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RawSnippet":
        return cls(
            chapter=data.get("chapter", 0),
            snippet_type=SnippetType(data.get("type", "appearance")),
            text=data.get("text", "")
        )


@dataclass
class ChapterCharacter:
    """
    章节级角色提取结果
    
    LLM 从单个章节提取的角色信息。
    """
    name: str                                        # 角色名
    aliases: List[str] = field(default_factory=list) # 别名
    gender: Optional[str] = None                     # 性别
    species: Optional[str] = None                    # 种族
    appearance: Optional[str] = None                 # 外貌描述
    personality: List[str] = field(default_factory=list)  # 性格特点
    dialogues: List[str] = field(default_factory=list)    # 关键对白
    actions: Optional[str] = None                    # 本章行为概述
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "aliases": self.aliases,
            "gender": self.gender,
            "species": self.species,
            "appearance": self.appearance,
            "personality": self.personality,
            "dialogues": self.dialogues,
            "actions": self.actions
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ChapterCharacter":
        return cls(
            name=data.get("name", ""),
            aliases=data.get("aliases", []),
            gender=data.get("gender"),
            species=data.get("species"),
            appearance=data.get("appearance"),
            personality=data.get("personality", []),
            dialogues=data.get("dialogues", []),
            actions=data.get("actions")
        )


@dataclass
class Character:
    """角色信息"""
    id: str                                          # 唯一标识
    name: str                                        # 主要名称
    aliases: List[str] = field(default_factory=list) # 别名列表
    character_type: CharacterType = CharacterType.MINOR
    
    # 基础属性
    gender: Optional[str] = None                     # 性别
    species: Optional[str] = None                    # 种族 (人类、妖怪、狗等)
    affiliation: Optional[str] = None                # 所属势力
    title: Optional[str] = None                      # 头衔/职位
    
    # 原始描述片段 (用于后续精炼)
    raw_snippets: List[RawSnippet] = field(default_factory=list)
    
    # 精炼后的最终描述
    appearance: Optional[str] = None                 # 外貌描述 (精炼后)
    personality: List[str] = field(default_factory=list)  # 性格特点 (精炼后)
    abilities: List[str] = field(default_factory=list)    # 技能/能力
    background: Optional[str] = None                 # 背景故事 (精炼后)
    
    # 是否已精炼
    is_refined: bool = False
    
    # 出场信息
    first_appearance: Optional[int] = None           # 首次出场章节
    last_appearance: Optional[int] = None            # 最后出场章节
    appearance_count: int = 0                        # 出场章节数
    appearance_chapters: List[int] = field(default_factory=list)  # 出场章节列表
    
    # 对白相关
    dialogue_count: int = 0                          # 对白数量
    key_dialogues: List[Dict[str, Any]] = field(default_factory=list)  # 关键台词
    
    # 角色弧光
    character_arc: Optional[str] = None              # 角色发展弧线
    
    # 设计相关 (为后续视觉阶段准备)
    design_prompt: Optional[str] = None              # 角色设计提示词
    design_notes: Optional[str] = None               # 设计备注
    
    def __post_init__(self):
        """初始化后处理"""
        # 确保 aliases 不包含主名称
        if self.name in self.aliases:
            self.aliases.remove(self.name)
    
    def add_alias(self, alias: str):
        """添加别名"""
        if alias and alias != self.name and alias not in self.aliases:
            self.aliases.append(alias)
    
    def add_appearance(self, chapter_index: int):
        """记录出场"""
        if chapter_index not in self.appearance_chapters:
            self.appearance_chapters.append(chapter_index)
            self.appearance_count = len(self.appearance_chapters)
            
            if self.first_appearance is None or chapter_index < self.first_appearance:
                self.first_appearance = chapter_index
            if self.last_appearance is None or chapter_index > self.last_appearance:
                self.last_appearance = chapter_index
    
    def add_snippet(self, chapter: int, snippet_type: SnippetType, text: str):
        """添加原始描述片段"""
        if text and text.strip():
            self.raw_snippets.append(RawSnippet(
                chapter=chapter,
                snippet_type=snippet_type,
                text=text.strip()
            ))
    
    def add_dialogue(self, dialogue: str, chapter_index: int, context: str = ""):
        """添加关键对白"""
        self.dialogue_count += 1
        # 只保存重要对白
        if len(dialogue) > 5:  # 过滤太短的对白
            self.key_dialogues.append({
                "text": dialogue,
                "chapter": chapter_index,
                "context": context
            })
            # 限制保存数量
            if len(self.key_dialogues) > 20:
                self.key_dialogues = self.key_dialogues[-20:]
    
    def get_snippets_by_type(self, snippet_type: SnippetType) -> List[RawSnippet]:
        """获取指定类型的片段"""
        return [s for s in self.raw_snippets if s.snippet_type == snippet_type]
    
    def get_all_snippets_text(self) -> str:
        """获取所有片段的文本，用于 LLM 精炼"""
        lines = []
        for snippet in self.raw_snippets:
            lines.append(f"[章节{snippet.chapter}][{snippet.snippet_type.value}] {snippet.text}")
        return "\n".join(lines)
    
    def should_keep(self, min_appearances: int = 2, min_dialogues: int = 3) -> bool:
        """
        判断是否应该保留该角色（过滤一次性角色）
        
        Args:
            min_appearances: 最小出场章节数
            min_dialogues: 最小对白数量
            
        Returns:
            True 表示保留，False 表示过滤
        """
        # 满足任一条件即保留
        if self.appearance_count >= min_appearances:
            return True
        if self.dialogue_count >= min_dialogues:
            return True
        return False
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "aliases": self.aliases,
            "type": self.character_type.value,
            "gender": self.gender,
            "species": self.species,
            "affiliation": self.affiliation,
            "title": self.title,
            "appearance": self.appearance,
            "personality": self.personality,
            "abilities": self.abilities,
            "background": self.background,
            "is_refined": self.is_refined,
            "first_appearance": self.first_appearance,
            "last_appearance": self.last_appearance,
            "appearance_count": self.appearance_count,
            "appearance_chapters": self.appearance_chapters,
            "dialogue_count": self.dialogue_count,
            "key_dialogues": self.key_dialogues[:10],  # 只保留前10个
            "character_arc": self.character_arc,
            "design_prompt": self.design_prompt,
            "design_notes": self.design_notes,
        }
    
    def to_summary_dict(self) -> Dict[str, Any]:
        """转换为摘要字典（用于 LLM 判断）"""
        return {
            "name": self.name,
            "aliases": self.aliases,
            "gender": self.gender,
            "species": self.species,
            "appearance_count": self.appearance_count,
            "dialogue_count": self.dialogue_count,
            "brief": self.appearance[:100] if self.appearance else None
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Character":
        """从字典创建"""
        char = cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            aliases=data.get("aliases", []),
            character_type=CharacterType(data.get("type", "minor")),
            gender=data.get("gender"),
            species=data.get("species"),
            affiliation=data.get("affiliation"),
            title=data.get("title"),
            appearance=data.get("appearance"),
            personality=data.get("personality", []),
            abilities=data.get("abilities", []),
            background=data.get("background"),
            is_refined=data.get("is_refined", False),
            first_appearance=data.get("first_appearance"),
            last_appearance=data.get("last_appearance"),
            appearance_count=data.get("appearance_count", 0),
            appearance_chapters=data.get("appearance_chapters", []),
            dialogue_count=data.get("dialogue_count", 0),
            key_dialogues=data.get("key_dialogues", []),
            character_arc=data.get("character_arc"),
            design_prompt=data.get("design_prompt"),
            design_notes=data.get("design_notes"),
        )
        return char


@dataclass
class Relationship:
    """角色关系"""
    from_character: str        # 关系发起者ID
    to_character: str          # 关系对象ID
    relation_type: RelationType
    
    # 关系详情
    description: Optional[str] = None        # 关系描述
    is_mutual: bool = False                  # 是否双向
    strength: int = 1                        # 关系强度 (1-5)
    
    # 发展信息
    start_chapter: Optional[int] = None      # 关系开始章节
    change_events: List[Dict[str, Any]] = field(default_factory=list)  # 关系变化事件
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "from": self.from_character,
            "to": self.to_character,
            "type": self.relation_type.value,
            "description": self.description,
            "is_mutual": self.is_mutual,
            "strength": self.strength,
            "start_chapter": self.start_chapter,
            "change_events": self.change_events,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Relationship":
        """从字典创建"""
        return cls(
            from_character=data.get("from", ""),
            to_character=data.get("to", ""),
            relation_type=RelationType(data.get("type", "acquaintance")),
            description=data.get("description"),
            is_mutual=data.get("is_mutual", False),
            strength=data.get("strength", 1),
            start_chapter=data.get("start_chapter"),
            change_events=data.get("change_events", []),
        )


@dataclass
class MergeLog:
    """角色合并日志"""
    from_name: str              # 被合并的角色名
    to_name: str                # 合并到的角色名
    reason: str                 # 合并原因
    chapter: Optional[int] = None  # 发现合并的章节
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "from": self.from_name,
            "to": self.to_name,
            "reason": self.reason,
            "chapter": self.chapter,
            "timestamp": self.timestamp
        }


@dataclass 
class FilteredCharacter:
    """被过滤的角色记录"""
    name: str
    appearances: int
    dialogues: int
    reason: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "appearances": self.appearances,
            "dialogues": self.dialogues,
            "reason": self.reason
        }


@dataclass
class CharacterState:
    """人物提取状态"""
    # 输入信息
    chapters_dir: Optional[str] = None
    chapter_count: int = 0
    processed_chapters: int = 0
    
    # 提取结果
    characters: Dict[str, Character] = field(default_factory=dict)
    relationships: List[Relationship] = field(default_factory=list)
    
    # 合并和过滤日志
    merge_logs: List[MergeLog] = field(default_factory=list)
    filtered_characters: List[FilteredCharacter] = field(default_factory=list)
    
    # 统计信息
    total_dialogues: int = 0
    name_mentions: Dict[str, int] = field(default_factory=dict)  # 名字出现次数
    
    # 处理日志
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    # 输出信息
    output_file: Optional[str] = None
    
    def add_character(self, character: Character) -> bool:
        """添加角色（如果不存在）"""
        if character.id not in self.characters:
            self.characters[character.id] = character
            return True
        return False
    
    def get_character(self, char_id: str) -> Optional[Character]:
        """获取角色"""
        return self.characters.get(char_id)
    
    def get_character_by_name(self, name: str) -> Optional[Character]:
        """通过名字查找角色（包括别名）"""
        for char in self.characters.values():
            if char.name == name or name in char.aliases:
                return char
        return None
    
    def find_similar_characters(self, name: str) -> List[Character]:
        """
        查找可能相似的角色（用于 LLM 判断是否同一人）
        
        规则:
        - 姓氏相同
        - 名字有重叠
        """
        similar = []
        for char in self.characters.values():
            # 检查姓氏
            if len(name) >= 2 and len(char.name) >= 2:
                if name[0] == char.name[0]:  # 姓氏相同
                    similar.append(char)
                    continue
            
            # 检查别名
            for alias in char.aliases:
                if name in alias or alias in name:
                    similar.append(char)
                    break
        
        return similar
    
    def add_relationship(self, relationship: Relationship):
        """添加关系"""
        # 检查是否已存在
        for rel in self.relationships:
            if rel.from_character == relationship.from_character and \
               rel.to_character == relationship.to_character and \
               rel.relation_type == relationship.relation_type:
                return  # 已存在，不重复添加
        self.relationships.append(relationship)
    
    def add_merge_log(self, from_name: str, to_name: str, reason: str, chapter: int = None):
        """添加合并日志"""
        self.merge_logs.append(MergeLog(
            from_name=from_name,
            to_name=to_name,
            reason=reason,
            chapter=chapter
        ))
    
    def add_filtered_character(self, name: str, appearances: int, dialogues: int, reason: str):
        """添加过滤记录"""
        self.filtered_characters.append(FilteredCharacter(
            name=name,
            appearances=appearances,
            dialogues=dialogues,
            reason=reason
        ))
    
    def filter_one_time_characters(self, min_appearances: int = 2, min_dialogues: int = 3) -> int:
        """
        过滤一次性角色
        
        Returns:
            过滤的角色数量
        """
        to_remove = []
        for char_id, char in self.characters.items():
            if not char.should_keep(min_appearances, min_dialogues):
                to_remove.append(char_id)
                self.add_filtered_character(
                    name=char.name,
                    appearances=char.appearance_count,
                    dialogues=char.dialogue_count,
                    reason=f"出场{char.appearance_count}章,对白{char.dialogue_count}条,不满足保留条件"
                )
        
        for char_id in to_remove:
            del self.characters[char_id]
        
        return len(to_remove)
    
    def get_unrefined_characters(self) -> List[Character]:
        """获取未精炼的角色列表"""
        return [c for c in self.characters.values() if not c.is_refined]
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "chapters_dir": self.chapters_dir,
            "chapter_count": self.chapter_count,
            "processed_chapters": self.processed_chapters,
            "character_count": len(self.characters),
            "relationship_count": len(self.relationships),
            "filtered_count": len(self.filtered_characters),
            "total_dialogues": self.total_dialogues,
            "characters": {
                char_id: char.to_dict() 
                for char_id, char in self.characters.items()
            },
            "relationships": [rel.to_dict() for rel in self.relationships],
            "merge_logs": [log.to_dict() for log in self.merge_logs],
            "filtered_characters": [fc.to_dict() for fc in self.filtered_characters],
            "name_mentions": self.name_mentions,
            "output_file": self.output_file,
            "messages": self.messages,
            "errors": self.errors,
        }
    
    def get_summary(self) -> Dict[str, Any]:
        """获取摘要信息"""
        # 按类型统计角色
        type_counts = {}
        for char in self.characters.values():
            t = char.character_type.value
            type_counts[t] = type_counts.get(t, 0) + 1
        
        # 按出场次数排序
        top_characters = sorted(
            self.characters.values(),
            key=lambda c: c.appearance_count,
            reverse=True
        )[:10]
        
        return {
            "total_characters": len(self.characters),
            "characters_by_type": type_counts,
            "total_relationships": len(self.relationships),
            "processed_chapters": self.processed_chapters,
            "total_dialogues": self.total_dialogues,
            "filtered_one_time": len(self.filtered_characters),
            "merge_count": len(self.merge_logs),
            "top_characters": [
                {
                    "name": c.name,
                    "type": c.character_type.value,
                    "appearances": c.appearance_count,
                    "dialogues": c.dialogue_count,
                    "is_refined": c.is_refined,
                }
                for c in top_characters
            ]
        }
    
    def reset(self):
        """重置状态"""
        self.chapters_dir = None
        self.chapter_count = 0
        self.processed_chapters = 0
        self.characters = {}
        self.relationships = []
        self.merge_logs = []
        self.filtered_characters = []
        self.total_dialogues = 0
        self.name_mentions = {}
        self.messages = []
        self.errors = []
        self.output_file = None
