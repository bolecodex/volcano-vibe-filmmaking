"""
工作流服务
负责工作流的启动、控制、状态管理和进度推送
"""
import asyncio
import json
import uuid
from pathlib import Path
from typing import Optional, Dict, Any, AsyncGenerator, Callable
from datetime import datetime
from enum import Enum
from dataclasses import dataclass, field
from contextlib import asynccontextmanager
import traceback

# 添加父目录到路径
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from schemas.output_manager import OutputManager, ArtifactType, OutputPhase
from .agent_runner import AgentRunner


class WorkflowStatus(str, Enum):
    """工作流状态"""
    IDLE = "idle"
    LOADING = "loading"
    RUNNING = "running"
    PAUSED = "paused"
    REVIEW = "review"
    COMPLETED = "completed"
    ERROR = "error"


@dataclass
class WorkflowState:
    """工作流状态"""
    workflow_id: str
    project_path: str
    status: WorkflowStatus = WorkflowStatus.IDLE
    phase: str = "input"
    progress: int = 0
    message: str = ""
    current_step: Optional[str] = None
    error: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "workflow_id": self.workflow_id,
            "project_path": self.project_path,
            "status": self.status.value,
            "phase": self.phase,
            "progress": self.progress,
            "message": self.message,
            "current_step": self.current_step,
            "error": self.error,
            "started_at": self.started_at,
            "completed_at": self.completed_at
        }


class WorkflowService:
    """
    工作流服务
    
    管理工作流的执行、状态、进度推送
    """
    
    def __init__(self):
        # 活跃的工作流状态
        self.workflows: Dict[str, WorkflowState] = {}
        
        # 进度队列（用于 SSE 推送）
        self.progress_queues: Dict[str, asyncio.Queue] = {}
        
        # 审核事件（用于等待用户审核）
        self.review_events: Dict[str, asyncio.Event] = {}
        self.review_responses: Dict[str, Dict] = {}
        
        # 工作流取消标志
        self.cancel_flags: Dict[str, bool] = {}
    
    def get_or_create_workflow(self, project_path: str) -> WorkflowState:
        """
        获取或创建工作流状态
        
        Args:
            project_path: 项目路径
            
        Returns:
            工作流状态
        """
        if project_path not in self.workflows:
            workflow_id = str(uuid.uuid4())[:8]
            self.workflows[project_path] = WorkflowState(
                workflow_id=workflow_id,
                project_path=project_path
            )
            self.progress_queues[project_path] = asyncio.Queue()
            self.review_events[project_path] = asyncio.Event()
            self.cancel_flags[project_path] = False
        
        return self.workflows[project_path]
    
    def get_workflow_status(self, project_path: str) -> Optional[WorkflowState]:
        """
        获取工作流状态
        
        Args:
            project_path: 项目路径
            
        Returns:
            工作流状态或 None
        """
        return self.workflows.get(project_path)
    
    async def start_workflow(
        self,
        project_path: str,
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        启动工作流
        
        Args:
            project_path: 项目路径
            config: 工作流配置
            
        Returns:
            启动结果
        """
        workflow = self.get_or_create_workflow(project_path)
        
        # 检查是否已在运行
        if workflow.status == WorkflowStatus.RUNNING:
            return {
                "success": False,
                "message": "工作流已在运行中",
                "workflow_id": workflow.workflow_id
            }
        
        # 重置取消标志
        self.cancel_flags[project_path] = False
        
        # 更新状态
        workflow.status = WorkflowStatus.LOADING
        workflow.started_at = datetime.now().isoformat()
        workflow.error = None
        
        return {
            "success": True,
            "message": "工作流启动中",
            "workflow_id": workflow.workflow_id,
            "status": workflow.status.value
        }
    
    async def run_workflow(
        self,
        project_path: str,
        config: Dict[str, Any]
    ):
        """
        执行工作流（在后台任务中调用）
        
        Args:
            project_path: 项目路径
            config: 工作流配置
        """
        workflow = self.workflows.get(project_path)
        if not workflow:
            return
        
        try:
            workflow.status = WorkflowStatus.RUNNING
            
            # 创建 AgentRunner
            agent_runner = AgentRunner(
                project_path=project_path,
                llm_provider=config.get("llm_provider", "openrouter"),
                llm_model=config.get("llm_model", "deepseek/deepseek-chat"),
                progress_callback=lambda data: asyncio.create_task(
                    self._handle_agent_progress(project_path, data)
                )
            )
            
            # 阶段1: 加载和分析
            await self._run_analysis_phase_with_agents(project_path, config, agent_runner)
            
            if self.cancel_flags.get(project_path):
                return
            
            # 阶段2: 剧本生成
            if "screenplay" not in config.get("skip_phases", []):
                await self._run_screenplay_phase_with_agents(project_path, config, agent_runner)
            
            if self.cancel_flags.get(project_path):
                return
            
            # 阶段3: 视觉生成（可选，目前跳过）
            if "visual" not in config.get("skip_phases", []):
                await self._run_visual_phase(project_path, config)
            
            # 完成
            workflow.status = WorkflowStatus.COMPLETED
            workflow.completed_at = datetime.now().isoformat()
            workflow.progress = 100
            workflow.message = "工作流完成"
            
            await self._send_progress(project_path, {
                "type": "complete",
                "message": "工作流完成",
                "outputs": {
                    "analysis": f"{project_path}/phase1_analysis",
                    "screenplay": f"{project_path}/phase2_screenplay"
                }
            })
            
        except Exception as e:
            workflow.status = WorkflowStatus.ERROR
            workflow.error = str(e)
            await self._send_progress(project_path, {
                "type": "error",
                "code": "WORKFLOW_ERROR",
                "message": str(e),
                "details": traceback.format_exc(),
                "recoverable": False
            })
    
    async def _handle_agent_progress(self, project_path: str, data: Dict[str, Any]):
        """处理 AgentRunner 的进度回调"""
        workflow = self.workflows.get(project_path)
        if not workflow:
            return
        
        # 更新工作流状态
        if "phase" in data:
            workflow.phase = data["phase"]
        if "progress" in data:
            workflow.progress = data["progress"]
        if "message" in data:
            workflow.message = data["message"]
        if "step" in data:
            workflow.current_step = data["step"]
        
        # 转发进度事件
        await self._send_progress(project_path, data)
    
    async def _run_analysis_phase_with_agents(
        self, 
        project_path: str, 
        config: Dict[str, Any],
        agent_runner: AgentRunner
    ):
        """使用 AgentRunner 执行分析阶段"""
        workflow = self.workflows[project_path]
        workflow.phase = "analysis"
        
        # 检查源文件
        project_dir = Path(project_path)
        manifest_path = project_dir / "manifest.json"
        
        if not manifest_path.exists():
            raise ValueError("项目配置不存在")
        
        with open(manifest_path, 'r', encoding='utf-8') as f:
            manifest = json.load(f)
        
        source_novel = manifest.get("source_novel")
        if not source_novel:
            raise ValueError("未找到源小说文件")
        
        source_path = project_dir / source_novel
        if not source_path.exists():
            raise ValueError(f"源小说文件不存在: {source_novel}")
        
        # 调用 AgentRunner 执行分析阶段
        result = await agent_runner.run_analysis_phase(
            extract_characters=config.get("extract_characters", True),
            extract_worldbuilding=config.get("extract_worldbuilding", True),
            extract_narrative=config.get("extract_narrative", True)
        )
        
        if not result.get("success"):
            raise ValueError(f"分析阶段失败: {result.get('results', {})}")
        
        # 发送阶段完成事件
        results = result.get("results", {})
        await self._send_progress(project_path, {
            "type": "phase_complete",
            "phase": "analysis",
            "result_summary": {
                "chapters": results.get("splitting", {}).get("chapter_count", 0),
                "characters": results.get("characters", {}).get("character_count", 0),
                "worldbuilding": "完成" if results.get("worldbuilding", {}).get("success") else "跳过",
                "narrative": "完成" if results.get("narrative", {}).get("success") else "跳过",
            },
            "duration": 0  # TODO: 计算实际耗时
        })
    
    async def _run_screenplay_phase_with_agents(
        self,
        project_path: str,
        config: Dict[str, Any],
        agent_runner: AgentRunner
    ):
        """使用 AgentRunner 执行剧本生成阶段"""
        workflow = self.workflows[project_path]
        workflow.phase = "screenplay"
        workflow.progress = 0
        
        # 调用 AgentRunner 执行剧本生成
        result = await agent_runner.run_screenplay_generation(
            target_episodes=config.get("target_episode_count", 12),
            episode_duration=config.get("episode_duration", 24),
            adaptation_style=config.get("adaptation_style", "standard")
        )
        
        if not result.get("success"):
            raise ValueError(f"剧本生成失败: {result.get('error', '未知错误')}")
        
        # 发送阶段完成事件
        await self._send_progress(project_path, {
            "type": "phase_complete",
            "phase": "screenplay",
            "result_summary": {
                "episodes": result.get("episodes_count", 0),
                "scenes": result.get("total_scenes", 0),
            },
            "duration": 0  # TODO: 计算实际耗时
        })
    
    async def _run_analysis_phase(self, project_path: str, config: Dict[str, Any]):
        """执行分析阶段（兼容旧版本，模拟模式）"""
        workflow = self.workflows[project_path]
        workflow.phase = "analysis"
        
        # 检查源文件
        project_dir = Path(project_path)
        manifest_path = project_dir / "manifest.json"
        
        if not manifest_path.exists():
            raise ValueError("项目配置不存在")
        
        with open(manifest_path, 'r', encoding='utf-8') as f:
            manifest = json.load(f)
        
        source_novel = manifest.get("source_novel")
        if not source_novel:
            raise ValueError("未找到源小说文件")
        
        source_path = project_dir / source_novel
        if not source_path.exists():
            raise ValueError(f"源小说文件不存在: {source_novel}")
        
        # 模拟分析过程（实际实现时会调用各个 Agent）
        steps = [
            ("splitting", "正在分割章节...", 20),
            ("characters", "正在提取角色信息...", 40),
            ("worldbuilding", "正在分析世界观...", 60),
            ("narrative", "正在分析叙事结构...", 80),
            ("summary", "正在生成分析报告...", 100)
        ]
        
        for step_name, message, progress in steps:
            if self.cancel_flags.get(project_path):
                return
            
            workflow.current_step = step_name
            workflow.message = message
            workflow.progress = progress
            
            await self._send_progress(project_path, {
                "type": "progress",
                "phase": "analysis",
                "progress": progress,
                "message": message,
                "current_step": step_name
            })
            
            # 模拟处理时间（实际实现时替换为真正的 Agent 调用）
            await asyncio.sleep(0.5)
        
        # 发送阶段完成事件
        await self._send_progress(project_path, {
            "type": "phase_complete",
            "phase": "analysis",
            "result_summary": {
                "chapters": 10,
                "characters": 5,
                "worldbuilding_elements": 20
            },
            "duration": 5.0
        })
    
    async def _run_screenplay_phase(self, project_path: str, config: Dict[str, Any]):
        """执行剧本生成阶段"""
        workflow = self.workflows[project_path]
        workflow.phase = "screenplay"
        workflow.progress = 0
        
        steps = [
            ("structure", "正在规划剧本结构...", 30),
            ("scenes", "正在生成场景...", 60),
            ("dialogues", "正在生成对白...", 90),
            ("formatting", "正在格式化剧本...", 100)
        ]
        
        for step_name, message, progress in steps:
            if self.cancel_flags.get(project_path):
                return
            
            workflow.current_step = step_name
            workflow.message = message
            workflow.progress = progress
            
            await self._send_progress(project_path, {
                "type": "progress",
                "phase": "screenplay",
                "progress": progress,
                "message": message,
                "current_step": step_name
            })
            
            await asyncio.sleep(0.5)
        
        await self._send_progress(project_path, {
            "type": "phase_complete",
            "phase": "screenplay",
            "result_summary": {
                "episodes": 10,
                "scenes": 50,
                "dialogues": 200
            },
            "duration": 10.0
        })
    
    async def _run_visual_phase(self, project_path: str, config: Dict[str, Any]):
        """执行视觉生成阶段"""
        workflow = self.workflows[project_path]
        workflow.phase = "visual"
        workflow.progress = 0
        
        # 视觉阶段通常较长，这里只做模拟
        await self._send_progress(project_path, {
            "type": "progress",
            "phase": "visual",
            "progress": 50,
            "message": "视觉生成中...",
            "current_step": "generating"
        })
        
        await asyncio.sleep(1)
        
        await self._send_progress(project_path, {
            "type": "phase_complete",
            "phase": "visual",
            "result_summary": {
                "storyboards": 0,
                "character_designs": 0
            },
            "duration": 1.0
        })
    
    async def pause_workflow(self, project_path: str) -> Dict[str, Any]:
        """暂停工作流"""
        workflow = self.workflows.get(project_path)
        if not workflow:
            return {"success": False, "message": "工作流不存在"}
        
        if workflow.status != WorkflowStatus.RUNNING:
            return {"success": False, "message": "工作流未在运行"}
        
        workflow.status = WorkflowStatus.PAUSED
        return {"success": True, "message": "工作流已暂停"}
    
    async def resume_workflow(self, project_path: str) -> Dict[str, Any]:
        """恢复工作流"""
        workflow = self.workflows.get(project_path)
        if not workflow:
            return {"success": False, "message": "工作流不存在"}
        
        if workflow.status != WorkflowStatus.PAUSED:
            return {"success": False, "message": "工作流未暂停"}
        
        workflow.status = WorkflowStatus.RUNNING
        return {"success": True, "message": "工作流已恢复"}
    
    async def stop_workflow(self, project_path: str) -> Dict[str, Any]:
        """停止工作流"""
        workflow = self.workflows.get(project_path)
        if not workflow:
            return {"success": False, "message": "工作流不存在"}
        
        self.cancel_flags[project_path] = True
        workflow.status = WorkflowStatus.IDLE
        workflow.message = "工作流已停止"
        
        await self._send_progress(project_path, {
            "type": "stopped",
            "message": "工作流已停止"
        })
        
        return {"success": True, "message": "工作流已停止"}
    
    async def submit_review(
        self,
        project_path: str,
        action: str,
        feedback: Optional[str] = None,
        edited_data: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """提交审核结果"""
        if project_path not in self.review_events:
            return {"success": False, "message": "无待审核项"}
        
        self.review_responses[project_path] = {
            "action": action,
            "feedback": feedback,
            "edited_data": edited_data
        }
        self.review_events[project_path].set()
        
        return {"success": True, "message": "审核已提交"}
    
    async def wait_for_review(self, project_path: str) -> Dict[str, Any]:
        """等待用户审核"""
        if project_path not in self.review_events:
            return {}
        
        self.review_events[project_path].clear()
        await self.review_events[project_path].wait()
        
        return self.review_responses.get(project_path, {})
    
    async def _send_progress(self, project_path: str, data: Dict[str, Any]):
        """发送进度到队列"""
        if project_path in self.progress_queues:
            await self.progress_queues[project_path].put(data)
    
    async def get_progress_stream(
        self,
        project_path: str
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        获取进度流（用于 SSE）
        
        Args:
            project_path: 项目路径
            
        Yields:
            进度事件
        """
        # 确保队列存在
        if project_path not in self.progress_queues:
            self.progress_queues[project_path] = asyncio.Queue()
        
        queue = self.progress_queues[project_path]
        
        try:
            while True:
                try:
                    # 等待消息，超时后发送心跳
                    data = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield data
                    
                    # 如果是完成或错误事件，结束流
                    if data.get("type") in ["complete", "error", "stopped"]:
                        break
                        
                except asyncio.TimeoutError:
                    # 发送心跳
                    yield {
                        "type": "heartbeat",
                        "timestamp": datetime.now().isoformat()
                    }
                    
        except asyncio.CancelledError:
            pass


# 全局单例
_workflow_service: Optional[WorkflowService] = None


def get_workflow_service() -> WorkflowService:
    """获取工作流服务单例"""
    global _workflow_service
    if _workflow_service is None:
        _workflow_service = WorkflowService()
    return _workflow_service

