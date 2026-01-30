# -*- coding: utf-8 -*-
"""
[QUEUE] 剪辑草稿 API

提供剪辑工程文件的 RESTful 接口。

接口列表:
- GET    /drafts/{draft_id}              - 获取草稿详情
- POST   /drafts                         - 创建/获取草稿（首次进入自动初始化）
- PUT    /drafts/{draft_id}              - 更新草稿（实时保存）
- GET    /drafts/project/{project_id}    - 列出项目草稿
- DELETE /drafts/{draft_id}              - 删除草稿
- POST   /drafts/{draft_id}/duplicate    - 复制草稿
"""

from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.services.draft_service import (
    get_draft_service,
    DraftInfo,
    DraftContent,
)

router = APIRouter()


# ============================================================================
#                              请求/响应模型
# ============================================================================

class CreateDraftRequest(BaseModel):
    """创建草稿请求"""
    projectId: str = Field(..., description="项目 UUID")
    draftId: Optional[str] = Field(None, description="草稿 ID（可选，用于加载现有草稿）")
    name: Optional[str] = Field(None, description="草稿名称")


class UpdateDraftRequest(BaseModel):
    """更新草稿请求"""
    # 可选更新的字段
    name: Optional[str] = None
    canvas: Optional[Dict[str, Any]] = None
    clips: Optional[List[Dict[str, Any]]] = None
    subtitleTrack: Optional[List[Dict[str, Any]]] = None
    audioTrack: Optional[List[Dict[str, Any]]] = None
    timeline: Optional[Dict[str, Any]] = None
    exportConfig: Optional[Dict[str, Any]] = None


class DuplicateDraftRequest(BaseModel):
    """复制草稿请求"""
    name: Optional[str] = Field(None, description="新草稿名称")


class DraftResponse(BaseModel):
    """草稿响应（完整内容）"""
    success: bool
    message: str = ""
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class DraftListResponse(BaseModel):
    """草稿列表响应"""
    success: bool
    drafts: List[DraftInfo] = []
    total: int = 0


class OperationResponse(BaseModel):
    """操作响应"""
    success: bool
    message: str = ""
    error: Optional[str] = None
    version: Optional[int] = None
    updatedAt: Optional[str] = None


# ============================================================================
#                              API 接口
# ============================================================================

@router.post("", response_model=DraftResponse, summary="创建或获取草稿")
async def create_or_get_draft(request: CreateDraftRequest):
    """
    创建或获取草稿
    
    首次进入剪辑页面时调用此接口：
    - 如果提供 draftId 且存在，返回该草稿
    - 如果项目已有草稿，返回最新的草稿
    - 否则基于项目镜头数据创建新草稿
    
    返回完整的草稿工程内容。
    """
    try:
        service = get_draft_service()
        result = service.get_or_create_draft(
            project_uuid=request.projectId,
            draft_id=request.draftId,
            name=request.name
        )
        
        if "error" in result:
            return DraftResponse(
                success=False,
                error=result["error"]
            )
        
        return DraftResponse(
            success=True,
            message="草稿加载成功",
            data=result
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{draft_id}", response_model=DraftResponse, summary="获取草稿详情")
async def get_draft(draft_id: str):
    """
    获取草稿完整内容
    
    返回草稿的所有数据，包括 clips、timeline 等。
    """
    try:
        service = get_draft_service()
        result = service.load_draft(draft_id)
        
        if "error" in result:
            raise HTTPException(status_code=404, detail=result["error"])
        
        return DraftResponse(
            success=True,
            message="草稿加载成功",
            data=result
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{draft_id}", response_model=OperationResponse, summary="更新草稿")
async def update_draft(draft_id: str, request: UpdateDraftRequest):
    """
    更新草稿（实时保存）
    
    前端 debounce 后调用此接口。
    只需传递变更的字段，会与现有内容合并。
    
    支持的字段：
    - name: 草稿名称
    - canvas: 画布配置
    - clips: 时间轴片段
    - subtitleTrack: 字幕轨道
    - audioTrack: 音频轨道
    - timeline: 时间轴视图状态
    - exportConfig: 导出配置
    """
    try:
        service = get_draft_service()
        
        # 构建更新数据（只包含非 None 的字段）
        update_data = {}
        if request.name is not None:
            update_data["name"] = request.name
        if request.canvas is not None:
            update_data["canvas"] = request.canvas
        if request.clips is not None:
            update_data["clips"] = request.clips
        if request.subtitleTrack is not None:
            update_data["subtitleTrack"] = request.subtitleTrack
        if request.audioTrack is not None:
            update_data["audioTrack"] = request.audioTrack
        if request.timeline is not None:
            update_data["timeline"] = request.timeline
        if request.exportConfig is not None:
            update_data["exportConfig"] = request.exportConfig
        
        if not update_data:
            return OperationResponse(
                success=True,
                message="无需更新"
            )
        
        result = service.save_draft(draft_id, update_data)
        
        if not result.get("success"):
            return OperationResponse(
                success=False,
                error=result.get("error", "保存失败")
            )
        
        return OperationResponse(
            success=True,
            message=result.get("message", "草稿已保存"),
            version=result.get("version"),
            updatedAt=result.get("updatedAt")
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/project/{project_id}", response_model=DraftListResponse, summary="列出项目草稿")
async def list_project_drafts(project_id: str):
    """
    列出项目下所有草稿
    
    返回草稿列表（不含完整 clips 数据）。
    按更新时间倒序排列。
    """
    try:
        service = get_draft_service()
        drafts = service.list_project_drafts(project_id)
        
        return DraftListResponse(
            success=True,
            drafts=drafts,
            total=len(drafts)
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{draft_id}", response_model=OperationResponse, summary="删除草稿")
async def delete_draft(draft_id: str):
    """
    删除草稿
    
    软删除，标记为不活跃状态。
    """
    try:
        service = get_draft_service()
        result = service.delete_draft(draft_id)
        
        return OperationResponse(
            success=result.get("success", False),
            message=result.get("message", ""),
            error=result.get("error")
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{draft_id}/duplicate", response_model=DraftResponse, summary="复制草稿")
async def duplicate_draft(draft_id: str, request: DuplicateDraftRequest):
    """
    复制草稿
    
    创建草稿的副本，可选指定新名称。
    """
    try:
        service = get_draft_service()
        result = service.duplicate_draft(draft_id, request.name)
        
        if "error" in result:
            return DraftResponse(
                success=False,
                error=result["error"]
            )
        
        return DraftResponse(
            success=True,
            message="草稿复制成功",
            data=result
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
