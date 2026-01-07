# -*- coding: utf-8 -*-
"""
📚 小说分析 API

提供小说分析的流式执行接口。
支持 SSE (Server-Sent Events) 流式输出。
"""
import json
import asyncio
import queue
import threading

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from agents.novel_analyzer import NovelAnalyzerOrchestrator

router = APIRouter()

# 特殊标记：表示生成器结束
_STREAM_END = object()

def _sse_data(event: dict) -> str:
    """将事件包装为 SSE data 行。"""
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


def _build_streaming_response(project_id: str, save_to_db: bool) -> StreamingResponse:
    """构建 StreamingResponse，用线程运行同步生成器，避免阻塞事件循环。"""

    async def event_generator():
        # 发送一条注释行，帮助部分客户端/代理尽快开始处理流
        yield ": stream-start\n\n"

        # 使用线程安全的队列在同步线程和异步代码之间传递事件
        event_queue: queue.Queue = queue.Queue()

        def run_sync_generator():
            """在单独的线程中运行同步生成器"""
            try:
                orchestrator = NovelAnalyzerOrchestrator(
                    verbose=False,
                    streaming=True,
                    save_to_db=save_to_db,
                )

                for event in orchestrator.run_stream(project_id):
                    event_queue.put(event)

            except Exception as e:
                error_event = {"type": "error", "data": {"error": str(e)}}
                event_queue.put(error_event)
            finally:
                event_queue.put(_STREAM_END)

        threading.Thread(target=run_sync_generator, daemon=True).start()

        try:
            while True:
                try:
                    event = event_queue.get_nowait()
                except queue.Empty:
                    await asyncio.sleep(0.01)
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
                                "data": {"scope": "scenes", "message": "场景和分镜数据已更新"},
                            }
                        )
                else:
                    yield _sse_data(event)

        except asyncio.CancelledError:
            # 客户端断开连接时，直接结束生成器
            return
        except Exception as e:
            yield _sse_data({"type": "error", "data": {"error": str(e)}})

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
