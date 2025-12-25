"""
📖 数据模型定义

定义人物提取所需的数据结构：
- CharacterType: 角色类型枚举
- RelationType: 关系类型枚举
- Character: 角色信息数据类
- Relationship: 角色关系数据类
- CharacterState: 提取状态数据类
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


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
    
    # 描述信息
    appearance: Optional[str] = None                 # 外貌描述
    personality: List[str] = field(default_factory=list)  # 性格特点
    abilities: List[str] = field(default_factory=list)    # 技能/能力
    background: Optional[str] = None                 # 背景故事
    
    # 出场信息
    first_appearance: Optional[int] = None           # 首次出场章节
    last_appearance: Optional[int] = None            # 最后出场章节
    appearance_count: int = 0                        # 出场次数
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
    
    def add_dialogue(self, dialogue: str, chapter_index: int, context: str = ""):
        """添加关键对白"""
        self.dialogue_count += 1
        # 只保存重要对白
        if len(dialogue) > 10:  # 过滤太短的对白
            self.key_dialogues.append({
                "text": dialogue,
                "chapter": chapter_index,
                "context": context
            })
            # 限制保存数量
            if len(self.key_dialogues) > 20:
                self.key_dialogues = self.key_dialogues[-20:]
    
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
class CharacterState:
    """人物提取状态"""
    # 输入信息
    chapters_dir: Optional[str] = None
    chapter_count: int = 0
    processed_chapters: int = 0
    
    # 提取结果
    characters: Dict[str, Character] = field(default_factory=dict)
    relationships: List[Relationship] = field(default_factory=list)
    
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
    
    def add_relationship(self, relationship: Relationship):
        """添加关系"""
        # 检查是否已存在
        for rel in self.relationships:
            if rel.from_character == relationship.from_character and \
               rel.to_character == relationship.to_character and \
               rel.relation_type == relationship.relation_type:
                return  # 已存在，不重复添加
        self.relationships.append(relationship)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "chapters_dir": self.chapters_dir,
            "chapter_count": self.chapter_count,
            "processed_chapters": self.processed_chapters,
            "character_count": len(self.characters),
            "relationship_count": len(self.relationships),
            "total_dialogues": self.total_dialogues,
            "characters": {
                char_id: char.to_dict() 
                for char_id, char in self.characters.items()
            },
            "relationships": [rel.to_dict() for rel in self.relationships],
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
            "top_characters": [
                {
                    "name": c.name,
                    "type": c.character_type.value,
                    "appearances": c.appearance_count,
                    "dialogues": c.dialogue_count,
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
        self.total_dialogues = 0
        self.name_mentions = {}
        self.messages = []
        self.errors = []
        self.output_file = None

