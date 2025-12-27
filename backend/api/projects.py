"""
项目管理 API
"""
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Query, Path as PathParam
from typing import Optional
from pathlib import Path

from ..models.schemas import (
    ProjectOpen,
    ProjectStatus,
    ProjectInfo,
    ProjectResponse,
    RecentProjectsResponse,
    UploadResponse,
    SplitChaptersResponse,
    ChapterInfo,
    ChaptersListResponse,
    ChapterDetailResponse,
    ChapterCreate,
    ChapterUpdate,
    ChapterMerge,
    ChapterSplit,
    ChapterReorder,
    ChapterOperationResponse,
    ChapterBatchDeleteRequest
)
from ..services.project_service import get_project_service
from ..services.agent_runner import AgentRunner

router = APIRouter()


def _verify_current_project(project_path: str) -> Path:
    """
    验证项目路径是否是当前打开的项目（项目隔离）
    
    Args:
        project_path: 项目路径
        
    Returns:
        解析后的项目路径
        
    Raises:
        HTTPException: 如果不是当前打开的项目
    """
    from urllib.parse import unquote
    from pathlib import Path
    
    decoded_path = Path(unquote(project_path)).resolve()
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(
            status_code=400,
            detail="没有打开的项目，请先打开项目"
        )
    
    current_path = Path(current_project["project_path"]).resolve()
    if decoded_path != current_path:
        raise HTTPException(
            status_code=403,
            detail=f"项目隔离：只能操作当前打开的项目 ({current_path})，不能操作其他项目 ({decoded_path})"
        )
    
    return decoded_path


@router.get("/check", response_model=ProjectStatus, summary="检查项目状态")
async def check_project_status(
    path: str = Query(..., description="项目文件夹路径")
):
    """
    检查指定路径是否为有效的项目文件夹
    
    - **path**: 要检查的文件夹路径
    
    返回项目状态信息，包括是否存在、是否有配置文件等
    """
    service = get_project_service()
    status = service.check_project_status(path)
    return ProjectStatus(**status)


@router.post("/open", response_model=ProjectResponse, summary="打开项目")
async def open_project(data: ProjectOpen):
    """
    打开项目文件夹（支持自动切换项目）
    
    - **path**: 项目文件夹路径
    
    行为：
    - 如果已有其他项目打开，自动关闭当前项目并打开新项目
    - 检查目录是否存在
    - 如果目录已有 manifest.json → 加载已有项目
    - 如果目录为空或没有 manifest.json → 返回目录状态
    - 将目录设置为当前工作目录
    
    返回项目信息和目录状态
    """
    service = get_project_service()
    result = service.open_project_directory(path=data.path)
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    
    return ProjectResponse(
        success=True,
        message=result["message"],
        project=ProjectInfo(**result["project"]) if result.get("project") else None,
        project_path=result.get("project_path")
    )


@router.post("/close", response_model=ProjectResponse, summary="关闭当前项目")
async def close_project():
    """
    关闭当前打开的项目
    
    关闭后可以打开其他项目
    """
    service = get_project_service()
    result = service.close_project()
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    
    return ProjectResponse(
        success=True,
        message=result["message"],
        project=None,
        project_path=result.get("closed_project_path")
    )


@router.get("/current", response_model=ProjectResponse, summary="获取当前项目")
async def get_current_project():
    """
    获取当前打开的项目信息
    
    如果没有打开的项目，返回空
    """
    service = get_project_service()
    result = service.get_current_project()
    
    if result is None:
        return ProjectResponse(
            success=True,
            message="没有打开的项目",
            project=None,
            project_path=None
        )
    
    return ProjectResponse(
        success=result["success"],
        message=result["message"],
        project=ProjectInfo(**result["project"]) if result.get("project") else None,
        project_path=result.get("project_path")
    )


@router.get("/recent", response_model=RecentProjectsResponse, summary="获取最近项目")
async def get_recent_projects(limit: int = Query(10, ge=1, le=50)):
    """
    获取最近打开的项目列表
    
    - **limit**: 返回数量限制，默认10，最大50
    """
    service = get_project_service()
    projects = service.get_recent_projects(limit=limit)
    
    return RecentProjectsResponse(
        projects=[ProjectInfo(**p) for p in projects],
        total=len(projects)
    )


@router.post("/upload", response_model=UploadResponse, summary="上传小说文件")
async def upload_novel(
    file: UploadFile = File(..., description="小说文件 (.txt, .md)"),
    encoding: str = Form("utf-8", description="文件编码")
):
    """
    上传小说文件到当前打开的项目（项目隔离：只能操作当前打开的项目）
    
    - **file**: 小说文件
    - **encoding**: 文件编码，默认 utf-8
    
    支持的文件格式: .txt, .md
    """
    # 验证文件类型
    filename = file.filename or "novel.txt"
    if not filename.lower().endswith(('.txt', '.md')):
        raise HTTPException(
            status_code=400,
            detail="不支持的文件格式，请上传 .txt 或 .md 文件"
        )
    
    # 读取文件内容
    content = await file.read()
    
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="文件为空")
    
    # 文件大小限制 (50MB)
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="文件太大，最大支持 50MB")
    
    service = get_project_service()
    result = service.upload_novel(
        file_content=content,
        filename=filename,
        encoding=encoding
    )
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    
    return UploadResponse(
        success=True,
        message=result["message"],
        file_path=result.get("file_path"),
        file_size=result.get("file_size"),
        encoding=result.get("encoding"),
        project_path=result.get("project_path")
    )


from pydantic import BaseModel

class UploadByPathRequest(BaseModel):
    file_path: str
    encoding: str = "utf-8"


@router.post("/upload-by-path", response_model=UploadResponse, summary="通过路径上传小说文件")
async def upload_novel_by_path(request: UploadByPathRequest):
    """
    通过文件路径上传小说文件到当前打开的项目
    
    - **file_path**: 小说文件的完整路径
    - **encoding**: 文件编码，默认 utf-8
    
    支持的文件格式: .txt, .md
    """
    file_path = Path(request.file_path)
    
    # 验证文件存在
    if not file_path.exists():
        raise HTTPException(status_code=400, detail=f"文件不存在: {request.file_path}")
    
    # 验证文件类型
    if not file_path.name.lower().endswith(('.txt', '.md')):
        raise HTTPException(
            status_code=400,
            detail="不支持的文件格式，请选择 .txt 或 .md 文件"
        )
    
    # 读取文件内容
    try:
        with open(file_path, 'rb') as f:
            content = f.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"读取文件失败: {str(e)}")
    
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="文件为空")
    
    # 文件大小限制 (50MB)
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="文件太大，最大支持 50MB")
    
    service = get_project_service()
    result = service.upload_novel(
        file_content=content,
        filename=file_path.name,
        encoding=request.encoding
    )
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    
    return UploadResponse(
        success=True,
        message=result["message"],
        file_path=result.get("file_path"),
        file_size=result.get("file_size"),
        encoding=result.get("encoding"),
        project_path=result.get("project_path")
    )


async def _run_chapter_splitting(is_resplit: bool = False) -> SplitChaptersResponse:
    """
    执行章节切割的内部方法
    
    Args:
        is_resplit: 是否为重新切割
        
    Returns:
        SplitChaptersResponse
    """
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    project_path = current_project["project_path"]
    
    # 验证项目状态
    status = service.check_project_status(project_path)
    
    if not status["exists"]:
        raise HTTPException(status_code=404, detail="项目不存在")
    
    if not status["has_source"]:
        raise HTTPException(status_code=400, detail="请先上传小说文件")
    
    try:
        # 创建 AgentRunner
        runner = AgentRunner(
            project_path=project_path,
            llm_provider="openrouter",
            llm_model="deepseek/deepseek-chat"
        )
        
        # 运行章节切割
        result = await runner.run_chapter_splitting()
        
        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=result.get("error", "章节切割失败")
            )
        
        action_word = "重新切割" if is_resplit else "切割"
        return SplitChaptersResponse(
            success=True,
            message=f"章节{action_word}完成，共 {result.get('chapter_count', 0)} 章",
            chapter_count=result.get("chapter_count"),
            output_dir=result.get("output_dir"),
            review=result.get("review")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"章节切割失败: {str(e)}"
        )


@router.post("/split-chapters", response_model=SplitChaptersResponse, summary="切割章节")
async def split_chapters():
    """
    切割当前项目的小说章节（项目隔离：只能操作当前打开的项目）
    
    上传小说文件后，调用此接口开始切割章节。
    参考 splitter_agent_flow_diagram.md 文档中的流程。
    """
    return await _run_chapter_splitting(is_resplit=False)


@router.post("/resplit-chapters", response_model=SplitChaptersResponse, summary="重新切割章节")
async def resplit_chapters():
    """
    重新切割当前项目的小说章节（项目隔离：只能操作当前打开的项目）
    
    当之前的切割结果不满意时，可以调用此接口重新执行自动切割。
    会覆盖之前的切割结果。
    """
    return await _run_chapter_splitting(is_resplit=True)


# ============ 章节相关接口（统一使用 splitter_agent） ============

from schemas import OutputManager
from agents.splitter_agent import ChapterSplitter


def _get_chapter_splitter():
    """
    获取章节切割器实例
    
    Returns:
        ChapterSplitter 实例
        
    Raises:
        HTTPException: 如果没有打开的项目
    """
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    project_path = Path(current_project["project_path"])
    output_manager = OutputManager(str(project_path))
    
    return ChapterSplitter(output_manager)


# 注意：搜索和统计路由必须放在 /chapters/{chapter_index} 之前，否则会被拦截

@router.get("/chapters/search/{keyword}", response_model=dict, summary="搜索章节")
async def search_chapters(
    keyword: str = PathParam(..., min_length=1, description="搜索关键词")
):
    """
    在所有章节中搜索关键词（项目隔离：只能操作当前打开的项目）
    
    - **keyword**: 要搜索的关键词
    
    返回包含关键词的章节列表及匹配上下文
    """
    splitter = _get_chapter_splitter()
    result = splitter.search_chapters(keyword)
    
    if not result["success"]:
        raise HTTPException(
            status_code=500,
            detail=result.get("error", "搜索失败")
        )
    
    return result


@router.get("/chapters/statistics", response_model=dict, summary="章节统计")
async def get_chapters_statistics():
    """
    获取章节统计信息（项目隔离：只能操作当前打开的项目）
    
    返回：
    - 总章节数
    - 总字符数
    - 平均/最小/最大字符数
    - 最短/最长章节信息
    """
    splitter = _get_chapter_splitter()
    result = splitter.get_chapter_statistics()
    
    if not result["success"]:
        raise HTTPException(
            status_code=500,
            detail=result.get("error", "获取统计信息失败")
        )
    
    return result


@router.get("/chapters", response_model=ChaptersListResponse, summary="获取章节列表")
async def get_chapters_list():
    """
    获取当前项目的章节列表（项目隔离：只能操作当前打开的项目）
    
    返回所有切割后的章节基本信息，包括：
    - 章节索引、标题、字符数
    - 内容预览
    - 检测到的章节模式
    """
    splitter = _get_chapter_splitter()
    result = splitter.list_saved_chapters()
    
    if not result["success"]:
        return ChaptersListResponse(
            success=False,
            message=result.get("error", "章节尚未切割，请先执行章节切割"),
            total_count=0,
            total_chars=0,
            chapters=[]
        )
    
    # 构建章节列表
    chapters = []
    for ch in result.get("chapters", []):
        chapters.append(ChapterInfo(
            index=ch.get("index", 0),
            title=ch.get("title", ""),
            char_count=ch.get("char_count", 0),
            content_preview=None,  # list_saved_chapters 不返回预览
            status=None,
            issues=[]
        ))
    
    # 读取元数据获取更多信息
    metadata = splitter._load_metadata()
    
    return ChaptersListResponse(
        success=True,
        message="获取章节列表成功",
        total_count=result.get("total_chapters", len(chapters)),
        total_chars=result.get("total_chars", 0),
        detected_pattern=metadata.get("detected_pattern"),
        detected_pattern_name=metadata.get("detected_pattern_name"),
        chapters=chapters
    )


@router.get("/chapters/{chapter_index}", response_model=ChapterDetailResponse, summary="获取章节内容")
async def get_chapter_content(
    chapter_index: int = PathParam(..., ge=0, description="章节索引（从0开始）")
):
    """
    获取指定章节的完整内容（项目隔离：只能操作当前打开的项目）
    
    - **chapter_index**: 章节索引，从0开始
    
    返回章节的完整文本内容
    """
    splitter = _get_chapter_splitter()
    result = splitter.read_saved_chapter(chapter_index)
    
    if not result["success"]:
        raise HTTPException(
            status_code=404,
            detail=result.get("error", f"章节 {chapter_index} 不存在")
        )
    
    return ChapterDetailResponse(
        success=True,
        message="获取章节内容成功",
        chapter=ChapterInfo(
            index=result.get("index", chapter_index),
            title=result.get("title", ""),
            char_count=result.get("char_count", 0),
            content_preview=result.get("content", "")[:100] + "..." if len(result.get("content", "")) > 100 else result.get("content", ""),
            status=None,
            issues=[]
        ),
        content=result.get("content", ""),
        file_path=result.get("filepath", "")
    )


# ============ 章节管理接口（增删改）- 统一使用 splitter_agent ============

@router.post("/chapters", response_model=ChapterDetailResponse, summary="创建章节")
async def create_chapter(data: ChapterCreate):
    """
    创建新章节（项目隔离：只能操作当前打开的项目）
    
    - **title**: 章节标题
    - **content**: 章节内容
    - **insert_at**: 插入位置，不指定则添加到末尾
    
    注意：插入操作会导致后续章节的索引向后移动
    """
    splitter = _get_chapter_splitter()
    
    # 确定插入位置
    position = data.insert_at if data.insert_at is not None else None
    
    result = splitter.add_saved_chapter(
        title=data.title,
        content=data.content,
        position=position
    )
    
    if not result["success"]:
        raise HTTPException(
            status_code=500,
            detail=result.get("error", "创建章节失败")
        )
    
    return ChapterDetailResponse(
        success=True,
        message=f"章节创建成功，插入到位置 {result.get('index', 0)}",
        chapter=ChapterInfo(
            index=result.get("index", 0),
            title=result.get("title", data.title),
            char_count=result.get("char_count", len(data.content)),
            content_preview=data.content[:100] + "..." if len(data.content) > 100 else data.content,
            status="created",
            issues=[]
        ),
        content=data.content,
        file_path=result.get("filepath", "")
    )


@router.put("/chapters/{chapter_index}", response_model=ChapterDetailResponse, summary="更新章节")
async def update_chapter(
    chapter_index: int = PathParam(..., ge=0, description="章节索引"),
    data: ChapterUpdate = None
):
    """
    更新章节内容或标题（项目隔离：只能操作当前打开的项目）
    
    - **chapter_index**: 要更新的章节索引
    - **title**: 新标题（可选）
    - **content**: 新内容（可选）
    """
    if data is None:
        raise HTTPException(status_code=400, detail="请提供更新内容")
    
    splitter = _get_chapter_splitter()
    
    result = splitter.update_saved_chapter(
        index=chapter_index,
        new_title=data.title if data.title else None,
        new_content=data.content if data.content else None
    )
    
    if not result["success"]:
        raise HTTPException(
            status_code=404 if "不存在" in result.get("error", "") else 500,
            detail=result.get("error", "更新章节失败")
        )
    
    # 读取更新后的内容
    read_result = splitter.read_saved_chapter(chapter_index)
    content = read_result.get("content", "") if read_result["success"] else ""
    
    return ChapterDetailResponse(
        success=True,
        message=f"章节 {chapter_index} 更新成功",
        chapter=ChapterInfo(
            index=chapter_index,
            title=result.get("new_title", ""),
            char_count=result.get("new_char_count", 0),
            content_preview=content[:100] + "..." if len(content) > 100 else content,
            status="modified",
            issues=[]
        ),
        content=content,
        file_path=result.get("filepath", "")
    )


@router.delete("/chapters/{chapter_index}", response_model=ChapterOperationResponse, summary="删除章节")
async def delete_chapter(
    chapter_index: int = PathParam(..., ge=0, description="章节索引")
):
    """
    删除指定章节（项目隔离：只能操作当前打开的项目）
    
    - **chapter_index**: 要删除的章节索引
    
    注意：删除操作会导致后续章节的索引向前移动
    """
    splitter = _get_chapter_splitter()
    
    result = splitter.delete_saved_chapter(chapter_index, renumber=True)
    
    if not result["success"]:
        raise HTTPException(
            status_code=404 if "不存在" in result.get("error", "") else 500,
            detail=result.get("error", "删除章节失败")
        )
    
    return ChapterOperationResponse(
        success=True,
        message=f"章节 {chapter_index}「{result.get('deleted_title', '')}」已删除",
        affected_chapters=[chapter_index],
        total_count=result.get("remaining_chapters", 0)
    )


@router.delete("/chapters", response_model=ChapterOperationResponse, summary="批量删除章节")
async def batch_delete_chapters(data: ChapterBatchDeleteRequest):
    """
    批量删除多个章节（项目隔离：只能操作当前打开的项目）
    
    - **chapter_indices**: 要删除的章节索引列表
    
    注意：删除按从大到小的顺序执行，避免索引偏移问题
    """
    splitter = _get_chapter_splitter()
    
    # 去重并排序（从大到小删除）
    indices_to_delete = sorted(set(data.chapter_indices), reverse=True)
    deleted_titles = []
    
    for idx in indices_to_delete:
        result = splitter.delete_saved_chapter(idx, renumber=False)
        if result["success"]:
            deleted_titles.append(result.get("deleted_title", f"章节{idx}"))
    
    # 最后统一重新编号
    chapters_dir = splitter._get_chapters_dir()
    if chapters_dir.exists():
        chapter_files = sorted(chapters_dir.glob("chapter_*.md"))
        for i, f in enumerate(chapter_files):
            new_name = f"chapter_{i:03d}.md"
            if f.name != new_name:
                new_path = chapters_dir / new_name
                f.rename(new_path)
    
    # 更新元数据
    stats = splitter.get_chapter_statistics()
    
    return ChapterOperationResponse(
        success=True,
        message=f"已删除 {len(deleted_titles)} 个章节：{', '.join(deleted_titles)}",
        affected_chapters=sorted(data.chapter_indices),
        total_count=stats.get("total_chapters", 0) if stats.get("success") else 0
    )


@router.post("/chapters/merge", response_model=ChapterOperationResponse, summary="合并章节")
async def merge_chapters(data: ChapterMerge):
    """
    合并多个连续章节为一个章节（项目隔离：只能操作当前打开的项目）
    
    - **start_index**: 起始章节索引
    - **end_index**: 结束章节索引（包含）
    - **new_title**: 合并后的新标题，不指定则使用第一个章节标题
    
    示例：合并章节 2, 3, 4 → start_index=2, end_index=4
    """
    if data.start_index > data.end_index:
        raise HTTPException(
            status_code=400,
            detail=f"起始索引 {data.start_index} 不能大于结束索引 {data.end_index}"
        )
    
    splitter = _get_chapter_splitter()
    
    # 构建索引列表
    indices = list(range(data.start_index, data.end_index + 1))
    
    result = splitter.merge_saved_chapters(
        indices=indices,
        new_title=data.new_title
    )
    
    if not result["success"]:
        raise HTTPException(
            status_code=400 if "不相邻" in result.get("error", "") or "不存在" in result.get("error", "") else 500,
            detail=result.get("error", "合并章节失败")
        )
    
    original_titles = result.get("original_titles", [])
    new_title = result.get("new_title", original_titles[0] if original_titles else "")
    
    return ChapterOperationResponse(
        success=True,
        message=f"已合并 {len(indices)} 个章节「{', '.join(original_titles)}」为「{new_title}」",
        affected_chapters=indices,
        total_count=result.get("remaining_chapters", 0)
    )


@router.post("/chapters/split", response_model=ChapterOperationResponse, summary="拆分章节")
async def split_chapter(data: ChapterSplit):
    """
    将一个章节拆分为多个章节（项目隔离：只能操作当前打开的项目）
    
    - **chapter_index**: 要拆分的章节索引
    - **split_positions**: 拆分位置（字符偏移量列表）
    - **new_titles**: 拆分后的新标题列表（可选，长度应为拆分数量+1）
    
    示例：将章节在位置 1000 和 2000 处拆分 → split_positions=[1000, 2000]
    这将产生3个新章节：[0:1000], [1000:2000], [2000:]
    """
    splitter = _get_chapter_splitter()
    
    result = splitter.split_saved_chapter(
        index=data.chapter_index,
        split_positions=data.split_positions,
        new_titles=data.new_titles
    )
    
    if not result["success"]:
        # 根据错误类型返回不同的状态码
        error_msg = result.get("error", "拆分章节失败")
        if "不存在" in error_msg:
            raise HTTPException(status_code=404, detail=error_msg)
        else:
            raise HTTPException(status_code=400, detail=error_msg)
    
    return ChapterOperationResponse(
        success=True,
        message=f"已将「{result.get('original_title', '')}」拆分为 {result.get('split_count', 0)} 个章节",
        affected_chapters=result.get("affected_chapters", []),
        total_count=result.get("total_chapters", 0)
    )


@router.post("/chapters/reorder", response_model=ChapterOperationResponse, summary="重排章节")
async def reorder_chapter(data: ChapterReorder):
    """
    移动章节到新位置（项目隔离：只能操作当前打开的项目）
    
    - **from_index**: 原始位置索引
    - **to_index**: 目标位置索引
    
    示例：将章节 5 移动到位置 2 → from_index=5, to_index=2
    """
    splitter = _get_chapter_splitter()
    
    result = splitter.move_saved_chapter(
        from_index=data.from_index,
        to_index=data.to_index
    )
    
    if not result["success"]:
        error_msg = result.get("error", "移动章节失败")
        if "不存在" in error_msg:
            raise HTTPException(status_code=404, detail=error_msg)
        else:
            raise HTTPException(status_code=400, detail=error_msg)
    
    # 处理位置未变化的情况
    if result.get("message") == "章节位置未变化":
        return ChapterOperationResponse(
            success=True,
            message="章节位置未变化",
            affected_chapters=result.get("affected_chapters", [data.from_index]),
            total_count=None
        )
    
    return ChapterOperationResponse(
        success=True,
        message=f"已将「{result.get('title', '')}」从位置 {data.from_index} 移动到位置 {data.to_index}",
        affected_chapters=result.get("affected_chapters", []),
        total_count=result.get("total_chapters", 0)
    )


# 注意：这个通配符路由必须放在最后，否则会拦截其他路由
@router.get("/{project_path:path}", response_model=ProjectResponse, summary="获取项目详情")
async def get_project(project_path: str):
    """
    获取项目详细信息（项目隔离：只能查询当前打开的项目）
    
    - **project_path**: 项目路径（必须与当前打开的项目一致）
    """
    # 验证项目路径是否是当前打开的项目
    decoded_path = _verify_current_project(project_path)
    
    service = get_project_service()
    result = service.get_current_project()
    
    if result is None:
        raise HTTPException(status_code=404, detail="没有打开的项目")
    
    return ProjectResponse(
        success=True,
        message="获取成功",
        project=ProjectInfo(**result["project"]) if result.get("project") else None,
        project_path=result.get("project_path")
    )
