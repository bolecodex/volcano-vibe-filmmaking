"""
小说分析 API

提供小说综合分析的接口，支持 SSE 实时进度推送

功能：
- 提交小说分析任务
- 获取分析结果
- 流式进度推送（通过 /tasks/{task_id}/stream）

使用流程：
1. POST /run 提交分析任务，返回 task_id
2. 订阅 /tasks/{task_id}/stream 获取实时进度和日志
3. GET /{task_id}/result 获取最终分析结果
"""
import asyncio
import logging
import traceback
from pathlib import Path
from typing import Optional, Dict, Any

from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from fastapi import Path as PathParam
from pydantic import BaseModel, Field

from ..services.task_manager import (
    get_task_manager,
    TaskType,
    TaskStatus,
    create_orchestrator_callbacks,
)
from ..services.project_service import get_project_service

# 添加父目录到路径以导入 agents
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

logger = logging.getLogger(__name__)

router = APIRouter()


# ============================================================================
# Pydantic 模型定义
# ============================================================================

class NovelAnalyzeRequest(BaseModel):
    """分析请求"""
    content: Optional[str] = Field(None, description="小说文本内容")
    file_path: Optional[str] = Field(None, description="小说文件路径")
    enable_storyboard: bool = Field(True, description="是否生成分镜")
    output_dir: Optional[str] = Field(None, description="输出目录（可选）")


class NovelAnalyzeResponse(BaseModel):
    """分析响应"""
    success: bool
    message: str
    task_id: Optional[str] = None


class NovelAnalysisResultResponse(BaseModel):
    """分析结果响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


# ============================================================================
# 后台任务执行函数
# ============================================================================

async def _run_analysis_task(
    task_id: str,
    content: Optional[str] = None,
    file_path: Optional[str] = None,
    enable_storyboard: bool = True,
    output_dir: Optional[str] = None,
):
    """
    后台执行小说分析任务
    
    支持流式输出进度和日志到 SSE 订阅者
    """
    manager = get_task_manager()
    
    try:
        manager.start_task(task_id)
        manager.update_progress(task_id, 0, "初始化分析器...")
        
        # 创建回调函数
        callbacks = create_orchestrator_callbacks(task_id)
        
        # 导入分析器
        from agents.novel_analyzer import NovelAnalyzerOrchestrator
        
        # 创建编排器
        orchestrator = NovelAnalyzerOrchestrator(
            verbose=True,
            enable_storyboard=enable_storyboard,
            output_dir=output_dir,
            auto_save=True,
            streaming=True,  # 启用流式输出
            on_progress=callbacks["on_progress"],
            on_log=callbacks["on_log"],
            on_token=callbacks["on_token"],
        )
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            logger.info(f"[Task {task_id}] 任务被取消（初始化后）")
            return
        
        # 执行分析（在线程中运行以避免阻塞事件循环）
        def run_analysis():
            if file_path:
                return orchestrator.analyze_file(file_path)
            else:
                return orchestrator.analyze_content(content)
        
        result = await asyncio.to_thread(run_analysis)
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            logger.info(f"[Task {task_id}] 任务被取消（分析后）")
            return
        
        # 完成任务
        if result.get("success"):
            manager.complete_task(task_id, result=result)
            logger.info(f"[Task {task_id}] 分析完成")
        else:
            error_msg = result.get("error", "分析失败")
            manager.fail_task(task_id, error=error_msg)
            logger.error(f"[Task {task_id}] 分析失败: {error_msg}")
            
    except asyncio.CancelledError:
        logger.info(f"[Task {task_id}] 任务被取消（CancelledError）")
        manager.cancel_task(task_id)
    except Exception as e:
        error_msg = str(e)
        logger.error(f"[Task {task_id}] 未预期的异常: {error_msg}\n{traceback.format_exc()}")
        manager.fail_task(task_id, error=error_msg)


# ============================================================================
# API 端点
# ============================================================================

@router.post("/run", response_model=NovelAnalyzeResponse, summary="提交小说分析任务")
async def run_novel_analysis(
    request: NovelAnalyzeRequest,
    background_tasks: BackgroundTasks
):
    """
    提交小说分析任务
    
    分析流程包括：
    - Phase 1: 并行分析（梗概 + 风格）
    - Phase 2: 实体提取（角色 + 场景）
    - Phase 3: 结果聚合
    - Phase 4: 分镜生成（可选）
    
    返回 task_id，可通过以下接口获取进度和结果：
    - GET /api/tasks/{task_id}/stream - SSE 实时进度流（包含进度、日志、流式输出）
    - GET /api/novel-analyzer/{task_id}/result - 获取最终分析结果
    
    **请求参数：**
    - content: 小说文本内容（与 file_path 二选一）
    - file_path: 小说文件路径（与 content 二选一）
    - enable_storyboard: 是否生成分镜（默认 True）
    - output_dir: 输出目录（可选）
    """
    # 验证输入
    if not request.content and not request.file_path:
        raise HTTPException(
            status_code=400,
            detail="请提供 content 或 file_path"
        )
    
    if request.file_path:
        file_path = Path(request.file_path)
        if not file_path.exists():
            raise HTTPException(
                status_code=400,
                detail=f"文件不存在: {request.file_path}"
            )
    
    # 获取当前项目路径（用于任务关联）
    project_service = get_project_service()
    current_project = project_service.get_current_project()
    project_path = current_project["project_path"] if current_project else "standalone"
    
    # 创建任务
    manager = get_task_manager()
    task_id = manager.create_task(
        task_type=TaskType.NOVEL_ANALYSIS,
        project_path=project_path,
    )
    
    # 后台执行分析
    background_tasks.add_task(
        _run_analysis_task,
        task_id=task_id,
        content=request.content,
        file_path=request.file_path,
        enable_storyboard=request.enable_storyboard,
        output_dir=request.output_dir,
    )
    
    return NovelAnalyzeResponse(
        success=True,
        message="分析任务已创建，请订阅 /api/tasks/{task_id}/stream 获取实时进度",
        task_id=task_id
    )


@router.get("/{task_id}/result", response_model=NovelAnalysisResultResponse, summary="获取分析结果")
async def get_analysis_result(
    task_id: str = PathParam(..., description="任务ID")
):
    """
    获取小说分析结果
    
    返回完整的分析结果，包括：
    - synopsis: 故事梗概
    - highlights: 故事亮点
    - art_style: 美术风格
    - entities: 实体列表（角色 + 场景）
    - storyboard: 分镜数据（如果启用）
    - formatted_output: Markdown 格式报告
    - saved_files: 保存的文件路径
    
    **注意：** 只有任务状态为 completed 时才能获取结果
    """
    manager = get_task_manager()
    task = manager.get_task(task_id)
    
    if task is None:
        raise HTTPException(
            status_code=404,
            detail=f"任务不存在: {task_id}"
        )
    
    if task.status == TaskStatus.PENDING.value:
        raise HTTPException(
            status_code=400,
            detail="任务尚未开始"
        )
    
    if task.status == TaskStatus.RUNNING.value:
        raise HTTPException(
            status_code=400,
            detail=f"任务正在运行中，当前进度: {task.progress}%，步骤: {task.current_step}"
        )
    
    if task.status == TaskStatus.FAILED.value:
        raise HTTPException(
            status_code=400,
            detail=f"任务失败: {task.error}"
        )
    
    if task.status == TaskStatus.CANCELLED.value:
        raise HTTPException(
            status_code=400,
            detail="任务已被取消"
        )
    
    # 任务已完成
    return NovelAnalysisResultResponse(
        success=True,
        message="获取分析结果成功",
        data=task.result
    )


@router.get("/{task_id}/status", summary="获取分析任务状态")
async def get_analysis_status(
    task_id: str = PathParam(..., description="任务ID")
):
    """
    获取分析任务的当前状态
    
    返回任务的详细状态信息，包括：
    - status: 任务状态 (pending/running/completed/failed/cancelled)
    - progress: 进度百分比
    - current_step: 当前步骤描述
    - error: 错误信息（如果失败）
    """
    manager = get_task_manager()
    task = manager.get_task(task_id)
    
    if task is None:
        raise HTTPException(
            status_code=404,
            detail=f"任务不存在: {task_id}"
        )
    
    return {
        "success": True,
        "task_id": task_id,
        "status": task.status,
        "progress": task.progress,
        "current_step": task.current_step,
        "error": task.error,
        "created_at": task.created_at,
        "started_at": task.started_at,
        "completed_at": task.completed_at,
    }

