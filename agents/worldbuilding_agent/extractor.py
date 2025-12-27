"""
📊 世界观构建提取器

实现三层分析逻辑：
- 第一层：章节级线索提取
- 第二层：分组整合
- 第三层：全局合成
"""

import os
import json
import math
import re
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple

from langsmith import traceable

from core.state import OutputPhase, ArtifactType as StateArtifactType
from core.domain import (
    WorldbuildingState,
    ChapterWorldbuildingClues,
    GroupWorldbuildingData,
    WorldbuildingData,
    WorldbuildingMeta,
    WorldType,
    Era, PeriodType, HistoricalEvent,
    Geography, Region, RegionType, Location, LocationType,
    Society, SocialClass, EconomySystem, CulturalPractice,
    PowerSystem, PowerSystemType, PowerLevel, Ability,
    Faction, FactionType,
    WorldArtifact as Artifact, WorldArtifactType as ArtifactType,
    Creature, CreatureType,
    LanguageTerms, Honorific, Term,
    VisualGuidelines
)
from .prompts import (
    CHAPTER_CLUES_PROMPT,
    GROUP_CONSOLIDATION_PROMPT,
    ERA_SYNTHESIS_PROMPT,
    GEOGRAPHY_SYNTHESIS_PROMPT,
    SOCIETY_SYNTHESIS_PROMPT,
    POWER_SYSTEM_SYNTHESIS_PROMPT,
    FACTIONS_SYNTHESIS_PROMPT,
    ARTIFACTS_CREATURES_PROMPT,
    LANGUAGE_TERMS_PROMPT,
    VISUAL_GUIDELINES_PROMPT,
    NOVEL_TYPE_DETECTION_PROMPT,
    CONSISTENCY_CHECK_PROMPT,
    WORLDBUILDING_SYNTHESIS_PROMPT
)


class WorldbuildingExtractor:
    """
    世界观构建提取器
    
    实现分层分析策略：
    1. 第一层：章节级线索提取 - 并行处理每个章节
    2. 第二层：分组整合 - 将章节分组后整合
    3. 第三层：全局合成 - 合成最终世界观设定
    """
    
    def __init__(self, output_manager=None, state: Optional[WorldbuildingState] = None):
        """
        初始化提取器
        
        Args:
            output_manager: 输出管理器
            state: 初始状态（可选）
        """
        self.output_manager = output_manager
        self.state = state or WorldbuildingState()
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
                chapters_data = index_data.get("chapters", index_data.get("files", []))
                
                for item in chapters_data:
                    if "index" in item:
                        self._chapter_list.append(item)
                    elif "filename" in item:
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
            # 支持 .txt 和 .md 两种格式
            for pattern in ["chapter_*.txt", "chapter_*.md"]:
                for f in sorted(chapters_dir.glob(pattern)):
                    match = re.match(r"chapter_(\d+)\.(txt|md)", f.name)
                    if match:
                        idx = int(match.group(1))
                        # 避免重复添加
                        if not any(ch["index"] == idx for ch in self._chapter_list):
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
    
    def load_narrative(self) -> Dict[str, Any]:
        """加载叙事结构数据（可选）"""
        if not self.output_manager:
            raise ValueError("需要 output_manager")
        
        narrative_file = self.output_manager.get_phase_dir(OutputPhase.ANALYSIS) / "narrative.json"
        
        if not narrative_file.exists():
            self.state.narrative = None
            return {"has_narrative": False, "message": "未找到叙事数据文件"}
        
        with open(narrative_file, 'r', encoding='utf-8') as f:
            self.state.narrative = json.load(f)
        
        return {
            "has_narrative": True,
            "file": str(narrative_file)
        }
    
    def get_chapter_list(self) -> List[Dict]:
        """获取章节列表"""
        return self._chapter_list
    
    def read_chapter_content(self, chapter_id: int) -> str:
        """读取章节内容"""
        if chapter_id in self._chapters_cache:
            return self._chapters_cache[chapter_id]
        
        chapter_info = None
        for ch in self._chapter_list:
            if ch["index"] == chapter_id:
                chapter_info = ch
                break
        
        if not chapter_info:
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
    # 小说类型检测
    # ========================================================================
    
    @traceable(name="WorldbuildingExtractor.detect_novel_type")
    def detect_novel_type(self) -> Dict[str, Any]:
        """检测小说类型"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 准备章节标题
        chapter_titles = [ch.get("title", f"第{ch['index']}章") for ch in self._chapter_list[:30]]
        
        # 准备人物信息
        characters_info = ""
        if self.state.characters:
            chars = self.state.characters[:10]
            chars_list = []
            for c in chars:
                name = c.get("name", "未知")
                abilities = c.get("abilities", [])
                affiliation = c.get("affiliation", "")
                chars_list.append(f"- {name}: 能力[{', '.join(abilities[:3])}], 势力[{affiliation}]")
            characters_info = "\n".join(chars_list)
        else:
            characters_info = "（未加载人物数据）"
        
        # 读取部分章节内容作为样本
        sample_summaries = []
        for ch in self._chapter_list[:5]:
            content = self.read_chapter_content(ch["index"])
            if not content.startswith("[错误"):
                sample_summaries.append(f"第{ch['index']}章: {content[:500]}...")
        
        prompt = NOVEL_TYPE_DETECTION_PROMPT.format(
            chapter_titles="\n".join(chapter_titles),
            sample_summaries="\n\n".join(sample_summaries),
            characters_info=characters_info
        )
        
        try:
            response = self.llm.invoke(prompt)
            result_text = response.content if hasattr(response, 'content') else str(response)
            
            result = self._extract_json(result_text)
            if result:
                self.state.detected_novel_type = result.get("novel_type", "其他")
                return result
            else:
                return {"error": "无法解析 LLM 响应", "raw": result_text[:500]}
                
        except Exception as e:
            return {"error": str(e)}
    
    # ========================================================================
    # 第一层：章节级线索提取
    # ========================================================================
    
    @traceable(name="WorldbuildingExtractor.extract_chapter_clues")
    def extract_chapter_clues(self, chapter_id: int, content: Optional[str] = None) -> Dict[str, Any]:
        """
        从单个章节提取世界观线索
        
        Args:
            chapter_id: 章节编号
            content: 章节内容（可选，不提供则读取）
            
        Returns:
            章节线索提取结果
        """
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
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
        
        prompt = CHAPTER_CLUES_PROMPT.format(
            chapter_id=chapter_id,
            chapter_title=chapter_title,
            chapter_content=content[:30000]  # 限制长度
        )
        
        try:
            response = self.llm.invoke(prompt)
            result_text = response.content if hasattr(response, 'content') else str(response)
            
            result = self._extract_json(result_text)
            if result:
                clues = ChapterWorldbuildingClues(
                    chapter_id=chapter_id,
                    chapter_title=result.get("chapter_title", chapter_title),
                    locations_mentioned=result.get("locations_mentioned", []),
                    temporal_clues=result.get("temporal_clues", []),
                    power_mentions=result.get("power_mentions", []),
                    social_clues=result.get("social_clues", []),
                    artifact_mentions=result.get("artifact_mentions", []),
                    faction_mentions=result.get("faction_mentions", []),
                    rule_mentions=result.get("rule_mentions", []),
                    visual_descriptions=result.get("visual_descriptions", []),
                    confidence=result.get("confidence", 0.5)
                )
                
                self.state.add_chapter_clues(clues)
                
                return clues.to_dict()
            else:
                return {"error": "无法解析 LLM 响应", "raw": result_text[:500]}
                
        except Exception as e:
            return {"error": str(e)}
    
    # ========================================================================
    # 第二层：分组整合
    # ========================================================================
    
    @traceable(name="WorldbuildingExtractor.consolidate_group")
    def consolidate_group(self, group_id: int) -> Dict[str, Any]:
        """
        整合一组章节的世界观数据
        
        Args:
            group_id: 分组编号（从0开始）
            
        Returns:
            分组整合结果
        """
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 计算该组的章节范围
        per_group = self.state.chapters_per_group
        start_idx = group_id * per_group
        end_idx = min(start_idx + per_group - 1, self.state.chapter_count - 1)
        
        # 获取该组的章节线索
        group_clues = []
        for clues in self.state.chapter_clues:
            if start_idx <= clues.chapter_id <= end_idx:
                group_clues.append(clues)
        
        if not group_clues:
            return {"error": f"分组 {group_id} 没有章节线索数据"}
        
        # 构建线索汇总
        clues_list = []
        for clues in sorted(group_clues, key=lambda x: x.chapter_id):
            clue_text = f"""### 第 {clues.chapter_id} 章: {clues.chapter_title}
地点: {json.dumps(clues.locations_mentioned, ensure_ascii=False)}
时间线索: {json.dumps(clues.temporal_clues, ensure_ascii=False)}
力量体系: {json.dumps(clues.power_mentions, ensure_ascii=False)}
社会信息: {json.dumps(clues.social_clues, ensure_ascii=False)}
物品: {json.dumps(clues.artifact_mentions, ensure_ascii=False)}
势力: {json.dumps(clues.faction_mentions, ensure_ascii=False)}
规则: {json.dumps(clues.rule_mentions, ensure_ascii=False)}
视觉描述: {json.dumps(clues.visual_descriptions, ensure_ascii=False)}
"""
            clues_list.append(clue_text)
        
        # 构建人物信息
        characters_summary = ""
        if self.state.characters:
            chars = self.state.characters[:15]
            chars_list = []
            for c in chars:
                name = c.get("name", "未知")
                affiliation = c.get("affiliation", "")
                chars_list.append(f"- {name} (势力: {affiliation})")
            characters_summary = "\n".join(chars_list)
        else:
            characters_summary = "（未加载人物数据）"
        
        prompt = GROUP_CONSOLIDATION_PROMPT.format(
            group_id=group_id,
            start_chapter=start_idx,
            end_chapter=end_idx,
            chapter_clues_list="\n\n".join(clues_list),
            characters_summary=characters_summary
        )
        
        try:
            response = self.llm.invoke(prompt)
            result_text = response.content if hasattr(response, 'content') else str(response)
            
            result = self._extract_json(result_text)
            if result:
                group_data = GroupWorldbuildingData(
                    group_id=group_id,
                    chapter_range=[start_idx, end_idx],
                    consolidated_locations=result.get("consolidated_locations", []),
                    power_system_fragments=result.get("power_system_fragments", {}),
                    faction_info=result.get("faction_info", []),
                    society_fragments=result.get("society_fragments", {}),
                    artifacts_list=result.get("artifacts_list", []),
                    temporal_info=result.get("temporal_info", {}),
                    visual_keywords=result.get("visual_keywords", []),
                    conflicts_or_uncertainties=result.get("conflicts_or_uncertainties", [])
                )
                
                self.state.add_group_data(group_data)
                
                return group_data.to_dict()
            else:
                return {"error": "无法解析 LLM 响应", "raw": result_text[:500]}
                
        except Exception as e:
            return {"error": str(e)}
    
    # ========================================================================
    # 第三层：全局合成
    # ========================================================================
    
    @traceable(name="WorldbuildingExtractor.synthesize_era")
    def synthesize_era(self) -> Dict[str, Any]:
        """合成时代设定"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 收集时代信息
        temporal_data = []
        for gd in self.state.group_data:
            if gd.temporal_info:
                temporal_data.append(f"### 分组 {gd.group_id}: {json.dumps(gd.temporal_info, ensure_ascii=False)}")
        
        prompt = ERA_SYNTHESIS_PROMPT.format(
            novel_type=self.state.detected_novel_type or "未知",
            temporal_data="\n\n".join(temporal_data) if temporal_data else "（无时代信息）"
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
    
    @traceable(name="WorldbuildingExtractor.synthesize_geography")
    def synthesize_geography(self) -> Dict[str, Any]:
        """合成地理设定"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 收集地点信息
        location_data = []
        for gd in self.state.group_data:
            if gd.consolidated_locations:
                location_data.append(f"### 分组 {gd.group_id}: {json.dumps(gd.consolidated_locations, ensure_ascii=False)}")
        
        prompt = GEOGRAPHY_SYNTHESIS_PROMPT.format(
            novel_type=self.state.detected_novel_type or "未知",
            location_data="\n\n".join(location_data) if location_data else "（无地点信息）"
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
    
    @traceable(name="WorldbuildingExtractor.synthesize_society")
    def synthesize_society(self) -> Dict[str, Any]:
        """合成社会体系"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 收集社会信息
        society_data = []
        for gd in self.state.group_data:
            if gd.society_fragments:
                society_data.append(f"### 分组 {gd.group_id}: {json.dumps(gd.society_fragments, ensure_ascii=False)}")
        
        # 准备人物信息
        characters_summary = ""
        if self.state.characters:
            chars_list = []
            for c in self.state.characters[:15]:
                name = c.get("name", "未知")
                affiliation = c.get("affiliation", "")
                title = c.get("title", "")
                chars_list.append(f"- {name}: {title}, 势力: {affiliation}")
            characters_summary = "\n".join(chars_list)
        
        prompt = SOCIETY_SYNTHESIS_PROMPT.format(
            novel_type=self.state.detected_novel_type or "未知",
            society_data="\n\n".join(society_data) if society_data else "（无社会信息）",
            characters_summary=characters_summary or "（无人物信息）"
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
    
    @traceable(name="WorldbuildingExtractor.synthesize_power_system")
    def synthesize_power_system(self) -> Dict[str, Any]:
        """合成力量体系"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 收集力量体系信息
        power_data = []
        for gd in self.state.group_data:
            if gd.power_system_fragments:
                power_data.append(f"### 分组 {gd.group_id}: {json.dumps(gd.power_system_fragments, ensure_ascii=False)}")
        
        # 准备人物能力信息
        characters_abilities = ""
        if self.state.characters:
            chars_list = []
            for c in self.state.characters[:15]:
                name = c.get("name", "未知")
                abilities = c.get("abilities", [])
                if abilities:
                    chars_list.append(f"- {name}: {', '.join(abilities[:3])}")
            characters_abilities = "\n".join(chars_list)
        
        prompt = POWER_SYSTEM_SYNTHESIS_PROMPT.format(
            novel_type=self.state.detected_novel_type or "未知",
            power_data="\n\n".join(power_data) if power_data else "（无力量体系信息）",
            characters_abilities=characters_abilities or "（无人物能力信息）"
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
    
    @traceable(name="WorldbuildingExtractor.synthesize_factions")
    def synthesize_factions(self) -> Dict[str, Any]:
        """合成势力组织"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 收集势力信息
        faction_data = []
        for gd in self.state.group_data:
            if gd.faction_info:
                faction_data.append(f"### 分组 {gd.group_id}: {json.dumps(gd.faction_info, ensure_ascii=False)}")
        
        # 准备人物势力归属
        characters_affiliations = ""
        if self.state.characters:
            chars_list = []
            for c in self.state.characters[:20]:
                name = c.get("name", "未知")
                affiliation = c.get("affiliation", "")
                if affiliation:
                    chars_list.append(f"- {name}: {affiliation}")
            characters_affiliations = "\n".join(chars_list)
        
        prompt = FACTIONS_SYNTHESIS_PROMPT.format(
            novel_type=self.state.detected_novel_type or "未知",
            faction_data="\n\n".join(faction_data) if faction_data else "（无势力信息）",
            characters_affiliations=characters_affiliations or "（无人物势力信息）"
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
    
    @traceable(name="WorldbuildingExtractor.synthesize_artifacts_creatures")
    def synthesize_artifacts_creatures(self) -> Dict[str, Any]:
        """合成物品和生物种族"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 收集物品信息
        artifacts_data = []
        creatures_data = []
        for gd in self.state.group_data:
            if gd.artifacts_list:
                artifacts_data.append(f"### 分组 {gd.group_id}: {json.dumps(gd.artifacts_list, ensure_ascii=False)}")
        
        prompt = ARTIFACTS_CREATURES_PROMPT.format(
            artifacts_data="\n\n".join(artifacts_data) if artifacts_data else "（无物品信息）",
            creatures_data="（需从章节线索中提取）"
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
    
    @traceable(name="WorldbuildingExtractor.synthesize_language_terms")
    def synthesize_language_terms(self) -> Dict[str, Any]:
        """合成语言术语"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 收集社会信息
        society_data = []
        for gd in self.state.group_data:
            if gd.society_fragments:
                society_data.append(json.dumps(gd.society_fragments, ensure_ascii=False))
        
        # 准备人物数据
        characters_data = ""
        if self.state.characters:
            chars_list = []
            for c in self.state.characters[:15]:
                name = c.get("name", "未知")
                title = c.get("title", "")
                chars_list.append(f"- {name}: {title}")
            characters_data = "\n".join(chars_list)
        
        prompt = LANGUAGE_TERMS_PROMPT.format(
            novel_type=self.state.detected_novel_type or "未知",
            society_data="\n".join(society_data) if society_data else "（无社会信息）",
            characters_data=characters_data or "（无人物信息）"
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
    
    @traceable(name="WorldbuildingExtractor.synthesize_visual_guidelines")
    def synthesize_visual_guidelines(self) -> Dict[str, Any]:
        """合成视觉指南"""
        if not self.llm:
            return {"error": "LLM 未初始化"}
        
        # 收集视觉关键词
        visual_keywords = []
        for gd in self.state.group_data:
            visual_keywords.extend(gd.visual_keywords)
        
        # 收集势力标志元素
        faction_elements = []
        for gd in self.state.group_data:
            for faction in gd.faction_info:
                if faction.get("signature_elements"):
                    faction_elements.append(f"- {faction.get('name', '未知')}: {faction.get('signature_elements')}")
        
        # 收集地点视觉描述
        location_visuals = []
        for gd in self.state.group_data:
            for loc in gd.consolidated_locations:
                if loc.get("visual_description"):
                    location_visuals.append(f"- {loc.get('name', '未知')}: {loc.get('visual_description')}")
        
        prompt = VISUAL_GUIDELINES_PROMPT.format(
            novel_type=self.state.detected_novel_type or "未知",
            visual_keywords=list(set(visual_keywords)) if visual_keywords else ["（无视觉关键词）"],
            faction_elements="\n".join(faction_elements) if faction_elements else "（无势力元素）",
            location_visuals="\n".join(location_visuals[:10]) if location_visuals else "（无地点视觉描述）"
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
    
    @traceable(name="WorldbuildingExtractor.synthesize_worldbuilding")
    def synthesize_worldbuilding(self) -> Dict[str, Any]:
        """
        执行完整的第三层全局合成
        """
        try:
            # 1. 合成时代设定
            era_result = self.synthesize_era()
            if "error" in era_result:
                return {"error": f"时代设定合成失败: {era_result['error']}"}
            
            # 2. 合成地理设定
            geography_result = self.synthesize_geography()
            if "error" in geography_result:
                return {"error": f"地理设定合成失败: {geography_result['error']}"}
            
            # 3. 合成社会体系
            society_result = self.synthesize_society()
            if "error" in society_result:
                return {"error": f"社会体系合成失败: {society_result['error']}"}
            
            # 4. 合成力量体系
            power_result = self.synthesize_power_system()
            if "error" in power_result:
                return {"error": f"力量体系合成失败: {power_result['error']}"}
            
            # 5. 合成势力组织
            factions_result = self.synthesize_factions()
            if "error" in factions_result:
                return {"error": f"势力组织合成失败: {factions_result['error']}"}
            
            # 6. 合成物品和生物
            artifacts_creatures_result = self.synthesize_artifacts_creatures()
            if "error" in artifacts_creatures_result:
                return {"error": f"物品生物合成失败: {artifacts_creatures_result['error']}"}
            
            # 7. 合成语言术语
            language_result = self.synthesize_language_terms()
            if "error" in language_result:
                return {"error": f"语言术语合成失败: {language_result['error']}"}
            
            # 8. 合成视觉指南
            visual_result = self.synthesize_visual_guidelines()
            if "error" in visual_result:
                return {"error": f"视觉指南合成失败: {visual_result['error']}"}
            
            # 构建 WorldbuildingData
            worldbuilding = self._build_worldbuilding_data(
                era_result,
                geography_result,
                society_result,
                power_result,
                factions_result,
                artifacts_creatures_result,
                language_result,
                visual_result
            )
            
            self.state.worldbuilding_data = worldbuilding
            
            return {
                "success": True,
                "worldbuilding_data": worldbuilding.to_dict()
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def _build_worldbuilding_data(
        self,
        era_result: Dict,
        geography_result: Dict,
        society_result: Dict,
        power_result: Dict,
        factions_result: Dict,
        artifacts_creatures_result: Dict,
        language_result: Dict,
        visual_result: Dict
    ) -> WorldbuildingData:
        """构建 WorldbuildingData 对象"""
        
        # 构建元信息
        meta = WorldbuildingMeta(
            novel_type=self.state.detected_novel_type or "",
            world_type=WorldType.FICTIONAL,
            analysis_confidence=0.7,
            extraction_notes=[]
        )
        
        # 构建时代设定
        era = Era(
            period_type=PeriodType(era_result.get("period_type", "fantasy")),
            period_name=era_result.get("period_name", ""),
            time_description=era_result.get("time_description", ""),
            historical_events=[
                HistoricalEvent(**event) for event in era_result.get("historical_events", [])
            ]
        )
        
        # 构建地理设定
        main_regions = []
        for r in geography_result.get("main_regions", []):
            try:
                main_regions.append(Region(
                    name=r.get("name", ""),
                    region_type=RegionType(r.get("type", "realm")),
                    description=r.get("description", ""),
                    climate=r.get("climate", ""),
                    significance=r.get("significance", "")
                ))
            except (ValueError, KeyError):
                pass
        
        special_locations = []
        for l in geography_result.get("special_locations", []):
            try:
                special_locations.append(Location(
                    name=l.get("name", ""),
                    location_type=LocationType(l.get("type", "landmark")),
                    region=l.get("region", ""),
                    description=l.get("description", ""),
                    visual_description=l.get("visual_description", ""),
                    atmosphere=l.get("atmosphere", ""),
                    significance=l.get("significance", ""),
                    first_appearance=l.get("first_appearance")
                ))
            except (ValueError, KeyError):
                pass
        
        geography = Geography(
            world_scope=geography_result.get("world_scope", ""),
            main_regions=main_regions,
            special_locations=special_locations
        )
        
        # 构建社会体系
        social_classes = []
        for sc in society_result.get("social_classes", []):
            social_classes.append(SocialClass(
                name=sc.get("name", ""),
                characteristics=sc.get("characteristics", ""),
                population_ratio=sc.get("population_ratio", "")
            ))
        
        economy_data = society_result.get("economy", {})
        economy = EconomySystem(
            currency=economy_data.get("currency", ""),
            trade_goods=economy_data.get("trade_goods", []),
            occupations=economy_data.get("occupations", [])
        ) if economy_data else None
        
        cultural_practices = []
        for cp in society_result.get("cultural_practices", []):
            cultural_practices.append(CulturalPractice(
                name=cp.get("name", ""),
                practice_type=cp.get("type", "custom"),
                description=cp.get("description", "")
            ))
        
        society = Society(
            political_structure=society_result.get("political_structure", ""),
            social_classes=social_classes,
            economy=economy,
            cultural_practices=cultural_practices
        )
        
        # 构建力量体系
        levels = []
        for l in power_result.get("levels", []):
            levels.append(PowerLevel(
                level_number=l.get("level_number", 0),
                name=l.get("name", ""),
                description=l.get("description", ""),
                abilities=l.get("abilities", []),
                requirements=l.get("requirements", "")
            ))
        
        special_abilities = []
        for a in power_result.get("special_abilities", []):
            special_abilities.append(Ability(
                name=a.get("name", ""),
                ability_type=a.get("type", ""),
                effect=a.get("effect", ""),
                user=a.get("user", "")
            ))
        
        try:
            system_type = PowerSystemType(power_result.get("system_type", "none"))
        except ValueError:
            system_type = PowerSystemType.NONE
        
        power_system = PowerSystem(
            system_type=system_type,
            system_name=power_result.get("system_name", ""),
            power_source=power_result.get("power_source", ""),
            levels=levels,
            special_abilities=special_abilities,
            rules_and_limits=power_result.get("rules_and_limits", [])
        )
        
        # 构建势力组织
        factions = []
        for f in factions_result.get("factions", []):
            try:
                factions.append(Faction(
                    name=f.get("name", ""),
                    faction_type=FactionType(f.get("type", "organization")),
                    description=f.get("description", ""),
                    power_level=f.get("power_level", ""),
                    territory=f.get("territory", ""),
                    leader=f.get("leader", ""),
                    key_members=f.get("key_members", []),
                    allies=f.get("allies", []),
                    enemies=f.get("enemies", []),
                    signature_elements=f.get("signature_elements", [])
                ))
            except (ValueError, KeyError):
                pass
        
        # 构建物品
        artifacts = []
        for a in artifacts_creatures_result.get("artifacts", []):
            try:
                artifacts.append(Artifact(
                    name=a.get("name", ""),
                    artifact_type=ArtifactType(a.get("type", "treasure")),
                    rarity=a.get("rarity", ""),
                    description=a.get("description", ""),
                    visual_description=a.get("visual_description", ""),
                    abilities=a.get("abilities", []),
                    owner=a.get("owner", ""),
                    significance=a.get("significance", "")
                ))
            except (ValueError, KeyError):
                pass
        
        # 构建生物种族
        creatures = []
        for c in artifacts_creatures_result.get("creatures", []):
            try:
                creatures.append(Creature(
                    name=c.get("name", ""),
                    creature_type=CreatureType(c.get("type", "beast")),
                    description=c.get("description", ""),
                    visual_description=c.get("visual_description", ""),
                    abilities=c.get("abilities", []),
                    habitat=c.get("habitat", ""),
                    relation_to_humans=c.get("relation_to_humans", "")
                ))
            except (ValueError, KeyError):
                pass
        
        # 构建语言术语
        honorifics = []
        for h in language_result.get("honorifics", []):
            honorifics.append(Honorific(
                term=h.get("term", ""),
                usage=h.get("usage", ""),
                social_level=h.get("social_level", "")
            ))
        
        special_terms = []
        for t in language_result.get("special_terms", []):
            special_terms.append(Term(
                term=t.get("term", ""),
                meaning=t.get("meaning", "")
            ))
        
        language_and_terms = LanguageTerms(
            honorifics=honorifics,
            special_terms=special_terms,
            speech_style=language_result.get("speech_style", "")
        )
        
        # 构建视觉指南
        visual_guidelines = VisualGuidelines(
            overall_aesthetic=visual_result.get("overall_aesthetic", ""),
            architecture_style=visual_result.get("architecture_style", ""),
            clothing_style=visual_result.get("clothing_style", ""),
            weapon_style=visual_result.get("weapon_style", ""),
            color_palette=visual_result.get("color_palette", []),
            lighting_atmosphere=visual_result.get("lighting_atmosphere", ""),
            reference_inspirations=visual_result.get("reference_inspirations", []),
            aesthetic_keywords=visual_result.get("aesthetic_keywords", [])
        )
        
        # 构建最终对象
        return WorldbuildingData(
            meta=meta,
            era=era,
            geography=geography,
            society=society,
            power_system=power_system,
            factions=factions,
            locations=special_locations,
            artifacts=artifacts,
            creatures=creatures,
            language_and_terms=language_and_terms,
            visual_guidelines=visual_guidelines
        )
    
    # ========================================================================
    # 保存方法
    # ========================================================================
    
    def save_results(self) -> Dict[str, Any]:
        """保存分析结果"""
        if not self.output_manager:
            return {"error": "需要 output_manager"}
        
        # 构建结果数据
        result_data = {
            "chapter_count": self.state.chapter_count,
            "chapters_per_group": self.state.chapters_per_group,
            "num_groups": self.state.num_groups,
            "processed_chapters": self.state.processed_chapters,
            "processed_groups": self.state.processed_groups,
            "detected_novel_type": self.state.detected_novel_type,
            "chapter_clues": [c.to_dict() for c in self.state.chapter_clues],
            "group_data": [g.to_dict() for g in self.state.group_data],
            "worldbuilding_data": self.state.worldbuilding_data.to_dict() if self.state.worldbuilding_data else None
        }
        
        # 使用 OutputManager 统一保存
        artifact = self.output_manager.save_artifact(
            artifact_type=ArtifactType.WORLDBUILDING,
            data=result_data,
            agent_name="worldbuilding_agent",
            metadata={
                "chapter_count": self.state.chapter_count,
                "detected_novel_type": self.state.detected_novel_type,
                "has_worldbuilding_data": self.state.worldbuilding_data is not None
            }
        )
        
        output_file = self.output_manager.root_dir / artifact.filepath
        self.state.output_file = str(output_file)
        
        return {
            "output_file": str(output_file),
            "chapter_clues_count": len(self.state.chapter_clues),
            "group_data_count": len(self.state.group_data),
            "has_worldbuilding_data": self.state.worldbuilding_data is not None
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
            # 检测小说类型
            type_result = self.detect_novel_type()
            if "error" not in type_result:
                results["novel_type"] = self.state.detected_novel_type
            
            # 第一层：并发提取所有章节线索
            self.state.current_layer = 1
            chapters = self.get_chapter_list()
            
            def extract_clues(chapter_id):
                return self.extract_chapter_clues(chapter_id)
            
            with ThreadPoolExecutor(max_workers=30) as executor:
                futures = {executor.submit(extract_clues, ch["index"]): ch["index"] for ch in chapters}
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
            
            # 第二层：并发整合所有分组
            self.state.current_layer = 2
            num_groups = self.state.num_groups
            
            def consolidate(group_id):
                return self.consolidate_group(group_id)
            
            with ThreadPoolExecutor(max_workers=10) as executor:
                futures = {executor.submit(consolidate, gid): gid for gid in range(num_groups)}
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
            synth_result = self.synthesize_worldbuilding()
            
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
    
    # ========================================================================
    # 数据加载方法
    # ========================================================================
    
    def load_worldbuilding_from_file(self) -> Dict[str, Any]:
        """
        从文件加载已有的世界观数据到 state
        
        Returns:
            加载结果信息
        """
        if not self.output_manager:
            return {"success": False, "error": "需要 output_manager"}
        
        worldbuilding_file = self.output_manager.get_phase_dir(OutputPhase.ANALYSIS) / "worldbuilding.json"
        
        if not worldbuilding_file.exists():
            return {"success": False, "error": "世界观数据文件不存在"}
        
        try:
            with open(worldbuilding_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 重建 WorldbuildingData
            wb_data = data.get("worldbuilding_data")
            if wb_data:
                self.state.worldbuilding_data = self._rebuild_worldbuilding_from_dict(wb_data)
            
            # 加载其他状态
            self.state.detected_novel_type = data.get("detected_novel_type")
            self.state.chapter_count = data.get("chapter_count", 0)
            self.state.chapters_per_group = data.get("chapters_per_group", 10)
            self.state.num_groups = data.get("num_groups", 0)
            
            return {
                "success": True,
                "file": str(worldbuilding_file),
                "has_worldbuilding_data": self.state.worldbuilding_data is not None
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _rebuild_worldbuilding_from_dict(self, data: Dict) -> WorldbuildingData:
        """从字典重建 WorldbuildingData 对象"""
        # 重建 meta
        meta_data = data.get("meta", {})
        try:
            world_type = WorldType(meta_data.get("world_type", "fictional"))
        except ValueError:
            world_type = WorldType.FICTIONAL
        
        meta = WorldbuildingMeta(
            novel_type=meta_data.get("novel_type", ""),
            world_type=world_type,
            analysis_confidence=meta_data.get("analysis_confidence", 0.5),
            extraction_notes=meta_data.get("extraction_notes", [])
        )
        
        # 重建 era
        era_data = data.get("era", {})
        try:
            period_type = PeriodType(era_data.get("period_type", "fantasy"))
        except ValueError:
            period_type = PeriodType.FANTASY
        
        historical_events = []
        for e in era_data.get("historical_events", []):
            historical_events.append(HistoricalEvent(
                name=e.get("name", ""),
                time_description=e.get("time_description", ""),
                description=e.get("description", ""),
                significance=e.get("significance", ""),
                related_figures=e.get("related_figures", [])
            ))
        
        era = Era(
            period_type=period_type,
            period_name=era_data.get("period_name", ""),
            time_description=era_data.get("time_description", ""),
            historical_events=historical_events
        )
        
        # 重建 geography
        geo_data = data.get("geography", {})
        main_regions = []
        for r in geo_data.get("main_regions", []):
            try:
                region_type = RegionType(r.get("region_type", "realm"))
            except ValueError:
                region_type = RegionType.REALM
            main_regions.append(Region(
                name=r.get("name", ""),
                region_type=region_type,
                description=r.get("description", ""),
                climate=r.get("climate", ""),
                significance=r.get("significance", "")
            ))
        
        special_locations = []
        for l in geo_data.get("special_locations", []):
            try:
                loc_type = LocationType(l.get("location_type", "landmark"))
            except ValueError:
                loc_type = LocationType.LANDMARK
            special_locations.append(Location(
                name=l.get("name", ""),
                location_type=loc_type,
                region=l.get("region", ""),
                description=l.get("description", ""),
                visual_description=l.get("visual_description", ""),
                atmosphere=l.get("atmosphere", ""),
                significance=l.get("significance", ""),
                first_appearance=l.get("first_appearance")
            ))
        
        geography = Geography(
            world_scope=geo_data.get("world_scope", ""),
            main_regions=main_regions,
            special_locations=special_locations
        )
        
        # 重建 society
        soc_data = data.get("society", {})
        social_classes = []
        for sc in soc_data.get("social_classes", []):
            social_classes.append(SocialClass(
                name=sc.get("name", ""),
                characteristics=sc.get("characteristics", ""),
                population_ratio=sc.get("population_ratio", "")
            ))
        
        economy_data = soc_data.get("economy")
        economy = None
        if economy_data:
            economy = EconomySystem(
                currency=economy_data.get("currency", ""),
                trade_goods=economy_data.get("trade_goods", []),
                occupations=economy_data.get("occupations", [])
            )
        
        cultural_practices = []
        for cp in soc_data.get("cultural_practices", []):
            cultural_practices.append(CulturalPractice(
                name=cp.get("name", ""),
                practice_type=cp.get("practice_type", "custom"),
                description=cp.get("description", "")
            ))
        
        society = Society(
            political_structure=soc_data.get("political_structure", ""),
            social_classes=social_classes,
            economy=economy,
            cultural_practices=cultural_practices
        )
        
        # 重建 power_system
        power_data = data.get("power_system", {})
        try:
            system_type = PowerSystemType(power_data.get("system_type", "none"))
        except ValueError:
            system_type = PowerSystemType.NONE
        
        levels = []
        for l in power_data.get("levels", []):
            levels.append(PowerLevel(
                level_number=l.get("level_number", 0),
                name=l.get("name", ""),
                description=l.get("description", ""),
                abilities=l.get("abilities", []),
                requirements=l.get("requirements", "")
            ))
        
        special_abilities = []
        for a in power_data.get("special_abilities", []):
            special_abilities.append(Ability(
                name=a.get("name", ""),
                ability_type=a.get("ability_type", ""),
                effect=a.get("effect", ""),
                user=a.get("user", "")
            ))
        
        power_system = PowerSystem(
            system_type=system_type,
            system_name=power_data.get("system_name", ""),
            power_source=power_data.get("power_source", ""),
            levels=levels,
            special_abilities=special_abilities,
            rules_and_limits=power_data.get("rules_and_limits", [])
        )
        
        # 重建 factions
        factions = []
        for f in data.get("factions", []):
            try:
                faction_type = FactionType(f.get("faction_type", "organization"))
            except ValueError:
                faction_type = FactionType.ORGANIZATION
            factions.append(Faction(
                name=f.get("name", ""),
                faction_type=faction_type,
                description=f.get("description", ""),
                power_level=f.get("power_level", ""),
                territory=f.get("territory", ""),
                leader=f.get("leader", ""),
                key_members=f.get("key_members", []),
                allies=f.get("allies", []),
                enemies=f.get("enemies", []),
                signature_elements=f.get("signature_elements", [])
            ))
        
        # 重建 locations
        locations = []
        for l in data.get("locations", []):
            try:
                loc_type = LocationType(l.get("location_type", "landmark"))
            except ValueError:
                loc_type = LocationType.LANDMARK
            locations.append(Location(
                name=l.get("name", ""),
                location_type=loc_type,
                region=l.get("region", ""),
                description=l.get("description", ""),
                visual_description=l.get("visual_description", ""),
                atmosphere=l.get("atmosphere", ""),
                significance=l.get("significance", ""),
                first_appearance=l.get("first_appearance")
            ))
        
        # 重建 artifacts
        artifacts = []
        for a in data.get("artifacts", []):
            try:
                artifact_type = ArtifactType(a.get("artifact_type", "treasure"))
            except ValueError:
                artifact_type = ArtifactType.TREASURE
            artifacts.append(Artifact(
                name=a.get("name", ""),
                artifact_type=artifact_type,
                rarity=a.get("rarity", ""),
                description=a.get("description", ""),
                visual_description=a.get("visual_description", ""),
                abilities=a.get("abilities", []),
                owner=a.get("owner", ""),
                significance=a.get("significance", "")
            ))
        
        # 重建 creatures
        creatures = []
        for c in data.get("creatures", []):
            try:
                creature_type = CreatureType(c.get("creature_type", "beast"))
            except ValueError:
                creature_type = CreatureType.BEAST
            creatures.append(Creature(
                name=c.get("name", ""),
                creature_type=creature_type,
                description=c.get("description", ""),
                visual_description=c.get("visual_description", ""),
                abilities=c.get("abilities", []),
                habitat=c.get("habitat", ""),
                relation_to_humans=c.get("relation_to_humans", "")
            ))
        
        # 重建 language_and_terms
        lang_data = data.get("language_and_terms", {})
        honorifics = []
        for h in lang_data.get("honorifics", []):
            honorifics.append(Honorific(
                term=h.get("term", ""),
                usage=h.get("usage", ""),
                social_level=h.get("social_level", "")
            ))
        
        special_terms = []
        for t in lang_data.get("special_terms", []):
            special_terms.append(Term(
                term=t.get("term", ""),
                meaning=t.get("meaning", "")
            ))
        
        language_and_terms = LanguageTerms(
            honorifics=honorifics,
            special_terms=special_terms,
            speech_style=lang_data.get("speech_style", "")
        )
        
        # 重建 visual_guidelines
        visual_data = data.get("visual_guidelines", {})
        visual_guidelines = VisualGuidelines(
            overall_aesthetic=visual_data.get("overall_aesthetic", ""),
            architecture_style=visual_data.get("architecture_style", ""),
            clothing_style=visual_data.get("clothing_style", ""),
            weapon_style=visual_data.get("weapon_style", ""),
            color_palette=visual_data.get("color_palette", []),
            lighting_atmosphere=visual_data.get("lighting_atmosphere", ""),
            reference_inspirations=visual_data.get("reference_inspirations", []),
            aesthetic_keywords=visual_data.get("aesthetic_keywords", [])
        )
        
        return WorldbuildingData(
            meta=meta,
            era=era,
            geography=geography,
            society=society,
            power_system=power_system,
            factions=factions,
            locations=locations,
            artifacts=artifacts,
            creatures=creatures,
            language_and_terms=language_and_terms,
            visual_guidelines=visual_guidelines
        )
    
    # ========================================================================
    # CRUD 管理方法 - 势力
    # ========================================================================
    
    def list_factions(self) -> Dict[str, Any]:
        """
        列出所有势力
        
        Returns:
            势力列表
        """
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载", "factions": []}
        
        factions = [f.to_dict() for f in self.state.worldbuilding_data.factions]
        return {
            "success": True,
            "total": len(factions),
            "factions": factions
        }
    
    def get_faction(self, name: str) -> Dict[str, Any]:
        """
        获取指定势力详情
        
        Args:
            name: 势力名称
            
        Returns:
            势力详情
        """
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载"}
        
        for f in self.state.worldbuilding_data.factions:
            if f.name == name:
                return {"success": True, "faction": f.to_dict()}
        
        return {"success": False, "error": f"势力不存在: {name}"}
    
    def create_faction(
        self,
        name: str,
        faction_type: str = "organization",
        description: str = "",
        power_level: str = "",
        territory: str = "",
        leader: str = "",
        key_members: Optional[List[str]] = None,
        allies: Optional[List[str]] = None,
        enemies: Optional[List[str]] = None,
        signature_elements: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        创建新势力
        
        Args:
            name: 势力名称
            faction_type: 势力类型
            description: 描述
            power_level: 势力等级
            territory: 领地
            leader: 领导者
            key_members: 核心成员
            allies: 盟友
            enemies: 敌人
            signature_elements: 标志性元素
            
        Returns:
            创建结果
        """
        if not self.state.worldbuilding_data:
            # 初始化空的世界观数据
            self._init_empty_worldbuilding()
        
        # 检查重名
        for f in self.state.worldbuilding_data.factions:
            if f.name == name:
                return {"success": False, "error": f"势力已存在: {name}"}
        
        try:
            ft = FactionType(faction_type)
        except ValueError:
            ft = FactionType.ORGANIZATION
        
        new_faction = Faction(
            name=name,
            faction_type=ft,
            description=description,
            power_level=power_level,
            territory=territory,
            leader=leader,
            key_members=key_members or [],
            allies=allies or [],
            enemies=enemies or [],
            signature_elements=signature_elements or []
        )
        
        self.state.worldbuilding_data.factions.append(new_faction)
        
        return {
            "success": True,
            "message": f"成功创建势力 '{name}'",
            "faction": new_faction.to_dict()
        }
    
    def update_faction(self, name: str, **kwargs) -> Dict[str, Any]:
        """
        更新势力信息
        
        Args:
            name: 势力名称
            **kwargs: 要更新的字段
            
        Returns:
            更新结果
        """
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载"}
        
        for i, f in enumerate(self.state.worldbuilding_data.factions):
            if f.name == name:
                # 更新字段
                faction_dict = f.to_dict()
                for key, value in kwargs.items():
                    if value is not None and key in faction_dict:
                        if key == "faction_type":
                            try:
                                faction_dict[key] = FactionType(value).value
                            except ValueError:
                                continue
                        else:
                            faction_dict[key] = value
                
                # 重建势力对象
                try:
                    ft = FactionType(faction_dict.get("faction_type", "organization"))
                except ValueError:
                    ft = FactionType.ORGANIZATION
                
                updated_faction = Faction(
                    name=faction_dict.get("name", name),
                    faction_type=ft,
                    description=faction_dict.get("description", ""),
                    power_level=faction_dict.get("power_level", ""),
                    territory=faction_dict.get("territory", ""),
                    leader=faction_dict.get("leader", ""),
                    key_members=faction_dict.get("key_members", []),
                    allies=faction_dict.get("allies", []),
                    enemies=faction_dict.get("enemies", []),
                    signature_elements=faction_dict.get("signature_elements", [])
                )
                
                self.state.worldbuilding_data.factions[i] = updated_faction
                
                return {
                    "success": True,
                    "message": f"成功更新势力 '{name}'",
                    "faction": updated_faction.to_dict()
                }
        
        return {"success": False, "error": f"势力不存在: {name}"}
    
    def delete_faction(self, name: str) -> Dict[str, Any]:
        """
        删除势力
        
        Args:
            name: 势力名称
            
        Returns:
            删除结果
        """
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载"}
        
        for i, f in enumerate(self.state.worldbuilding_data.factions):
            if f.name == name:
                deleted = self.state.worldbuilding_data.factions.pop(i)
                return {
                    "success": True,
                    "message": f"成功删除势力 '{name}'",
                    "deleted_faction": deleted.to_dict()
                }
        
        return {"success": False, "error": f"势力不存在: {name}"}
    
    # ========================================================================
    # CRUD 管理方法 - 地点
    # ========================================================================
    
    def list_locations(self) -> Dict[str, Any]:
        """列出所有重要地点"""
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载", "locations": []}
        
        locations = [l.to_dict() for l in self.state.worldbuilding_data.locations]
        return {
            "success": True,
            "total": len(locations),
            "locations": locations
        }
    
    def get_location(self, name: str) -> Dict[str, Any]:
        """获取指定地点详情"""
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载"}
        
        for l in self.state.worldbuilding_data.locations:
            if l.name == name:
                return {"success": True, "location": l.to_dict()}
        
        return {"success": False, "error": f"地点不存在: {name}"}
    
    def create_location(
        self,
        name: str,
        location_type: str = "landmark",
        region: str = "",
        description: str = "",
        visual_description: str = "",
        atmosphere: str = "",
        significance: str = "",
        first_appearance: Optional[int] = None
    ) -> Dict[str, Any]:
        """创建新地点"""
        if not self.state.worldbuilding_data:
            self._init_empty_worldbuilding()
        
        # 检查重名
        for l in self.state.worldbuilding_data.locations:
            if l.name == name:
                return {"success": False, "error": f"地点已存在: {name}"}
        
        try:
            lt = LocationType(location_type)
        except ValueError:
            lt = LocationType.LANDMARK
        
        new_location = Location(
            name=name,
            location_type=lt,
            region=region,
            description=description,
            visual_description=visual_description,
            atmosphere=atmosphere,
            significance=significance,
            first_appearance=first_appearance
        )
        
        self.state.worldbuilding_data.locations.append(new_location)
        
        return {
            "success": True,
            "message": f"成功创建地点 '{name}'",
            "location": new_location.to_dict()
        }
    
    def update_location(self, name: str, **kwargs) -> Dict[str, Any]:
        """更新地点信息"""
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载"}
        
        for i, l in enumerate(self.state.worldbuilding_data.locations):
            if l.name == name:
                loc_dict = l.to_dict()
                for key, value in kwargs.items():
                    if value is not None and key in loc_dict:
                        if key == "location_type":
                            try:
                                loc_dict[key] = LocationType(value).value
                            except ValueError:
                                continue
                        else:
                            loc_dict[key] = value
                
                try:
                    lt = LocationType(loc_dict.get("location_type", "landmark"))
                except ValueError:
                    lt = LocationType.LANDMARK
                
                updated_location = Location(
                    name=loc_dict.get("name", name),
                    location_type=lt,
                    region=loc_dict.get("region", ""),
                    description=loc_dict.get("description", ""),
                    visual_description=loc_dict.get("visual_description", ""),
                    atmosphere=loc_dict.get("atmosphere", ""),
                    significance=loc_dict.get("significance", ""),
                    first_appearance=loc_dict.get("first_appearance")
                )
                
                self.state.worldbuilding_data.locations[i] = updated_location
                
                return {
                    "success": True,
                    "message": f"成功更新地点 '{name}'",
                    "location": updated_location.to_dict()
                }
        
        return {"success": False, "error": f"地点不存在: {name}"}
    
    def delete_location(self, name: str) -> Dict[str, Any]:
        """删除地点"""
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载"}
        
        for i, l in enumerate(self.state.worldbuilding_data.locations):
            if l.name == name:
                deleted = self.state.worldbuilding_data.locations.pop(i)
                return {
                    "success": True,
                    "message": f"成功删除地点 '{name}'",
                    "deleted_location": deleted.to_dict()
                }
        
        return {"success": False, "error": f"地点不存在: {name}"}
    
    # ========================================================================
    # CRUD 管理方法 - 物品
    # ========================================================================
    
    def list_artifacts(self) -> Dict[str, Any]:
        """列出所有重要物品"""
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载", "artifacts": []}
        
        artifacts = [a.to_dict() for a in self.state.worldbuilding_data.artifacts]
        return {
            "success": True,
            "total": len(artifacts),
            "artifacts": artifacts
        }
    
    def get_artifact(self, name: str) -> Dict[str, Any]:
        """获取指定物品详情"""
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载"}
        
        for a in self.state.worldbuilding_data.artifacts:
            if a.name == name:
                return {"success": True, "artifact": a.to_dict()}
        
        return {"success": False, "error": f"物品不存在: {name}"}
    
    def create_artifact(
        self,
        name: str,
        artifact_type: str = "treasure",
        rarity: str = "",
        description: str = "",
        visual_description: str = "",
        abilities: Optional[List[str]] = None,
        owner: str = "",
        significance: str = ""
    ) -> Dict[str, Any]:
        """创建新物品"""
        if not self.state.worldbuilding_data:
            self._init_empty_worldbuilding()
        
        # 检查重名
        for a in self.state.worldbuilding_data.artifacts:
            if a.name == name:
                return {"success": False, "error": f"物品已存在: {name}"}
        
        try:
            at = ArtifactType(artifact_type)
        except ValueError:
            at = ArtifactType.TREASURE
        
        new_artifact = Artifact(
            name=name,
            artifact_type=at,
            rarity=rarity,
            description=description,
            visual_description=visual_description,
            abilities=abilities or [],
            owner=owner,
            significance=significance
        )
        
        self.state.worldbuilding_data.artifacts.append(new_artifact)
        
        return {
            "success": True,
            "message": f"成功创建物品 '{name}'",
            "artifact": new_artifact.to_dict()
        }
    
    def update_artifact(self, name: str, **kwargs) -> Dict[str, Any]:
        """更新物品信息"""
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载"}
        
        for i, a in enumerate(self.state.worldbuilding_data.artifacts):
            if a.name == name:
                artifact_dict = a.to_dict()
                for key, value in kwargs.items():
                    if value is not None and key in artifact_dict:
                        if key == "artifact_type":
                            try:
                                artifact_dict[key] = ArtifactType(value).value
                            except ValueError:
                                continue
                        else:
                            artifact_dict[key] = value
                
                try:
                    at = ArtifactType(artifact_dict.get("artifact_type", "treasure"))
                except ValueError:
                    at = ArtifactType.TREASURE
                
                updated_artifact = Artifact(
                    name=artifact_dict.get("name", name),
                    artifact_type=at,
                    rarity=artifact_dict.get("rarity", ""),
                    description=artifact_dict.get("description", ""),
                    visual_description=artifact_dict.get("visual_description", ""),
                    abilities=artifact_dict.get("abilities", []),
                    owner=artifact_dict.get("owner", ""),
                    significance=artifact_dict.get("significance", "")
                )
                
                self.state.worldbuilding_data.artifacts[i] = updated_artifact
                
                return {
                    "success": True,
                    "message": f"成功更新物品 '{name}'",
                    "artifact": updated_artifact.to_dict()
                }
        
        return {"success": False, "error": f"物品不存在: {name}"}
    
    def delete_artifact(self, name: str) -> Dict[str, Any]:
        """删除物品"""
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载"}
        
        for i, a in enumerate(self.state.worldbuilding_data.artifacts):
            if a.name == name:
                deleted = self.state.worldbuilding_data.artifacts.pop(i)
                return {
                    "success": True,
                    "message": f"成功删除物品 '{name}'",
                    "deleted_artifact": deleted.to_dict()
                }
        
        return {"success": False, "error": f"物品不存在: {name}"}
    
    # ========================================================================
    # CRUD 管理方法 - 生物种族
    # ========================================================================
    
    def list_creatures(self) -> Dict[str, Any]:
        """列出所有生物种族"""
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载", "creatures": []}
        
        creatures = [c.to_dict() for c in self.state.worldbuilding_data.creatures]
        return {
            "success": True,
            "total": len(creatures),
            "creatures": creatures
        }
    
    def get_creature(self, name: str) -> Dict[str, Any]:
        """获取指定生物种族详情"""
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载"}
        
        for c in self.state.worldbuilding_data.creatures:
            if c.name == name:
                return {"success": True, "creature": c.to_dict()}
        
        return {"success": False, "error": f"生物不存在: {name}"}
    
    def create_creature(
        self,
        name: str,
        creature_type: str = "beast",
        description: str = "",
        visual_description: str = "",
        abilities: Optional[List[str]] = None,
        habitat: str = "",
        relation_to_humans: str = ""
    ) -> Dict[str, Any]:
        """创建新生物种族"""
        if not self.state.worldbuilding_data:
            self._init_empty_worldbuilding()
        
        # 检查重名
        for c in self.state.worldbuilding_data.creatures:
            if c.name == name:
                return {"success": False, "error": f"生物已存在: {name}"}
        
        try:
            ct = CreatureType(creature_type)
        except ValueError:
            ct = CreatureType.BEAST
        
        new_creature = Creature(
            name=name,
            creature_type=ct,
            description=description,
            visual_description=visual_description,
            abilities=abilities or [],
            habitat=habitat,
            relation_to_humans=relation_to_humans
        )
        
        self.state.worldbuilding_data.creatures.append(new_creature)
        
        return {
            "success": True,
            "message": f"成功创建生物 '{name}'",
            "creature": new_creature.to_dict()
        }
    
    def update_creature(self, name: str, **kwargs) -> Dict[str, Any]:
        """更新生物信息"""
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载"}
        
        for i, c in enumerate(self.state.worldbuilding_data.creatures):
            if c.name == name:
                creature_dict = c.to_dict()
                for key, value in kwargs.items():
                    if value is not None and key in creature_dict:
                        if key == "creature_type":
                            try:
                                creature_dict[key] = CreatureType(value).value
                            except ValueError:
                                continue
                        else:
                            creature_dict[key] = value
                
                try:
                    ct = CreatureType(creature_dict.get("creature_type", "beast"))
                except ValueError:
                    ct = CreatureType.BEAST
                
                updated_creature = Creature(
                    name=creature_dict.get("name", name),
                    creature_type=ct,
                    description=creature_dict.get("description", ""),
                    visual_description=creature_dict.get("visual_description", ""),
                    abilities=creature_dict.get("abilities", []),
                    habitat=creature_dict.get("habitat", ""),
                    relation_to_humans=creature_dict.get("relation_to_humans", "")
                )
                
                self.state.worldbuilding_data.creatures[i] = updated_creature
                
                return {
                    "success": True,
                    "message": f"成功更新生物 '{name}'",
                    "creature": updated_creature.to_dict()
                }
        
        return {"success": False, "error": f"生物不存在: {name}"}
    
    def delete_creature(self, name: str) -> Dict[str, Any]:
        """删除生物"""
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载"}
        
        for i, c in enumerate(self.state.worldbuilding_data.creatures):
            if c.name == name:
                deleted = self.state.worldbuilding_data.creatures.pop(i)
                return {
                    "success": True,
                    "message": f"成功删除生物 '{name}'",
                    "deleted_creature": deleted.to_dict()
                }
        
        return {"success": False, "error": f"生物不存在: {name}"}
    
    # ========================================================================
    # 辅助方法
    # ========================================================================
    
    def _init_empty_worldbuilding(self):
        """初始化空的世界观数据"""
        self.state.worldbuilding_data = WorldbuildingData(
            meta=WorldbuildingMeta(
                novel_type="",
                world_type=WorldType.FICTIONAL,
                analysis_confidence=0.0,
                extraction_notes=[]
            ),
            era=Era(
                period_type=PeriodType.FANTASY,
                period_name="",
                time_description="",
                historical_events=[]
            ),
            geography=Geography(
                world_scope="",
                main_regions=[],
                special_locations=[]
            ),
            society=Society(
                political_structure="",
                social_classes=[],
                economy=None,
                cultural_practices=[]
            ),
            power_system=PowerSystem(
                system_type=PowerSystemType.NONE,
                system_name="",
                power_source="",
                levels=[],
                special_abilities=[],
                rules_and_limits=[]
            ),
            factions=[],
            locations=[],
            artifacts=[],
            creatures=[],
            language_and_terms=LanguageTerms(
                honorifics=[],
                special_terms=[],
                speech_style=""
            ),
            visual_guidelines=VisualGuidelines(
                overall_aesthetic="",
                architecture_style="",
                clothing_style="",
                weapon_style="",
                color_palette=[],
                lighting_atmosphere="",
                reference_inspirations=[],
                aesthetic_keywords=[]
            )
        )
    
    def get_worldbuilding_summary(self) -> Dict[str, Any]:
        """获取世界观摘要"""
        if not self.state.worldbuilding_data:
            return {"success": False, "error": "世界观数据未加载"}
        
        wb = self.state.worldbuilding_data
        return {
            "success": True,
            "summary": {
                "novel_type": wb.meta.novel_type,
                "world_type": wb.meta.world_type.value if wb.meta.world_type else "",
                "analysis_confidence": wb.meta.analysis_confidence,
                "factions_count": len(wb.factions),
                "locations_count": len(wb.locations),
                "artifacts_count": len(wb.artifacts),
                "creatures_count": len(wb.creatures),
                "power_levels_count": len(wb.power_system.levels) if wb.power_system else 0,
                "historical_events_count": len(wb.era.historical_events) if wb.era else 0,
                "visual_keywords": wb.visual_guidelines.aesthetic_keywords if wb.visual_guidelines else [],
                "overall_aesthetic": wb.visual_guidelines.overall_aesthetic if wb.visual_guidelines else ""
            }
        }

