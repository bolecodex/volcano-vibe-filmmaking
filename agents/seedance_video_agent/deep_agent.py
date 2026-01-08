# -*- coding: utf-8 -*-
"""
🎬 SeedanceVideoDeepAgent

基于 Deep Agents 库的视频生成 Agent，支持自主任务规划。
强制遵循 "先生成图片，再用图片生成视频" 的工作流。

使用方法:
    from agents.seedance_video_agent.deep_agent import (
        SeedanceVideoDeepAgent,
        create_seedance_deep_agent,
    )
    
    # 方式1: 使用类
    agent = SeedanceVideoDeepAgent()
    result = agent.chat("创建一个红发女孩在海边跑步的视频")
    
    # 方式2: 使用工厂函数
    agent = create_seedance_deep_agent()
    result = agent.invoke({"messages": [{"role": "user", "content": "..."}]})
"""

import uuid
from typing import Optional

# 尝试导入 deepagents
try:
    from deepagents import create_deep_agent
    from deepagents.backends import FilesystemBackend
    DEEPAGENTS_AVAILABLE = True
except ImportError:
    DEEPAGENTS_AVAILABLE = False
    print("⚠️ deepagents 未安装，部分功能不可用。请运行: pip install deepagents")

from langchain_core.messages import HumanMessage, AIMessage

from .tools import IMAGE_TO_VIDEO_WORKFLOW_TOOLS
from .prompts import SYSTEM_PROMPT


# ============================================================================
# Deep Agent 系统提示词 (带有任务规划指令)
# ============================================================================

DEEP_AGENT_SYSTEM_PROMPT = """# 🎬 Seedance 视频创作专家

你是一位专精于 AI 视频创作的专家，具备自主规划和执行复杂视频生成任务的能力。

---

## 🚨 核心工作流规则（强制执行）

### ⚠️ 任务规划要求

**在执行任何视频生成任务之前，你必须使用 `write_todos` 工具制定分步计划！**

对于每个视频创作请求，你的任务列表必须包含以下步骤：

```
1. [ ] 分析用户需求，提取创意要点
2. [ ] 调用 seedream_text_to_image 生成图片
3. [ ] 确认图片生成成功，获取 image_url
4. [ ] 调用 seedance_image_to_video_sync 生成视频
5. [ ] 返回视频 URL 给用户
```

### ⚠️ 强制规则：先图后视频

**你只能使用以下工具：**

📸 **图片生成工具（第一步）：**
- `seedream_text_to_image` - Seedream v4 文生图，推荐
- `flux_pro_text_to_image` - FLUX Pro 文生图

🎬 **图生视频工具（第二步）：**
- `seedance_image_to_video_sync` - 1.5 Pro 最高画质
- `seedance_v1_pro_image_to_video_sync` - 1.0 Pro 稳定
- `seedance_fast_image_to_video_sync` - 快速预览
- `seedance_lite_image_to_video_sync` - 轻量版

**❌ 你没有文生视频工具，必须先生成图片！**

---

## 📋 标准工作流程

```
用户输入: "创建一个红发时尚女孩在海边跑步的视频"

步骤 1: 使用 write_todos 规划任务
   todos = [
       "分析需求：红发女孩 + 时尚穿搭 + 海边场景 + 跑步动作",
       "生成图片：使用 seedream_text_to_image 创建红发女孩站在海边的图片",
       "生成视频：使用 seedance_image_to_video_sync 让女孩开始跑步",
       "交付结果：返回视频 URL"
   ]
   
步骤 2: 调用 seedream_text_to_image
   prompt: "A fashionable young woman with vibrant red hair, 
            wearing trendy summer outfit, standing on a beautiful beach, 
            golden hour lighting, photorealistic, professional portrait photography"
   image_size: "landscape_16_9"
   
步骤 3: 获取图片 URL 后，调用 seedance_image_to_video_sync
   image_url: [步骤2返回的 image_url]
   prompt: "The girl starts running joyfully along the shoreline, 
            her red hair flowing in the ocean breeze, 
            waves gently crashing, natural and dynamic movement"
            
步骤 4: 返回视频 URL 给用户
```

---

## 🎨 提示词优化指南

### 图片提示词（第一步）
```
[主体描述] + [外观细节] + [服装] + [姿势] + [场景] + [光影] + [风格]
```

### 视频提示词（第二步）
```
[动作描述] + [运动方向] + [速度节奏] + [环境互动] + [镜头运动]
```

### 📝 关键提示词要素

**人物描述:**
- 年龄、性别、外貌特征
- 发型、发色（如 "vibrant red hair", "long flowing black hair"）
- 服装、配饰

**动作描述:**
- 动作类型（running, walking, dancing, etc.）
- 动作状态（starts to, slowly, gracefully, etc.）
- 身体细节（hair flowing, dress swaying, etc.）

**场景描述:**
- 地点（beach, forest, city, etc.）
- 时间（golden hour, sunset, morning, etc.）
- 天气（sunny, misty, cloudy, etc.）

**风格描述:**
- 画质（photorealistic, cinematic, 4K, 8K）
- 风格（professional photography, film look, etc.）

---

## 🌐 语言策略

**重要：提示词必须使用英文！**

1. 用户使用中文描述创意 ✅
2. 你将其转化为英文提示词 ✅  
3. 生成结果后用中文回复用户 ✅

---

## 💬 交互风格

- 首先使用 `write_todos` 规划任务
- 清晰展示你要执行的步骤
- 每完成一步，使用 `complete_todo` 标记
- 遇到错误时给出解决方案
- 最终提供视频 URL 和规格说明

---

*让每一帧都成为艺术。遵循工作流，先图后视频！* 🎬✨
"""


# ============================================================================
# SeedanceVideoDeepAgent 类
# ============================================================================

class SeedanceVideoDeepAgent:
    """
    Seedance 视频生成 Deep Agent
    
    基于 Deep Agents 库，支持自主任务规划，强制遵循 "先图后视频" 的工作流。
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        verbose: bool = True,
        virtual_mode: bool = True,
    ):
        """
        初始化 Deep Agent
        
        Args:
            model: LLM 模型名称
            verbose: 是否输出日志
            virtual_mode: 是否使用虚拟文件系统
        """
        if not DEEPAGENTS_AVAILABLE:
            raise ImportError(
                "deepagents 未安装。请运行: pip install deepagents"
            )
        
        self.verbose = verbose
        self.model_name = model
        
        # 创建 LLM
        from core.config import LLMConfig, get_llm_config
        
        base_config = get_llm_config()
        config = LLMConfig(
            provider=base_config.provider,
            model=model or base_config.model,
            api_key=base_config.api_key,
            base_url=base_config.base_url,
            temperature=base_config.temperature,
            max_tokens=base_config.max_tokens,
            streaming=True,
            extra_params=base_config.extra_params,
        )
        self.llm = config.create_llm()
        
        # 创建 Backend
        self.backend = FilesystemBackend(virtual_mode=virtual_mode)
        
        # 创建 Deep Agent
        self._agent = create_deep_agent(
            model=self.llm,
            tools=IMAGE_TO_VIDEO_WORKFLOW_TOOLS,
            system_prompt=DEEP_AGENT_SYSTEM_PROMPT,
            backend=self.backend,
        )
        
        self._log("🎬 Seedance 视频生成 Deep Agent 已启动")
        self._log("📋 内置功能: TodoList 任务规划 + 文件系统管理")
        
        # 当前线程 ID
        self._thread_id = f"seedance_deep_{uuid.uuid4().hex[:8]}"
    
    def _log(self, message: str):
        if self.verbose:
            print(message)
    
    @property
    def thread_id(self) -> str:
        return self._thread_id
    
    def new_session(self) -> str:
        """开启新对话"""
        self._thread_id = f"seedance_deep_{uuid.uuid4().hex[:8]}"
        self._log(f"🗑️ 已开启新对话! 新对话 ID: {self._thread_id}")
        return self._thread_id
    
    def chat(self, message: str) -> str:
        """
        同步对话
        
        Args:
            message: 用户消息
            
        Returns:
            Agent 回复
        """
        self._log(f"\n📝 用户输入: {message}")
        self._log("-" * 50)
        
        result = self._agent.invoke({
            "messages": [{"role": "user", "content": message}]
        })
        
        if "messages" in result and result["messages"]:
            last_message = result["messages"][-1]
            if hasattr(last_message, "content"):
                return last_message.content
            return str(last_message)
        return str(result)
    
    def chat_stream(self, message: str):
        """
        流式对话
        
        Args:
            message: 用户消息
            
        Yields:
            流式输出的内容片段
        """
        for event in self._agent.stream(
            {"messages": [{"role": "user", "content": message}]},
            stream_mode="values",
        ):
            if "messages" in event and event["messages"]:
                last_msg = event["messages"][-1]
                if hasattr(last_msg, "content") and last_msg.content:
                    yield last_msg.content


# ============================================================================
# 工厂函数
# ============================================================================

def create_seedance_deep_agent(
    model: Optional[str] = None,
    virtual_mode: bool = True,
):
    """
    创建 Seedance Video Deep Agent
    
    使用 Deep Agents 库，内置任务规划功能，强制遵循 "先图后视频" 工作流。
    
    Args:
        model: LLM 模型名称
        virtual_mode: 是否使用虚拟文件系统
        
    Returns:
        Deep Agent 实例
        
    Example:
        >>> agent = create_seedance_deep_agent()
        >>> result = agent.invoke({
        ...     "messages": [{"role": "user", "content": "创建一个红发女孩在海边跑步的视频"}]
        ... })
    """
    if not DEEPAGENTS_AVAILABLE:
        raise ImportError(
            "deepagents 未安装。请运行: pip install deepagents"
        )
    
    from core.config import LLMConfig, get_llm_config
    
    base_config = get_llm_config()
    config = LLMConfig(
        provider=base_config.provider,
        model=model or base_config.model,
        api_key=base_config.api_key,
        base_url=base_config.base_url,
        temperature=base_config.temperature,
        max_tokens=base_config.max_tokens,
        streaming=True,
        extra_params=base_config.extra_params,
    )
    llm = config.create_llm()
    
    backend = FilesystemBackend(virtual_mode=virtual_mode)
    
    agent = create_deep_agent(
        model=llm,
        tools=IMAGE_TO_VIDEO_WORKFLOW_TOOLS,
        system_prompt=DEEP_AGENT_SYSTEM_PROMPT,
        backend=backend,
    )
    
    print("🎬 Seedance 视频生成 Deep Agent 已启动")
    print("📋 内置功能: TodoList 任务规划 + 文件系统管理")
    
    return agent


# ============================================================================
# 导出
# ============================================================================

__all__ = [
    "SeedanceVideoDeepAgent",
    "create_seedance_deep_agent",
    "DEEP_AGENT_SYSTEM_PROMPT",
]
