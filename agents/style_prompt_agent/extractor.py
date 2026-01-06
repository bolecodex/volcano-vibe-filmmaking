"""
风格提示词提取器
负责分析小说内容并生成美术风格提示词
支持流式输出和风格库匹配（从数据库读取风格模版）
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
    STYLE_ANALYSIS_LITE_PROMPT,
    STYLE_MATCHING_PROMPT,
)


# ============================================================================
# 风格库管理（从数据库读取）
# ============================================================================

class StyleLibrary:
    """
    风格库管理类，负责加载和查询风格模版
    
    优先从数据库读取 StyleTemplate，如果数据库不可用则回退到 JSON 文件
    """
    
    _instance: Optional["StyleLibrary"] = None
    _default_json_path = Path(__file__).parent.parent.parent / "styles" / "style.json"
    
    def __init__(self, use_database: bool = True, json_path: Optional[str] = None):
        """
        初始化风格库
        
        Args:
            use_database: 是否使用数据库作为数据源
            json_path: 回退的 JSON 文件路径
        """
        self.use_database = use_database
        self.json_path = Path(json_path) if json_path else self._default_json_path
        self._db_session = None
        self._styles_cache: List[Dict[str, Any]] = []
        self._cache_loaded = False
    
    @classmethod
    def get_instance(cls, use_database: bool = True, json_path: Optional[str] = None) -> "StyleLibrary":
        """获取单例实例"""
        if cls._instance is None:
            cls._instance = cls(use_database=use_database, json_path=json_path)
        return cls._instance
    
    @classmethod
    def reset_instance(cls):
        """重置单例实例（用于测试）"""
        cls._instance = None
    
    def _get_db_session(self):
        """获取数据库会话"""
        if self._db_session is None:
            try:
                from backend.db_tools.base_tools import get_db_session
                self._db_session = get_db_session()
            except ImportError:
                self._db_session = None
        return self._db_session
    
    def _close_db_session(self):
        """关闭数据库会话"""
        if self._db_session:
            self._db_session.close()
            self._db_session = None
    
    def _load_from_database(self) -> List[Dict[str, Any]]:
        """从数据库加载风格模版"""
        try:
            from backend.models.project_db import StyleTemplate, get_project_database
            
            db = get_project_database()
            session = db.get_session()
            
            try:
                # 查询所有公开的风格模版
                templates = session.query(StyleTemplate).filter(
                    StyleTemplate.is_public == True
                ).order_by(StyleTemplate.usage_count.desc()).all()
                
                styles = []
                for template in templates:
                    styles.append({
                        "id": template.id,
                        "name": template.name,
                        "description": template.description or "",
                        "image": template.preview_image_path or "",
                        "category": template.category,
                        "style_prompt": template.style_prompt,
                        "negative_prompt": template.negative_prompt,
                        "lighting_style": template.lighting_style,
                        "color_palette": template.color_palette,
                        "reference_images": template.reference_images,
                        "tags": template.tags,
                        "is_builtin": template.is_builtin,
                    })
                return styles
            finally:
                session.close()
        except Exception as e:
            print(f"[StyleLibrary] 数据库加载失败: {e}, 回退到 JSON 文件")
            return []
    
    def _load_from_json(self) -> List[Dict[str, Any]]:
        """从 JSON 文件加载风格库（回退方案）"""
        if not self.json_path.exists():
            print(f"[StyleLibrary] JSON 文件不存在: {self.json_path}")
            return []
        
        try:
            with open(self.json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return data.get("styles", [])
        except Exception as e:
            print(f"[StyleLibrary] JSON 加载失败: {e}")
            return []
    
    def _ensure_styles_loaded(self):
        """确保风格数据已加载"""
        if self._cache_loaded:
            return
        
        if self.use_database:
            self._styles_cache = self._load_from_database()
        
        # 如果数据库加载失败或为空，回退到 JSON
        if not self._styles_cache:
            self._styles_cache = self._load_from_json()
        
        self._cache_loaded = True
    
    def refresh(self):
        """刷新风格库缓存"""
        self._cache_loaded = False
        self._styles_cache = []
        self._ensure_styles_loaded()
    
    @property
    def styles(self) -> List[Dict[str, Any]]:
        """获取所有风格"""
        self._ensure_styles_loaded()
        return self._styles_cache
    
    def get_style_by_id(self, style_id: int) -> Optional[Dict[str, Any]]:
        """根据 ID 获取风格"""
        for style in self.styles:
            if style.get("id") == style_id:
                return style
        return None
    
    def get_style_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """根据名称获取风格"""
        for style in self.styles:
            if style.get("name") == name:
                return style
        return None
    
    def get_all_styles(self) -> List[Dict[str, Any]]:
        """获取所有风格"""
        return self.styles
    
    def get_style_names(self) -> List[str]:
        """获取所有风格名称"""
        return [s.get("name", "") for s in self.styles]
    
    def get_styles_summary_for_prompt(self) -> str:
        """生成用于 LLM Prompt 的风格库摘要"""
        lines = []
        for style in self.styles:
            lines.append(f"- **ID {style['id']}: {style['name']}**")
            desc = style.get('description', '')
            if desc:
                lines.append(f"  描述: {desc}")
        return "\n".join(lines)


@dataclass
class StylePromptResult:
    """
    风格提示词结果
    
    适配数据库 StyleAnchor 表结构
    """
    # 匹配的风格模版信息
    matched_style_id: int = 0  # 匹配的风格模版 ID (对应 StyleAnchor.template_id)
    matched_style_name: str = ""  # 匹配的风格名称
    matched_style_description: str = ""  # 风格描述（从库中获取）
    matched_style_image: str = ""  # 风格示例图 URL
    match_reason: str = ""  # 匹配理由
    match_confidence: float = 0.0  # 匹配置信度
    
    # 对应 StyleAnchor 表字段
    base_style: str = ""  # 基础画风 (对应 StyleAnchor.base_style)
    style_prompt: str = ""  # 风格提示词 (对应 StyleAnchor.style_prompt)
    negative_prompt: str = ""  # 负向提示词 (对应 StyleAnchor.negative_prompt)
    lighting_style: str = ""  # 光影风格 (对应 StyleAnchor.lighting_style)
    color_palette: List[str] = field(default_factory=list)  # 色彩方案 (对应 StyleAnchor.color_palette)
    reference_images: List[str] = field(default_factory=list)  # 参考图片 (对应 StyleAnchor.reference_images)
    
    # 分析中间结果
    genre: str = ""  # 题材类型
    mood: str = ""  # 情绪基调
    era: str = ""  # 时代背景
    visual_direction: str = ""  # 视觉方向
    keywords: List[str] = field(default_factory=list)  # 关键词
    analysis_data: Dict[str, Any] = field(default_factory=dict)  # 完整分析数据
    
    # 兼容旧字段
    detailed_description: str = ""  # 详细风格描述
    color_scheme: Dict[str, Any] = field(default_factory=dict)
    lighting_guide: str = ""
    composition_tips: List[str] = field(default_factory=list)
    character_rendering: str = ""
    scene_guides: Dict[str, str] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            # 匹配结果
            "matched_style_id": self.matched_style_id,
            "matched_style_name": self.matched_style_name,
            "matched_style_description": self.matched_style_description,
            "matched_style_image": self.matched_style_image,
            "match_reason": self.match_reason,
            "match_confidence": self.match_confidence,
            # StyleAnchor 字段
            "base_style": self.base_style,
            "style_prompt": self.style_prompt,
            "negative_prompt": self.negative_prompt,
            "lighting_style": self.lighting_style,
            "color_palette": self.color_palette,
            "reference_images": self.reference_images,
            # 分析数据
            "genre": self.genre,
            "mood": self.mood,
            "era": self.era,
            "visual_direction": self.visual_direction,
            "keywords": self.keywords,
            "analysis_data": self.analysis_data,
            # 兼容字段
            "detailed_description": self.detailed_description or self.matched_style_description,
            "color_scheme": self.color_scheme,
            "lighting_guide": self.lighting_guide,
            "composition_tips": self.composition_tips,
            "character_rendering": self.character_rendering,
            "scene_guides": self.scene_guides,
        }
    
    def to_style_anchor_dict(self) -> Dict[str, Any]:
        """
        转换为 StyleAnchor 表结构的字典
        
        Returns:
            可直接用于创建/更新 StyleAnchor 的字典
        """
        return {
            "template_id": self.matched_style_id if self.matched_style_id > 0 else None,
            "base_style": self.base_style or self.matched_style_name,
            "style_prompt": self.style_prompt or self.matched_style_description,
            "negative_prompt": self.negative_prompt,
            "lighting_style": self.lighting_style,
            "color_palette": self.color_palette if self.color_palette else None,
            "reference_images": self.reference_images if self.reference_images else None,
        }
    
    def to_formatted_output(self) -> str:
        """生成格式化的输出文本"""
        output = "美术风格\n"
        output += f"匹配风格：{self.matched_style_name} (ID: {self.matched_style_id})\n"
        output += f"风格描述：{self.matched_style_description}\n"
        output += f"匹配理由：{self.match_reason}\n"
        output += f"匹配置信度：{self.match_confidence:.0%}\n"
        
        if self.base_style:
            output += f"\n基础画风：{self.base_style}\n"
        if self.lighting_style:
            output += f"光影风格：{self.lighting_style}\n"
        if self.color_palette:
            output += f"色彩方案：{', '.join(self.color_palette)}\n"
        
        return output
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StylePromptResult":
        return cls(
            matched_style_id=data.get("matched_style_id", 0),
            matched_style_name=data.get("matched_style_name", ""),
            matched_style_description=data.get("matched_style_description", ""),
            matched_style_image=data.get("matched_style_image", ""),
            match_reason=data.get("match_reason", ""),
            match_confidence=data.get("match_confidence", 0.0),
            base_style=data.get("base_style", ""),
            style_prompt=data.get("style_prompt", ""),
            negative_prompt=data.get("negative_prompt", ""),
            lighting_style=data.get("lighting_style", ""),
            color_palette=data.get("color_palette", []),
            reference_images=data.get("reference_images", []),
            genre=data.get("genre", ""),
            mood=data.get("mood", ""),
            era=data.get("era", ""),
            visual_direction=data.get("visual_direction", ""),
            keywords=data.get("keywords", []),
            analysis_data=data.get("analysis_data", {}),
            detailed_description=data.get("detailed_description", ""),
            color_scheme=data.get("color_scheme", {}),
            lighting_guide=data.get("lighting_guide", ""),
            composition_tips=data.get("composition_tips", []),
            character_rendering=data.get("character_rendering", ""),
            scene_guides=data.get("scene_guides", {}),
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
        use_database: bool = True,
    ):
        """
        初始化风格提示词提取器
        
        Args:
            llm: LLM 实例
            streaming: 是否启用流式输出
            on_token: 流式输出时的 token 回调函数
            use_database: 是否使用数据库作为风格库数据源
        """
        self.llm = llm
        self.state = StylePromptState()
        self.max_content_chars = 15000  # 最大内容字符数
        self.streaming = streaming
        self.on_token = on_token
        self.use_database = use_database
    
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
        分析小说风格（完整版，用于原有流程兼容）
        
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
    
    def analyze_style_lite(self) -> Dict[str, Any]:
        """
        轻量级风格分析（用于风格库匹配）
        
        只提取核心特征，不生成详细风格描述
        
        Returns:
            轻量分析结果
        """
        if not self.state.novel_content:
            return {"error": "请先加载小说内容"}
        
        # 截断过长内容
        truncated_content = self._truncate_content(
            self.state.novel_content, 
            self.max_content_chars
        )
        
        prompt = STYLE_ANALYSIS_LITE_PROMPT.format(novel_content=truncated_content)
        
        try:
            response = self._call_llm(prompt, system_prompt=STYLE_PROMPT_SYSTEM)
            analysis = self._parse_json_response(response)
            
            self.state.style_analysis = analysis
            self.state.messages.append(
                f"轻量分析完成: 题材={analysis.get('genre')}, "
                f"情绪={analysis.get('mood')}, 时代={analysis.get('era')}"
            )
            
            return {
                "success": True,
                "analysis": analysis,
            }
        except Exception as e:
            error_msg = f"轻量分析失败: {str(e)}"
            self.state.errors.append(error_msg)
            return {"error": error_msg}
    
    def match_style(self, style_library: Optional[StyleLibrary] = None) -> Dict[str, Any]:
        """
        从风格库中匹配最佳风格
        
        Args:
            style_library: 风格库实例，默认使用单例
            
        Returns:
            匹配结果
        """
        if not self.state.style_analysis:
            return {"error": "请先进行风格分析 (analyze_style_lite)"}
        
        # 获取风格库
        library = style_library or StyleLibrary.get_instance(use_database=self.use_database)
        
        if not library.styles:
            return {"error": "风格库为空，请先添加风格模版"}
        
        # 构建分析摘要
        analysis = self.state.style_analysis
        analysis_summary = json.dumps(analysis, ensure_ascii=False, indent=2)
        
        # 获取风格库摘要
        style_library_summary = library.get_styles_summary_for_prompt()
        
        # 构建匹配 prompt
        prompt = STYLE_MATCHING_PROMPT.format(
            analysis_summary=analysis_summary,
            style_library_summary=style_library_summary,
        )
        
        try:
            response = self._call_llm(prompt, system_prompt=STYLE_PROMPT_SYSTEM)
            match_result = self._parse_json_response(response)
            
            # 获取匹配的风格详情
            matched_id = match_result.get("matched_style_id", 0)
            matched_style = library.get_style_by_id(matched_id)
            
            if not matched_style:
                # 如果 ID 无效，尝试通过名称匹配
                matched_name = match_result.get("matched_style_name", "")
                matched_style = library.get_style_by_name(matched_name)
            
            if not matched_style:
                return {"error": f"无法找到匹配的风格 ID: {matched_id}"}
            
            # 创建结果对象
            self.state.result = StylePromptResult(
                matched_style_id=matched_style.get("id", 0),
                matched_style_name=matched_style.get("name", ""),
                matched_style_description=matched_style.get("description", ""),
                matched_style_image=matched_style.get("image", ""),
                match_reason=match_result.get("match_reason", ""),
                match_confidence=float(match_result.get("confidence", 0.0)),
                # StyleAnchor 字段 - 从匹配的风格中获取
                base_style=matched_style.get("category") or matched_style.get("name", ""),
                style_prompt=matched_style.get("style_prompt") or matched_style.get("description", ""),
                negative_prompt=matched_style.get("negative_prompt", ""),
                lighting_style=matched_style.get("lighting_style", ""),
                color_palette=matched_style.get("color_palette") or [],
                reference_images=matched_style.get("reference_images") or [],
                # 分析数据
                genre=analysis.get("genre", ""),
                mood=analysis.get("mood", ""),
                era=analysis.get("era", ""),
                visual_direction=analysis.get("visual_direction", ""),
                keywords=analysis.get("keywords", []),
                analysis_data=analysis,
                # 兼容字段
                detailed_description=matched_style.get("description", ""),
            )
            
            self.state.style_prompt = {
                "matched_style_id": self.state.result.matched_style_id,
                "matched_style_name": self.state.result.matched_style_name,
                "base_style": self.state.result.base_style,
                "style_prompt": self.state.result.style_prompt,
            }
            
            self.state.messages.append(
                f"风格匹配完成: {self.state.result.matched_style_name} "
                f"(置信度: {self.state.result.match_confidence:.0%})"
            )
            
            return {
                "success": True,
                "matched_style": matched_style,
                "match_reason": match_result.get("match_reason", ""),
                "confidence": match_result.get("confidence", 0.0),
                "result": self.state.result.to_dict(),
            }
        except Exception as e:
            error_msg = f"风格匹配失败: {str(e)}"
            self.state.errors.append(error_msg)
            return {"error": error_msg}
    
    def run_style_matching(self) -> Dict[str, Any]:
        """
        执行完整的风格库匹配流程（替代 run_full_extraction）
        
        流程：
        1. 轻量分析 (analyze_style_lite)
        2. 风格匹配 (match_style)
        
        Returns:
            匹配结果
        """
        if not self.state.novel_content:
            return {"error": "请先加载小说内容"}
        
        # Step 1: 轻量分析
        analysis_result = self.analyze_style_lite()
        if "error" in analysis_result:
            return analysis_result
        
        # Step 2: 风格匹配
        match_result = self.match_style()
        if "error" in match_result:
            return match_result
        
        return {
            "success": True,
            "formatted_output": self.state.result.to_formatted_output() if self.state.result else "",
            "result": self.state.result.to_dict() if self.state.result else None,
            "style_anchor_data": self.state.result.to_style_anchor_dict() if self.state.result else None,
            "analysis": self.state.style_analysis,
            "style_prompt": self.state.style_prompt,
        }
    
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
            
            # 解析输出 - 使用完整的风格描述作为默认值
            default_style = "写实风格（逼真纹理，自然光照，细节丰富，高清画质）"
            base_style = self.state.style_prompt.get("base_style", default_style)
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
                style_prompt=detailed_desc,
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
                "style_anchor_data": self.state.result.to_style_anchor_dict(),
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
            "style_anchor_data": format_result.get("style_anchor_data"),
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
