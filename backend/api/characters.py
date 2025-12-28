"""
角色管理 API

提供角色信息的查询和修改接口

重构说明：
    所有角色的增删改查操作统一通过 CharacterExtractor 进行，
    确保与 Agent 工具层保持一致的数据处理逻辑。
"""
import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

from fastapi import APIRouter, HTTPException, Query, Path as PathParam

from ..models.schemas import (
    CharacterInfo,
    CharacterCreate,
    CharacterUpdate,
    CharactersListResponse,
    CharacterDetailResponse,
    CharacterUpdateResponse,
    CharacterCreateResponse,
    CharacterDeleteResponse,
    FilteredCharacterInfo,
    FilteredCharactersListResponse,
    CharacterRestoreResponse,
    CharacterRunResponse,
    RelationshipInfo,
    RelationshipUpdate,
    RelationshipsListResponse,
    RelationshipUpdateResponse,
    KeyDialogue,
    TaskCreateResponse,
    TaskTypeEnum,
)
from ..models.responses import VisualProfileInfo
from ..services.project_service import get_project_service
from ..services.agent_runner import AgentRunner
from ..services.task_manager import get_task_manager, TaskType, create_progress_callback

# 添加父目录到路径以导入 agents
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core.state import OutputManager, ArtifactType
from agents.character_agent import CharacterExtractor

router = APIRouter()


def _get_project_path() -> Path:
    """获取当前项目路径"""
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    return Path(current_project["project_path"])


def _get_characters_file_path() -> Path:
    """获取当前项目的 characters.json 文件路径"""
    project_path = _get_project_path()
    characters_file = project_path / "phase1_analysis" / "characters.json"
    return characters_file


def _get_character_extractor() -> Tuple[CharacterExtractor, dict]:
    """
    获取 CharacterExtractor 实例并加载已有数据
    
    Returns:
        (extractor, raw_data): 提取器实例和原始JSON数据
    """
    project_path = _get_project_path()
    characters_file = project_path / "phase1_analysis" / "characters.json"
    
    if not characters_file.exists():
        raise HTTPException(
            status_code=404,
            detail="角色数据不存在，请先运行角色提取"
        )
    
    # 创建 OutputManager 和 Extractor
    output_manager = OutputManager(str(project_path))
    extractor = CharacterExtractor(output_manager=output_manager)
    
    # 加载已有数据到 extractor 的 state
    try:
        with open(characters_file, 'r', encoding='utf-8') as f:
            raw_data = json.load(f)
        
        # 从 JSON 数据重建 CharacterState
        _load_characters_to_state(extractor, raw_data)
        
        return extractor, raw_data
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"读取角色数据失败: {str(e)}"
        )


def _load_characters_to_state(extractor: CharacterExtractor, data: dict):
    """
    从 JSON 数据加载角色到 extractor 的 state
    """
    from core.domain import Character, CharacterType, FilteredCharacter, Relationship, RelationType
    
    # 加载主要角色
    for char_data in data.get("main_characters", []):
        char = Character.from_dict(char_data)
        extractor.state.characters[char.id] = char
    
    # 加载配角
    for char_data in data.get("supporting_characters", []):
        char = Character.from_dict(char_data)
        extractor.state.characters[char.id] = char
    
    # 加载次要角色
    for char_data in data.get("minor_characters", []):
        char = Character.from_dict(char_data)
        extractor.state.characters[char.id] = char
    
    # 加载关系
    for rel_data in data.get("relationships", []):
        try:
            rel = Relationship.from_dict(rel_data)
            extractor.state.relationships.append(rel)
        except Exception:
            pass  # 跳过无效关系
    
    # 加载被过滤的角色
    for fc_data in data.get("filtered_characters", []):
        extractor.state.filtered_characters.append(FilteredCharacter(
            name=fc_data.get("name", ""),
            appearances=fc_data.get("appearances", 0),
            dialogues=fc_data.get("dialogues", 0),
            reason=fc_data.get("reason", "")
        ))
    
    # 设置章节目录
    extractor.state.chapters_dir = data.get("source")


def _load_characters_data() -> dict:
    """加载角色数据（兼容旧代码）"""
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
    """保存角色数据（兼容旧代码）"""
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


def _normalize_list_field(value, delimiter="、") -> list:
    """
    将字段值规范化为列表格式
    
    处理情况：
    - None -> []
    - 字符串 "a、b、c" -> ["a", "b", "c"]
    - 已是列表 -> 原样返回
    """
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        # 尝试用中文顿号分割，如果没有则用逗号
        if delimiter in value:
            return [item.strip() for item in value.split(delimiter) if item.strip()]
        elif "," in value:
            return [item.strip() for item in value.split(",") if item.strip()]
        elif "，" in value:
            return [item.strip() for item in value.split("，") if item.strip()]
        else:
            # 单个值也作为列表返回
            return [value.strip()] if value.strip() else []
    return []


def _generate_character_id(name: str) -> str:
    """根据角色名称生成唯一ID"""
    import hashlib
    return f"char_{hashlib.md5(name.encode('utf-8')).hexdigest()[:8]}"


def _raw_to_character_info(raw: dict) -> CharacterInfo:
    """
    将原始数据转换为 CharacterInfo
    
    标准字段：id, name, aliases, type, personality (列表), abilities (列表) 等
    """
    # 处理 key_dialogues
    key_dialogues = []
    for d in raw.get("key_dialogues", []):
        key_dialogues.append(KeyDialogue(
            text=d.get("text", ""),
            chapter=d.get("chapter", 0),
            context=d.get("context", "")
        ))
    
    # 获取角色名称
    name = raw.get("name", "")
    
    # 获取 ID（如果缺失则根据名称生成）
    char_id = raw.get("id") or _generate_character_id(name)
    
    # 获取 aliases（标准格式是列表）
    aliases = _normalize_list_field(raw.get("aliases"), delimiter="、")
    
    # 获取角色类型（标准字段是 "type"）
    char_type = raw.get("type", "minor")
    
    # 规范化列表字段（防御性处理：如果存储为字符串则转换为列表）
    personality = _normalize_list_field(raw.get("personality"), delimiter="、")
    abilities = _normalize_list_field(raw.get("abilities"), delimiter="、")
    
    appearance_chapters = raw.get("appearance_chapters", [])
    if not isinstance(appearance_chapters, list):
        appearance_chapters = []
    
    # 处理 visual_profile
    visual_profile = VisualProfileInfo.from_dict(raw.get("visual_profile"))
    
    return CharacterInfo(
        id=char_id,
        name=name,
        aliases=aliases,
        type=char_type,
        gender=raw.get("gender"),
        species=raw.get("species"),
        affiliation=raw.get("affiliation"),
        title=raw.get("title"),
        appearance=raw.get("appearance"),
        personality=personality,
        abilities=abilities,
        background=raw.get("background"),
        is_refined=raw.get("is_refined", False),
        first_appearance=raw.get("first_appearance"),
        last_appearance=raw.get("last_appearance"),
        appearance_count=raw.get("appearance_count", 0),
        appearance_chapters=appearance_chapters,
        dialogue_count=raw.get("dialogue_count", 0),
        key_dialogues=key_dialogues,
        character_arc=raw.get("character_arc"),
        design_prompt=raw.get("design_prompt"),
        design_notes=raw.get("design_notes"),
        visual_profile=visual_profile,
    )


def _character_info_to_raw(info: CharacterInfo) -> dict:
    """将 CharacterInfo 转换为原始数据"""
    result = {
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
    
    # 添加 visual_profile（如果存在）
    if info.visual_profile:
        result["visual_profile"] = info.visual_profile.model_dump(exclude_none=True)
    
    return result


# ============ 分析执行接口 ============

def _run_character_extraction_sync(task_id: str, project_path: str) -> dict:
    """
    角色提取同步执行函数（在线程池中运行）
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
    
    # 运行角色分析（同步调用异步函数）
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        result = loop.run_until_complete(runner.run_character_extraction())
    finally:
        loop.close()
    
    return result


async def _run_character_extraction_task(task_id: str, project_path: str):
    """
    角色提取任务执行函数（后台运行，使用线程池避免阻塞）
    """
    manager = get_task_manager()
    
    try:
        # 在线程池中执行耗时操作，不阻塞事件循环
        result = await asyncio.to_thread(
            _run_character_extraction_sync,
            task_id,
            project_path
        )
        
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

def _parse_characters_from_data(data: dict) -> tuple[list, list, list]:
    """
    从数据中解析角色列表
    
    标准格式: {"main_characters": [...], "supporting_characters": [...], "minor_characters": [...]}
    
    Returns:
        (main_characters, supporting_characters, minor_characters)
    """
    main_characters = data.get("main_characters", [])
    supporting_characters = data.get("supporting_characters", [])
    minor_characters = data.get("minor_characters", [])
    
    return main_characters, supporting_characters, minor_characters


@router.get("", response_model=CharactersListResponse, summary="获取角色列表")
async def get_characters_list():
    """
    获取当前项目的角色列表
    
    返回所有提取的角色信息，包括主要角色和次要角色
    """
    data = _load_characters_data()
    
    # 解析角色数据，兼容两种格式
    main_raw, supporting_raw, minor_raw = _parse_characters_from_data(data)
    
    # 转换为 CharacterInfo（主角 + 配角合并为 main_characters）
    main_characters = [
        _raw_to_character_info(c)
        for c in main_raw + supporting_raw
    ]
    
    minor_characters = [
        _raw_to_character_info(c)
        for c in minor_raw
    ]
    
    return CharactersListResponse(
        success=True,
        message="获取角色列表成功",
        total_count=len(main_characters) + len(minor_characters),
        main_characters=main_characters,
        minor_characters=minor_characters,
        summary=data.get("summary")
    )


def _find_character_by_id(data: dict, character_id: str) -> dict | None:
    """
    根据 ID 查找角色，兼容两种数据格式
    
    对于没有 id 字段的新格式数据，会根据名称生成 ID 进行匹配
    """
    main_raw, supporting_raw, minor_raw = _parse_characters_from_data(data)
    all_characters = main_raw + supporting_raw + minor_raw
    
    for c in all_characters:
        # 先检查原始 id 字段
        if c.get("id") == character_id:
            return c
        # 再检查根据名称生成的 ID
        name = c.get("name", "")
        if name and _generate_character_id(name) == character_id:
            return c
    
    return None


@router.get("/{character_id}", response_model=CharacterDetailResponse, summary="获取角色详情")
async def get_character_detail(
    character_id: str = PathParam(..., description="角色ID")
):
    """
    获取指定角色的详细信息
    
    - **character_id**: 角色的唯一标识
    """
    data = _load_characters_data()
    
    # 使用兼容两种格式的查找方法
    char = _find_character_by_id(data, character_id)
    
    if char:
        return CharacterDetailResponse(
            success=True,
            message="获取角色详情成功",
            character=_raw_to_character_info(char)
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


@router.delete("/{character_id}", response_model=CharacterDeleteResponse, summary="删除角色")
async def delete_character(
    character_id: str = PathParam(..., description="角色ID")
):
    """
    删除指定角色（统一调用 CharacterExtractor）
    
    - **character_id**: 角色的唯一标识
    
    注意：删除角色会同时删除与该角色相关的所有关系
    """
    try:
        extractor, _ = _get_character_extractor()
        
        # 使用 extractor 的方法删除角色
        result = extractor.delete_character(character_id)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("error", f"角色不存在: {character_id}")
            )
        
        # 保存更新后的数据
        extractor.save_results()
        
        return CharacterDeleteResponse(
            success=True,
            message=result.get("message", f"角色 {character_id} 删除成功"),
            deleted_character=result.get("deleted_character"),
            removed_relationships=result.get("removed_relationships", 0)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除角色失败: {str(e)}"
        )


@router.post("", response_model=CharacterCreateResponse, summary="创建角色")
async def create_character(character_data: CharacterCreate):
    """
    手动创建新角色（统一调用 CharacterExtractor）
    
    当自动提取遗漏了某个角色时，可以使用此接口手动添加。
    
    - **name**: 角色名称（必需）
    - **gender**: 性别
    - **species**: 种族
    - **appearance**: 外貌描述
    - **personality**: 性格特点列表
    - **background**: 背景故事
    - **character_type**: 角色类型
    - **aliases**: 别名列表
    - **affiliation**: 所属势力
    - **title**: 头衔/职位
    """
    try:
        extractor, _ = _get_character_extractor()
        
        # 使用 extractor 的方法创建角色
        result = extractor.create_character(
            name=character_data.name,
            gender=character_data.gender,
            species=character_data.species,
            appearance=character_data.appearance,
            personality=character_data.personality,
            background=character_data.background,
            character_type=character_data.character_type or "minor",
            aliases=character_data.aliases,
            affiliation=character_data.affiliation,
            title=character_data.title,
        )
        
        if not result.get("success"):
            return CharacterCreateResponse(
                success=False,
                message="创建角色失败",
                error=result.get("error")
            )
        
        # 保存更新后的数据
        extractor.save_results()
        
        # 转换角色信息为响应模型
        char_data = result.get("character", {})
        character_info = _raw_to_character_info(char_data) if char_data else None
        
        return CharacterCreateResponse(
            success=True,
            message=result.get("message", f"成功创建角色 '{character_data.name}'"),
            character_id=result.get("character_id"),
            character=character_info
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"创建角色失败: {str(e)}"
        )


# ============ 被过滤角色管理接口 ============

@router.get("/filtered/list", response_model=FilteredCharactersListResponse, summary="获取被过滤角色列表")
async def list_filtered_characters():
    """
    获取被过滤的角色列表（统一调用 CharacterExtractor）
    
    这些是在自动提取过程中因出场次数或对白数量不足而被过滤的角色。
    可以使用恢复接口将它们重新添加到角色列表中。
    """
    try:
        extractor, _ = _get_character_extractor()
        
        # 使用 extractor 的方法获取被过滤角色
        result = extractor.list_filtered_characters()
        
        # 转换为响应模型
        filtered_chars = [
            FilteredCharacterInfo(
                name=fc.get("name", ""),
                appearances=fc.get("appearances", 0),
                dialogues=fc.get("dialogues", 0),
                reason=fc.get("reason", "")
            )
            for fc in result.get("characters", [])
        ]
        
        return FilteredCharactersListResponse(
            success=True,
            message=f"共 {result.get('total', 0)} 个被过滤角色",
            total=result.get("total", 0),
            characters=filtered_chars
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取被过滤角色列表失败: {str(e)}"
        )


@router.post("/filtered/{name}/restore", response_model=CharacterRestoreResponse, summary="恢复被过滤角色")
async def restore_filtered_character(
    name: str = PathParam(..., description="被过滤角色的名称")
):
    """
    恢复被过滤的角色（统一调用 CharacterExtractor）
    
    将之前被自动过滤的一次性角色恢复到角色列表中。
    恢复后的角色信息有限，建议使用更新接口补充详细信息。
    
    - **name**: 被过滤角色的名称
    """
    try:
        extractor, _ = _get_character_extractor()
        
        # 使用 extractor 的方法恢复角色
        result = extractor.restore_filtered_character(name)
        
        if not result.get("success"):
            return CharacterRestoreResponse(
                success=False,
                message="恢复角色失败",
                error=result.get("error")
            )
        
        # 保存更新后的数据
        extractor.save_results()
        
        # 转换角色信息为响应模型
        char_data = result.get("character", {})
        character_info = _raw_to_character_info(char_data) if char_data else None
        
        return CharacterRestoreResponse(
            success=True,
            message=result.get("message", f"成功恢复角色 '{name}'"),
            character_id=result.get("character_id"),
            character=character_info,
            note=result.get("note")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"恢复角色失败: {str(e)}"
        )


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

