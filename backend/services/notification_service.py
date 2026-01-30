# -*- coding: utf-8 -*-
"""
[BELL] 通知服务 (Notification Service)

提供 SSE 消息推送能力，让后端可以主动向前端发送消息。

使用方式:
    from backend.services.notification_service import notification_service
    
    # 广播消息给所有客户端
    await notification_service.broadcast("character:created", {"id": 1, "name": "张三"})
    
    # 只发送给特定项目的订阅者
    await notification_service.broadcast("scene:updated", {"id": 5}, project_id="uuid-xxx")
"""

import asyncio
import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Dict, Optional, Any, Set
from datetime import datetime


@dataclass
class NotificationClient:
    """SSE 客户端连接"""
    client_id: str
    queue: asyncio.Queue
    project_id: Optional[str] = None  # 订阅的项目 ID（可选）
    created_at: datetime = field(default_factory=datetime.now)
    last_ping: datetime = field(default_factory=datetime.now)


class NotificationService:
    """
    通知服务单例
    
    管理所有 SSE 客户端连接，提供消息广播能力。
    """
    
    _instance: Optional["NotificationService"] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._clients: Dict[str, NotificationClient] = {}
        self._lock = asyncio.Lock()
        self._shutdown_event = asyncio.Event()
        self._initialized = True
        print("[NotificationService] 初始化完成")
    
    @property
    def shutdown_event(self) -> asyncio.Event:
        """获取 shutdown 事件，用于 SSE 生成器检查关闭信号"""
        return self._shutdown_event
    
    def signal_shutdown(self):
        """发送关闭信号，让所有 SSE 连接优雅退出"""
        self._shutdown_event.set()
        print("[NotificationService] 已发送关闭信号")
    
    def reset_shutdown(self):
        """重置关闭信号（reload 后重新启动时调用）"""
        self._shutdown_event.clear()
    
    async def register_client(self, project_id: Optional[str] = None) -> NotificationClient:
        """
        注册新的 SSE 客户端
        
        Args:
            project_id: 可选，只接收特定项目的消息
            
        Returns:
            NotificationClient 实例
        """
        client_id = str(uuid.uuid4())
        client = NotificationClient(
            client_id=client_id,
            queue=asyncio.Queue(maxsize=100),
            project_id=project_id,
        )
        
        async with self._lock:
            self._clients[client_id] = client
        
        return client
    
    async def unregister_client(self, client_id: str):
        """
        注销 SSE 客户端
        
        Args:
            client_id: 客户端 ID
        """
        async with self._lock:
            if client_id in self._clients:
                del self._clients[client_id]
    
    async def broadcast(
        self,
        event_type: str,
        payload: Dict[str, Any],
        project_id: Optional[str] = None,
    ):
        """
        广播消息给所有（或特定项目的）客户端
        
        Args:
            event_type: 事件类型，如 "character:created", "scene:updated"
            payload: 事件数据
            project_id: 可选，只发送给订阅了该项目的客户端
        """
        message = {
            "id": f"msg_{int(time.time())}_{uuid.uuid4().hex[:8]}",
            "type": event_type,
            "timestamp": datetime.now().isoformat(),
            "project_id": project_id,
            "payload": payload,
        }
        
        async with self._lock:
            clients_to_notify = []
            
            for client in self._clients.values():
                # 如果消息指定了 project_id，只发送给订阅了该项目的客户端
                # 如果客户端没有指定 project_id（全局订阅），也发送
                if project_id is None:
                    # 全局消息，发送给所有人
                    clients_to_notify.append(client)
                elif client.project_id is None or client.project_id == project_id:
                    # 项目消息，发送给全局订阅者和该项目订阅者
                    clients_to_notify.append(client)
        
        # 在锁外发送消息，避免阻塞
        for client in clients_to_notify:
            try:
                # 使用 put_nowait 避免阻塞，如果队列满了就丢弃
                client.queue.put_nowait(message)
            except asyncio.QueueFull:
                print(f"[WARN] 客户端 {client.client_id[:8]} 队列已满，消息被丢弃")
        
        # 已禁用广播日志以减少日志噪音
    
    async def send_ping(self):
        """
        发送心跳消息给所有客户端
        """
        ping_message = {
            "id": f"ping_{int(time.time())}",
            "type": "ping",
            "timestamp": datetime.now().isoformat(),
        }
        
        async with self._lock:
            for client in self._clients.values():
                try:
                    client.queue.put_nowait(ping_message)
                    client.last_ping = datetime.now()
                except asyncio.QueueFull:
                    pass
    
    @property
    def client_count(self) -> int:
        """当前连接的客户端数量"""
        return len(self._clients)
    
    def get_stats(self) -> Dict[str, Any]:
        """获取服务统计信息"""
        return {
            "total_clients": len(self._clients),
            "clients": [
                {
                    "id": c.client_id[:8] + "...",
                    "project_id": c.project_id,
                    "created_at": c.created_at.isoformat(),
                    "queue_size": c.queue.qsize(),
                }
                for c in self._clients.values()
            ]
        }


# 全局单例
notification_service = NotificationService()


# ============ 便捷函数 ============

async def broadcast(
    event_type: str,
    payload: Dict[str, Any],
    project_id: Optional[str] = None,
):
    """
    便捷函数：广播消息
    
    用法:
        from backend.services.notification_service import broadcast
        await broadcast("character:created", {"id": 1, "name": "张三"})
    """
    await notification_service.broadcast(event_type, payload, project_id)


def broadcast_sync(
    event_type: str,
    payload: Dict[str, Any],
    project_id: Optional[str] = None,
):
    """
    同步版本的广播函数（用于非异步环境）
    
    用法:
        from backend.services.notification_service import broadcast_sync
        broadcast_sync("character:created", {"id": 1, "name": "张三"})
    """
    try:
        loop = asyncio.get_running_loop()
        # 如果在异步环境中，创建任务
        loop.create_task(notification_service.broadcast(event_type, payload, project_id))
    except RuntimeError:
        # 没有运行中的事件循环，创建新的
        asyncio.run(notification_service.broadcast(event_type, payload, project_id))

