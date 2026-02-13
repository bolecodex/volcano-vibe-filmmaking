# -*- coding: utf-8 -*-
"""
📚 小说分析 API

提供小说分析的流式执行接口。
支持 SSE (Server-Sent Events) 流式输出。

使用 asyncio.run_in_executor 在线程池中运行同步代码，
避免阻塞 FastAPI 的事件循环，让其他接口可以正常响应。
"""
import json
import asyncio
import queue
import time
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from agents.novel_analyzer import NovelAnalyzerOrchestrator
from backend.api.project_logs import save_log_to_db

router = APIRouter()

# 特殊标记：表示生成器结束
_STREAM_END = object()

# 心跳间隔（秒）- 每 15 秒发送一次心跳保持连接活跃
_HEARTBEAT_INTERVAL = 15

# 创建专用的线程池执行器，用于运行小说分析任务
# max_workers=3 意味着最多同时运行 3 个分析任务
_analysis_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="novel_analyzer_")


def _sse_data(event: dict) -> str:
    """将事件包装为 SSE data 行。"""
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


def _run_analysis_in_thread(project_id: str, save_to_db: bool, event_queue: queue.Queue):
    """
    在线程池中运行小说分析。
    
    这个函数会在单独的线程中执行，不会阻塞主事件循环。
    所有事件通过 event_queue 传递给异步生成器。
    日志同时持久化到数据库，支持下次进入项目时恢复查看。
    """
    # 清除该项目的旧日志（新一轮分析开始时）
    try:
        from backend.db_tools.base_tools import get_db_session
        from backend.models.project_db import ProjectLog
        session = get_db_session()
        session.query(ProjectLog).filter(ProjectLog.project_id == project_id).delete()
        session.commit()
        session.close()
    except Exception as e:
        print(f"[ProjectLog] Failed to clear old logs: {e}")

    def _log_and_save(msg, level="info"):
        """推送日志事件并持久化到数据库"""
        event_queue.put({
            "type": "log",
            "data": {"message": msg}
        })
        save_log_to_db(project_id, msg, level)

    def _phase_start_and_save(phase, msg):
        """推送阶段开始事件并持久化"""
        event_queue.put({
            "type": "phase_start",
            "data": {"phase": phase, "message": msg}
        })
        save_log_to_db(project_id, f"开始阶段: {phase} - {msg}", "info")

    def _progress_and_save(phase, msg, prog):
        """推送进度事件并持久化"""
        event_queue.put({
            "type": "progress",
            "data": {"phase": phase, "message": msg, "progress": prog}
        })
        save_log_to_db(project_id, f"[{phase}] {msg} ({prog}%)", "info")

    try:
        orchestrator = NovelAnalyzerOrchestrator(
            verbose=False,
            streaming=True,
            save_to_db=save_to_db,
            on_progress=_progress_and_save,
            on_phase_start=_phase_start_and_save,
            on_phase_complete=lambda phase, result: event_queue.put({
                "type": "phase_complete",
                "data": {"phase": phase, "result": result}
            }),
            on_log=_log_and_save,
            on_token=lambda token: event_queue.put({
                "type": "token",
                "data": {"token": token}
            }),
            on_screenplay_token=lambda token: event_queue.put({
                "type": "screenplay_token",
                "data": {"token": token}
            }),
        )

        # 运行分析（同步方法，在线程中执行不会阻塞事件循环）
        result = orchestrator.run(project_id)
        
        # 推送完成事件并保存完成日志
        event_queue.put({
            "type": "complete",
            "data": result
        })
        save_log_to_db(project_id, "✅ 分析完成!", "success")

    except Exception as e:
        import traceback
        traceback.print_exc()
        event_queue.put({
            "type": "error",
            "data": {"error": str(e)}
        })
        save_log_to_db(project_id, f"❌ 错误: {str(e)}", "error")
    finally:
        event_queue.put(_STREAM_END)


def _build_streaming_response(project_id: str, save_to_db: bool) -> StreamingResponse:
    """
    构建 StreamingResponse。
    
    使用 run_in_executor 在线程池中运行同步分析任务，
    确保不会阻塞 FastAPI 的事件循环。
    """

    async def event_generator():
        # 发送一条注释行，帮助部分客户端/代理尽快开始处理流
        yield ": stream-start\n\n"

        # 使用线程安全的队列在同步线程和异步代码之间传递事件
        event_queue: queue.Queue = queue.Queue()

        # 获取当前事件循环
        loop = asyncio.get_running_loop()
        
        # 在线程池中启动分析任务（非阻塞）
        # 使用 run_in_executor 正确地将同步代码放到线程池执行
        analysis_future = loop.run_in_executor(
            _analysis_executor,
            _run_analysis_in_thread,
            project_id,
            save_to_db,
            event_queue
        )

        # 心跳计时器
        last_heartbeat = time.time()

        try:
            while True:
                # 非阻塞地检查队列
                try:
                    event = event_queue.get_nowait()
                except queue.Empty:
                    # 队列为空时，检查是否需要发送心跳
                    current_time = time.time()
                    if current_time - last_heartbeat >= _HEARTBEAT_INTERVAL:
                        # 发送 SSE 心跳（注释行），保持连接活跃
                        yield ": heartbeat\n\n"
                        last_heartbeat = current_time
                    
                    # 让出控制权给其他协程
                    await asyncio.sleep(0.02)
                    continue

                if event is _STREAM_END:
                    break

                event_type = event.get("type", "unknown")
                event_data = event.get("data", {})

                # 在特定阶段完成后添加 refresh 事件
                if event_type == "phase_complete":
                    phase = event_data.get("phase", "")

                    # 先发送原始事件
                    yield _sse_data(event)

                    # 根据阶段发送 refresh 事件
                    if phase == "screenplay":
                        yield _sse_data(
                            {
                                "type": "refresh",
                                "data": {"scope": "screenplay", "message": "剧本已生成"},
                            }
                        )
                    elif phase == "summary":
                        yield _sse_data(
                            {
                                "type": "refresh",
                                "data": {"scope": "project_meta", "message": "项目元数据已更新"},
                            }
                        )
                    elif phase == "style":
                        yield _sse_data(
                            {
                                "type": "refresh",
                                "data": {"scope": "style", "message": "项目风格已更新"},
                            }
                        )
                    elif phase == "entities":
                        yield _sse_data(
                            {
                                "type": "refresh",
                                "data": {"scope": "entities", "message": "角色和道具数据已更新"},
                            }
                        )
                    elif phase == "scenes":
                        yield _sse_data(
                            {
                                "type": "refresh",
                                "data": {"scope": "scenes", "message": "场景数据已更新"},
                            }
                        )
                    elif phase == "shots":
                        yield _sse_data(
                            {
                                "type": "refresh",
                                "data": {"scope": "storyboard", "message": "分镜头数据已更新"},
                            }
                        )
                else:
                    yield _sse_data(event)

        except asyncio.CancelledError:
            # 客户端断开连接时，取消正在运行的分析任务
            analysis_future.cancel()
            return
        except Exception as e:
            yield _sse_data({"type": "error", "data": {"error": str(e)}})
        finally:
            # 确保线程任务完成（可选：等待一小段时间让线程清理）
            if not analysis_future.done():
                # 不强制等待，让线程自然结束
                pass

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁用 nginx 缓冲
        },
    )


# ============ Pydantic 模型 ============

class RunAnalysisRequest(BaseModel):
    """运行分析请求"""
    project_id: str = Field(..., description="项目 UUID")
    save_to_db: bool = Field(True, description="是否保存到数据库")


# ============ 流式分析接口 ============

@router.post("/run/stream", summary="流式运行小说分析")
async def run_analysis_stream(request: RunAnalysisRequest):
    """
    流式运行小说分析（SSE 接口）
    
    使用 Server-Sent Events (SSE) 返回分析过程中的事件流。
    
    - **project_id**: 项目 UUID（必填）
    - **save_to_db**: 是否保存到数据库（默认 True）
    
    ## 事件类型
    
    事件格式为 JSON，包含 `type` 和 `data` 字段：
    
    - `phase_start`: 阶段开始
      ```json
      {"type": "phase_start", "data": {"phase": "phase1", "message": "开始分析项目概要"}}
      ```
    
    - `progress`: 进度更新
      ```json
      {"type": "progress", "data": {"phase": "phase1", "message": "...", "progress": 25}}
      ```
    
    - `log`: 日志消息
      ```json
      {"type": "log", "data": {"message": "..."}}
      ```
    
    - `phase_complete`: 阶段完成（包含结果数据）
      ```json
      {"type": "phase_complete", "data": {"phase": "summary", "result": {...}}}
      ```
    
    - `refresh`: 前端应刷新界面（数据库有更新）
      ```json
      {"type": "refresh", "data": {"scope": "entities", "message": "实体数据已更新"}}
      ```
    
    - `token`: LLM 流式输出 token
      ```json
      {"type": "token", "data": {"token": "..."}}
      ```
    
    - `complete`: 分析完成
      ```json
      {"type": "complete", "data": {...完整结果...}}
      ```
    
    - `error`: 错误
      ```json
      {"type": "error", "data": {"error": "错误信息"}}
      ```
    """
    return _build_streaming_response(request.project_id, request.save_to_db)


@router.get("/run/stream", summary="流式运行小说分析（GET / SSE）")
async def run_analysis_stream_get(project_id: str, save_to_db: bool = True):
    """
    GET 版 SSE：便于前端使用 EventSource 订阅（更稳定的浏览器 SSE 实现）。
    """
    return _build_streaming_response(project_id, save_to_db)
