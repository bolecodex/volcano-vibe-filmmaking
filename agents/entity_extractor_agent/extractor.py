# -*- coding: utf-8 -*-
"""
🔍 核心提取器

实现从小说内容中提取角色和道具的核心逻辑
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from langchain_core.messages import HumanMessage, SystemMessage
from langsmith import traceable

from agents.entity_extractor_agent.models import (
    ExtractedCharacter,
    ExtractedItem,
    EntityRelationship,
    ExtractionState,
)
from agents.entity_extractor_agent.prompts import (
    SYSTEM_PROMPT,
    BATCH_EXTRACTION_PROMPT,
    CHARACTER_ANALYSIS_PROMPT,
    ITEM_ANALYSIS_PROMPT,
    CHARACTER_PROMPT_GENERATION,
    ITEM_PROMPT_GENERATION,
    DEFAULT_STYLE_CONTEXT,
)


class EntityExtractor:
    """
    实体提取器
    
    从小说内容中提取角色和道具信息
    
    工作流程:
    1. 加载内容
    2. 批量提取（一次 LLM 调用提取所有实体）
    3. 解析结果
    4. 生成提示词（如需要）
    """
    
    def __init__(
        self,
        llm,
        streaming: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
        max_content_length: int = 30000,
    ):
        """
        初始化提取器
        
        Args:
            llm: LangChain LLM 实例
            streaming: 是否启用流式输出
            on_token: Token 回调函数
            max_content_length: 最大内容长度（超过会截断）
        """
        self.llm = llm
        self.streaming = streaming
        self.on_token = on_token
        self.max_content_length = max_content_length
        
        # 状态
        self.state = ExtractionState()
    
    def load_content(self, content: str, source_file: Optional[str] = None) -> Dict[str, Any]:
        """
        加载小说内容
        
        Args:
            content: 小说文本内容
            source_file: 源文件路径（可选）
            
        Returns:
            加载结果
        """
        self.state.reset()
        
        # 截断过长内容
        if len(content) > self.max_content_length:
            content = content[:self.max_content_length]
            self.state.errors.append(f"内容过长，已截断至 {self.max_content_length} 字符")
        
        self.state.content = content
        self.state.content_length = len(content)
        self.state.source_file = source_file
        self.state.is_loaded = True
        
        return {
            "success": True,
            "content_length": self.state.content_length,
            "source_file": source_file,
        }
    
    def load_file(self, file_path: str) -> Dict[str, Any]:
        """
        从文件加载内容
        
        Args:
            file_path: 文件路径
            
        Returns:
            加载结果
        """
        path = Path(file_path)
        if not path.exists():
            return {"success": False, "error": f"文件不存在: {file_path}"}
        
        try:
            content = path.read_text(encoding="utf-8")
            return self.load_content(content, str(path))
        except Exception as e:
            return {"success": False, "error": f"读取文件失败: {str(e)}"}
    
    def set_style(
        self,
        style_prompt: str = "",
        negative_prompt: str = "",
        style_name: str = "",
        style_description: str = "",
    ):
        """
        设置风格
        
        Args:
            style_prompt: 风格提示词
            negative_prompt: 负向提示词
            style_name: 风格名称
            style_description: 详细风格描述（用于 prompt 的"风格"字段）
        """
        self.state.style_prompt = style_prompt
        self.state.negative_prompt = negative_prompt
        self.state.style_name = style_name
        self.state.style_description = style_description
    
    def _get_style_context(self) -> str:
        """获取风格上下文（与场景提取保持一致的格式）"""
        if self.state.style_prompt or self.state.style_description:
            context = f"风格名称: {self.state.style_name or '自定义风格'}\n"
            
            # 优先使用 style_description，与场景提取保持一致
            if self.state.style_description:
                context += f"style_description: {self.state.style_description}\n"
            elif self.state.style_name:
                context += f"style_description: {self.state.style_name}\n"
            
            if self.state.style_prompt:
                context += f"提示词: {self.state.style_prompt}\n"
            if self.state.negative_prompt:
                context += f"负向提示词: {self.state.negative_prompt}\n"
            return context
        return DEFAULT_STYLE_CONTEXT
    
    def _parse_json_response(self, response: str) -> Optional[Dict]:
        """
        解析 LLM 返回的 JSON
        
        Args:
            response: LLM 响应文本
            
        Returns:
            解析后的字典，失败返回 None
        """
        # 尝试提取 JSON 块
        json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            # 尝试直接解析
            json_str = response.strip()
        
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            # 尝试修复常见问题
            try:
                # 移除可能的注释
                json_str = re.sub(r'//.*$', '', json_str, flags=re.MULTILINE)
                # 移除尾随逗号
                json_str = re.sub(r',\s*([}\]])', r'\1', json_str)
                return json.loads(json_str)
            except:
                return None
    
    def _enforce_style_consistency(self):
        """
        强制统一所有角色和道具 prompt 中的风格字段
        
        LLM 有时不遵守"原样复制 style_description"的指令，
        会自行编造不同的风格描述。此方法在解析后强制替换，
        确保所有实体与场景使用完全一致的风格。
        """
        # 获取正确的 style_description
        correct_style = self.state.style_description
        if not correct_style and self.state.style_name:
            correct_style = self.state.style_name
        if not correct_style:
            return
        
        fixed_count = 0
        
        for char in self.state.characters:
            if char.prompt:
                original = char.prompt
                new_prompt = re.sub(
                    r'风格[：:]\s*[^\n]+',
                    f'风格：{correct_style}',
                    char.prompt,
                    count=1
                )
                if new_prompt != original:
                    char.prompt = new_prompt
                    fixed_count += 1
        
        for item in self.state.items:
            if item.prompt:
                original = item.prompt
                new_prompt = re.sub(
                    r'风格[：:]\s*[^\n]+',
                    f'风格：{correct_style}',
                    item.prompt,
                    count=1
                )
                if new_prompt != original:
                    item.prompt = new_prompt
                    fixed_count += 1
        
        if fixed_count > 0:
            print(f"   🎨 [风格统一] 已修正 {fixed_count} 个实体的风格描述 → {correct_style[:30]}...")
    
    @traceable(name="EntityExtractor.extract", run_type="chain")
    def extract(self) -> Dict[str, Any]:
        """
        执行提取（批量模式）
        
        Returns:
            提取结果
        """
        if not self.state.is_loaded:
            return {"success": False, "error": "请先加载内容"}
        
        # 构建提示词
        style_context = self._get_style_context()
        prompt = BATCH_EXTRACTION_PROMPT.format(
            content=self.state.content,
            style_context=style_context,
        )
        
        # 调用 LLM
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]
        
        try:
            if self.streaming and self.on_token:
                # 流式输出
                response_text = ""
                for chunk in self.llm.stream(messages):
                    if hasattr(chunk, 'content'):
                        response_text += chunk.content
                        self.on_token(chunk.content)
            else:
                response = self.llm.invoke(messages)
                response_text = response.content
            
            # 解析结果
            result = self._parse_json_response(response_text)
            if not result:
                self.state.errors.append("无法解析 LLM 返回的 JSON")
                return {
                    "success": False,
                    "error": "无法解析 LLM 返回的 JSON",
                    "raw_response": response_text[:500],
                }
            
            # 处理角色
            characters_data = result.get("characters", [])
            for char_data in characters_data:
                character = ExtractedCharacter.from_dict(char_data)
                self.state.characters.append(character)
            
            # 处理道具
            items_data = result.get("items", [])
            for item_data in items_data:
                item = ExtractedItem.from_dict(item_data)
                self.state.items.append(item)
            
            # 处理关联关系
            relationships_data = result.get("relationships", [])
            for rel_data in relationships_data:
                # 将 character/item 格式转换为 source/target 格式
                character_name = rel_data.get("character", "")
                item_name = rel_data.get("item", "")
                
                if character_name and item_name:
                    relationship = EntityRelationship(
                        source_type="character",
                        source_name=character_name,
                        target_type="item",
                        target_name=item_name,
                        relationship=rel_data.get("relationship", "OWNS"),
                        description=rel_data.get("description", ""),
                    )
                    self.state.relationships.append(relationship)
                    
                    # 更新道具的 owner_name
                    for item in self.state.items:
                        if item.name == item_name and not item.owner_name:
                            item.owner_name = character_name
            
            self.state.is_extracted = True
            
            # 后处理：强制统一所有 prompt 中的风格字段
            self._enforce_style_consistency()
            
            return {
                "success": True,
                "characters_count": len(self.state.characters),
                "items_count": len(self.state.items),
                "relationships_count": len(self.state.relationships),
            }
            
        except Exception as e:
            self.state.errors.append(str(e))
            return {"success": False, "error": str(e)}
    
    @traceable(name="EntityExtractor.analyze_character", run_type="chain")
    def analyze_character(self, character_name: str) -> Dict[str, Any]:
        """
        深度分析单个角色
        
        Args:
            character_name: 角色名称
            
        Returns:
            分析结果
        """
        if not self.state.is_loaded:
            return {"success": False, "error": "请先加载内容"}
        
        prompt = CHARACTER_ANALYSIS_PROMPT.format(
            content=self.state.content,
            character_name=character_name,
        )
        
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]
        
        try:
            response = self.llm.invoke(messages)
            result = self._parse_json_response(response.content)
            
            if result:
                character = ExtractedCharacter.from_dict(result)
                return {"success": True, "character": character}
            else:
                return {"success": False, "error": "无法解析响应"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @traceable(name="EntityExtractor.analyze_item", run_type="chain")
    def analyze_item(self, item_name: str) -> Dict[str, Any]:
        """
        深度分析单个道具
        
        Args:
            item_name: 道具名称
            
        Returns:
            分析结果
        """
        if not self.state.is_loaded:
            return {"success": False, "error": "请先加载内容"}
        
        prompt = ITEM_ANALYSIS_PROMPT.format(
            content=self.state.content,
            item_name=item_name,
        )
        
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]
        
        try:
            response = self.llm.invoke(messages)
            result = self._parse_json_response(response.content)
            
            if result:
                item = ExtractedItem.from_dict(result)
                return {"success": True, "item": item}
            else:
                return {"success": False, "error": "无法解析响应"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def generate_character_prompt(
        self,
        character: ExtractedCharacter,
        style_context: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        为角色生成绘画提示词
        
        Args:
            character: 角色对象
            style_context: 风格上下文（可选）
            
        Returns:
            生成结果
        """
        context = style_context or self._get_style_context()
        
        prompt = CHARACTER_PROMPT_GENERATION.format(
            name=character.name,
            gender=character.gender,
            age=character.age,
            appearance=character.appearance,
            personality=character.personality,
            abilities=character.abilities,
            style_context=context,
        )
        
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]
        
        try:
            response = self.llm.invoke(messages)
            result = self._parse_json_response(response.content)
            
            if result:
                character.prompt = result.get("prompt", "")
                character.prompt_cn = result.get("prompt_cn", "")
                character.negative_prompt = result.get("negative_prompt", "")
                return {"success": True, "character": character}
            else:
                return {"success": False, "error": "无法解析响应"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def generate_item_prompt(
        self,
        item: ExtractedItem,
        style_context: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        为道具生成绘画提示词
        
        Args:
            item: 道具对象
            style_context: 风格上下文（可选）
            
        Returns:
            生成结果
        """
        context = style_context or self._get_style_context()
        
        prompt = ITEM_PROMPT_GENERATION.format(
            name=item.name,
            category=item.category,
            description=item.description,
            abilities=item.abilities,
            style_context=context,
        )
        
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]
        
        try:
            response = self.llm.invoke(messages)
            result = self._parse_json_response(response.content)
            
            if result:
                item.prompt = result.get("prompt", "")
                item.prompt_cn = result.get("prompt_cn", "")
                item.negative_prompt = result.get("negative_prompt", "")
                return {"success": True, "item": item}
            else:
                return {"success": False, "error": "无法解析响应"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def get_characters(self) -> List[ExtractedCharacter]:
        """获取提取的角色列表"""
        return self.state.characters
    
    def get_items(self) -> List[ExtractedItem]:
        """获取提取的道具列表"""
        return self.state.items
    
    def get_relationships(self) -> List[EntityRelationship]:
        """获取关联关系列表"""
        return self.state.relationships
    
    def find_character_by_name(self, name: str) -> Optional[ExtractedCharacter]:
        """根据名称查找角色"""
        for char in self.state.characters:
            if char.name == name or name in char.aliases:
                return char
        return None
    
    def find_item_by_name(self, name: str) -> Optional[ExtractedItem]:
        """根据名称查找道具"""
        for item in self.state.items:
            if item.name == name or name in item.aliases:
                return item
        return None
    
    def link_item_to_character(self, item_name: str, character_name: str) -> bool:
        """
        建立道具与角色的关联
        
        Args:
            item_name: 道具名称
            character_name: 角色名称
            
        Returns:
            是否成功
        """
        item = self.find_item_by_name(item_name)
        char = self.find_character_by_name(character_name)
        
        if item and char:
            item.owner_name = character_name
            if char.db_character_id:
                item.owner_character_id = char.db_character_id
            return True
        return False
    
    def format_output(self) -> str:
        """
        格式化输出结果
        
        Returns:
            格式化的文本
        """
        lines = []
        lines.append("=" * 60)
        lines.append("📚 实体提取结果")
        lines.append("=" * 60)
        
        # 角色部分
        lines.append(f"\n🎭 角色 ({len(self.state.characters)} 个)")
        lines.append("-" * 40)
        
        role_emoji = {
            "protagonist": "⭐",
            "supporting": "🌟",
            "minor": "👤",
            "extra": "👥",
        }
        
        for char in self.state.characters:
            emoji = role_emoji.get(char.role_type, "👤")
            lines.append(f"\n{emoji} **{char.name}** ({char.gender}, {char.age or '年龄未知'})")
            lines.append(f"   类型: {char.role_type}")
            if char.personality:
                p = char.personality[:50] + "..." if len(char.personality) > 50 else char.personality
                lines.append(f"   性格: {p}")
            if char.appearance:
                a = char.appearance[:50] + "..." if len(char.appearance) > 50 else char.appearance
                lines.append(f"   外貌: {a}")
            if char.prompt:
                lines.append(f"   提示词: {char.prompt[:60]}...")
        
        # 道具部分
        lines.append(f"\n\n🗡️ 道具 ({len(self.state.items)} 个)")
        lines.append("-" * 40)
        
        category_emoji = {
            "weapon": "⚔️",
            "equipment": "🛡️",
            "artifact": "💎",
            "tool": "[TOOL]",
            "consumable": "🧪",
            "vehicle": "🚗",
            "other": "📦",
        }
        
        for item in self.state.items:
            emoji = category_emoji.get(item.category, "📦")
            lines.append(f"\n{emoji} **{item.name}** ({item.category})")
            lines.append(f"   重要程度: {item.significance}")
            if item.owner_name:
                lines.append(f"   持有者: {item.owner_name}")
            if item.description:
                d = item.description[:50] + "..." if len(item.description) > 50 else item.description
                lines.append(f"   描述: {d}")
            if item.prompt:
                lines.append(f"   提示词: {item.prompt[:60]}...")
        
        # 关联关系部分
        if self.state.relationships:
            lines.append(f"\n\n🔗 关联关系 ({len(self.state.relationships)} 条)")
            lines.append("-" * 40)
            for rel in self.state.relationships:
                lines.append(f"   {rel.source_name} → {rel.relationship} → {rel.target_name}")
        
        return "\n".join(lines)

