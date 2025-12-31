"""
流式输出支持模块

提供 LLM 流式输出的回调处理器和工具函数。

使用示例:
    from core.config.streaming import StreamingCallback, stream_llm_call
    
    # 方式1: 使用回调
    callback = StreamingCallback(on_token=lambda t: print(t, end="", flush=True))
    response = llm.invoke(messages, config={"callbacks": [callback]})
    
    # 方式2: 使用流式生成器
    for chunk in stream_llm_call(llm, messages):
        print(chunk, end="", flush=True)
"""

from typing import Any, Callable, Iterator, List, Optional, Union
from dataclasses import dataclass, field


# ============================================================================
# 流式回调处理器
# ============================================================================

@dataclass
class StreamingCallback:
    """
    流式输出回调处理器
    
    用于处理 LLM 的流式 token 输出。
    
    使用示例:
        callback = StreamingCallback(
            on_token=lambda t: print(t, end="", flush=True),
            on_start=lambda: print("开始生成..."),
            on_end=lambda: print("\\n生成完成！")
        )
        
        # 使用 LangChain 回调
        response = llm.invoke(messages, config={"callbacks": [callback]})
    """
    
    # 回调函数
    on_token: Optional[Callable[[str], None]] = None  # 每个 token 的回调
    on_start: Optional[Callable[[], None]] = None      # 开始生成时的回调
    on_end: Optional[Callable[[], None]] = None        # 结束生成时的回调
    on_error: Optional[Callable[[Exception], None]] = None  # 错误时的回调
    
    # 累积的 tokens
    tokens: List[str] = field(default_factory=list)
    
    # 是否正在运行
    is_running: bool = False
    
    def __post_init__(self):
        """初始化后处理"""
        self.tokens = []
        self.is_running = False
    
    def reset(self):
        """重置状态"""
        self.tokens = []
        self.is_running = False
    
    def get_full_response(self) -> str:
        """获取完整响应"""
        return "".join(self.tokens)
    
    # LangChain 回调接口
    def on_llm_start(self, *args, **kwargs):
        """LLM 开始时调用"""
        self.reset()
        self.is_running = True
        if self.on_start:
            self.on_start()
    
    def on_llm_new_token(self, token: str, **kwargs):
        """收到新 token 时调用"""
        self.tokens.append(token)
        if self.on_token:
            self.on_token(token)
    
    def on_llm_end(self, *args, **kwargs):
        """LLM 结束时调用"""
        self.is_running = False
        if self.on_end:
            self.on_end()
    
    def on_llm_error(self, error: Exception, **kwargs):
        """LLM 错误时调用"""
        self.is_running = False
        if self.on_error:
            self.on_error(error)


# ============================================================================
# 流式调用工具函数
# ============================================================================

def stream_llm_call(
    llm: Any,
    messages: List[Any],
    on_token: Optional[Callable[[str], None]] = None,
) -> Iterator[str]:
    """
    流式调用 LLM 并逐个 yield token
    
    Args:
        llm: LLM 实例（需要支持 .stream() 方法）
        messages: 消息列表
        on_token: 可选的 token 回调函数
        
    Yields:
        每个生成的 token
        
    使用示例:
        for token in stream_llm_call(llm, messages):
            print(token, end="", flush=True)
    """
    try:
        for chunk in llm.stream(messages):
            # 处理不同类型的 chunk
            if hasattr(chunk, 'content'):
                token = chunk.content
            elif isinstance(chunk, str):
                token = chunk
            elif isinstance(chunk, dict) and 'content' in chunk:
                token = chunk['content']
            else:
                token = str(chunk)
            
            if token:
                if on_token:
                    on_token(token)
                yield token
                
    except Exception as e:
        raise RuntimeError(f"流式调用失败: {str(e)}") from e


def stream_llm_call_with_callback(
    llm: Any,
    messages: List[Any],
    callback: StreamingCallback,
) -> str:
    """
    使用回调的流式调用 LLM
    
    Args:
        llm: LLM 实例
        messages: 消息列表
        callback: 流式回调处理器
        
    Returns:
        完整的响应文本
        
    使用示例:
        callback = StreamingCallback(
            on_token=lambda t: print(t, end="", flush=True)
        )
        response = stream_llm_call_with_callback(llm, messages, callback)
    """
    callback.reset()
    callback.on_llm_start()
    
    try:
        for token in stream_llm_call(llm, messages, on_token=callback.on_llm_new_token):
            pass  # tokens 已经在回调中处理
        
        callback.on_llm_end()
        return callback.get_full_response()
        
    except Exception as e:
        callback.on_llm_error(e)
        raise


async def astream_llm_call(
    llm: Any,
    messages: List[Any],
    on_token: Optional[Callable[[str], None]] = None,
):
    """
    异步流式调用 LLM
    
    Args:
        llm: LLM 实例（需要支持 .astream() 方法）
        messages: 消息列表
        on_token: 可选的 token 回调函数
        
    Yields:
        每个生成的 token
        
    使用示例:
        async for token in astream_llm_call(llm, messages):
            print(token, end="", flush=True)
    """
    try:
        async for chunk in llm.astream(messages):
            # 处理不同类型的 chunk
            if hasattr(chunk, 'content'):
                token = chunk.content
            elif isinstance(chunk, str):
                token = chunk
            elif isinstance(chunk, dict) and 'content' in chunk:
                token = chunk['content']
            else:
                token = str(chunk)
            
            if token:
                if on_token:
                    on_token(token)
                yield token
                
    except Exception as e:
        raise RuntimeError(f"异步流式调用失败: {str(e)}") from e


# ============================================================================
# 便捷导出
# ============================================================================

__all__ = [
    "StreamingCallback",
    "stream_llm_call",
    "stream_llm_call_with_callback",
    "astream_llm_call",
]

