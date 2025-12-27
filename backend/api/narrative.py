"""
叙事结构分析 API

提供叙事结构的查询、分析和管理接口

重构说明：
    所有叙事结构的查询和修改操作统一通过 NarrativeExtractor 进行，
    确保与 Agent 工具层保持一致的数据处理逻辑。
"""
import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, Tuple

from fastapi import APIRouter, HTTPException, Query, BackgroundTasks, Body
from pydantic import BaseModel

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

# 添加父目录到路径以导入 agents
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core.state import OutputManager, ArtifactType
from agents.narrative_agent import NarrativeExtractor

router = APIRouter()


# ============ 请求模型 ============

class ChapterAnalysisUpdate(BaseModel):
    """章节分析更新请求"""
    summary: Optional[str] = None
    emotional_tone: Optional[str] = None
    tension_level: Optional[int] = None
    key_events: Optional[list] = None
    location: Optional[str] = None
    cliffhanger: Optional[bool] = None


class GroupAnalysisUpdate(BaseModel):
    """分组分析更新请求"""
    group_summary: Optional[str] = None
    local_act_guess: Optional[str] = None


class ActUpdate(BaseModel):
    """幕结构更新请求"""
    summary: Optional[str] = None
    start_chapter: Optional[int] = None
    end_chapter: Optional[int] = None
    key_events: Optional[list] = None


class StorylineUpdate(BaseModel):
    """故事线更新请求"""
    description: Optional[str] = None
    main_characters: Optional[list] = None
    key_events: Optional[list] = None
    is_resolved: Optional[bool] = None


class PlotPointUpdate(BaseModel):
    """情节节点更新请求"""
    description: Optional[str] = None
    impact: Optional[str] = None
    characters_involved: Optional[list] = None


class CharacterArcUpdate(BaseModel):
    """人物弧光更新请求"""
    initial_state: Optional[str] = None
    final_state: Optional[str] = None
    transformation_points: Optional[list] = None


# ============ 辅助函数 ============

def _get_project_path() -> Path:
    """获取当前项目路径"""
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    return Path(current_project["project_path"])


def _get_narrative_file_path() -> Path:
    """获取当前项目的 plot_structure.json 文件路径（叙事分析结果）"""
    project_path = _get_project_path()
    # 统一使用 plot_structure.json，与 NarrativeExtractor.save_results() 保持一致
    narrative_file = project_path / "phase1_analysis" / "plot_structure.json"
    return narrative_file


def _get_narrative_extractor() -> Tuple[NarrativeExtractor, dict]:
    """
    获取 NarrativeExtractor 实例并加载已有数据
    
    统一通过 NarrativeExtractor 的方法加载数据，保持与 Agent 工具层一致。
    
    Returns:
        (extractor, raw_data): 提取器实例和原始JSON数据
    """
    project_path = _get_project_path()
    # 统一使用 plot_structure.json，与 NarrativeExtractor.save_results() 保持一致
    narrative_file = project_path / "phase1_analysis" / "plot_structure.json"
    
    if not narrative_file.exists():
        raise HTTPException(
            status_code=404,
            detail="叙事结构数据不存在，请先运行叙事分析"
        )
    
    # 创建 OutputManager 和 Extractor
    output_manager = OutputManager(str(project_path))
    extractor = NarrativeExtractor(output_manager=output_manager)
    
    # 通过 extractor 的 load_from_file 方法加载数据，保持一致性
    try:
        result = extractor.load_from_file()
        
        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=f"加载叙事数据失败: {result.get('error')}"
            )
        
        # 同时读取原始 JSON 数据
        with open(narrative_file, 'r', encoding='utf-8') as f:
            raw_data = json.load(f)
        
        return extractor, raw_data
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"读取叙事数据失败: {str(e)}"
        )


def _load_narrative_data() -> dict:
    """加载叙事结构数据（兼容旧代码）"""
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
    """保存叙事结构数据（兼容旧代码）"""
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

def _run_narrative_extraction_sync(task_id: str, project_path: str) -> dict:
    """
    叙事分析同步执行函数（在线程池中运行）
    """
    import asyncio
    
    manager = get_task_manager()
    manager.start_task(task_id)
    
    # 创建 AgentRunner，使用进度回调
    runner = AgentRunner(
        project_path=project_path,
        llm_provider="openrouter",
        llm_model="deepseek/deepseek-chat",
        progress_callback=create_progress_callback(task_id)
    )
    
    # 运行叙事分析（同步调用异步函数）
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        result = loop.run_until_complete(runner.run_narrative_extraction())
    finally:
        loop.close()
    
    return result


async def _run_narrative_extraction_task(task_id: str, project_path: str):
    """
    叙事分析任务执行函数（后台运行，使用线程池避免阻塞）
    """
    manager = get_task_manager()
    
    try:
        # 在线程池中执行耗时操作，不阻塞事件循环
        result = await asyncio.to_thread(
            _run_narrative_extraction_sync,
            task_id,
            project_path
        )
        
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


# ============ 查询接口（统一调用 Extractor）============

@router.get("", response_model=NarrativeStructureResponse, summary="获取叙事结构")
async def get_narrative_structure():
    """
    获取当前项目的完整叙事结构数据（统一调用 NarrativeExtractor）
    
    返回包括：
    - 幕结构
    - 冲突
    - 情节节点
    - 故事线
    - 人物弧光
    - 时间线
    - 视角结构
    """
    try:
        extractor, raw_data = _get_narrative_extractor()
        
        # 获取叙事结构
        result = extractor.get_narrative_structure_data()
        
        if result.get("success"):
            return NarrativeStructureResponse(
                success=True,
                message="获取叙事结构成功",
                data=raw_data
            )
        else:
            # 如果 extractor 没有解析出结构，返回原始数据
            return NarrativeStructureResponse(
                success=True,
                message="获取叙事结构成功",
                data=raw_data
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取叙事结构失败: {str(e)}"
        )


@router.get("/summary", response_model=NarrativeSummaryResponse, summary="获取叙事摘要")
async def get_narrative_summary():
    """
    获取叙事结构摘要（统一调用 NarrativeExtractor）
    
    返回高层次的结构摘要信息
    """
    try:
        extractor, raw_data = _get_narrative_extractor()
        
        # 使用 extractor 获取摘要
        summary = extractor.get_summary()
        
        # 补充从原始数据获取的信息
        narrative_summary = summary.get("narrative", {})
        
        result_summary = {
            "total_chapters_analyzed": summary.get("chapter_count", raw_data.get("chapter_count", 0)),
            "acts_count": narrative_summary.get("acts_count", len(raw_data.get("narrative_structure", {}).get("acts", []))),
            "conflicts_count": narrative_summary.get("conflicts_count", len(raw_data.get("narrative_structure", {}).get("conflicts", []))),
            "plot_points_count": narrative_summary.get("plot_points_count", len(raw_data.get("narrative_structure", {}).get("plot_points", []))),
            "storylines_count": narrative_summary.get("storylines_count", 1 + len(raw_data.get("narrative_structure", {}).get("sub_storylines", []))),
            "character_arcs_count": narrative_summary.get("character_arcs_count", len(raw_data.get("narrative_structure", {}).get("character_arcs", []))),
            "timeline_events_count": narrative_summary.get("timeline_events_count", len(raw_data.get("narrative_structure", {}).get("timeline", []))),
            "climax": narrative_summary.get("climax", raw_data.get("narrative_structure", {}).get("climax", "")),
            "resolution": narrative_summary.get("resolution", raw_data.get("narrative_structure", {}).get("resolution", "")),
            "pov_structure": narrative_summary.get("pov_structure", raw_data.get("narrative_structure", {}).get("pov_structure", "")),
            "analysis_notes": raw_data.get("narrative_structure", {}).get("analysis_notes", [])
        }
        
        return NarrativeSummaryResponse(
            success=True,
            message="获取叙事摘要成功",
            summary=result_summary
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取叙事摘要失败: {str(e)}"
        )


@router.get("/acts", response_model=NarrativeActsListResponse, summary="获取幕结构")
async def get_acts():
    """
    获取叙事幕结构（统一调用 NarrativeExtractor）
    
    每一幕包含：
    - 幕号和类型
    - 起止章节
    - 摘要
    - 关键事件
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        result = extractor.get_acts()
        
        acts = []
        for act in result.get("acts", []):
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
            total_count=result.get("total", len(acts)),
            acts=acts
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取幕结构失败: {str(e)}"
        )


@router.get("/conflicts", response_model=NarrativeConflictsListResponse, summary="获取冲突列表")
async def get_conflicts():
    """
    获取叙事冲突列表（统一调用 NarrativeExtractor）
    
    包括各种类型的冲突：
    - 人物冲突
    - 内心冲突
    - 外部冲突
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        result = extractor.get_conflicts()
        
        conflicts = []
        for conflict in result.get("conflicts", []):
            conflicts.append(NarrativeConflictInfo(
                conflict_type=conflict.get("conflict_type", ""),
                description=conflict.get("description", ""),
                parties=conflict.get("parties", []),
                start_chapter=conflict.get("introduced_chapter"),
                end_chapter=conflict.get("resolved_chapter"),
                resolution=conflict.get("resolution"),
                intensity=conflict.get("intensity", 3)
            ))
        
        return NarrativeConflictsListResponse(
            success=True,
            message="获取冲突列表成功",
            total_count=result.get("total", len(conflicts)),
            conflicts=conflicts
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取冲突列表失败: {str(e)}"
        )


@router.get("/plot-points", response_model=NarrativePlotPointsListResponse, summary="获取情节节点")
async def get_plot_points():
    """
    获取叙事情节节点（统一调用 NarrativeExtractor）
    
    包括：
    - 激励事件
    - 第一情节点
    - 中点
    - 高潮
    - 结局等
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        result = extractor.get_plot_points()
        
        plot_points = []
        for pp in result.get("plot_points", []):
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
            total_count=result.get("total", len(plot_points)),
            plot_points=plot_points
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取情节节点失败: {str(e)}"
        )


@router.get("/storylines", response_model=NarrativeStorylinesResponse, summary="获取故事线")
async def get_storylines():
    """
    获取故事线（主线和支线）（统一调用 NarrativeExtractor）
    
    每条故事线包含：
    - 名称和类型
    - 描述
    - 主要人物
    - 起止章节
    - 关键事件
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        result = extractor.get_storylines()
        
        main_storyline = None
        if result.get("main_storyline"):
            ms = result["main_storyline"]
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
        for sl in result.get("sub_storylines", []):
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
            total_count=result.get("total", 1 + len(sub_storylines) if main_storyline else len(sub_storylines))
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取故事线失败: {str(e)}"
        )


@router.get("/character-arcs", response_model=NarrativeCharacterArcsListResponse, summary="获取人物弧光")
async def get_character_arcs():
    """
    获取人物弧光（角色发展轨迹）（统一调用 NarrativeExtractor）
    
    每个人物弧光包含：
    - 角色名称
    - 弧光类型
    - 起始状态
    - 结束状态
    - 转折点
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        result = extractor.get_character_arcs()
        
        character_arcs = []
        for ca in result.get("character_arcs", []):
            character_arcs.append(NarrativeCharacterArcInfo(
                character_name=ca.get("character_name", ""),
                arc_type=ca.get("arc_type", ""),
                start_state=ca.get("initial_state", ""),
                end_state=ca.get("final_state", ""),
                turning_points=ca.get("transformation_points", []),
                growth_description=ca.get("growth_description", ""),
                catalyst_events=ca.get("catalyst_events", [])
            ))
        
        return NarrativeCharacterArcsListResponse(
            success=True,
            message="获取人物弧光成功",
            total_count=result.get("total", len(character_arcs)),
            character_arcs=character_arcs
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取人物弧光失败: {str(e)}"
        )


@router.get("/timeline", response_model=NarrativeTimelineResponse, summary="获取时间线")
async def get_timeline():
    """
    获取叙事时间线（统一调用 NarrativeExtractor）
    
    包含故事中的重要时间节点和事件顺序
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        result = extractor.get_timeline()
        
        timeline = []
        for te in result.get("timeline", []):
            timeline.append(NarrativeTimelineEventInfo(
                event_name=te.get("event_name") or "",
                time_description=te.get("time_marker") or "",
                chapter=te.get("chapter"),
                duration=te.get("duration"),
                is_flashback=te.get("is_flashback", False),
                related_events=te.get("related_storylines") or [],
                related_characters=te.get("related_characters") or [],
                importance=te.get("importance") or 5
            ))
        
        return NarrativeTimelineResponse(
            success=True,
            message="获取时间线成功",
            total_count=result.get("total", len(timeline)),
            timeline=timeline
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取时间线失败: {str(e)}"
        )


@router.get("/status", summary="获取叙事分析状态")
async def get_narrative_status():
    """
    获取叙事分析的状态（统一调用 NarrativeExtractor）
    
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
        extractor, raw_data = _get_narrative_extractor()
        
        # 使用 extractor 获取摘要
        summary = extractor.get_summary()
        
        return {
            "success": True,
            "exists": True,
            "message": "叙事结构已分析",
            "chapter_analyses_count": summary.get("processed_chapters", len(raw_data.get("chapter_analyses", []))),
            "group_analyses_count": summary.get("processed_groups", len(raw_data.get("group_analyses", []))),
            "has_narrative_structure": summary.get("has_result", raw_data.get("narrative_structure") is not None),
            "total_chapters_analyzed": summary.get("chapter_count", raw_data.get("chapter_count", 0)),
            "updated_at": raw_data.get("updated_at"),
            "created_at": raw_data.get("created_at")
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取分析状态失败: {str(e)}"
        )


# ============ 章节分析管理接口 ============

@router.get("/chapter-analyses", summary="获取章节分析列表")
async def list_chapter_analyses():
    """
    获取所有章节分析的摘要列表（统一调用 NarrativeExtractor）
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        result = extractor.list_chapter_analyses()
        
        return {
            "success": True,
            "message": f"共 {result.get('total', 0)} 个章节分析",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取章节分析列表失败: {str(e)}"
        )


@router.get("/chapter-analyses/{chapter_id}", summary="获取章节分析详情")
async def get_chapter_analysis_detail(chapter_id: int):
    """
    获取单个章节的详细分析（统一调用 NarrativeExtractor）
    
    - **chapter_id**: 章节编号
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        result = extractor.get_chapter_analysis_detail(chapter_id)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"未找到章节 {chapter_id} 的分析")
            )
        
        return {
            "success": True,
            "message": f"获取章节 {chapter_id} 分析成功",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取章节分析失败: {str(e)}"
        )


@router.put("/chapter-analyses/{chapter_id}", summary="更新章节分析")
async def update_chapter_analysis(
    chapter_id: int,
    update_data: ChapterAnalysisUpdate
):
    """
    更新章节分析（统一调用 NarrativeExtractor）
    
    - **chapter_id**: 章节编号
    - **update_data**: 要更新的字段
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        # 构建更新数据
        update_dict = update_data.model_dump(exclude_none=True)
        
        result = extractor.update_chapter_analysis(chapter_id, update_dict)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"更新章节 {chapter_id} 分析失败")
            )
        
        # 保存更新后的数据
        extractor.save_results()
        
        return {
            "success": True,
            "message": f"章节 {chapter_id} 分析更新成功",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新章节分析失败: {str(e)}"
        )


@router.delete("/chapter-analyses/{chapter_id}", summary="删除章节分析")
async def delete_chapter_analysis(chapter_id: int):
    """
    删除章节分析（统一调用 NarrativeExtractor）
    
    - **chapter_id**: 章节编号
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        result = extractor.delete_chapter_analysis(chapter_id)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"删除章节 {chapter_id} 分析失败")
            )
        
        # 保存更新后的数据
        extractor.save_results()
        
        return {
            "success": True,
            "message": f"章节 {chapter_id} 分析已删除",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除章节分析失败: {str(e)}"
        )


# ============ 分组分析管理接口 ============

@router.get("/group-analyses", summary="获取分组分析列表")
async def list_group_analyses():
    """
    获取所有分组分析的摘要列表（统一调用 NarrativeExtractor）
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        result = extractor.list_group_analyses()
        
        return {
            "success": True,
            "message": f"共 {result.get('total', 0)} 个分组分析",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取分组分析列表失败: {str(e)}"
        )


@router.get("/group-analyses/{group_id}", summary="获取分组分析详情")
async def get_group_analysis_detail(group_id: int):
    """
    获取单个分组的详细分析（统一调用 NarrativeExtractor）
    
    - **group_id**: 分组编号
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        result = extractor.get_group_analysis_detail(group_id)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"未找到分组 {group_id} 的分析")
            )
        
        return {
            "success": True,
            "message": f"获取分组 {group_id} 分析成功",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取分组分析失败: {str(e)}"
        )


@router.put("/group-analyses/{group_id}", summary="更新分组分析")
async def update_group_analysis(
    group_id: int,
    update_data: GroupAnalysisUpdate
):
    """
    更新分组分析（统一调用 NarrativeExtractor）
    
    - **group_id**: 分组编号
    - **update_data**: 要更新的字段
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        # 构建更新数据
        update_dict = update_data.model_dump(exclude_none=True)
        
        result = extractor.update_group_analysis(group_id, update_dict)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"更新分组 {group_id} 分析失败")
            )
        
        # 保存更新后的数据
        extractor.save_results()
        
        return {
            "success": True,
            "message": f"分组 {group_id} 分析更新成功",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新分组分析失败: {str(e)}"
        )


@router.delete("/group-analyses/{group_id}", summary="删除分组分析")
async def delete_group_analysis(group_id: int):
    """
    删除分组分析（统一调用 NarrativeExtractor）
    
    - **group_id**: 分组编号
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        result = extractor.delete_group_analysis(group_id)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"删除分组 {group_id} 分析失败")
            )
        
        # 保存更新后的数据
        extractor.save_results()
        
        return {
            "success": True,
            "message": f"分组 {group_id} 分析已删除",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除分组分析失败: {str(e)}"
        )


# ============ 幕结构管理接口 ============

@router.put("/acts/{act_number}", summary="更新幕结构")
async def update_act(
    act_number: int,
    update_data: ActUpdate
):
    """
    更新幕结构（统一调用 NarrativeExtractor）
    
    - **act_number**: 幕编号
    - **update_data**: 要更新的字段
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        # 构建更新数据
        update_dict = update_data.model_dump(exclude_none=True)
        
        result = extractor.update_act(act_number, update_dict)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"更新幕 {act_number} 失败")
            )
        
        # 保存更新后的数据
        extractor.save_results()
        
        return {
            "success": True,
            "message": f"幕 {act_number} 更新成功",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新幕结构失败: {str(e)}"
        )


# ============ 故事线管理接口 ============

@router.put("/storylines/main", summary="更新主线")
async def update_main_storyline(update_data: StorylineUpdate):
    """
    更新主线故事（统一调用 NarrativeExtractor）
    
    - **update_data**: 要更新的字段
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        # 构建更新数据
        update_dict = update_data.model_dump(exclude_none=True)
        
        result = extractor.update_storyline("", update_dict, is_main=True)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", "更新主线失败")
            )
        
        # 保存更新后的数据
        extractor.save_results()
        
        return {
            "success": True,
            "message": "主线更新成功",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新主线失败: {str(e)}"
        )


@router.put("/storylines/{storyline_name}", summary="更新支线")
async def update_sub_storyline(
    storyline_name: str,
    update_data: StorylineUpdate
):
    """
    更新支线故事（统一调用 NarrativeExtractor）
    
    - **storyline_name**: 故事线名称
    - **update_data**: 要更新的字段
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        # 构建更新数据
        update_dict = update_data.model_dump(exclude_none=True)
        
        result = extractor.update_storyline(storyline_name, update_dict, is_main=False)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"更新支线 '{storyline_name}' 失败")
            )
        
        # 保存更新后的数据
        extractor.save_results()
        
        return {
            "success": True,
            "message": f"支线 '{storyline_name}' 更新成功",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新支线失败: {str(e)}"
        )


# ============ 情节节点管理接口 ============

@router.put("/plot-points/{index}", summary="更新情节节点")
async def update_plot_point(
    index: int,
    update_data: PlotPointUpdate
):
    """
    更新情节节点（统一调用 NarrativeExtractor）
    
    - **index**: 节点索引
    - **update_data**: 要更新的字段
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        # 构建更新数据
        update_dict = update_data.model_dump(exclude_none=True)
        
        result = extractor.update_plot_point(index, update_dict)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"更新情节节点 {index} 失败")
            )
        
        # 保存更新后的数据
        extractor.save_results()
        
        return {
            "success": True,
            "message": f"情节节点 {index} 更新成功",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新情节节点失败: {str(e)}"
        )


# ============ 人物弧光管理接口 ============

@router.put("/character-arcs/{character_name}", summary="更新人物弧光")
async def update_character_arc(
    character_name: str,
    update_data: CharacterArcUpdate
):
    """
    更新人物弧光（统一调用 NarrativeExtractor）
    
    - **character_name**: 角色名称
    - **update_data**: 要更新的字段
    """
    try:
        extractor, _ = _get_narrative_extractor()
        
        # 构建更新数据
        update_dict = update_data.model_dump(exclude_none=True)
        
        result = extractor.update_character_arc(character_name, update_dict)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"更新角色 '{character_name}' 弧光失败")
            )
        
        # 保存更新后的数据
        extractor.save_results()
        
        return {
            "success": True,
            "message": f"角色 '{character_name}' 弧光更新成功",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新人物弧光失败: {str(e)}"
        )
