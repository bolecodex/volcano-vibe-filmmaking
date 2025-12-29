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
    
    增强版：提供详细的步骤进度和日志信息
    """
    import logging
    import traceback as tb_module
    import asyncio
    
    logger = logging.getLogger(__name__)
    manager = get_task_manager()
    
    def log_and_update(progress: int, message: str, log_level: str = "info"):
        """同时记录日志和更新进度"""
        manager.update_progress(task_id, progress, message)
        log_func = getattr(logger, log_level, logger.info)
        log_func(f"[Task {task_id}] {message}")
    
    try:
        manager.start_task(task_id)
        log_and_update(2, "🚀 任务已启动，正在初始化...")
        
        # 初始化
        log_and_update(5, "📦 正在加载项目配置...")
        output_manager = OutputManager(str(project_path))
        
        if manager.is_cancelled(task_id):
            logger.info(f"[Task {task_id}] 任务被取消（初始化阶段）")
            return
        
        log_and_update(8, "🤖 正在创建风格提取Agent...")
        agent = StyleAnchorAgent(output_manager=output_manager, verbose=True)
        extractor = agent.extractor
        
        log_and_update(10, f"🎯 选择执行模式: {mode}")
        
        # ========== 根据模式执行不同的流程 ==========
        
        if mode == "worldbuilding":
            # 世界观模式 - 详细步骤
            result = await _run_worldbuilding_mode(task_id, manager, extractor, log_and_update)
        elif mode == "quick":
            # 快速模式 - 章节抽样
            result = await _run_quick_mode(task_id, manager, extractor, log_and_update)
        else:
            # 自动模式 - 检测后选择
            result = await _run_auto_mode(task_id, manager, agent, extractor, log_and_update)
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            return
        
        if result.get("success"):
            log_and_update(100, "✅ 风格提取完成！")
            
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


async def _run_worldbuilding_mode(task_id: str, manager, extractor, log_and_update) -> Dict[str, Any]:
    """
    世界观模式 - 详细执行流程
    """
    import asyncio
    from core.domain import StyleAnchorState
    
    extractor.state = StyleAnchorState()
    
    log_and_update(15, "🌍 Step 1/5: 加载世界观数据...")
    
    def load_worldbuilding():
        return extractor.load_worldbuilding_data()
    
    wb_result = await asyncio.to_thread(load_worldbuilding)
    
    if manager.is_cancelled(task_id):
        return {"success": False, "error": "任务已取消"}
    
    if not wb_result.get("success"):
        error_msg = wb_result.get("error", "世界观数据加载失败")
        log_and_update(15, f"❌ 世界观加载失败: {error_msg}", "error")
        return {"success": False, "error": error_msg}
    
    novel_type = wb_result.get("novel_type", "未知")
    locations_count = wb_result.get("locations_count", 0)
    artifacts_count = wb_result.get("artifacts_count", 0)
    log_and_update(25, f"📖 世界观加载成功: 类型={novel_type}, 地点={locations_count}, 物品={artifacts_count}")
    
    # Step 2: 加载角色视觉档案
    log_and_update(30, "👥 Step 2/5: 加载角色视觉档案...")
    
    def load_characters():
        return extractor.load_character_visuals()
    
    char_result = await asyncio.to_thread(load_characters)
    
    if manager.is_cancelled(task_id):
        return {"success": False, "error": "任务已取消"}
    
    if char_result.get("success"):
        total_chars = char_result.get("total_characters", 0)
        visual_chars = char_result.get("characters_with_visual", 0)
        log_and_update(40, f"👤 角色加载成功: 总数={total_chars}, 有视觉档案={visual_chars}")
    else:
        log_and_update(40, "⚠️ 角色数据未找到（可选，继续执行）", "warning")
    
    # Step 3: 基于世界观合成风格锚点
    log_and_update(45, "🧩 Step 3/5: 基于世界观合成风格锚点（LLM调用）...")
    
    def synthesize():
        return extractor.synthesize_from_worldbuilding()
    
    synth_result = await asyncio.to_thread(synthesize)
    
    if manager.is_cancelled(task_id):
        return {"success": False, "error": "任务已取消"}
    
    if "error" in synth_result:
        error_msg = synth_result.get("error", "合成失败")
        log_and_update(50, f"❌ 风格合成失败: {error_msg}", "error")
        return {"success": False, "error": error_msg, "state": extractor.state.to_dict()}
    
    anchor_line = synth_result.get("anchor_line", "")[:50]  # 截断显示
    log_and_update(55, f"🎨 候选锚点生成: {anchor_line}...")
    
    # Step 4: 自检与修正
    log_and_update(60, "🔍 Step 4/5: 自检与修正...")
    
    validation_passed = False
    for i in range(3):
        if manager.is_cancelled(task_id):
            return {"success": False, "error": "任务已取消"}
        
        log_and_update(65 + i * 5, f"   验证中（第{i+1}次）...")
        
        def validate():
            return extractor.validate_style_anchor()
        
        v = await asyncio.to_thread(validate)
        
        if v.get("pass"):
            log_and_update(75, "✅ 验证通过！")
            validation_passed = True
            break
        
        violations = v.get("violations", [])
        log_and_update(70 + i * 5, f"⚠️ 未通过: {violations[:2]}...")  # 只显示前2个
        
        def fix():
            return extractor.fix_style_anchor()
        
        await asyncio.to_thread(fix)
    
    if not validation_passed:
        log_and_update(80, "⚠️ 验证未完全通过，继续保存")
    
    # 获取最终验证结果
    def final_validate():
        return extractor.validate_style_anchor()
    
    v_final = await asyncio.to_thread(final_validate)
    
    # Step 5: 保存结果
    log_and_update(85, "💾 Step 5/5: 保存结果...")
    
    def save():
        return extractor.save_results(md_filename="整体风格.md")
    
    save_result = await asyncio.to_thread(save)
    
    if "error" in save_result:
        log_and_update(90, f"❌ 保存失败: {save_result.get('error')}", "error")
        return {"success": False, "error": save_result.get("error"), "state": extractor.state.to_dict()}
    
    output_file = save_result.get("output_file", "")
    log_and_update(95, f"📄 保存成功: {output_file}")
    
    return {
        "success": True,
        "mode": "worldbuilding",
        "output_file": save_result.get("output_file"),
        "output_md_file": save_result.get("output_md_file"),
        "validation": v_final,
        "worldbuilding_info": wb_result,
        "character_info": char_result,
        "state": extractor.state.to_dict(),
    }


async def _run_quick_mode(task_id: str, manager, extractor, log_and_update) -> Dict[str, Any]:
    """
    快速模式 - 章节抽样执行流程
    """
    import asyncio
    from core.domain import StyleAnchorState
    
    extractor.state = StyleAnchorState()
    
    # Step 1: 加载章节
    log_and_update(15, "📂 Step 1/5: 加载章节目录...")
    
    def load_chapters():
        return extractor.load_chapters_from_project()
    
    try:
        load_result = await asyncio.to_thread(load_chapters)
        chapter_count = load_result.get("chapter_count", 0)
        log_and_update(25, f"📚 已加载 {chapter_count} 个章节")
    except Exception as e:
        log_and_update(20, f"❌ 章节加载失败: {str(e)}", "error")
        return {"success": False, "error": str(e)}
    
    if manager.is_cancelled(task_id):
        return {"success": False, "error": "任务已取消"}
    
    # Step 2: 抽样抽取风格线索
    log_and_update(30, "🔎 Step 2/5: 抽样抽取风格线索（LLM调用）...")
    
    def extract_signals():
        return extractor.extract_style_signals_sampled(strategy="auto", max_samples=3)
    
    signals_result = await asyncio.to_thread(extract_signals)
    
    if manager.is_cancelled(task_id):
        return {"success": False, "error": "任务已取消"}
    
    if "error" in signals_result:
        log_and_update(35, f"❌ 风格线索抽取失败: {signals_result.get('error')}", "error")
        return {"success": False, "error": signals_result.get("error"), "state": extractor.state.to_dict()}
    
    selected = signals_result.get("selected", [])
    processed = signals_result.get("processed", 0)
    failed = signals_result.get("failed", 0)
    log_and_update(45, f"📊 抽样完成: 章节={selected}, 成功={processed}, 失败={failed}")
    
    # Step 3: 生成风格锚点
    log_and_update(50, "🧩 Step 3/5: 生成风格锚点（LLM调用）...")
    
    def draft():
        return extractor.draft_style_anchor()
    
    draft_result = await asyncio.to_thread(draft)
    
    if manager.is_cancelled(task_id):
        return {"success": False, "error": "任务已取消"}
    
    if "error" in draft_result:
        log_and_update(55, f"❌ 锚点生成失败: {draft_result.get('error')}", "error")
        return {"success": False, "error": draft_result.get("error"), "state": extractor.state.to_dict()}
    
    anchor_line = draft_result.get("anchor_line", "")[:50]
    log_and_update(60, f"🎨 候选锚点: {anchor_line}...")
    
    # Step 4: 自检与修正
    log_and_update(65, "🔍 Step 4/5: 自检与修正...")
    
    validation_passed = False
    for i in range(3):
        if manager.is_cancelled(task_id):
            return {"success": False, "error": "任务已取消"}
        
        log_and_update(68 + i * 3, f"   验证中（第{i+1}次）...")
        
        def validate():
            return extractor.validate_style_anchor()
        
        v = await asyncio.to_thread(validate)
        
        if v.get("pass"):
            log_and_update(78, "✅ 验证通过！")
            validation_passed = True
            break
        
        violations = v.get("violations", [])
        log_and_update(70 + i * 3, f"⚠️ 未通过: {violations[:2]}...")
        
        def fix():
            return extractor.fix_style_anchor()
        
        await asyncio.to_thread(fix)
    
    if not validation_passed:
        log_and_update(80, "⚠️ 验证未完全通过，继续保存")
    
    def final_validate():
        return extractor.validate_style_anchor()
    
    v_final = await asyncio.to_thread(final_validate)
    
    # Step 5: 保存结果
    log_and_update(85, "💾 Step 5/5: 保存结果...")
    
    def save():
        return extractor.save_results(md_filename="整体风格.md")
    
    save_result = await asyncio.to_thread(save)
    
    if "error" in save_result:
        log_and_update(90, f"❌ 保存失败: {save_result.get('error')}", "error")
        return {"success": False, "error": save_result.get("error"), "state": extractor.state.to_dict()}
    
    log_and_update(95, f"📄 保存成功: {save_result.get('output_file')}")
    
    return {
        "success": True,
        "mode": "quick",
        "output_file": save_result.get("output_file"),
        "output_md_file": save_result.get("output_md_file"),
        "validation": v_final,
        "state": extractor.state.to_dict(),
    }


async def _run_auto_mode(task_id: str, manager, agent, extractor, log_and_update) -> Dict[str, Any]:
    """
    自动模式 - 检测依赖后选择最佳模式
    """
    import asyncio
    
    log_and_update(12, "📋 检测项目依赖...")
    
    def check_deps():
        return extractor.check_dependencies()
    
    deps = await asyncio.to_thread(check_deps)
    
    wb_exist = deps.get("worldbuilding_exist", False)
    char_exist = deps.get("characters_exist", False)
    chapters_exist = deps.get("chapters_exist", False)
    recommended = deps.get("recommended_mode", "legacy")
    
    log_and_update(15, f"🔍 依赖检测: 世界观={'✅' if wb_exist else '❌'}, 角色={'✅' if char_exist else '❌'}, 章节={'✅' if chapters_exist else '❌'}")
    
    if manager.is_cancelled(task_id):
        return {"success": False, "error": "任务已取消"}
    
    if recommended == "worldbuilding":
        log_and_update(18, "🚀 自动选择: 世界观模式（数据更完整）")
        return await _run_worldbuilding_mode(task_id, manager, extractor, log_and_update)
    elif chapters_exist:
        log_and_update(18, "🚀 自动选择: 章节抽样模式")
        return await _run_quick_mode(task_id, manager, extractor, log_and_update)
    else:
        error_msg = deps.get("recommendation", "无法处理：缺少必要数据")
        log_and_update(20, f"❌ {error_msg}", "error")
        return {"success": False, "error": error_msg}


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

