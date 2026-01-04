"""
异步任务管理器

使用 SQLite 持久化存储任务状态，支持：
- 任务创建、查询、更新、取消
- 进度追踪
- SSE 实时推送
- 启动时恢复（处理僵尸任务）
- 心跳机制
"""
import asyncio
import sqlite3
import json
import uuid
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable, AsyncGenerator
from enum import Enum
from contextlib import contextmanager
from dataclasses import dataclass, asdict
import threading

logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    """任务状态"""
    PENDING = "pending"         # 等待执行
    RUNNING = "running"         # 正在运行
    COMPLETED = "completed"     # 已完成
    FAILED = "failed"           # 失败
    CANCELLED = "cancelled"     # 已取消


class TaskType(str, Enum):
    """任务类型"""
    CHAPTER_SPLITTING = "chapter_splitting"
    CHARACTER_EXTRACTION = "character_extraction"
    NARRATIVE_EXTRACTION = "narrative_extraction"
    WORLDBUILDING_EXTRACTION = "worldbuilding_extraction"
    SCREENPLAY_GENERATION = "screenplay_generation"
    STORYBOARD = "storyboard_generation"  # 分镜生成
    STYLE_ANCHOR = "style_anchor"  # 风格锚点提取
    CHARACTER_VISUAL = "character_visual"  # 角色视觉生成
    ANALYSIS_PHASE = "analysis_phase"  # 完整分析阶段
    NOVEL_ANALYSIS = "novel_analysis"  # 小说综合分析（NovelAnalyzerOrchestrator）
    BATCH_SHOT_IMAGE = "batch_shot_image"  # 批量分镜图片生成
    BATCH_CHARACTER_IMAGE = "batch_character_image"  # 批量角色图片生成
    BATCH_SCENE_IMAGE = "batch_scene_image"  # 批量场景图片生成


@dataclass
class TaskInfo:
    """任务信息"""
    task_id: str
    task_type: str
    project_path: str
    status: str
    progress: int
    current_step: str
    result: Optional[Dict] = None
    error: Optional[str] = None
    created_at: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    last_heartbeat: Optional[str] = None  # 最后心跳时间
    
    def to_dict(self) -> Dict:
        return asdict(self)
    
    def is_stale(self, timeout_seconds: int = 300) -> bool:
        """检查任务是否已过期（超过指定时间没有心跳更新）"""
        if self.status not in [TaskStatus.RUNNING.value, TaskStatus.PENDING.value]:
            return False
        
        if self.last_heartbeat is None:
            # 没有心跳记录，使用 started_at 或 created_at
            check_time = self.started_at or self.created_at
            if check_time is None:
                return True
        else:
            check_time = self.last_heartbeat
        
        try:
            last_time = datetime.fromisoformat(check_time)
            return datetime.now() - last_time > timedelta(seconds=timeout_seconds)
        except (ValueError, TypeError):
            return True


class TaskManager:
    """
    任务管理器
    
    单例模式，管理所有异步任务的生命周期
    """
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, db_path: Optional[str] = None):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, db_path: Optional[str] = None):
        if self._initialized:
            return
            
        # 默认存储在用户目录下
        if db_path is None:
            db_dir = Path.home() / ".novel_split"
            db_dir.mkdir(exist_ok=True)
            db_path = str(db_dir / "tasks.db")
        
        self.db_path = db_path
        self._init_db()
        
        # SSE 订阅者管理 {task_id: [asyncio.Queue, ...]}
        self._subscribers: Dict[str, List[asyncio.Queue]] = {}
        self._subscribers_lock = threading.Lock()
        
        # 运行中的任务 {task_id: asyncio.Task}
        self._running_tasks: Dict[str, asyncio.Task] = {}
        
        # 取消标记 {task_id: bool}
        self._cancel_flags: Dict[str, bool] = {}
        
        self._initialized = True
    
    @contextmanager
    def _get_connection(self):
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def _init_db(self):
        """初始化数据库表"""
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    task_type TEXT NOT NULL,
                    project_path TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    progress INTEGER DEFAULT 0,
                    current_step TEXT DEFAULT '',
                    result TEXT,
                    error TEXT,
                    created_at TEXT,
                    started_at TEXT,
                    completed_at TEXT,
                    last_heartbeat TEXT
                )
            """)
            
            # 尝试添加 last_heartbeat 列（如果不存在）
            try:
                conn.execute("ALTER TABLE tasks ADD COLUMN last_heartbeat TEXT")
            except sqlite3.OperationalError:
                pass  # 列已存在
            
            # 创建索引
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_tasks_project 
                ON tasks(project_path)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_tasks_status 
                ON tasks(status)
            """)
        
        # 启动时恢复：处理僵尸任务
        self._recover_stale_tasks()
    
    def create_task(
        self,
        task_type: TaskType,
        project_path: str
    ) -> str:
        """
        创建新任务
        
        Args:
            task_type: 任务类型
            project_path: 项目路径
            
        Returns:
            task_id: 任务ID
        """
        task_id = f"task_{uuid.uuid4().hex[:12]}"
        created_at = datetime.now().isoformat()
        
        with self._get_connection() as conn:
            conn.execute("""
                INSERT INTO tasks (task_id, task_type, project_path, status, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (task_id, task_type.value, project_path, TaskStatus.PENDING.value, created_at))
        
        self._cancel_flags[task_id] = False
        return task_id
    
    def _recover_stale_tasks(self):
        """
        启动时恢复：将所有 running/pending 状态的任务标记为失败
        
        因为后端重启意味着之前运行的任务已经丢失，无法继续
        """
        recovered_at = datetime.now().isoformat()
        
        with self._get_connection() as conn:
            # 查找所有僵尸任务
            rows = conn.execute("""
                SELECT task_id, task_type, project_path, progress, current_step 
                FROM tasks 
                WHERE status IN ('pending', 'running')
            """).fetchall()
            
            if rows:
                logger.warning(f"发现 {len(rows)} 个僵尸任务，正在恢复...")
                
                for row in rows:
                    task_id = row["task_id"]
                    progress = row["progress"]
                    current_step = row["current_step"]
                    
                    # 标记为失败，但保留之前的进度信息
                    error_msg = f"任务因后端服务重启而中断（进度: {progress}%, 步骤: {current_step or '未知'}）"
                    
                    conn.execute("""
                        UPDATE tasks 
                        SET status = ?, error = ?, completed_at = ?
                        WHERE task_id = ?
                    """, (TaskStatus.FAILED.value, error_msg, recovered_at, task_id))
                    
                    logger.info(f"已恢复僵尸任务: {task_id} ({row['task_type']})")
                
                logger.info(f"僵尸任务恢复完成，共 {len(rows)} 个")
    
    def update_heartbeat(self, task_id: str):
        """更新任务心跳时间"""
        heartbeat_time = datetime.now().isoformat()
        with self._get_connection() as conn:
            conn.execute("""
                UPDATE tasks 
                SET last_heartbeat = ?
                WHERE task_id = ?
            """, (heartbeat_time, task_id))
    
    def get_stale_tasks(self, timeout_seconds: int = 300) -> List[TaskInfo]:
        """获取所有过期的任务（超过指定时间没有心跳的 running/pending 任务）"""
        cutoff_time = (datetime.now() - timedelta(seconds=timeout_seconds)).isoformat()
        
        with self._get_connection() as conn:
            # 查找超时的任务
            rows = conn.execute("""
                SELECT * FROM tasks 
                WHERE status IN ('pending', 'running')
                AND (
                    (last_heartbeat IS NOT NULL AND last_heartbeat < ?) 
                    OR (last_heartbeat IS NULL AND started_at IS NOT NULL AND started_at < ?)
                    OR (last_heartbeat IS NULL AND started_at IS NULL AND created_at < ?)
                )
            """, (cutoff_time, cutoff_time, cutoff_time)).fetchall()
            
            return [self._row_to_task_info(row) for row in rows]
    
    def mark_stale_tasks_failed(self, timeout_seconds: int = 300) -> int:
        """将所有过期任务标记为失败，返回处理的任务数量"""
        stale_tasks = self.get_stale_tasks(timeout_seconds)
        
        for task in stale_tasks:
            error_msg = f"任务超时未响应（超过 {timeout_seconds} 秒无心跳），已自动标记为失败"
            self.fail_task(task.task_id, error_msg)
            logger.warning(f"任务 {task.task_id} 因超时被标记为失败")
        
        return len(stale_tasks)
    
    def _row_to_task_info(self, row) -> TaskInfo:
        """将数据库行转换为 TaskInfo"""
        return TaskInfo(
            task_id=row["task_id"],
            task_type=row["task_type"],
            project_path=row["project_path"],
            status=row["status"],
            progress=row["progress"],
            current_step=row["current_step"],
            result=json.loads(row["result"]) if row["result"] else None,
            error=row["error"],
            created_at=row["created_at"],
            started_at=row["started_at"],
            completed_at=row["completed_at"],
            last_heartbeat=row["last_heartbeat"] if "last_heartbeat" in row.keys() else None
        )
    
    def get_task(self, task_id: str) -> Optional[TaskInfo]:
        """获取任务信息"""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM tasks WHERE task_id = ?",
                (task_id,)
            ).fetchone()
            
            if row is None:
                return None
            
            return self._row_to_task_info(row)
    
    def get_project_tasks(
        self,
        project_path: str,
        status: Optional[TaskStatus] = None,
        limit: int = 50
    ) -> List[TaskInfo]:
        """获取项目的所有任务"""
        with self._get_connection() as conn:
            if status:
                rows = conn.execute("""
                    SELECT * FROM tasks 
                    WHERE project_path = ? AND status = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                """, (project_path, status.value, limit)).fetchall()
            else:
                rows = conn.execute("""
                    SELECT * FROM tasks 
                    WHERE project_path = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                """, (project_path, limit)).fetchall()
            
            return [self._row_to_task_info(row) for row in rows]
    
    def get_running_task(
        self,
        project_path: str,
        task_type: TaskType
    ) -> Optional[TaskInfo]:
        """获取项目中指定类型的运行中任务"""
        with self._get_connection() as conn:
            row = conn.execute("""
                SELECT * FROM tasks 
                WHERE project_path = ? AND task_type = ? AND status IN ('pending', 'running')
                ORDER BY created_at DESC
                LIMIT 1
            """, (project_path, task_type.value)).fetchone()
            
            if row is None:
                return None
            
            return self._row_to_task_info(row)
    
    def update_progress(
        self,
        task_id: str,
        progress: int,
        current_step: str = ""
    ):
        """更新任务进度（同时更新心跳时间）"""
        heartbeat_time = datetime.now().isoformat()
        with self._get_connection() as conn:
            conn.execute("""
                UPDATE tasks 
                SET progress = ?, current_step = ?, status = ?, last_heartbeat = ?
                WHERE task_id = ?
            """, (progress, current_step, TaskStatus.RUNNING.value, heartbeat_time, task_id))
        
        # 推送 SSE 事件
        self._notify_subscribers(task_id, {
            "event": "progress",
            "data": {
                "task_id": task_id,
                "progress": progress,
                "current_step": current_step
            }
        })
    
    def send_log(
        self,
        task_id: str,
        message: str,
        level: str = "info"
    ):
        """
        发送日志事件到 SSE 订阅者
        
        用于将流式输出内容（如 LLM 生成的 token）推送到前端日志区域
        
        Args:
            task_id: 任务ID
            message: 日志消息内容
            level: 日志级别 (info, debug, warning, error)
        """
        self._notify_subscribers(task_id, {
            "event": "log",
            "data": {
                "task_id": task_id,
                "message": message,
                "level": level,
                "timestamp": datetime.now().isoformat()
            }
        })
    
    def publish_event(
        self,
        task_id: str,
        event_type: str,
        data: Dict
    ):
        """
        发送自定义事件到 SSE 订阅者
        
        用于发送任意类型的事件，如单个镜头完成等
        
        Args:
            task_id: 任务ID
            event_type: 事件类型（如 shot_completed）
            data: 事件数据
        """
        self._notify_subscribers(task_id, {
            "event": event_type,
            "data": {
                "task_id": task_id,
                **data
            }
        })
    
    def send_phase_start(
        self,
        task_id: str,
        phase: str,
        message: str
    ):
        """
        发送阶段开始事件到 SSE 订阅者
        
        用于通知前端某个分析阶段已开始，前端可以立即显示对应的标题
        
        Args:
            task_id: 任务ID
            phase: 阶段名称 (phase1, phase2, phase3, phase4)
            message: 阶段描述信息
        """
        self._notify_subscribers(task_id, {
            "event": "phase_start",
            "data": {
                "task_id": task_id,
                "phase": phase,
                "message": message,
                "timestamp": datetime.now().isoformat()
            }
        })
    
    def send_phase_result(
        self,
        task_id: str,
        phase: str,
        result: Dict[str, Any]
    ):
        """
        发送阶段结果事件到 SSE 订阅者
        
        用于在每个分析阶段完成时推送结构化结果，实现流式展示
        
        Args:
            task_id: 任务ID
            phase: 阶段名称 (style, entities, storyboard, synopsis)
            result: 阶段结果数据
        """
        self._notify_subscribers(task_id, {
            "event": "phase_result",
            "data": {
                "task_id": task_id,
                "phase": phase,
                "result": result,
                "timestamp": datetime.now().isoformat()
            }
        })
    
    def send_shot_completed(
        self,
        task_id: str,
        shot_data: Dict[str, Any]
    ):
        """
        发送单个镜头完成事件到 SSE 订阅者
        
        用于批量分镜图片生成时，每完成一个镜头就推送更新
        
        Args:
            task_id: 任务ID
            shot_data: 镜头数据，包含 shot_id, scene_id, image_url, image_path 等
        """
        self._notify_subscribers(task_id, {
            "event": "shot_completed",
            "data": {
                "task_id": task_id,
                **shot_data,
                "timestamp": datetime.now().isoformat()
            }
        })
    
    def send_character_completed(
        self,
        task_id: str,
        character_data: Dict[str, Any]
    ):
        """
        发送单个角色完成事件到 SSE 订阅者
        
        用于批量角色图片生成时，每完成一个角色就推送更新
        
        Args:
            task_id: 任务ID
            character_data: 角色数据，包含 character_id, character_name, image_url, image_path 等
        """
        self._notify_subscribers(task_id, {
            "event": "character_completed",
            "data": {
                "task_id": task_id,
                **character_data,
                "timestamp": datetime.now().isoformat()
            }
        })
    
    def start_task(self, task_id: str):
        """标记任务开始（同时设置初始心跳时间）"""
        started_at = datetime.now().isoformat()
        with self._get_connection() as conn:
            conn.execute("""
                UPDATE tasks 
                SET status = ?, started_at = ?, last_heartbeat = ?
                WHERE task_id = ?
            """, (TaskStatus.RUNNING.value, started_at, started_at, task_id))
        
        self._notify_subscribers(task_id, {
            "event": "started",
            "data": {"task_id": task_id, "started_at": started_at}
        })
    
    def complete_task(self, task_id: str, result: Dict):
        """标记任务完成"""
        completed_at = datetime.now().isoformat()
        with self._get_connection() as conn:
            conn.execute("""
                UPDATE tasks 
                SET status = ?, progress = 100, result = ?, completed_at = ?
                WHERE task_id = ?
            """, (TaskStatus.COMPLETED.value, json.dumps(result, ensure_ascii=False), completed_at, task_id))
        
        self._notify_subscribers(task_id, {
            "event": "completed",
            "data": {"task_id": task_id, "result": result, "completed_at": completed_at}
        })
        
        # 清理
        self._cleanup_task(task_id)
    
    def fail_task(self, task_id: str, error: str):
        """标记任务失败"""
        completed_at = datetime.now().isoformat()
        with self._get_connection() as conn:
            conn.execute("""
                UPDATE tasks 
                SET status = ?, error = ?, completed_at = ?
                WHERE task_id = ?
            """, (TaskStatus.FAILED.value, error, completed_at, task_id))
        
        self._notify_subscribers(task_id, {
            "event": "error",
            "data": {"task_id": task_id, "error": error}
        })
        
        # 清理
        self._cleanup_task(task_id)
    
    def cancel_task(self, task_id: str) -> bool:
        """
        取消任务
        
        Returns:
            是否成功取消
        """
        task = self.get_task(task_id)
        if task is None:
            return False
        
        if task.status in [TaskStatus.COMPLETED.value, TaskStatus.FAILED.value, TaskStatus.CANCELLED.value]:
            return False
        
        # 设置取消标记
        self._cancel_flags[task_id] = True
        
        # 如果有运行中的 asyncio.Task，尝试取消
        if task_id in self._running_tasks:
            self._running_tasks[task_id].cancel()
        
        # 更新数据库状态
        completed_at = datetime.now().isoformat()
        with self._get_connection() as conn:
            conn.execute("""
                UPDATE tasks 
                SET status = ?, completed_at = ?
                WHERE task_id = ?
            """, (TaskStatus.CANCELLED.value, completed_at, task_id))
        
        self._notify_subscribers(task_id, {
            "event": "cancelled",
            "data": {"task_id": task_id}
        })
        
        self._cleanup_task(task_id)
        return True
    
    def is_cancelled(self, task_id: str) -> bool:
        """检查任务是否被取消"""
        return self._cancel_flags.get(task_id, False)
    
    def register_running_task(self, task_id: str, task: asyncio.Task):
        """注册运行中的 asyncio.Task"""
        self._running_tasks[task_id] = task
    
    def _cleanup_task(self, task_id: str):
        """清理任务相关资源"""
        if task_id in self._running_tasks:
            del self._running_tasks[task_id]
        if task_id in self._cancel_flags:
            del self._cancel_flags[task_id]
        
        # 关闭所有 SSE 订阅
        with self._subscribers_lock:
            if task_id in self._subscribers:
                for queue in self._subscribers[task_id]:
                    queue.put_nowait(None)  # 发送结束信号
                del self._subscribers[task_id]
    
    # ========== SSE 订阅管理 ==========
    
    def subscribe(self, task_id: str) -> asyncio.Queue:
        """订阅任务事件"""
        queue = asyncio.Queue()
        with self._subscribers_lock:
            if task_id not in self._subscribers:
                self._subscribers[task_id] = []
            self._subscribers[task_id].append(queue)
        return queue
    
    def unsubscribe(self, task_id: str, queue: asyncio.Queue):
        """取消订阅"""
        with self._subscribers_lock:
            if task_id in self._subscribers:
                try:
                    self._subscribers[task_id].remove(queue)
                except ValueError:
                    pass
    
    def _notify_subscribers(self, task_id: str, message: Dict):
        """通知所有订阅者"""
        with self._subscribers_lock:
            if task_id in self._subscribers:
                for queue in self._subscribers[task_id]:
                    try:
                        queue.put_nowait(message)
                    except asyncio.QueueFull:
                        pass
    
    # ========== 清理过期任务 ==========
    
    def cleanup_old_tasks(self, days: int = 7):
        """清理过期任务"""
        from datetime import timedelta
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        
        with self._get_connection() as conn:
            conn.execute("""
                DELETE FROM tasks 
                WHERE completed_at IS NOT NULL AND completed_at < ?
            """, (cutoff,))


# 全局单例
_task_manager: Optional[TaskManager] = None


def get_task_manager() -> TaskManager:
    """获取任务管理器单例"""
    global _task_manager
    if _task_manager is None:
        _task_manager = TaskManager()
    return _task_manager


def create_progress_callback(task_id: str) -> Callable[[Dict], None]:
    """
    创建进度回调函数
    
    用于 AgentRunner 的 progress_callback 参数
    """
    manager = get_task_manager()
    
    def callback(data: Dict):
        progress = data.get("progress", 0)
        message = data.get("message", "")
        step = data.get("step", "")
        
        current_step = message or step
        manager.update_progress(task_id, progress, current_step)
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            raise asyncio.CancelledError("任务已被取消")
    
    return callback


def create_log_callback(task_id: str) -> Callable[[str], None]:
    """
    创建日志回调函数
    
    用于将 Agent 的流式输出（token）发送到 SSE 日志流
    
    Args:
        task_id: 任务ID
        
    Returns:
        回调函数，接收日志消息字符串
    """
    manager = get_task_manager()
    
    def callback(message: str):
        manager.send_log(task_id, message)
    
    return callback


def create_orchestrator_callbacks(task_id: str) -> Dict[str, Callable]:
    """
    创建 NovelAnalyzerOrchestrator 所需的回调函数集合
    
    返回:
        {
            "on_progress": Callable[[str, str, int], None],  # (phase, message, progress)
            "on_log": Callable[[str], None],                 # (message)
            "on_token": Callable[[str], None],               # (token) - 用于流式输出
            "on_phase_start": Callable[[str, str], None],    # (phase, message) - 阶段开始回调
            "on_phase_complete": Callable[[str, Dict], None], # (phase, result) - 阶段完成回调
        }
    """
    manager = get_task_manager()
    
    def on_progress(phase: str, message: str, progress: int):
        """进度回调"""
        current_step = f"[{phase}] {message}"
        manager.update_progress(task_id, progress, current_step)
        
        # 检查是否被取消
        if manager.is_cancelled(task_id):
            raise asyncio.CancelledError("任务已被取消")
    
    def on_log(message: str):
        """日志回调"""
        manager.send_log(task_id, message)
    
    def on_token(token: str):
        """流式 token 回调 - 将 token 作为日志发送"""
        manager.send_log(task_id, token, level="stream")
    
    def on_phase_start(phase: str, message: str):
        """阶段开始回调 - 通知前端阶段已开始"""
        manager.send_phase_start(task_id, phase, message)
    
    def on_phase_complete(phase: str, result: Dict[str, Any]):
        """阶段完成回调 - 推送结构化阶段结果"""
        manager.send_phase_result(task_id, phase, result)
    
    return {
        "on_progress": on_progress,
        "on_log": on_log,
        "on_token": on_token,
        "on_phase_start": on_phase_start,
        "on_phase_complete": on_phase_complete,
    }

