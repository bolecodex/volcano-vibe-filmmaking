# -*- coding: utf-8 -*-
"""
小说项目助手 API

提供与 NovelProjectAgent 交互的 REST API 接口，支持流式对话。

接口规范：
- POST /novel-project/sessions - 创建会话
- GET /novel-project/sessions - 获取会话列表（支持分页和项目过滤）
- GET /novel-project/sessions/{session_id}/history - 获取会话历史
- POST /novel-project/chat - 非流式对话
- POST /novel-project/chat/stream - 流式对话 (SSE) - 纯文本模式
- POST /novel-project/chat/stream/structured - 流式对话 (SSE) - 结构化事件模式
- DELETE /novel-project/sessions/{session_id} - 删除会话
- POST /novel-project/sessions/{session_id}/new - 开启新对话
"""

import uuid
import json
import asyncio
import queue
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, List, Optional, Literal
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

# 导入会话历史服务
from backend.services import session_history_service

# 特殊标记：表示流结束
_STREAM_END = object()


def _enhance_message_with_page_context(message: str, page_context: Optional["PageContext"]) -> str:
    """
    用页面上下文增强用户消息
    
    将 page_context 转换为 <page_context> 标签，注入到用户消息前面。
    这样 Agent 可以从消息中解析上下文，快速理解用户意图。
    
    Args:
        message: 原始用户消息
        page_context: 页面上下文（可选）
        
    Returns:
        增强后的消息（如果有上下文）或原始消息
    """
    if not page_context:
        return message
    
    context_text = page_context.to_prompt_text()
    if not context_text:
        return message
    
    # 用 <page_context> 标签包裹上下文，便于 Agent 解析
    enhanced_message = f"""<page_context>
{context_text}
</page_context>

{message}"""
    
    return enhanced_message

# 专用线程池：运行 LLM/Agent 的同步逻辑，避免阻塞 FastAPI 事件循环
# 同时限制并发，避免占满默认线程池影响其他接口
_agent_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="novel_project_agent_")

# ========== Pydantic 模型 ==========

# ---------- PageContext 模型（页面上下文） ----------

class EntityFocus(BaseModel):
    """聚焦的实体信息"""
    type: Literal['character', 'scene', 'shot', 'prop', 'style', 'screenplay']
    id: int
    name: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


class SelectedEntity(BaseModel):
    """选中的实体"""
    type: str
    id: int
    name: Optional[str] = None


class PageState(BaseModel):
    """页面状态"""
    editing: Optional[bool] = None
    modal: Optional[str] = None
    expanded: Optional[List[str]] = None


class PageContext(BaseModel):
    """
    页面上下文信息
    
    用于前端传递用户当前所在页面、聚焦实体等信息，
    帮助 Agent 快速理解用户意图，减少反问。
    """
    page: str = Field(..., description="当前页面标识")
    tab: Optional[str] = Field(None, description="当前 Tab 标识")
    focus: Optional[EntityFocus] = Field(None, description="当前聚焦的实体")
    selected: Optional[List[SelectedEntity]] = Field(None, description="选中的实体列表（批量操作）")
    state: Optional[PageState] = Field(None, description="页面状态")
    
    def to_prompt_text(self) -> str:
        """
        转换为适合注入提示词的文本格式
        
        Returns:
            格式化的页面上下文文本，用于注入到用户消息前
        """
        lines = []
        
        # 页面位置
        page_display = self._get_page_display()
        lines.append(f"📍 页面: {page_display}")
        
        # 聚焦实体
        if self.focus:
            lines.append(f"🎯 聚焦: {self._format_focus()}")
        
        # 选中实体（包含详细 ID 列表）
        if self.selected and len(self.selected) > 0:
            entity_types = set(e.type for e in self.selected)
            type_display = self._get_entity_type_display(list(entity_types)[0]) if len(entity_types) == 1 else "实体"
            # 构建选中实体的详细列表
            selected_items = []
            for e in self.selected:
                e_type = self._get_entity_type_display(e.type)
                e_name = e.name or f"ID:{e.id}"
                selected_items.append(f"{e_type}「{e_name}」(ID:{e.id})")
            lines.append(f"☑️ 已选: {len(self.selected)} 个{type_display} → {', '.join(selected_items)}")
        
        # 编辑状态
        if self.state and self.state.editing:
            lines.append("✏️ 编辑中")
        
        return "\n".join(lines)
    
    def _get_page_display(self) -> str:
        """获取页面的友好显示名称"""
        page_names = {
            "workbench": "项目工作台",
            "home": "首页",
            "library": "素材库",
            "settings": "设置",
        }
        tab_names = {
            "characters": "角色列表",
            "scenes": "场景列表",
            "storyboard": "分镜头列表",
            "shots": "分镜列表",
            "props": "道具列表",
            "style": "风格设置",
            "screenplay": "剧本",
            "overview": "概览",
        }
        
        page_display = page_names.get(self.page, self.page)
        if self.tab:
            tab_display = tab_names.get(self.tab, self.tab)
            return f"{page_display} > {tab_display}"
        return page_display
    
    def _get_entity_type_display(self, entity_type: str) -> str:
        """获取实体类型的中文名称"""
        type_names = {
            "character": "角色",
            "scene": "场景",
            "shot": "分镜",
            "prop": "道具",
            "style": "风格",
            "screenplay": "剧本",
        }
        return type_names.get(entity_type, entity_type)
    
    def _format_focus(self) -> str:
        """格式化聚焦实体信息"""
        if not self.focus:
            return ""
        
        type_display = self._get_entity_type_display(self.focus.type)
        name = self.focus.name or f"ID:{self.focus.id}"
        result = f"{type_display}「{name}」(ID:{self.focus.id})"
        
        # 添加附加信息
        if self.focus.context:
            extras = []
            if "role_type" in self.focus.context:
                role_types = {
                    "protagonist": "主角",
                    "supporting": "配角",
                    "minor": "次要角色",
                    "extra": "群演",
                }
                role_display = role_types.get(self.focus.context["role_type"], self.focus.context["role_type"])
                extras.append(role_display)
            if "gender" in self.focus.context:
                extras.append(self.focus.context["gender"])
            if extras:
                result += f" [{'/'.join(extras)}]"
        
        return result


# ---------- 会话和对话模型 ----------

class CreateSessionRequest(BaseModel):
    """创建会话请求"""
    analysis_id: str  # 项目 UUID


class CreateSessionResponse(BaseModel):
    """创建会话响应"""
    success: bool
    message: str
    session_id: str
    analysis_id: str
    project_title: str | None = None


class ChatRequest(BaseModel):
    """对话请求"""
    session_id: str
    message: str
    page_context: Optional[PageContext] = Field(None, description="页面上下文信息（可选）")


class ChatResponse(BaseModel):
    """对话响应"""
    success: bool
    message: str
    response: str
    session_id: str


class NewConversationResponse(BaseModel):
    """新对话响应"""
    success: bool
    message: str
    thread_id: str


class SessionInfoResponse(BaseModel):
    """会话信息响应"""
    session_id: str
    analysis_id: str
    project_title: Optional[str] = None
    session_title: Optional[str] = None  # 会话标题（从首条用户消息生成）
    created_at: str
    updated_at: str
    message_count: int
    last_message: Optional[str] = None
    is_active: bool = True


class SessionListResponse(BaseModel):
    """会话列表响应"""
    success: bool
    sessions: List[SessionInfoResponse]
    total: int


class ChatMessageResponse(BaseModel):
    """聊天消息响应"""
    id: str
    role: str
    content: str
    timestamp: str


class SessionHistoryResponse(BaseModel):
    """会话历史响应"""
    success: bool
    session_id: str
    analysis_id: str
    project_title: Optional[str] = None
    created_at: str
    updated_at: str
    messages: List[ChatMessageResponse]


# ========== 会话管理 ==========

# 存储活跃的 Agent 实例
# key: session_id, value: NovelProjectAgent instance
_agent_sessions: Dict[str, Any] = {}


def get_agent(session_id: str):
    """获取指定会话的 Agent"""
    if session_id not in _agent_sessions:
        return None
    return _agent_sessions[session_id]


def create_agent_session(project_id: str, session_id: str = None) -> tuple[str, Any, str | None]:
    """
    创建新的 Agent 会话
    
    Args:
        project_id: 项目 UUID
        session_id: 会话 ID（可选，传入则使用该 ID 作为 thread_id 恢复历史对话）
        
    Returns:
        (session_id, agent, project_title) 元组
    """
    from agents.novel_project_agent import NovelProjectAgent
    
    # 生成或使用传入的会话 ID
    if session_id is None:
        session_id = str(uuid.uuid4())
    
    # 创建 Agent 实例，使用 session_id 作为 thread_id
    # 这样可以从 SQLite checkpointer 恢复对话历史
    agent = NovelProjectAgent(
        project_id=project_id,
        thread_id=session_id,  # 使用 session_id 作为 thread_id
        verbose=False,
    )
    
    # 存储 Agent
    _agent_sessions[session_id] = agent
    
    return session_id, agent, agent.project_name


def delete_agent_session(session_id: str) -> bool:
    """删除 Agent 会话"""
    if session_id in _agent_sessions:
        del _agent_sessions[session_id]
        return True
    return False


def resume_agent_session(session_id: str) -> tuple[bool, Any, str | None]:
    """
    恢复已存在的会话（重新创建 Agent 并关联到已有 session_id）
    
    使用 session_id 作为 thread_id，这样可以从 SQLite checkpointer 
    恢复对话历史上下文。
    
    Args:
        session_id: 已有的会话 ID
        
    Returns:
        (success, agent, project_title) 元组
    """
    from agents.novel_project_agent import NovelProjectAgent
    
    # 如果 Agent 已经在内存中，直接返回
    if session_id in _agent_sessions:
        agent = _agent_sessions[session_id]
        return True, agent, getattr(agent, 'project_name', None)
    
    # 获取会话历史以找到 analysis_id
    history = session_history_service.get_session_history(session_id)
    if not history:
        return False, None, None
    
    # 创建新的 Agent 实例，使用 session_id 作为 thread_id
    # 这样可以从 SQLite checkpointer 恢复对话历史
    try:
        agent = NovelProjectAgent(
            project_id=history.analysis_id,
            thread_id=session_id,  # 关键：使用 session_id 作为 thread_id 恢复历史
            verbose=False,
        )
        
        # 存储 Agent，关联到已有的 session_id
        _agent_sessions[session_id] = agent
        
        # 重新激活会话
        session_history_service.reactivate_session(session_id)
        
        return True, agent, agent.project_name
    except Exception:
        return False, None, None


# ========== 路由定义 ==========

router = APIRouter()


@router.post("/sessions", response_model=CreateSessionResponse, summary="创建项目助手会话")
async def create_session(request: CreateSessionRequest):
    """
    创建小说项目助手会话
    
    - 绑定到指定的项目 (analysis_id)
    - 返回会话 ID 用于后续对话
    - 同时创建本地会话历史记录
    """
    try:
        loop = asyncio.get_running_loop()
        session_id, agent, project_title = await loop.run_in_executor(
            _agent_executor,
            create_agent_session,
            request.analysis_id,
        )
        
        # 创建会话历史记录
        session_history_service.create_session_history(
            session_id=session_id,
            analysis_id=request.analysis_id,
            project_title=project_title,
        )
        
        return CreateSessionResponse(
            success=True,
            message="会话创建成功",
            session_id=session_id,
            analysis_id=request.analysis_id,
            project_title=project_title,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建会话失败: {str(e)}")


@router.post("/chat", response_model=ChatResponse, summary="与项目助手对话（非流式）")
async def chat(request: ChatRequest):
    """
    与项目助手进行对话（非流式）
    
    - 使用 session_id 标识会话
    - 返回完整的回复内容
    - 自动保存对话历史到本地文件
    - 自动恢复历史会话（如果 Agent 不在内存中）
    """
    agent = get_agent(request.session_id)
    
    # 如果 Agent 不在内存中，尝试自动恢复
    if not agent:
        loop = asyncio.get_running_loop()
        success, agent, _ = await loop.run_in_executor(
            _agent_executor,
            resume_agent_session,
            request.session_id,
        )
        if not success or not agent:
            raise HTTPException(status_code=404, detail="会话不存在或已过期")
    
    try:
        # 保存用户消息（保存原始消息，不含上下文标签）
        session_history_service.add_message(
            session_id=request.session_id,
            role="user",
            content=request.message,
        )
        
        # 用页面上下文增强消息
        enhanced_message = _enhance_message_with_page_context(request.message, request.page_context)
        
        loop = asyncio.get_running_loop()
        response = await loop.run_in_executor(_agent_executor, agent.chat, enhanced_message)
        
        # 保存助手回复
        session_history_service.add_message(
            session_id=request.session_id,
            role="assistant",
            content=response,
        )
        
        return ChatResponse(
            success=True,
            message="对话成功",
            response=response,
            session_id=request.session_id,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"对话失败: {str(e)}")


@router.post("/chat/stream", summary="与项目助手流式对话（SSE）")
async def chat_stream(request: ChatRequest):
    """
    与项目助手进行流式对话（SSE）
    
    - 使用 session_id 标识会话
    - 通过 Server-Sent Events 返回流式内容
    - 事件格式: data: 内容\\n\\n
    - 完成标记: data: [DONE]\\n\\n
    - 错误标记: data: [ERROR]错误信息\\n\\n
    - 自动保存对话历史到本地文件
    - 自动恢复历史会话（如果 Agent 不在内存中）
    """
    agent = get_agent(request.session_id)
    
    # 如果 Agent 不在内存中，尝试自动恢复
    if not agent:
        loop = asyncio.get_running_loop()
        success, agent, _ = await loop.run_in_executor(
            _agent_executor,
            resume_agent_session,
            request.session_id,
        )
        if not success or not agent:
            raise HTTPException(status_code=404, detail="会话不存在或已过期")
    
    # 保存用户消息（保存原始消息，不含上下文标签）
    session_history_service.add_message(
        session_id=request.session_id,
        role="user",
        content=request.message,
    )
    
    # 用页面上下文增强消息
    enhanced_message = _enhance_message_with_page_context(request.message, request.page_context)
    
    async def generate():
        # 用线程安全队列把同步 generator 的 chunk "搬运"到 async generator
        event_queue: queue.Queue = queue.Queue()
        loop = asyncio.get_running_loop()
        full_response: list[str] = []  # 收集完整回复用于保存历史
        
        def _run_stream_in_thread():
            try:
                for chunk in agent.chat_stream(enhanced_message):
                    if chunk:
                        event_queue.put({"type": "chunk", "data": chunk})
                
                # 流结束后获取 token 使用信息
                usage_info = agent.get_usage_info()
                if usage_info:
                    event_queue.put({"type": "usage", "data": usage_info})
            except Exception as e:
                event_queue.put({"type": "error", "data": str(e)})
            finally:
                event_queue.put(_STREAM_END)
        
        stream_future = loop.run_in_executor(_agent_executor, _run_stream_in_thread)
        
        try:
            yield ": stream-start\n\n"
            
            usage_info = None  # 保存 usage 信息
            
            while True:
                try:
                    event = event_queue.get_nowait()
                except queue.Empty:
                    # 让出控制权，避免阻塞事件循环
                    await asyncio.sleep(0.02)
                    continue
                
                if event is _STREAM_END:
                    break
                
                if event.get("type") == "error":
                    yield f"data: [ERROR]{event.get('data', '')}\n\n"
                    return
                
                if event.get("type") == "usage":
                    # 保存 usage 信息，稍后发送
                    usage_info = event.get("data")
                    continue
                
                chunk = event.get("data", "")
                if not chunk:
                    continue
                
                # 收集完整回复
                full_response.append(chunk)
                
                # 处理多行内容：每行都加 data: 前缀
                lines = chunk.split("\n")
                for i, line in enumerate(lines):
                    yield f"data: {line}\n"
                    if i < len(lines) - 1:
                        yield "data: \n"
                yield "\n"
            
            # 保存助手回复到历史
            if full_response:
                session_history_service.add_message(
                    session_id=request.session_id,
                    role="assistant",
                    content="".join(full_response),
                )
            
            # 发送 token 使用信息（在 [DONE] 之前）
            if usage_info:
                usage_json = json.dumps(usage_info, ensure_ascii=False)
                yield f"event: usage\ndata: {usage_json}\n\n"
            
            # 发送完成标记
            yield "data: [DONE]\n\n"
            
        except asyncio.CancelledError:
            # 客户端断开连接：尽量取消 future（线程内 LLM 调用未必可中断）
            stream_future.cancel()
            return
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


@router.post("/chat/stream/structured", summary="与项目助手流式对话（结构化事件 SSE）")
async def chat_stream_structured(request: ChatRequest):
    """
    与项目助手进行流式对话（结构化事件模式）
    
    返回结构化的事件流，包含思考过程、工具调用、执行结果等信息。
    
    事件格式（JSON）:
    - text: {"type": "text", "content": "..."}
    - tool_call: {"type": "tool_call", "id": "xxx", "name": "...", "args": {...}}
    - tool_result: {"type": "tool_result", "id": "xxx", "name": "...", "success": true/false, "result": "..."}
    - error: {"type": "error", "message": "..."}
    - usage: {"type": "usage", "data": {...}}
    - done: {"type": "done"}
    
    SSE 格式: event: <type>\\ndata: <json>\\n\\n
    """
    agent = get_agent(request.session_id)
    
    # 如果 Agent 不在内存中，尝试自动恢复
    if not agent:
        loop = asyncio.get_running_loop()
        success, agent, _ = await loop.run_in_executor(
            _agent_executor,
            resume_agent_session,
            request.session_id,
        )
        if not success or not agent:
            raise HTTPException(status_code=404, detail="会话不存在或已过期")
    
    # 保存用户消息（保存原始消息，不含上下文标签）
    session_history_service.add_message(
        session_id=request.session_id,
        role="user",
        content=request.message,
    )
    
    # 用页面上下文增强消息
    enhanced_message = _enhance_message_with_page_context(request.message, request.page_context)
    
    async def generate():
        event_queue: queue.Queue = queue.Queue()
        loop = asyncio.get_running_loop()
        full_response: list[str] = []  # 收集完整回复用于保存历史
        
        def _run_stream_in_thread():
            try:
                for event in agent.chat_stream_structured(enhanced_message):
                    event_queue.put(event)
                    
                # 流结束后获取 token 使用信息
                usage_info = agent.get_usage_info()
                if usage_info:
                    event_queue.put({"type": "usage", "data": usage_info})
            except Exception as e:
                event_queue.put({"type": "error", "message": str(e)})
            finally:
                event_queue.put(_STREAM_END)
        
        stream_future = loop.run_in_executor(_agent_executor, _run_stream_in_thread)
        
        try:
            # 发送流开始标记
            yield ": stream-start\n\n"
            
            usage_info = None
            seen_tool_results = set()  # 用于去重工具结果
            
            while True:
                try:
                    event = event_queue.get_nowait()
                except queue.Empty:
                    await asyncio.sleep(0.02)
                    continue
                
                if event is _STREAM_END:
                    break
                
                event_type = event.get("type", "")
                
                # 处理不同类型的事件
                if event_type == "text":
                    content = event.get("content", "")
                    if content:
                        full_response.append(content)
                        event_json = json.dumps(event, ensure_ascii=False)
                        yield f"event: text\ndata: {event_json}\n\n"
                
                elif event_type == "tool_call":
                    event_json = json.dumps(event, ensure_ascii=False)
                    yield f"event: tool_call\ndata: {event_json}\n\n"
                
                elif event_type == "tool_result":
                    # 去重：同一工具调用可能从 messages 和 updates 两个通道收到
                    result_key = (event.get("id", ""), event.get("name", ""))
                    if result_key not in seen_tool_results:
                        seen_tool_results.add(result_key)
                        event_json = json.dumps(event, ensure_ascii=False)
                        yield f"event: tool_result\ndata: {event_json}\n\n"
                
                elif event_type == "error":
                    event_json = json.dumps(event, ensure_ascii=False)
                    yield f"event: error\ndata: {event_json}\n\n"
                
                elif event_type == "usage":
                    usage_info = event.get("data")
                
                elif event_type == "done":
                    # 先不发送，等最后统一发送
                    pass
            
            # 保存助手回复到历史
            if full_response:
                session_history_service.add_message(
                    session_id=request.session_id,
                    role="assistant",
                    content="".join(full_response),
                )
            
            # 发送 usage 信息
            if usage_info:
                usage_event = {"type": "usage", "data": usage_info}
                usage_json = json.dumps(usage_event, ensure_ascii=False)
                yield f"event: usage\ndata: {usage_json}\n\n"
            
            # 发送完成标记
            done_event = {"type": "done"}
            done_json = json.dumps(done_event, ensure_ascii=False)
            yield f"event: done\ndata: {done_json}\n\n"
            
        except asyncio.CancelledError:
            stream_future.cancel()
            return
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


@router.delete("/sessions/{session_id}", summary="删除项目助手会话")
async def delete_session(session_id: str):
    """
    删除项目助手会话
    
    - 清理 Agent 实例
    - 标记会话历史为非活跃（保留历史记录）
    """
    deleted = delete_agent_session(session_id)
    # 标记历史为非活跃（即使内存中不存在也尝试标记）
    session_history_service.mark_session_inactive(session_id)
    
    if deleted:
        return {"success": True, "message": "会话已删除"}
    else:
        # 即使内存中不存在，如果历史记录存在也返回成功
        history = session_history_service.get_session_history(session_id)
        if history:
            return {"success": True, "message": "会话已标记为非活跃"}
        raise HTTPException(status_code=404, detail="会话不存在")


@router.post("/sessions/{session_id}/resume", summary="恢复历史会话")
async def resume_session(session_id: str):
    """
    恢复历史会话
    
    - 重新创建 Agent 实例并关联到已有会话
    - 重新激活会话状态
    - 可用于继续之前的对话
    """
    try:
        loop = asyncio.get_running_loop()
        success, agent, project_title = await loop.run_in_executor(
            _agent_executor,
            resume_agent_session,
            session_id,
        )
        
        if not success:
            raise HTTPException(status_code=404, detail="会话不存在或恢复失败")
        
        return {
            "success": True,
            "message": "会话已恢复",
            "session_id": session_id,
            "project_title": project_title,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"恢复会话失败: {str(e)}")


class NewSessionResponse(BaseModel):
    """新建会话响应"""
    success: bool
    message: str
    session_id: str
    project_title: Optional[str] = None


@router.post("/sessions/{session_id}/new", response_model=NewSessionResponse, summary="新建会话")
async def new_conversation(session_id: str):
    """
    新建会话
    
    - 将当前会话标记为非活跃（保留历史）
    - 创建一个全新的会话（新 session_id）
    - 返回新会话 ID
    """
    # 获取当前会话的 Agent 来获取 project_id
    agent = get_agent(session_id)
    
    # 如果 Agent 不在内存中，尝试从历史获取 analysis_id
    if not agent:
        history = session_history_service.get_session_history(session_id)
        if not history:
            raise HTTPException(status_code=404, detail="会话不存在或已过期")
        analysis_id = history.analysis_id
        project_title = history.project_title
    else:
        analysis_id = getattr(agent, 'project_id', None)
        project_title = getattr(agent, 'project_name', None)
        if not analysis_id:
            raise HTTPException(status_code=500, detail="无法获取项目 ID")
    
    try:
        # 1. 标记旧会话为非活跃（保留历史）
        session_history_service.mark_session_inactive(session_id)
        
        # 2. 清理旧 Agent
        delete_agent_session(session_id)
        
        # 3. 创建新会话
        loop = asyncio.get_running_loop()
        new_session_id, new_agent, new_project_title = await loop.run_in_executor(
            _agent_executor,
            create_agent_session,
            analysis_id,
        )
        
        # 4. 创建新会话历史
        session_history_service.create_session_history(
            session_id=new_session_id,
            analysis_id=analysis_id,
            project_title=new_project_title or project_title,
        )
        
        return NewSessionResponse(
            success=True,
            message="已创建新会话",
            session_id=new_session_id,
            project_title=new_project_title or project_title,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"新建会话失败: {str(e)}")


# ========== 会话历史 API ==========

@router.get("/sessions", response_model=SessionListResponse, summary="获取会话列表")
async def list_sessions(
    analysis_id: Optional[str] = Query(None, description="按项目 UUID 过滤"),
    limit: int = Query(50, ge=1, le=100, description="返回数量限制"),
    offset: int = Query(0, ge=0, description="偏移量"),
):
    """
    获取会话列表
    
    - 支持按项目 UUID 过滤
    - 按更新时间倒序排列
    - 支持分页
    """
    try:
        # 不返回空会话（没有消息的会话）
        sessions = session_history_service.list_sessions(
            analysis_id=analysis_id,
            limit=limit,
            offset=offset,
            include_empty=False,  # 过滤空会话
        )
        total = session_history_service.get_sessions_count(
            analysis_id=analysis_id,
            include_empty=False,  # 统计也不包含空会话
        )
        
        return SessionListResponse(
            success=True,
            sessions=[
                SessionInfoResponse(
                    session_id=s.session_id,
                    analysis_id=s.analysis_id,
                    project_title=s.project_title,
                    session_title=s.session_title,  # 会话标题
                    created_at=s.created_at,
                    updated_at=s.updated_at,
                    message_count=s.message_count,
                    last_message=s.last_message,
                    is_active=s.is_active,
                )
                for s in sessions
            ],
            total=total,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取会话列表失败: {str(e)}")


@router.get("/sessions/{session_id}/history", response_model=SessionHistoryResponse, summary="获取会话历史")
async def get_session_history(session_id: str):
    """
    获取指定会话的完整对话历史
    
    - 返回所有聊天消息
    - 包含会话元信息
    """
    history = session_history_service.get_session_history(session_id)
    if not history:
        raise HTTPException(status_code=404, detail="会话历史不存在")
    
    return SessionHistoryResponse(
        success=True,
        session_id=history.session_id,
        analysis_id=history.analysis_id,
        project_title=history.project_title,
        created_at=history.created_at,
        updated_at=history.updated_at,
        messages=[
            ChatMessageResponse(
                id=m.id,
                role=m.role,
                content=m.content,
                timestamp=m.timestamp,
            )
            for m in history.messages
        ],
    )

