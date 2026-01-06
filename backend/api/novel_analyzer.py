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
    async def event_generator():
        """生成 SSE 事件流"""
        print("[SSE] event_generator started")
        
        # 使用线程安全的队列在同步线程和异步代码之间传递事件
        event_queue: queue.Queue = queue.Queue()
        
        def run_sync_generator():
            """在单独的线程中运行同步生成器"""
            print("[SSE] Thread started")
            try:
                # 创建编排器
                orchestrator = NovelAnalyzerOrchestrator(
                    verbose=False,
                    streaming=True,
                    save_to_db=request.save_to_db,
                )
                print("[SSE] Orchestrator created")
                
                # 使用流式运行
                for event in orchestrator.run_stream(request.project_id):
                    print(f"[SSE] Event queued: {event.get('type', 'unknown')}")
                    event_queue.put(event)
                    
            except Exception as e:
                print(f"[SSE] Error in thread: {e}")
                import traceback
                traceback.print_exc()
                error_event = {
                    "type": "error",
                    "data": {"error": str(e)}
                }
                event_queue.put(error_event)
            finally:
                # 标记生成器结束
                print("[SSE] Thread finished, sending STREAM_END")
                event_queue.put(_STREAM_END)
        
        # 启动后台线程运行同步生成器
        thread = threading.Thread(target=run_sync_generator, daemon=True)
        thread.start()
        print("[SSE] Thread started, entering main loop")
        
        try:
            while True:
                # 非阻塞地检查队列，每隔 10ms 检查一次
                try:
                    event = event_queue.get_nowait()
                except queue.Empty:
                    # 队列为空，等待一小段时间后重试
                    await asyncio.sleep(0.01)
                    continue
                
                print(f"[SSE] Got event from queue: {event if event is not _STREAM_END else 'STREAM_END'}")
                
                # 检查是否结束
                if event is _STREAM_END:
                    print("[SSE] Stream end received, breaking loop")
                    break
                
                event_type = event.get("type", "unknown")
                event_data = event.get("data", {})
                
                # 在特定阶段完成后添加 refresh 事件
                if event_type == "phase_complete":
                    phase = event_data.get("phase", "")
                    
                    # 先发送原始事件
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                    
                    # 根据阶段发送 refresh 事件
                    if phase == "summary":
                        refresh_event = {
                            "type": "refresh",
                            "data": {
                                "scope": "project_meta",
                                "message": "项目元数据已更新"
                            }
                        }
                        yield f"data: {json.dumps(refresh_event, ensure_ascii=False)}\n\n"
                    elif phase == "style":
                        refresh_event = {
                            "type": "refresh",
                            "data": {
                                "scope": "style",
                                "message": "项目风格已更新"
                            }
                        }
                        yield f"data: {json.dumps(refresh_event, ensure_ascii=False)}\n\n"
                    elif phase == "entities":
                        refresh_event = {
                            "type": "refresh",
                            "data": {
                                "scope": "entities",
                                "message": "角色和道具数据已更新"
                            }
                        }
                        yield f"data: {json.dumps(refresh_event, ensure_ascii=False)}\n\n"
                    elif phase == "scenes":
                        refresh_event = {
                            "type": "refresh",
                            "data": {
                                "scope": "scenes",
                                "message": "场景和分镜数据已更新"
                            }
                        }
                        yield f"data: {json.dumps(refresh_event, ensure_ascii=False)}\n\n"
                else:
                    # 发送事件
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            
        except Exception as e:
            error_event = {
                "type": "error",
                "data": {"error": str(e)}
            }
            yield f"data: {json.dumps(error_event, ensure_ascii=False)}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁用 nginx 缓冲
        }
    )
