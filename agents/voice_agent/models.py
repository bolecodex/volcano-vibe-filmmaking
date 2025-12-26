"""
📖 配音 Agent 数据模型定义

定义配音描述词生成所需的数据结构：
- VoiceProfile: 角色声线档案（11个固定字段）
- PerformanceParams: 表演参数（6个字段）
- DialogueClip: 台词片段
- VoiceScript: 完整配音描述词
- VoiceState: 状态管理
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime


class PitchRange(Enum):
    """音域"""
    HIGH = "高音区"
    MID_HIGH = "中高音区"
    MID = "中音区"
    MID_LOW = "中低音区"
    LOW = "低音区"


class Resonance(Enum):
    """共鸣位置"""
    HEAD = "头腔共鸣为主"
    ORAL = "口腔共鸣为主"
    CHEST = "胸腔共鸣为主"
    ORAL_CHEST = "口腔+胸腔混合"
    HEAD_ORAL = "头腔+口腔混合"


class DialogueType(Enum):
    """台词类型"""
    DIALOGUE = "对白"
    OS = "OS"  # 画外音/内心独白
    VO = "VO"  # 旁白
    NARRATION = "旁白"


@dataclass
class VoiceProfile:
    """
    角色声线档案
    
    11个固定字段，定义角色的声音特征。
    同一角色在所有台词中保持一致。
    """
    character_name: str                    # 角色名
    gender: str                            # 性别
    age: str                               # 年龄
    pitch_range: str                       # 音域
    resonance: str                         # 共鸣位置
    timbre: str                            # 音色质感
    vocal_state: str                       # 声带状态
    breathiness: str                       # 气声比例
    articulation: str                      # 咬字风格
    character_aura: str                    # 角色气质
    speech_style: str                      # 口吻类型
    forbidden: List[str] = field(default_factory=list)  # 禁忌项
    
    def to_inline_str(self) -> str:
        """转换为单行字符串格式（用于配音描述词）"""
        forbidden_str = "、".join(self.forbidden) if self.forbidden else "无"
        return (
            f"{self.character_name}｜{self.gender}，{self.age}，"
            f"{self.pitch_range}，{self.resonance}，{self.timbre}，"
            f"{self.vocal_state}，{self.breathiness}，{self.articulation}，"
            f"{self.character_aura}，{self.speech_style}，禁忌：{forbidden_str}"
        )
    
    def to_markdown(self) -> str:
        """转换为 Markdown 格式"""
        forbidden_str = "、".join(self.forbidden) if self.forbidden else "无"
        return f"""### 【角色声线档案】
- **角色名**：{self.character_name}
- **性别/年龄**：{self.gender}，{self.age}
- **音域**：{self.pitch_range}
- **共鸣位置**：{self.resonance}
- **音色质感**：{self.timbre}
- **声带状态**：{self.vocal_state}
- **气声比例**：{self.breathiness}
- **咬字风格**：{self.articulation}
- **角色气质**：{self.character_aura}
- **口吻类型**：{self.speech_style}
- **禁忌项**：{forbidden_str}"""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "character_name": self.character_name,
            "gender": self.gender,
            "age": self.age,
            "pitch_range": self.pitch_range,
            "resonance": self.resonance,
            "timbre": self.timbre,
            "vocal_state": self.vocal_state,
            "breathiness": self.breathiness,
            "articulation": self.articulation,
            "character_aura": self.character_aura,
            "speech_style": self.speech_style,
            "forbidden": self.forbidden,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VoiceProfile":
        return cls(
            character_name=data.get("character_name", ""),
            gender=data.get("gender", ""),
            age=data.get("age", ""),
            pitch_range=data.get("pitch_range", ""),
            resonance=data.get("resonance", ""),
            timbre=data.get("timbre", ""),
            vocal_state=data.get("vocal_state", ""),
            breathiness=data.get("breathiness", ""),
            articulation=data.get("articulation", ""),
            character_aura=data.get("character_aura", ""),
            speech_style=data.get("speech_style", ""),
            forbidden=data.get("forbidden", []),
        )


@dataclass
class PerformanceParams:
    """
    表演参数
    
    6个字段，根据台词情境动态变化。
    """
    emotion: str                           # 情绪
    speed: str                             # 语速
    intonation: str                        # 语调
    breath: str                            # 气息
    volume: str                            # 音量
    emphasis: str                          # 重音
    
    def to_inline_str(self) -> str:
        """转换为单行字符串格式"""
        return (
            f"情绪：{self.emotion}｜语速：{self.speed}｜语调：{self.intonation}｜"
            f"气息：{self.breath}｜音量：{self.volume}｜重音：{self.emphasis}"
        )
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "emotion": self.emotion,
            "speed": self.speed,
            "intonation": self.intonation,
            "breath": self.breath,
            "volume": self.volume,
            "emphasis": self.emphasis,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PerformanceParams":
        return cls(
            emotion=data.get("emotion", "平静"),
            speed=data.get("speed", "中等"),
            intonation=data.get("intonation", "平稳"),
            breath=data.get("breath", "平稳轻柔"),
            volume=data.get("volume", "正常"),
            emphasis=data.get("emphasis", "无明显重音"),
        )


@dataclass
class DialogueClip:
    """
    台词片段
    
    从剧本中提取的单条台词及其上下文。
    """
    clip_index: int                        # Clip序号
    scene_desc: str                        # 场景简述
    character_name: str                    # 角色名
    dialogue_text: str                     # 台词内容
    dialogue_type: str = "对白"            # 台词类型：对白/OS/VO/旁白
    context: str = ""                      # 上下文
    bracket_hint: str = ""                 # 括号提示（情绪/动作）
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "clip_index": self.clip_index,
            "scene_desc": self.scene_desc,
            "character_name": self.character_name,
            "dialogue_text": self.dialogue_text,
            "dialogue_type": self.dialogue_type,
            "context": self.context,
            "bracket_hint": self.bracket_hint,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DialogueClip":
        return cls(
            clip_index=data.get("clip_index", 0),
            scene_desc=data.get("scene_desc", ""),
            character_name=data.get("character_name", ""),
            dialogue_text=data.get("dialogue_text", ""),
            dialogue_type=data.get("dialogue_type", "对白"),
            context=data.get("context", ""),
            bracket_hint=data.get("bracket_hint", ""),
        )


@dataclass
class VoiceScript:
    """
    完整配音描述词
    
    包含风格、注意事项、角色声线、表演参数、台词。
    """
    clip: DialogueClip                     # 台词片段
    style: str                             # 风格（从整体风格.md提取）
    notice: str                            # 注意事项
    voice_profile_str: str                 # 角色声线（全量展开的字符串）
    performance: PerformanceParams         # 表演参数
    
    def to_markdown(self) -> str:
        """转换为 Markdown 格式"""
        lines = [
            f"================ Clip {self.clip.clip_index}（{self.clip.scene_desc}） ================"
        ]
        if self.style:
            lines.append(f"**风格**：{self.style}")
        lines.append(f"**注意事项**：{self.notice}")
        lines.append(f"**角色声线**：{self.voice_profile_str}")
        lines.append(f"**表演参数**：{self.performance.to_inline_str()}")
        lines.append(f"**台词**：「{self.clip.dialogue_text}」")
        return "\n".join(lines)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "clip": self.clip.to_dict(),
            "style": self.style,
            "notice": self.notice,
            "voice_profile_str": self.voice_profile_str,
            "performance": self.performance.to_dict(),
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VoiceScript":
        return cls(
            clip=DialogueClip.from_dict(data.get("clip", {})),
            style=data.get("style", ""),
            notice=data.get("notice", ""),
            voice_profile_str=data.get("voice_profile_str", ""),
            performance=PerformanceParams.from_dict(data.get("performance", {})),
        )


@dataclass
class VoiceState:
    """配音描述词生成状态"""
    # 输入信息
    screenplay_path: Optional[str] = None
    screenplay_content: str = ""
    screenplay_json: Optional[Dict[str, Any]] = None  # 原始 JSON 剧本数据
    style_anchor: str = ""                 # 整体风格
    
    # 角色声线档案
    voice_profiles: Dict[str, VoiceProfile] = field(default_factory=dict)
    
    # 台词列表
    dialogues: List[DialogueClip] = field(default_factory=list)
    
    # 配音描述词
    voice_scripts: List[VoiceScript] = field(default_factory=list)
    
    # 处理进度
    processed_clips: int = 0
    total_clips: int = 0
    
    # 日志
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    # 输出信息
    output_file: Optional[str] = None
    
    def add_voice_profile(self, profile: VoiceProfile):
        """添加角色声线档案"""
        self.voice_profiles[profile.character_name] = profile
    
    def get_voice_profile(self, character_name: str) -> Optional[VoiceProfile]:
        """获取角色声线档案"""
        return self.voice_profiles.get(character_name)
    
    def add_dialogue(self, dialogue: DialogueClip):
        """添加台词"""
        self.dialogues.append(dialogue)
        self.total_clips = len(self.dialogues)
    
    def add_voice_script(self, script: VoiceScript):
        """添加配音描述词"""
        self.voice_scripts.append(script)
        self.processed_clips = len(self.voice_scripts)
    
    def get_summary(self) -> Dict[str, Any]:
        """获取摘要"""
        return {
            "screenplay_path": self.screenplay_path,
            "style_anchor": self.style_anchor,
            "voice_profiles_count": len(self.voice_profiles),
            "total_dialogues": len(self.dialogues),
            "processed_clips": self.processed_clips,
            "voice_scripts_count": len(self.voice_scripts),
            "characters": list(self.voice_profiles.keys()),
        }
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "screenplay_path": self.screenplay_path,
            "screenplay_json": self.screenplay_json,
            "style_anchor": self.style_anchor,
            "voice_profiles": {
                name: profile.to_dict() 
                for name, profile in self.voice_profiles.items()
            },
            "dialogues": [d.to_dict() for d in self.dialogues],
            "voice_scripts": [s.to_dict() for s in self.voice_scripts],
            "processed_clips": self.processed_clips,
            "total_clips": self.total_clips,
            "messages": self.messages,
            "errors": self.errors,
            "output_file": self.output_file,
        }
    
    def reset(self):
        """重置状态"""
        self.screenplay_path = None
        self.screenplay_content = ""
        self.screenplay_json = None
        self.style_anchor = ""
        self.voice_profiles = {}
        self.dialogues = []
        self.voice_scripts = []
        self.processed_clips = 0
        self.total_clips = 0
        self.messages = []
        self.errors = []
        self.output_file = None
