"""
Agent 运行器
负责封装各个 Agent 的调用逻辑，与工作流服务集成
"""
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional, Callable
from datetime import datetime
import traceback

# 添加父目录到路径
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core.state import OutputManager, ArtifactType, OutputPhase


class AgentRunner:
    """
    Agent 运行器
    
    封装各个 Agent 的调用，提供统一的接口供 WorkflowService 使用
    """
    
    def __init__(
        self, 
        project_path: str,
        llm_provider: str = "openrouter",
        llm_model: str = "deepseek/deepseek-chat",
        progress_callback: Optional[Callable[[Dict], None]] = None
    ):
        """
        初始化 Agent 运行器
        
        Args:
            project_path: 项目目录路径
            llm_provider: LLM 提供商
            llm_model: LLM 模型名称
            progress_callback: 进度回调函数
        """
        self.project_path = Path(project_path)
        self.llm_provider = llm_provider
        self.llm_model = llm_model
        self.progress_callback = progress_callback
        
        # 初始化 OutputManager
        self.output_manager = OutputManager(str(self.project_path))
        
        # LLM 实例缓存
        self._llm = None
    
    def _report_progress(self, data: Dict):
        """报告进度"""
        if self.progress_callback:
            self.progress_callback(data)
    
    def _get_llm(self):
        """获取 LLM 实例"""
        if self._llm is None:
            from agents.llm_config import create_llm, configure_llm
            
            # 配置 LLM
            configure_llm(
                provider=self.llm_provider,
                model=self.llm_model
            )
            self._llm = create_llm()
        
        return self._llm
    
    def _get_source_novel_path(self) -> Optional[Path]:
        """获取源小说文件路径"""
        manifest_path = self.project_path / "manifest.json"
        
        if not manifest_path.exists():
            return None
        
        import json
        with open(manifest_path, 'r', encoding='utf-8') as f:
            manifest = json.load(f)
        
        source_novel = manifest.get("source_novel")
        if not source_novel:
            return None
        
        source_path = self.project_path / source_novel
        return source_path if source_path.exists() else None
    
    # ========================================================================
    # Phase 1: 分析阶段
    # ========================================================================
    
    async def run_chapter_splitting(self) -> Dict[str, Any]:
        """
        运行章节切割
        
        Returns:
            切割结果
        """
        self._report_progress({
            "type": "progress",
            "phase": "analysis",
            "step": "splitting",
            "message": "正在分割章节...",
            "progress": 5
        })
        
        try:
            from agents.splitter_agent import ChapterSplitterAgent
            
            # 获取源小说路径
            source_path = self._get_source_novel_path()
            if not source_path:
                raise ValueError("未找到源小说文件")
            
            # 创建 ChapterSplitterAgent
            agent = ChapterSplitterAgent(
                output_manager=self.output_manager,
                llm_config=None,  # 使用全局 LLM 配置
                verbose=False  # 后端模式不需要详细日志输出
            )
            
            # 使用 agent 的 process 方法进行切割（Agent 模式）
            result = agent.process(
                novel_file=str(source_path),
                project_name=self.project_path.name
            )
            
            if not result.get("success"):
                raise ValueError(result.get("error", "章节切割失败"))
            
            # 从 agent 状态中获取结果
            state = result.get("state", {})
            output = state  # process 方法的输出结构不同
            
            chapter_count = len(state.get("chapters", []))
            
            self._report_progress({
                "type": "progress",
                "phase": "analysis",
                "step": "splitting",
                "message": f"章节切割完成，共 {chapter_count} 章",
                "progress": 20
            })
            
            return {
                "success": True,
                "chapter_count": chapter_count,
                "output_dir": output.get("output_dir"),
                "review": state.get("review_result")
            }
            
        except Exception as e:
            error_msg = f"章节切割失败: {str(e)}"
            self._report_progress({
                "type": "error",
                "code": "SPLITTING_ERROR",
                "message": error_msg,
                "recoverable": True
            })
            return {"success": False, "error": error_msg, "traceback": traceback.format_exc()}
    
    async def run_character_extraction(self) -> Dict[str, Any]:
        """
        运行角色提取
        
        使用 CharacterAgent (DeepAgent) 进行 LLM 驱动的角色提取。
        
        Returns:
            提取结果
        """
        self._report_progress({
            "type": "progress",
            "phase": "analysis",
            "step": "characters",
            "message": "正在启动角色提取 Agent...",
            "progress": 25
        })
        
        try:
            from agents.character_agent import CharacterAgent
            
            # 创建 CharacterAgent (DeepAgent)，传递进度回调
            agent = CharacterAgent(
                output_manager=self.output_manager,
                llm_config=None,  # 使用全局 LLM 配置
                verbose=False,  # 后端模式不需要详细日志输出
                progress_callback=self.progress_callback  # 传递进度回调
            )
            
            self._report_progress({
                "type": "progress",
                "phase": "analysis",
                "step": "characters",
                "message": "正在使用 LLM 提取角色信息...",
                "progress": 28
            })
            
            # 使用 Agent 的 process 方法执行完整的角色提取流程
            # 这会自动执行: 加载章节 -> LLM提取 -> 过滤 -> 精炼 -> 去重 -> 分类 -> 保存
            # 进度将通过 progress_callback 实时更新 (30% - 95%)
            result = agent.process()
            
            if not result.get("success"):
                raise ValueError(result.get("error", "角色提取失败"))
            
            # 从 agent 状态中获取结果
            state = result.get("state", {})
            summary = state.get("summary", {})
            
            character_count = summary.get("total_characters", 0)
            relationship_count = summary.get("total_relationships", 0)
            output_file = state.get("output_file")
            
            self._report_progress({
                "type": "progress",
                "phase": "analysis",
                "step": "characters",
                "message": f"角色提取完成，共 {character_count} 个角色，{relationship_count} 个关系",
                "progress": 98
            })
            
            return {
                "success": True,
                "character_count": character_count,
                "relationship_count": relationship_count,
                "output_file": output_file,
                "main_characters": summary.get("main_characters", 0),
                "minor_characters": summary.get("minor_characters", 0),
                "filtered_count": len(state.get("filtered_characters", []))
            }
            
        except Exception as e:
            error_msg = f"角色提取失败: {str(e)}"
            self._report_progress({
                "type": "error",
                "code": "CHARACTER_EXTRACTION_ERROR",
                "message": error_msg,
                "recoverable": True
            })
            return {"success": False, "error": error_msg, "traceback": traceback.format_exc()}
    
    async def run_worldbuilding_extraction(self) -> Dict[str, Any]:
        """
        运行世界观提取
        
        使用 WorldbuildingAgent (DeepAgent) 进行 LLM 驱动的世界观构建。
        
        Returns:
            提取结果
        """
        self._report_progress({
            "type": "progress",
            "phase": "analysis",
            "step": "worldbuilding",
            "message": "正在启动世界观构建 Agent...",
            "progress": 45
        })
        
        try:
            from agents.worldbuilding_agent import WorldbuildingAgent
            
            # 创建 WorldbuildingAgent (DeepAgent)，传递进度回调
            agent = WorldbuildingAgent(
                output_manager=self.output_manager,
                llm_config=None,  # 使用全局 LLM 配置
                verbose=False,  # 后端模式不需要详细日志输出
                progress_callback=self.progress_callback  # 传递进度回调
            )
            
            self._report_progress({
                "type": "progress",
                "phase": "analysis",
                "step": "worldbuilding",
                "message": "正在使用 LLM 构建世界观设定...",
                "progress": 50
            })
            
            # 使用 Agent 的 process 方法执行完整的世界观构建流程
            # 这会自动执行: 加载章节 -> 加载人物 -> 检测类型 -> 分层分析 -> 全局合成 -> 保存
            result = agent.process()
            
            if not result.get("success"):
                raise ValueError(result.get("error", "世界观构建失败"))
            
            # 从 agent 状态中获取结果
            state = result.get("state", {})
            summary = state.get("summary", {})
            
            self._report_progress({
                "type": "progress",
                "phase": "analysis",
                "step": "worldbuilding",
                "message": "世界观构建完成",
                "progress": 60
            })
            
            return {
                "success": True,
                "output_file": state.get("output_file"),
                "detected_novel_type": summary.get("detected_novel_type"),
                "has_result": summary.get("has_result", False),
                "result_summary": summary.get("result", {}),
                "chapter_clues_count": summary.get("chapter_clues_count", 0),
                "group_data_count": summary.get("group_data_count", 0)
            }
            
        except Exception as e:
            error_msg = f"世界观构建失败: {str(e)}"
            self._report_progress({
                "type": "error",
                "code": "WORLDBUILDING_EXTRACTION_ERROR",
                "message": error_msg,
                "recoverable": True
            })
            return {"success": False, "error": error_msg, "traceback": traceback.format_exc()}
    
    async def run_narrative_extraction(self) -> Dict[str, Any]:
        """
        运行叙事结构分析
        
        使用 NarrativeAgent (DeepAgent) 进行 LLM 驱动的叙事结构分析。
        
        Returns:
            提取结果
        """
        self._report_progress({
            "type": "progress",
            "phase": "analysis",
            "step": "narrative",
            "message": "正在启动叙事分析 Agent...",
            "progress": 65
        })
        
        try:
            from agents.narrative_agent import NarrativeAgent
            
            # 创建 NarrativeAgent (DeepAgent)，传递进度回调
            agent = NarrativeAgent(
                output_manager=self.output_manager,
                llm_config=None,  # 使用全局 LLM 配置
                verbose=False,  # 后端模式不需要详细日志输出
                progress_callback=self.progress_callback  # 传递进度回调
            )
            
            self._report_progress({
                "type": "progress",
                "phase": "analysis",
                "step": "narrative",
                "message": "正在使用 LLM 分析叙事结构...",
                "progress": 70
            })
            
            # 使用 Agent 的 process 方法执行完整的叙事分析流程
            # 这会自动执行: 加载章节 -> 加载人物 -> 分层分析 -> 全局合成 -> 保存
            result = agent.process()
            
            if not result.get("success"):
                raise ValueError(result.get("error", "叙事分析失败"))
            
            # 从 agent 状态中获取结果
            state = result.get("state", {})
            summary = state.get("summary", {})
            
            self._report_progress({
                "type": "progress",
                "phase": "analysis",
                "step": "narrative",
                "message": "叙事结构分析完成",
                "progress": 80
            })
            
            return {
                "success": True,
                "output_file": state.get("output_file"),
                "has_result": summary.get("has_result", False),
                "result_summary": summary.get("result", {}),
                "chapter_analyses_count": summary.get("chapter_analyses_count", 0),
                "group_analyses_count": summary.get("group_analyses_count", 0)
            }
            
        except Exception as e:
            error_msg = f"叙事分析失败: {str(e)}"
            self._report_progress({
                "type": "error",
                "code": "NARRATIVE_EXTRACTION_ERROR",
                "message": error_msg,
                "recoverable": True
            })
            return {"success": False, "error": error_msg, "traceback": traceback.format_exc()}
    
    async def run_analysis_phase(
        self,
        extract_characters: bool = True,
        extract_worldbuilding: bool = True,
        extract_narrative: bool = True
    ) -> Dict[str, Any]:
        """
        运行完整的分析阶段
        
        Args:
            extract_characters: 是否提取角色
            extract_worldbuilding: 是否提取世界观
            extract_narrative: 是否提取叙事结构
            
        Returns:
            分析结果
        """
        results = {
            "splitting": None,
            "characters": None,
            "worldbuilding": None,
            "narrative": None,
        }
        
        # 1. 章节切割（必须）
        results["splitting"] = await self.run_chapter_splitting()
        if not results["splitting"].get("success"):
            return {"success": False, "phase": "splitting", "results": results}
        
        # 2. 角色提取（可选）
        if extract_characters:
            results["characters"] = await self.run_character_extraction()
        
        # 3. 世界观提取（可选）
        if extract_worldbuilding:
            results["worldbuilding"] = await self.run_worldbuilding_extraction()
        
        # 4. 叙事结构分析（可选）
        if extract_narrative:
            results["narrative"] = await self.run_narrative_extraction()
        
        self._report_progress({
            "type": "phase_complete",
            "phase": "analysis",
            "result_summary": {
                "chapters": results["splitting"].get("chapter_count", 0) if results["splitting"] else 0,
                "characters": results["characters"].get("character_count", 0) if results["characters"] else 0,
                "worldbuilding": "完成" if results["worldbuilding"] and results["worldbuilding"].get("success") else "跳过",
                "narrative": "完成" if results["narrative"] and results["narrative"].get("success") else "跳过",
            }
        })
        
        return {"success": True, "phase": "analysis", "results": results}
    
    # ========================================================================
    # Phase 2: 剧本阶段
    # ========================================================================
    
    async def run_screenplay_generation(
        self,
        target_episodes: int = 12,
        episode_duration: int = 24,
        adaptation_style: str = "standard"
    ) -> Dict[str, Any]:
        """
        运行剧本生成
        
        使用 ScreenplayAgent 进行剧本创作。
        
        Args:
            target_episodes: 目标集数
            episode_duration: 每集时长（分钟）
            adaptation_style: 改编风格
            
        Returns:
            生成结果
        """
        self._report_progress({
            "type": "progress",
            "phase": "screenplay",
            "step": "loading",
            "message": "正在启动剧本编剧 Agent...",
            "progress": 0
        })
        
        try:
            from agents.screenplay_agent import ScreenplayAgent
            from agents.screenplay_agent.models import ScreenplayConfig
            
            # 创建配置
            config = ScreenplayConfig(
                target_episodes=target_episodes,
                episode_duration=episode_duration,
                adaptation_style=adaptation_style,
                output_format=["json", "fountain"]
            )
            
            # 创建 ScreenplayAgent
            agent = ScreenplayAgent(
                output_manager=self.output_manager,
                llm_config=None,  # 使用全局 LLM 配置
                verbose=False  # 后端模式不需要详细日志输出
            )
            
            self._report_progress({
                "type": "progress",
                "phase": "screenplay",
                "step": "processing",
                "message": "正在生成剧本...",
                "progress": 10
            })
            
            # 使用 Agent 的 process 方法执行完整的剧本创作流程
            # 这会自动执行: 加载数据 -> 选择策略 -> 提取场景 -> 全局优化 -> 划分集数 -> 保存
            result = agent.process(screenplay_config=config)
            
            if not result.get("success"):
                raise ValueError(result.get("error", "剧本生成失败"))
            
            # 从 agent 状态中获取结果
            summary = result.get("state", {})
            
            self._report_progress({
                "type": "phase_complete",
                "phase": "screenplay",
                "result_summary": {
                    "episodes": summary.get("episodes_count", 0),
                    "scenes": summary.get("total_scenes", 0),
                }
            })
            
            return {
                "success": True,
                "episodes_count": summary.get("episodes_count", 0),
                "total_scenes": summary.get("total_scenes", 0),
                "output_file": summary.get("output_file"),
                "strategy": summary.get("selected_strategy"),
                "summary": summary
            }
            
        except Exception as e:
            error_msg = f"剧本生成失败: {str(e)}"
            self._report_progress({
                "type": "error",
                "code": "SCREENPLAY_GENERATION_ERROR",
                "message": error_msg,
                "recoverable": False
            })
            return {"success": False, "error": error_msg, "traceback": traceback.format_exc()}
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_project_summary(self) -> Dict[str, Any]:
        """获取项目摘要"""
        return self.output_manager.get_project_summary()
    
    def get_artifacts(self, phase: Optional[OutputPhase] = None) -> list:
        """获取产出物列表"""
        return self.output_manager.list_artifacts(phase)

