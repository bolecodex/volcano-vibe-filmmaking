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

主要组件:
- SeedanceVideoAgent: 标准视频生成 Agent
- SeedanceVideoDeepAgent: Deep Agent 版本，支持任务规划
- IMAGE_TO_VIDEO_WORKFLOW_TOOLS: 推荐的 "先图后视频" 工具集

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
    SEEDANCE_SYNC_TOOLS,
    IMAGE_GENERATION_TOOLS,
    IMAGE_TO_VIDEO_WORKFLOW_TOOLS,
    # 图片生成工具
    seedream_text_to_image,
    flux_pro_text_to_image,
    # 1.5 Pro (最高质量)
    seedance_text_to_video,
    seedance_image_to_video,
    seedance_text_to_video_sync,
    seedance_image_to_video_sync,
    # 1.0 Pro (标准版)
    seedance_v1_pro_text_to_video,
    seedance_v1_pro_image_to_video,
    seedance_v1_pro_text_to_video_sync,
    seedance_v1_pro_image_to_video_sync,
    # 1.0 Pro Fast (快速版)
    seedance_fast_text_to_video,
    seedance_fast_image_to_video,
    seedance_fast_text_to_video_sync,
    seedance_fast_image_to_video_sync,
    # 1.0 Lite
    seedance_lite_text_to_video,
    seedance_lite_image_to_video,
    seedance_lite_reference_to_video,
    seedance_lite_text_to_video_sync,
    seedance_lite_image_to_video_sync,
    seedance_lite_reference_to_video_sync,
    # 任务管理
    seedance_query_task,
    seedance_wait_for_task,
)
from .state import VideoGenState, TaskRecord, TaskStatus

# Deep Agent (可选，需要 deepagents 库)
try:
    from .deep_agent import (
        SeedanceVideoDeepAgent,
        create_seedance_deep_agent,
        DEEP_AGENT_SYSTEM_PROMPT,
    )
    _DEEP_AGENT_AVAILABLE = True
except ImportError:
    _DEEP_AGENT_AVAILABLE = False
    SeedanceVideoDeepAgent = None
    create_seedance_deep_agent = None
    DEEP_AGENT_SYSTEM_PROMPT = None

__all__ = [
    # Agent - 标准版
    "SeedanceVideoAgent",
    "create_seedance_video_agent",
    "run_agent",
    "run_agent_stream",
    # Agent - Deep Agent 版本
    "SeedanceVideoDeepAgent",
    "create_seedance_deep_agent",
    "DEEP_AGENT_SYSTEM_PROMPT",
    # 工具集合
    "ALL_TOOLS",
    "SEEDANCE_VIDEO_TOOLS",
    "SEEDANCE_SYNC_TOOLS",
    "IMAGE_GENERATION_TOOLS",
    "IMAGE_TO_VIDEO_WORKFLOW_TOOLS",
    # 图片生成工具
    "seedream_text_to_image",
    "flux_pro_text_to_image",
    # Tools - 1.5 Pro
    "seedance_text_to_video",
    "seedance_image_to_video",
    "seedance_text_to_video_sync",
    "seedance_image_to_video_sync",
    # Tools - 1.0 Pro
    "seedance_v1_pro_text_to_video",
    "seedance_v1_pro_image_to_video",
    "seedance_v1_pro_text_to_video_sync",
    "seedance_v1_pro_image_to_video_sync",
    # Tools - 1.0 Pro Fast
    "seedance_fast_text_to_video",
    "seedance_fast_image_to_video",
    "seedance_fast_text_to_video_sync",
    "seedance_fast_image_to_video_sync",
    # Tools - 1.0 Lite
    "seedance_lite_text_to_video",
    "seedance_lite_image_to_video",
    "seedance_lite_reference_to_video",
    "seedance_lite_text_to_video_sync",
    "seedance_lite_image_to_video_sync",
    "seedance_lite_reference_to_video_sync",
    # Tools - 任务管理
    "seedance_query_task",
    "seedance_wait_for_task",
    # State
    "VideoGenState",
    "TaskRecord",
    "TaskStatus",
]
