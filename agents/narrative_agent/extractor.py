"""
📊 叙事结构提取器

实现三层分析逻辑：
- 第一层：章节级分析
- 第二层：分组分析
- 第三层：全局合成
"""

import os
import json
import math
import re
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple

from langsmith import traceable

from schemas import OutputPhase

from .models import (
    NarrativeState,
    ChapterAnalysis,
    BatchNarrativeAnalysis,
    NarrativeStructure,
    Act, ActType,
    Conflict, ConflictType,
    PlotPoint, PlotPointType,
    Storyline, StorylineType,
    CharacterArc, ArcType,
    TimelineEvent,
    POVStructure, POVAnalysis
)
from .prompts import (
    CHAPTER_ANALYSIS_PROMPT,
    GROUP_ANALYSIS_PROMPT,
    ACT_STRUCTURE_PROMPT,
    STORYLINE_SYNTHESIS_PROMPT,
    PLOT_POINTS_PROMPT,
    CHARACTER_ARC_PROMPT,
    TIMELINE_PROMPT,
    POV_ANALYSIS_PROMPT,
    VERIFY_PLOT_POINT_PROMPT,
    CONFLICT_ANALYSIS_PROMPT
)


class NarrativeExtractor:
    """
    叙事结构提取器
    
    实现分层分析策略：
    1. 第一层：章节级分析 - 并行处理每个章节
    2. 第二层：分组分析 - 将章节分组后分析
    3. 第三层：全局合成 - 合成最终叙事结构
    """
    
    def __init__(self, output_manager=None, state: Optional[NarrativeState] = None):
        """
        初始化提取器
        
        Args:
            output_manager: 输出管理器
            state: 初始状态（可选）
        """
        self.output_manager = output_manager
        self.state = state or NarrativeState()
        self.llm = None
        
        # 章节文件缓存
        self._chapters_cache: Dict[int, str] = {}
        self._chapter_list: List[Dict] = []
    
    def set_llm(self, llm):
        """设置 LLM 实例"""
        self.llm = llm
    
    # ========================================================================
    # 初始化方法
    # ========================================================================
    
    def load_chapters_from_project(self) -> Dict[str, Any]:
        """从项目中加载章节信息"""
        if not self.output_manager:
            raise ValueError("需要 output_manager")
        
        chapters_dir = self.output_manager.get_phase_dir(OutputPhase.ANALYSIS) / "chapters"
        
        if not chapters_dir.exists():
            raise FileNotFoundError(f"章节目录不存在: {chapters_dir}")
        
        # 读取 index.json
        index_file = chapters_dir / "index.json"
        self._chapter_list = []
        
        if index_file.exists():
            with open(index_file, 'r', encoding='utf-8') as f:
                index_data = json.load(f)
                # 支持多种格式：chapters 或 files
                chapters_data = index_data.get("chapters", index_data.get("files", []))
                
                for item in chapters_data:
                    # 支持两种格式
                    if "index" in item:
                        # 已有完整格式
                        self._chapter_list.append(item)
                    elif "filename" in item:
                        # files 格式，需要转换
                        match = re.match(r"chapter_(\d+)\.txt", item["filename"])
                        if match:
                            idx = int(match.group(1))
                            self._chapter_list.append({
                                "index": idx,
                                "filepath": str(chapters_dir / item["filename"]),
                                "title": f"第{idx}章"
                            })
        
        # 如果 index.json 没有提供有效章节，扫描目录
        if not self._chapter_list:
            for f in sorted(chapters_dir.glob("chapter_*.txt")):
                match = re.match(r"chapter_(\d+)\.txt", f.name)
                if match:
                    idx = int(match.group(1))
                    self._chapter_list.append({
                        "index": idx,
                        "filepath": str(f),
                        "title": f"第{idx}章"
                    })
        
        self.state.chapters_dir = str(chapters_dir)
        self.state.chapter_count = len(self._chapter_list)
        
        # 计算分组
        per_group = self.state.chapters_per_group
        self.state.num_groups = math.ceil(self.state.chapter_count / per_group)
        
        return {
            "chapters_dir": str(chapters_dir),
            "chapter_count": self.state.chapter_count,
            "chapters_per_group": per_group,
            "num_groups": self.state.num_groups
        }
    
    def load_characters(self) -> Dict[str, Any]:
        """加载人物数据"""
        if not self.output_manager:
            raise ValueError("需要 output_manager")
        
        characters_file = self.output_manager.get_phase_dir(OutputPhase.ANALYSIS) / "characters.json"
        
        if not characters_file.exists():
            self.state.characters = []
            return {"character_count": 0, "message": "未找到人物数据文件"}
        
        with open(characters_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # 提取角色列表（兼容多种格式）
        characters = []
        if "characters" in data:
            # 旧格式：characters 字典
            if isinstance(data["characters"], dict):
                characters = list(data["characters"].values())
            elif isinstance(data["characters"], list):
                characters = data["characters"]
        else:
            # 新格式：按类型分类
            for key in ["main_characters", "supporting_characters", "minor_characters"]:
                if key in data and isinstance(data[key], list):
                    characters.extend(data[key])
        
        self.state.characters = characters
        
        return {
            "character_count": len(self.state.characters),
            "file": str(characters_file)
        }
    
    def get_chapter_list(self) -> List[Dict]:
        """获取章节列表"""
        return self._chapter_list
    
    def read_chapter_content(self, chapter_id: int) -> str:
        """读取章节内容"""
        if chapter_id in self._chapters_cache:
            return self._chapters_cache[chapter_id]
        
        # 查找章节文件
        chapter_info = None
        for ch in self._chapter_list:
            if ch["index"] == chapter_id:
                chapter_info = ch
                break
        
        if not chapter_info:
            # 尝试直接构建路径
            filepath = Path(self.state.chapters_dir) / f"chapter_{chapter_id:03d}.txt"
            if not filepath.exists():
                return f"[错误: 找不到章节 {chapter_id}]"
        else:
            filepath = Path(chapter_info.get("filepath", ""))
            if not filepath.exists():
                filepath = Path(self.state.chapters_dir) / f"chapter_{chapter_id:03d}.txt"
        
        if filepath.exists():
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            self._chapters_cache[chapter_id] = content
            return content
        
        return f"[错误: 找不到章节文件 {filepath}]"
    
    # ========================================================================
    # 第一层：章节级分析
    # ========================================================================
    
    @traceable(name="NarrativeExtractor.analyze_single_chapter")
    def analyze_single_chapter(self, chapter_id: int, content: Optional[str] = None) -> Dict[str, Any]:
        """
        分析单个章节
        
        Args:
            chapter_id: 章节编号
            content: 章节内容（可选，不提供则读取）
            
        Returns:
            章节分析结果
        """
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 获取章节内容
        if content is None:
            content = self.read_chapter_content(chapter_id)
            if content.startswith("[错误"):
                return {"error": content}
        
        # 获取章节标题
        chapter_title = ""
        for ch in self._chapter_list:
            if ch["index"] == chapter_id:
                chapter_title = ch.get("title", f"第{chapter_id}章")
                break
        
        # 构建提示词
        prompt = CHAPTER_ANALYSIS_PROMPT.format(
            chapter_id=chapter_id,
            chapter_title=chapter_title,
            chapter_content=content[:30000]  # 限制长度
        )
        
        try:
            response = self.llm.invoke(prompt)
            result_text = response.content if hasattr(response, 'content') else str(response)
            
            # 解析 JSON
            result = self._extract_json(result_text)
            if result:
                # 创建 ChapterAnalysis 对象
                analysis = ChapterAnalysis(
                    chapter_id=chapter_id,
                    chapter_title=result.get("chapter_title", chapter_title),
                    summary=result.get("summary", ""),
                    key_events=result.get("key_events", []),
                    characters_present=result.get("characters_present", []),
                    emotional_tone=result.get("emotional_tone", ""),
                    tension_level=result.get("tension_level", 5),
                    time_markers=result.get("time_markers", []),
                    location=result.get("location", ""),
                    cliffhanger=result.get("cliffhanger", False),
                    potential_plot_points=result.get("potential_plot_points", [])
                )
                
                # 保存到状态
                self.state.add_chapter_analysis(analysis)
                
                return analysis.to_dict()
            else:
                return {"error": "无法解析 LLM 响应", "raw": result_text[:500]}
                
        except Exception as e:
            return {"error": str(e)}
    
    # ========================================================================
    # 第二层：分组分析
    # ========================================================================
    
    @traceable(name="NarrativeExtractor.analyze_chapter_group")
    def analyze_chapter_group(self, group_id: int) -> Dict[str, Any]:
        """
        分析一组章节
        
        Args:
            group_id: 分组编号（从0开始）
            
        Returns:
            分组分析结果
        """
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 计算该组的章节范围
        per_group = self.state.chapters_per_group
        start_idx = group_id * per_group
        end_idx = min(start_idx + per_group - 1, self.state.chapter_count - 1)
        
        # 获取该组的章节分析
        group_chapter_analyses = []
        for ca in self.state.chapter_analyses:
            if start_idx <= ca.chapter_id <= end_idx:
                group_chapter_analyses.append(ca)
        
        if not group_chapter_analyses:
            return {"error": f"分组 {group_id} 没有章节分析数据"}
        
        # 构建章节摘要
        chapter_summaries = []
        for ca in sorted(group_chapter_analyses, key=lambda x: x.chapter_id):
            summary = f"""### 第 {ca.chapter_id} 章: {ca.chapter_title}
摘要: {ca.summary}
关键事件: {', '.join(ca.key_events[:3]) if ca.key_events else '无'}
出场人物: {', '.join(ca.characters_present[:5]) if ca.characters_present else '无'}
情感基调: {ca.emotional_tone}
紧张度: {ca.tension_level}/10
悬念: {'有' if ca.cliffhanger else '无'}
"""
            chapter_summaries.append(summary)
        
        # 构建人物信息
        characters_info = ""
        if self.state.characters:
            top_chars = self.state.characters[:10]
            chars_list = []
            for c in top_chars:
                name = c.get("name", "未知")
                char_type = c.get("type", "未知")
                chars_list.append(f"- {name} ({char_type})")
            characters_info = "\n".join(chars_list)
        else:
            characters_info = "（未加载人物数据）"
        
        # 构建提示词
        prompt = GROUP_ANALYSIS_PROMPT.format(
            group_id=group_id,
            start_chapter=start_idx,
            end_chapter=end_idx,
            chapter_summaries="\n\n".join(chapter_summaries),
            characters_info=characters_info
        )
        
        try:
            response = self.llm.invoke(prompt)
            result_text = response.content if hasattr(response, 'content') else str(response)
            
            result = self._extract_json(result_text)
            if result:
                analysis = BatchNarrativeAnalysis(
                    group_id=group_id,
                    chapter_range=[start_idx, end_idx],
                    group_summary=result.get("group_summary", ""),
                    local_act_guess=result.get("local_act_guess", ""),
                    storyline_segments=result.get("storyline_segments", []),
                    key_plot_points=result.get("key_plot_points", []),
                    character_development=result.get("character_development", []),
                    tension_curve=result.get("tension_curve", []),
                    conflicts_identified=result.get("conflicts_identified", [])
                )
                
                self.state.add_group_analysis(analysis)
                
                return analysis.to_dict()
            else:
                return {"error": "无法解析 LLM 响应", "raw": result_text[:500]}
                
        except Exception as e:
            return {"error": str(e)}
    
    # ========================================================================
    # 第三层：全局合成
    # ========================================================================
    
    @traceable(name="NarrativeExtractor.synthesize_act_structure")
    def synthesize_act_structure(self) -> Dict[str, Any]:
        """合成幕结构"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 准备分组分析摘要
        group_analyses_text = []
        for ga in self.state.group_analyses:
            text = f"""### 分组 {ga.group_id} (章节 {ga.chapter_range[0]}-{ga.chapter_range[1]})
摘要: {ga.group_summary}
幕猜测: {ga.local_act_guess}
紧张度曲线: {ga.tension_curve}
关键情节节点: {json.dumps(ga.key_plot_points, ensure_ascii=False)}
"""
            group_analyses_text.append(text)
        
        prompt = ACT_STRUCTURE_PROMPT.format(
            total_chapters=self.state.chapter_count,
            num_groups=self.state.num_groups,
            group_analyses="\n\n".join(group_analyses_text)
        )
        
        try:
            response = self.llm.invoke(prompt)
            result_text = response.content if hasattr(response, 'content') else str(response)
            
            result = self._extract_json(result_text)
            if result:
                return result
            else:
                return {"error": "无法解析 LLM 响应", "raw": result_text[:500]}
                
        except Exception as e:
            return {"error": str(e)}
    
    @traceable(name="NarrativeExtractor.synthesize_storylines")
    def synthesize_storylines(self) -> Dict[str, Any]:
        """合成故事线"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 准备分组分析摘要
        group_analyses_text = []
        for ga in self.state.group_analyses:
            text = f"""### 分组 {ga.group_id} (章节 {ga.chapter_range[0]}-{ga.chapter_range[1]})
故事线片段: {json.dumps(ga.storyline_segments, ensure_ascii=False)}
"""
            group_analyses_text.append(text)
        
        # 准备人物信息
        characters_info = ""
        if self.state.characters:
            chars_list = []
            for c in self.state.characters[:15]:
                name = c.get("name", "未知")
                char_type = c.get("type", "未知")
                chars_list.append(f"- {name} ({char_type})")
            characters_info = "\n".join(chars_list)
        else:
            characters_info = "（未加载人物数据）"
        
        prompt = STORYLINE_SYNTHESIS_PROMPT.format(
            group_analyses="\n\n".join(group_analyses_text),
            characters_info=characters_info
        )
        
        try:
            response = self.llm.invoke(prompt)
            result_text = response.content if hasattr(response, 'content') else str(response)
            
            result = self._extract_json(result_text)
            if result:
                return result
            else:
                return {"error": "无法解析 LLM 响应", "raw": result_text[:500]}
                
        except Exception as e:
            return {"error": str(e)}
    
    @traceable(name="NarrativeExtractor.synthesize_plot_points")
    def synthesize_plot_points(self) -> Dict[str, Any]:
        """合成情节节点"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 先获取幕结构
        act_structure = self.synthesize_act_structure()
        
        # 准备分组分析摘要
        group_analyses_text = []
        for ga in self.state.group_analyses:
            text = f"""### 分组 {ga.group_id} (章节 {ga.chapter_range[0]}-{ga.chapter_range[1]})
关键情节节点: {json.dumps(ga.key_plot_points, ensure_ascii=False)}
紧张度曲线: {ga.tension_curve}
"""
            group_analyses_text.append(text)
        
        prompt = PLOT_POINTS_PROMPT.format(
            act_structure=json.dumps(act_structure, ensure_ascii=False, indent=2),
            group_analyses="\n\n".join(group_analyses_text)
        )
        
        try:
            response = self.llm.invoke(prompt)
            result_text = response.content if hasattr(response, 'content') else str(response)
            
            result = self._extract_json(result_text)
            if result:
                return result
            else:
                return {"error": "无法解析 LLM 响应", "raw": result_text[:500]}
                
        except Exception as e:
            return {"error": str(e)}
    
    @traceable(name="NarrativeExtractor.analyze_character_arcs")
    def analyze_character_arcs(self) -> Dict[str, Any]:
        """分析人物弧光"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 准备人物信息
        characters_info = ""
        if self.state.characters:
            chars_list = []
            for c in self.state.characters[:10]:  # 只分析主要角色
                name = c.get("name", "未知")
                char_type = c.get("type", "未知")
                appearance = c.get("appearance", "")
                personality = c.get("personality", [])
                chars_list.append(f"""- {name}
  类型: {char_type}
  性格: {', '.join(personality) if personality else '未知'}
  描述: {appearance[:100] if appearance else '无'}
""")
            characters_info = "\n".join(chars_list)
        else:
            characters_info = "（未加载人物数据）"
        
        # 准备人物发展信息
        character_developments = []
        for ga in self.state.group_analyses:
            if ga.character_development:
                character_developments.append(f"### 分组 {ga.group_id}: {json.dumps(ga.character_development, ensure_ascii=False)}")
        
        prompt = CHARACTER_ARC_PROMPT.format(
            characters_info=characters_info,
            character_developments="\n\n".join(character_developments) if character_developments else "（无人物发展数据）"
        )
        
        try:
            response = self.llm.invoke(prompt)
            result_text = response.content if hasattr(response, 'content') else str(response)
            
            result = self._extract_json(result_text)
            if result:
                return result
            else:
                return {"error": "无法解析 LLM 响应", "raw": result_text[:500]}
                
        except Exception as e:
            return {"error": str(e)}
    
    @traceable(name="NarrativeExtractor.build_timeline")
    def build_timeline(self) -> Dict[str, Any]:
        """构建时间线"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 收集时间标记
        time_markers_text = []
        for ca in self.state.chapter_analyses:
            if ca.time_markers:
                time_markers_text.append(f"章节 {ca.chapter_id}: {', '.join(ca.time_markers)}")
        
        # 收集关键事件
        key_events_text = []
        for ca in self.state.chapter_analyses:
            if ca.key_events:
                key_events_text.append(f"章节 {ca.chapter_id}: {', '.join(ca.key_events[:3])}")
        
        prompt = TIMELINE_PROMPT.format(
            time_markers="\n".join(time_markers_text) if time_markers_text else "（无明确时间标记）",
            key_events="\n".join(key_events_text) if key_events_text else "（无关键事件）"
        )
        
        try:
            response = self.llm.invoke(prompt)
            result_text = response.content if hasattr(response, 'content') else str(response)
            
            result = self._extract_json(result_text)
            if result:
                return result
            else:
                return {"error": "无法解析 LLM 响应", "raw": result_text[:500]}
                
        except Exception as e:
            return {"error": str(e)}
    
    @traceable(name="NarrativeExtractor.detect_pov_structure")
    def detect_pov_structure(self) -> Dict[str, Any]:
        """检测视角结构"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 准备章节信息
        chapter_info_text = []
        for ca in self.state.chapter_analyses[:20]:  # 抽样分析
            chapter_info_text.append(f"""章节 {ca.chapter_id}: {ca.chapter_title}
出场人物: {', '.join(ca.characters_present[:3]) if ca.characters_present else '无'}
情感基调: {ca.emotional_tone}
""")
        
        prompt = POV_ANALYSIS_PROMPT.format(
            chapter_info="\n".join(chapter_info_text)
        )
        
        try:
            response = self.llm.invoke(prompt)
            result_text = response.content if hasattr(response, 'content') else str(response)
            
            result = self._extract_json(result_text)
            if result:
                return result
            else:
                return {"error": "无法解析 LLM 响应", "raw": result_text[:500]}
                
        except Exception as e:
            return {"error": str(e)}
    
    @traceable(name="NarrativeExtractor.synthesize_narrative")
    def synthesize_narrative(self) -> Dict[str, Any]:
        """
        执行完整的第三层全局合成
        """
        try:
            # 1. 合成幕结构
            act_result = self.synthesize_act_structure()
            if "error" in act_result:
                return {"error": f"幕结构合成失败: {act_result['error']}"}
            
            # 2. 合成故事线
            storyline_result = self.synthesize_storylines()
            if "error" in storyline_result:
                return {"error": f"故事线合成失败: {storyline_result['error']}"}
            
            # 3. 合成情节节点
            plot_points_result = self.synthesize_plot_points()
            if "error" in plot_points_result:
                return {"error": f"情节节点合成失败: {plot_points_result['error']}"}
            
            # 4. 分析人物弧光
            arcs_result = self.analyze_character_arcs()
            if "error" in arcs_result:
                return {"error": f"人物弧光分析失败: {arcs_result['error']}"}
            
            # 5. 构建时间线
            timeline_result = self.build_timeline()
            if "error" in timeline_result:
                return {"error": f"时间线构建失败: {timeline_result['error']}"}
            
            # 6. 检测视角结构
            pov_result = self.detect_pov_structure()
            if "error" in pov_result:
                return {"error": f"视角检测失败: {pov_result['error']}"}
            
            # 构建 NarrativeStructure
            acts = []
            for act_data in act_result.get("acts", []):
                acts.append(Act(
                    act_number=act_data.get("act_number", 1),
                    act_type=ActType(act_data.get("act_type", "setup")),
                    start_chapter=act_data.get("start_chapter", 0),
                    end_chapter=act_data.get("end_chapter", 0),
                    summary=act_data.get("summary", ""),
                    key_events=act_data.get("key_events", [])
                ))
            
            conflicts = []
            # 从分组分析中收集冲突
            for ga in self.state.group_analyses:
                for conf_data in ga.conflicts_identified:
                    try:
                        conflicts.append(Conflict(
                            conflict_type=ConflictType(conf_data.get("type", "character_vs_character")),
                            parties=conf_data.get("parties", []),
                            description=conf_data.get("description", ""),
                            introduced_chapter=ga.chapter_range[0] if ga.chapter_range else 0,
                            resolved_chapter=ga.chapter_range[1] if conf_data.get("resolved") else None,
                            is_main_conflict=False
                        ))
                    except (ValueError, KeyError):
                        pass
            
            plot_points = []
            for pp_data in plot_points_result.get("plot_points", []):
                try:
                    plot_points.append(PlotPoint(
                        point_type=PlotPointType(pp_data.get("point_type", "rising_action")),
                        chapter=pp_data.get("chapter", 0),
                        description=pp_data.get("description", ""),
                        impact=pp_data.get("impact", ""),
                        characters_involved=pp_data.get("characters_involved", [])
                    ))
                except (ValueError, KeyError):
                    pass
            
            main_storyline = None
            sub_storylines = []
            if storyline_result.get("main_storyline"):
                ms_data = storyline_result["main_storyline"]
                main_storyline = Storyline(
                    name=ms_data.get("name", "主线"),
                    storyline_type=StorylineType.MAIN,
                    description=ms_data.get("description", ""),
                    main_characters=ms_data.get("main_characters", []),
                    start_chapter=ms_data.get("start_chapter", 0),
                    end_chapter=ms_data.get("end_chapter"),
                    key_events=ms_data.get("key_events", []),
                    is_resolved=ms_data.get("is_resolved", False)
                )
            
            for sl_data in storyline_result.get("sub_storylines", []):
                try:
                    sub_storylines.append(Storyline(
                        name=sl_data.get("name", "支线"),
                        storyline_type=StorylineType(sl_data.get("storyline_type", "other")),
                        description=sl_data.get("description", ""),
                        main_characters=sl_data.get("main_characters", []),
                        start_chapter=sl_data.get("start_chapter", 0),
                        end_chapter=sl_data.get("end_chapter"),
                        key_events=sl_data.get("key_events", []),
                        is_resolved=sl_data.get("is_resolved", False)
                    ))
                except (ValueError, KeyError):
                    pass
            
            character_arcs = []
            for arc_data in arcs_result.get("character_arcs", []):
                try:
                    character_arcs.append(CharacterArc(
                        character_name=arc_data.get("character_name", ""),
                        arc_type=ArcType(arc_data.get("arc_type", "flat")),
                        initial_state=arc_data.get("initial_state", ""),
                        final_state=arc_data.get("final_state", ""),
                        transformation_points=arc_data.get("transformation_points", []),
                        catalyst_events=arc_data.get("catalyst_events", [])
                    ))
                except (ValueError, KeyError):
                    pass
            
            timeline = []
            for te_data in timeline_result.get("timeline", []):
                try:
                    timeline.append(TimelineEvent(
                        event_name=te_data.get("event_name", ""),
                        chapter=te_data.get("chapter", 0),
                        time_marker=te_data.get("time_marker"),
                        related_characters=te_data.get("related_characters", []),
                        related_storylines=te_data.get("related_storylines", []),
                        importance=te_data.get("importance", 5)
                    ))
                except (ValueError, KeyError):
                    pass
            
            pov_structure = POVStructure.THIRD_PERSON_LIMITED
            try:
                pov_structure = POVStructure(pov_result.get("pov_type", "third_limited"))
            except ValueError:
                pass
            
            # 构建最终结构
            narrative_structure = NarrativeStructure(
                acts=acts,
                conflicts=conflicts,
                plot_points=plot_points,
                climax=plot_points_result.get("climax"),
                resolution=plot_points_result.get("resolution"),
                main_storyline=main_storyline,
                sub_storylines=sub_storylines,
                character_arcs=character_arcs,
                timeline=timeline,
                pov_structure=pov_structure,
                total_chapters_analyzed=self.state.chapter_count,
                analysis_notes=act_result.get("analysis_notes", [])
            )
            
            self.state.narrative_structure = narrative_structure
            
            return {
                "success": True,
                "narrative_structure": narrative_structure.to_dict()
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    # ========================================================================
    # 验证方法
    # ========================================================================
    
    def verify_plot_point(self, chapter_id: int, expected_type: str, context: str = "") -> Dict[str, Any]:
        """验证情节节点"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        content = self.read_chapter_content(chapter_id)
        if content.startswith("[错误"):
            return {"error": content}
        
        prompt = VERIFY_PLOT_POINT_PROMPT.format(
            chapter_id=chapter_id,
            expected_type=expected_type,
            context=context,
            chapter_content=content[:20000]
        )
        
        try:
            response = self.llm.invoke(prompt)
            result_text = response.content if hasattr(response, 'content') else str(response)
            
            result = self._extract_json(result_text)
            if result:
                return result
            else:
                return {"error": "无法解析 LLM 响应", "raw": result_text[:500]}
                
        except Exception as e:
            return {"error": str(e)}
    
    # ========================================================================
    # 保存方法
    # ========================================================================
    
    def save_results(self) -> Dict[str, Any]:
        """保存分析结果"""
        if not self.output_manager:
            return {"error": "需要 output_manager"}
        
        output_dir = self.output_manager.get_phase_dir(OutputPhase.ANALYSIS)
        
        # 保存叙事结构
        output_file = output_dir / "narrative.json"
        
        result_data = {
            "chapter_count": self.state.chapter_count,
            "chapters_per_group": self.state.chapters_per_group,
            "num_groups": self.state.num_groups,
            "processed_chapters": self.state.processed_chapters,
            "processed_groups": self.state.processed_groups,
            "chapter_analyses": [ca.to_dict() for ca in self.state.chapter_analyses],
            "group_analyses": [ga.to_dict() for ga in self.state.group_analyses],
            "narrative_structure": self.state.narrative_structure.to_dict() if self.state.narrative_structure else None
        }
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result_data, f, ensure_ascii=False, indent=2)
        
        self.state.output_file = str(output_file)
        
        return {
            "output_file": str(output_file),
            "chapter_analyses_count": len(self.state.chapter_analyses),
            "group_analyses_count": len(self.state.group_analyses),
            "has_narrative_structure": self.state.narrative_structure is not None
        }
    
    # ========================================================================
    # 完整流程
    # ========================================================================
    
    def run_full_analysis(self) -> Dict[str, Any]:
        """执行完整分析流程"""
        from concurrent.futures import ThreadPoolExecutor, as_completed
        import time
        
        results = {
            "layer1": {"status": "pending"},
            "layer2": {"status": "pending"},
            "layer3": {"status": "pending"},
            "save": {"status": "pending"}
        }
        
        try:
            # 第一层：并发分析所有章节
            self.state.current_layer = 1
            chapters = self.get_chapter_list()
            
            def analyze_chapter(chapter_id):
                return self.analyze_single_chapter(chapter_id)
            
            with ThreadPoolExecutor(max_workers=30) as executor:
                futures = {executor.submit(analyze_chapter, ch["index"]): ch["index"] for ch in chapters}
                processed = 0
                for future in as_completed(futures):
                    chapter_id = futures[future]
                    try:
                        result = future.result()
                        if "error" not in result:
                            processed += 1
                    except Exception:
                        pass
            
            results["layer1"] = {
                "status": "completed",
                "processed": processed,
                "total": len(chapters)
            }
            
            # 第二层：并发分析所有分组
            self.state.current_layer = 2
            num_groups = self.state.num_groups
            
            def analyze_group(group_id):
                return self.analyze_chapter_group(group_id)
            
            with ThreadPoolExecutor(max_workers=10) as executor:
                futures = {executor.submit(analyze_group, gid): gid for gid in range(num_groups)}
                processed = 0
                for future in as_completed(futures):
                    group_id = futures[future]
                    try:
                        result = future.result()
                        if "error" not in result:
                            processed += 1
                    except Exception:
                        pass
            
            results["layer2"] = {
                "status": "completed",
                "processed": processed,
                "total": num_groups
            }
            
            # 第三层：全局合成
            self.state.current_layer = 3
            synth_result = self.synthesize_narrative()
            
            if "error" in synth_result:
                results["layer3"] = {"status": "failed", "error": synth_result["error"]}
            else:
                results["layer3"] = {"status": "completed"}
            
            # 保存
            save_result = self.save_results()
            results["save"] = {
                "status": "completed",
                "output_file": save_result.get("output_file")
            }
            
            return {
                "success": True,
                "results": results,
                "summary": self.state.get_summary()
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "results": results
            }
    
    # ========================================================================
    # 辅助方法
    # ========================================================================
    
    def _extract_json(self, text: str) -> Optional[Dict]:
        """从文本中提取 JSON"""
        # 尝试找到 JSON 代码块
        json_match = re.search(r'```(?:json)?\s*(\{[\s\S]*?\})\s*```', text)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass
        
        # 尝试找到数组
        json_match = re.search(r'```(?:json)?\s*(\[[\s\S]*?\])\s*```', text)
        if json_match:
            try:
                return {"items": json.loads(json_match.group(1))}
            except json.JSONDecodeError:
                pass
        
        # 尝试直接解析整个文本
        try:
            # 找到第一个 { 和最后一个 }
            start = text.find('{')
            end = text.rfind('}')
            if start != -1 and end != -1:
                return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass
        
        # 尝试找数组
        try:
            start = text.find('[')
            end = text.rfind(']')
            if start != -1 and end != -1:
                return {"items": json.loads(text[start:end + 1])}
        except json.JSONDecodeError:
            pass
        
        return None

