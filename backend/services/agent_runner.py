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
    
    async def run_analysis_phase(
        self,
        extract_characters: bool = True,
    ) -> Dict[str, Any]:
        """
        运行完整的分析阶段
        
        Args:
            extract_characters: 是否提取角色
            
        Returns:
            分析结果
        """
        results = {
            "characters": None,
        }
        
        # 1. 角色提取（可选）
        if extract_characters:
            results["characters"] = await self.run_character_extraction()
        
        self._report_progress({
            "type": "phase_complete",
            "phase": "analysis",
            "result_summary": {
                "characters": results["characters"].get("character_count", 0) if results["characters"] else 0,
            }
        })
        
        return {"success": True, "phase": "analysis", "results": results}
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_project_summary(self) -> Dict[str, Any]:
        """获取项目摘要"""
        return self.output_manager.get_project_summary()
    
    def get_artifacts(self, phase: Optional[OutputPhase] = None) -> list:
        """获取产出物列表"""
        return self.output_manager.list_artifacts(phase)
