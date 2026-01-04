"""
🎭 CharacterExtractionAgent 主类

小说章节角色信息提取与绘画提示词生成专家：
- 从小说文本中精准识别并提取角色信息
- 自动生成结构化JSON数据
- 为每个角色生成专业的AI绘画提示词
"""

import json
import re
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from langchain_core.messages import SystemMessage, HumanMessage

from core.config import LLMConfig, get_llm_config, create_llm
from .prompts import AGENT_SYSTEM_PROMPT


@dataclass
class ExtractedCharacter:
    """提取的角色信息"""
    name: str  # 主要名称
    aliases: List[str] = field(default_factory=list)  # 别名列表
    gender: str = "未知"  # 性别：男/女/未知
    species: Optional[str] = None  # 种族
    appearance: Optional[str] = None  # 外貌描述
    personality: List[str] = field(default_factory=list)  # 性格关键词
    dialogues: List[str] = field(default_factory=list)  # 代表对白
    actions: Optional[str] = None  # 本章行为概述

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "aliases": self.aliases,
            "gender": self.gender,
            "species": self.species if self.species else "null",
            "appearance": self.appearance if self.appearance else "null",
            "personality": self.personality if self.personality else [],
            "dialogues": self.dialogues if self.dialogues else [],
            "actions": self.actions if self.actions else "null"
        }


@dataclass
class ExtractionResult:
    """提取结果"""
    characters: List[ExtractedCharacter] = field(default_factory=list)
    characters_json: str = ""  # 角色信息JSON
    art_prompts: str = ""  # 绘画提示词
    raw_response: str = ""  # 原始响应


class CharacterExtractionAgent:
    """
    小说章节角色信息提取与绘画提示词生成Agent
    
    功能：
    1. 模式A：从小说文本中提取角色信息，输出JSON
    2. 模式B：为角色生成AI绘画提示词
    3. 两步流程：先提取后生成提示词
    """

    # 默认风格描述（使用风格库的 description 格式）
    DEFAULT_STYLE = "写实风格（逼真纹理，自然光照，细节丰富，高清画质）"
    
    def __init__(
        self,
        llm_config: Optional[LLMConfig] = None,
        style: str = None,  # 绘画风格（使用完整的风格描述）
        verbose: bool = True,
        progress_callback: Optional[callable] = None
    ):
        """
        初始化Agent
        
        Args:
            llm_config: LLM配置，不传则使用全局配置
            style: 绘画风格（使用完整的风格描述，如风格库中的 description）
            verbose: 是否输出详细日志
            progress_callback: 进度回调函数
        """
        self.verbose = verbose
        self.progress_callback = progress_callback
        self.style = style or self.DEFAULT_STYLE
        
        # 使用项目全局配置初始化LLM
        config = llm_config or get_llm_config()
        self.llm = create_llm(config)
        
        self._log(f"🎭 CharacterExtractionAgent 初始化完成 (风格: {self.style}, 模型: {config.model})")

    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        if self.progress_callback:
            self.progress_callback(message)

    def extract_characters(
        self,
        novel_text: str,
        style: Optional[str] = None,
        mode: str = "both"  # "both" | "json_only" | "prompts_only"
    ) -> ExtractionResult:
        """
        从小说文本中提取角色信息
        
        Args:
            novel_text: 小说章节文本
            style: 绘画风格（可选，覆盖默认值）
            mode: 执行模式
                - "both": 两步流程（默认）
                - "json_only": 仅提取角色信息
                - "prompts_only": 仅生成绘画提示词
                
        Returns:
            ExtractionResult: 提取结果
        """
        use_style = style or self.style
        self._log(f"📖 开始处理小说文本 (模式: {mode}, 风格: {use_style})")
        self._log(f"   文本长度: {len(novel_text)} 字符")
        
        # 构建用户消息
        if mode == "prompts_only":
            user_message = f"""请仅执行模式B（绘画提示词生成）。

绘画风格：{use_style}

角色描述信息：
{novel_text}

请为每个角色生成绘画提示词。"""
        else:
            user_message = f"""请处理以下小说章节文本：

{novel_text}

"""
            if mode == "json_only":
                user_message += "请仅执行模式A（角色信息提取），只输出JSON格式的角色数据。"
            else:
                user_message += f"""请按两步流程执行：
1. 步骤1：模式A - 提取角色信息，输出JSON
2. 步骤2：模式B - 生成绘画提示词（风格：{use_style}）"""

        # 调用LLM
        messages = [
            SystemMessage(content=AGENT_SYSTEM_PROMPT),
            HumanMessage(content=user_message)
        ]
        
        self._log("🤖 正在调用LLM...")
        response = self.llm.invoke(messages)
        raw_response = response.content
        
        self._log(f"✅ LLM响应完成，长度: {len(raw_response)} 字符")
        
        # 解析结果
        result = self._parse_response(raw_response, mode)
        result.raw_response = raw_response
        
        self._log(f"📊 提取完成: {len(result.characters)} 个角色")
        
        return result

    def _parse_response(self, response: str, mode: str) -> ExtractionResult:
        """解析LLM响应"""
        result = ExtractionResult()
        
        # 提取JSON部分
        json_match = re.search(r'```json\s*([\s\S]*?)\s*```', response)
        if json_match:
            json_str = json_match.group(1)
            result.characters_json = json_str
            
            try:
                characters_data = json.loads(json_str)
                for char_data in characters_data:
                    char = ExtractedCharacter(
                        name=char_data.get("name", ""),
                        aliases=char_data.get("aliases", []),
                        gender=char_data.get("gender", "未知"),
                        species=char_data.get("species") if char_data.get("species") != "null" else None,
                        appearance=char_data.get("appearance") if char_data.get("appearance") != "null" else None,
                        personality=char_data.get("personality", []) if char_data.get("personality") else [],
                        dialogues=char_data.get("dialogues", []) if char_data.get("dialogues") else [],
                        actions=char_data.get("actions") if char_data.get("actions") != "null" else None
                    )
                    result.characters.append(char)
            except json.JSONDecodeError as e:
                self._log(f"⚠️ JSON解析失败: {e}")
        
        # 提取绘画提示词部分
        prompts_match = re.search(r'--- 角色绘画提示词 ---\s*([\s\S]*?)\s*--- 绘画提示词结束 ---', response)
        if prompts_match:
            result.art_prompts = prompts_match.group(1).strip()
        elif mode == "prompts_only":
            # 如果是仅提示词模式，整个响应可能就是提示词
            result.art_prompts = response.strip()
        
        return result

    def generate_art_prompts(
        self,
        characters: List[ExtractedCharacter],
        style: Optional[str] = None
    ) -> str:
        """
        为已提取的角色生成绘画提示词
        
        Args:
            characters: 角色列表
            style: 绘画风格
            
        Returns:
            绘画提示词文本
        """
        use_style = style or self.style
        
        # 构建角色描述
        char_descriptions = []
        for char in characters:
            desc = f"角色名：{char.name}"
            if char.gender != "未知":
                desc += f"，性别：{char.gender}"
            if char.appearance:
                desc += f"，外貌：{char.appearance}"
            if char.personality:
                desc += f"，性格：{'、'.join(char.personality)}"
            char_descriptions.append(desc)
        
        descriptions_text = "\n".join(char_descriptions)
        
        # 调用模式B
        result = self.extract_characters(
            descriptions_text,
            style=use_style,
            mode="prompts_only"
        )
        
        return result.art_prompts

    def process(self, novel_text: str, style: Optional[str] = None) -> ExtractionResult:
        """
        处理小说文本的便捷方法（两步流程）
        
        Args:
            novel_text: 小说章节文本
            style: 绘画风格（可选）
            
        Returns:
            ExtractionResult: 完整提取结果
        """
        return self.extract_characters(novel_text, style=style, mode="both")

    def extract_json_only(self, novel_text: str) -> ExtractionResult:
        """
        仅提取角色信息（模式A）
        
        Args:
            novel_text: 小说章节文本
            
        Returns:
            ExtractionResult: 仅包含角色JSON的结果
        """
        return self.extract_characters(novel_text, mode="json_only")

    def get_characters_as_dict(self, result: ExtractionResult) -> List[Dict[str, Any]]:
        """将角色列表转换为字典列表"""
        return [char.to_dict() for char in result.characters]
