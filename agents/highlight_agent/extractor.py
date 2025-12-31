"""
🔍 亮点提取器

核心亮点提取逻辑：
- 使用 LLM 分析小说内容
- 生成内容梗概和剧本亮点
- 支持流式输出
"""

import re
import json
from pathlib import Path
from typing import Dict, Any, Callable, Optional

from langsmith import traceable
from langchain_core.messages import HumanMessage, SystemMessage

from core.domain.highlight import (
    HighlightType,
    Highlight,
    Synopsis,
    HighlightAnalysis,
    HighlightState,
)
from core.config.streaming import StreamingCallback, stream_llm_call
from .prompts import (
    HIGHLIGHT_ANALYSIS_PROMPT,
    SYNOPSIS_PROMPT,
    HIGHLIGHTS_PROMPT,
)


class HighlightExtractor:
    """亮点提取器（支持流式输出）"""
    
    def __init__(
        self, 
        llm: Any = None,
        streaming: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
    ):
        """
        初始化亮点提取器
        
        Args:
            llm: LLM 实例
            streaming: 是否启用流式输出
            on_token: 流式输出时的 token 回调函数
        """
        self.llm = llm
        self.state = HighlightState()
        self.streaming = streaming
        self.on_token = on_token
        
        # 配置
        self.max_content_chars = 16000  # 内容最大字符数
    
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
    
    @traceable(name="HighlightExtractor._call_llm", run_type="llm")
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
        
        original_content = content  # 保留原始内容用于调试
        
        try:
            # 提取 JSON 块
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                parts = content.split("```")
                # 找到包含 { 的部分
                for part in parts:
                    if '{' in part:
                        content = part.strip()
                        break
            
            # 找到 JSON 对象
            start_brace = content.find('{')
            if start_brace >= 0:
                # 使用平衡括号方法找到匹配的结束括号
                brace_count = 0
                end_pos = -1
                in_string = False
                escape_next = False
                
                for i, char in enumerate(content[start_brace:]):
                    if escape_next:
                        escape_next = False
                        continue
                    if char == '\\':
                        escape_next = True
                        continue
                    if char == '"' and not escape_next:
                        in_string = not in_string
                        continue
                    if not in_string:
                        if char == '{':
                            brace_count += 1
                        elif char == '}':
                            brace_count -= 1
                            if brace_count == 0:
                                end_pos = start_brace + i + 1
                                break
                
                if end_pos > start_brace:
                    content = content[start_brace:end_pos]
                else:
                    # 回退到简单方法
                    end = content.rfind('}') + 1
                    if end > start_brace:
                        content = content[start_brace:end]
            
            return json.loads(content)
            
        except (json.JSONDecodeError, IndexError, ValueError) as e:
            # 尝试多种修复策略
            fixed_content = content
            
            # 策略1: 移除尾部逗号
            try:
                fixed = re.sub(r',(\s*[}\]])', r'\1', fixed_content)
                return json.loads(fixed)
            except Exception:
                pass
            
            # 策略2: 修复缺少引号的键
            try:
                # 修复类似 key: "value" 变成 "key": "value"
                fixed = re.sub(r'(\{|\,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'\1"\2":', fixed_content)
                fixed = re.sub(r',(\s*[}\]])', r'\1', fixed)  # 同时移除尾部逗号
                return json.loads(fixed)
            except Exception:
                pass
            
            # 策略3: 尝试修复中文引号
            try:
                fixed = fixed_content.replace('"', '"').replace('"', '"')
                fixed = fixed.replace(''', "'").replace(''', "'")
                fixed = re.sub(r',(\s*[}\]])', r'\1', fixed)
                return json.loads(fixed)
            except Exception:
                pass
            
            # 策略4: 移除控制字符
            try:
                fixed = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', fixed_content)
                fixed = re.sub(r',(\s*[}\]])', r'\1', fixed)
                return json.loads(fixed)
            except Exception:
                pass
            
            # 策略5: 尝试修复 "key" value 缺少冒号的情况
            try:
                # 修复 "key" "value" 变成 "key": "value"
                fixed = re.sub(r'("[\w\u4e00-\u9fff]+")(\s+)(")', r'\1:\3', fixed_content)
                fixed = re.sub(r',(\s*[}\]])', r'\1', fixed)
                return json.loads(fixed)
            except Exception:
                pass
            
            # 所有策略都失败，报告错误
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
    
    def load_content(self, content: str) -> Dict[str, Any]:
        """
        加载小说/剧本内容
        
        Args:
            content: 小说/剧本文本内容
            
        Returns:
            加载结果
        """
        self.state.novel_content = content
        self.state.word_count = len(content)
        
        return {
            "success": True,
            "word_count": self.state.word_count,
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
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return self.load_content(content)
            
        except Exception as e:
            return {"success": False, "error": f"读取文件失败: {str(e)}"}
    
    # ========================================================================
    # 分析功能
    # ========================================================================
    
    @traceable(name="analyze_highlights", run_type="chain")
    def analyze(self) -> Dict[str, Any]:
        """
        分析小说内容，生成梗概和亮点
        
        Returns:
            分析结果
        """
        if not self.state.novel_content:
            return {"success": False, "error": "未加载内容，请先调用 load_content 或 load_file"}
        
        # 截断过长内容
        truncated_content = self._truncate_content(self.state.novel_content)
        
        prompt = HIGHLIGHT_ANALYSIS_PROMPT.format(novel_content=truncated_content)
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            # 解析梗概
            synopsis_data = data.get("synopsis", {})
            synopsis = Synopsis(
                title=synopsis_data.get("title", "未命名作品"),
                genre=synopsis_data.get("genre", ""),
                summary=synopsis_data.get("summary", ""),
                core_conflict=synopsis_data.get("core_conflict", ""),
                main_characters=synopsis_data.get("main_characters", []),
                setting=synopsis_data.get("setting", ""),
                tone=synopsis_data.get("tone", ""),
                target_audience=synopsis_data.get("target_audience", ""),
            )
            
            # 解析亮点
            highlights = []
            for h_data in data.get("highlights", []):
                highlight_type_str = h_data.get("highlight_type", "visual")
                try:
                    highlight_type = HighlightType(highlight_type_str)
                except ValueError:
                    highlight_type = HighlightType.VISUAL
                
                highlight = Highlight(
                    index=h_data.get("index", len(highlights) + 1),
                    title=h_data.get("title", ""),
                    description=h_data.get("description", ""),
                    highlight_type=highlight_type,
                    scene_description=h_data.get("scene_description", ""),
                    key_elements=h_data.get("key_elements", []),
                    emotional_impact=h_data.get("emotional_impact", ""),
                )
                highlights.append(highlight)
            
            # 创建分析结果
            analysis = HighlightAnalysis(
                synopsis=synopsis,
                highlights=highlights,
                word_count=self.state.word_count,
                highlight_count=len(highlights),
            )
            
            self.state.analysis = analysis
            
            return {
                "success": True,
                "analysis": analysis.to_dict(),
                "formatted_output": analysis.format_output(),
            }
            
        except Exception as e:
            self.state.errors.append(f"分析失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @traceable(name="generate_synopsis", run_type="chain")
    def generate_synopsis(self) -> Dict[str, Any]:
        """
        单独生成内容梗概
        
        Returns:
            梗概结果
        """
        if not self.state.novel_content:
            return {"success": False, "error": "未加载内容"}
        
        truncated_content = self._truncate_content(self.state.novel_content)
        prompt = SYNOPSIS_PROMPT.format(novel_content=truncated_content)
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            synopsis = Synopsis(
                title=data.get("title", "未命名作品"),
                genre=data.get("genre", ""),
                summary=data.get("summary", ""),
                core_conflict=data.get("core_conflict", ""),
                main_characters=data.get("main_characters", []),
                setting=data.get("setting", ""),
                tone=data.get("tone", ""),
                target_audience=data.get("target_audience", ""),
            )
            
            if self.state.analysis is None:
                self.state.analysis = HighlightAnalysis(
                    synopsis=synopsis,
                    word_count=self.state.word_count,
                )
            else:
                self.state.analysis.synopsis = synopsis
            
            return {
                "success": True,
                "synopsis": synopsis.to_dict(),
            }
            
        except Exception as e:
            self.state.errors.append(f"梗概生成失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @traceable(name="extract_highlights", run_type="chain")
    def extract_highlights(self) -> Dict[str, Any]:
        """
        单独提取亮点
        
        Returns:
            亮点列表
        """
        if not self.state.novel_content:
            return {"success": False, "error": "未加载内容"}
        
        if self.state.analysis is None or not self.state.analysis.synopsis.summary:
            # 先生成梗概
            synopsis_result = self.generate_synopsis()
            if not synopsis_result.get("success"):
                return synopsis_result
        
        truncated_content = self._truncate_content(self.state.novel_content)
        synopsis_text = self.state.analysis.synopsis.summary
        
        prompt = HIGHLIGHTS_PROMPT.format(
            novel_content=truncated_content,
            synopsis=synopsis_text
        )
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            highlights = []
            for h_data in data.get("highlights", []):
                highlight_type_str = h_data.get("highlight_type", "visual")
                try:
                    highlight_type = HighlightType(highlight_type_str)
                except ValueError:
                    highlight_type = HighlightType.VISUAL
                
                highlight = Highlight(
                    index=h_data.get("index", len(highlights) + 1),
                    title=h_data.get("title", ""),
                    description=h_data.get("description", ""),
                    highlight_type=highlight_type,
                    scene_description=h_data.get("scene_description", ""),
                    key_elements=h_data.get("key_elements", []),
                    emotional_impact=h_data.get("emotional_impact", ""),
                )
                highlights.append(highlight)
            
            self.state.analysis.highlights = highlights
            self.state.analysis.highlight_count = len(highlights)
            
            return {
                "success": True,
                "highlights": [h.to_dict() for h in highlights],
            }
            
        except Exception as e:
            self.state.errors.append(f"亮点提取失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    # 输出
    # ========================================================================
    
    def get_formatted_output(self) -> str:
        """获取格式化输出"""
        if self.state.analysis:
            return self.state.analysis.format_output()
        return ""
    
    def get_result(self) -> Dict[str, Any]:
        """获取分析结果"""
        if self.state.analysis:
            return self.state.analysis.to_dict()
        return {}
    
    def save_result(self, output_path: str) -> Dict[str, Any]:
        """
        保存结果到文件
        
        Args:
            output_path: 输出文件路径
            
        Returns:
            保存结果
        """
        if not self.state.analysis:
            return {"success": False, "error": "没有分析结果可保存"}
        
        try:
            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(self.state.analysis.to_dict(), f, ensure_ascii=False, indent=2)
            
            self.state.output_file = str(path)
            
            return {
                "success": True,
                "output_file": str(path),
            }
            
        except Exception as e:
            return {"success": False, "error": f"保存失败: {str(e)}"}

