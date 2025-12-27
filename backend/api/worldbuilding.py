"""
世界观构建 API

提供世界观设定的查询、分析和管理接口

重构说明：
    所有世界观的增删改查操作统一通过 WorldbuildingExtractor 进行，
    确保与 Agent 工具层保持一致的数据处理逻辑。
"""
import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple

from fastapi import APIRouter, HTTPException, Query, Path as PathParam
from pydantic import BaseModel

from ..models.schemas import (
    WorldbuildingResponse,
    WorldbuildingRunResponse,
    WorldbuildingSummaryResponse,
    WorldbuildingEraInfo,
    WorldbuildingGeographyInfo,
    WorldbuildingSocietyInfo,
    WorldbuildingPowerSystemInfo,
    WorldbuildingFactionInfo,
    WorldbuildingLocationInfo,
    WorldbuildingArtifactInfo,
    WorldbuildingCreatureInfo,
    WorldbuildingVisualGuidelinesInfo,
    WorldbuildingLanguageTermsInfo,
    WorldbuildingFactionsListResponse,
    WorldbuildingLocationsListResponse,
    WorldbuildingArtifactsListResponse,
    WorldbuildingCreaturesListResponse,
    TaskCreateResponse,
    TaskTypeEnum,
)
from ..services.project_service import get_project_service
from ..services.agent_runner import AgentRunner
from ..services.task_manager import get_task_manager, TaskType, create_progress_callback

# 添加父目录到路径以导入 agents
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core.state import OutputManager
from agents.worldbuilding_agent import WorldbuildingExtractor

router = APIRouter()


# ============ 请求模型 ============

class FactionCreate(BaseModel):
    """创建势力请求"""
    name: str
    faction_type: str = "organization"
    description: str = ""
    power_level: str = ""
    territory: str = ""
    leader: str = ""
    key_members: List[str] = []
    allies: List[str] = []
    enemies: List[str] = []
    signature_elements: List[str] = []


class FactionUpdate(BaseModel):
    """更新势力请求"""
    description: Optional[str] = None
    power_level: Optional[str] = None
    territory: Optional[str] = None
    leader: Optional[str] = None
    key_members: Optional[List[str]] = None
    allies: Optional[List[str]] = None
    enemies: Optional[List[str]] = None
    signature_elements: Optional[List[str]] = None


class LocationCreate(BaseModel):
    """创建地点请求"""
    name: str
    location_type: str = "landmark"
    region: str = ""
    description: str = ""
    visual_description: str = ""
    atmosphere: str = ""
    significance: str = ""
    first_appearance: Optional[int] = None


class LocationUpdate(BaseModel):
    """更新地点请求"""
    description: Optional[str] = None
    visual_description: Optional[str] = None
    atmosphere: Optional[str] = None
    significance: Optional[str] = None
    region: Optional[str] = None


class ArtifactCreate(BaseModel):
    """创建物品请求"""
    name: str
    artifact_type: str = "treasure"
    rarity: str = ""
    description: str = ""
    visual_description: str = ""
    abilities: List[str] = []
    owner: str = ""
    significance: str = ""


class ArtifactUpdate(BaseModel):
    """更新物品请求"""
    description: Optional[str] = None
    visual_description: Optional[str] = None
    abilities: Optional[List[str]] = None
    owner: Optional[str] = None
    significance: Optional[str] = None
    rarity: Optional[str] = None


class CreatureCreate(BaseModel):
    """创建生物请求"""
    name: str
    creature_type: str = "beast"
    description: str = ""
    visual_description: str = ""
    abilities: List[str] = []
    habitat: str = ""
    relation_to_humans: str = ""


class CreatureUpdate(BaseModel):
    """更新生物请求"""
    description: Optional[str] = None
    visual_description: Optional[str] = None
    abilities: Optional[List[str]] = None
    habitat: Optional[str] = None
    relation_to_humans: Optional[str] = None


def _get_project_path() -> Path:
    """获取当前项目路径"""
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    return Path(current_project["project_path"])


def _get_worldbuilding_file_path() -> Path:
    """获取当前项目的 worldbuilding.json 文件路径"""
    project_path = _get_project_path()
    worldbuilding_file = project_path / "phase1_analysis" / "worldbuilding.json"
    return worldbuilding_file


def _get_worldbuilding_extractor() -> Tuple[WorldbuildingExtractor, dict]:
    """
    获取 WorldbuildingExtractor 实例并加载已有数据
    
    Returns:
        (extractor, raw_data): 提取器实例和原始JSON数据
    """
    project_path = _get_project_path()
    worldbuilding_file = project_path / "phase1_analysis" / "worldbuilding.json"
    
    if not worldbuilding_file.exists():
        raise HTTPException(
            status_code=404,
            detail="世界观数据不存在，请先运行世界观分析"
        )
    
    # 创建 OutputManager 和 Extractor
    output_manager = OutputManager(str(project_path))
    extractor = WorldbuildingExtractor(output_manager=output_manager)
    
    # 加载已有数据到 extractor 的 state
    try:
        result = extractor.load_worldbuilding_from_file()
        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=f"加载世界观数据失败: {result.get('error')}"
            )
        
        # 同时返回原始数据供兼容
        with open(worldbuilding_file, 'r', encoding='utf-8') as f:
            raw_data = json.load(f)
        
        return extractor, raw_data
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"读取世界观数据失败: {str(e)}"
        )


def _load_worldbuilding_data() -> dict:
    """加载世界观数据（兼容旧代码）"""
    worldbuilding_file = _get_worldbuilding_file_path()
    
    if not worldbuilding_file.exists():
        raise HTTPException(
            status_code=404,
            detail="世界观数据不存在，请先运行世界观分析"
        )
    
    try:
        with open(worldbuilding_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"读取世界观数据失败: {str(e)}"
        )


def _save_worldbuilding_data(data: dict):
    """保存世界观数据（兼容旧代码）"""
    worldbuilding_file = _get_worldbuilding_file_path()
    
    try:
        # 更新修改时间
        data["updated_at"] = datetime.now().isoformat()
        
        with open(worldbuilding_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"保存世界观数据失败: {str(e)}"
        )


# ============ 分析执行接口 ============

def _run_worldbuilding_extraction_sync(task_id: str, project_path: str) -> dict:
    """
    世界观分析同步执行函数（在线程池中运行）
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
    
    # 运行世界观分析（同步调用异步函数）
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        result = loop.run_until_complete(runner.run_worldbuilding_extraction())
    finally:
        loop.close()
    
    return result


async def _run_worldbuilding_extraction_task(task_id: str, project_path: str):
    """
    世界观分析任务执行函数（后台运行，使用线程池避免阻塞）
    """
    manager = get_task_manager()
    
    try:
        # 在线程池中执行耗时操作，不阻塞事件循环
        result = await asyncio.to_thread(
            _run_worldbuilding_extraction_sync,
            task_id,
            project_path
        )
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            return
        
        if not result.get("success"):
            manager.fail_task(task_id, result.get("error", "世界观分析失败"))
            return
        
        # 完成任务
        manager.complete_task(task_id, {
            "output_file": result.get("output_file"),
            "detected_novel_type": result.get("detected_novel_type"),
            "has_result": result.get("has_result"),
            "chapter_clues_count": result.get("chapter_clues_count"),
            "group_data_count": result.get("group_data_count")
        })
        
    except asyncio.CancelledError:
        manager.cancel_task(task_id)
    except Exception as e:
        manager.fail_task(task_id, str(e))


@router.post("/run", response_model=TaskCreateResponse, summary="运行世界观分析")
async def run_worldbuilding_analysis(
    chapters_per_group: int = Query(10, ge=1, le=50, description="每组章节数")
):
    """
    运行世界观构建分析（异步任务）
    
    - **chapters_per_group**: 每组章节数（默认10）
    
    此操作会创建一个后台任务来分析小说的世界观设定，立即返回任务ID。
    
    分析内容包括：
    - 时代背景
    - 地理设定
    - 社会体系
    - 力量体系
    - 势力组织
    - 重要地点
    - 重要物品
    - 生物种族
    - 语言术语
    - 视觉指南
    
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
    running_task = manager.get_running_task(project_path, TaskType.WORLDBUILDING_EXTRACTION)
    if running_task:
        raise HTTPException(
            status_code=409,
            detail=f"已有世界观分析任务正在运行: {running_task.task_id}"
        )
    
    # 创建任务
    task_id = manager.create_task(
        task_type=TaskType.WORLDBUILDING_EXTRACTION,
        project_path=project_path
    )
    
    # 在后台启动任务
    task = asyncio.create_task(
        _run_worldbuilding_extraction_task(task_id, project_path)
    )
    manager.register_running_task(task_id, task)
    
    return TaskCreateResponse(
        success=True,
        message="世界观分析任务已创建，请通过任务ID获取进度",
        task_id=task_id,
        task_type=TaskTypeEnum.WORLDBUILDING_EXTRACTION.value
    )


@router.post("/run-sync", response_model=WorldbuildingRunResponse, summary="同步运行世界观分析")
async def run_worldbuilding_analysis_sync(
    chapters_per_group: int = Query(10, ge=1, le=50, description="每组章节数")
):
    """
    同步运行世界观构建分析（阻塞式，用于测试或简单场景）
    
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
        
        # 运行世界观分析
        result = await runner.run_worldbuilding_extraction()
        
        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=result.get("error", "世界观分析失败")
            )
        
        return WorldbuildingRunResponse(
            success=True,
            message="世界观分析完成",
            output_file=result.get("output_file"),
            novel_type=result.get("summary", {}).get("detected_novel_type")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"世界观分析失败: {str(e)}"
        )


# ============ 查询接口 ============

@router.get("", response_model=WorldbuildingResponse, summary="获取世界观数据")
async def get_worldbuilding():
    """
    获取当前项目的完整世界观设定数据
    
    返回包括：
    - 元信息
    - 时代设定
    - 地理设定
    - 社会体系
    - 力量体系
    - 势力组织
    - 重要地点
    - 重要物品
    - 生物种族
    - 语言术语
    - 视觉指南
    """
    data = _load_worldbuilding_data()
    
    return WorldbuildingResponse(
        success=True,
        message="获取世界观数据成功",
        data=data
    )


@router.get("/summary", response_model=WorldbuildingSummaryResponse, summary="获取世界观摘要")
async def get_worldbuilding_summary():
    """
    获取世界观摘要
    
    返回高层次的世界观概述
    """
    data = _load_worldbuilding_data()
    
    # 从 meta 中获取信息
    meta = data.get("meta", {})
    
    # 构建摘要
    summary = {
        "novel_type": meta.get("novel_type", ""),
        "world_type": meta.get("world_type", ""),
        "analysis_confidence": meta.get("analysis_confidence", 0),
        "factions_count": len(data.get("factions", [])),
        "locations_count": len(data.get("locations", [])),
        "artifacts_count": len(data.get("artifacts", [])),
        "creatures_count": len(data.get("creatures", [])),
        "power_levels_count": len(data.get("power_system", {}).get("levels", [])),
        "historical_events_count": len(data.get("era", {}).get("historical_events", [])),
        "visual_keywords": data.get("visual_guidelines", {}).get("aesthetic_keywords", []),
        "overall_aesthetic": data.get("visual_guidelines", {}).get("overall_aesthetic", ""),
        "extraction_notes": meta.get("extraction_notes", [])
    }
    
    return WorldbuildingSummaryResponse(
        success=True,
        message="获取世界观摘要成功",
        summary=summary
    )


@router.get("/era", summary="获取时代设定")
async def get_era():
    """
    获取时代设定
    
    包括：
    - 时代类型
    - 时代名称
    - 时间描述
    - 历史事件
    """
    data = _load_worldbuilding_data()
    era = data.get("era", {})
    
    return {
        "success": True,
        "message": "获取时代设定成功",
        "era": WorldbuildingEraInfo(
            period_type=era.get("period_type", ""),
            period_name=era.get("period_name", ""),
            time_description=era.get("time_description", ""),
            historical_events=era.get("historical_events", [])
        )
    }


@router.get("/geography", summary="获取地理设定")
async def get_geography():
    """
    获取地理设定
    
    包括：
    - 世界范围
    - 主要区域
    - 特殊地点
    """
    data = _load_worldbuilding_data()
    geography = data.get("geography", {})
    
    return {
        "success": True,
        "message": "获取地理设定成功",
        "geography": WorldbuildingGeographyInfo(
            world_scope=geography.get("world_scope", ""),
            main_regions=geography.get("main_regions", []),
            special_locations=geography.get("special_locations", [])
        )
    }


@router.get("/society", summary="获取社会体系")
async def get_society():
    """
    获取社会体系设定
    
    包括：
    - 政治结构
    - 社会阶层
    - 经济体系
    - 文化习俗
    """
    data = _load_worldbuilding_data()
    society = data.get("society", {})
    
    return {
        "success": True,
        "message": "获取社会体系成功",
        "society": WorldbuildingSocietyInfo(
            political_structure=society.get("political_structure", ""),
            social_classes=society.get("social_classes", []),
            economy=society.get("economy", {}),
            cultural_practices=society.get("cultural_practices", [])
        )
    }


@router.get("/power-system", summary="获取力量体系")
async def get_power_system():
    """
    获取力量体系设定
    
    包括：
    - 体系类型
    - 体系名称
    - 力量来源
    - 等级列表
    - 特殊能力
    - 规则与限制
    """
    data = _load_worldbuilding_data()
    power_system = data.get("power_system", {})
    
    return {
        "success": True,
        "message": "获取力量体系成功",
        "power_system": WorldbuildingPowerSystemInfo(
            system_type=power_system.get("system_type", ""),
            system_name=power_system.get("system_name", ""),
            power_source=power_system.get("power_source", ""),
            levels=power_system.get("levels", []),
            special_abilities=power_system.get("special_abilities", []),
            rules_and_limits=power_system.get("rules_and_limits", [])
        )
    }


@router.get("/factions", response_model=WorldbuildingFactionsListResponse, summary="获取势力组织")
async def get_factions():
    """
    获取势力组织列表
    
    每个势力包含：
    - 名称和类型
    - 描述
    - 领导者
    - 成员
    - 总部
    - 理念
    - 与其他势力的关系
    """
    data = _load_worldbuilding_data()
    
    factions = []
    for f in data.get("factions", []):
        factions.append(WorldbuildingFactionInfo(
            name=f.get("name", ""),
            faction_type=f.get("faction_type", ""),
            description=f.get("description", ""),
            leader=f.get("leader"),
            notable_members=f.get("notable_members", []),
            headquarters=f.get("headquarters"),
            ideology=f.get("ideology"),
            allies=f.get("allies", []),
            enemies=f.get("enemies", []),
            power_level=f.get("power_level")
        ))
    
    return WorldbuildingFactionsListResponse(
        success=True,
        message="获取势力组织成功",
        total_count=len(factions),
        factions=factions
    )


@router.get("/factions/{faction_name}", summary="获取势力详情")
async def get_faction_detail(
    faction_name: str = PathParam(..., description="势力名称")
):
    """
    获取指定势力的详细信息
    
    - **faction_name**: 势力名称
    """
    data = _load_worldbuilding_data()
    
    for f in data.get("factions", []):
        if f.get("name") == faction_name:
            return {
                "success": True,
                "message": "获取势力详情成功",
                "faction": WorldbuildingFactionInfo(
                    name=f.get("name", ""),
                    faction_type=f.get("faction_type", ""),
                    description=f.get("description", ""),
                    leader=f.get("leader"),
                    notable_members=f.get("notable_members", []),
                    headquarters=f.get("headquarters"),
                    ideology=f.get("ideology"),
                    allies=f.get("allies", []),
                    enemies=f.get("enemies", []),
                    power_level=f.get("power_level")
                )
            }
    
    raise HTTPException(status_code=404, detail=f"势力不存在: {faction_name}")


@router.get("/locations", response_model=WorldbuildingLocationsListResponse, summary="获取重要地点")
async def get_locations():
    """
    获取重要地点列表
    
    每个地点包含：
    - 名称和类型
    - 描述
    - 地理位置
    - 重要性
    """
    data = _load_worldbuilding_data()
    
    locations = []
    for loc in data.get("locations", []):
        locations.append(WorldbuildingLocationInfo(
            name=loc.get("name", ""),
            location_type=loc.get("location_type", ""),
            description=loc.get("description", ""),
            region=loc.get("region"),
            importance=loc.get("importance", ""),
            features=loc.get("features", []),
            inhabitants=loc.get("inhabitants", []),
            events=loc.get("events", [])
        ))
    
    return WorldbuildingLocationsListResponse(
        success=True,
        message="获取重要地点成功",
        total_count=len(locations),
        locations=locations
    )


@router.get("/artifacts", response_model=WorldbuildingArtifactsListResponse, summary="获取重要物品")
async def get_artifacts():
    """
    获取重要物品列表
    
    每个物品包含：
    - 名称和类型
    - 描述
    - 能力
    - 拥有者
    """
    data = _load_worldbuilding_data()
    
    artifacts = []
    for a in data.get("artifacts", []):
        artifacts.append(WorldbuildingArtifactInfo(
            name=a.get("name", ""),
            artifact_type=a.get("artifact_type", ""),
            description=a.get("description", ""),
            abilities=a.get("abilities", []),
            origin=a.get("origin"),
            current_owner=a.get("current_owner"),
            rarity=a.get("rarity")
        ))
    
    return WorldbuildingArtifactsListResponse(
        success=True,
        message="获取重要物品成功",
        total_count=len(artifacts),
        artifacts=artifacts
    )


@router.get("/creatures", response_model=WorldbuildingCreaturesListResponse, summary="获取生物种族")
async def get_creatures():
    """
    获取生物种族列表
    
    每个种族包含：
    - 名称和类型
    - 描述
    - 特征
    - 能力
    """
    data = _load_worldbuilding_data()
    
    creatures = []
    for c in data.get("creatures", []):
        creatures.append(WorldbuildingCreatureInfo(
            name=c.get("name", ""),
            creature_type=c.get("creature_type", ""),
            description=c.get("description", ""),
            habitat=c.get("habitat"),
            abilities=c.get("abilities", []),
            threat_level=c.get("threat_level"),
            notable_individuals=c.get("notable_individuals", [])
        ))
    
    return WorldbuildingCreaturesListResponse(
        success=True,
        message="获取生物种族成功",
        total_count=len(creatures),
        creatures=creatures
    )


@router.get("/visual-guidelines", summary="获取视觉指南")
async def get_visual_guidelines():
    """
    获取视觉指南
    
    包括：
    - 整体美学风格
    - 建筑风格
    - 服饰风格
    - 武器风格
    - 主色调
    - 光影氛围
    - 参考灵感
    - 美学关键词
    """
    data = _load_worldbuilding_data()
    visual = data.get("visual_guidelines", {})
    
    return {
        "success": True,
        "message": "获取视觉指南成功",
        "visual_guidelines": WorldbuildingVisualGuidelinesInfo(
            overall_aesthetic=visual.get("overall_aesthetic", ""),
            architecture_style=visual.get("architecture_style", ""),
            clothing_style=visual.get("clothing_style", ""),
            weapon_style=visual.get("weapon_style", ""),
            color_palette=visual.get("color_palette", []),
            lighting_atmosphere=visual.get("lighting_atmosphere", ""),
            reference_inspirations=visual.get("reference_inspirations", []),
            aesthetic_keywords=visual.get("aesthetic_keywords", [])
        )
    }


@router.get("/language-terms", summary="获取语言术语")
async def get_language_terms():
    """
    获取语言术语
    
    包括：
    - 称谓体系
    - 专有名词
    - 整体语言风格
    """
    data = _load_worldbuilding_data()
    lang = data.get("language_and_terms", {})
    
    return {
        "success": True,
        "message": "获取语言术语成功",
        "language_and_terms": WorldbuildingLanguageTermsInfo(
            honorifics=lang.get("honorifics", []),
            special_terms=lang.get("special_terms", []),
            speech_style=lang.get("speech_style", "")
        )
    }


@router.get("/status", summary="获取世界观分析状态")
async def get_worldbuilding_status():
    """
    获取世界观分析的状态
    
    返回是否已完成分析、分析时间等信息
    """
    worldbuilding_file = _get_worldbuilding_file_path()
    
    if not worldbuilding_file.exists():
        return {
            "success": True,
            "exists": False,
            "message": "世界观尚未分析"
        }
    
    try:
        with open(worldbuilding_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        meta = data.get("meta", {})
        
        return {
            "success": True,
            "exists": True,
            "message": "世界观已分析",
            "novel_type": meta.get("novel_type", ""),
            "world_type": meta.get("world_type", ""),
            "analysis_confidence": meta.get("analysis_confidence", 0),
            "factions_count": len(data.get("factions", [])),
            "locations_count": len(data.get("locations", [])),
            "updated_at": data.get("updated_at"),
            "created_at": data.get("created_at")
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取分析状态失败: {str(e)}"
        )


# ============ 势力 CRUD 接口（统一调用 Extractor）============

@router.post("/factions", summary="创建势力")
async def create_faction(faction_data: FactionCreate):
    """
    创建新势力（统一调用 WorldbuildingExtractor）
    
    - **name**: 势力名称（必需）
    - **faction_type**: 势力类型 (sect/clan/guild/gang/family/government/organization)
    - **description**: 描述
    - **power_level**: 势力等级
    - **territory**: 领地
    - **leader**: 领导者
    - **key_members**: 核心成员列表
    - **allies**: 盟友列表
    - **enemies**: 敌人列表
    """
    try:
        extractor, _ = _get_worldbuilding_extractor()
        
        result = extractor.create_faction(
            name=faction_data.name,
            faction_type=faction_data.faction_type,
            description=faction_data.description,
            power_level=faction_data.power_level,
            territory=faction_data.territory,
            leader=faction_data.leader,
            key_members=faction_data.key_members,
            allies=faction_data.allies,
            enemies=faction_data.enemies,
            signature_elements=faction_data.signature_elements
        )
        
        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("error", "创建势力失败")
            )
        
        # 保存结果
        extractor.save_results()
        
        return {
            "success": True,
            "message": result.get("message"),
            "faction": result.get("faction")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"创建势力失败: {str(e)}"
        )


@router.put("/factions/{faction_name}", summary="更新势力信息")
async def update_faction_info(
    faction_name: str = PathParam(..., description="势力名称"),
    update_data: FactionUpdate = None
):
    """
    更新势力信息（统一调用 WorldbuildingExtractor）
    
    - **faction_name**: 势力名称
    - **update_data**: 要更新的字段
    """
    try:
        extractor, _ = _get_worldbuilding_extractor()
        
        kwargs = {}
        if update_data:
            update_dict = update_data.model_dump(exclude_none=True)
            kwargs.update(update_dict)
        
        result = extractor.update_faction(faction_name, **kwargs)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"势力不存在: {faction_name}")
            )
        
        # 保存结果
        extractor.save_results()
        
        return {
            "success": True,
            "message": result.get("message"),
            "faction": result.get("faction")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新势力失败: {str(e)}"
        )


@router.delete("/factions/{faction_name}", summary="删除势力")
async def delete_faction_item(
    faction_name: str = PathParam(..., description="势力名称")
):
    """
    删除势力（统一调用 WorldbuildingExtractor）
    
    - **faction_name**: 势力名称
    """
    try:
        extractor, _ = _get_worldbuilding_extractor()
        
        result = extractor.delete_faction(faction_name)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"势力不存在: {faction_name}")
            )
        
        # 保存结果
        extractor.save_results()
        
        return {
            "success": True,
            "message": result.get("message"),
            "deleted_faction": result.get("deleted_faction")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除势力失败: {str(e)}"
        )


# ============ 地点 CRUD 接口（统一调用 Extractor）============

@router.post("/locations", summary="创建地点")
async def create_location(location_data: LocationCreate):
    """
    创建新地点（统一调用 WorldbuildingExtractor）
    
    - **name**: 地点名称（必需）
    - **location_type**: 地点类型 (city/village/sect/mountain/river/forest/landmark/building/dimension)
    - **region**: 所属区域
    - **description**: 描述
    - **visual_description**: 视觉描述
    - **atmosphere**: 氛围
    - **significance**: 重要性说明
    """
    try:
        extractor, _ = _get_worldbuilding_extractor()
        
        result = extractor.create_location(
            name=location_data.name,
            location_type=location_data.location_type,
            region=location_data.region,
            description=location_data.description,
            visual_description=location_data.visual_description,
            atmosphere=location_data.atmosphere,
            significance=location_data.significance,
            first_appearance=location_data.first_appearance
        )
        
        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("error", "创建地点失败")
            )
        
        # 保存结果
        extractor.save_results()
        
        return {
            "success": True,
            "message": result.get("message"),
            "location": result.get("location")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"创建地点失败: {str(e)}"
        )


@router.put("/locations/{location_name}", summary="更新地点信息")
async def update_location_info(
    location_name: str = PathParam(..., description="地点名称"),
    update_data: LocationUpdate = None
):
    """
    更新地点信息（统一调用 WorldbuildingExtractor）
    
    - **location_name**: 地点名称
    - **update_data**: 要更新的字段
    """
    try:
        extractor, _ = _get_worldbuilding_extractor()
        
        kwargs = {}
        if update_data:
            update_dict = update_data.model_dump(exclude_none=True)
            kwargs.update(update_dict)
        
        result = extractor.update_location(location_name, **kwargs)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"地点不存在: {location_name}")
            )
        
        # 保存结果
        extractor.save_results()
        
        return {
            "success": True,
            "message": result.get("message"),
            "location": result.get("location")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新地点失败: {str(e)}"
        )


@router.delete("/locations/{location_name}", summary="删除地点")
async def delete_location_item(
    location_name: str = PathParam(..., description="地点名称")
):
    """
    删除地点（统一调用 WorldbuildingExtractor）
    
    - **location_name**: 地点名称
    """
    try:
        extractor, _ = _get_worldbuilding_extractor()
        
        result = extractor.delete_location(location_name)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"地点不存在: {location_name}")
            )
        
        # 保存结果
        extractor.save_results()
        
        return {
            "success": True,
            "message": result.get("message"),
            "deleted_location": result.get("deleted_location")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除地点失败: {str(e)}"
        )


# ============ 物品 CRUD 接口（统一调用 Extractor）============

@router.post("/artifacts", summary="创建物品")
async def create_artifact(artifact_data: ArtifactCreate):
    """
    创建新物品（统一调用 WorldbuildingExtractor）
    
    - **name**: 物品名称（必需）
    - **artifact_type**: 物品类型 (weapon/armor/treasure/tool/elixir/material/book/currency)
    - **rarity**: 稀有度
    - **description**: 描述
    - **visual_description**: 视觉描述
    - **abilities**: 能力列表
    - **owner**: 拥有者
    - **significance**: 重要性说明
    """
    try:
        extractor, _ = _get_worldbuilding_extractor()
        
        result = extractor.create_artifact(
            name=artifact_data.name,
            artifact_type=artifact_data.artifact_type,
            rarity=artifact_data.rarity,
            description=artifact_data.description,
            visual_description=artifact_data.visual_description,
            abilities=artifact_data.abilities,
            owner=artifact_data.owner,
            significance=artifact_data.significance
        )
        
        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("error", "创建物品失败")
            )
        
        # 保存结果
        extractor.save_results()
        
        return {
            "success": True,
            "message": result.get("message"),
            "artifact": result.get("artifact")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"创建物品失败: {str(e)}"
        )


@router.put("/artifacts/{artifact_name}", summary="更新物品信息")
async def update_artifact_info(
    artifact_name: str = PathParam(..., description="物品名称"),
    update_data: ArtifactUpdate = None
):
    """
    更新物品信息（统一调用 WorldbuildingExtractor）
    
    - **artifact_name**: 物品名称
    - **update_data**: 要更新的字段
    """
    try:
        extractor, _ = _get_worldbuilding_extractor()
        
        kwargs = {}
        if update_data:
            update_dict = update_data.model_dump(exclude_none=True)
            kwargs.update(update_dict)
        
        result = extractor.update_artifact(artifact_name, **kwargs)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"物品不存在: {artifact_name}")
            )
        
        # 保存结果
        extractor.save_results()
        
        return {
            "success": True,
            "message": result.get("message"),
            "artifact": result.get("artifact")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新物品失败: {str(e)}"
        )


@router.delete("/artifacts/{artifact_name}", summary="删除物品")
async def delete_artifact_item(
    artifact_name: str = PathParam(..., description="物品名称")
):
    """
    删除物品（统一调用 WorldbuildingExtractor）
    
    - **artifact_name**: 物品名称
    """
    try:
        extractor, _ = _get_worldbuilding_extractor()
        
        result = extractor.delete_artifact(artifact_name)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"物品不存在: {artifact_name}")
            )
        
        # 保存结果
        extractor.save_results()
        
        return {
            "success": True,
            "message": result.get("message"),
            "deleted_artifact": result.get("deleted_artifact")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除物品失败: {str(e)}"
        )


# ============ 生物 CRUD 接口（统一调用 Extractor）============

@router.post("/creatures", summary="创建生物")
async def create_creature(creature_data: CreatureCreate):
    """
    创建新生物种族（统一调用 WorldbuildingExtractor）
    
    - **name**: 生物名称（必需）
    - **creature_type**: 生物类型 (beast/monster/spirit/demon/divine/plant/undead)
    - **description**: 描述
    - **visual_description**: 视觉描述
    - **abilities**: 能力列表
    - **habitat**: 栖息地
    - **relation_to_humans**: 与人类的关系
    """
    try:
        extractor, _ = _get_worldbuilding_extractor()
        
        result = extractor.create_creature(
            name=creature_data.name,
            creature_type=creature_data.creature_type,
            description=creature_data.description,
            visual_description=creature_data.visual_description,
            abilities=creature_data.abilities,
            habitat=creature_data.habitat,
            relation_to_humans=creature_data.relation_to_humans
        )
        
        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("error", "创建生物失败")
            )
        
        # 保存结果
        extractor.save_results()
        
        return {
            "success": True,
            "message": result.get("message"),
            "creature": result.get("creature")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"创建生物失败: {str(e)}"
        )


@router.put("/creatures/{creature_name}", summary="更新生物信息")
async def update_creature_info(
    creature_name: str = PathParam(..., description="生物名称"),
    update_data: CreatureUpdate = None
):
    """
    更新生物信息（统一调用 WorldbuildingExtractor）
    
    - **creature_name**: 生物名称
    - **update_data**: 要更新的字段
    """
    try:
        extractor, _ = _get_worldbuilding_extractor()
        
        kwargs = {}
        if update_data:
            update_dict = update_data.model_dump(exclude_none=True)
            kwargs.update(update_dict)
        
        result = extractor.update_creature(creature_name, **kwargs)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"生物不存在: {creature_name}")
            )
        
        # 保存结果
        extractor.save_results()
        
        return {
            "success": True,
            "message": result.get("message"),
            "creature": result.get("creature")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新生物失败: {str(e)}"
        )


@router.delete("/creatures/{creature_name}", summary="删除生物")
async def delete_creature_item(
    creature_name: str = PathParam(..., description="生物名称")
):
    """
    删除生物（统一调用 WorldbuildingExtractor）
    
    - **creature_name**: 生物名称
    """
    try:
        extractor, _ = _get_worldbuilding_extractor()
        
        result = extractor.delete_creature(creature_name)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"生物不存在: {creature_name}")
            )
        
        # 保存结果
        extractor.save_results()
        
        return {
            "success": True,
            "message": result.get("message"),
            "deleted_creature": result.get("deleted_creature")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除生物失败: {str(e)}"
        )

