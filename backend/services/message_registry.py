# -*- coding: utf-8 -*-
"""
[QUEUE] SSE 消息注册表 (Message Registry)

统一管理所有 SSE 消息类型定义，确保前后端消息一致性。

使用方式:
    from backend.services.message_registry import SSEEvents, get_event_schema
    
    # 使用类型常量广播
    await broadcast(SSEEvents.CHARACTER_CREATED, {"id": 1, "name": "张三"})
    
    # 获取消息 schema
    schema = get_event_schema()
"""

from enum import Enum
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Any, Optional


# ============ 消息类别 ============

class EventCategory(str, Enum):
    """消息类别"""
    SYSTEM = "system"
    PROJECT = "project"
    CHARACTER = "character"
    SCENE = "scene"
    SHOT = "shot"
    STORYBOARD = "storyboard"
    ASSET = "asset"
    ANALYSIS = "analysis"
    STYLE = "style"
    PUBLIC_LIBRARY = "public_library"  # 公共资源库


class EventAction(str, Enum):
    """消息动作"""
    CONNECTED = "connected"
    PING = "ping"
    ERROR = "error"
    ALERT = "alert"
    CREATED = "created"
    UPDATED = "updated"
    DELETED = "deleted"
    STARTED = "started"
    COMPLETED = "completed"
    FAILED = "failed"
    GENERATED = "generated"
    GENERATING = "generating"  # 生成中


# ============ 消息定义 ============

@dataclass
class PayloadField:
    """Payload 字段定义"""
    type: str  # "string", "integer", "boolean", "object", "array"
    description: str
    required: bool = True
    example: Any = None


@dataclass
class EventDefinition:
    """消息定义"""
    type: str  # 完整事件类型，如 "character:created"
    category: EventCategory
    action: EventAction
    description: str
    payload: Dict[str, PayloadField] = field(default_factory=dict)
    triggers: List[str] = field(default_factory=list)
    frontend_actions: List[str] = field(default_factory=list)
    example: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于 API 响应）"""
        return {
            "type": self.type,
            "category": self.category.value,
            "action": self.action.value,
            "description": self.description,
            "payload": {
                name: {
                    "type": f.type,
                    "description": f.description,
                    "required": f.required,
                    "example": f.example,
                }
                for name, f in self.payload.items()
            },
            "triggers": self.triggers,
            "frontend_actions": self.frontend_actions,
            "example": self.example,
        }


# ============ 事件类型常量 ============

class SSEEvents:
    """
    SSE 事件类型常量
    
    使用方式:
        from backend.services.message_registry import SSEEvents
        await broadcast(SSEEvents.CHARACTER_CREATED, {...})
    """
    
    # ===== System =====
    CONNECTED = "connected"
    PING = "ping"
    ERROR = "error"
    SYSTEM_ALERT = "system:alert"
    
    # ===== Project =====
    PROJECT_UPDATED = "project:updated"
    PROJECT_DELETED = "project:deleted"
    
    # ===== Character =====
    CHARACTER_CREATED = "character:created"
    CHARACTER_UPDATED = "character:updated"
    CHARACTER_DELETED = "character:deleted"
    
    # ===== Scene =====
    SCENE_CREATED = "scene:created"
    SCENE_UPDATED = "scene:updated"
    SCENE_DELETED = "scene:deleted"
    
    # ===== Scene Angle =====
    SCENE_ANGLE_GENERATING = "scene:angle_generating"
    SCENE_ANGLE_COMPLETED = "scene:angle_completed"
    SCENE_ANGLE_FAILED = "scene:angle_failed"
    
    # ===== Shot =====
    SHOT_CREATED = "shot:created"
    SHOT_UPDATED = "shot:updated"
    SHOT_DELETED = "shot:deleted"
    
    # ===== Storyboard =====
    STORYBOARD_UPDATED = "storyboard:updated"
    
    # ===== Asset =====
    ASSET_GENERATED = "asset:generated"
    ASSET_FAILED = "asset:failed"
    
    # ===== Analysis =====
    ANALYSIS_STARTED = "analysis:started"
    ANALYSIS_PROGRESS = "analysis:progress"
    ANALYSIS_PHASE_START = "analysis:phase_start"
    ANALYSIS_PHASE_COMPLETE = "analysis:phase_complete"
    ANALYSIS_COMPLETED = "analysis:completed"
    ANALYSIS_FAILED = "analysis:failed"
    
    # ===== Style =====
    STYLE_UPDATED = "style:updated"
    
    # ===== Public Library (公共资源库) =====
    PUBLIC_CHARACTER_CREATED = "public_character:created"
    PUBLIC_CHARACTER_UPDATED = "public_character:updated"
    PUBLIC_CHARACTER_DELETED = "public_character:deleted"
    PUBLIC_CHARACTER_IMAGE_GENERATING = "public_character:image_generating"
    PUBLIC_CHARACTER_IMAGE_COMPLETED = "public_character:image_completed"
    PUBLIC_CHARACTER_IMAGE_FAILED = "public_character:image_failed"
    
    # ===== Public Prop Library =====
    PUBLIC_PROP_IMAGE_GENERATING = "public_prop:image_generating"
    PUBLIC_PROP_IMAGE_COMPLETED = "public_prop:image_completed"
    PUBLIC_PROP_IMAGE_FAILED = "public_prop:image_failed"
    
    # ===== Public Scene Library =====
    PUBLIC_SCENE_IMAGE_GENERATING = "public_scene:image_generating"
    PUBLIC_SCENE_IMAGE_COMPLETED = "public_scene:image_completed"
    PUBLIC_SCENE_IMAGE_FAILED = "public_scene:image_failed"
    
    # ===== Refresh (通用刷新) =====
    REFRESH = "refresh"


# ============ 消息注册表 ============

class MessageRegistry:
    """消息注册表"""
    
    _instance: Optional["MessageRegistry"] = None
    _events: Dict[str, EventDefinition] = {}
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._events = {}
        self._register_all_events()
        self._initialized = True
    
    def _register_all_events(self):
        """注册所有事件定义"""
        
        # ===== System Events =====
        self._register(EventDefinition(
            type=SSEEvents.CONNECTED,
            category=EventCategory.SYSTEM,
            action=EventAction.CONNECTED,
            description="SSE 连接建立成功",
            payload={
                "client_id": PayloadField("string", "客户端 ID", example="abc123..."),
                "project_id": PayloadField("string", "订阅的项目 ID", required=False, example="uuid-xxx"),
                "message": PayloadField("string", "提示消息", example="SSE 连接已建立"),
            },
            triggers=["客户端首次连接 SSE"],
            frontend_actions=["更新连接状态为已连接"],
            example={"client_id": "abc123", "project_id": None, "message": "SSE 连接已建立"},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.PING,
            category=EventCategory.SYSTEM,
            action=EventAction.PING,
            description="心跳消息，保持连接活跃",
            payload={},
            triggers=["每 30 秒自动发送"],
            frontend_actions=["无需处理，保持连接"],
            example={},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.ERROR,
            category=EventCategory.SYSTEM,
            action=EventAction.ERROR,
            description="系统错误消息",
            payload={
                "message": PayloadField("string", "错误信息", example="连接超时"),
                "code": PayloadField("string", "错误代码", required=False, example="TIMEOUT"),
            },
            triggers=["系统发生错误时"],
            frontend_actions=["显示错误提示", "尝试重连"],
            example={"message": "连接超时", "code": "TIMEOUT"},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.SYSTEM_ALERT,
            category=EventCategory.SYSTEM,
            action=EventAction.ALERT,
            description="系统通知消息",
            payload={
                "level": PayloadField("string", "通知级别: info/warning/error", example="info"),
                "title": PayloadField("string", "通知标题", required=False, example="系统维护"),
                "message": PayloadField("string", "通知内容", example="系统将于 10 分钟后维护"),
            },
            triggers=["管理员发送系统通知"],
            frontend_actions=["显示 Toast 通知"],
            example={"level": "info", "title": "系统维护", "message": "系统将于 10 分钟后维护"},
        ))
        
        # ===== Project Events =====
        self._register(EventDefinition(
            type=SSEEvents.PROJECT_UPDATED,
            category=EventCategory.PROJECT,
            action=EventAction.UPDATED,
            description="项目信息更新",
            payload={
                "id": PayloadField("string", "项目 ID", example="cc21dd16-93b7-482b-83d4-01851ae0726c"),
                "fields": PayloadField("array", "更新的字段列表", required=False, example=["title", "description"]),
            },
            triggers=["PUT /api/projects/{id}", "Agent 修改项目信息"],
            frontend_actions=["刷新项目信息", "更新页面标题"],
            example={"id": "cc21dd16-93b7-482b-83d4-01851ae0726c", "fields": ["title"]},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.PROJECT_DELETED,
            category=EventCategory.PROJECT,
            action=EventAction.DELETED,
            description="项目被删除",
            payload={
                "id": PayloadField("string", "项目 ID", example="cc21dd16-93b7-482b-83d4-01851ae0726c"),
            },
            triggers=["DELETE /api/projects/{id}"],
            frontend_actions=["跳转到首页", "显示提示"],
            example={"id": "cc21dd16-93b7-482b-83d4-01851ae0726c"},
        ))
        
        # ===== Character Events =====
        self._register(EventDefinition(
            type=SSEEvents.CHARACTER_CREATED,
            category=EventCategory.CHARACTER,
            action=EventAction.CREATED,
            description="新角色创建成功",
            payload={
                "id": PayloadField("integer", "角色 ID", example=1),
                "name": PayloadField("string", "角色名称", example="张三"),
                "project_id": PayloadField("string", "所属项目 ID", required=False, example="uuid-xxx"),
            },
            triggers=["POST /api/characters", "Agent 创建角色"],
            frontend_actions=["刷新角色列表", "显示 Toast 提示"],
            example={"id": 1, "name": "张三", "project_id": "uuid-xxx"},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.CHARACTER_UPDATED,
            category=EventCategory.CHARACTER,
            action=EventAction.UPDATED,
            description="角色信息更新",
            payload={
                "id": PayloadField("integer", "角色 ID", example=1),
                "fields": PayloadField("array", "更新的字段列表", required=False, example=["name", "prompt"]),
            },
            triggers=["PUT /api/characters/{id}", "Agent 修改角色"],
            frontend_actions=["刷新角色详情", "更新角色卡片"],
            example={"id": 1, "fields": ["name", "prompt"]},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.CHARACTER_DELETED,
            category=EventCategory.CHARACTER,
            action=EventAction.DELETED,
            description="角色被删除",
            payload={
                "id": PayloadField("integer", "角色 ID", example=1),
            },
            triggers=["DELETE /api/characters/{id}", "Agent 删除角色"],
            frontend_actions=["从列表移除", "显示确认提示"],
            example={"id": 1},
        ))
        
        # ===== Scene Events =====
        self._register(EventDefinition(
            type=SSEEvents.SCENE_CREATED,
            category=EventCategory.SCENE,
            action=EventAction.CREATED,
            description="新场景创建成功",
            payload={
                "id": PayloadField("integer", "场景 ID", example=1),
                "name": PayloadField("string", "场景名称", example="森林"),
            },
            triggers=["POST /api/scenes", "Agent 创建场景"],
            frontend_actions=["刷新场景列表"],
            example={"id": 1, "name": "森林"},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.SCENE_UPDATED,
            category=EventCategory.SCENE,
            action=EventAction.UPDATED,
            description="场景信息更新",
            payload={
                "id": PayloadField("integer", "场景 ID", example=1),
                "fields": PayloadField("array", "更新的字段列表", required=False, example=["prompt"]),
            },
            triggers=["PUT /api/scenes/{id}", "Agent 修改场景"],
            frontend_actions=["刷新场景详情"],
            example={"id": 1, "fields": ["prompt"]},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.SCENE_DELETED,
            category=EventCategory.SCENE,
            action=EventAction.DELETED,
            description="场景被删除",
            payload={
                "id": PayloadField("integer", "场景 ID", example=1),
            },
            triggers=["DELETE /api/scenes/{id}"],
            frontend_actions=["从列表移除"],
            example={"id": 1},
        ))
        
        # ===== Shot Events =====
        self._register(EventDefinition(
            type=SSEEvents.SHOT_CREATED,
            category=EventCategory.SHOT,
            action=EventAction.CREATED,
            description="新分镜创建成功",
            payload={
                "id": PayloadField("integer", "分镜 ID", example=1),
                "scene_id": PayloadField("integer", "所属场景 ID", example=5),
            },
            triggers=["POST /api/shots", "分镜提取 Agent"],
            frontend_actions=["刷新分镜列表"],
            example={"id": 1, "scene_id": 5},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.SHOT_UPDATED,
            category=EventCategory.SHOT,
            action=EventAction.UPDATED,
            description="分镜信息更新",
            payload={
                "id": PayloadField("integer", "分镜 ID", example=1),
                "fields": PayloadField("array", "更新的字段列表", required=False, example=["prompt"]),
            },
            triggers=["PUT /api/shots/{id}", "Agent 修改分镜"],
            frontend_actions=["刷新分镜详情"],
            example={"id": 1, "fields": ["prompt"]},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.SHOT_DELETED,
            category=EventCategory.SHOT,
            action=EventAction.DELETED,
            description="分镜被删除",
            payload={
                "id": PayloadField("integer", "分镜 ID", example=1),
            },
            triggers=["DELETE /api/shots/{id}"],
            frontend_actions=["从列表移除"],
            example={"id": 1},
        ))
        
        # ===== Storyboard Events =====
        self._register(EventDefinition(
            type=SSEEvents.STORYBOARD_UPDATED,
            category=EventCategory.STORYBOARD,
            action=EventAction.UPDATED,
            description="分镜表更新",
            payload={
                "project_id": PayloadField("string", "项目 ID", example="uuid-xxx"),
                "scene_count": PayloadField("integer", "场景数量", required=False, example=10),
                "shot_count": PayloadField("integer", "分镜数量", required=False, example=50),
            },
            triggers=["分镜提取完成", "批量编辑分镜"],
            frontend_actions=["刷新分镜表视图"],
            example={"project_id": "uuid-xxx", "scene_count": 10, "shot_count": 50},
        ))
        
        # ===== Asset Events =====
        self._register(EventDefinition(
            type=SSEEvents.ASSET_GENERATED,
            category=EventCategory.ASSET,
            action=EventAction.GENERATED,
            description="素材生成完成",
            payload={
                "entity_type": PayloadField("string", "实体类型: character/scene/shot/prop", example="character"),
                "entity_id": PayloadField("integer", "实体 ID", example=1),
                "image_url": PayloadField("string", "图片 URL", required=False, example="http://..."),
                "image_path": PayloadField("string", "图片本地路径", required=False, example="/output/..."),
            },
            triggers=["图片生成 Worker 完成任务"],
            frontend_actions=["更新实体图片", "刷新素材库"],
            example={"entity_type": "character", "entity_id": 1, "image_url": "http://..."},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.ASSET_FAILED,
            category=EventCategory.ASSET,
            action=EventAction.FAILED,
            description="素材生成失败",
            payload={
                "entity_type": PayloadField("string", "实体类型", example="character"),
                "entity_id": PayloadField("integer", "实体 ID", example=1),
                "error": PayloadField("string", "错误信息", example="API 调用失败"),
            },
            triggers=["图片生成 Worker 任务失败"],
            frontend_actions=["显示错误提示", "更新任务状态"],
            example={"entity_type": "character", "entity_id": 1, "error": "API 调用失败"},
        ))
        
        # ===== Analysis Events =====
        self._register(EventDefinition(
            type=SSEEvents.ANALYSIS_STARTED,
            category=EventCategory.ANALYSIS,
            action=EventAction.STARTED,
            description="小说分析开始",
            payload={
                "project_id": PayloadField("string", "项目 ID", example="uuid-xxx"),
                "phases": PayloadField("array", "分析阶段列表", required=False, example=["screenplay", "summary", "style", "entities", "scenes", "shots"]),
            },
            triggers=["POST /api/novel-analyzer/run", "NovelAnalyzerOrchestrator.run()"],
            frontend_actions=["显示分析进度条", "禁用重复操作按钮"],
            example={"project_id": "uuid-xxx", "phases": ["screenplay", "summary", "entities", "scenes", "shots"]},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.ANALYSIS_PROGRESS,
            category=EventCategory.ANALYSIS,
            action=EventAction.UPDATED,
            description="分析进度更新",
            payload={
                "project_id": PayloadField("string", "项目 ID", example="uuid-xxx"),
                "phase": PayloadField("string", "当前阶段", example="entities"),
                "progress": PayloadField("integer", "进度百分比 0-100", example=65),
                "message": PayloadField("string", "进度消息", example="正在提取角色..."),
            },
            triggers=["分析过程中的进度更新"],
            frontend_actions=["更新进度条", "显示当前状态"],
            example={"project_id": "uuid-xxx", "phase": "entities", "progress": 65, "message": "正在提取角色..."},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.ANALYSIS_PHASE_START,
            category=EventCategory.ANALYSIS,
            action=EventAction.STARTED,
            description="分析阶段开始",
            payload={
                "project_id": PayloadField("string", "项目 ID", example="uuid-xxx"),
                "phase": PayloadField("string", "阶段名称: screenplay/summary/style/entities/scenes/shots", example="entities"),
                "phase_index": PayloadField("integer", "阶段索引 0-5", example=3),
                "message": PayloadField("string", "阶段描述", example="开始提取角色和道具"),
            },
            triggers=["NovelAnalyzerOrchestrator 开始执行某阶段"],
            frontend_actions=["更新当前阶段高亮", "显示阶段开始提示"],
            example={"project_id": "uuid-xxx", "phase": "entities", "phase_index": 3, "message": "开始提取角色和道具"},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.ANALYSIS_PHASE_COMPLETE,
            category=EventCategory.ANALYSIS,
            action=EventAction.COMPLETED,
            description="分析阶段完成",
            payload={
                "project_id": PayloadField("string", "项目 ID", example="uuid-xxx"),
                "phase": PayloadField("string", "阶段名称", example="entities"),
                "phase_index": PayloadField("integer", "阶段索引 0-5", example=3),
                "result": PayloadField("object", "阶段结果摘要", required=False, example={"characters_count": 5, "items_count": 3}),
            },
            triggers=["NovelAnalyzerOrchestrator 完成某阶段"],
            frontend_actions=["标记阶段完成", "刷新对应数据", "显示阶段结果"],
            example={"project_id": "uuid-xxx", "phase": "entities", "phase_index": 3, "result": {"characters_count": 5}},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.ANALYSIS_COMPLETED,
            category=EventCategory.ANALYSIS,
            action=EventAction.COMPLETED,
            description="小说分析完成",
            payload={
                "project_id": PayloadField("string", "项目 ID", example="uuid-xxx"),
                "duration": PayloadField("number", "耗时(秒)", required=False, example=120.5),
                "summary": PayloadField("object", "分析结果摘要", required=False, example={"characters": 5, "scenes": 10, "shots": 50}),
            },
            triggers=["分析流程全部完成"],
            frontend_actions=["刷新全部数据", "显示完成提示", "隐藏进度条"],
            example={"project_id": "uuid-xxx", "duration": 120.5, "summary": {"characters": 5, "scenes": 10}},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.ANALYSIS_FAILED,
            category=EventCategory.ANALYSIS,
            action=EventAction.FAILED,
            description="小说分析失败",
            payload={
                "project_id": PayloadField("string", "项目 ID", example="uuid-xxx"),
                "error": PayloadField("string", "错误信息", example="LLM 调用失败"),
                "phase": PayloadField("string", "失败阶段", required=False, example="entities"),
            },
            triggers=["分析过程发生错误"],
            frontend_actions=["显示错误详情", "提供重试选项", "隐藏进度条"],
            example={"project_id": "uuid-xxx", "error": "LLM 调用失败", "phase": "entities"},
        ))
        
        # ===== Style Events =====
        self._register(EventDefinition(
            type=SSEEvents.STYLE_UPDATED,
            category=EventCategory.STYLE,
            action=EventAction.UPDATED,
            description="项目风格更新",
            payload={
                "project_id": PayloadField("string", "项目 ID", example="uuid-xxx"),
                "style_name": PayloadField("string", "风格名称", required=False, example="赛博朋克"),
            },
            triggers=["PUT /api/projects/{id}/style", "Agent 修改风格"],
            frontend_actions=["刷新风格预览", "更新素材生成提示词"],
            example={"project_id": "uuid-xxx", "style_name": "赛博朋克"},
        ))
        
        # ===== Public Library Events =====
        self._register(EventDefinition(
            type=SSEEvents.PUBLIC_CHARACTER_CREATED,
            category=EventCategory.PUBLIC_LIBRARY,
            action=EventAction.CREATED,
            description="公共角色创建成功",
            payload={
                "id": PayloadField("integer", "角色 ID", example=1),
                "name": PayloadField("string", "角色名称", example="白衣剑客"),
                "category": PayloadField("string", "角色分类", example="原创"),
            },
            triggers=["Agent 创建公共角色", "POST /api/public-library/characters"],
            frontend_actions=["刷新公共角色列表", "显示 Toast 提示"],
            example={"id": 1, "name": "白衣剑客", "category": "原创"},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.PUBLIC_CHARACTER_UPDATED,
            category=EventCategory.PUBLIC_LIBRARY,
            action=EventAction.UPDATED,
            description="公共角色信息更新",
            payload={
                "id": PayloadField("integer", "角色 ID", example=1),
                "fields": PayloadField("array", "更新的字段列表", required=False, example=["name", "prompt"]),
            },
            triggers=["Agent 修改公共角色", "PUT /api/public-library/characters/{id}"],
            frontend_actions=["刷新角色详情"],
            example={"id": 1, "fields": ["name", "prompt"]},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.PUBLIC_CHARACTER_DELETED,
            category=EventCategory.PUBLIC_LIBRARY,
            action=EventAction.DELETED,
            description="公共角色被删除",
            payload={
                "id": PayloadField("integer", "角色 ID", example=1),
            },
            triggers=["DELETE /api/public-library/characters/{id}"],
            frontend_actions=["从列表移除角色"],
            example={"id": 1},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.PUBLIC_CHARACTER_IMAGE_GENERATING,
            category=EventCategory.PUBLIC_LIBRARY,
            action=EventAction.GENERATING,
            description="公共角色预览图生成中",
            payload={
                "id": PayloadField("integer", "角色 ID", example=1),
                "message": PayloadField("string", "状态消息", example="正在生成预览图..."),
            },
            triggers=["Agent 调用图片生成工具"],
            frontend_actions=["显示加载状态"],
            example={"id": 1, "message": "正在生成预览图..."},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.PUBLIC_CHARACTER_IMAGE_COMPLETED,
            category=EventCategory.PUBLIC_LIBRARY,
            action=EventAction.COMPLETED,
            description="公共角色预览图生成完成",
            payload={
                "id": PayloadField("integer", "角色 ID", example=1),
                "image_url": PayloadField("string", "图片 URL", example="http://..."),
            },
            triggers=["图片生成成功"],
            frontend_actions=["更新角色图片", "隐藏加载状态"],
            example={"id": 1, "image_url": "http://..."},
        ))
        
        self._register(EventDefinition(
            type=SSEEvents.PUBLIC_CHARACTER_IMAGE_FAILED,
            category=EventCategory.PUBLIC_LIBRARY,
            action=EventAction.FAILED,
            description="公共角色预览图生成失败",
            payload={
                "id": PayloadField("integer", "角色 ID", example=1),
                "error": PayloadField("string", "错误信息", example="API 调用失败"),
            },
            triggers=["图片生成失败"],
            frontend_actions=["显示错误提示", "隐藏加载状态"],
            example={"id": 1, "error": "API 调用失败"},
        ))
        
        # ===== Public Prop Image Events =====
        self._register(EventDefinition(
            type=SSEEvents.PUBLIC_PROP_IMAGE_GENERATING,
            category=EventCategory.PUBLIC_LIBRARY,
            action=EventAction.GENERATING,
            description="公共道具预览图生成中",
            payload={
                "id": PayloadField("integer", "道具 ID", example=1),
                "message": PayloadField("string", "状态消息", example="正在生成预览图..."),
            },
            triggers=["Agent 调用图片生成工具"],
            frontend_actions=["显示加载状态"],
            example={"id": 1, "message": "正在生成预览图..."},
        ))
        self._register(EventDefinition(
            type=SSEEvents.PUBLIC_PROP_IMAGE_COMPLETED,
            category=EventCategory.PUBLIC_LIBRARY,
            action=EventAction.COMPLETED,
            description="公共道具预览图生成完成",
            payload={
                "id": PayloadField("integer", "道具 ID", example=1),
                "image_path": PayloadField("string", "图片路径", example="/path/to/image.png"),
            },
            triggers=["图片生成成功"],
            frontend_actions=["更新道具图片", "隐藏加载状态"],
            example={"id": 1, "image_path": "/path/to/image.png"},
        ))
        self._register(EventDefinition(
            type=SSEEvents.PUBLIC_PROP_IMAGE_FAILED,
            category=EventCategory.PUBLIC_LIBRARY,
            action=EventAction.FAILED,
            description="公共道具预览图生成失败",
            payload={
                "id": PayloadField("integer", "道具 ID", example=1),
                "error": PayloadField("string", "错误信息", example="API 调用失败"),
            },
            triggers=["图片生成失败"],
            frontend_actions=["显示错误提示"],
            example={"id": 1, "error": "API 调用失败"},
        ))
        
        # ===== Public Scene Image Events =====
        self._register(EventDefinition(
            type=SSEEvents.PUBLIC_SCENE_IMAGE_GENERATING,
            category=EventCategory.PUBLIC_LIBRARY,
            action=EventAction.GENERATING,
            description="公共场景预览图生成中",
            payload={
                "id": PayloadField("integer", "场景 ID", example=1),
                "message": PayloadField("string", "状态消息", example="正在生成预览图..."),
            },
            triggers=["Agent 调用图片生成工具"],
            frontend_actions=["显示加载状态"],
            example={"id": 1, "message": "正在生成预览图..."},
        ))
        self._register(EventDefinition(
            type=SSEEvents.PUBLIC_SCENE_IMAGE_COMPLETED,
            category=EventCategory.PUBLIC_LIBRARY,
            action=EventAction.COMPLETED,
            description="公共场景预览图生成完成",
            payload={
                "id": PayloadField("integer", "场景 ID", example=1),
                "image_path": PayloadField("string", "图片路径", example="/path/to/image.png"),
            },
            triggers=["图片生成成功"],
            frontend_actions=["更新场景图片", "隐藏加载状态"],
            example={"id": 1, "image_path": "/path/to/image.png"},
        ))
        self._register(EventDefinition(
            type=SSEEvents.PUBLIC_SCENE_IMAGE_FAILED,
            category=EventCategory.PUBLIC_LIBRARY,
            action=EventAction.FAILED,
            description="公共场景预览图生成失败",
            payload={
                "id": PayloadField("integer", "场景 ID", example=1),
                "error": PayloadField("string", "错误信息", example="API 调用失败"),
            },
            triggers=["图片生成失败"],
            frontend_actions=["显示错误提示"],
            example={"id": 1, "error": "API 调用失败"},
        ))
        
        # ===== Refresh Event =====
        self._register(EventDefinition(
            type=SSEEvents.REFRESH,
            category=EventCategory.SYSTEM,
            action=EventAction.UPDATED,
            description="通用刷新事件，指示前端刷新特定数据",
            payload={
                "scope": PayloadField("string", "刷新范围: all/characters/scenes/shots/storyboard/assets/style", example="characters"),
                "message": PayloadField("string", "提示信息", required=False, example="角色数据已更新"),
            },
            triggers=["任何需要前端刷新数据的场景"],
            frontend_actions=["根据 scope 刷新对应数据"],
            example={"scope": "characters", "message": "角色数据已更新"},
        ))
    
    def _register(self, event: EventDefinition):
        """注册事件"""
        self._events[event.type] = event
    
    def get_event(self, event_type: str) -> Optional[EventDefinition]:
        """获取事件定义"""
        return self._events.get(event_type)
    
    def get_all_events(self) -> List[EventDefinition]:
        """获取所有事件定义"""
        return list(self._events.values())
    
    def get_events_by_category(self, category: EventCategory) -> List[EventDefinition]:
        """获取指定类别的事件"""
        return [e for e in self._events.values() if e.category == category]
    
    def get_schema(self) -> Dict[str, Any]:
        """获取完整 schema（用于 API 响应）"""
        return {
            "version": "1.0.0",
            "categories": [c.value for c in EventCategory],
            "actions": [a.value for a in EventAction],
            "events": [e.to_dict() for e in self._events.values()],
            "event_types": list(self._events.keys()),
        }
    
    def validate_event_type(self, event_type: str) -> bool:
        """验证事件类型是否已注册"""
        return event_type in self._events


# 全局注册表实例
message_registry = MessageRegistry()


# ============ 便捷函数 ============

def get_event_schema() -> Dict[str, Any]:
    """获取完整事件 schema"""
    return message_registry.get_schema()


def get_event_types() -> List[str]:
    """获取所有事件类型"""
    return list(message_registry._events.keys())


def is_valid_event(event_type: str) -> bool:
    """检查事件类型是否有效"""
    return message_registry.validate_event_type(event_type)

