"""
剧本管理 API

提供剧本数据的查询、分析和管理接口

功能说明：
    - 获取剧本概览和摘要
    - 查询集数列表和详情
    - 查询场景列表和详情
    - 统计角色和地点
    - 运行剧本生成（异步任务）
    - 更新剧本配置
"""
import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple

from fastapi import APIRouter, HTTPException, Query, Path as PathParam, Body
from pydantic import BaseModel, Field

from ..models.schemas import (
    ScreenplayMetaInfo,
    ScreenplayDialogueInfo,
    ScreenplaySceneInfo,
    ScreenplayEpisodeInfo,
    ScreenplayEpisodeDetailInfo,
    ScreenplayCharacterStatsInfo,
    ScreenplayLocationStatsInfo,
    ScreenplayRunResponse,
    ScreenplayResponse,
    ScreenplaySummaryResponse,
    ScreenplayEpisodesListResponse,
    ScreenplayEpisodeDetailResponse,
    ScreenplayScenesListResponse,
    ScreenplaySceneDetailResponse,
    ScreenplayCharactersStatsResponse,
    ScreenplayLocationsStatsResponse,
    ScreenplayUpdateResponse,
    TaskCreateResponse,
    TaskTypeEnum,
)
from ..services.project_service import get_project_service
from ..services.task_manager import get_task_manager, TaskType, create_progress_callback

# 添加父目录到路径以导入 agents
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core.state import OutputManager, ArtifactType

router = APIRouter()


# ============ 请求模型 ============

class ScreenplayGenerateRequest(BaseModel):
    """剧本生成请求 - 完整配置参数"""
    
    # ===== 基础配置 =====
    target_episodes: int = Field(12, ge=1, le=100, description="目标集数")
    episode_duration: int = Field(24, ge=1, le=120, description="单集时长(分钟)")
    season_structure: str = Field("single", description="季度结构: single(单季)/multi(多季)/movie(电影)")
    
    # ===== 改编风格 =====
    adaptation_style: str = Field("condensed", description="改编风格: faithful(忠实原著)/condensed(精简改编)/expanded(扩展改编)/reimagined(重新诠释)")
    tone: str = Field("faithful_to_source", description="整体基调: faithful_to_source/darker/lighter/comedic/dramatic")
    pacing_preference: str = Field("moderate", description="节奏偏好: fast(快节奏)/moderate(中等)/slow(慢节奏)")
    
    # ===== 改编重点 =====
    focus_areas: List[str] = Field(default=["plot"], description="重点强调的方面: plot(剧情)/character(角色)/action(动作)/emotion(情感)/worldbuilding(世界观)")
    de_emphasis_areas: List[str] = Field(default=[], description="弱化的方面，可选值同 focus_areas")
    
    # ===== 角色配置 =====
    main_characters: List[str] = Field(default=[], description="指定主角名单（留空则自动识别）")
    focus_characters: List[str] = Field(default=[], description="需要重点刻画的角色")
    reduce_characters: List[str] = Field(default=[], description="需要减少戏份的角色")
    
    # ===== 特殊要求 =====
    must_include_scenes: List[str] = Field(default=[], description="必须保留的场景/情节关键词")
    must_exclude_content: List[str] = Field(default=[], description="必须删除/回避的内容")
    age_rating: str = Field("teen", description="年龄分级: kids(儿童)/teen(青少年)/mature(成人)")
    custom_notes: str = Field("", description="自定义备注/特殊要求")
    
    # ===== 技术配置 =====
    parallel_processing: bool = Field(True, description="是否并行处理（加快速度）")
    include_camera_notes: bool = Field(True, description="是否包含镜头建议")
    include_music_notes: bool = Field(True, description="是否包含配乐建议")
    output_format: List[str] = Field(default=["json"], description="输出格式: json/markdown/fountain")


class SceneUpdateRequest(BaseModel):
    """场景更新请求"""
    description: Optional[str] = None
    action_lines: Optional[List[str]] = None
    pacing: Optional[str] = None
    importance: Optional[str] = None


class EpisodeUpdateRequest(BaseModel):
    """集更新请求"""
    title: Optional[str] = None
    summary: Optional[str] = None


# ============ 辅助函数 ============

def _get_project_path() -> Path:
    """获取当前项目路径"""
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    return Path(current_project["project_path"])


def _get_screenplay_file_path() -> Path:
    """获取剧本文件路径"""
    project_path = _get_project_path()
    screenplay_file = project_path / "phase2_screenplay" / "screenplay.json"
    return screenplay_file


def _load_screenplay_data() -> Tuple[dict, Path]:
    """
    加载剧本数据
    
    Returns:
        (data, file_path): 剧本数据和文件路径
    """
    screenplay_file = _get_screenplay_file_path()
    
    if not screenplay_file.exists():
        raise HTTPException(
            status_code=404,
            detail="剧本数据不存在，请先运行剧本生成"
        )
    
    try:
        with open(screenplay_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data, screenplay_file
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"读取剧本数据失败: {str(e)}"
        )


def _save_screenplay_data(data: dict, file_path: Path):
    """保存剧本数据"""
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"保存剧本数据失败: {str(e)}"
        )


def _parse_meta(meta_data: dict) -> ScreenplayMetaInfo:
    """解析元信息"""
    return ScreenplayMetaInfo(
        title=meta_data.get("title", ""),
        original_work=meta_data.get("original_work", ""),
        genre=meta_data.get("genre", ""),
        target_episodes=meta_data.get("target_episodes", 0),
        episode_duration=meta_data.get("episode_duration", 0),
        total_scenes=meta_data.get("total_scenes", 0),
        total_estimated_duration=meta_data.get("total_estimated_duration", 0),
        adaptation_style=meta_data.get("adaptation_style", ""),
        generation_date=meta_data.get("generation_date", ""),
    )


def _parse_scene(scene_data: dict) -> ScreenplaySceneInfo:
    """解析场景数据"""
    heading = scene_data.get("heading", {})
    dialogues = []
    for dlg in scene_data.get("dialogues", []):
        dialogues.append(ScreenplayDialogueInfo(
            character=dlg.get("character", ""),
            line=dlg.get("line", ""),
            parenthetical=dlg.get("parenthetical", ""),
            emotion_tag=dlg.get("emotion_tag", ""),
        ))
    
    return ScreenplaySceneInfo(
        scene_number=scene_data.get("scene_number", 0),
        global_scene_number=scene_data.get("global_scene_number", 0),
        location=heading.get("location", ""),
        time=heading.get("time", ""),
        int_ext=heading.get("int_ext", "INT"),
        description=scene_data.get("description", ""),
        characters_present=scene_data.get("characters_present", []),
        action_lines=scene_data.get("action_lines", []),
        dialogues=dialogues,
        estimated_duration=scene_data.get("estimated_duration", 1.0),
        pacing=scene_data.get("pacing", "medium"),
        importance=scene_data.get("importance", "supporting"),
    )


def _parse_episode(episode_data: dict, include_scenes: bool = False) -> dict:
    """解析集数据"""
    stats = episode_data.get("episode_stats", {})
    
    result = {
        "episode_number": episode_data.get("episode_number", 0),
        "title": episode_data.get("title", ""),
        "summary": episode_data.get("summary", ""),
        "chapter_coverage": episode_data.get("chapter_coverage", []),
        "scene_count": stats.get("scene_count", len(episode_data.get("scenes", []))),
        "dialogue_count": stats.get("dialogue_count", 0),
        "estimated_duration": stats.get("estimated_duration", 0),
        "characters": list(stats.get("character_appearances", {}).keys()),
        "locations": stats.get("locations_used", []),
    }
    
    if include_scenes:
        result["scenes"] = [_parse_scene(s) for s in episode_data.get("scenes", [])]
    
    return result


# ============ API 路由 ============

@router.get("", response_model=ScreenplayResponse, summary="获取剧本完整数据")
async def get_screenplay():
    """
    获取剧本完整数据
    
    返回完整的剧本 JSON 数据，包括所有集数和场景。
    """
    data, _ = _load_screenplay_data()
    meta = _parse_meta(data.get("meta", {}))
    
    return ScreenplayResponse(
        success=True,
        message="获取剧本数据成功",
        meta=meta,
        data=data,
    )


@router.get("/summary", response_model=ScreenplaySummaryResponse, summary="获取剧本摘要")
async def get_screenplay_summary():
    """
    获取剧本摘要信息
    
    返回剧本的概览统计，不包含完整场景数据。
    """
    screenplay_file = _get_screenplay_file_path()
    
    if not screenplay_file.exists():
        return ScreenplaySummaryResponse(
            success=True,
            message="剧本数据不存在",
            has_data=False,
        )
    
    data, _ = _load_screenplay_data()
    meta_data = data.get("meta", {})
    episodes = data.get("episodes", [])
    characters = data.get("characters_in_screenplay", {})
    locations = data.get("locations_used", [])
    
    # 计算总对话数
    total_dialogues = 0
    for ep in episodes:
        for scene in ep.get("scenes", []):
            total_dialogues += len(scene.get("dialogues", []))
    
    return ScreenplaySummaryResponse(
        success=True,
        message="获取剧本摘要成功",
        meta=_parse_meta(meta_data),
        episodes_count=len(episodes),
        total_scenes=meta_data.get("total_scenes", 0),
        total_dialogues=total_dialogues,
        characters_count=len(characters),
        locations_count=len(locations),
        strategy=data.get("user_config", {}).get("adaptation_style", ""),
        has_data=True,
    )


@router.get("/episodes", response_model=ScreenplayEpisodesListResponse, summary="获取集数列表")
async def get_episodes():
    """
    获取所有集数列表
    
    返回所有集的基本信息，不包含详细场景数据。
    """
    data, _ = _load_screenplay_data()
    episodes = data.get("episodes", [])
    
    episode_list = []
    for ep in episodes:
        parsed = _parse_episode(ep, include_scenes=False)
        episode_list.append(ScreenplayEpisodeInfo(**parsed))
    
    return ScreenplayEpisodesListResponse(
        success=True,
        message="获取集数列表成功",
        total_count=len(episode_list),
        episodes=episode_list,
    )


@router.get("/episodes/{episode_number}", response_model=ScreenplayEpisodeDetailResponse, summary="获取单集详情")
async def get_episode_detail(
    episode_number: int = PathParam(..., ge=1, description="集数（从1开始）")
):
    """
    获取单集详细信息
    
    返回指定集的完整数据，包括所有场景。
    """
    data, _ = _load_screenplay_data()
    episodes = data.get("episodes", [])
    
    for ep in episodes:
        if ep.get("episode_number") == episode_number:
            parsed = _parse_episode(ep, include_scenes=True)
            return ScreenplayEpisodeDetailResponse(
                success=True,
                message=f"获取第{episode_number}集详情成功",
                episode=ScreenplayEpisodeDetailInfo(**parsed),
            )
    
    raise HTTPException(status_code=404, detail=f"第{episode_number}集不存在")


@router.get("/scenes", response_model=ScreenplayScenesListResponse, summary="获取场景列表")
async def get_scenes(
    episode_number: Optional[int] = Query(None, ge=1, description="筛选指定集的场景"),
    importance: Optional[str] = Query(None, description="筛选重要性: key/supporting/minor"),
    character: Optional[str] = Query(None, description="筛选包含指定角色的场景"),
    location: Optional[str] = Query(None, description="筛选指定地点的场景"),
    limit: int = Query(100, ge=1, le=500, description="返回数量限制"),
    offset: int = Query(0, ge=0, description="偏移量"),
):
    """
    获取场景列表
    
    支持按集数、重要性、角色、地点筛选场景。
    """
    data, _ = _load_screenplay_data()
    episodes = data.get("episodes", [])
    
    all_scenes = []
    for ep in episodes:
        ep_num = ep.get("episode_number", 0)
        if episode_number and ep_num != episode_number:
            continue
        
        for scene_data in ep.get("scenes", []):
            # 筛选条件
            if importance and scene_data.get("importance") != importance:
                continue
            if character and character not in scene_data.get("characters_present", []):
                continue
            if location:
                heading = scene_data.get("heading", {})
                if location.lower() not in heading.get("location", "").lower():
                    continue
            
            scene = _parse_scene(scene_data)
            all_scenes.append(scene)
    
    # 分页
    total = len(all_scenes)
    scenes = all_scenes[offset:offset + limit]
    
    return ScreenplayScenesListResponse(
        success=True,
        message=f"获取场景列表成功，共 {total} 个场景",
        total_count=total,
        scenes=scenes,
    )


@router.get("/scenes/{global_scene_number}", response_model=ScreenplaySceneDetailResponse, summary="获取场景详情")
async def get_scene_detail(
    global_scene_number: int = PathParam(..., ge=1, description="全局场景编号")
):
    """
    获取单个场景详情
    """
    data, _ = _load_screenplay_data()
    episodes = data.get("episodes", [])
    
    for ep in episodes:
        for scene_data in ep.get("scenes", []):
            if scene_data.get("global_scene_number") == global_scene_number:
                scene = _parse_scene(scene_data)
                return ScreenplaySceneDetailResponse(
                    success=True,
                    message=f"获取场景 {global_scene_number} 详情成功",
                    scene=scene,
                )
    
    raise HTTPException(status_code=404, detail=f"场景 {global_scene_number} 不存在")


@router.get("/characters", response_model=ScreenplayCharactersStatsResponse, summary="获取剧本角色统计")
async def get_characters_stats():
    """
    获取剧本中所有角色的出场统计
    """
    data, _ = _load_screenplay_data()
    characters_data = data.get("characters_in_screenplay", {})
    episodes = data.get("episodes", [])
    
    # 构建角色统计
    characters_stats = []
    for name, char_data in characters_data.items():
        # 计算出场集数
        episodes_appeared = set()
        first_appearance = None
        
        for ep in episodes:
            ep_num = ep.get("episode_number", 0)
            for scene in ep.get("scenes", []):
                if name in scene.get("characters_present", []):
                    episodes_appeared.add(ep_num)
                    if first_appearance is None:
                        first_appearance = ep_num
        
        stats = ScreenplayCharacterStatsInfo(
            name=name,
            total_scenes=char_data.get("total_scenes", 0) if isinstance(char_data, dict) else 0,
            total_dialogues=char_data.get("total_dialogues", 0) if isinstance(char_data, dict) else 0,
            first_appearance=first_appearance or 0,
            episodes_appeared=sorted(list(episodes_appeared)),
        )
        characters_stats.append(stats)
    
    # 按出场数排序
    characters_stats.sort(key=lambda x: x.total_scenes, reverse=True)
    
    return ScreenplayCharactersStatsResponse(
        success=True,
        message="获取角色统计成功",
        total_count=len(characters_stats),
        characters=characters_stats,
    )


@router.get("/locations", response_model=ScreenplayLocationsStatsResponse, summary="获取剧本地点统计")
async def get_locations_stats():
    """
    获取剧本中所有地点的使用统计
    """
    data, _ = _load_screenplay_data()
    locations_data = data.get("locations_used", [])
    episodes = data.get("episodes", [])
    
    # 从场景中统计地点
    location_stats = {}
    
    for ep in episodes:
        ep_num = ep.get("episode_number", 0)
        for scene in ep.get("scenes", []):
            heading = scene.get("heading", {})
            loc_name = heading.get("location", "未知地点")
            
            if loc_name not in location_stats:
                location_stats[loc_name] = {
                    "name": loc_name,
                    "scene_count": 0,
                    "episodes_used": set(),
                }
            
            location_stats[loc_name]["scene_count"] += 1
            location_stats[loc_name]["episodes_used"].add(ep_num)
    
    # 转换为响应格式
    locations_list = []
    for loc_data in location_stats.values():
        locations_list.append(ScreenplayLocationStatsInfo(
            name=loc_data["name"],
            scene_count=loc_data["scene_count"],
            episodes_used=sorted(list(loc_data["episodes_used"])),
        ))
    
    # 按场景数排序
    locations_list.sort(key=lambda x: x.scene_count, reverse=True)
    
    return ScreenplayLocationsStatsResponse(
        success=True,
        message="获取地点统计成功",
        total_count=len(locations_list),
        locations=locations_list,
    )


# ============ 剧本生成 ============

def _run_screenplay_generation_sync(
    task_id: str,
    project_path: str,
    config: dict,
    progress_callback
):
    """同步执行剧本生成（在线程池中运行）"""
    from agents.screenplay_agent import ScreenplayAgent
    from core.domain import ScreenplayConfig
    
    # 创建完整配置
    screenplay_config = ScreenplayConfig(
        # 基础配置
        target_episodes=config.get("target_episodes", 12),
        episode_duration=config.get("episode_duration", 24),
        season_structure=config.get("season_structure", "single"),
        # 改编风格
        adaptation_style=config.get("adaptation_style", "condensed"),
        tone=config.get("tone", "faithful_to_source"),
        pacing_preference=config.get("pacing_preference", "moderate"),
        # 改编重点
        focus_areas=config.get("focus_areas", ["plot"]),
        de_emphasis_areas=config.get("de_emphasis_areas", []),
        # 角色配置
        main_characters=config.get("main_characters", []),
        focus_characters=config.get("focus_characters", []),
        reduce_characters=config.get("reduce_characters", []),
        # 特殊要求
        must_include_scenes=config.get("must_include_scenes", []),
        must_exclude_content=config.get("must_exclude_content", []),
        age_rating=config.get("age_rating", "teen"),
        custom_notes=config.get("custom_notes", ""),
        # 技术配置
        parallel_processing=config.get("parallel_processing", True),
        include_camera_notes=config.get("include_camera_notes", True),
        include_music_notes=config.get("include_music_notes", True),
        output_format=config.get("output_format", ["json"]),
    )
    
    # 创建 Agent，传递进度回调
    output_manager = OutputManager(project_path)
    agent = ScreenplayAgent(
        output_manager=output_manager,
        verbose=False,
        progress_callback=progress_callback
    )
    
    # 执行剧本生成（进度会通过 progress_callback 自动更新）
    return agent.process(screenplay_config=screenplay_config)


async def _run_screenplay_generation_task(
    task_id: str,
    project_path: str,
    config: dict
):
    """后台运行剧本生成任务"""
    manager = get_task_manager()
    progress_callback = create_progress_callback(task_id)
    
    try:
        manager.update_progress(task_id, 5, "正在初始化剧本生成...")
        
        # 在线程池中执行同步的剧本生成任务，避免阻塞事件循环
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,  # 使用默认线程池
            _run_screenplay_generation_sync,
            task_id,
            project_path,
            config,
            progress_callback
        )
        
        if result.get("success"):
            state = result.get("state", {})
            manager.complete_task(task_id, {
                "episodes_count": state.get("episodes_generated", 0),
                "total_scenes": state.get("total_scenes_extracted", 0),
                "strategy": state.get("strategy", ""),
                "output_file": result.get("result", {}).get("layer4_output", {}).get("screenplay_file"),
            })
        else:
            manager.fail_task(task_id, result.get("error", "剧本生成失败"))
    
    except Exception as e:
        manager.fail_task(task_id, str(e))


@router.post("/run", response_model=TaskCreateResponse, summary="运行剧本生成")
async def run_screenplay_generation(
    request: ScreenplayGenerateRequest = Body(...)
):
    """
    运行剧本生成（异步任务）
    
    创建一个后台任务来生成剧本，立即返回任务ID。
    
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
    running_task = manager.get_running_task(project_path, TaskType.SCREENPLAY_GENERATION)
    if running_task:
        raise HTTPException(
            status_code=409,
            detail=f"已有剧本生成任务正在运行: {running_task.task_id}"
        )
    
    # 创建任务
    task_id = manager.create_task(
        task_type=TaskType.SCREENPLAY_GENERATION,
        project_path=project_path
    )
    
    # 在后台启动任务
    config = request.model_dump()
    task = asyncio.create_task(
        _run_screenplay_generation_task(task_id, project_path, config)
    )
    manager.register_running_task(task_id, task)
    
    return TaskCreateResponse(
        success=True,
        message="剧本生成任务已创建，请通过任务ID获取进度",
        task_id=task_id,
        task_type=TaskTypeEnum.SCREENPLAY_GENERATION.value,
    )


@router.post("/run-sync", response_model=ScreenplayRunResponse, summary="同步运行剧本生成")
async def run_screenplay_generation_sync(
    request: ScreenplayGenerateRequest = Body(...)
):
    """
    同步运行剧本生成
    
    直接执行剧本生成，等待完成后返回结果。
    注意：此操作可能耗时较长，建议使用异步接口。
    """
    project_path = _get_project_path()
    
    try:
        from agents.screenplay_agent import ScreenplayAgent
        from core.domain import ScreenplayConfig
        
        # 创建完整配置
        screenplay_config = ScreenplayConfig(
            # 基础配置
            target_episodes=request.target_episodes,
            episode_duration=request.episode_duration,
            season_structure=request.season_structure,
            # 改编风格
            adaptation_style=request.adaptation_style,
            tone=request.tone,
            pacing_preference=request.pacing_preference,
            # 改编重点
            focus_areas=request.focus_areas,
            de_emphasis_areas=request.de_emphasis_areas,
            # 角色配置
            main_characters=request.main_characters,
            focus_characters=request.focus_characters,
            reduce_characters=request.reduce_characters,
            # 特殊要求
            must_include_scenes=request.must_include_scenes,
            must_exclude_content=request.must_exclude_content,
            age_rating=request.age_rating,
            custom_notes=request.custom_notes,
            # 技术配置
            parallel_processing=request.parallel_processing,
            include_camera_notes=request.include_camera_notes,
            include_music_notes=request.include_music_notes,
            output_format=request.output_format,
        )
        
        # 创建 Agent
        output_manager = OutputManager(str(project_path))
        agent = ScreenplayAgent(
            output_manager=output_manager,
            verbose=True
        )
        
        # 执行剧本生成
        result = agent.process(screenplay_config=screenplay_config)
        
        if result.get("success"):
            state = result.get("state", {})
            return ScreenplayRunResponse(
                success=True,
                message="剧本生成成功",
                episodes_count=state.get("episodes_generated", 0),
                total_scenes=state.get("total_scenes_extracted", 0),
                output_file=result.get("result", {}).get("layer4_output", {}).get("screenplay_file"),
            )
        else:
            return ScreenplayRunResponse(
                success=False,
                message=result.get("error", "剧本生成失败"),
            )
    
    except Exception as e:
        return ScreenplayRunResponse(
            success=False,
            message=f"剧本生成失败: {str(e)}",
        )


# ============ 更新操作 ============

@router.put("/episodes/{episode_number}", response_model=ScreenplayUpdateResponse, summary="更新集信息")
async def update_episode(
    episode_number: int = PathParam(..., ge=1, description="集数"),
    request: EpisodeUpdateRequest = Body(...),
):
    """
    更新单集的基本信息（标题、概要）
    """
    data, file_path = _load_screenplay_data()
    episodes = data.get("episodes", [])
    
    updated_fields = []
    for ep in episodes:
        if ep.get("episode_number") == episode_number:
            if request.title is not None:
                ep["title"] = request.title
                updated_fields.append("title")
            if request.summary is not None:
                ep["summary"] = request.summary
                updated_fields.append("summary")
            
            if updated_fields:
                _save_screenplay_data(data, file_path)
            
            return ScreenplayUpdateResponse(
                success=True,
                message=f"第{episode_number}集更新成功",
                updated_fields=updated_fields,
            )
    
    raise HTTPException(status_code=404, detail=f"第{episode_number}集不存在")


@router.put("/scenes/{global_scene_number}", response_model=ScreenplayUpdateResponse, summary="更新场景信息")
async def update_scene(
    global_scene_number: int = PathParam(..., ge=1, description="全局场景编号"),
    request: SceneUpdateRequest = Body(...),
):
    """
    更新单个场景的信息
    """
    data, file_path = _load_screenplay_data()
    episodes = data.get("episodes", [])
    
    updated_fields = []
    for ep in episodes:
        for scene in ep.get("scenes", []):
            if scene.get("global_scene_number") == global_scene_number:
                if request.description is not None:
                    scene["description"] = request.description
                    updated_fields.append("description")
                if request.action_lines is not None:
                    scene["action_lines"] = request.action_lines
                    updated_fields.append("action_lines")
                if request.pacing is not None:
                    scene["pacing"] = request.pacing
                    updated_fields.append("pacing")
                if request.importance is not None:
                    scene["importance"] = request.importance
                    updated_fields.append("importance")
                
                if updated_fields:
                    _save_screenplay_data(data, file_path)
                
                return ScreenplayUpdateResponse(
                    success=True,
                    message=f"场景 {global_scene_number} 更新成功",
                    updated_fields=updated_fields,
                )
    
    raise HTTPException(status_code=404, detail=f"场景 {global_scene_number} 不存在")


@router.delete("", response_model=ScreenplayUpdateResponse, summary="删除剧本数据")
async def delete_screenplay():
    """
    删除当前项目的剧本数据
    
    注意：此操作不可恢复
    """
    screenplay_file = _get_screenplay_file_path()
    
    if not screenplay_file.exists():
        raise HTTPException(status_code=404, detail="剧本数据不存在")
    
    try:
        import shutil
        screenplay_dir = screenplay_file.parent
        
        # 删除整个 phase2_screenplay 目录
        if screenplay_dir.exists():
            shutil.rmtree(screenplay_dir)
        
        return ScreenplayUpdateResponse(
            success=True,
            message="剧本数据已删除",
            updated_fields=["全部数据"],
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除剧本数据失败: {str(e)}"
        )

