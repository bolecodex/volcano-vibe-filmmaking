# -*- coding: utf-8 -*-
"""
🎬 Seedance Video Agent

基于字节跳动 Seedance (即舞) 模型的视频生成 Agent，支持多轮对话

功能特性:
- 文生视频 (Text-to-Video)
- 图生视频 (Image-to-Video)
- 快速版模型 (Fast Models)
- 流式输出 (Streaming Output)
- 多轮对话 (Multi-turn Conversation)
- CLI 命令行启动

使用方式:

1. 类实例化方式（推荐）:
    ```python
    from agents.seedance_video_agent import SeedanceVideoAgent
    
    agent = SeedanceVideoAgent()
    
    # 同步对话
    response = agent.chat("生成一个跳舞视频")
    
    # 流式对话
    for chunk in agent.chat_stream("生成一个日落视频"):
        print(chunk, end="", flush=True)
    ```

2. 工厂函数方式:
    ```python
    from agents.seedance_video_agent import create_seedance_video_agent, run_agent_stream
    
    agent, checkpointer = create_seedance_video_agent()
    
    for chunk in run_agent_stream("生成一个跳舞视频", agent=agent):
        print(chunk, end="", flush=True)
    ```

3. 命令行方式:
    ```bash
    python -m agents.seedance_video_agent -i              # 交互模式
    python -m agents.seedance_video_agent -q "生成视频"   # 单次查询
    python -m agents.seedance_video_agent --test          # 运行测试
    ```
"""

from .agent import (
    SeedanceVideoAgent,
    create_seedance_video_agent,
    run_agent,
    run_agent_stream,
)
from .tools import (
    ALL_TOOLS,
    SEEDANCE_VIDEO_TOOLS,
    seedance_text_to_video,
    seedance_image_to_video,
    seedance_fast_text_to_video,
    seedance_fast_image_to_video,
    seedance_query_task,
    seedance_wait_for_task,
)
from .state import VideoGenState, TaskRecord, TaskStatus

__all__ = [
    # Agent
    "SeedanceVideoAgent",
    "create_seedance_video_agent",
    "run_agent",
    "run_agent_stream",
    # Tools
    "ALL_TOOLS",
    "SEEDANCE_VIDEO_TOOLS",
    "seedance_text_to_video",
    "seedance_image_to_video",
    "seedance_fast_text_to_video",
    "seedance_fast_image_to_video",
    "seedance_query_task",
    "seedance_wait_for_task",
    # State
    "VideoGenState",
    "TaskRecord",
    "TaskStatus",
]
