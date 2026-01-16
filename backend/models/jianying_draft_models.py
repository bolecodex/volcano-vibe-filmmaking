# -*- coding: utf-8 -*-
"""
剪映草稿数据模型

定义前端使用的简化草稿视图格式，与剪映原生格式解耦。
"""

from typing import Optional, List, Literal
from pydantic import BaseModel, Field


# ============================================================================
#                              画布配置
# ============================================================================

class CanvasConfig(BaseModel):
    """画布配置"""
    width: int = 1920
    height: int = 1080
    fps: int = 30
    aspect_ratio: str = "16:9"


# ============================================================================
#                              简化片段格式
# ============================================================================

class SimplifiedClip(BaseModel):
    """简化的视频/图片片段格式"""
    id: str = Field(..., description="片段 ID（对应剪映 segment.id）")
    material_id: str = Field(..., description="素材 ID（对应剪映 material_id）")
    type: Literal['image', 'video'] = Field(..., description="片段类型")
    start_time: int = Field(..., description="起始时间（微秒）")
    duration: int = Field(..., description="持续时间（微秒）")
    
    # 显示用
    thumbnail_url: str = Field("", description="缩略图 URL")
    source_path: str = Field("", description="源文件路径")
    
    # 项目关联（可选）
    shot_id: Optional[int] = Field(None, description="关联的镜头 ID")
    scene_id: Optional[int] = Field(None, description="关联的场景 ID")
    shot_number: Optional[int] = Field(None, description="镜头序号")
    
    # 属性
    speed: float = Field(1.0, description="播放速度")
    volume: float = Field(1.0, description="音量 (0-1)")
    has_audio: bool = Field(True, description="是否有音频")


class SimplifiedSubtitle(BaseModel):
    """简化的字幕格式"""
    id: str = Field(..., description="字幕 ID")
    text: str = Field(..., description="字幕文本")
    start_time: int = Field(..., description="起始时间（微秒）")
    duration: int = Field(..., description="持续时间（微秒）")
    
    # 样式
    font_size: float = Field(8.0, description="字体大小")
    color: str = Field("#FFFFFF", description="字体颜色")
    position_y: float = Field(-0.8, description="垂直位置 (-1 到 1)")
    
    # 来源
    speaker: Optional[str] = Field(None, description="说话人")
    dialogue_type: Optional[str] = Field(None, description="对白类型")


class SimplifiedAudio(BaseModel):
    """简化的音频格式"""
    id: str = Field(..., description="音频 ID")
    material_id: str = Field(..., description="素材 ID")
    start_time: int = Field(..., description="起始时间（微秒）")
    duration: int = Field(..., description="持续时间（微秒）")
    source_path: str = Field("", description="源文件路径")
    volume: float = Field(1.0, description="音量")
    name: Optional[str] = Field(None, description="音频名称")


# ============================================================================
#                              简化草稿视图
# ============================================================================

class SimplifiedDraftView(BaseModel):
    """
    前端使用的简化草稿视图格式
    
    这是后端返回给前端的数据格式，与剪映原生格式解耦。
    后端负责在两种格式之间进行转换。
    """
    # 草稿标识
    draft_id: str = Field(..., description="草稿唯一 ID")
    draft_name: str = Field(..., description="草稿名称")
    draft_path: str = Field(..., description="草稿文件夹路径")
    
    # 画布配置
    canvas: CanvasConfig = Field(default_factory=CanvasConfig)
    
    # 轨道数据
    clips: List[SimplifiedClip] = Field(default_factory=list, description="视频/图片片段")
    subtitles: List[SimplifiedSubtitle] = Field(default_factory=list, description="字幕")
    audios: List[SimplifiedAudio] = Field(default_factory=list, description="音频")
    
    # 统计
    total_duration: int = Field(0, description="总时长（微秒）")
    clip_count: int = Field(0, description="片段数量")
    
    # 时间戳
    created_at: str = Field("", description="创建时间")
    updated_at: str = Field("", description="更新时间")
    
    # 项目关联
    project_id: Optional[str] = Field(None, description="关联的项目 ID")


# ============================================================================
#                              API 请求/响应模型
# ============================================================================

class AddClipRequest(BaseModel):
    """添加片段请求"""
    type: Literal['image', 'video'] = Field(..., description="片段类型")
    source_path: str = Field(..., description="源文件路径")
    duration: Optional[int] = Field(None, description="持续时间（微秒），图片必填")
    insert_index: int = Field(-1, description="插入位置，-1 表示末尾")
    
    # 可选的项目关联
    shot_id: Optional[int] = None
    scene_id: Optional[int] = None
    shot_number: Optional[int] = None
    thumbnail_url: Optional[str] = None


class UpdateClipRequest(BaseModel):
    """更新片段请求"""
    duration: Optional[int] = Field(None, description="持续时间（微秒）")
    speed: Optional[float] = Field(None, description="播放速度")
    volume: Optional[float] = Field(None, description="音量")


class ReorderClipsRequest(BaseModel):
    """重排片段请求"""
    clip_ids: List[str] = Field(..., description="按新顺序排列的片段 ID 列表")


class AddSubtitleRequest(BaseModel):
    """添加字幕请求"""
    text: str = Field(..., description="字幕文本")
    start_time: int = Field(..., description="起始时间（微秒）")
    duration: int = Field(..., description="持续时间（微秒）")
    speaker: Optional[str] = None
    dialogue_type: Optional[str] = None


class ExportRequest(BaseModel):
    """导出请求"""
    target_folder: Optional[str] = Field(None, description="目标文件夹，不传使用配置的剪映路径")
    use_absolute_paths: bool = Field(False, description="使用绝对路径引用（已废弃，默认复制模式）")
    validate_before_export: bool = Field(True, description="导出前验证素材完整性")


class ExportResponse(BaseModel):
    """导出响应"""
    success: bool
    path: str = Field("", description="导出的草稿路径")
    message: str = ""
    validation_report: Optional[dict] = Field(None, description="素材验证报告")


class JianyingPathInfo(BaseModel):
    """剪映路径信息"""
    path: str = Field("", description="当前配置的路径")
    exists: bool = Field(False, description="路径是否存在")
    is_writable: bool = Field(False, description="是否可写")
    source: Literal['user', 'env', 'default', 'detected'] = Field(
        'default', description="配置来源"
    )
    message: str = Field("", description="状态消息")


class DetectPathResponse(BaseModel):
    """自动检测路径响应"""
    found: bool = Field(False, description="是否找到剪映路径")
    path: str = Field("", description="检测到的路径")
    message: str = ""


# ============================================================================
#                              导出
# ============================================================================

__all__ = [
    'CanvasConfig',
    'SimplifiedClip',
    'SimplifiedSubtitle',
    'SimplifiedAudio',
    'SimplifiedDraftView',
    'AddClipRequest',
    'UpdateClipRequest',
    'ReorderClipsRequest',
    'AddSubtitleRequest',
    'ExportRequest',
    'ExportResponse',
    'JianyingPathInfo',
    'DetectPathResponse',
]
