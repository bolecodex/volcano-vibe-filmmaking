"""
角色管理 API

提供角色信息的查询和修改接口
"""
import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Path as PathParam

from ..models.schemas import (
    CharacterInfo,
    CharacterUpdate,
    CharactersListResponse,
    CharacterDetailResponse,
    CharacterUpdateResponse,
    CharacterRunResponse,
    RelationshipInfo,
    RelationshipUpdate,
    RelationshipsListResponse,
    RelationshipUpdateResponse,
    KeyDialogue,
    TaskCreateResponse,
    TaskTypeEnum,
)
from ..services.project_service import get_project_service
from ..services.agent_runner import AgentRunner
from ..services.task_manager import get_task_manager, TaskType, create_progress_callback

router = APIRouter()


def _get_characters_file_path() -> Path:
    """获取当前项目的 characters.json 文件路径"""
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    project_path = Path(current_project["project_path"])
    characters_file = project_path / "phase1_analysis" / "characters.json"
    
    return characters_file


def _load_characters_data() -> dict:
    """加载角色数据"""
    characters_file = _get_characters_file_path()
    
    if not characters_file.exists():
        raise HTTPException(
            status_code=404,
            detail="角色数据不存在，请先运行角色提取"
        )
    
    try:
        with open(characters_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"读取角色数据失败: {str(e)}"
        )


def _save_characters_data(data: dict):
    """保存角色数据"""
    characters_file = _get_characters_file_path()
    
    try:
        # 更新修改时间
        data["updated_at"] = datetime.now().isoformat()
        
        with open(characters_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"保存角色数据失败: {str(e)}"
        )


def _raw_to_character_info(raw: dict) -> CharacterInfo:
    """将原始数据转换为 CharacterInfo"""
    # 处理 key_dialogues
    key_dialogues = []
    for d in raw.get("key_dialogues", []):
        key_dialogues.append(KeyDialogue(
            text=d.get("text", ""),
            chapter=d.get("chapter", 0),
            context=d.get("context", "")
        ))
    
    return CharacterInfo(
        id=raw.get("id", ""),
        name=raw.get("name", ""),
        aliases=raw.get("aliases", []),
        type=raw.get("type", "minor"),
        gender=raw.get("gender"),
        species=raw.get("species"),
        affiliation=raw.get("affiliation"),
        title=raw.get("title"),
        appearance=raw.get("appearance"),
        personality=raw.get("personality", []),
        abilities=raw.get("abilities", []),
        background=raw.get("background"),
        is_refined=raw.get("is_refined", False),
        first_appearance=raw.get("first_appearance"),
        last_appearance=raw.get("last_appearance"),
        appearance_count=raw.get("appearance_count", 0),
        appearance_chapters=raw.get("appearance_chapters", []),
        dialogue_count=raw.get("dialogue_count", 0),
        key_dialogues=key_dialogues,
        character_arc=raw.get("character_arc"),
        design_prompt=raw.get("design_prompt"),
        design_notes=raw.get("design_notes"),
    )


def _character_info_to_raw(info: CharacterInfo) -> dict:
    """将 CharacterInfo 转换为原始数据"""
    return {
        "id": info.id,
        "name": info.name,
        "aliases": info.aliases,
        "type": info.type,
        "gender": info.gender,
        "species": info.species,
        "affiliation": info.affiliation,
        "title": info.title,
        "appearance": info.appearance,
        "personality": info.personality,
        "abilities": info.abilities,
        "background": info.background,
        "is_refined": info.is_refined,
        "first_appearance": info.first_appearance,
        "last_appearance": info.last_appearance,
        "appearance_count": info.appearance_count,
        "appearance_chapters": info.appearance_chapters,
        "dialogue_count": info.dialogue_count,
        "key_dialogues": [
            {"text": d.text, "chapter": d.chapter, "context": d.context}
            for d in info.key_dialogues
        ],
        "character_arc": info.character_arc,
        "design_prompt": info.design_prompt,
        "design_notes": info.design_notes,
    }


# ============ 分析执行接口 ============

async def _run_character_extraction_task(task_id: str, project_path: str):
    """
    角色提取任务执行函数（后台运行）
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
        
        # 运行角色分析
        result = await runner.run_character_extraction()
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            return
        
        if not result.get("success"):
            manager.fail_task(task_id, result.get("error", "角色分析失败"))
            return
        
        # 完成任务
        manager.complete_task(task_id, {
            "output_file": result.get("output_file"),
            "character_count": result.get("character_count"),
            "relationship_count": result.get("relationship_count"),
            "main_characters": result.get("main_characters"),
            "minor_characters": result.get("minor_characters")
        })
        
    except asyncio.CancelledError:
        manager.cancel_task(task_id)
    except Exception as e:
        manager.fail_task(task_id, str(e))


@router.post("/run", response_model=TaskCreateResponse, summary="运行角色分析")
async def run_character_analysis():
    """
    运行角色提取分析（异步任务）
    
    此操作会创建一个后台任务来分析小说中的角色信息，立即返回任务ID。
    
    分析内容包括：
    - 主要角色和次要角色
    - 角色外貌、性格、能力
    - 角色关系网络
    - 角色出场统计
    - 关键对白
    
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
    running_task = manager.get_running_task(project_path, TaskType.CHARACTER_EXTRACTION)
    if running_task:
        raise HTTPException(
            status_code=409,
            detail=f"已有角色分析任务正在运行: {running_task.task_id}"
        )
    
    # 创建任务
    task_id = manager.create_task(
        task_type=TaskType.CHARACTER_EXTRACTION,
        project_path=project_path
    )
    
    # 在后台启动任务
    task = asyncio.create_task(
        _run_character_extraction_task(task_id, project_path)
    )
    manager.register_running_task(task_id, task)
    
    return TaskCreateResponse(
        success=True,
        message="角色分析任务已创建，请通过任务ID获取进度",
        task_id=task_id,
        task_type=TaskTypeEnum.CHARACTER_EXTRACTION.value
    )


@router.post("/run-sync", response_model=CharacterRunResponse, summary="同步运行角色分析")
async def run_character_analysis_sync():
    """
    同步运行角色提取分析（阻塞式，用于测试或简单场景）
    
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
        
        # 运行角色分析
        result = await runner.run_character_extraction()
        
        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=result.get("error", "角色分析失败")
            )
        
        return CharacterRunResponse(
            success=True,
            message="角色分析完成",
            output_file=result.get("output_file"),
            character_count=result.get("character_count"),
            relationship_count=result.get("relationship_count")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"角色分析失败: {str(e)}"
        )


@router.get("/status", summary="获取角色分析状态")
async def get_character_analysis_status():
    """
    获取角色分析的状态
    
    返回是否已完成分析、分析时间等信息
    """
    characters_file = _get_characters_file_path()
    
    if not characters_file.exists():
        return {
            "success": True,
            "exists": False,
            "message": "角色尚未分析"
        }
    
    try:
        with open(characters_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        summary = data.get("summary", {})
        
        return {
            "success": True,
            "exists": True,
            "message": "角色已分析",
            "total_characters": summary.get("total_characters", 0),
            "main_characters_count": len(data.get("main_characters", [])),
            "minor_characters_count": len(data.get("minor_characters", [])),
            "total_relationships": summary.get("total_relationships", 0),
            "updated_at": data.get("updated_at"),
            "created_at": data.get("created_at")
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取分析状态失败: {str(e)}"
        )


# ============ 角色接口 ============

@router.get("", response_model=CharactersListResponse, summary="获取角色列表")
async def get_characters_list():
    """
    获取当前项目的角色列表
    
    返回所有提取的角色信息，包括主要角色和次要角色
    """
    data = _load_characters_data()
    
    main_characters = [
        _raw_to_character_info(c)
        for c in data.get("main_characters", [])
    ]
    
    minor_characters = [
        _raw_to_character_info(c)
        for c in data.get("minor_characters", [])
    ]
    
    return CharactersListResponse(
        success=True,
        message="获取角色列表成功",
        total_count=len(main_characters) + len(minor_characters),
        main_characters=main_characters,
        minor_characters=minor_characters,
        summary=data.get("summary")
    )


@router.get("/{character_id}", response_model=CharacterDetailResponse, summary="获取角色详情")
async def get_character_detail(
    character_id: str = PathParam(..., description="角色ID")
):
    """
    获取指定角色的详细信息
    
    - **character_id**: 角色的唯一标识
    """
    data = _load_characters_data()
    
    # 在主要角色中查找
    for c in data.get("main_characters", []):
        if c.get("id") == character_id:
            return CharacterDetailResponse(
                success=True,
                message="获取角色详情成功",
                character=_raw_to_character_info(c)
            )
    
    # 在次要角色中查找
    for c in data.get("minor_characters", []):
        if c.get("id") == character_id:
            return CharacterDetailResponse(
                success=True,
                message="获取角色详情成功",
                character=_raw_to_character_info(c)
            )
    
    raise HTTPException(
        status_code=404,
        detail=f"角色不存在: {character_id}"
    )


@router.put("/{character_id}", response_model=CharacterUpdateResponse, summary="更新角色信息")
async def update_character(
    character_id: str = PathParam(..., description="角色ID"),
    update_data: CharacterUpdate = None
):
    """
    更新指定角色的信息
    
    - **character_id**: 角色的唯一标识
    - **update_data**: 要更新的字段（只更新非空字段）
    
    可更新的字段包括：
    - name: 角色名称
    - aliases: 别名列表
    - type: 角色类型
    - gender: 性别
    - species: 种族
    - affiliation: 所属势力
    - title: 头衔/职位
    - appearance: 外貌描述
    - personality: 性格特点
    - abilities: 技能/能力
    - background: 背景故事
    - character_arc: 角色发展弧线
    - design_prompt: 角色设计提示词
    - design_notes: 设计备注
    """
    data = _load_characters_data()
    found = False
    updated_character = None
    
    # 在主要角色中查找并更新
    for i, c in enumerate(data.get("main_characters", [])):
        if c.get("id") == character_id:
            updated = _apply_character_update(c, update_data)
            data["main_characters"][i] = updated
            updated_character = _raw_to_character_info(updated)
            found = True
            break
    
    # 在次要角色中查找并更新
    if not found:
        for i, c in enumerate(data.get("minor_characters", [])):
            if c.get("id") == character_id:
                updated = _apply_character_update(c, update_data)
                data["minor_characters"][i] = updated
                updated_character = _raw_to_character_info(updated)
                found = True
                break
    
    if not found:
        raise HTTPException(
            status_code=404,
            detail=f"角色不存在: {character_id}"
        )
    
    # 保存数据
    _save_characters_data(data)
    
    return CharacterUpdateResponse(
        success=True,
        message="角色信息更新成功",
        character=updated_character
    )


def _apply_character_update(character: dict, update: CharacterUpdate) -> dict:
    """应用角色更新"""
    if update is None:
        return character
    
    update_dict = update.model_dump(exclude_none=True)
    
    for key, value in update_dict.items():
        character[key] = value
    
    return character


@router.delete("/{character_id}", summary="删除角色")
async def delete_character(
    character_id: str = PathParam(..., description="角色ID")
):
    """
    删除指定角色
    
    - **character_id**: 角色的唯一标识
    
    注意：删除角色会同时删除与该角色相关的所有关系
    """
    data = _load_characters_data()
    found = False
    
    # 在主要角色中查找并删除
    for i, c in enumerate(data.get("main_characters", [])):
        if c.get("id") == character_id:
            del data["main_characters"][i]
            found = True
            break
    
    # 在次要角色中查找并删除
    if not found:
        for i, c in enumerate(data.get("minor_characters", [])):
            if c.get("id") == character_id:
                del data["minor_characters"][i]
                found = True
                break
    
    if not found:
        raise HTTPException(
            status_code=404,
            detail=f"角色不存在: {character_id}"
        )
    
    # 删除相关关系
    if "relationships" in data:
        data["relationships"] = [
            r for r in data["relationships"]
            if r.get("from") != character_id and r.get("to") != character_id
        ]
    
    # 更新摘要
    if "summary" in data:
        data["summary"]["total_characters"] = (
            len(data.get("main_characters", [])) + 
            len(data.get("minor_characters", []))
        )
        data["summary"]["total_relationships"] = len(data.get("relationships", []))
    
    # 保存数据
    _save_characters_data(data)
    
    return {
        "success": True,
        "message": f"角色 {character_id} 删除成功"
    }


# ============ 关系接口 ============

@router.get("/relationships/list", response_model=RelationshipsListResponse, summary="获取关系列表")
async def get_relationships_list():
    """
    获取当前项目的角色关系列表
    """
    data = _load_characters_data()
    
    relationships = []
    for r in data.get("relationships", []):
        relationships.append(RelationshipInfo(
            **{"from": r.get("from", ""), "to": r.get("to", "")},
            type=r.get("type", "acquaintance"),
            description=r.get("description"),
            is_mutual=r.get("is_mutual", False),
            strength=r.get("strength", 1),
            start_chapter=r.get("start_chapter"),
            change_events=r.get("change_events", [])
        ))
    
    return RelationshipsListResponse(
        success=True,
        message="获取关系列表成功",
        total_count=len(relationships),
        relationships=relationships
    )


@router.put(
    "/relationships/{from_id}/{to_id}",
    response_model=RelationshipUpdateResponse,
    summary="更新关系信息"
)
async def update_relationship(
    from_id: str = PathParam(..., description="关系发起者ID"),
    to_id: str = PathParam(..., description="关系对象ID"),
    update_data: RelationshipUpdate = None
):
    """
    更新指定关系的信息
    
    - **from_id**: 关系发起者ID
    - **to_id**: 关系对象ID
    - **update_data**: 要更新的字段
    
    可更新的字段包括：
    - type: 关系类型
    - description: 关系描述
    - is_mutual: 是否双向
    - strength: 关系强度 (1-5)
    """
    data = _load_characters_data()
    found = False
    updated_relationship = None
    
    for i, r in enumerate(data.get("relationships", [])):
        if r.get("from") == from_id and r.get("to") == to_id:
            if update_data:
                update_dict = update_data.model_dump(exclude_none=True)
                for key, value in update_dict.items():
                    r[key] = value
            
            data["relationships"][i] = r
            updated_relationship = RelationshipInfo(
                **{"from": r.get("from", ""), "to": r.get("to", "")},
                type=r.get("type", "acquaintance"),
                description=r.get("description"),
                is_mutual=r.get("is_mutual", False),
                strength=r.get("strength", 1),
                start_chapter=r.get("start_chapter"),
                change_events=r.get("change_events", [])
            )
            found = True
            break
    
    if not found:
        raise HTTPException(
            status_code=404,
            detail=f"关系不存在: {from_id} -> {to_id}"
        )
    
    # 保存数据
    _save_characters_data(data)
    
    return RelationshipUpdateResponse(
        success=True,
        message="关系信息更新成功",
        relationship=updated_relationship
    )


@router.delete("/relationships/{from_id}/{to_id}", summary="删除关系")
async def delete_relationship(
    from_id: str = PathParam(..., description="关系发起者ID"),
    to_id: str = PathParam(..., description="关系对象ID")
):
    """
    删除指定关系
    
    - **from_id**: 关系发起者ID
    - **to_id**: 关系对象ID
    """
    data = _load_characters_data()
    found = False
    
    for i, r in enumerate(data.get("relationships", [])):
        if r.get("from") == from_id and r.get("to") == to_id:
            del data["relationships"][i]
            found = True
            break
    
    if not found:
        raise HTTPException(
            status_code=404,
            detail=f"关系不存在: {from_id} -> {to_id}"
        )
    
    # 更新摘要
    if "summary" in data:
        data["summary"]["total_relationships"] = len(data.get("relationships", []))
    
    # 保存数据
    _save_characters_data(data)
    
    return {
        "success": True,
        "message": f"关系 {from_id} -> {to_id} 删除成功"
    }


@router.post("/relationships", summary="添加新关系")
async def create_relationship(relationship: RelationshipInfo):
    """
    添加新的角色关系
    
    - **from**: 关系发起者ID
    - **to**: 关系对象ID
    - **type**: 关系类型
    - **description**: 关系描述
    - **is_mutual**: 是否双向
    - **strength**: 关系强度 (1-5)
    """
    data = _load_characters_data()
    
    from_id = relationship.from_character
    to_id = relationship.to_character
    
    # 检查角色是否存在
    all_character_ids = set()
    for c in data.get("main_characters", []):
        all_character_ids.add(c.get("id"))
    for c in data.get("minor_characters", []):
        all_character_ids.add(c.get("id"))
    
    if from_id not in all_character_ids:
        raise HTTPException(status_code=400, detail=f"角色不存在: {from_id}")
    if to_id not in all_character_ids:
        raise HTTPException(status_code=400, detail=f"角色不存在: {to_id}")
    
    # 检查关系是否已存在
    for r in data.get("relationships", []):
        if r.get("from") == from_id and r.get("to") == to_id:
            raise HTTPException(
                status_code=400,
                detail=f"关系已存在: {from_id} -> {to_id}"
            )
    
    # 添加新关系
    new_relationship = {
        "from": from_id,
        "to": to_id,
        "type": relationship.type,
        "description": relationship.description,
        "is_mutual": relationship.is_mutual,
        "strength": relationship.strength,
        "start_chapter": relationship.start_chapter,
        "change_events": relationship.change_events,
    }
    
    if "relationships" not in data:
        data["relationships"] = []
    
    data["relationships"].append(new_relationship)
    
    # 更新摘要
    if "summary" in data:
        data["summary"]["total_relationships"] = len(data["relationships"])
    
    # 保存数据
    _save_characters_data(data)
    
    return {
        "success": True,
        "message": f"关系 {from_id} -> {to_id} 添加成功",
        "relationship": new_relationship
    }

