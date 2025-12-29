"""
角色视觉管理 API

提供角色视觉数据的查询、修改、删除和生成接口
"""
import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Path as PathParam
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..models.responses import (
    CharacterVisualListResponse,
    CharacterVisualDetailResponse,
    CharacterVisualUpdateResponse,
    CharacterVisualDeleteResponse,
    CharacterVisualRegenerateResponse,
    CharacterVisualImagePathResponse,
    CharacterVisualStatisticsResponse,
    CharacterVisualExportResponse,
    CharacterVisualRunResponse,
    CharacterVisualSummaryInfo,
    CharacterVisualInfo,
    CharacterVisualImageInfo,
    TaskCreateResponse,
    TaskTypeEnum,
)
from ..services.project_service import get_project_service
from ..services.task_manager import get_task_manager, TaskType, create_progress_callback

# 添加父目录到路径以导入 agents
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core.state import OutputManager
from agents.character_visual_agent import CharacterVisualAgent

router = APIRouter()


# ============ 请求模型 ============

class PromptsUpdateRequest(BaseModel):
    """提示词更新请求"""
    portrait_cn: Optional[str] = Field(None, description="头像中文提示词")
    portrait_en: Optional[str] = Field(None, description="头像英文提示词")
    full_body_cn: Optional[str] = Field(None, description="全身照中文提示词")
    full_body_en: Optional[str] = Field(None, description="全身照英文提示词")


class RegenerateRequest(BaseModel):
    """重新生成请求"""
    output_types: list[str] = Field(
        default=["portrait", "full_body"],
        description="输出类型列表"
    )


class ExportRequest(BaseModel):
    """导出请求"""
    export_dir: Optional[str] = Field(None, description="导出目录路径")


# ============ 辅助函数 ============

def _get_project_path() -> Path:
    """获取当前项目路径"""
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    return Path(current_project["project_path"])


def _get_agent() -> CharacterVisualAgent:
    """获取 CharacterVisualAgent 实例"""
    project_path = _get_project_path()
    output_manager = OutputManager(str(project_path))
    return CharacterVisualAgent(output_manager=output_manager, verbose=False)


def _convert_to_visual_info(data: dict) -> CharacterVisualInfo:
    """将原始数据转换为 CharacterVisualInfo"""
    images = {}
    for img_type, img_data in data.get("images", {}).items():
        images[img_type] = CharacterVisualImageInfo(
            urls=img_data.get("urls", []),
            files=img_data.get("files", []),
            generation_type=img_data.get("generation_type", "txt2img"),
            success=img_data.get("success", True),
            error=img_data.get("error")
        )
    
    return CharacterVisualInfo(
        character_id=data.get("character_id", ""),
        character_name=data.get("character_name", ""),
        prompts=data.get("prompts"),
        images=images if images else None,
        status=data.get("status", "pending"),
        error=data.get("error"),
        started_at=data.get("started_at"),
        completed_at=data.get("completed_at")
    )


# ============ 状态接口 ============

@router.get("/status", response_model=CharacterVisualStatisticsResponse, summary="获取视觉生成状态")
async def get_visual_status():
    """
    获取角色视觉生成的状态和统计信息
    
    返回是否已完成生成、成功/失败数量等信息
    """
    try:
        agent = _get_agent()
        stats = agent.get_statistics()
        
        return CharacterVisualStatisticsResponse(
            success=True,
            message="获取状态成功",
            exists=stats.get("exists", False),
            total_characters=stats.get("total_characters", 0),
            success_count=stats.get("success_count", 0),
            failed_count=stats.get("failed_count", 0),
            portrait_count=stats.get("portrait_count", 0),
            full_body_count=stats.get("full_body_count", 0),
            generated_at=stats.get("generated_at")
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取状态失败: {str(e)}")


# ============ 列表接口 ============

@router.get("", response_model=CharacterVisualListResponse, summary="获取角色视觉列表")
async def get_visuals_list():
    """
    获取当前项目的角色视觉数据列表
    
    返回所有已生成的角色视觉摘要信息
    """
    try:
        agent = _get_agent()
        visuals = agent.get_all_visuals()
        
        summaries = [
            CharacterVisualSummaryInfo(
                character_name=v.get("character_name", ""),
                status=v.get("status", "pending"),
                has_portrait=bool(v.get("images", {}).get("portrait", {}).get("files")),
                has_full_body=bool(v.get("images", {}).get("full_body", {}).get("files"))
            )
            for v in visuals
        ]
        
        return CharacterVisualListResponse(
            success=True,
            message="获取视觉列表成功",
            total=len(summaries),
            visuals=summaries
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取视觉列表失败: {str(e)}")


# ============ 详情接口 ============

@router.get("/{character_name}", response_model=CharacterVisualDetailResponse, summary="获取角色视觉详情")
async def get_visual_detail(
    character_name: str = PathParam(..., description="角色名称")
):
    """
    获取指定角色的视觉数据详情
    
    - **character_name**: 角色名称
    """
    try:
        agent = _get_agent()
        visual = agent.get_visual_by_character(character_name)
        
        if not visual:
            raise HTTPException(status_code=404, detail=f"未找到角色视觉数据: {character_name}")
        
        return CharacterVisualDetailResponse(
            success=True,
            message="获取视觉详情成功",
            visual=_convert_to_visual_info(visual)
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取视觉详情失败: {str(e)}")


# ============ 更新接口 ============

@router.put("/{character_name}/prompts", response_model=CharacterVisualUpdateResponse, summary="更新角色提示词")
async def update_character_prompts(
    character_name: str = PathParam(..., description="角色名称"),
    update_data: PromptsUpdateRequest = None
):
    """
    更新指定角色的提示词
    
    - **character_name**: 角色名称
    - **update_data**: 要更新的提示词
    """
    try:
        agent = _get_agent()
        
        prompts = {}
        if update_data:
            update_dict = update_data.model_dump(exclude_none=True)
            prompts.update(update_dict)
        
        if not prompts:
            raise HTTPException(status_code=400, detail="没有提供要更新的提示词")
        
        result = agent.update_prompts(character_name, prompts)
        
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error", "更新失败"))
        
        return CharacterVisualUpdateResponse(
            success=True,
            message=result.get("message", "提示词更新成功"),
            character_name=character_name,
            prompts=prompts
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新提示词失败: {str(e)}")


# ============ 删除接口 ============

@router.delete("/{character_name}", response_model=CharacterVisualDeleteResponse, summary="删除角色视觉数据")
async def delete_character_visual(
    character_name: str = PathParam(..., description="角色名称")
):
    """
    删除指定角色的视觉数据（包括图像文件）
    
    - **character_name**: 角色名称
    """
    try:
        agent = _get_agent()
        result = agent.delete_visual(character_name)
        
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error", "删除失败"))
        
        return CharacterVisualDeleteResponse(
            success=True,
            message=result.get("message", "视觉数据删除成功"),
            character_name=character_name,
            deleted_files=result.get("deleted_files", [])
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除视觉数据失败: {str(e)}")


# ============ 重新生成接口 ============

@router.post("/{character_name}/regenerate", response_model=CharacterVisualRegenerateResponse, summary="重新生成角色图像")
async def regenerate_character_visual(
    character_name: str = PathParam(..., description="角色名称"),
    request: RegenerateRequest = None
):
    """
    重新生成指定角色的图像
    
    - **character_name**: 角色名称
    - **output_types**: 输出类型列表 (portrait, full_body)
    """
    try:
        agent = _get_agent()
        
        output_types = ["portrait", "full_body"]
        if request and request.output_types:
            output_types = request.output_types
        
        result = agent.regenerate_character(character_name, output_types)
        
        return CharacterVisualRegenerateResponse(
            success=result.get("success", False),
            message="重新生成完成" if result.get("success") else result.get("error", "重新生成失败"),
            character_name=character_name,
            status=result.get("status"),
            prompts=result.get("prompts"),
            images=result.get("images"),
            error=result.get("error")
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"重新生成失败: {str(e)}")


# ============ 图像文件接口 ============

@router.get("/{character_name}/image/{image_type}", summary="获取角色图像文件")
async def get_character_image(
    character_name: str = PathParam(..., description="角色名称"),
    image_type: str = PathParam(..., description="图像类型 (portrait / full_body)")
):
    """
    获取角色的图像文件
    
    - **character_name**: 角色名称
    - **image_type**: 图像类型 (portrait / full_body)
    
    返回图像文件
    """
    try:
        agent = _get_agent()
        path = agent.get_image_file(character_name, image_type)
        
        if not path:
            raise HTTPException(status_code=404, detail=f"未找到 {character_name} 的 {image_type} 图像")
        
        file_path = Path(path)
        if not file_path.exists():
            raise HTTPException(status_code=404, detail=f"图像文件不存在: {path}")
        
        return FileResponse(
            path=str(file_path),
            media_type="image/png" if file_path.suffix.lower() == ".png" else "image/jpeg",
            filename=file_path.name
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取图像失败: {str(e)}")


@router.get("/{character_name}/image-path/{image_type}", response_model=CharacterVisualImagePathResponse, summary="获取角色图像路径")
async def get_character_image_path(
    character_name: str = PathParam(..., description="角色名称"),
    image_type: str = PathParam(..., description="图像类型 (portrait / full_body)")
):
    """
    获取角色的图像文件路径
    
    - **character_name**: 角色名称
    - **image_type**: 图像类型 (portrait / full_body)
    """
    try:
        agent = _get_agent()
        path = agent.get_image_file(character_name, image_type)
        
        if not path:
            return CharacterVisualImagePathResponse(
                success=False,
                message=f"未找到 {character_name} 的 {image_type} 图像",
                character_name=character_name,
                image_type=image_type
            )
        
        return CharacterVisualImagePathResponse(
            success=True,
            message="获取图像路径成功",
            character_name=character_name,
            image_type=image_type,
            path=path
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取图像路径失败: {str(e)}")


# ============ 导出接口 ============

@router.post("/export", response_model=CharacterVisualExportResponse, summary="导出视觉数据")
async def export_visuals(request: ExportRequest = None):
    """
    导出所有角色视觉数据到指定目录
    
    - **export_dir**: 导出目录路径（可选，默认使用项目的 exports 目录）
    """
    try:
        agent = _get_agent()
        
        export_dir = None
        if request and request.export_dir:
            export_dir = request.export_dir
        
        result = agent.export_visuals(export_dir)
        
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error", "导出失败"))
        
        return CharacterVisualExportResponse(
            success=True,
            message="导出成功",
            export_dir=result.get("export_dir"),
            exported_files=result.get("exported_files", []),
            total_files=result.get("total_files", 0)
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")


# ============ 生成执行接口 ============

def _run_visual_generation_sync(task_id: str, project_path: str, generate_images: bool = True) -> dict:
    """
    角色视觉生成同步执行函数（在线程池中运行）
    """
    manager = get_task_manager()
    manager.start_task(task_id)
    
    output_manager = OutputManager(project_path)
    agent = CharacterVisualAgent(
        output_manager=output_manager,
        verbose=True,
        progress_callback=create_progress_callback(task_id)
    )
    
    result = agent.process(generate_images=generate_images)
    return result


async def _run_visual_generation_task(task_id: str, project_path: str, generate_images: bool = True):
    """
    角色视觉生成任务执行函数（后台运行）
    """
    manager = get_task_manager()
    
    try:
        result = await asyncio.to_thread(
            _run_visual_generation_sync,
            task_id,
            project_path,
            generate_images
        )
        
        if manager.is_cancelled(task_id):
            return
        
        if not result.get("success"):
            manager.fail_task(task_id, result.get("error", "视觉生成失败"))
            return
        
        inner_result = result.get("result", {})
        images_result = inner_result.get("images_result", {})
        
        manager.complete_task(task_id, {
            "total_characters": inner_result.get("target_characters", 0),
            "success_count": images_result.get("success", 0),
            "failed_count": images_result.get("failed", 0),
            "elapsed_time": images_result.get("elapsed_time"),
            "output_file": inner_result.get("save_result", {}).get("output_file")
        })
        
    except asyncio.CancelledError:
        manager.cancel_task(task_id)
    except Exception as e:
        manager.fail_task(task_id, str(e))


@router.post("/run", response_model=TaskCreateResponse, summary="运行角色视觉生成")
async def run_visual_generation(
    generate_images: bool = Query(True, description="是否生成图像")
):
    """
    运行角色视觉生成（异步任务）
    
    此操作会创建一个后台任务来生成角色视觉图像，立即返回任务ID。
    
    生成内容包括：
    - 角色头像 (portrait)
    - 角色全身照 (full_body)
    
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
    running_task = manager.get_running_task(project_path, TaskType.CHARACTER_VISUAL)
    if running_task:
        raise HTTPException(
            status_code=409,
            detail=f"已有角色视觉生成任务正在运行: {running_task.task_id}"
        )
    
    # 创建任务
    task_id = manager.create_task(
        task_type=TaskType.CHARACTER_VISUAL,
        project_path=project_path
    )
    
    # 在后台启动任务
    task = asyncio.create_task(
        _run_visual_generation_task(task_id, project_path, generate_images)
    )
    manager.register_running_task(task_id, task)
    
    return TaskCreateResponse(
        success=True,
        message="角色视觉生成任务已创建，请通过任务ID获取进度",
        task_id=task_id,
        task_type=TaskTypeEnum.CHARACTER_VISUAL.value
    )


@router.post("/run-sync", response_model=CharacterVisualRunResponse, summary="同步运行角色视觉生成")
async def run_visual_generation_sync(
    generate_images: bool = Query(True, description="是否生成图像")
):
    """
    同步运行角色视觉生成（阻塞式，用于测试或简单场景）
    
    注意：此接口会阻塞直到生成完成，可能需要较长时间。
    建议使用异步版本 POST /run
    """
    try:
        agent = _get_agent()
        result = agent.process(generate_images=generate_images)
        
        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=result.get("error", "视觉生成失败")
            )
        
        inner_result = result.get("result", {})
        images_result = inner_result.get("images_result", {})
        
        return CharacterVisualRunResponse(
            success=True,
            message="角色视觉生成完成",
            total_characters=inner_result.get("target_characters", 0),
            success_count=images_result.get("success", 0),
            failed_count=images_result.get("failed", 0),
            elapsed_time=images_result.get("elapsed_time"),
            output_file=inner_result.get("save_result", {}).get("output_file")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"角色视觉生成失败: {str(e)}"
        )

