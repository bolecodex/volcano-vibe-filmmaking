"""
🔥 爆点识别器

核心实现：从章节内容中识别爆点场景
"""

import asyncio
import json
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, as_completed

from langsmith import traceable

from .prompts import (
    CHAPTER_VIRAL_SCAN_PROMPT,
    VIRAL_RANKING_PROMPT,
    VIRAL_ENHANCEMENT_PROMPT,
    SATISFYING_MOMENT_ANALYSIS_PROMPT,
    SHIP_MOMENT_ANALYSIS_PROMPT
)


@dataclass
class ViralMoment:
    """爆点数据结构"""
    moment_id: str
    chapter_id: int
    type: str  # iconic_scene/quotable_line/ship_moment/plot_twist/emotional_peak/cliffhanger
    subtype: str = ""
    title: str = ""
    description: str = ""
    original_text: str = ""
    characters_involved: List[str] = field(default_factory=list)
    cp_pair: List[str] = field(default_factory=list)
    quotable_lines: List[str] = field(default_factory=list)
    scores: Dict[str, float] = field(default_factory=dict)
    adaptation_notes: str = ""
    clip_potential: str = ""
    hashtag_suggestions: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "moment_id": self.moment_id,
            "chapter_id": self.chapter_id,
            "type": self.type,
            "subtype": self.subtype,
            "title": self.title,
            "description": self.description,
            "original_text": self.original_text,
            "characters_involved": self.characters_involved,
            "cp_pair": self.cp_pair,
            "quotable_lines": self.quotable_lines,
            "scores": self.scores,
            "adaptation_notes": self.adaptation_notes,
            "clip_potential": self.clip_potential,
            "hashtag_suggestions": self.hashtag_suggestions
        }


@dataclass
class ViralDetectorState:
    """爆点识别器状态"""
    chapters_scanned: int = 0
    total_moments: int = 0
    moments_by_chapter: Dict[int, List[ViralMoment]] = field(default_factory=dict)
    all_moments: List[ViralMoment] = field(default_factory=list)
    rankings: Dict[str, List] = field(default_factory=dict)
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    def get_summary(self) -> Dict:
        type_counts = {}
        for m in self.all_moments:
            type_counts[m.type] = type_counts.get(m.type, 0) + 1
        
        return {
            "chapters_scanned": self.chapters_scanned,
            "total_moments": self.total_moments,
            "moments_by_type": type_counts,
            "top_score": max([m.scores.get("total", 0) for m in self.all_moments]) if self.all_moments else 0,
            "has_rankings": bool(self.rankings)
        }


class ViralMomentDetector:
    """爆点识别器"""
    
    def __init__(
        self,
        output_manager=None,
        progress_callback=None
    ):
        self.output_manager = output_manager
        self.progress_callback = progress_callback
        self.state = ViralDetectorState()
        self.llm = None
        
        # 缓存
        self._chapters_cache = {}
        self._characters_cache = None
    
    def set_llm(self, llm):
        """设置 LLM"""
        self.llm = llm
    
    def set_progress_callback(self, callback):
        """设置进度回调"""
        self.progress_callback = callback
    
    def _report_progress(self, progress: int, message: str):
        """报告进度"""
        if self.progress_callback:
            self.progress_callback({"progress": progress, "message": message})
        self.state.messages.append(message)
    
    def _parse_json_response(self, response_text: str) -> Dict:
        """解析 LLM 返回的 JSON"""
        try:
            # 尝试直接解析
            return json.loads(response_text)
        except json.JSONDecodeError:
            # 尝试提取 JSON 块
            import re
            json_match = re.search(r'```json\s*(.*?)\s*```', response_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(1))
            # 尝试找到 { 开始的内容
            start = response_text.find('{')
            end = response_text.rfind('}') + 1
            if start != -1 and end > start:
                return json.loads(response_text[start:end])
            raise
    
    # ========================================================================
    # 数据加载
    # ========================================================================
    
    def load_chapters(self) -> Dict[str, Any]:
        """加载章节数据"""
        if not self.output_manager:
            return {"error": "未设置 output_manager"}
        
        from core.state import ArtifactType
        
        # 加载章节列表
        chapters_data = self.output_manager.load_artifact(ArtifactType.CHAPTERS)
        if not chapters_data:
            return {"error": "未找到章节数据，请先运行章节分割"}
        
        self._chapters_cache = {ch["index"]: ch for ch in chapters_data}
        
        return {
            "chapter_count": len(chapters_data),
            "chapters": list(self._chapters_cache.keys())
        }
    
    def load_characters(self) -> Dict[str, Any]:
        """加载角色数据"""
        if not self.output_manager:
            return {"error": "未设置 output_manager"}
        
        from core.state import ArtifactType
        
        characters_data = self.output_manager.load_artifact(ArtifactType.CHARACTERS)
        if characters_data:
            self._characters_cache = characters_data
            return {"character_count": len(characters_data)}
        
        return {"character_count": 0}
    
    def _get_characters_info(self) -> str:
        """获取角色信息摘要"""
        if not self._characters_cache:
            return "无角色数据"
        
        lines = []
        for char in self._characters_cache[:20]:  # 最多20个
            name = char.get("name", "未知")
            char_type = char.get("type", "unknown")
            lines.append(f"- {name} ({char_type})")
        
        return "\n".join(lines)
    
    # ========================================================================
    # 章节爆点扫描
    # ========================================================================
    
    @traceable(name="ViralDetector.scan_chapter", run_type="llm")
    def scan_chapter(self, chapter_id: int) -> Dict[str, Any]:
        """扫描单个章节的爆点"""
        if chapter_id not in self._chapters_cache:
            return {"error": f"章节 {chapter_id} 不存在"}
        
        chapter = self._chapters_cache[chapter_id]
        
        prompt = CHAPTER_VIRAL_SCAN_PROMPT.format(
            chapter_id=chapter_id,
            chapter_title=chapter.get("title", f"第{chapter_id}章"),
            chapter_content=chapter.get("content", ""),
            characters_info=self._get_characters_info()
        )
        
        try:
            response = self.llm.invoke(prompt)
            result = self._parse_json_response(response.content)
            
            # 解析爆点
            moments = []
            for m_data in result.get("viral_moments", []):
                moment = ViralMoment(
                    moment_id=m_data.get("moment_id", f"ch{chapter_id}_m{len(moments)+1}"),
                    chapter_id=chapter_id,
                    type=m_data.get("type", "unknown"),
                    subtype=m_data.get("subtype", ""),
                    title=m_data.get("title", ""),
                    description=m_data.get("description", ""),
                    original_text=m_data.get("original_text", ""),
                    characters_involved=m_data.get("characters_involved", []),
                    cp_pair=m_data.get("cp_pair", []),
                    quotable_lines=m_data.get("quotable_lines", []),
                    scores=m_data.get("scores", {}),
                    adaptation_notes=m_data.get("adaptation_notes", ""),
                    clip_potential=m_data.get("clip_potential", ""),
                    hashtag_suggestions=m_data.get("hashtag_suggestions", [])
                )
                moments.append(moment)
            
            # 更新状态
            self.state.moments_by_chapter[chapter_id] = moments
            self.state.all_moments.extend(moments)
            self.state.total_moments += len(moments)
            
            return {
                "chapter_id": chapter_id,
                "moments_found": len(moments),
                "chapter_viral_score": result.get("chapter_viral_score", 0),
                "top_moment": result.get("top_moment")
            }
            
        except Exception as e:
            self.state.errors.append(f"章节 {chapter_id} 扫描失败: {str(e)}")
            return {"error": str(e)}
    
    @traceable(name="ViralDetector.scan_all_chapters", run_type="chain")
    def scan_all_chapters(self, max_concurrency: int = 20) -> Dict[str, Any]:
        """并发扫描所有章节"""
        if not self._chapters_cache:
            load_result = self.load_chapters()
            if "error" in load_result:
                return load_result
        
        chapter_ids = list(self._chapters_cache.keys())
        total = len(chapter_ids)
        completed = 0
        
        self._report_progress(0, f"开始扫描 {total} 个章节的爆点...")
        
        results = []
        
        with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
            futures = {
                executor.submit(self.scan_chapter, ch_id): ch_id 
                for ch_id in chapter_ids
            }
            
            for future in as_completed(futures):
                ch_id = futures[future]
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    self.state.errors.append(f"章节 {ch_id} 扫描异常: {str(e)}")
                
                completed += 1
                progress = int(completed / total * 80)
                self._report_progress(progress, f"已扫描 {completed}/{total} 章节")
        
        self.state.chapters_scanned = total
        
        self._report_progress(80, "章节扫描完成，开始全局排序...")
        
        return {
            "chapters_scanned": total,
            "total_moments": self.state.total_moments,
            "errors": len(self.state.errors)
        }
    
    # ========================================================================
    # 全局排序
    # ========================================================================
    
    @traceable(name="ViralDetector.rank_moments", run_type="llm")
    def rank_moments(self) -> Dict[str, Any]:
        """对所有爆点进行全局排序"""
        if not self.state.all_moments:
            return {"error": "没有爆点数据，请先扫描章节"}
        
        # 准备数据
        moments_data = [m.to_dict() for m in self.state.all_moments]
        
        prompt = VIRAL_RANKING_PROMPT.format(
            all_viral_moments=json.dumps(moments_data, ensure_ascii=False, indent=2)
        )
        
        try:
            response = self.llm.invoke(prompt)
            result = self._parse_json_response(response.content)
            
            self.state.rankings = result
            
            self._report_progress(90, "爆点排序完成")
            
            return {
                "top_iconic_scenes": len(result.get("top_iconic_scenes", [])),
                "top_quotable_lines": len(result.get("top_quotable_lines", [])),
                "top_ship_moments": len(result.get("top_ship_moments", [])),
                "top_plot_twists": len(result.get("top_plot_twists", [])),
                "top_cliffhangers": len(result.get("top_cliffhangers", []))
            }
            
        except Exception as e:
            self.state.errors.append(f"排序失败: {str(e)}")
            return {"error": str(e)}
    
    # ========================================================================
    # 爆点强化
    # ========================================================================
    
    @traceable(name="ViralDetector.enhance_moment", run_type="llm")
    def enhance_moment(self, moment_id: str) -> Dict[str, Any]:
        """为指定爆点生成强化建议"""
        # 查找爆点
        moment = None
        for m in self.state.all_moments:
            if m.moment_id == moment_id:
                moment = m
                break
        
        if not moment:
            return {"error": f"未找到爆点: {moment_id}"}
        
        prompt = VIRAL_ENHANCEMENT_PROMPT.format(
            moment_data=json.dumps(moment.to_dict(), ensure_ascii=False),
            original_text=moment.original_text,
            moment_id=moment_id
        )
        
        try:
            response = self.llm.invoke(prompt)
            result = self._parse_json_response(response.content)
            return result
        except Exception as e:
            return {"error": str(e)}
    
    # ========================================================================
    # 保存结果
    # ========================================================================
    
    def save_results(self) -> Dict[str, Any]:
        """保存爆点识别结果"""
        if not self.output_manager:
            return {"error": "未设置 output_manager"}
        
        from core.state import ArtifactType
        
        # 准备数据
        data = {
            "summary": self.state.get_summary(),
            "all_moments": [m.to_dict() for m in self.state.all_moments],
            "moments_by_chapter": {
                str(k): [m.to_dict() for m in v] 
                for k, v in self.state.moments_by_chapter.items()
            },
            "rankings": self.state.rankings
        }
        
        # 保存
        self.output_manager.save_artifact(
            ArtifactType.VIRAL_MOMENTS,
            data,
            "viral_moments.json"
        )
        
        self._report_progress(100, "爆点数据已保存")
        
        return {"saved": True, "total_moments": self.state.total_moments}
    
    # ========================================================================
    # 完整流程
    # ========================================================================
    
    def run_full_detection(self, max_concurrency: int = 20) -> Dict[str, Any]:
        """运行完整的爆点识别流程"""
        # 1. 加载数据
        self.load_chapters()
        self.load_characters()
        
        # 2. 扫描所有章节
        scan_result = self.scan_all_chapters(max_concurrency)
        if "error" in scan_result:
            return scan_result
        
        # 3. 全局排序
        rank_result = self.rank_moments()
        
        # 4. 保存结果
        save_result = self.save_results()
        
        return {
            "success": True,
            "summary": self.state.get_summary(),
            "rankings": self.state.rankings
        }
