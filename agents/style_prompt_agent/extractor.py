"""
风格提示词提取器
负责分析小说内容并生成美术风格提示词
支持流式输出
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from core.config.streaming import StreamingCallback, stream_llm_call
from .prompts import (
    STYLE_PROMPT_SYSTEM,
    STYLE_ANALYSIS_PROMPT,
    STYLE_PROMPT_GENERATION,
    FINAL_OUTPUT_FORMAT,
    GENRE_STYLE_HINTS,
)


@dataclass
class StylePromptResult:
    """风格提示词结果"""
    base_style: str  # 基础画风风格词
    detailed_description: str  # 详细风格描述
    color_scheme: Dict[str, Any] = field(default_factory=dict)
    lighting_guide: str = ""
    composition_tips: List[str] = field(default_factory=list)
    character_rendering: str = ""
    scene_guides: Dict[str, str] = field(default_factory=dict)
    
    # 分析中间结果
    genre: str = ""
    mood: str = ""
    analysis_data: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "base_style": self.base_style,
            "detailed_description": self.detailed_description,
            "color_scheme": self.color_scheme,
            "lighting_guide": self.lighting_guide,
            "composition_tips": self.composition_tips,
            "character_rendering": self.character_rendering,
            "scene_guides": self.scene_guides,
            "genre": self.genre,
            "mood": self.mood,
            "analysis_data": self.analysis_data,
        }
    
    def to_formatted_output(self) -> str:
        """生成格式化的输出文本"""
        output = "美术风格\n"
        output += f"基础画风风格词：{self.base_style}\n"
        output += self.detailed_description
        return output
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StylePromptResult":
        return cls(
            base_style=data.get("base_style", ""),
            detailed_description=data.get("detailed_description", ""),
            color_scheme=data.get("color_scheme", {}),
            lighting_guide=data.get("lighting_guide", ""),
            composition_tips=data.get("composition_tips", []),
            character_rendering=data.get("character_rendering", ""),
            scene_guides=data.get("scene_guides", {}),
            genre=data.get("genre", ""),
            mood=data.get("mood", ""),
            analysis_data=data.get("analysis_data", {}),
        )


@dataclass
class StylePromptState:
    """风格提示词提取状态"""
    novel_content: str = ""
    novel_summary: str = ""
    style_analysis: Optional[Dict[str, Any]] = None
    style_prompt: Optional[Dict[str, Any]] = None
    result: Optional[StylePromptResult] = None
    
    # 日志
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "novel_content_length": len(self.novel_content),
            "novel_summary": self.novel_summary[:200] if self.novel_summary else "",
            "has_style_analysis": self.style_analysis is not None,
            "has_style_prompt": self.style_prompt is not None,
            "result": self.result.to_dict() if self.result else None,
            "messages": self.messages,
            "errors": self.errors,
        }
    
    def reset(self):
        self.novel_content = ""
        self.novel_summary = ""
        self.style_analysis = None
        self.style_prompt = None
        self.result = None
        self.messages = []
        self.errors = []


class StylePromptExtractor:
    """风格提示词提取器（支持流式输出）"""
    
    def __init__(
        self, 
        llm: Any = None,
        streaming: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
    ):
        """
        初始化风格提示词提取器
        
        Args:
            llm: LLM 实例
            streaming: 是否启用流式输出
            on_token: 流式输出时的 token 回调函数
        """
        self.llm = llm
        self.state = StylePromptState()
        self.max_content_chars = 15000  # 最大内容字符数
        self.streaming = streaming
        self.on_token = on_token
    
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
            raise ValueError("LLM 未设置，请先调用 set_llm() 或在初始化时传入")
    
    def load_novel_content(self, content: str) -> Dict[str, Any]:
        """
        加载小说内容
        
        Args:
            content: 小说文本内容
            
        Returns:
            加载结果
        """
        self.state.novel_content = content
        
        # 生成简短摘要（取前500字作为概要）
        self.state.novel_summary = content[:500] + "..." if len(content) > 500 else content
        
        return {
            "success": True,
            "content_length": len(content),
            "summary_preview": self.state.novel_summary[:100],
        }
    
    def load_novel_file(self, file_path: str) -> Dict[str, Any]:
        """
        从文件加载小说内容
        
        Args:
            file_path: 小说文件路径
            
        Returns:
            加载结果
        """
        path = Path(file_path)
        if not path.exists():
            return {"success": False, "error": f"文件不存在: {file_path}"}
        
        try:
            content = path.read_text(encoding="utf-8")
            result = self.load_novel_content(content)
            result["file_path"] = str(path)
            return result
        except Exception as e:
            return {"success": False, "error": f"读取文件失败: {str(e)}"}
    
    def _truncate_content(self, content: str, max_chars: int) -> str:
        """截断过长内容"""
        if len(content) <= max_chars:
            return content
        
        # 保留开头和结尾，中间截断
        half = max_chars // 2
        return content[:half] + "\n\n... [内容过长已截断] ...\n\n" + content[-half:]
    
    def _call_llm(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """调用 LLM（支持流式输出）"""
        self._ensure_llm()
        
        try:
            from langchain_core.messages import HumanMessage, SystemMessage
        except ImportError as e:
            raise ImportError(
                "缺少依赖：langchain-core。请安装后再使用 LLM 能力。"
            ) from e
        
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
        """解析 JSON 响应"""
        content = response.strip()
        
        # 提取 JSON 代码块
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.split("```")[1].split("```")[0].strip()
        
        # 查找 JSON 对象或数组
        start_brace = content.find("{")
        start_bracket = content.find("[")
        
        if start_bracket >= 0 and (start_brace < 0 or start_bracket < start_brace):
            end = content.rfind("]") + 1
            content = content[start_bracket:end]
        elif start_brace >= 0:
            end = content.rfind("}") + 1
            content = content[start_brace:end]
        
        return json.loads(content)
    
    def analyze_style(self) -> Dict[str, Any]:
        """
        分析小说风格
        
        Returns:
            风格分析结果
        """
        if not self.state.novel_content:
            return {"error": "请先加载小说内容"}
        
        # 截断过长内容
        truncated_content = self._truncate_content(
            self.state.novel_content, 
            self.max_content_chars
        )
        
        prompt = STYLE_ANALYSIS_PROMPT.format(novel_content=truncated_content)
        
        try:
            response = self._call_llm(prompt, system_prompt=STYLE_PROMPT_SYSTEM)
            analysis = self._parse_json_response(response)
            
            self.state.style_analysis = analysis
            self.state.messages.append(f"风格分析完成: 题材={analysis.get('genre')}, 基调={analysis.get('mood')}")
            
            return {
                "success": True,
                "analysis": analysis,
            }
        except Exception as e:
            error_msg = f"风格分析失败: {str(e)}"
            self.state.errors.append(error_msg)
            return {"error": error_msg}
    
    def generate_style_prompt(self) -> Dict[str, Any]:
        """
        生成风格提示词
        
        Returns:
            风格提示词结果
        """
        if not self.state.style_analysis:
            return {"error": "请先进行风格分析 (analyze_style)"}
        
        prompt = STYLE_PROMPT_GENERATION.format(
            style_analysis=json.dumps(self.state.style_analysis, ensure_ascii=False, indent=2),
            novel_summary=self.state.novel_summary,
        )
        
        try:
            response = self._call_llm(prompt, system_prompt=STYLE_PROMPT_SYSTEM)
            style_prompt = self._parse_json_response(response)
            
            self.state.style_prompt = style_prompt
            self.state.messages.append(f"风格提示词生成完成: 基础风格={style_prompt.get('base_style')}")
            
            return {
                "success": True,
                "style_prompt": style_prompt,
            }
        except Exception as e:
            error_msg = f"风格提示词生成失败: {str(e)}"
            self.state.errors.append(error_msg)
            return {"error": error_msg}
    
    def format_final_output(self) -> Dict[str, Any]:
        """
        格式化最终输出
        
        Returns:
            最终格式化的风格提示词
        """
        if not self.state.style_analysis or not self.state.style_prompt:
            return {"error": "请先完成风格分析和提示词生成"}
        
        prompt = FINAL_OUTPUT_FORMAT.format(
            analysis_result=json.dumps(self.state.style_analysis, ensure_ascii=False, indent=2),
            style_prompt=json.dumps(self.state.style_prompt, ensure_ascii=False, indent=2),
        )
        
        try:
            response = self._call_llm(prompt, system_prompt=STYLE_PROMPT_SYSTEM)
            
            # 解析输出
            base_style = self.state.style_prompt.get("base_style", "写实")
            detailed_desc = self.state.style_prompt.get("detailed_description", "")
            
            # 如果 LLM 返回了更好的格式化输出，使用它
            if "基础画风风格词" in response:
                # 提取基础风格词
                match = re.search(r"基础画风风格词[：:]\s*(.+?)[\n\r]", response)
                if match:
                    base_style = match.group(1).strip()
                
                # 提取详细描述（基础画风风格词后面的段落）
                parts = response.split("基础画风风格词")
                if len(parts) > 1:
                    desc_part = parts[1]
                    # 跳过基础风格词行，获取后面的描述
                    lines = desc_part.split("\n")
                    desc_lines = [l for l in lines[1:] if l.strip() and not l.startswith("---")]
                    if desc_lines:
                        detailed_desc = "\n".join(desc_lines).strip()
            
            # 创建结果对象
            self.state.result = StylePromptResult(
                base_style=base_style,
                detailed_description=detailed_desc,
                color_scheme=self.state.style_prompt.get("color_scheme", {}),
                lighting_guide=self.state.style_prompt.get("lighting_guide", ""),
                composition_tips=self.state.style_prompt.get("composition_tips", []),
                character_rendering=self.state.style_prompt.get("character_rendering", ""),
                scene_guides=self.state.style_prompt.get("scene_specific_guides", {}),
                genre=self.state.style_analysis.get("genre", ""),
                mood=self.state.style_analysis.get("mood", ""),
                analysis_data=self.state.style_analysis,
            )
            
            return {
                "success": True,
                "formatted_output": self.state.result.to_formatted_output(),
                "result": self.state.result.to_dict(),
            }
        except Exception as e:
            error_msg = f"格式化输出失败: {str(e)}"
            self.state.errors.append(error_msg)
            return {"error": error_msg}
    
    def run_full_extraction(self) -> Dict[str, Any]:
        """
        执行完整的风格提示词提取流程
        
        Returns:
            完整的提取结果
        """
        if not self.state.novel_content:
            return {"error": "请先加载小说内容"}
        
        # Step 1: 分析风格
        analysis_result = self.analyze_style()
        if "error" in analysis_result:
            return analysis_result
        
        # Step 2: 生成风格提示词
        prompt_result = self.generate_style_prompt()
        if "error" in prompt_result:
            return prompt_result
        
        # Step 3: 格式化输出
        format_result = self.format_final_output()
        if "error" in format_result:
            return format_result
        
        return {
            "success": True,
            "formatted_output": format_result["formatted_output"],
            "result": format_result["result"],
            "analysis": self.state.style_analysis,
            "style_prompt": self.state.style_prompt,
        }
    
    def extract_from_content(self, content: str) -> Dict[str, Any]:
        """
        便捷方法：从内容直接提取风格提示词
        
        Args:
            content: 小说内容
            
        Returns:
            提取结果
        """
        self.state.reset()
        load_result = self.load_novel_content(content)
        if not load_result.get("success"):
            return load_result
        
        return self.run_full_extraction()
    
    def extract_from_file(self, file_path: str) -> Dict[str, Any]:
        """
        便捷方法：从文件直接提取风格提示词
        
        Args:
            file_path: 小说文件路径
            
        Returns:
            提取结果
        """
        self.state.reset()
        load_result = self.load_novel_file(file_path)
        if not load_result.get("success"):
            return load_result
        
        return self.run_full_extraction()

