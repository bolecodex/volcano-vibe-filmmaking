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
import os
import traceback
from pathlib import Path
from typing import Optional, Dict, Any, List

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


class CheckpointListResponse(BaseModel):
    """检查点列表响应"""
    success: bool
    message: str
    data: list = []
    total: int = 0


class CheckpointDetailResponse(BaseModel):
    """检查点详情响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


class CheckpointResumeRequest(BaseModel):
    """恢复检查点请求"""
    execution_id: str = Field(..., description="执行ID")
    content: Optional[str] = Field(None, description="小说内容（如果源文件不可用）")


class CheckpointCleanupRequest(BaseModel):
    """清理检查点请求"""
    older_than_days: int = Field(7, description="清理多少天前的记录", ge=1)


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
            on_phase_start=callbacks["on_phase_start"],
            on_phase_complete=callbacks["on_phase_complete"],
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


# ============================================================================
# 检查点管理 API（执行记录与中断恢复）
# ============================================================================

def _get_checkpoint_orchestrator(checkpoint_dir: Optional[str] = None):
    """获取用于检查点管理的 Orchestrator 实例"""
    from agents.novel_analyzer import NovelAnalyzerOrchestrator
    
    return NovelAnalyzerOrchestrator(
        verbose=False,
        enable_checkpoint=True,
        auto_resume=False,  # 管理接口不自动恢复
        checkpoint_dir=checkpoint_dir,
    )


def _find_cover_image(execution_id: str) -> Optional[str]:
    """
    根据 execution_id 查找项目封面图片
    
    查找顺序：shot_images > character_images > scene_images
    返回最新修改的图片的本地路径
    
    Args:
        execution_id: 执行记录 UUID
        
    Returns:
        封面图片的本地路径，如果没有找到则返回 None
    """
    try:
        # 通过数据库查找 analysis_db_id
        from backend.models.analysis_db import NovelAnalysis, get_database
        
        db = get_database()
        session = db.get_session()
        
        try:
            analysis = session.query(NovelAnalysis).filter(
                NovelAnalysis.analysis_id == execution_id
            ).first()
            
            if not analysis:
                return None
            
            analysis_db_id = analysis.id
        finally:
            session.close()
        
        # 图片目录基础路径
        output_base = Path(__file__).parent.parent.parent / "output"
        
        # 按优先级查找图片目录
        image_dirs = [
            output_base / "shot_images" / str(analysis_db_id),
            output_base / "character_images" / str(analysis_db_id),
            output_base / "scene_images" / str(analysis_db_id),
        ]
        
        latest_image: Optional[Path] = None
        latest_mtime: float = 0
        
        for image_dir in image_dirs:
            if not image_dir.exists():
                continue
            
            # 遍历目录中的所有图片文件
            for img_file in image_dir.glob("*.png"):
                try:
                    mtime = img_file.stat().st_mtime
                    if mtime > latest_mtime:
                        latest_mtime = mtime
                        latest_image = img_file
                except Exception:
                    continue
            
            # 也检查 jpg/jpeg 格式
            for img_file in image_dir.glob("*.jpg"):
                try:
                    mtime = img_file.stat().st_mtime
                    if mtime > latest_mtime:
                        latest_mtime = mtime
                        latest_image = img_file
                except Exception:
                    continue
            
            for img_file in image_dir.glob("*.jpeg"):
                try:
                    mtime = img_file.stat().st_mtime
                    if mtime > latest_mtime:
                        latest_mtime = mtime
                        latest_image = img_file
                except Exception:
                    continue
        
        if latest_image:
            return str(latest_image)
        
        return None
        
    except Exception as e:
        logger.warning(f"查找封面图片失败 (execution_id={execution_id}): {e}")
        return None


def _get_analysis_phases(analysis) -> tuple:
    """
    根据数据库中的关联数据判断分析的阶段状态
    
    Returns:
        (current_phase, completed_phases) 元组
    """
    completed_phases = []
    
    # Phase 1: 检查 synopsis 和 art_style
    has_synopsis = analysis.synopsis is not None
    has_art_style = analysis.art_style is not None
    if has_synopsis or has_art_style:
        completed_phases.append("phase1")
    
    # Phase 2: 检查 characters 和 scenes
    has_characters = len(analysis.characters) > 0 if analysis.characters else False
    has_scenes = len(analysis.scenes) > 0 if analysis.scenes else False
    if has_characters or has_scenes:
        completed_phases.append("phase2")
    
    # Phase 4: 检查 storyboard_scenes
    has_storyboard = len(analysis.storyboard_scenes) > 0 if analysis.storyboard_scenes else False
    if has_storyboard:
        completed_phases.append("phase4")
    
    # 判断 current_phase
    if analysis.import_status == "completed":
        current_phase = "completed"
    elif analysis.import_status == "failed":
        current_phase = "failed"
    elif has_storyboard:
        current_phase = "completed"
    elif has_characters or has_scenes:
        current_phase = "phase4"
    elif has_synopsis or has_art_style:
        current_phase = "phase2"
    else:
        current_phase = "phase1"
    
    return current_phase, completed_phases


def _analysis_to_checkpoint_dict(analysis) -> Dict[str, Any]:
    """
    将数据库分析记录转换为检查点字典格式（兼容旧 JSON 格式）
    """
    current_phase, completed_phases = _get_analysis_phases(analysis)
    
    # 获取故事标题和摘要
    story_title = None
    story_summary = None
    if analysis.synopsis:
        story_title = analysis.synopsis.title
        story_summary = analysis.synopsis.summary
    
    return {
        "execution_id": analysis.analysis_id,
        "source_file": analysis.source_file,
        "current_phase": current_phase,
        "completed_phases": completed_phases,
        "is_completed": analysis.import_status == "completed",
        "created_at": analysis.created_at.isoformat() + "Z" if analysis.created_at else None,
        "updated_at": analysis.updated_at.isoformat() + "Z" if analysis.updated_at else None,
        "story_title": story_title,
        "story_summary": story_summary,
        "task_output_dir": f"./output/novel_analysis/{analysis.analysis_id}",
    }


@router.get("/checkpoints/list", response_model=CheckpointListResponse, summary="列出所有执行记录")
async def list_checkpoints(
    include_completed: bool = Query(False, description="是否包含已完成的记录"),
    checkpoint_dir: Optional[str] = Query(None, description="检查点目录（可选，已废弃）"),
):
    """
    列出所有执行记录（从数据库读取）
    
    返回执行记录列表，包含：
    - execution_id: 执行ID
    - source_file: 源文件路径
    - current_phase: 当前阶段
    - completed_phases: 已完成的阶段
    - is_completed: 是否已完成
    - created_at: 创建时间
    - updated_at: 更新时间
    - story_title: 故事标题
    - story_summary: 故事摘要
    - cover_image: 封面图片（本地路径，最新生成的图片）
    
    **参数：**
    - include_completed: 是否包含已完成的记录（默认 False，只返回未完成的）
    """
    try:
        from backend.models.analysis_db import get_database, NovelAnalysis
        
        db = get_database()
        session = db.get_session()
        
        try:
            # 构建查询
            query = session.query(NovelAnalysis)
            
            if not include_completed:
                # 只返回未完成的（analyzing 状态）
                query = query.filter(NovelAnalysis.import_status != "completed")
            
            # 按创建时间倒序排列
            query = query.order_by(NovelAnalysis.created_at.desc())
            
            # 执行查询
            analyses = query.all()
            
            # 转换为检查点格式
            tasks = []
            for analysis in analyses:
                task = _analysis_to_checkpoint_dict(analysis)
                
                # 添加封面图片
                execution_id = task.get("execution_id")
                if execution_id:
                    cover_image = _find_cover_image(execution_id)
                    task["cover_image"] = cover_image
                else:
                    task["cover_image"] = None
                
                tasks.append(task)
            
            return CheckpointListResponse(
                success=True,
                message="获取执行记录成功",
                data=tasks,
                total=len(tasks)
            )
        finally:
            session.close()
            
    except Exception as e:
        logger.error(f"获取执行记录失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/checkpoints/{execution_id}", response_model=CheckpointDetailResponse, summary="获取执行记录详情")
async def get_checkpoint_detail(
    execution_id: str = PathParam(..., description="执行ID"),
    checkpoint_dir: Optional[str] = Query(None, description="检查点目录（可选）"),
):
    """
    获取指定执行记录的详情
    
    返回完整的检查点信息，包括各阶段的执行结果
    """
    try:
        from agents.novel_analyzer import CheckpointManager
        
        checkpoint_path = checkpoint_dir or "./output/novel_analysis/.checkpoints"
        manager = CheckpointManager(checkpoint_path)
        
        checkpoint = manager.load_checkpoint(execution_id)
        if not checkpoint:
            raise HTTPException(
                status_code=404,
                detail=f"执行记录不存在: {execution_id}"
            )
        
        return CheckpointDetailResponse(
            success=True,
            message="获取执行记录详情成功",
            data=checkpoint.to_dict()
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取执行记录详情失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/checkpoints/resume", response_model=NovelAnalyzeResponse, summary="恢复中断的执行")
async def resume_checkpoint(
    request: CheckpointResumeRequest,
    background_tasks: BackgroundTasks,
    checkpoint_dir: Optional[str] = Query(None, description="检查点目录（可选）"),
):
    """
    恢复中断的执行任务
    
    从指定的检查点恢复执行，跳过已完成的阶段
    
    **请求参数：**
    - execution_id: 要恢复的执行ID
    - content: 小说内容（如果源文件不可用时需要提供）
    
    **返回：**
    - task_id: 新创建的任务ID，可用于订阅进度
    """
    try:
        from agents.novel_analyzer import CheckpointManager
        
        checkpoint_path = checkpoint_dir or "./output/novel_analysis/.checkpoints"
        manager = CheckpointManager(checkpoint_path)
        
        # 检查检查点是否存在
        checkpoint = manager.load_checkpoint(request.execution_id)
        if not checkpoint:
            raise HTTPException(
                status_code=404,
                detail=f"执行记录不存在: {request.execution_id}"
            )
        
        if checkpoint.is_completed:
            raise HTTPException(
                status_code=400,
                detail="该任务已完成，无需恢复"
            )
        
        # 获取内容
        content = request.content
        if not content and checkpoint.source_file:
            try:
                content = Path(checkpoint.source_file).read_text(encoding="utf-8")
            except Exception as e:
                raise HTTPException(
                    status_code=400,
                    detail=f"无法读取源文件，请提供 content 参数: {str(e)}"
                )
        
        if not content:
            raise HTTPException(
                status_code=400,
                detail="需要提供 content 参数（源文件不可用）"
            )
        
        # 验证内容一致性
        content_hash = manager._compute_content_hash(content)
        if content_hash != checkpoint.content_hash:
            raise HTTPException(
                status_code=400,
                detail="内容已变更，无法恢复（内容 hash 不匹配）"
            )
        
        # 创建恢复任务
        task_manager = get_task_manager()
        task_id = task_manager.create_task(
            task_type=TaskType.NOVEL_ANALYSIS,
            project_path=checkpoint.source_file or "standalone",
        )
        
        # 后台执行恢复任务
        background_tasks.add_task(
            _run_resume_task,
            task_id=task_id,
            execution_id=request.execution_id,
            content=content,
            checkpoint_dir=checkpoint_path,
        )
        
        return NovelAnalyzeResponse(
            success=True,
            message=f"恢复任务已创建，从阶段 {checkpoint.current_phase} 继续执行",
            task_id=task_id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"恢复执行失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/checkpoints/{execution_id}", summary="删除执行记录")
async def delete_checkpoint(
    execution_id: str = PathParam(..., description="执行ID（analysis_id）"),
    checkpoint_dir: Optional[str] = Query(None, description="检查点目录（可选）"),
    delete_files: bool = Query(False, description="是否同时删除输出文件"),
):
    """
    删除指定的执行记录
    
    注意：execution_id 实际上是数据库中的 analysis_id
    """
    import shutil
    
    try:
        from backend.models.analysis_db import get_database, NovelAnalysis
        
        db = get_database()
        session = db.get_session()
        
        try:
            # 根据 analysis_id 查找记录
            analysis = session.query(NovelAnalysis).filter(
                NovelAnalysis.analysis_id == execution_id
            ).first()
            
            if not analysis:
                raise HTTPException(
                    status_code=404,
                    detail=f"执行记录不存在: {execution_id}"
                )
            
            analysis_db_id = analysis.id
            output_dir = Path(f"./output/novel_analysis/{execution_id}")
            
            # 删除数据库记录（会级联删除关联数据）
            session.delete(analysis)
            session.commit()
            
            # 可选：删除输出文件
            files_deleted = False
            if delete_files and output_dir.exists():
                try:
                    shutil.rmtree(output_dir)
                    files_deleted = True
                except Exception as e:
                    logger.warning(f"删除输出目录失败: {e}")
            
            # 尝试删除检查点文件（如果存在）
            checkpoint_deleted = False
            try:
                orchestrator = _get_checkpoint_orchestrator(checkpoint_dir)
                # 尝试用 analysis_id 删除（虽然可能不存在）
                orchestrator.delete_task(execution_id)
                checkpoint_deleted = True
            except Exception:
                pass  # 检查点文件可能不存在，忽略错误
            
            message = f"执行记录已删除: {execution_id}"
            if files_deleted:
                message += " (包含输出文件)"
            
            return {
                "success": True,
                "message": message
            }
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除执行记录失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/checkpoints/cleanup", summary="清理旧的执行记录")
async def cleanup_checkpoints(
    request: CheckpointCleanupRequest,
    checkpoint_dir: Optional[str] = Query(None, description="检查点目录（可选）"),
):
    """
    清理指定天数前已完成的执行记录
    
    **请求参数：**
    - older_than_days: 清理多少天前的记录（默认 7 天）
    """
    try:
        orchestrator = _get_checkpoint_orchestrator(checkpoint_dir)
        
        cleaned_count = orchestrator.cleanup_completed_tasks(request.older_than_days)
        
        return {
            "success": True,
            "message": f"已清理 {cleaned_count} 条执行记录",
            "cleaned_count": cleaned_count
        }
    except Exception as e:
        logger.error(f"清理执行记录失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# 恢复任务后台执行函数
# ============================================================================

async def _run_resume_task(
    task_id: str,
    execution_id: str,
    content: str,
    checkpoint_dir: str,
):
    """
    后台执行恢复任务
    """
    manager = get_task_manager()
    
    try:
        manager.start_task(task_id)
        manager.update_progress(task_id, 0, "正在恢复执行...")
        
        # 创建回调函数
        callbacks = create_orchestrator_callbacks(task_id)
        
        # 导入分析器
        from agents.novel_analyzer import NovelAnalyzerOrchestrator
        
        # 创建编排器
        orchestrator = NovelAnalyzerOrchestrator(
            verbose=True,
            enable_storyboard=True,
            auto_save=True,
            streaming=True,
            on_progress=callbacks["on_progress"],
            on_log=callbacks["on_log"],
            on_token=callbacks["on_token"],
            on_phase_start=callbacks["on_phase_start"],
            on_phase_complete=callbacks["on_phase_complete"],
            enable_checkpoint=True,
            auto_resume=False,
            checkpoint_dir=checkpoint_dir,
        )
        
        # 执行恢复
        def run_resume():
            return orchestrator.resume_task(execution_id, content)
        
        result = await asyncio.to_thread(run_resume)
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            logger.info(f"[Task {task_id}] 恢复任务被取消")
            return
        
        # 完成任务
        if result.get("success"):
            manager.complete_task(task_id, result=result)
            logger.info(f"[Task {task_id}] 恢复执行完成")
        else:
            error_msg = result.get("error", "恢复执行失败")
            manager.fail_task(task_id, error=error_msg)
            logger.error(f"[Task {task_id}] 恢复执行失败: {error_msg}")
            
    except asyncio.CancelledError:
        logger.info(f"[Task {task_id}] 恢复任务被取消（CancelledError）")
        manager.cancel_task(task_id)
    except Exception as e:
        error_msg = str(e)
        logger.error(f"[Task {task_id}] 恢复任务异常: {error_msg}\n{traceback.format_exc()}")
        manager.fail_task(task_id, error=error_msg)

