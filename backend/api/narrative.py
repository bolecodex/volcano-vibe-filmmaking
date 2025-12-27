"""
叙事结构分析 API

提供叙事结构的查询、分析和管理接口
"""
import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any

from fastapi import APIRouter, HTTPException, Query, BackgroundTasks

from ..models.schemas import (
    NarrativeStructureResponse,
    NarrativeActInfo,
    NarrativePlotPointInfo,
    NarrativeStorylineInfo,
    NarrativeCharacterArcInfo,
    NarrativeTimelineEventInfo,
    NarrativeConflictInfo,
    NarrativeRunResponse,
    NarrativeActsListResponse,
    NarrativeStorylinesResponse,
    NarrativePlotPointsListResponse,
    NarrativeCharacterArcsListResponse,
    NarrativeTimelineResponse,
    NarrativeConflictsListResponse,
    NarrativeSummaryResponse,
    TaskCreateResponse,
    TaskTypeEnum,
)
from ..services.project_service import get_project_service
from ..services.agent_runner import AgentRunner
from ..services.task_manager import get_task_manager, TaskType, create_progress_callback

router = APIRouter()


def _get_narrative_file_path() -> Path:
    """获取当前项目的 narrative_structure.json 文件路径"""
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    project_path = Path(current_project["project_path"])
    narrative_file = project_path / "phase1_analysis" / "narrative_structure.json"
    
    return narrative_file


def _load_narrative_data() -> dict:
    """加载叙事结构数据"""
    narrative_file = _get_narrative_file_path()
    
    if not narrative_file.exists():
        raise HTTPException(
            status_code=404,
            detail="叙事结构数据不存在，请先运行叙事分析"
        )
    
    try:
        with open(narrative_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"读取叙事结构数据失败: {str(e)}"
        )


def _save_narrative_data(data: dict):
    """保存叙事结构数据"""
    narrative_file = _get_narrative_file_path()
    
    try:
        # 更新修改时间
        data["updated_at"] = datetime.now().isoformat()
        
        with open(narrative_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"保存叙事结构数据失败: {str(e)}"
        )


# ============ 分析执行接口 ============

async def _run_narrative_extraction_task(task_id: str, project_path: str):
    """
    叙事分析任务执行函数（后台运行）
    """
    manager = get_task_manager()
    
    try:
        manager.start_task(task_id)
        
        # 创建 AgentRunner，使用进度回调
        runner = AgentRunner(
            project_path=project_path,
            llm_provider="openrouter",
            llm_model="deepseek/deepseek-chat",
            progress_callback=create_progress_callback(task_id)
        )
        
        # 运行叙事分析
        result = await runner.run_narrative_extraction()
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            return
        
        if not result.get("success"):
            manager.fail_task(task_id, result.get("error", "叙事分析失败"))
            return
        
        # 完成任务
        manager.complete_task(task_id, {
            "output_file": result.get("output_file"),
            "has_result": result.get("has_result"),
            "chapter_analyses_count": result.get("chapter_analyses_count"),
            "group_analyses_count": result.get("group_analyses_count")
        })
        
    except asyncio.CancelledError:
        manager.cancel_task(task_id)
    except Exception as e:
        manager.fail_task(task_id, str(e))


@router.post("/run", response_model=TaskCreateResponse, summary="运行叙事结构分析")
async def run_narrative_analysis(
    chapters_per_group: int = Query(10, ge=1, le=50, description="每组章节数")
):
    """
    运行叙事结构分析（异步任务）
    
    - **chapters_per_group**: 每组章节数（默认10）
    
    此操作会创建一个后台任务来分析小说的叙事结构，立即返回任务ID。
    
    分析内容包括：
    - 幕结构（三幕式）
    - 冲突列表
    - 情节节点
    - 故事线（主线和支线）
    - 人物弧光
    - 时间线
    
    使用方式：
    1. 调用此接口获取 task_id
    2. 通过 GET /api/tasks/{task_id}/stream 订阅 SSE 实时进度
    3. 或通过 GET /api/tasks/{task_id} 轮询任务状态
    """
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    project_path = current_project["project_path"]
    manager = get_task_manager()
    
    # 检查是否有同类型任务正在运行
    running_task = manager.get_running_task(project_path, TaskType.NARRATIVE_EXTRACTION)
    if running_task:
        raise HTTPException(
            status_code=409,
            detail=f"已有叙事分析任务正在运行: {running_task.task_id}"
        )
    
    # 创建任务
    task_id = manager.create_task(
        task_type=TaskType.NARRATIVE_EXTRACTION,
        project_path=project_path
    )
    
    # 在后台启动任务
    task = asyncio.create_task(
        _run_narrative_extraction_task(task_id, project_path)
    )
    manager.register_running_task(task_id, task)
    
    return TaskCreateResponse(
        success=True,
        message="叙事分析任务已创建，请通过任务ID获取进度",
        task_id=task_id,
        task_type=TaskTypeEnum.NARRATIVE_EXTRACTION.value
    )


@router.post("/run-sync", response_model=NarrativeRunResponse, summary="同步运行叙事分析")
async def run_narrative_analysis_sync(
    chapters_per_group: int = Query(10, ge=1, le=50, description="每组章节数")
):
    """
    同步运行叙事结构分析（阻塞式，用于测试或简单场景）
    
    注意：此接口会阻塞直到分析完成，可能需要较长时间。
    建议使用异步版本 POST /run
    """
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    project_path = current_project["project_path"]
    
    try:
        # 创建 AgentRunner
        runner = AgentRunner(
            project_path=project_path,
            llm_provider="openrouter",
            llm_model="deepseek/deepseek-chat"
        )
        
        # 运行叙事分析
        result = await runner.run_narrative_extraction()
        
        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=result.get("error", "叙事分析失败")
            )
        
        return NarrativeRunResponse(
            success=True,
            message="叙事结构分析完成",
            output_file=result.get("output_file")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"叙事分析失败: {str(e)}"
        )


# ============ 查询接口 ============

@router.get("", response_model=NarrativeStructureResponse, summary="获取叙事结构")
async def get_narrative_structure():
    """
    获取当前项目的完整叙事结构数据
    
    返回包括：
    - 幕结构
    - 冲突
    - 情节节点
    - 故事线
    - 人物弧光
    - 时间线
    - 视角结构
    """
    data = _load_narrative_data()
    
    return NarrativeStructureResponse(
        success=True,
        message="获取叙事结构成功",
        data=data
    )


@router.get("/summary", response_model=NarrativeSummaryResponse, summary="获取叙事摘要")
async def get_narrative_summary():
    """
    获取叙事结构摘要
    
    返回高层次的结构摘要信息
    """
    data = _load_narrative_data()
    
    # 构建摘要
    summary = {
        "total_chapters_analyzed": data.get("total_chapters_analyzed", 0),
        "acts_count": len(data.get("acts", [])),
        "conflicts_count": len(data.get("conflicts", [])),
        "plot_points_count": len(data.get("plot_points", [])),
        "storylines_count": 1 + len(data.get("sub_storylines", [])),  # 主线 + 支线
        "character_arcs_count": len(data.get("character_arcs", [])),
        "timeline_events_count": len(data.get("timeline", [])),
        "climax": data.get("climax", ""),
        "resolution": data.get("resolution", ""),
        "narrative_pace": data.get("narrative_pace", ""),
        "pov_structure": data.get("pov_structure", ""),
        "analysis_notes": data.get("analysis_notes", [])
    }
    
    return NarrativeSummaryResponse(
        success=True,
        message="获取叙事摘要成功",
        summary=summary
    )


@router.get("/acts", response_model=NarrativeActsListResponse, summary="获取幕结构")
async def get_acts():
    """
    获取叙事幕结构（三幕式）
    
    每一幕包含：
    - 幕号和类型
    - 起止章节
    - 摘要
    - 关键事件
    """
    data = _load_narrative_data()
    
    acts = []
    for act in data.get("acts", []):
        acts.append(NarrativeActInfo(
            act_number=act.get("act_number", 0),
            act_type=act.get("act_type", ""),
            start_chapter=act.get("start_chapter", 0),
            end_chapter=act.get("end_chapter", 0),
            summary=act.get("summary", ""),
            key_events=act.get("key_events", [])
        ))
    
    return NarrativeActsListResponse(
        success=True,
        message="获取幕结构成功",
        total_count=len(acts),
        acts=acts
    )


@router.get("/conflicts", response_model=NarrativeConflictsListResponse, summary="获取冲突列表")
async def get_conflicts():
    """
    获取叙事冲突列表
    
    包括各种类型的冲突：
    - 人物冲突
    - 内心冲突
    - 外部冲突
    """
    data = _load_narrative_data()
    
    conflicts = []
    for conflict in data.get("conflicts", []):
        conflicts.append(NarrativeConflictInfo(
            conflict_type=conflict.get("conflict_type", ""),
            description=conflict.get("description", ""),
            parties=conflict.get("parties", []),
            start_chapter=conflict.get("start_chapter"),
            end_chapter=conflict.get("end_chapter"),
            resolution=conflict.get("resolution"),
            intensity=conflict.get("intensity", 3)
        ))
    
    return NarrativeConflictsListResponse(
        success=True,
        message="获取冲突列表成功",
        total_count=len(conflicts),
        conflicts=conflicts
    )


@router.get("/plot-points", response_model=NarrativePlotPointsListResponse, summary="获取情节节点")
async def get_plot_points():
    """
    获取叙事情节节点
    
    包括：
    - 激励事件
    - 第一情节点
    - 中点
    - 高潮
    - 结局等
    """
    data = _load_narrative_data()
    
    plot_points = []
    for pp in data.get("plot_points", []):
        plot_points.append(NarrativePlotPointInfo(
            point_type=pp.get("point_type", ""),
            chapter=pp.get("chapter", 0),
            description=pp.get("description", ""),
            impact=pp.get("impact", ""),
            characters_involved=pp.get("characters_involved", [])
        ))
    
    return NarrativePlotPointsListResponse(
        success=True,
        message="获取情节节点成功",
        total_count=len(plot_points),
        plot_points=plot_points
    )


@router.get("/storylines", response_model=NarrativeStorylinesResponse, summary="获取故事线")
async def get_storylines():
    """
    获取故事线（主线和支线）
    
    每条故事线包含：
    - 名称和类型
    - 描述
    - 主要人物
    - 起止章节
    - 关键事件
    """
    data = _load_narrative_data()
    
    main_storyline = None
    if data.get("main_storyline"):
        ms = data["main_storyline"]
        main_storyline = NarrativeStorylineInfo(
            name=ms.get("name", ""),
            storyline_type=ms.get("storyline_type", "main"),
            description=ms.get("description", ""),
            main_characters=ms.get("main_characters", []),
            start_chapter=ms.get("start_chapter"),
            end_chapter=ms.get("end_chapter"),
            key_events=ms.get("key_events", []),
            is_resolved=ms.get("is_resolved", False)
        )
    
    sub_storylines = []
    for sl in data.get("sub_storylines", []):
        sub_storylines.append(NarrativeStorylineInfo(
            name=sl.get("name", ""),
            storyline_type=sl.get("storyline_type", ""),
            description=sl.get("description", ""),
            main_characters=sl.get("main_characters", []),
            start_chapter=sl.get("start_chapter"),
            end_chapter=sl.get("end_chapter"),
            key_events=sl.get("key_events", []),
            is_resolved=sl.get("is_resolved", False)
        ))
    
    return NarrativeStorylinesResponse(
        success=True,
        message="获取故事线成功",
        main_storyline=main_storyline,
        sub_storylines=sub_storylines,
        total_count=1 + len(sub_storylines) if main_storyline else len(sub_storylines)
    )


@router.get("/character-arcs", response_model=NarrativeCharacterArcsListResponse, summary="获取人物弧光")
async def get_character_arcs():
    """
    获取人物弧光（角色发展轨迹）
    
    每个人物弧光包含：
    - 角色名称
    - 弧光类型
    - 起始状态
    - 结束状态
    - 转折点
    """
    data = _load_narrative_data()
    
    character_arcs = []
    for ca in data.get("character_arcs", []):
        character_arcs.append(NarrativeCharacterArcInfo(
            character_name=ca.get("character_name", ""),
            arc_type=ca.get("arc_type", ""),
            start_state=ca.get("start_state", ""),
            end_state=ca.get("end_state", ""),
            turning_points=ca.get("turning_points", []),
            growth_description=ca.get("growth_description", "")
        ))
    
    return NarrativeCharacterArcsListResponse(
        success=True,
        message="获取人物弧光成功",
        total_count=len(character_arcs),
        character_arcs=character_arcs
    )


@router.get("/timeline", response_model=NarrativeTimelineResponse, summary="获取时间线")
async def get_timeline():
    """
    获取叙事时间线
    
    包含故事中的重要时间节点和事件顺序
    """
    data = _load_narrative_data()
    
    timeline = []
    for te in data.get("timeline", []):
        timeline.append(NarrativeTimelineEventInfo(
            event_name=te.get("event_name", ""),
            time_description=te.get("time_description", ""),
            chapter=te.get("chapter"),
            duration=te.get("duration"),
            is_flashback=te.get("is_flashback", False),
            related_events=te.get("related_events", [])
        ))
    
    return NarrativeTimelineResponse(
        success=True,
        message="获取时间线成功",
        total_count=len(timeline),
        timeline=timeline
    )


@router.get("/status", summary="获取叙事分析状态")
async def get_narrative_status():
    """
    获取叙事分析的状态
    
    返回是否已完成分析、分析时间等信息
    """
    narrative_file = _get_narrative_file_path()
    
    if not narrative_file.exists():
        return {
            "success": True,
            "exists": False,
            "message": "叙事结构尚未分析"
        }
    
    try:
        with open(narrative_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        return {
            "success": True,
            "exists": True,
            "message": "叙事结构已分析",
            "total_chapters_analyzed": data.get("total_chapters_analyzed", 0),
            "acts_count": len(data.get("acts", [])),
            "storylines_count": 1 + len(data.get("sub_storylines", [])),
            "updated_at": data.get("updated_at"),
            "created_at": data.get("created_at")
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取分析状态失败: {str(e)}"
        )

