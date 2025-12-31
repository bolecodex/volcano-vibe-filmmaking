"""
🔧 道具提取器

实现道具提取的核心逻辑
"""

import json
from typing import Optional, Dict, Any, List

from langsmith import traceable

from .models import Prop, PropState
from .prompts import PROP_EXTRACT_PROMPT, PROP_DEDUP_PROMPT, PROMPT_GENERATE_PROMPT


class PropExtractor:
    """
    道具提取器
    
    负责从章节中提取道具信息并生成生图提示词
    """
    
    def __init__(
        self,
        output_manager=None,
        progress_callback: Optional[callable] = None
    ):
        """
        初始化提取器
        
        Args:
            output_manager: 输出管理器
            progress_callback: 进度回调函数
        """
        self.output_manager = output_manager
        self.progress_callback = progress_callback
        self.state = PropState()
        self.llm = None
    
    def set_llm(self, llm):
        """设置 LLM 实例"""
        self.llm = llm
    
    def _update_progress(self, current: int, total: int, message: str):
        """更新进度"""
        if self.progress_callback:
            self.progress_callback(current, total, message)
    
    def _parse_json_response(self, response: str) -> Any:
        """解析 LLM 返回的 JSON"""
        # 尝试提取 JSON 块
        if "```json" in response:
            start = response.find("```json") + 7
            end = response.find("```", start)
            response = response[start:end].strip()
        elif "```" in response:
            start = response.find("```") + 3
            end = response.find("```", start)
            response = response[start:end].strip()
        
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            return None
    
    # ========================================================================
    # 章节加载
    # ========================================================================
    
    @traceable(name="PropExtractor.load_chapters")
    def load_chapters_from_project(self) -> Dict[str, Any]:
        """从项目加载章节"""
        if not self.output_manager:
            return {"success": False, "error": "未设置 output_manager"}
        
        chapters = self.output_manager.load_chapters()
        self.state.chapters = chapters
        
        return {
            "success": True,
            "chapter_count": len(chapters),
        }
    
    def load_chapters_from_text(self, text: str, chapter_separator: str = "\n\n") -> Dict[str, Any]:
        """从文本加载章节"""
        parts = text.split(chapter_separator)
        self.state.chapters = [
            {"title": f"章节{i+1}", "content": part.strip()}
            for i, part in enumerate(parts) if part.strip()
        ]
        
        return {
            "success": True,
            "chapter_count": len(self.state.chapters),
        }
    
    # ========================================================================
    # 道具提取
    # ========================================================================
    
    @traceable(name="PropExtractor.extract_props")
    def extract_props(self) -> Dict[str, Any]:
        """从所有章节提取道具"""
        if not self.llm:
            return {"success": False, "error": "未设置 LLM"}
        
        if not self.state.chapters:
            return {"success": False, "error": "未加载章节"}
        
        all_props = []
        total = len(self.state.chapters)
        
        for i, chapter in enumerate(self.state.chapters):
            self._update_progress(i + 1, total, f"提取章节 {i+1}/{total}")
            
            content = chapter.get("content", "")
            if not content:
                continue
            
            # 构建提示词
            prompt = PROP_EXTRACT_PROMPT.format(chapter_content=content[:8000])
            
            # 调用 LLM
            response = self.llm.invoke(prompt)
            result = self._parse_json_response(response.content)
            
            if result and isinstance(result, list):
                for item in result:
                    prop = Prop(
                        name=item.get("name", ""),
                        description=item.get("description", ""),
                        details=item.get("details", ""),
                        source_chapter=chapter.get("title", f"章节{i+1}"),
                    )
                    all_props.append(prop)
        
        self.state.raw_props = all_props
        
        return {
            "success": True,
            "prop_count": len(all_props),
        }
    
    @traceable(name="PropExtractor.extract_from_text")
    def extract_from_text(self, text: str) -> Dict[str, Any]:
        """从单个文本提取道具"""
        if not self.llm:
            return {"success": False, "error": "未设置 LLM"}
        
        # 构建提示词
        prompt = PROP_EXTRACT_PROMPT.format(chapter_content=text[:8000])
        
        # 调用 LLM
        response = self.llm.invoke(prompt)
        result = self._parse_json_response(response.content)
        
        if result and isinstance(result, list):
            for item in result:
                prop = Prop(
                    name=item.get("name", ""),
                    description=item.get("description", ""),
                    details=item.get("details", ""),
                )
                self.state.raw_props.append(prop)
        
        return {
            "success": True,
            "prop_count": len(self.state.raw_props),
        }
    
    # ========================================================================
    # 道具去重
    # ========================================================================
    
    @traceable(name="PropExtractor.deduplicate_props")
    def deduplicate_props(self) -> Dict[str, Any]:
        """道具去重"""
        if not self.llm:
            return {"success": False, "error": "未设置 LLM"}
        
        if not self.state.raw_props:
            return {"success": False, "error": "未提取道具"}
        
        # 构建道具列表
        prop_list = json.dumps(
            [p.to_dict() for p in self.state.raw_props],
            ensure_ascii=False,
            indent=2
        )
        
        # 构建提示词
        prompt = PROP_DEDUP_PROMPT.format(prop_list=prop_list)
        
        # 调用 LLM
        response = self.llm.invoke(prompt)
        result = self._parse_json_response(response.content)
        
        if result and "props" in result:
            self.state.props = [
                Prop.from_dict(item) for item in result["props"]
            ]
            merged_count = result.get("merged_count", 0)
        else:
            # 如果解析失败，使用简单去重
            self.state.props = self._simple_dedup(self.state.raw_props)
            merged_count = len(self.state.raw_props) - len(self.state.props)
        
        return {
            "success": True,
            "original_count": len(self.state.raw_props),
            "deduped_count": len(self.state.props),
            "merged_count": merged_count,
        }
    
    def _simple_dedup(self, props: List[Prop]) -> List[Prop]:
        """简单去重（按名称）"""
        seen = {}
        for prop in props:
            name = prop.name.strip()
            if name not in seen:
                seen[name] = prop
            else:
                # 合并描述
                existing = seen[name]
                if len(prop.description) > len(existing.description):
                    existing.description = prop.description
                if len(prop.details) > len(existing.details):
                    existing.details = prop.details
        return list(seen.values())
    
    # ========================================================================
    # 生图提示词生成
    # ========================================================================
    
    @traceable(name="PropExtractor.generate_prompts")
    def generate_prompts(self, style: str) -> Dict[str, Any]:
        """生成生图提示词"""
        if not self.state.props:
            # 如果没有去重，使用原始道具
            if self.state.raw_props:
                self.state.props = self._simple_dedup(self.state.raw_props)
            else:
                return {"success": False, "error": "未提取道具"}
        
        self.state.style = style
        prompts = []
        
        for prop in self.state.props:
            # 直接生成提示词，不需要调用 LLM
            prompt = f"""画风:{style}，特写，正面拍摄，白色背景
道具描述：{prop.description}
细节描述：{prop.details}"""
            prompts.append(prompt)
        
        self.state.prompts = prompts
        
        return {
            "success": True,
            "prompt_count": len(prompts),
            "prompts": prompts,
        }
    
    # ========================================================================
    # 结果保存
    # ========================================================================
    
    @traceable(name="PropExtractor.save_results")
    def save_results(self) -> Dict[str, Any]:
        """保存结果"""
        if not self.output_manager:
            return {"success": False, "error": "未设置 output_manager"}
        
        # 构建输出内容
        output = {
            "style": self.state.style,
            "props": [p.to_dict() for p in self.state.props],
            "prompts": self.state.prompts,
        }
        
        # 保存 JSON
        output_file = self.output_manager.save_artifact(
            data=output,
            artifact_type="props",
            filename="props.json"
        )
        
        self.state.output_file = str(output_file)
        
        # 同时保存纯文本格式的提示词
        if self.state.prompts:
            prompts_text = "\n\n".join(self.state.prompts)
            self.output_manager.save_artifact(
                data=prompts_text,
                artifact_type="props",
                filename="prompts.txt"
            )
        
        return {
            "success": True,
            "output_file": str(output_file),
        }
    
    def get_formatted_output(self) -> str:
        """获取格式化的输出"""
        if not self.state.prompts:
            return "未生成提示词"
        
        return "\n\n".join(self.state.prompts)
