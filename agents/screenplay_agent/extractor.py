"""
🎬 剧本场景提取器

核心提取逻辑：
- 策略选择 (COMPRESSED/STANDARD/EXPANDED)
- 上下文管理与分批处理
- 章节到场景的转换
- 全局场景优化
- 集数划分
"""

import re
import json
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Callable
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from langsmith import traceable
from langchain_core.messages import HumanMessage, SystemMessage

from core.state import OutputManager, ArtifactType
from core.domain import (
    ScreenplayConfig,
    ScreenplayState,
    ProcessingStrategy,
    BatchMode,
    Scene,
    SceneHeading,
    Dialogue,
    TechnicalNotes,
    SourceReference,
    Episode,
    EpisodeStructure,
    EpisodeStats,
    EndHook,
    Transition,
    ChapterSceneData,
    ProcessingBatch,
    ScreenplayData,
    ScreenplayMeta,
    AdaptationNote,
    CharacterInScreenplay,
    LocationInfo,
    ContextManagementConfig,
)
from .prompts import (
    STRATEGY_SELECTION_PROMPT,
    CHAPTER_TO_SCENES_PROMPT_STANDARD,
    CHAPTER_TO_SCENES_PROMPT_COMPRESSED,
    CHAPTER_TO_SCENES_PROMPT_EXPANDED,
    SCENE_OPTIMIZATION_PROMPT,
    EPISODE_DIVISION_PROMPT,  # LLM 智能集数划分
    CHAPTER_SUMMARY_PROMPT,
)


class ScreenplayExtractor:
    """剧本场景提取器"""
    
    def __init__(
        self, 
        output_manager: OutputManager, 
        llm: Any = None,
        progress_callback: Optional[Callable[[Dict], None]] = None
    ):
        """
        初始化提取器
        
        Args:
            output_manager: 统一输出管理器
            llm: LLM 实例
            progress_callback: 进度回调函数，接收 Dict 参数 {"progress": int, "message": str}
        """
        self.output_manager = output_manager
        self.llm = llm
        self.state = ScreenplayState()
        self.context_config = ContextManagementConfig()
        self.progress_callback = progress_callback
        
        # 缓存的输入数据
        self._characters_data: Optional[Dict] = None
        self._narrative_data: Optional[Dict] = None
        self._worldbuilding_data: Optional[Dict] = None
        self._chapters_metadata: Optional[Dict] = None
    
    def set_llm(self, llm: Any):
        """设置 LLM 实例"""
        self.llm = llm
    
    def set_progress_callback(self, callback: Callable[[Dict], None]):
        """设置进度回调函数"""
        self.progress_callback = callback
    
    def _report_progress(self, progress: int, message: str):
        """报告进度"""
        if self.progress_callback:
            self.progress_callback({"progress": progress, "message": message})
    
    def _ensure_llm(self):
        """确保 LLM 已设置"""
        if self.llm is None:
            raise ValueError("LLM 未设置，请先调用 set_llm() 或在初始化时传入")
    
    # ========================================================================
    # 数据加载
    # ========================================================================
    
    def load_input_data(self) -> Dict[str, Any]:
        """
        加载 Phase 1 的分析数据
        
        Returns:
            加载结果信息
        """
        results = {
            "chapters": False,
            "characters": False,
            "narrative": False,
            "worldbuilding": False,
            "chapter_count": 0,
            "total_chars": 0,
        }
        
        # 加载章节 - 支持 .txt 和 .md 两种格式
        chapters_dir = self.output_manager.root_dir / "phase1_analysis" / "chapters"
        if chapters_dir.exists():
            chapter_files = list(chapters_dir.glob("chapter_*.txt"))
            if not chapter_files:
                chapter_files = list(chapters_dir.glob("chapter_*.md"))
            results["chapters"] = True
            results["chapter_count"] = len(chapter_files)
            self.state.chapters_dir = str(chapters_dir)
            self.state.chapter_count = len(chapter_files)
            
            # 计算总字数
            total_chars = 0
            for cf in chapter_files:
                total_chars += cf.stat().st_size
            results["total_chars"] = total_chars
            self.state.total_chars = total_chars
            
            # 加载章节元数据
            index_file = chapters_dir / "index.json"
            if index_file.exists():
                with open(index_file, 'r', encoding='utf-8') as f:
                    self._chapters_metadata = json.load(f)
        
        # 加载人物数据
        characters_result = self.output_manager.load_artifact(ArtifactType.CHARACTERS)
        if characters_result:
            self._characters_data = characters_result["data"]
            results["characters"] = True
        
        # 加载叙事结构
        narrative_result = self.output_manager.load_artifact(ArtifactType.PLOT_STRUCTURE)
        if narrative_result:
            self._narrative_data = narrative_result["data"]
            results["narrative"] = True
        
        # 加载世界观数据
        worldbuilding_result = self.output_manager.load_artifact(ArtifactType.WORLDBUILDING)
        if worldbuilding_result:
            self._worldbuilding_data = worldbuilding_result["data"]
            results["worldbuilding"] = True
        
        return results
    
    def read_chapter(self, chapter_index: int) -> Optional[str]:
        """读取单个章节内容"""
        if not self.state.chapters_dir:
            return None
        
        # 支持 .txt 和 .md 两种格式
        chapter_file = Path(self.state.chapters_dir) / f"chapter_{chapter_index:03d}.txt"
        if not chapter_file.exists():
            chapter_file = Path(self.state.chapters_dir) / f"chapter_{chapter_index:03d}.md"
        if not chapter_file.exists():
            return None
        
        with open(chapter_file, 'r', encoding='utf-8') as f:
            return f.read()
    
    def read_all_chapters(self) -> List[Tuple[int, str]]:
        """读取所有章节"""
        if not self.state.chapters_dir:
            return []
        
        chapters = []
        path = Path(self.state.chapters_dir)
        
        # 支持 .txt 和 .md 两种格式
        chapter_files = sorted(path.glob("chapter_*.txt"))
        if not chapter_files:
            chapter_files = sorted(path.glob("chapter_*.md"))
        for chapter_file in chapter_files:
            match = re.search(r'chapter_(\d+)\.(txt|md)', chapter_file.name)
            if match:
                index = int(match.group(1))
                with open(chapter_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                chapters.append((index, content))
        
        return chapters
    
    def get_chapter_title(self, chapter_index: int) -> str:
        """获取章节标题"""
        if self._chapters_metadata and "chapters" in self._chapters_metadata:
            chapters = self._chapters_metadata["chapters"]
            for ch in chapters:
                # 支持字典格式（包含 index 和 title）
                if isinstance(ch, dict):
                    if ch.get("index") == chapter_index:
                        return ch.get("title", f"第{chapter_index}章")
                # 支持字符串格式（文件名列表）
                elif isinstance(ch, str):
                    # 尝试从文件名提取章节号
                    import re
                    match = re.search(r'chapter_(\d+)', ch)
                    if match and int(match.group(1)) == chapter_index:
                        return f"第{chapter_index}章"
        return f"第{chapter_index}章"
    
    # ========================================================================
    # LLM 调用辅助
    # ========================================================================
    
    @traceable(name="ScreenplayExtractor._call_llm", run_type="llm")
    def _call_llm(self, prompt: str, system_prompt: str = None) -> str:
        """调用 LLM 并返回响应文本"""
        self._ensure_llm()
        
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        
        response = self.llm.invoke(messages)
        return response.content
    
    def _parse_json_response(self, response: Any) -> Any:
        """解析 LLM 返回的 JSON"""
        if response is None:
            return {}
        
        if isinstance(response, (list, dict)):
            return response
        
        if not isinstance(response, str):
            try:
                response = str(response)
            except Exception:
                return {}
        
        content = response.strip()
        if not content:
            return {}
        
        try:
            # 提取 JSON 块
            if "```json" in content:
                parts = content.split("```json")
                if len(parts) > 1:
                    content = parts[1].split("```")[0].strip()
            elif "```" in content:
                parts = content.split("```")
                if len(parts) > 1:
                    content = parts[1].split("```")[0].strip()
            
            # 找到 JSON 开始位置
            start_bracket = content.find('[')
            start_brace = content.find('{')
            
            if start_bracket >= 0 and (start_brace < 0 or start_bracket < start_brace):
                end = content.rfind(']') + 1
                if end > start_bracket:
                    content = content[start_bracket:end]
            elif start_brace >= 0:
                end = content.rfind('}') + 1
                if end > start_brace:
                    content = content[start_brace:end]
            
            return json.loads(content)
            
        except (json.JSONDecodeError, ValueError) as e:
            # 尝试修复常见错误
            try:
                fixed = re.sub(r',(\s*[}\]])', r'\1', content)
                return json.loads(fixed)
            except Exception:
                self.state.errors.append(f"JSON 解析失败: {str(e)}")
                return {}
    
    def _truncate_content(self, content: str, max_chars: int = 8000) -> str:
        """截断内容到指定长度"""
        if len(content) <= max_chars:
            return content
        
        half = max_chars // 2
        return content[:half] + "\n\n... [内容过长已截断] ...\n\n" + content[-half:]
    
    # ========================================================================
    # Layer 0: 策略选择
    # ========================================================================
    
    def set_config(self, config: ScreenplayConfig):
        """设置用户配置"""
        self.state.config = config
    
    @traceable(name="select_strategy", run_type="chain")
    def select_strategy(self) -> Dict[str, Any]:
        """
        使用 LLM 智能选择处理策略
        
        LLM 会综合考虑：
        1. 用户指定的改编风格
        2. 章节数与目标集数的比例
        3. 每集时长和总时长
        4. 内容量与时间的匹配度
        
        Returns:
            策略选择结果
        """
        if not self.state.config:
            self.state.config = ScreenplayConfig()
        
        config = self.state.config
        compression_ratio = self.state.get_compression_ratio()
        minutes_per_chapter = self.state.get_minutes_per_chapter()
        total_minutes = config.target_episodes * config.episode_duration
        
        # 准备提示词参数
        prompt = STRATEGY_SELECTION_PROMPT.format(
            chapter_count=self.state.chapter_count,
            target_episodes=config.target_episodes,
            episode_duration=config.episode_duration,
            total_chars=self.state.total_chars,
            adaptation_style=config.adaptation_style,
            compression_ratio=compression_ratio,
            minutes_per_chapter=minutes_per_chapter,
            total_minutes=total_minutes,
        )
        
        # ========================================================================
        # 使用 LLM 进行策略决策
        # ========================================================================
        
        try:
            self._ensure_llm()
            response = self._call_llm(prompt)
            llm_result = self._parse_json_response(response)
            
            # 解析 LLM 返回的策略
            strategy_str = llm_result.get("strategy", "STANDARD").upper()
            
            if strategy_str == "EXPANDED":
                strategy = ProcessingStrategy.EXPANDED
            elif strategy_str == "COMPRESSED":
                strategy = ProcessingStrategy.COMPRESSED
            else:
                strategy = ProcessingStrategy.STANDARD
            
            reason = llm_result.get("reason", "LLM 决策")
            params = llm_result.get("parameters", {})
            analysis = llm_result.get("analysis", {})
            adaptation_notes = llm_result.get("adaptation_notes", "")
            
            self.state.messages.append(f"🤖 LLM 策略决策: {strategy.value}")
            self.state.messages.append(f"   理由: {reason}")
            
            if analysis:
                self.state.messages.append(f"   用户意图: {analysis.get('user_intent', 'N/A')}")
                self.state.messages.append(f"   关键洞察: {analysis.get('key_insight', 'N/A')}")
            
        except Exception as e:
            # LLM 调用失败时的回退逻辑
            self.state.errors.append(f"LLM 策略决策失败: {str(e)}，使用回退规则")
            
            # 简单的回退规则
            if compression_ratio < 0.8:
                strategy = ProcessingStrategy.EXPANDED
                reason = f"回退规则: 章集比 {compression_ratio:.2f} < 0.8，需要扩展"
            elif compression_ratio > 2.0:
                strategy = ProcessingStrategy.COMPRESSED
                reason = f"回退规则: 章集比 {compression_ratio:.2f} > 2.0，需要压缩"
            else:
                strategy = ProcessingStrategy.STANDARD
                reason = f"回退规则: 章集比 {compression_ratio:.2f} 在正常范围"
            
            params = {}
            analysis = {}
            adaptation_notes = ""
        
        self.state.strategy = strategy
        
        # 如果 LLM 没有提供参数，使用默认推荐参数
        if not params:
            if strategy == ProcessingStrategy.COMPRESSED:
                params = {
                    "scenes_per_chapter": "1-2",
                    "dialogue_per_episode": "200-500字",
                    "chapters_per_episode": f"{max(1, int(compression_ratio))}"
                }
            elif strategy == ProcessingStrategy.EXPANDED:
                params = {
                    "scenes_per_chapter": "5-10",
                    "dialogue_per_episode": "3500-5000字",
                    "chapters_per_episode": f"{max(0.3, round(1/max(compression_ratio, 0.1), 1))}"
                }
            else:
                params = {
                    "scenes_per_chapter": "2-5",
                    "dialogue_per_episode": "2500-3500字",
                    "chapters_per_episode": f"{max(1, round(compression_ratio))}"
                }
        
        result = {
            "strategy": strategy.value,
            "reason": reason,
            "parameters": params,
            "compression_ratio": compression_ratio,
            "minutes_per_chapter": minutes_per_chapter,
            "analysis": analysis,
            "adaptation_notes": adaptation_notes,
        }
        
        self.state.messages.append(f"📊 策略选择: {strategy.value}")
        self.state.messages.append(f"   原因: {reason}")
        
        return result
    
    # ========================================================================
    # Layer 0.5: 上下文管理与分批规划
    # ========================================================================
    
    def evaluate_context_size(self) -> Dict[str, Any]:
        """
        评估输入内容的规模，判断是否需要分批处理
        
        Returns:
            评估结果
        """
        chapter_count = self.state.chapter_count
        total_chars = self.state.total_chars
        
        # 估算 token 数（中文约 1.5 字符/token）
        estimated_tokens = int(total_chars / 1.5)
        
        # 判断风险等级和处理模式
        if chapter_count <= 20 and total_chars <= 300000:
            risk_level = "low"
            batch_mode = BatchMode.SINGLE_PASS
        elif chapter_count <= 50:
            risk_level = "medium"
            batch_mode = BatchMode.SIMPLE_BATCH
        else:
            risk_level = "high"
            batch_mode = BatchMode.HIERARCHICAL
        
        self.state.batch_mode = batch_mode
        
        return {
            "chapter_count": chapter_count,
            "total_chars": total_chars,
            "estimated_tokens": estimated_tokens,
            "risk_level": risk_level,
            "batch_mode": batch_mode.value,
            "context_limit": self.context_config.context_limit,
            "effective_limit": self.context_config.effective_limit,
        }
    
    def plan_processing_batches(self) -> List[ProcessingBatch]:
        """
        规划分批处理策略
        
        Returns:
            批次列表
        """
        if self.state.batch_mode == BatchMode.SINGLE_PASS:
            # 单次处理所有章节
            batch = ProcessingBatch(
                batch_index=0,
                chapter_range=[0, self.state.chapter_count - 1],
                chapter_indices=list(range(self.state.chapter_count)),
            )
            self.state.processing_batches = [batch]
            return [batch]
        
        # 计算每批次章节数
        batch_size = self.context_config.max_batch_size
        if self.state.batch_mode == BatchMode.HIERARCHICAL:
            batch_size = min(batch_size, 12)  # 层级模式用较小批次
        
        batches = []
        overlap = self.context_config.overlap_chapters
        
        start = 0
        batch_index = 0
        
        while start < self.state.chapter_count:
            end = min(start + batch_size, self.state.chapter_count)
            
            batch = ProcessingBatch(
                batch_index=batch_index,
                chapter_range=[start, end - 1],
                chapter_indices=list(range(start, end)),
            )
            batches.append(batch)
            
            # 下一批次起点（考虑重叠）
            start = end - overlap if end < self.state.chapter_count else end
            batch_index += 1
        
        self.state.processing_batches = batches
        
        return batches
    
    def load_worldbuilding_summaries(self) -> Dict[str, Any]:
        """
        从世界观数据加载摘要信息（复用已有分析）
        
        Returns:
            摘要数据
        """
        result = {
            "chapter_summaries": {},
            "arc_summaries": [],
            "global_summary": "",
        }
        
        if not self._worldbuilding_data:
            return result
        
        # 复用 chapter_clues 作为章节摘要
        chapter_clues = self._worldbuilding_data.get("chapter_clues", [])
        for clue in chapter_clues:
            chapter_idx = clue.get("chapter_index", 0)
            summary_parts = []
            if clue.get("locations"):
                summary_parts.append(f"地点: {', '.join(clue['locations'][:3])}")
            if clue.get("characters"):
                summary_parts.append(f"人物: {', '.join(clue['characters'][:5])}")
            if clue.get("events"):
                summary_parts.append(f"事件: {', '.join(clue['events'][:3])}")
            
            result["chapter_summaries"][chapter_idx] = "; ".join(summary_parts)
        
        # 复用 group_data 作为故事弧摘要
        group_data = self._worldbuilding_data.get("group_data", [])
        for group in group_data:
            arc_summary = {
                "chapter_range": group.get("chapter_range", []),
                "summary": group.get("summary", ""),
                "locations": group.get("locations", []),
                "factions": group.get("factions", []),
            }
            result["arc_summaries"].append(arc_summary)
        
        # 复用 worldbuilding_data 作为全局摘要
        wb_data = self._worldbuilding_data.get("worldbuilding_data", {})
        if wb_data:
            global_parts = []
            if wb_data.get("era"):
                era = wb_data['era']
                if isinstance(era, str):
                    global_parts.append(f"时代: {era}")
                elif isinstance(era, dict):
                    era_str = era.get("name", "") or era.get("description", "") or str(era)
                    global_parts.append(f"时代: {era_str[:100]}")
            if wb_data.get("geography"):
                geo = wb_data['geography']
                if isinstance(geo, str):
                    global_parts.append(f"地理: {geo[:200]}..." if len(geo) > 200 else f"地理: {geo}")
                elif isinstance(geo, dict):
                    # geography 是字典时，提取关键信息
                    geo_str = geo.get("world_scope", "") or geo.get("description", "") or str(geo)
                    if isinstance(geo_str, str):
                        global_parts.append(f"地理: {geo_str[:200]}..." if len(geo_str) > 200 else f"地理: {geo_str}")
            result["global_summary"] = "; ".join(global_parts)
        
        # 保存到状态
        self.state.chapter_summaries = result["chapter_summaries"]
        self.state.arc_summaries = result["arc_summaries"]
        self.state.global_summary = result["global_summary"]
        
        return result
    
    # ========================================================================
    # Layer 1: 章节级场景提取
    # ========================================================================
    
    def _get_characters_info(self, max_chars: int = 3000) -> str:
        """获取人物信息摘要，包含角色名称规范化说明"""
        if not self._characters_data:
            return "无人物数据"
        
        chars_info = []
        
        # 添加角色名称规范化说明
        chars_info.append("【重要】以下是角色的正式名称和别名对照表。")
        chars_info.append("在 characters_present 中必须使用「正式名称」，不要使用别名！")
        chars_info.append("")
        
        # 遍历所有角色类型
        for char_type in ["main_characters", "supporting_characters", "minor_characters"]:
            for char in self._characters_data.get(char_type, [])[:20]:
                name = char.get('name', '未知')
                aliases = char.get("aliases", [])
                
                # 格式：正式名称: XXX | 别名: A, B, C
                if aliases:
                    info = f"- 正式名称: {name} | 别名: {', '.join(aliases[:5])}"
                else:
                    info = f"- 正式名称: {name}"
                
                # 添加性格特征（如有）
                if char.get("personality"):
                    traits = char['personality'][:2] if isinstance(char['personality'], list) else [char['personality']]
                    info += f" | 特征: {', '.join(traits)}"
                
                chars_info.append(info)
        
        result = "\n".join(chars_info)
        return result[:max_chars] if len(result) > max_chars else result
    
    def _get_worldbuilding_info(self, max_chars: int = 1500) -> str:
        """获取世界观信息摘要"""
        if not self._worldbuilding_data:
            return "无世界观数据"
        
        wb_data = self._worldbuilding_data.get("worldbuilding_data", {})
        if not wb_data:
            return "无世界观数据"
        
        info_parts = []
        
        if wb_data.get("era"):
            info_parts.append(f"时代背景: {wb_data['era']}")
        
        if wb_data.get("geography"):
            geo = wb_data['geography']
            info_parts.append(f"地理: {geo[:200]}..." if len(geo) > 200 else f"地理: {geo}")
        
        if wb_data.get("power_system"):
            power = wb_data['power_system']
            if isinstance(power, dict):
                info_parts.append(f"力量体系: {power.get('name', '')} - {power.get('description', '')[:100]}")
            else:
                info_parts.append(f"力量体系: {str(power)[:150]}")
        
        result = "\n".join(info_parts)
        return result[:max_chars] if len(result) > max_chars else result
    
    def _get_prompt_template(self) -> str:
        """根据策略获取对应的提示词模板"""
        if self.state.strategy == ProcessingStrategy.COMPRESSED:
            return CHAPTER_TO_SCENES_PROMPT_COMPRESSED
        elif self.state.strategy == ProcessingStrategy.EXPANDED:
            return CHAPTER_TO_SCENES_PROMPT_EXPANDED
        else:
            return CHAPTER_TO_SCENES_PROMPT_STANDARD
    
    @traceable(name="extract_chapter_scenes", run_type="chain")
    def extract_chapter_scenes(
        self, 
        chapter_index: int, 
        content: str = None
    ) -> Dict[str, Any]:
        """
        从单个章节提取场景
        
        Args:
            chapter_index: 章节索引
            content: 章节内容（可选）
            
        Returns:
            提取结果
        """
        if content is None:
            content = self.read_chapter(chapter_index)
            if not content:
                return {"error": f"无法读取章节 {chapter_index}"}
        
        # 截断过长内容
        truncated_content = self._truncate_content(content, 10000)
        
        # 获取章节标题
        chapter_title = self.get_chapter_title(chapter_index)
        
        # 构建提示词
        prompt_template = self._get_prompt_template()
        prompt = prompt_template.format(
            chapter_index=chapter_index,
            chapter_title=chapter_title,
            chapter_content=truncated_content,
            characters_info=self._get_characters_info(),
            worldbuilding_info=self._get_worldbuilding_info(),
        )
        
        try:
            response = self._call_llm(prompt)
            result = self._parse_json_response(response)
            
            # 解析场景数据
            scenes = []
            for scene_data in result.get("scenes", []):
                scene = self._parse_scene_data(scene_data, chapter_index)
                if scene:
                    scenes.append(scene)
            
            # 保存到状态
            chapter_scene_data = ChapterSceneData(
                chapter_index=chapter_index,
                scenes=scenes,
                summary=result.get("chapter_summary", ""),
                key_events=result.get("key_events", []),
            )
            self.state.chapter_scenes[chapter_index] = chapter_scene_data
            
            if chapter_index not in self.state.processed_chapters:
                self.state.processed_chapters.append(chapter_index)
            
            return {
                "chapter_index": chapter_index,
                "scenes_count": len(scenes),
                "summary": result.get("chapter_summary", ""),
                "key_events": result.get("key_events", []),
            }
            
        except Exception as e:
            self.state.errors.append(f"章节 {chapter_index} 提取失败: {str(e)}")
            return {"error": str(e), "chapter_index": chapter_index}
    
    def _parse_scene_data(self, data: Dict, chapter_index: int) -> Optional[Scene]:
        """解析场景数据"""
        try:
            heading_data = data.get("heading", {})
            heading = SceneHeading(
                int_ext=heading_data.get("int_ext", "INT"),
                location=heading_data.get("location", "未知地点"),
                sub_location=heading_data.get("sub_location", ""),
                time=heading_data.get("time", "日"),
            )
            
            dialogues = []
            for dlg_data in data.get("dialogues", []):
                dialogues.append(Dialogue(
                    character=dlg_data.get("character", ""),
                    line=dlg_data.get("line", ""),
                    parenthetical=dlg_data.get("parenthetical", ""),
                    extension=dlg_data.get("extension", ""),
                    emotion_tag=dlg_data.get("emotion_tag", ""),
                ))
            
            tech_data = data.get("technical_notes", {})
            technical_notes = None
            if tech_data:
                technical_notes = TechnicalNotes(
                    camera_suggestions=tech_data.get("camera_suggestions", []),
                    sound_notes=tech_data.get("sound_notes", ""),
                    music_notes=tech_data.get("music_notes", ""),
                    vfx_notes=tech_data.get("vfx_notes", ""),
                )
            
            src_data = data.get("source_reference", {})
            source_reference = SourceReference(
                chapter_id=src_data.get("chapter_id", chapter_index),
                position_in_chapter=src_data.get("position_in_chapter", "middle"),
                adaptation_type=src_data.get("adaptation_type", "direct"),
            )
            
            scene = Scene(
                scene_number=data.get("scene_number", 0),
                global_scene_number=0,  # 后续全局编号
                heading=heading,
                description=data.get("description", ""),
                characters_present=data.get("characters_present", []),
                action_lines=data.get("action_lines", []),
                dialogues=dialogues,
                technical_notes=technical_notes,
                source_reference=source_reference,
                estimated_duration=data.get("estimated_duration", 1.0),
                pacing=data.get("pacing", "medium"),
                importance=data.get("importance", "supporting"),
            )
            
            return scene
            
        except Exception as e:
            self.state.errors.append(f"解析场景数据失败: {str(e)}")
            return None
    
    @traceable(name="extract_all_chapters", run_type="chain")
    def extract_all_chapters(
        self, 
        max_concurrency: int = 20,
        max_retries: int = 2
    ) -> Dict[str, Any]:
        """
        从所有章节提取场景（支持并发）
        
        Args:
            max_concurrency: 最大并发数
            max_retries: 失败重试次数
            
        Returns:
            提取结果摘要
        """
        chapters = self.read_all_chapters()
        if not chapters:
            return {"error": "没有章节可处理"}
        
        self.state.current_layer = 1
        
        results = {
            "total_chapters": len(chapters),
            "processed": 0,
            "failed": 0,
            "total_scenes": 0,
            "failed_chapters": [],
        }
        
        def extract_with_retry(chapter_data):
            index, content = chapter_data
            last_error = None
            
            for attempt in range(max_retries + 1):
                try:
                    result = self.extract_chapter_scenes(index, content)
                    if "error" not in result:
                        return index, result, True
                    last_error = result.get("error")
                except Exception as e:
                    last_error = str(e)
            
            return index, {"error": last_error}, False
        
        # 根据配置决定是否并发
        if self.state.config and self.state.config.parallel_processing:
            with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
                futures = {
                    executor.submit(extract_with_retry, (idx, content)): idx
                    for idx, content in chapters
                }
                
                for future in as_completed(futures):
                    index, result, success = future.result()
                    if success:
                        results["processed"] += 1
                        results["total_scenes"] += result.get("scenes_count", 0)
                    else:
                        results["failed"] += 1
                        results["failed_chapters"].append(index)
        else:
            # 串行处理
            for index, content in chapters:
                _, result, success = extract_with_retry((index, content))
                if success:
                    results["processed"] += 1
                    results["total_scenes"] += result.get("scenes_count", 0)
                else:
                    results["failed"] += 1
                    results["failed_chapters"].append(index)
        
        self.state.messages.append(
            f"章节提取完成: {results['processed']}/{results['total_chapters']} 成功, "
            f"共 {results['total_scenes']} 个场景"
        )
        
        return results
    
    # ========================================================================
    # Layer 2: 全局场景优化
    # ========================================================================
    
    @traceable(name="optimize_scenes_globally", run_type="chain")
    def optimize_scenes_globally(self) -> Dict[str, Any]:
        """
        全局场景优化
        
        Returns:
            优化结果
        """
        self.state.current_layer = 2
        
        # 收集所有场景
        all_scenes = []
        for chapter_idx in sorted(self.state.chapter_scenes.keys()):
            chapter_data = self.state.chapter_scenes[chapter_idx]
            for scene in chapter_data.scenes:
                all_scenes.append(scene)
        
        if not all_scenes:
            return {"error": "没有场景可优化"}
        
        # 1. 重新分配全局编号
        for i, scene in enumerate(all_scenes):
            scene.global_scene_number = i + 1
        
        # 2. 生成转场（简单规则，可以用 LLM 优化）
        transitions = []
        for i in range(len(all_scenes) - 1):
            current = all_scenes[i]
            next_scene = all_scenes[i + 1]
            
            # 简单规则判断转场类型
            if current.heading.location != next_scene.heading.location:
                if current.heading.time != next_scene.heading.time:
                    trans_type = "DISSOLVE TO:"
                else:
                    trans_type = "CUT TO:"
            else:
                trans_type = "CUT TO:"
            
            transitions.append(Transition(
                after_scene=current.global_scene_number,
                type=trans_type,
                note="",
            ))
        
        # 3. 保存优化结果
        self.state.optimized_scenes = all_scenes
        
        # 4. 统计角色和地点
        characters_stats = {}
        locations_stats = {}
        
        for scene in all_scenes:
            for char in scene.characters_present:
                if char not in characters_stats:
                    characters_stats[char] = CharacterInScreenplay(name=char)
                characters_stats[char].total_scenes += 1
                characters_stats[char].total_dialogues += len([
                    d for d in scene.dialogues if d.character == char
                ])
            
            loc = scene.heading.location
            if loc not in locations_stats:
                locations_stats[loc] = LocationInfo(name=loc)
            locations_stats[loc].scene_count += 1
        
        self.state.characters_in_screenplay = characters_stats
        self.state.locations_used = list(locations_stats.values())
        
        return {
            "total_scenes": len(all_scenes),
            "transitions_count": len(transitions),
            "characters_count": len(characters_stats),
            "locations_count": len(locations_stats),
        }
    
    # ========================================================================
    # Layer 3: 集数划分 (LLM 智能决策)
    # ========================================================================
    
    @traceable(name="divide_into_episodes", run_type="chain")
    def divide_into_episodes(self) -> Dict[str, Any]:
        """
        使用 LLM 智能划分集数
        
        LLM 会综合考虑：
        1. 用户的目标集数和每集时长
        2. 实际内容量与目标的匹配度
        3. 叙事结构和情节转折点
        4. 场景的重要性和节奏
        
        Returns:
            划分结果
        """
        self.state.current_layer = 3
        
        if not self.state.optimized_scenes:
            return {"error": "没有优化后的场景"}
        
        config = self.state.config or ScreenplayConfig()
        target_episodes = config.target_episodes
        episode_duration = config.episode_duration
        
        # 计算正片时长（扣除OP/ED）
        if episode_duration >= 20:
            content_duration = episode_duration - 4  # 扣除OP+ED约4分钟
        else:
            content_duration = episode_duration  # 短视频不扣除
        
        scenes = self.state.optimized_scenes
        total_scenes = len(scenes)
        total_content_duration = sum(s.estimated_duration for s in scenes)
        total_target_duration = target_episodes * content_duration
        content_ratio = total_content_duration / total_target_duration if total_target_duration > 0 else 0
        avg_scene_duration = total_content_duration / total_scenes if total_scenes > 0 else 0
        
        self.state.messages.append(
            f"📊 集数划分参数: 目标={target_episodes}集×{content_duration}分钟={total_target_duration}分钟, "
            f"实际内容={total_content_duration:.1f}分钟, 充足度={content_ratio:.1%}"
        )
        
        # 构建场景摘要供 LLM 分析
        scenes_summary = self._build_scenes_summary_for_division(scenes)
        
        # 构建提示词
        prompt = EPISODE_DIVISION_PROMPT.format(
            target_episodes=target_episodes,
            episode_duration=episode_duration,
            content_duration=content_duration,
            total_target_duration=total_target_duration,
            total_scenes=total_scenes,
            total_content_duration=total_content_duration,
            avg_scene_duration=avg_scene_duration,
            content_ratio=content_ratio,
            scenes_summary=scenes_summary,
        )
        
        try:
            # 调用 LLM 进行智能划分
            self._ensure_llm()
            response = self._call_llm(prompt)
            llm_result = self._parse_json_response(response)
            
            # 解析 LLM 返回的划分结果
            episodes = self._parse_llm_episode_division(llm_result, scenes)
            
            # 记录决策信息
            decision = llm_result.get("decision", {})
            decision_notes = llm_result.get("decision_notes", [])
            
            self.state.messages.append(f"🤖 LLM 集数决策: {decision.get('actual_episodes', len(episodes))} 集")
            self.state.messages.append(f"   决策理由: {decision.get('decision_reason', 'N/A')}")
            for note in decision_notes[:3]:  # 最多记录3条
                self.state.messages.append(f"   📝 {note}")
            
        except Exception as e:
            # LLM 调用失败时回退到简单均匀分配
            self.state.errors.append(f"LLM 集数划分失败: {str(e)}，使用均匀分配回退")
            episodes = self._divide_episodes_fallback(scenes, target_episodes, content_duration)
        
        self.state.episodes = episodes
        
        return {
            "episodes_count": len(episodes),
            "total_scenes": len(scenes),
            "avg_scenes_per_episode": len(scenes) / len(episodes) if episodes else 0,
            "episode_summaries": [
                {
                    "episode": ep.episode_number,
                    "title": ep.title,
                    "scenes": len(ep.scenes),
                    "duration": ep.episode_stats.estimated_duration,
                }
                for ep in episodes
            ]
        }
    
    def _build_scenes_summary_for_division(self, scenes: List[Scene]) -> str:
        """构建场景摘要供 LLM 分析（避免超长）"""
        summary_lines = []
        
        for scene in scenes:
            chapter_id = scene.source_reference.chapter_id if scene.source_reference else "?"
            chars = ", ".join(scene.characters_present[:3])
            if len(scene.characters_present) > 3:
                chars += f" 等{len(scene.characters_present)}人"
            
            line = (
                f"[{scene.global_scene_number}] Ch{chapter_id} | "
                f"{scene.heading.location} | "
                f"{scene.estimated_duration:.1f}分钟 | "
                f"{scene.importance} | {scene.pacing} | "
                f"角色: {chars}"
            )
            
            # 简短描述
            desc = scene.description[:50] + "..." if len(scene.description) > 50 else scene.description
            line += f"\n    {desc}"
            
            summary_lines.append(line)
        
        return "\n".join(summary_lines)
    
    def _parse_llm_episode_division(self, llm_result: Dict, scenes: List[Scene]) -> List[Episode]:
        """解析 LLM 返回的集数划分结果"""
        episodes = []
        episodes_data = llm_result.get("episodes", [])
        
        # 创建场景索引映射
        scene_map = {s.global_scene_number: s for s in scenes}
        
        for ep_data in episodes_data:
            episode_number = ep_data.get("episode_number", len(episodes) + 1)
            scene_indices = ep_data.get("scene_indices", [])
            
            # 获取对应的场景对象
            ep_scenes = []
            for idx in scene_indices:
                if idx in scene_map:
                    ep_scenes.append(scene_map[idx])
                else:
                    self.state.errors.append(f"场景索引 {idx} 不存在")
            
            if not ep_scenes:
                continue
            
            # 创建集
            episode = self._create_episode_from_llm(
                episode_number=episode_number,
                scenes=ep_scenes,
                title=ep_data.get("title", f"第{episode_number}集"),
                summary=ep_data.get("summary", ""),
                chapter_coverage=ep_data.get("chapter_coverage", []),
                end_hook_data=ep_data.get("end_hook"),
                pacing_notes=ep_data.get("pacing_notes", ""),
            )
            episodes.append(episode)
        
        # 检查是否有遗漏的场景
        assigned_scenes = set()
        for ep in episodes:
            for s in ep.scenes:
                assigned_scenes.add(s.global_scene_number)
        
        missing_scenes = [s for s in scenes if s.global_scene_number not in assigned_scenes]
        
        if missing_scenes:
            missing_ratio = len(missing_scenes) / len(scenes)
            
            if missing_ratio > 0.3:
                # 超过 30% 场景未被分配，说明 LLM 返回不完整
                # 使用回退方案重新均匀分配所有场景
                self.state.messages.append(
                    f"⚠️ LLM 分配不完整（{len(missing_scenes)}/{len(scenes)} 场景未分配，{missing_ratio:.0%}），"
                    f"使用均匀分配方案"
                )
                config = self.state.config or ScreenplayConfig()
                return self._divide_episodes_fallback(
                    scenes, 
                    config.target_episodes, 
                    config.episode_duration
                )
            else:
                # 少量遗漏，均匀分配到各集
                self.state.messages.append(f"⚠️ 有 {len(missing_scenes)} 个场景未被分配，均匀分配到各集")
                if episodes:
                    # 按顺序将遗漏场景均匀分配到各集
                    for i, scene in enumerate(missing_scenes):
                        target_ep_idx = i % len(episodes)
                        episodes[target_ep_idx].scenes.append(scene)
                    
                    # 对每集的场景按全局编号排序，保持叙事顺序
                    for ep in episodes:
                        ep.scenes.sort(key=lambda s: s.global_scene_number)
                        self._update_episode_stats(ep)
                else:
                    # 如果没有任何集，创建一个包含所有场景的集
                    episode = self._create_episode(1, missing_scenes, 0)
                    episodes.append(episode)
        
        return episodes
    
    def _create_episode_from_llm(
        self,
        episode_number: int,
        scenes: List[Scene],
        title: str,
        summary: str,
        chapter_coverage: List[int],
        end_hook_data: Optional[Dict],
        pacing_notes: str,
    ) -> Episode:
        """根据 LLM 输出创建集对象"""
        # 如果没有提供 chapter_coverage，从场景中提取
        if not chapter_coverage:
            chapter_coverage = list(set(
                s.source_reference.chapter_id 
                for s in scenes 
                if s.source_reference
            ))
        
        # 创建集结构
        mid_point = len(scenes) // 2
        structure = EpisodeStructure(
            cold_open_scene=None,
            op_position=0,
            a_part_scenes=[s.global_scene_number for s in scenes[:mid_point]],
            eyecatch_position=mid_point,
            b_part_scenes=[s.global_scene_number for s in scenes[mid_point:]],
            ed_position=len(scenes),
            preview_scenes=[],
        )
        
        # 创建集末悬念
        end_hook = None
        if end_hook_data:
            end_hook = EndHook(
                type=end_hook_data.get("type", "twist"),
                description=end_hook_data.get("description", "敬请期待")
            )
        elif scenes and scenes[-1].importance == "key":
            end_hook = EndHook(
                type="twist",
                description=scenes[-1].description[:100] if scenes[-1].description else "敬请期待"
            )
        
        episode = Episode(
            episode_number=episode_number,
            title=title,
            summary=summary,
            chapter_coverage=sorted(chapter_coverage),
            structure=structure,
            scenes=scenes,
            transitions=[],
            episode_stats=EpisodeStats(),
            end_hook=end_hook,
        )
        
        self._update_episode_stats(episode)
        
        return episode
    
    def _divide_episodes_fallback(
        self, 
        scenes: List[Scene], 
        target_episodes: int,
        content_duration: float
    ) -> List[Episode]:
        """
        回退方案：均匀分配场景到目标集数
        
        优先保证目标集数，而不是每集时长
        """
        if not scenes:
            return []
        
        total_scenes = len(scenes)
        
        # 计算每集应分配的场景数（向上取整确保覆盖所有场景）
        scenes_per_episode = max(1, total_scenes // target_episodes)
        remainder = total_scenes % target_episodes
        
        episodes = []
        scene_index = 0
        
        for ep_num in range(1, target_episodes + 1):
            # 前 remainder 集各多分配1个场景
            count = scenes_per_episode + (1 if ep_num <= remainder else 0)
            
            if scene_index >= total_scenes:
                break
            
            ep_scenes = scenes[scene_index:scene_index + count]
            if ep_scenes:
                episode = self._create_episode(ep_num, ep_scenes, content_duration)
                episodes.append(episode)
            
            scene_index += count
        
        # 处理剩余场景（理论上不应该有，但以防万一）
        if scene_index < total_scenes:
            remaining = scenes[scene_index:]
            if episodes:
                episodes[-1].scenes.extend(remaining)
                self._update_episode_stats(episodes[-1])
            else:
                episode = self._create_episode(1, remaining, content_duration)
                episodes.append(episode)
        
        return episodes
    
    def _create_episode(
        self, 
        episode_number: int, 
        scenes: List[Scene],
        target_duration: float
    ) -> Episode:
        """创建单集"""
        # 生成集标题（简单版本）
        title = f"第{episode_number}集"
        
        # 计算覆盖的章节
        chapter_coverage = list(set(
            s.source_reference.chapter_id 
            for s in scenes 
            if s.source_reference
        ))
        
        # 生成集概要
        key_scenes = [s for s in scenes if s.importance == "key"]
        summary = "；".join([s.description[:50] for s in key_scenes[:3]]) if key_scenes else "本集内容"
        
        # 创建集结构
        mid_point = len(scenes) // 2
        structure = EpisodeStructure(
            cold_open_scene=None,
            op_position=0,
            a_part_scenes=[s.global_scene_number for s in scenes[:mid_point]],
            eyecatch_position=mid_point,
            b_part_scenes=[s.global_scene_number for s in scenes[mid_point:]],
            ed_position=len(scenes),
            preview_scenes=[],
        )
        
        # 创建集末悬念
        last_scene = scenes[-1] if scenes else None
        end_hook = None
        if last_scene and last_scene.importance == "key":
            end_hook = EndHook(
                type="twist",
                description=last_scene.description[:100] if last_scene.description else "敬请期待"
            )
        
        episode = Episode(
            episode_number=episode_number,
            title=title,
            summary=summary,
            chapter_coverage=sorted(chapter_coverage),
            structure=structure,
            scenes=scenes,
            transitions=[],
            episode_stats=EpisodeStats(),
            end_hook=end_hook,
        )
        
        self._update_episode_stats(episode)
        
        return episode
    
    def _update_episode_stats(self, episode: Episode):
        """更新集统计信息"""
        # 重新编号该集内的场景序号（从1开始）
        for i, scene in enumerate(episode.scenes, 1):
            scene.scene_number = i
        
        stats = episode.episode_stats
        stats.scene_count = len(episode.scenes)
        stats.dialogue_count = sum(len(s.dialogues) for s in episode.scenes)
        stats.total_dialogue_chars = sum(
            len(d.line) for s in episode.scenes for d in s.dialogues
        )
        stats.estimated_duration = sum(s.estimated_duration for s in episode.scenes)
        
        # 统计角色出场
        char_appearances = {}
        locations = set()
        for scene in episode.scenes:
            for char in scene.characters_present:
                char_appearances[char] = char_appearances.get(char, 0) + 1
            locations.add(scene.heading.location)
        
        stats.character_appearances = char_appearances
        stats.locations_used = list(locations)
    
    # ========================================================================
    # Layer 4: 输出生成
    # ========================================================================
    
    def generate_screenplay_data(self) -> ScreenplayData:
        """生成完整剧本数据"""
        self.state.current_layer = 4
        
        config = self.state.config or ScreenplayConfig()
        
        # 创建元信息
        meta = ScreenplayMeta(
            title=self._chapters_metadata.get("title", "未命名剧本") if self._chapters_metadata else "未命名剧本",
            original_work=self._chapters_metadata.get("source", "") if self._chapters_metadata else "",
            genre="",
            target_episodes=config.target_episodes,
            episode_duration=config.episode_duration,
            total_scenes=len(self.state.optimized_scenes),
            total_estimated_duration=int(sum(s.estimated_duration for s in self.state.optimized_scenes)),
            adaptation_style=config.adaptation_style,
            generation_date=datetime.now().isoformat(),
        )
        
        screenplay = ScreenplayData(
            meta=meta,
            user_config=config,
            episodes=self.state.episodes,
            characters_in_screenplay=self.state.characters_in_screenplay,
            locations_used=self.state.locations_used,
            adaptation_log=self.state.adaptation_log,
        )
        
        return screenplay
    
    def save_screenplay(self) -> Dict[str, Any]:
        """保存剧本（支持多种格式）"""
        from .formatters import format_to_fountain, format_episode_to_fountain
        
        screenplay = self.generate_screenplay_data()
        config = self.state.config or ScreenplayConfig()
        output_formats = config.output_format if config.output_format else ["json"]
        
        result = {
            "screenplay_files": {},
            "episodes_dir": "",
            "total_episodes": len(screenplay.episodes),
            "total_scenes": screenplay.meta.total_scenes,
        }
        
        # 创建输出目录
        screenplay_dir = self.output_manager.root_dir / "phase2_screenplay"
        screenplay_dir.mkdir(parents=True, exist_ok=True)
        episodes_dir = screenplay_dir / "episodes"
        episodes_dir.mkdir(parents=True, exist_ok=True)
        result["episodes_dir"] = str(episodes_dir)
        
        # 保存 JSON 格式（默认格式）
        if "json" in output_formats:
            # 保存完整剧本 JSON
            artifact = self.output_manager.save_artifact(
                artifact_type=ArtifactType.SCREENPLAY,
                data=screenplay.to_dict(),
                agent_name="screenplay_agent",
                metadata={
                    "total_episodes": len(screenplay.episodes),
                    "total_scenes": screenplay.meta.total_scenes,
                    "strategy": self.state.strategy.value if self.state.strategy else None,
                }
            )
            result["screenplay_files"]["json"] = str(artifact.filepath)
            self.state.output_files.append(str(artifact.filepath))
            
            # 保存分集 JSON 文件
            for episode in screenplay.episodes:
                episode_file = episodes_dir / f"episode_{episode.episode_number:02d}.json"
                with open(episode_file, 'w', encoding='utf-8') as f:
                    json.dump(episode.to_dict(), f, ensure_ascii=False, indent=2)
                self.state.output_files.append(str(episode_file))
        
        # 保存 Fountain 格式（标准剧本文本格式）
        if "fountain" in output_formats:
            # 保存完整剧本 Fountain
            fountain_file = screenplay_dir / "screenplay.fountain"
            fountain_content = format_to_fountain(screenplay)
            with open(fountain_file, 'w', encoding='utf-8') as f:
                f.write(fountain_content)
            result["screenplay_files"]["fountain"] = str(fountain_file)
            self.state.output_files.append(str(fountain_file))
            
            # 保存分集 Fountain 文件
            fountain_episodes_dir = screenplay_dir / "episodes_fountain"
            fountain_episodes_dir.mkdir(parents=True, exist_ok=True)
            
            for episode in screenplay.episodes:
                episode_fountain_file = fountain_episodes_dir / f"episode_{episode.episode_number:02d}.fountain"
                episode_fountain_content = format_episode_to_fountain(episode)
                with open(episode_fountain_file, 'w', encoding='utf-8') as f:
                    f.write(episode_fountain_content)
                self.state.output_files.append(str(episode_fountain_file))
        
        # PDF 和 FDX 格式（待实现）
        if "pdf" in output_formats:
            self.state.messages.append("⚠️ PDF 格式导出功能待实现")
        
        if "fdx" in output_formats:
            self.state.messages.append("⚠️ FDX (Final Draft) 格式导出功能待实现")
        
        # 保持向后兼容
        if "json" in result["screenplay_files"]:
            result["screenplay_file"] = result["screenplay_files"]["json"]
        
        return result
    
    # ========================================================================
    # 完整流程
    # ========================================================================
    
    def process_all(self, config: Optional[ScreenplayConfig] = None) -> Dict[str, Any]:
        """
        执行完整的剧本创作流程
        
        Args:
            config: 用户配置
            
        Returns:
            处理结果
        """
        results = {
            "layer0_load": {},
            "layer0_strategy": {},
            "layer0_5_context": {},
            "layer1_extract": {},
            "layer2_optimize": {},
            "layer3_divide": {},
            "layer4_output": {},
        }
        
        # 设置配置
        if config:
            self.set_config(config)
        elif not self.state.config:
            self.set_config(ScreenplayConfig())
        
        # Layer 0: 加载数据 (10-15%)
        print("📂 [Layer 0] 加载输入数据...")
        self._report_progress(10, "正在加载分析数据...")
        try:
            results["layer0_load"] = self.load_input_data()
            print(f"   ✅ 章节数: {results['layer0_load'].get('chapter_count', 0)}")
            print(f"   ✅ 人物数据: {'已加载' if results['layer0_load'].get('characters') else '未找到'}")
            print(f"   ✅ 世界观数据: {'已加载' if results['layer0_load'].get('worldbuilding') else '未找到'}")
            self._report_progress(15, f"已加载 {results['layer0_load'].get('chapter_count', 0)} 个章节")
        except Exception as e:
            print(f"   ❌ 加载失败: {e}")
            import traceback
            traceback.print_exc()
            raise
        
        # Layer 0: 选择策略 (15-20%)
        print("\n🎯 [Layer 0] 选择处理策略...")
        self._report_progress(18, "正在分析并选择处理策略...")
        try:
            results["layer0_strategy"] = self.select_strategy()
            print(f"   ✅ 策略: {results['layer0_strategy'].get('strategy')}")
            print(f"   ✅ 压缩比: {results['layer0_strategy'].get('compression_ratio')}")
            self._report_progress(20, f"策略选择完成: {results['layer0_strategy'].get('strategy')}")
        except Exception as e:
            print(f"   ❌ 策略选择失败: {e}")
            import traceback
            traceback.print_exc()
            raise
        
        # Layer 0.5: 上下文管理 (20-25%)
        print("\n📊 [Layer 0.5] 评估上下文...")
        self._report_progress(22, "正在评估上下文规模...")
        try:
            results["layer0_5_context"] = self.evaluate_context_size()
            print(f"   ✅ 批处理模式: {results['layer0_5_context'].get('batch_mode')}")
            
            batches = self.plan_processing_batches()
            print(f"   ✅ 规划批次: {len(batches)} 批")
            
            self.load_worldbuilding_summaries()
            print(f"   ✅ 世界观摘要已加载")
            self._report_progress(25, f"上下文评估完成，规划 {len(batches)} 个批次")
        except Exception as e:
            print(f"   ❌ 上下文评估失败: {e}")
            import traceback
            traceback.print_exc()
            raise
        
        # Layer 1: 章节提取 (25-70%) - 最耗时的部分
        print("\n🎬 [Layer 1] 提取章节场景...")
        self._report_progress(25, "开始提取章节场景...")
        try:
            # 使用带进度的提取方法
            results["layer1_extract"] = self._extract_all_chapters_with_progress()
            print(f"   ✅ 处理章节: {results['layer1_extract'].get('processed', 0)}/{results['layer1_extract'].get('total_chapters', 0)}")
            print(f"   ✅ 提取场景: {results['layer1_extract'].get('total_scenes', 0)} 个")
            if results['layer1_extract'].get('failed_chapters'):
                print(f"   ⚠️ 失败章节: {results['layer1_extract'].get('failed_chapters')}")
            self._report_progress(70, f"章节提取完成，共 {results['layer1_extract'].get('total_scenes', 0)} 个场景")
        except Exception as e:
            print(f"   ❌ 章节提取失败: {e}")
            import traceback
            traceback.print_exc()
            raise
        
        # Layer 2: 全局优化 (70-80%)
        print("\n🔧 [Layer 2] 全局场景优化...")
        self._report_progress(72, "正在进行全局场景优化...")
        try:
            results["layer2_optimize"] = self.optimize_scenes_globally()
            print(f"   ✅ 优化场景: {results['layer2_optimize'].get('total_scenes', 0)} 个")
            print(f"   ✅ 角色数: {results['layer2_optimize'].get('characters_count', 0)}")
            print(f"   ✅ 地点数: {results['layer2_optimize'].get('locations_count', 0)}")
            self._report_progress(80, f"场景优化完成，共 {results['layer2_optimize'].get('characters_count', 0)} 个角色")
        except Exception as e:
            print(f"   ❌ 全局优化失败: {e}")
            import traceback
            traceback.print_exc()
            raise
        
        # Layer 3: 集数划分 (80-90%)
        print("\n📺 [Layer 3] 划分集数...")
        self._report_progress(82, "正在划分剧集...")
        try:
            results["layer3_divide"] = self.divide_into_episodes()
            print(f"   ✅ 生成集数: {results['layer3_divide'].get('episodes_count', 0)}")
            print(f"   ✅ 平均场景/集: {results['layer3_divide'].get('avg_scenes_per_episode', 0):.1f}")
            self._report_progress(90, f"剧集划分完成，共 {results['layer3_divide'].get('episodes_count', 0)} 集")
        except Exception as e:
            print(f"   ❌ 集数划分失败: {e}")
            import traceback
            traceback.print_exc()
            raise
        
        # Layer 4: 输出 (90-100%)
        print("\n💾 [Layer 4] 保存剧本...")
        self._report_progress(92, "正在保存剧本文件...")
        try:
            results["layer4_output"] = self.save_screenplay()
            print(f"   ✅ 总集数: {results['layer4_output'].get('total_episodes', 0)}")
            print(f"   ✅ 总场景: {results['layer4_output'].get('total_scenes', 0)}")
            for fmt, filepath in results['layer4_output'].get('screenplay_files', {}).items():
                print(f"   ✅ {fmt.upper()} 文件: {filepath}")
            self._report_progress(98, "剧本保存完成")
        except Exception as e:
            print(f"   ❌ 保存失败: {e}")
            import traceback
            traceback.print_exc()
            raise
        
        print("\n✨ 剧本创作流程完成!")
        self._report_progress(100, "剧本创作完成！")
        return results
    
    def _extract_all_chapters_with_progress(self, max_concurrency: int = 20, max_retries: int = 2) -> Dict[str, Any]:
        """
        从所有章节提取场景（带进度上报）
        
        Args:
            max_concurrency: 最大并发数
            max_retries: 失败重试次数
            
        Returns:
            提取结果摘要
        """
        chapters = self.read_all_chapters()
        if not chapters:
            return {"error": "没有章节可处理"}
        
        self.state.current_layer = 1
        total_chapters = len(chapters)
        
        results = {
            "total_chapters": total_chapters,
            "processed": 0,
            "failed": 0,
            "total_scenes": 0,
            "failed_chapters": [],
        }
        
        # 进度范围：25% - 70%，共 45% 的进度空间
        progress_start = 25
        progress_range = 45
        
        def extract_with_retry(chapter_data):
            index, content = chapter_data
            last_error = None
            
            for attempt in range(max_retries + 1):
                try:
                    result = self.extract_chapter_scenes(index, content)
                    if "error" not in result:
                        return index, result, True
                    last_error = result.get("error")
                except Exception as e:
                    last_error = str(e)
            
            return index, {"error": last_error}, False
        
        processed_count = 0
        
        # 根据配置决定是否并发
        if self.state.config and self.state.config.parallel_processing:
            with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
                futures = {
                    executor.submit(extract_with_retry, (idx, content)): idx
                    for idx, content in chapters
                }
                
                for future in as_completed(futures):
                    index, result, success = future.result()
                    processed_count += 1
                    
                    if success:
                        results["processed"] += 1
                        results["total_scenes"] += result.get("scenes_count", 0)
                    else:
                        results["failed"] += 1
                        results["failed_chapters"].append(index)
                    
                    # 上报进度
                    progress = progress_start + int((processed_count / total_chapters) * progress_range)
                    self._report_progress(
                        progress, 
                        f"正在提取章节场景... ({processed_count}/{total_chapters})"
                    )
        else:
            # 串行处理
            for index, content in chapters:
                _, result, success = extract_with_retry((index, content))
                processed_count += 1
                
                if success:
                    results["processed"] += 1
                    results["total_scenes"] += result.get("scenes_count", 0)
                else:
                    results["failed"] += 1
                    results["failed_chapters"].append(index)
                
                # 上报进度
                progress = progress_start + int((processed_count / total_chapters) * progress_range)
                self._report_progress(
                    progress, 
                    f"正在提取章节场景... ({processed_count}/{total_chapters})"
                )
        
        self.state.messages.append(
            f"章节提取完成: {results['processed']}/{results['total_chapters']} 成功, "
            f"共 {results['total_scenes']} 个场景"
        )
        
        return results

