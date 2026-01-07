"""
服务模块
"""
from .image_worker import (
    ImageWorker,
    get_image_worker,
    start_image_worker,
    stop_image_worker,
    generate_image_sync,
)
from .notification_service import (
    NotificationService,
    notification_service,
    broadcast,
    broadcast_sync,
)
from .message_registry import (
    MessageRegistry,
    message_registry,
    SSEEvents,
    get_event_schema,
    get_event_types,
    is_valid_event,
)

__all__ = [
    # 图片生成 Worker
    "ImageWorker",
    "get_image_worker",
    "start_image_worker",
    "stop_image_worker",
    "generate_image_sync",
    # 通知服务
    "NotificationService",
    "notification_service",
    "broadcast",
    "broadcast_sync",
    # 消息注册表
    "MessageRegistry",
    "message_registry",
    "SSEEvents",
    "get_event_schema",
    "get_event_types",
    "is_valid_event",
]
