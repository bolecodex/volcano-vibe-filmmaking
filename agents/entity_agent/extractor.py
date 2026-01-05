"""
🔍 实体提取器

核心实体提取逻辑：
- 使用 LLM 分析小说内容
- 提取角色和场景信息
- 生成绘画提示词
- 支持流式输出
"""

import re
import json
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable, Iterator

from langsmith import traceable
from langchain_core.messages import HumanMessage, SystemMessage

from core.domain.entity import (
    EntityState,
    CharacterEntity,
    CharacterContext,
    CharacterImages,
    SceneEntity,
    SceneContext,
    EntityExtractionResult,
)
from core.config.streaming import StreamingCallback, stream_llm_call
from .prompts import (
    CHARACTER_EXTRACTION_PROMPT,
    SCENE_EXTRACTION_PROMPT,
    ENTITY_EXTRACTION_PROMPT,
)


class EntityExtractor:
    """实体提取器"""
    
    # 默认风格描述（使用风格库的 description 格式）
    DEFAULT_STYLE = "写实风格（逼真纹理，自然光照，细节丰富，高清画质）"
    
    def __init__(
        self, 
        llm: Any = None,
        streaming: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
    ):
        """
        初始化实体提取器
        
        Args:
            llm: LLM 实例
            streaming: 是否启用流式输出
            on_token: 流式输出时的 token 回调函数
        """
        self.llm = llm
        self.state = EntityState()
        self.streaming = streaming
        self.on_token = on_token
        
        # 配置
        self.max_content_chars = 32000  # 内容最大字符数
    
    def set_llm(self, llm: Any):
        """设置 LLM 实例"""
        self.llm = llm
    
    def set_streaming(self, streaming: bool, on_token: Optional[Callable[[str], None]] = None):
        """设置流式输出"""
        self.streaming = streaming
        if on_token:
            self.on_token = on_token
    
    def _ensure_llm(self):
        """确保 LLM 已设置"""
        if self.llm is None:
            raise ValueError("LLM 未设置，请先调用 set_llm()")
    
    # ========================================================================
    # LLM 调用辅助
    # ========================================================================
    
    @traceable(name="EntityExtractor._call_llm", run_type="llm")
    def _call_llm(self, prompt: str, system_prompt: str = None) -> str:
        """调用 LLM 并返回响应文本（支持流式输出）"""
        self._ensure_llm()
        
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        
        if self.streaming:
            # 流式调用
            tokens = []
            for token in stream_llm_call(self.llm, messages, on_token=self.on_token):
                tokens.append(token)
            return "".join(tokens)
        else:
            # 普通调用
            response = self.llm.invoke(messages)
            return response.content
    
    def _parse_json_response(self, response: str) -> Any:
        """解析 LLM 返回的 JSON"""
        if response is None:
            return {}
        
        if isinstance(response, (list, dict)):
            return response
        
        content = str(response).strip()
        if not content:
            return {}
        
        try:
            # 提取 JSON 块
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            # 找到 JSON 对象
            start_brace = content.find('{')
            if start_brace >= 0:
                end = content.rfind('}') + 1
                if end > start_brace:
                    content = content[start_brace:end]
            
            return json.loads(content)
            
        except (json.JSONDecodeError, IndexError, ValueError) as e:
            # 尝试修复常见错误
            try:
                fixed = re.sub(r',(\s*[}\]])', r'\1', content)
                return json.loads(fixed)
            except Exception:
                raise ValueError(f"JSON 解析失败: {str(e)}")
    
    def _truncate_content(self, content: str, max_chars: int = None) -> str:
        """截断内容到指定长度"""
        if max_chars is None:
            max_chars = self.max_content_chars
            
        if len(content) <= max_chars:
            return content
        
        half = max_chars // 2
        return content[:half] + "\n\n... [内容过长已截断] ...\n\n" + content[-half:]
    
    # ========================================================================
    # 内容加载
    # ========================================================================
    
    def load_content(self, content: str, style: str = None) -> Dict[str, Any]:
        """
        加载小说内容
        
        Args:
            content: 小说文本内容
            style: 画风设定（使用完整的风格描述）
            
        Returns:
            加载结果
        """
        self.state.novel_content = content
        self.state.word_count = len(content)
        self.state.style = style or self.DEFAULT_STYLE
        
        return {
            "success": True,
            "word_count": self.state.word_count,
            "style": self.state.style,
        }
    
    def load_file(self, file_path: str, style: str = None) -> Dict[str, Any]:
        """
        从文件加载内容
        
        Args:
            file_path: 文件路径
            style: 画风设定
            
        Returns:
            加载结果
        """
        path = Path(file_path)
        if not path.exists():
            return {"success": False, "error": f"文件不存在: {file_path}"}
        
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return self.load_content(content, style)
            
        except Exception as e:
            return {"success": False, "error": f"读取文件失败: {str(e)}"}
    
    # ========================================================================
    # 提取功能
    # ========================================================================
    
    @traceable(name="extract_characters", run_type="chain")
    def extract_characters(self) -> Dict[str, Any]:
        """
        提取角色信息
        
        Returns:
            角色列表
        """
        if not self.state.novel_content:
            return {"success": False, "error": "未加载内容，请先调用 load_content 或 load_file"}
        
        truncated_content = self._truncate_content(self.state.novel_content)
        prompt = CHARACTER_EXTRACTION_PROMPT.format(
            novel_content=truncated_content,
            style=self.state.style
        )
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            characters = []
            for char_data in data.get("characters", []):
                # 创建角色上下文
                ctx = CharacterContext(
                    name=char_data.get("name", ""),
                    tone=char_data.get("tone", ""),
                    style=self.state.style,
                    gender=char_data.get("gender", "unknown"),
                    images=CharacterImages(),
                    prompt=char_data.get("prompt", ""),
                    ageGroup=char_data.get("ageGroup", "young_adult"),
                    characterType=char_data.get("characterType", "human"),
                )
                
                # 创建角色实体
                entity = CharacterEntity(elementCtx=ctx)
                characters.append(entity)
            
            self.state.characters = characters
            
            return {
                "success": True,
                "character_count": len(characters),
                "characters": [c.to_dict() for c in characters],
            }
            
        except Exception as e:
            self.state.errors.append(f"角色提取失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @traceable(name="extract_scenes", run_type="chain")
    def extract_scenes(self) -> Dict[str, Any]:
        """
        提取场景信息
        
        Returns:
            场景列表
        """
        if not self.state.novel_content:
            return {"success": False, "error": "未加载内容，请先调用 load_content 或 load_file"}
        
        truncated_content = self._truncate_content(self.state.novel_content)
        prompt = SCENE_EXTRACTION_PROMPT.format(
            novel_content=truncated_content,
            style=self.state.style
        )
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            scenes = []
            for scene_data in data.get("scenes", []):
                # 创建场景上下文
                ctx = SceneContext(
                    name=scene_data.get("name", ""),
                    style=scene_data.get("style", self.state.style),
                    prompt=scene_data.get("prompt", ""),
                )
                
                # 创建场景实体
                entity = SceneEntity(elementCtx=ctx)
                scenes.append(entity)
            
            self.state.scenes = scenes
            
            return {
                "success": True,
                "scene_count": len(scenes),
                "scenes": [s.to_dict() for s in scenes],
            }
            
        except Exception as e:
            self.state.errors.append(f"场景提取失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @traceable(name="extract_all", run_type="chain")
    def extract_all(self) -> Dict[str, Any]:
        """
        一次性提取所有实体（角色和场景）
        
        Returns:
            提取结果
        """
        if not self.state.novel_content:
            return {"success": False, "error": "未加载内容，请先调用 load_content 或 load_file"}
        
        truncated_content = self._truncate_content(self.state.novel_content)
        prompt = ENTITY_EXTRACTION_PROMPT.format(
            novel_content=truncated_content,
            style=self.state.style
        )
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            # 解析角色
            characters = []
            for char_data in data.get("characters", []):
                ctx = CharacterContext(
                    name=char_data.get("name", ""),
                    tone=char_data.get("tone", ""),
                    style=self.state.style,
                    gender=char_data.get("gender", "unknown"),
                    images=CharacterImages(),
                    prompt=char_data.get("prompt", ""),
                    ageGroup=char_data.get("ageGroup", "young_adult"),
                    characterType=char_data.get("characterType", "human"),
                )
                entity = CharacterEntity(elementCtx=ctx)
                characters.append(entity)
            
            # 解析场景
            scenes = []
            for scene_data in data.get("scenes", []):
                ctx = SceneContext(
                    name=scene_data.get("name", ""),
                    style=scene_data.get("style", self.state.style),
                    prompt=scene_data.get("prompt", ""),
                )
                entity = SceneEntity(elementCtx=ctx)
                scenes.append(entity)
            
            self.state.characters = characters
            self.state.scenes = scenes
            
            return {
                "success": True,
                "character_count": len(characters),
                "scene_count": len(scenes),
                "characters": [c.to_dict() for c in characters],
                "scenes": [s.to_dict() for s in scenes],
            }
            
        except Exception as e:
            self.state.errors.append(f"实体提取失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    # 输出
    # ========================================================================
    
    def get_result(self) -> EntityExtractionResult:
        """获取提取结果"""
        return self.state.get_result()
    
    def get_characters_json(self) -> Dict[str, Any]:
        """获取角色 JSON 格式（与 char.json 格式一致）"""
        return self.get_result().get_characters_json()
    
    def get_scenes_json(self) -> Dict[str, Any]:
        """获取场景 JSON 格式（与 scece.json 格式一致）"""
        return self.get_result().get_scenes_json()
    
    def save_results(
        self, 
        output_dir: str = "./output",
        characters_filename: str = "characters.json",
        scenes_filename: str = "scenes.json"
    ) -> Dict[str, Any]:
        """
        保存结果到文件
        
        Args:
            output_dir: 输出目录
            characters_filename: 角色文件名
            scenes_filename: 场景文件名
            
        Returns:
            保存结果
        """
        try:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            
            # 保存角色
            characters_file = output_path / characters_filename
            with open(characters_file, 'w', encoding='utf-8') as f:
                json.dump(self.get_characters_json(), f, ensure_ascii=False, indent=4)
            
            # 保存场景
            scenes_file = output_path / scenes_filename
            with open(scenes_file, 'w', encoding='utf-8') as f:
                json.dump(self.get_scenes_json(), f, ensure_ascii=False, indent=4)
            
            self.state.output_file = str(output_path)
            
            return {
                "success": True,
                "characters_file": str(characters_file),
                "scenes_file": str(scenes_file),
                "character_count": len(self.state.characters),
                "scene_count": len(self.state.scenes),
            }
            
        except Exception as e:
            return {"success": False, "error": f"保存失败: {str(e)}"}

