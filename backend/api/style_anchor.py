"""
风格锚点管理 API

提供风格锚点的查询、修改和管理接口

功能说明：
    - 获取风格锚点状态和详情
    - 更新风格锚点句和维度
    - 验证和修正风格锚点
    - 删除和重新生成风格锚点
    - 运行风格提取Agent
"""
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple, Dict, Any, List

from fastapi import APIRouter, HTTPException, Query, Path as PathParam
from pydantic import BaseModel, Field

from ..models.responses import (
    StyleAnchorInfo,
    StyleAnchorDimensionsInfo,
    StyleAnchorResponse,
    StyleAnchorStatusResponse,
    StyleAnchorUpdateResponse,
    StyleAnchorDimensionUpdateResponse,
    StyleAnchorDimensionsBatchUpdateResponse,
    StyleAnchorDeleteResponse,
    StyleAnchorValidateResponse,
    StyleAnchorRunResponse,
    TaskCreateResponse,
)
from ..models.types import TaskTypeEnum
from ..services.project_service import get_project_service
from ..services.task_manager import get_task_manager, TaskType, create_progress_callback

# 添加父目录到路径以导入 agents
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core.state import OutputManager
from agents.style_anchor_agent import StyleAnchorExtractor, StyleAnchorAgent

router = APIRouter()


# ============ 请求模型 ============

class StyleAnchorLineUpdate(BaseModel):
    """更新锚点句请求"""
    anchor_line: str = Field(..., description="新的锚点句（25-60字中文）")


class StyleAnchorDimensionUpdate(BaseModel):
    """更新单个维度请求"""
    dimension_key: str = Field(..., description="维度键名")
    dimension_value: str = Field(..., description="维度值")


class StyleAnchorDimensionsBatchUpdate(BaseModel):
    """批量更新维度请求"""
    main_style: Optional[str] = Field(None, description="主画风类别")
    art_mother: Optional[str] = Field(None, description="题材/美术母体")
    linework: Optional[str] = Field(None, description="线稿与形体倾向")
    coloring_texture: Optional[str] = Field(None, description="上色与质感")
    lighting: Optional[str] = Field(None, description="光线基调")
    color_palette: Optional[str] = Field(None, description="色彩倾向")
    clarity_detail: Optional[str] = Field(None, description="清晰度与细节")


class StyleAnchorConfidenceUpdate(BaseModel):
    """更新置信度请求"""
    confidence: float = Field(..., ge=0.0, le=1.0, description="置信度(0.0-1.0)")


# ============ 辅助函数 ============

def _get_project_path() -> Path:
    """获取当前项目路径"""
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    return Path(current_project["project_path"])


def _get_style_anchor_extractor() -> Tuple[StyleAnchorExtractor, Optional[dict]]:
    """
    获取 StyleAnchorExtractor 实例并尝试加载已有数据
    
    Returns:
        (extractor, raw_data): 提取器实例和原始JSON数据(可能为None)
    """
    project_path = _get_project_path()
    style_file = project_path / "phase1_analysis" / "style_anchor.json"
    
    # 创建 OutputManager 和 Extractor
    output_manager = OutputManager(str(project_path))
    extractor = StyleAnchorExtractor(output_manager=output_manager)
    
    raw_data = None
    if style_file.exists():
        try:
            with open(style_file, 'r', encoding='utf-8') as f:
                raw_data = json.load(f)
            # 加载到 extractor 状态
            extractor.load_saved_anchor()
        except Exception:
            pass  # 文件存在但读取失败，继续返回空的 extractor
    
    return extractor, raw_data


def _style_anchor_to_info(anchor_dict: dict) -> StyleAnchorInfo:
    """将锚点字典转换为 StyleAnchorInfo"""
    dimensions_dict = anchor_dict.get("dimensions", {})
    return StyleAnchorInfo(
        anchor_line=anchor_dict.get("anchor_line", ""),
        dimensions=StyleAnchorDimensionsInfo(
            main_style=dimensions_dict.get("main_style"),
            art_mother=dimensions_dict.get("art_mother"),
            linework=dimensions_dict.get("linework"),
            coloring_texture=dimensions_dict.get("coloring_texture"),
            lighting=dimensions_dict.get("lighting"),
            color_palette=dimensions_dict.get("color_palette"),
            clarity_detail=dimensions_dict.get("clarity_detail"),
        ),
        confidence=anchor_dict.get("confidence"),
        source_scope=anchor_dict.get("source_scope"),
        violations=anchor_dict.get("violations", []),
        fix_suggestions=anchor_dict.get("fix_suggestions", []),
    )


# ============ API 端点 ============

@router.get("/status", response_model=StyleAnchorStatusResponse, summary="获取风格锚点状态")
async def get_style_anchor_status():
    """
    获取风格锚点的状态信息
    
    返回是否存在、文件路径、修改时间等
    """
    try:
        extractor, _ = _get_style_anchor_extractor()
        status = extractor.get_style_anchor_status()
        
        return StyleAnchorStatusResponse(
            success=True,
            message="获取状态成功",
            exists=status.get("exists", False),
            json_file=status.get("json_file"),
            md_file=status.get("md_file"),
            in_memory=status.get("in_memory", False),
            file_size=status.get("file_size"),
            modified_at=status.get("modified_at"),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取状态失败: {str(e)}")


@router.get("", response_model=StyleAnchorResponse, summary="获取风格锚点")
async def get_style_anchor():
    """
    获取当前项目的风格锚点数据
    
    如果不存在则返回相应提示
    """
    try:
        extractor, raw_data = _get_style_anchor_extractor()
        
        if raw_data is None:
            return StyleAnchorResponse(
                success=False,
                message="风格锚点数据不存在，请先运行风格提取",
                style_anchor=None,
            )
        
        anchor_data = raw_data.get("style_anchor", {})
        
        return StyleAnchorResponse(
            success=True,
            message="获取风格锚点成功",
            style_anchor=_style_anchor_to_info(anchor_data),
            created_at=raw_data.get("created_at"),
            source=raw_data.get("source"),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取风格锚点失败: {str(e)}")


@router.put("/anchor-line", response_model=StyleAnchorUpdateResponse, summary="更新锚点句")
async def update_anchor_line(update_data: StyleAnchorLineUpdate):
    """
    更新风格锚点句
    
    - **anchor_line**: 新的锚点句（25-60字中文）
    """
    try:
        extractor, raw_data = _get_style_anchor_extractor()
        
        if raw_data is None:
            raise HTTPException(status_code=404, detail="风格锚点不存在，请先生成")
        
        result = extractor.update_anchor_line(update_data.anchor_line)
        
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error"))
        
        return StyleAnchorUpdateResponse(
            success=True,
            message=result.get("message", "锚点句已更新"),
            old_value=result.get("old_anchor_line"),
            new_value=result.get("new_anchor_line"),
            updated_field="anchor_line",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新锚点句失败: {str(e)}")


@router.put("/dimension", response_model=StyleAnchorDimensionUpdateResponse, summary="更新单个维度")
async def update_dimension(update_data: StyleAnchorDimensionUpdate):
    """
    更新单个风格维度
    
    - **dimension_key**: 维度键名 (main_style, art_mother, linework, coloring_texture, lighting, color_palette, clarity_detail)
    - **dimension_value**: 维度值
    """
    try:
        extractor, raw_data = _get_style_anchor_extractor()
        
        if raw_data is None:
            raise HTTPException(status_code=404, detail="风格锚点不存在，请先生成")
        
        result = extractor.update_dimension(update_data.dimension_key, update_data.dimension_value)
        
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error"))
        
        return StyleAnchorDimensionUpdateResponse(
            success=True,
            message=result.get("message", "维度已更新"),
            dimension_key=result.get("dimension_key"),
            old_value=result.get("old_value"),
            new_value=result.get("new_value"),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新维度失败: {str(e)}")


@router.put("/dimensions", response_model=StyleAnchorDimensionsBatchUpdateResponse, summary="批量更新维度")
async def update_dimensions_batch(update_data: StyleAnchorDimensionsBatchUpdate):
    """
    批量更新多个风格维度
    
    只传需要更新的字段，未传的字段保持不变
    """
    try:
        extractor, raw_data = _get_style_anchor_extractor()
        
        if raw_data is None:
            raise HTTPException(status_code=404, detail="风格锚点不存在，请先生成")
        
        # 构建更新字典
        dimensions_update = {}
        if update_data.main_style is not None:
            dimensions_update["main_style"] = update_data.main_style
        if update_data.art_mother is not None:
            dimensions_update["art_mother"] = update_data.art_mother
        if update_data.linework is not None:
            dimensions_update["linework"] = update_data.linework
        if update_data.coloring_texture is not None:
            dimensions_update["coloring_texture"] = update_data.coloring_texture
        if update_data.lighting is not None:
            dimensions_update["lighting"] = update_data.lighting
        if update_data.color_palette is not None:
            dimensions_update["color_palette"] = update_data.color_palette
        if update_data.clarity_detail is not None:
            dimensions_update["clarity_detail"] = update_data.clarity_detail
        
        if not dimensions_update:
            return StyleAnchorDimensionsBatchUpdateResponse(
                success=True,
                message="没有需要更新的维度",
                updated_dimensions=[],
                dimensions=None,
            )
        
        result = extractor.update_dimensions_batch(dimensions_update)
        
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error"))
        
        return StyleAnchorDimensionsBatchUpdateResponse(
            success=True,
            message=result.get("message", "维度已批量更新"),
            updated_dimensions=result.get("updated_dimensions", []),
            dimensions=result.get("dimensions"),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量更新维度失败: {str(e)}")


@router.put("/confidence", response_model=StyleAnchorUpdateResponse, summary="更新置信度")
async def update_confidence(update_data: StyleAnchorConfidenceUpdate):
    """
    更新风格锚点的置信度
    
    - **confidence**: 置信度值（0.0-1.0）
    """
    try:
        extractor, raw_data = _get_style_anchor_extractor()
        
        if raw_data is None:
            raise HTTPException(status_code=404, detail="风格锚点不存在，请先生成")
        
        result = extractor.update_confidence(update_data.confidence)
        
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error"))
        
        return StyleAnchorUpdateResponse(
            success=True,
            message=result.get("message", "置信度已更新"),
            old_value=str(result.get("old_confidence")),
            new_value=str(result.get("new_confidence")),
            updated_field="confidence",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新置信度失败: {str(e)}")


@router.post("/validate", response_model=StyleAnchorValidateResponse, summary="验证风格锚点")
async def validate_style_anchor():
    """
    验证当前风格锚点是否符合规范
    
    检查锚点句格式、必要维度、违规项等
    """
    try:
        extractor, raw_data = _get_style_anchor_extractor()
        
        if raw_data is None:
            raise HTTPException(status_code=404, detail="风格锚点不存在，请先生成")
        
        result = extractor.validate_style_anchor()
        
        return StyleAnchorValidateResponse(
            success=True,
            message="验证完成",
            passed=result.get("pass", False),
            violations=result.get("violations", []),
            missing_dimensions=result.get("missing_dimensions", []),
            fix_suggestions=result.get("fix_suggestions", []),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"验证失败: {str(e)}")


@router.post("/fix", response_model=StyleAnchorResponse, summary="修正风格锚点")
async def fix_style_anchor():
    """
    使用 LLM 修正当前风格锚点的违规项
    
    需要先运行验证并发现问题
    """
    try:
        extractor, raw_data = _get_style_anchor_extractor()
        
        if raw_data is None:
            raise HTTPException(status_code=404, detail="风格锚点不存在，请先生成")
        
        # 需要设置 LLM
        from core.config import create_llm
        extractor.set_llm(create_llm())
        
        result = extractor.fix_style_anchor()
        
        if "error" in result:
            raise HTTPException(status_code=400, detail=result.get("error"))
        
        return StyleAnchorResponse(
            success=True,
            message="锚点已修正" if result.get("status") != "already_pass" else "锚点已通过验证，无需修正",
            style_anchor=_style_anchor_to_info(result),
            created_at=datetime.now().isoformat(),
            source="fix",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"修正失败: {str(e)}")


@router.post("/regenerate", response_model=StyleAnchorResponse, summary="重新生成锚点句")
async def regenerate_anchor_line():
    """
    基于当前维度使用 LLM 重新生成锚点句
    
    保留维度不变，只重新生成锚点句
    """
    try:
        extractor, raw_data = _get_style_anchor_extractor()
        
        if raw_data is None:
            raise HTTPException(status_code=404, detail="风格锚点不存在，请先生成")
        
        # 需要设置 LLM
        from core.config import create_llm
        extractor.set_llm(create_llm())
        
        result = extractor.regenerate_anchor_line()
        
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error"))
        
        # 重新获取完整数据
        get_result = extractor.get_style_anchor()
        anchor_data = get_result.get("style_anchor", {})
        
        return StyleAnchorResponse(
            success=True,
            message="锚点句已重新生成",
            style_anchor=_style_anchor_to_info(anchor_data),
            created_at=datetime.now().isoformat(),
            source="regenerate",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"重新生成失败: {str(e)}")


@router.delete("", response_model=StyleAnchorDeleteResponse, summary="删除风格锚点")
async def delete_style_anchor():
    """
    删除风格锚点数据
    
    将删除 JSON 和 MD 文件
    """
    try:
        extractor, raw_data = _get_style_anchor_extractor()
        
        if raw_data is None:
            return StyleAnchorDeleteResponse(
                success=True,
                message="风格锚点不存在，无需删除",
                deleted_files=[],
            )
        
        result = extractor.delete_style_anchor()
        
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error"))
        
        return StyleAnchorDeleteResponse(
            success=True,
            message=result.get("message", "风格锚点已删除"),
            deleted_files=result.get("deleted_files", []),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除失败: {str(e)}")


async def _run_style_anchor_task(task_id: str, project_path: str, mode: str):
    """
    风格锚点提取任务执行函数（后台运行）
    """
    import logging
    import traceback as tb_module
    
    logger = logging.getLogger(__name__)
    manager = get_task_manager()
    
    try:
        manager.start_task(task_id)
        manager.update_progress(task_id, 5, "任务已启动...")
        
        manager.update_progress(task_id, 10, "正在初始化风格提取...")
        
        output_manager = OutputManager(str(project_path))
        agent = StyleAnchorAgent(output_manager=output_manager, verbose=True)
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            logger.info(f"[Task {task_id}] 任务被取消（初始化后）")
            return
        
        manager.update_progress(task_id, 20, f"使用 {mode} 模式提取风格...")
        
        # 在线程中运行同步的Agent处理
        import asyncio
        
        def run_extraction():
            if mode == "quick":
                return agent.process_quick()
            elif mode == "worldbuilding":
                return agent.process_from_worldbuilding()
            else:  # auto
                return agent.process_auto()
        
        result = await asyncio.to_thread(run_extraction)
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            return
        
        manager.update_progress(task_id, 90, "正在保存结果...")
        
        if result.get("success"):
            manager.update_progress(task_id, 100, "风格提取完成")
            
            anchor_line = result.get("state", {}).get("style_anchor", {}).get("anchor_line")
            output_file = result.get("output_file")
            
            manager.complete_task(task_id, {
                "success": True,
                "mode": mode,
                "anchor_line": anchor_line,
                "output_file": output_file,
            })
            logger.info(f"[Task {task_id}] 风格提取任务完成成功")
        else:
            error_msg = result.get("error", "风格提取失败")
            logger.error(f"[Task {task_id}] {error_msg}")
            manager.fail_task(task_id, error_msg)
            
    except asyncio.CancelledError:
        logger.info(f"[Task {task_id}] 任务被取消（CancelledError）")
        manager.cancel_task(task_id)
    except Exception as e:
        error_msg = str(e)
        logger.error(f"[Task {task_id}] 未预期的异常: {error_msg}\n{tb_module.format_exc()}")
        manager.fail_task(task_id, error_msg)


@router.post("/run", response_model=TaskCreateResponse, summary="运行风格提取（异步）")
async def run_style_anchor_extraction(
    mode: str = Query("auto", description="运行模式: auto(自动选择), quick(章节抽样), worldbuilding(世界观模式)")
):
    """
    异步运行风格锚点提取
    
    - **mode**: 运行模式
        - auto: 自动选择最佳模式（推荐）
        - quick: 章节抽样模式
        - worldbuilding: 基于世界观模式
    
    返回任务ID，可通过任务API查询进度
    """
    import asyncio
    
    try:
        project_path = _get_project_path()
        task_manager = get_task_manager()
        
        # 创建任务（只传task_type和project_path）
        task_id = task_manager.create_task(
            task_type=TaskType.STYLE_ANCHOR,
            project_path=str(project_path)
        )
        
        # 在后台启动任务
        task = asyncio.create_task(
            _run_style_anchor_task(task_id, str(project_path), mode)
        )
        task_manager.register_running_task(task_id, task)
        
        return TaskCreateResponse(
            success=True,
            message="风格提取任务已创建",
            task_id=task_id,
            task_type=TaskTypeEnum.STYLE_ANCHOR,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建任务失败: {str(e)}")


@router.post("/run/sync", response_model=StyleAnchorRunResponse, summary="运行风格提取（同步）")
async def run_style_anchor_extraction_sync(
    mode: str = Query("auto", description="运行模式: auto(自动选择), quick(章节抽样), worldbuilding(世界观模式)")
):
    """
    同步运行风格锚点提取（适用于快速测试，生产环境建议用异步）
    
    - **mode**: 运行模式
    """
    try:
        project_path = _get_project_path()
        output_manager = OutputManager(str(project_path))
        agent = StyleAnchorAgent(output_manager=output_manager, verbose=True)
        
        if mode == "quick":
            result = agent.process_quick()
        elif mode == "worldbuilding":
            result = agent.process_from_worldbuilding()
        else:  # auto
            result = agent.process_auto()
        
        if result.get("success"):
            state = result.get("state", {})
            anchor = state.get("style_anchor", {})
            return StyleAnchorRunResponse(
                success=True,
                message="风格提取完成",
                mode=mode,
                anchor_line=anchor.get("anchor_line") if anchor else None,
                output_file=result.get("output_file"),
            )
        else:
            return StyleAnchorRunResponse(
                success=False,
                message=result.get("error", "风格提取失败"),
                mode=mode,
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"风格提取失败: {str(e)}")


@router.get("/dependencies", summary="检查依赖项")
async def check_dependencies():
    """
    检查风格提取的依赖项
    
    返回世界观数据、角色数据、章节文件的存在状态和推荐的处理模式
    """
    try:
        extractor, _ = _get_style_anchor_extractor()
        result = extractor.check_dependencies()
        
        return {
            "success": True,
            "message": "依赖检查完成",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"检查依赖失败: {str(e)}")

