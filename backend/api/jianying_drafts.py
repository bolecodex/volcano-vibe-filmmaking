# -*- coding: utf-8 -*-
"""
剪映草稿 API

提供剪映草稿的创建、加载、编辑和导出接口。
"""

import os
import platform
import logging
from typing import Optional, List
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.models.jianying_draft_models import (
    SimplifiedDraftView,
    AddClipRequest,
    UpdateClipRequest,
    ReorderClipsRequest,
    ExportRequest,
    ExportResponse,
    JianyingPathInfo,
    DetectPathResponse,
)
from backend.services.jianying_draft_adapter import get_jianying_draft_adapter
from backend.services.settings_service import get_setting, update_setting, create_setting

logger = logging.getLogger(__name__)

router = APIRouter()


# ============================================================================
#                              请求/响应模型
# ============================================================================

class LoadDraftRequest(BaseModel):
    """加载草稿请求"""
    project_id: str = Field(..., description="项目 ID")
    project_name: str = Field(..., description="项目名称")
    shot_assets: Optional[List[dict]] = Field(None, description="镜头素材列表")


class DraftResponse(BaseModel):
    """草稿响应"""
    success: bool = True
    data: Optional[SimplifiedDraftView] = None
    message: str = ""


class SetJianyingPathRequest(BaseModel):
    """设置剪映路径请求"""
    path: str = Field(..., description="剪映草稿路径")


# ============================================================================
#                              剪映路径配置 API
# ============================================================================

@router.get("/jianying-path", response_model=JianyingPathInfo)
async def get_jianying_path():
    """
    获取当前配置的剪映草稿路径
    
    返回路径信息及其有效性状态。
    """
    # 尝试从多个来源获取路径
    path = ""
    source = "default"
    
    # 1. 用户设置
    user_path = get_setting('jianying_draft_dir')
    if user_path:
        path = user_path
        source = "user"
    
    # 2. 环境变量
    elif os.environ.get('JIANYING_DRAFT_FOLDER'):
        path = os.environ['JIANYING_DRAFT_FOLDER']
        source = "env"
    
    # 3. 默认路径
    else:
        path = _get_default_jianying_path()
        source = "default"
    
    # 检查路径状态
    exists = os.path.exists(path) if path else False
    is_writable = os.access(path, os.W_OK) if exists else False
    
    # 生成状态消息
    if not path:
        message = "未配置剪映路径"
    elif not exists:
        message = "路径不存在，首次导出时将自动创建"
    elif not is_writable:
        message = "路径不可写，请检查权限"
    else:
        message = "路径有效，可正常导出到剪映"
    
    return JianyingPathInfo(
        path=path,
        exists=exists,
        is_writable=is_writable,
        source=source,
        message=message,
    )


@router.post("/jianying-path")
async def set_jianying_path(request: SetJianyingPathRequest):
    """
    设置剪映草稿路径
    
    保存用户配置的剪映草稿目录路径。
    """
    path = request.path.strip()
    
    if not path:
        raise HTTPException(status_code=400, detail="路径不能为空")
    
    # 尝试创建目录（如果不存在）
    try:
        os.makedirs(path, exist_ok=True)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"无法创建目录: {e}")
    
    # 检查写入权限
    if not os.access(path, os.W_OK):
        raise HTTPException(status_code=400, detail="目录不可写，请检查权限")
    
    # 保存配置
    existing = get_setting('jianying_draft_dir')
    if existing is None:
        # 创建新配置项
        success = create_setting(
            key='jianying_draft_dir',
            value=path,
            category='storage',
            label='剪映草稿路径',
            description='剪映草稿文件夹路径，导出时使用',
            is_secret=False,
            is_editable=True,
            sort_order=30,
        )
    else:
        success = update_setting('jianying_draft_dir', path)
    
    if not success:
        raise HTTPException(status_code=500, detail="保存配置失败")
    
    logger.info(f"[OK] 剪映路径已设置: {path}")
    
    return {
        "success": True,
        "message": "剪映路径设置成功",
        "path": path,
    }


@router.get("/jianying-path/detect", response_model=DetectPathResponse)
async def detect_jianying_path():
    """
    自动检测剪映安装路径
    
    根据操作系统检测常见的剪映草稿目录位置。
    """
    detected_path = _detect_jianying_path()
    
    if detected_path:
        return DetectPathResponse(
            found=True,
            path=detected_path,
            message="检测到剪映草稿目录",
        )
    else:
        return DetectPathResponse(
            found=False,
            path="",
            message="未检测到剪映草稿目录，请手动选择",
        )


def _get_default_jianying_path() -> str:
    """获取默认的剪映路径"""
    system = platform.system()
    
    if system == "Darwin":  # macOS
        return os.path.expanduser("~/Movies/JianyingPro Drafts")
    elif system == "Windows":
        local_app_data = os.environ.get('LOCALAPPDATA', '')
        if local_app_data:
            return os.path.join(local_app_data, "JianyingPro", "User Data", "Projects", "com.lveditor.draft")
    
    return ""


def _detect_jianying_path() -> Optional[str]:
    """检测剪映路径"""
    system = platform.system()
    candidates = []
    
    if system == "Darwin":  # macOS
        candidates = [
            os.path.expanduser("~/Movies/JianyingPro Drafts"),
            os.path.expanduser("~/Movies/CapCut/Drafts"),
            os.path.expanduser("~/Movies/JianyingPro/Drafts"),
        ]
    elif system == "Windows":
        local_app_data = os.environ.get('LOCALAPPDATA', '')
        if local_app_data:
            candidates = [
                os.path.join(local_app_data, "JianyingPro", "User Data", "Projects", "com.lveditor.draft"),
                os.path.join(local_app_data, "CapCut", "User Data", "Projects", "com.lveditor.draft"),
            ]
    
    for path in candidates:
        if os.path.exists(path) and os.path.isdir(path):
            return path
    
    return None


# ============================================================================
#                              草稿操作 API
# ============================================================================

@router.post("/load", response_model=DraftResponse)
async def load_or_create_draft(request: LoadDraftRequest):
    """
    加载或创建草稿
    
    如果项目已有草稿则加载，否则从镜头素材创建新草稿。
    """
    try:
        adapter = get_jianying_draft_adapter()
        
        view = adapter.load_or_create(
            project_id=request.project_id,
            project_name=request.project_name,
            shot_assets=request.shot_assets,
        )
        
        return DraftResponse(
            success=True,
            data=view,
            message="草稿加载成功",
        )
        
    except Exception as e:
        logger.error(f"❌ 加载草稿失败: {e}")
        return DraftResponse(
            success=False,
            data=None,
            message=str(e),
        )


@router.get("/{draft_id}", response_model=DraftResponse)
async def get_draft(draft_id: str):
    """
    获取草稿详情
    """
    try:
        adapter = get_jianying_draft_adapter()
        draft_path = Path(adapter.draft_folder) / draft_id / "draft_content.json"
        
        if not draft_path.exists():
            raise HTTPException(status_code=404, detail=f"草稿不存在: {draft_id}")
        
        view = adapter._load_draft(draft_id)
        
        return DraftResponse(
            success=True,
            data=view,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 获取草稿失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class DeleteDraftResponse(BaseModel):
    """删除草稿响应"""
    success: bool
    message: str


@router.delete("/{project_id}")
async def delete_draft(project_id: str):
    """
    删除项目草稿
    
    删除指定项目的草稿及其所有关联文件。
    """
    try:
        adapter = get_jianying_draft_adapter()
        success = adapter.delete_draft(project_id)
        
        if success:
            return DeleteDraftResponse(
                success=True,
                message="草稿已删除",
            )
        else:
            return DeleteDraftResponse(
                success=False,
                message="草稿不存在或删除失败",
            )
        
    except Exception as e:
        logger.error(f"❌ 删除草稿失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{draft_id}/clips", response_model=DraftResponse)
async def add_clip(draft_id: str, request: AddClipRequest):
    """
    添加片段
    """
    try:
        adapter = get_jianying_draft_adapter()
        
        # 验证草稿存在
        draft_path = Path(adapter.draft_folder) / draft_id / "draft_content.json"
        if not draft_path.exists():
            raise HTTPException(status_code=404, detail=f"草稿不存在: {draft_id}")
        
        # 验证源文件存在
        if not os.path.exists(request.source_path):
            raise HTTPException(status_code=400, detail=f"源文件不存在: {request.source_path}")
        
        view = adapter.add_clip(
            draft_id=draft_id,
            source_path=request.source_path,
            clip_type=request.type,
            duration=request.duration,
            insert_index=request.insert_index,
            shot_id=request.shot_id,
            scene_id=request.scene_id,
            shot_number=request.shot_number,
            thumbnail_url=request.thumbnail_url,
        )
        
        return DraftResponse(
            success=True,
            data=view,
            message="片段添加成功",
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 添加片段失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{draft_id}/clips/{clip_id}", response_model=DraftResponse)
async def remove_clip(draft_id: str, clip_id: str):
    """
    删除片段
    """
    try:
        adapter = get_jianying_draft_adapter()
        
        # 验证草稿存在
        draft_path = Path(adapter.draft_folder) / draft_id / "draft_content.json"
        if not draft_path.exists():
            raise HTTPException(status_code=404, detail=f"草稿不存在: {draft_id}")
        
        view = adapter.remove_clip(draft_id, clip_id)
        
        return DraftResponse(
            success=True,
            data=view,
            message="片段删除成功",
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 删除片段失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/{draft_id}/clips/{clip_id}", response_model=DraftResponse)
async def update_clip(draft_id: str, clip_id: str, request: UpdateClipRequest):
    """
    更新片段属性
    """
    try:
        adapter = get_jianying_draft_adapter()
        
        # 验证草稿存在
        draft_path = Path(adapter.draft_folder) / draft_id / "draft_content.json"
        if not draft_path.exists():
            raise HTTPException(status_code=404, detail=f"草稿不存在: {draft_id}")
        
        view = adapter.update_clip(
            draft_id=draft_id,
            clip_id=clip_id,
            duration=request.duration,
            speed=request.speed,
            volume=request.volume,
        )
        
        return DraftResponse(
            success=True,
            data=view,
            message="片段更新成功",
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 更新片段失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{draft_id}/reorder", response_model=DraftResponse)
async def reorder_clips(draft_id: str, request: ReorderClipsRequest):
    """
    重新排列片段顺序
    """
    try:
        adapter = get_jianying_draft_adapter()
        
        # 验证草稿存在
        draft_path = Path(adapter.draft_folder) / draft_id / "draft_content.json"
        if not draft_path.exists():
            raise HTTPException(status_code=404, detail=f"草稿不存在: {draft_id}")
        
        view = adapter.reorder_clips(draft_id, request.clip_ids)
        
        return DraftResponse(
            success=True,
            data=view,
            message="片段顺序已更新",
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 重排片段失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{draft_id}/export", response_model=ExportResponse)
async def export_to_jianying(draft_id: str, request: Optional[ExportRequest] = None):
    """
    导出草稿到剪映目录
    
    支持两种模式：
    - 绝对路径模式（推荐）：素材保持原位置，剪映直接引用
    - 复制模式：素材复制到剪映草稿目录
    """
    try:
        adapter = get_jianying_draft_adapter()
        
        # 验证草稿存在
        draft_path = Path(adapter.draft_folder) / draft_id / "draft_content.json"
        if not draft_path.exists():
            raise HTTPException(status_code=404, detail=f"草稿不存在: {draft_id}")
        
        # 解析请求参数
        use_absolute_paths = True
        validate_before_export = True
        target_folder = None
        
        if request:
            target_folder = request.target_folder
            use_absolute_paths = request.use_absolute_paths
            validate_before_export = request.validate_before_export
        
        # 获取目标路径
        if not target_folder:
            target_folder = get_setting('jianying_draft_dir')
            if not target_folder:
                target_folder = _get_default_jianying_path()
        
        if not target_folder:
            return ExportResponse(
                success=False,
                path="",
                message="未配置剪映草稿路径，请先在设置中配置",
            )
        
        # 确保目标目录存在
        os.makedirs(target_folder, exist_ok=True)
        
        # 执行验证（可选，返回报告）
        validation_report = None
        if validate_before_export:
            validation_report = adapter.validate_draft_materials(draft_id, auto_repair=True)
            logger.info(f"[QUEUE] 素材验证: 总计 {validation_report['total']}, "
                       f"修复 {len(validation_report['repaired'])}, "
                       f"失败 {len(validation_report['failed'])}")
        
        # 执行导出
        success, path, message = adapter.export_to_jianying(
            draft_id,
            target_folder,
            use_absolute_paths=use_absolute_paths,
            validate_before_export=False,  # 已经验证过了
        )
        
        return ExportResponse(
            success=success,
            path=path,
            message=message,
            validation_report=validation_report,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 导出失败: {e}")
        import traceback
        traceback.print_exc()
        return ExportResponse(
            success=False,
            path="",
            message=str(e),
        )


@router.get("/{draft_id}/path")
async def get_draft_path(draft_id: str):
    """
    获取草稿文件夹路径
    """
    adapter = get_jianying_draft_adapter()
    path = adapter.get_draft_path(draft_id)
    
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail=f"草稿不存在: {draft_id}")
    
    return {
        "success": True,
        "path": path,
    }
