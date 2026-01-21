# LangChain Agent 集成与使用指南

> 本文档详细介绍如何在其他软件中使用本项目的 LangChain Agent，包括完整的配置、调用和自定义搭建流程。

---

## 📋 目录

1. [概述与架构](#1-概述与架构)
2. [环境准备](#2-环境准备)
3. [LLM 配置系统](#3-llm-配置系统)
4. [Agent 创建方法](#4-agent-创建方法)
5. [工具定义规范](#5-工具定义规范)
6. [实际调用示例](#6-实际调用示例)
7. [流式输出支持](#7-流式输出支持)
8. [在外部项目中集成](#8-在外部项目中集成)
9. [高级用法](#9-高级用法)
10. [常见问题](#10-常见问题)

---

## 1. 概述与架构

### 1.1 系统架构图

```
┌─────────────────────────────────────────────────────────────────────┐
│                        外部应用 / 其他软件                            │
│  (Python 脚本 / Web 服务 / CLI 工具 / Jupyter Notebook)              │
└───────────────────────────────────┬─────────────────────────────────┘
                                    │ 调用
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         Agent 接口层                                 │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────┐  │
│  │  便捷函数接口    │  │   Agent 类接口   │  │  流式输出接口       │  │
│  │ analyze_novel() │  │ NovelAnalyzer() │  │ analyze_stream()   │  │
│  └─────────────────┘  └─────────────────┘  └─────────────────────┘  │
└───────────────────────────────────┬─────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    │                               │
                    ▼                               ▼
┌───────────────────────────────┐   ┌───────────────────────────────┐
│      create_agent (简单)       │   │   create_deep_agent (复杂)    │
│  - 快速单步任务                │   │  - 多步骤任务规划              │
│  - 轻量级调用                  │   │  - 内置文件系统                │
│  - 适合大多数场景              │   │  - 支持子 Agent                │
└───────────────────────────────┘   └───────────────────────────────┘
                    │                               │
                    └───────────────┬───────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         LLM 配置层                                   │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  LLMConfig - 统一配置管理                                    │   │
│  │  - 支持多模型切换 (GPT / Claude / 豆包)                      │   │
│  │  - 统一 OpenAI 兼容接口                                      │   │
│  │  - 支持环境变量 / JSON 文件 / 数据库配置                      │   │
│  └─────────────────────────────────────────────────────────────┘   │
└───────────────────────────────────┬─────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        Tools 工具层                                  │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────────────┐   │
│  │ @tool 装饰器   │  │  db_tools     │  │   外部 API 工具        │   │
│  │ 自定义工具     │  │  数据库操作    │  │   图像/语音/视频       │   │
│  └───────────────┘  └───────────────┘  └───────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

### 1.2 核心概念

| 概念 | 说明 |
|------|------|
| **Agent** | 能够自主决策、调用工具完成任务的 AI 系统 |
| **Tool** | Agent 可以调用的函数，用 `@tool` 装饰器定义 |
| **LLM** | 大语言模型，Agent 的"大脑"，负责推理和决策 |
| **Prompt** | 系统提示词，定义 Agent 的角色、能力和行为规范 |
| **Chain** | 多个步骤串联的处理流程 |

---

## 2. 环境准备

### 2.1 依赖安装

```bash
# 基础依赖
pip install langchain>=0.3.0
pip install langchain-openai>=0.2.0
pip install langchain-core>=0.3.0
pip install langsmith>=0.1.0

# 可选：Deep Agent 支持（复杂任务）
pip install deepagents>=0.1.0

# 可选：异步支持
pip install aiohttp>=3.9.0

# 环境变量管理
pip install python-dotenv>=1.0.0
```

### 2.2 最小依赖（仅使用 Agent）

```txt
# requirements-agent.txt
langchain>=0.3.0
langchain-openai>=0.2.0
langchain-core>=0.3.0
python-dotenv>=1.0.0
```

### 2.3 环境变量配置

创建 `.env` 文件：

```bash
# API 配置（统一接口）
UNIFIED_API_BASE_URL=https://api.your-provider.com/v1
UNIFIED_API_KEY=sk-your-api-key

# 或者使用环境变量覆盖（需设置 USE_ENV_LLM_CONFIG=true）
USE_ENV_LLM_CONFIG=true
LLM_MODEL=gpt-5-nano
LLM_BASE_URL=https://api.your-provider.com/v1
LLM_API_KEY=sk-your-api-key

# LangSmith 追踪（可选）
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=ls-your-langsmith-key
LANGCHAIN_PROJECT=my-project
```

---

## 3. LLM 配置系统

### 3.1 配置类 `LLMConfig`

```python
from dataclasses import dataclass, field
from typing import Optional, Literal, Any

@dataclass
class LLMConfig:
    """
    LLM 模型配置类
    
    使用统一的 OpenAI 兼容接口，支持多种模型。
    """
    provider: Literal["doubao", "openai", "anthropic", "custom"] = "custom"
    model: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    temperature: float = 0.7
    max_tokens: Optional[int] = 60000
    streaming: bool = False
    extra_params: dict = field(default_factory=dict)
    
    def create_llm(self) -> Any:
        """创建 LLM 实例"""
        from langchain_openai import ChatOpenAI
        
        params = {
            "model": self.model,
            "base_url": self.base_url,
            "api_key": self.api_key,
            "temperature": self.temperature,
            "streaming": self.streaming,
            **self.extra_params,
        }
        if self.max_tokens:
            params["max_tokens"] = self.max_tokens
        
        return ChatOpenAI(**params)
```

### 3.2 全局配置管理

```python
from core.config import (
    # 获取/设置全局配置
    get_llm_config,
    set_llm_config,
    configure_llm,
    create_llm,
    
    # 快速切换模型
    use_model,
    use_model_context,
    get_current_model,
    
    # 预设管理
    MODEL_PRESETS,
    register_model_preset,
    list_model_presets,
)

# ========================================
# 方式1: 使用默认配置
# ========================================
llm = create_llm()

# ========================================
# 方式2: 快速切换模型
# ========================================
use_model("gpt-5-nano")  # 切换到 GPT-5-nano
llm = create_llm()

use_model("claude")      # 切换到 Claude
llm = create_llm()

use_model("doubao")      # 切换到豆包
llm = create_llm()

# ========================================
# 方式3: 临时使用某个模型
# ========================================
with use_model_context("claude-sonnet"):
    llm = create_llm()
    result = llm.invoke("你好")
# 退出后自动恢复原来的模型

# ========================================
# 方式4: 完全自定义配置
# ========================================
from core.config import LLMConfig

config = LLMConfig(
    model="gpt-5-nano",
    base_url="https://api.example.com/v1",
    api_key="sk-xxx",
    temperature=0.5,
    max_tokens=4096,
    streaming=True,
)
llm = config.create_llm()
```

### 3.3 可用模型预设

| 预设名称 | 完整模型名 | 说明 |
|---------|-----------|------|
| `gpt-5-nano` / `nano` | gpt-5-nano | 轻量级，速度快 |
| `gpt-5-mini` / `mini` | gpt-5-mini | 小型模型 |
| `claude` / `claude-sonnet` / `sonnet` | claude-sonnet-4-5-20250929 | Claude Sonnet 4.5 |
| `doubao` / `doubao-seed` | doubao-seed-1-8-251215 | 豆包模型 |

### 3.4 注册自定义模型预设

```python
from core.config import register_model_preset, use_model

# 注册自定义预设
register_model_preset(
    name="my-custom-model",
    model="custom-model-name",
    base_url="https://custom-api.com/v1",
    api_key="sk-custom-key",
)

# 使用自定义预设
use_model("my-custom-model")
```

---

## 4. Agent 创建方法

### 4.1 方法对比

| 特性 | `create_agent` | `create_deep_agent` |
|------|---------------|---------------------|
| **来源** | `langchain.agents` | `deepagents` |
| **复杂度** | 简单 | 中等 |
| **适用场景** | 大多数场景 | 复杂多步骤任务 |
| **任务规划** | ❌ 无内置 | ✅ TodoListMiddleware |
| **文件系统** | ❌ 需自定义 | ✅ FilesystemMiddleware |
| **子 Agent** | ❌ 需自定义 | ✅ SubAgentMiddleware |
| **持久记忆** | ✅ 通过 checkpointer | ✅ 内置 |

### 4.2 create_agent（推荐，适合大多数场景）

```python
from langchain.agents import create_agent
from langchain_core.tools import tool
from core.config import create_llm

# 定义工具
@tool
def get_weather(city: str) -> str:
    """获取指定城市的天气信息
    
    Args:
        city: 城市名称
        
    Returns:
        天气信息
    """
    # 模拟天气 API
    return f"{city}今天天气晴朗，温度 25°C"

@tool
def calculate(expression: str) -> str:
    """计算数学表达式
    
    Args:
        expression: 数学表达式，如 "2 + 3 * 4"
        
    Returns:
        计算结果
    """
    try:
        result = eval(expression)
        return f"计算结果: {expression} = {result}"
    except Exception as e:
        return f"计算错误: {str(e)}"

# 创建 Agent
llm = create_llm()

agent = create_agent(
    model=llm,
    tools=[get_weather, calculate],
    system_prompt="""你是一个智能助手，可以：
1. 查询天气信息
2. 进行数学计算

请根据用户的问题选择合适的工具来回答。""",
)

# 调用 Agent
result = agent.invoke({
    "messages": [{"role": "user", "content": "北京天气怎么样？"}]
})

# 获取回复
if "messages" in result:
    last_message = result["messages"][-1]
    print(last_message.content)
```

### 4.3 create_deep_agent（适合复杂任务）

```python
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from langchain_core.tools import tool
from core.config import create_llm

# 定义工具
@tool
def search_knowledge(query: str) -> str:
    """搜索知识库"""
    return f"找到关于 '{query}' 的相关信息..."

@tool
def save_note(title: str, content: str) -> str:
    """保存笔记"""
    return f"✅ 笔记已保存: {title}"

# 创建 Deep Agent
llm = create_llm()

# 使用虚拟文件系统后端（不持久化到磁盘）
backend = FilesystemBackend(virtual_mode=True)

# 或者使用真实文件系统
# backend = FilesystemBackend(root_dir="./workspace")

agent = create_deep_agent(
    model=llm,
    tools=[search_knowledge, save_note],
    system_prompt="""你是一个研究助手。你可以：
1. 搜索知识库获取信息
2. 保存和管理笔记

对于复杂任务，请先制定计划，然后逐步执行。""",
    backend=backend,
)

# 调用 Agent
result = agent.invoke({
    "messages": [{"role": "user", "content": "帮我研究一下 LangChain 是什么，并做笔记"}]
})
```

### 4.4 完整的 Agent 类封装

```python
"""
完整的 Agent 类封装示例
"""
from typing import Any, Callable, Dict, List, Optional
from langsmith import traceable

from core.config import LLMConfig, get_llm_config


class MyCustomAgent:
    """
    自定义 Agent 类
    
    使用示例:
        agent = MyCustomAgent(model="gpt-5-nano")
        result = agent.run("你的任务描述")
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
        streaming: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
    ):
        """
        初始化 Agent
        
        Args:
            model: 模型名称（可选）
            llm_config: LLM 配置（可选）
            verbose: 是否输出详细日志
            streaming: 是否启用流式输出
            on_token: 流式输出时的 token 回调函数
        """
        self.verbose = verbose
        self.streaming = streaming
        self.on_token = on_token
        
        # 配置 LLM
        if llm_config:
            if model:
                llm_config.model = model
            if streaming:
                llm_config.streaming = True
            self._llm_config = llm_config
        elif model:
            config = get_llm_config()
            config.model = model
            if streaming:
                config.streaming = True
            self._llm_config = config
        else:
            self._llm_config = get_llm_config()
        
        # 创建 LLM
        self.llm = self._llm_config.create_llm()
        
        # 延迟初始化 Agent
        self._agent = None
        
        if verbose:
            print(f"✅ Agent 初始化完成 (模型: {self._llm_config.model})")
    
    def _create_agent(self):
        """创建 Agent（延迟初始化）"""
        if self._agent is not None:
            return
        
        from langchain.agents import create_agent
        from .tools import AGENT_TOOLS  # 导入工具列表
        from .prompts import SYSTEM_PROMPT  # 导入系统提示词
        
        self._agent = create_agent(
            model=self.llm,
            tools=AGENT_TOOLS,
            system_prompt=SYSTEM_PROMPT,
        )
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
    
    @traceable(name="MyCustomAgent.run", run_type="chain")
    def run(self, query: str) -> Dict[str, Any]:
        """
        执行 Agent
        
        Args:
            query: 用户查询
            
        Returns:
            Agent 响应结果
        """
        self._create_agent()
        
        self._log(f"\n🚀 执行任务: {query[:50]}...")
        
        try:
            if self.streaming:
                return self._run_streaming(query)
            else:
                return self._run_sync(query)
        except Exception as e:
            self._log(f"❌ 执行失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _run_sync(self, query: str) -> Dict[str, Any]:
        """同步执行"""
        result = self._agent.invoke({
            "messages": [{"role": "user", "content": query}]
        })
        
        # 提取最后一条消息
        if "messages" in result:
            last_message = result["messages"][-1]
            content = last_message.content if hasattr(last_message, "content") else str(last_message)
            return {"success": True, "response": content}
        
        return {"success": True, "response": str(result)}
    
    def _run_streaming(self, query: str) -> Dict[str, Any]:
        """流式执行"""
        response_text = ""
        
        for message_chunk, metadata in self._agent.stream(
            {"messages": [{"role": "user", "content": query}]},
            stream_mode="messages",
        ):
            if hasattr(message_chunk, "content") and message_chunk.content:
                response_text += message_chunk.content
                if self.on_token:
                    self.on_token(message_chunk.content)
        
        return {"success": True, "response": response_text}
    
    def run_stream(self, query: str):
        """
        流式执行（生成器模式）
        
        Yields:
            Dict 包含 token 或最终结果
        """
        self._create_agent()
        
        for message_chunk, metadata in self._agent.stream(
            {"messages": [{"role": "user", "content": query}]},
            stream_mode="messages",
        ):
            if hasattr(message_chunk, "content") and message_chunk.content:
                yield {"type": "token", "content": message_chunk.content}
        
        yield {"type": "complete"}
```

---

## 5. 工具定义规范

### 5.1 基本工具定义

```python
from langchain_core.tools import tool
from typing import Optional, List
import json

@tool
def my_tool(
    required_param: str,
    optional_param: Optional[int] = 10,
    list_param: Optional[List[str]] = None,
) -> str:
    """
    工具描述（会被 AI Agent 读取，用于决策是否调用）
    
    Args:
        required_param: 必填参数说明
        optional_param: 可选参数说明（默认10）
        list_param: 列表参数说明
        
    Returns:
        操作结果描述
    """
    try:
        # 执行操作
        result = do_something(required_param, optional_param, list_param or [])
        return f"✅ 操作成功: {result}"
    except Exception as e:
        return f"❌ 操作失败: {str(e)}"
```

### 5.2 返回值格式

#### JSON 格式（便于程序解析）

```python
@tool
def create_entity(name: str, entity_type: str) -> str:
    """创建实体"""
    try:
        entity_id = do_create(name, entity_type)
        return json.dumps({
            "success": True,
            "message": "创建成功",
            "data": {"id": entity_id, "name": name}
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)
```

#### Markdown 格式（便于 AI 阅读）

```python
@tool
def get_entity_info(entity_id: str) -> str:
    """获取实体信息"""
    entity = fetch_entity(entity_id)
    
    output = f"📋 实体信息: {entity.name}\n"
    output += f"  - 类型: {entity.type}\n"
    output += f"  - 描述: {entity.description}\n"
    output += f"  - 创建时间: {entity.created_at}\n"
    return output
```

### 5.3 工具命名规范

| 操作类型 | 前缀 | 示例 |
|---------|------|------|
| 创建 | `create_` | `create_character` |
| 查询单个 | `get_` | `get_character` |
| 查询列表 | `list_` | `list_characters` |
| 更新 | `update_` | `update_character` |
| 删除 | `delete_` | `delete_character` |
| 搜索 | `search_` | `search_characters` |
| 分析 | `analyze_` | `analyze_content` |
| 提取 | `extract_` | `extract_entities` |
| 验证 | `validate_` | `validate_input` |
| 保存 | `save_` | `save_to_database` |
| 加载 | `load_` | `load_from_file` |

### 5.4 工具集合导出

```python
# tools.py

# ... 工具定义 ...

# 导出工具列表
AGENT_TOOLS = [
    create_entity,
    get_entity,
    update_entity,
    delete_entity,
    list_entities,
    analyze_content,
]

# 按功能分组（可选）
CRUD_TOOLS = [create_entity, get_entity, update_entity, delete_entity]
QUERY_TOOLS = [list_entities, search_entities]
ANALYSIS_TOOLS = [analyze_content, extract_entities]
```

---

## 6. 实际调用示例

### 6.1 使用已有的 NovelAnalyzerOrchestrator

```python
from agents.novel_analyzer import (
    NovelAnalyzerOrchestrator,
    analyze_novel,
    analyze_novel_stream,
)

# ========================================
# 方式1: 使用便捷函数
# ========================================
result = analyze_novel(
    project_id="your-project-uuid",
    model="claude-sonnet",
    verbose=True,
    save_to_db=True,
)

print(result["success"])           # True/False
print(result["summary"])           # 项目概要
print(result["entities"])          # 角色和道具
print(result["scene_shots"])       # 场景分镜
print(result["formatted_output"])  # 格式化报告

# ========================================
# 方式2: 使用 Agent 类
# ========================================
orchestrator = NovelAnalyzerOrchestrator(
    model="gpt-5-nano",
    verbose=True,
    streaming=False,
    save_to_db=True,
)

result = orchestrator.run(project_id="your-project-uuid")

# ========================================
# 方式3: 流式输出
# ========================================
for event in analyze_novel_stream("your-project-uuid"):
    if event["type"] == "progress":
        print(f"进度: {event['data']['progress']}%")
    elif event["type"] == "phase_complete":
        print(f"阶段完成: {event['data']['phase']}")
    elif event["type"] == "complete":
        print("分析完成!")
        result = event["data"]
```

### 6.2 使用 EntityExtractorAgent

```python
from agents.entity_extractor_agent import (
    EntityExtractorAgent,
    extract_entities,
    stream_extract_entities,
)

# ========================================
# 方式1: 便捷函数
# ========================================
result = extract_entities(
    content="小说文本内容...",
    project_id="your-project-uuid",
    model="claude-sonnet",
    mode="simple",  # 或 "deep"
    verbose=True,
    auto_save=True,
)

print(f"提取到 {result['characters_count']} 个角色")
print(f"提取到 {result['items_count']} 个道具")

# ========================================
# 方式2: Agent 类
# ========================================
agent = EntityExtractorAgent(
    project_id="your-project-uuid",
    model="gpt-5-nano",
    mode="deep",
    verbose=True,
    auto_save=True,
)

# 设置项目上下文
agent.set_project("your-project-uuid")

# 从内容提取
result = agent.extract_from_content("小说文本内容...")

# 或从文件提取
result = agent.extract_from_file("./novel.txt")

# 获取结果
characters = agent.get_characters()
items = agent.get_items()
relationships = agent.get_relationships()

# ========================================
# 方式3: 流式提取
# ========================================
def on_token(token):
    print(token, end="", flush=True)

for chunk in stream_extract_entities(
    content="小说文本内容...",
    project_id="your-project-uuid",
    on_token=on_token,
):
    if chunk["mode"] == "complete":
        result = chunk["result"]
        print(f"\n提取完成: {result['characters_count']} 个角色")
```

### 6.3 使用 ProjectSummaryAgent

```python
from agents.project_summary_agent import ProjectSummaryAgent

agent = ProjectSummaryAgent(
    verbose=True,
    streaming=False,
)

result = agent.run(
    project_id="your-project-uuid",
    save_to_db=True,
)

print(f"项目名称: {result['project']['name']}")
print(f"类型: {result['meta']['genre']}")
print(f"基调: {result['meta']['tone']}")
```

---

## 7. 流式输出支持

### 7.1 Agent 流式输出

```python
from agents.novel_analyzer import NovelAnalyzerOrchestrator

# 定义回调函数
def on_token(token: str):
    """处理每个生成的 token"""
    print(token, end="", flush=True)

def on_progress(phase: str, message: str, progress: int):
    """处理进度更新"""
    print(f"\n[{phase}] {progress}% - {message}")

def on_phase_start(phase: str, message: str):
    """阶段开始"""
    print(f"\n🚀 开始: {phase} - {message}")

def on_phase_complete(phase: str, result: dict):
    """阶段完成"""
    print(f"\n✅ 完成: {phase}")

# 创建带回调的 Agent
orchestrator = NovelAnalyzerOrchestrator(
    streaming=True,
    on_token=on_token,
    on_progress=on_progress,
    on_phase_start=on_phase_start,
    on_phase_complete=on_phase_complete,
)

result = orchestrator.run(project_id="xxx")
```

### 7.2 生成器模式流式输出

```python
from agents.novel_analyzer import analyze_novel_stream

# 使用生成器获取流式事件
for event in analyze_novel_stream("your-project-uuid"):
    event_type = event["type"]
    data = event["data"]
    
    if event_type == "phase_start":
        print(f"\n🚀 {data['phase']}: {data['message']}")
        
    elif event_type == "progress":
        print(f"   进度: {data['progress']}%")
        
    elif event_type == "token":
        print(data["token"], end="", flush=True)
        
    elif event_type == "screenplay_token":
        # 剧本生成的 token
        print(data["token"], end="", flush=True)
        
    elif event_type == "phase_complete":
        print(f"\n✅ {data['phase']} 完成")
        
    elif event_type == "log":
        print(f"   LOG: {data['message']}")
        
    elif event_type == "error":
        print(f"\n❌ 错误: {data['error']}")
        
    elif event_type == "complete":
        print("\n\n🎉 分析完成!")
        final_result = data
```

### 7.3 异步流式输出

```python
import asyncio
from agents.novel_analyzer import NovelAnalyzerOrchestrator

async def main():
    orchestrator = NovelAnalyzerOrchestrator(streaming=True)
    
    async for event in orchestrator.run_stream_async("your-project-uuid"):
        if event["type"] == "token":
            print(event["data"]["token"], end="", flush=True)
        elif event["type"] == "complete":
            return event["data"]

result = asyncio.run(main())
```

---

## 8. 在外部项目中集成

### 8.1 最小化集成（仅 Agent）

```python
"""
最小化集成示例
不依赖项目数据库，仅使用 Agent 核心功能
"""
import sys
sys.path.insert(0, "/path/to/novel_split")  # 添加项目路径

from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

# 1. 创建 LLM
llm = ChatOpenAI(
    model="gpt-5-nano",
    base_url="https://api.your-provider.com/v1",
    api_key="sk-your-key",
    temperature=0.7,
)

# 2. 定义工具
@tool
def my_tool(param: str) -> str:
    """工具描述"""
    return f"处理结果: {param}"

# 3. 创建 Agent
agent = create_agent(
    model=llm,
    tools=[my_tool],
    system_prompt="你是一个助手。",
)

# 4. 调用 Agent
result = agent.invoke({
    "messages": [{"role": "user", "content": "你的任务"}]
})
```

### 8.2 使用项目配置系统

```python
"""
使用项目的配置系统
"""
import sys
sys.path.insert(0, "/path/to/novel_split")

from core.config import (
    create_llm,
    use_model,
    LLMConfig,
)

# 方式1: 使用全局配置
use_model("claude-sonnet")
llm = create_llm()

# 方式2: 自定义配置
config = LLMConfig(
    model="gpt-5-nano",
    base_url="https://your-api.com/v1",
    api_key="sk-xxx",
)
llm = config.create_llm()
```

### 8.3 作为 Python 包导入

```python
"""
将 agents 作为包导入
"""
# 方式1: 直接导入
from agents.novel_analyzer import analyze_novel
from agents.entity_extractor_agent import extract_entities

# 方式2: 导入特定 Agent 类
from agents.novel_analyzer import NovelAnalyzerOrchestrator
from agents.entity_extractor_agent import EntityExtractorAgent
from agents.project_summary_agent import ProjectSummaryAgent

# 方式3: 导入工具
from agents.novel_analyzer.tools import AGENT_TOOLS
```

### 8.4 REST API 集成

```python
"""
通过 REST API 调用（如果后端服务运行中）
"""
import requests

# 分析小说
response = requests.post(
    "http://localhost:8000/api/projects/{project_id}/analyze",
    json={
        "model": "claude-sonnet",
        "save_to_db": True,
    }
)
result = response.json()

# 流式分析（SSE）
import sseclient

response = requests.get(
    f"http://localhost:8000/api/projects/{project_id}/analyze/stream",
    stream=True,
)
client = sseclient.SSEClient(response)
for event in client.events():
    print(event.data)
```

### 8.5 独立部署示例

```python
"""
独立部署 Agent 服务示例
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
import sys

sys.path.insert(0, "/path/to/novel_split")

from agents.entity_extractor_agent import EntityExtractorAgent, extract_entities
from core.config import use_model

app = FastAPI(title="Entity Extractor API")

class ExtractionRequest(BaseModel):
    content: str
    model: Optional[str] = "gpt-5-nano"
    style_prompt: Optional[str] = None

class ExtractionResponse(BaseModel):
    success: bool
    characters_count: int
    items_count: int
    characters: list
    items: list
    error: Optional[str] = None

@app.post("/extract", response_model=ExtractionResponse)
async def extract(request: ExtractionRequest):
    """提取实体 API"""
    try:
        if request.model:
            use_model(request.model)
        
        result = extract_entities(
            content=request.content,
            style_prompt=request.style_prompt,
            verbose=False,
            auto_save=False,
        )
        
        return ExtractionResponse(
            success=result.get("success", False),
            characters_count=result.get("characters_count", 0),
            items_count=result.get("items_count", 0),
            characters=[c.to_dict() if hasattr(c, "to_dict") else c 
                       for c in result.get("characters", [])],
            items=[i.to_dict() if hasattr(i, "to_dict") else i 
                  for i in result.get("items", [])],
            error=result.get("error"),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 运行: uvicorn main:app --host 0.0.0.0 --port 8080
```

---

## 9. 高级用法

### 9.1 多 Agent 编排

```python
"""
多 Agent 编排示例
"""
from typing import Any, Callable, Dict, Optional
from langsmith import traceable

from core.config import LLMConfig, get_llm_config


class OrchestratorAgent:
    """
    编排 Agent - 协调多个子 Agent 完成复杂任务
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        on_progress: Optional[Callable[[str, str, int], None]] = None,
    ):
        self.on_progress = on_progress
        
        # LLM 配置
        self.llm_config = get_llm_config()
        if model:
            self.llm_config.model = model
        
        # 子 Agents（延迟初始化）
        self._sub_agent1 = None
        self._sub_agent2 = None
    
    @property
    def sub_agent1(self):
        """延迟初始化子 Agent 1"""
        if self._sub_agent1 is None:
            from .sub_agent1 import SubAgent1
            self._sub_agent1 = SubAgent1(llm_config=self.llm_config)
        return self._sub_agent1
    
    @property
    def sub_agent2(self):
        """延迟初始化子 Agent 2"""
        if self._sub_agent2 is None:
            from .sub_agent2 import SubAgent2
            self._sub_agent2 = SubAgent2(llm_config=self.llm_config)
        return self._sub_agent2
    
    def _emit_progress(self, phase: str, message: str, progress: int):
        """发送进度事件"""
        if self.on_progress:
            self.on_progress(phase, message, progress)
    
    @traceable(name="OrchestratorAgent.run")
    def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行编排流程"""
        results = {}
        
        # Phase 1: 子任务1
        self._emit_progress("phase1", "执行子任务1...", 0)
        result1 = self.sub_agent1.run(input_data)
        results["phase1"] = result1
        self._emit_progress("phase1", "子任务1完成", 50)
        
        # Phase 2: 子任务2（依赖 phase1 结果）
        self._emit_progress("phase2", "执行子任务2...", 50)
        result2 = self.sub_agent2.run({**input_data, **result1})
        results["phase2"] = result2
        self._emit_progress("phase2", "子任务2完成", 100)
        
        return {
            "success": True,
            "results": results,
        }
```

### 9.2 检查点与恢复

```python
"""
带检查点的 Agent，支持中断恢复
"""
from langgraph.checkpoint.sqlite import SqliteSaver

# 创建检查点保存器
checkpointer = SqliteSaver.from_conn_string("./checkpoints.db")

# 创建带检查点的 Agent
from langchain.agents import create_agent

agent = create_agent(
    model=llm,
    tools=tools,
    system_prompt=system_prompt,
    checkpointer=checkpointer,  # 启用检查点
)

# 运行时指定 thread_id
config = {"configurable": {"thread_id": "user-123"}}

result = agent.invoke(
    {"messages": [{"role": "user", "content": "开始任务"}]},
    config=config,
)

# 后续可以恢复会话
result = agent.invoke(
    {"messages": [{"role": "user", "content": "继续之前的任务"}]},
    config=config,  # 使用相同的 thread_id
)
```

### 9.3 自定义 Middleware

```python
"""
自定义 Middleware 示例
"""
from langchain_core.runnables import RunnableConfig

class LoggingMiddleware:
    """日志记录中间件"""
    
    def __init__(self, logger=None):
        self.logger = logger or print
    
    def __call__(self, func):
        def wrapper(state, config: RunnableConfig):
            # 前处理
            self.logger(f"🔵 开始执行: {func.__name__}")
            
            # 执行原函数
            result = func(state, config)
            
            # 后处理
            self.logger(f"🟢 执行完成: {func.__name__}")
            
            return result
        return wrapper

class RateLimitMiddleware:
    """速率限制中间件"""
    
    def __init__(self, max_calls_per_minute: int = 60):
        self.max_calls = max_calls_per_minute
        self.calls = []
    
    def __call__(self, func):
        import time
        
        def wrapper(*args, **kwargs):
            now = time.time()
            # 清理过期记录
            self.calls = [t for t in self.calls if now - t < 60]
            
            if len(self.calls) >= self.max_calls:
                wait_time = 60 - (now - self.calls[0])
                time.sleep(wait_time)
            
            self.calls.append(now)
            return func(*args, **kwargs)
        
        return wrapper
```

### 9.4 LangSmith 追踪

```python
"""
使用 LangSmith 进行追踪和监控
"""
import os
from langsmith import traceable

# 设置环境变量
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_API_KEY"] = "ls-your-key"
os.environ["LANGCHAIN_PROJECT"] = "my-project"

class MyAgent:
    
    @traceable(name="MyAgent.run", run_type="chain")
    def run(self, query: str) -> str:
        """带追踪的运行方法"""
        # 所有 LLM 调用都会被自动追踪
        result = self.agent.invoke({"messages": [("user", query)]})
        return result
    
    @traceable(name="MyAgent.analyze", run_type="tool")
    def analyze(self, data: dict) -> dict:
        """带追踪的分析方法"""
        # ...
        pass
```

---

## 10. 常见问题

### 10.1 导入错误

**问题**: `ModuleNotFoundError: No module named 'agents'`

**解决**:
```python
import sys
sys.path.insert(0, "/path/to/novel_split")
```

或设置 `PYTHONPATH`:
```bash
export PYTHONPATH=/path/to/novel_split:$PYTHONPATH
```

### 10.2 API Key 配置

**问题**: `AuthenticationError: Invalid API key`

**解决**:
```python
# 方式1: 环境变量
import os
os.environ["UNIFIED_API_KEY"] = "sk-your-key"

# 方式2: 直接配置
from core.config import LLMConfig
config = LLMConfig(api_key="sk-your-key")
```

### 10.3 模型不可用

**问题**: `Model 'xxx' not found`

**解决**:
```python
from core.config import list_model_presets, AVAILABLE_MODELS

# 查看可用预设
print(list_model_presets())

# 查看可用模型
print(AVAILABLE_MODELS)
```

### 10.4 流式输出不工作

**问题**: 流式输出没有效果

**解决**:
```python
# 确保启用 streaming
config = LLMConfig(streaming=True)
llm = config.create_llm()

# 或在 Agent 初始化时
agent = MyAgent(streaming=True)
```

### 10.5 工具调用失败

**问题**: Agent 不调用工具或调用错误

**解决**:
1. 检查工具的文档字符串是否清晰
2. 确保参数类型注解正确
3. 检查系统提示词是否包含工具说明

```python
@tool
def my_tool(param: str) -> str:
    """
    清晰的工具描述，说明什么时候应该调用这个工具。
    
    Args:
        param: 参数的详细说明
        
    Returns:
        返回值的说明
    """
    # ...
```

### 10.6 内存问题

**问题**: 处理大文件时内存溢出

**解决**:
```python
# 分块处理
def process_large_content(content: str, chunk_size: int = 10000):
    chunks = [content[i:i+chunk_size] for i in range(0, len(content), chunk_size)]
    results = []
    for chunk in chunks:
        result = agent.run(chunk)
        results.append(result)
    return merge_results(results)
```

---

## 附录

### A. 项目 Agent 列表

| Agent | 位置 | 功能 |
|-------|------|------|
| `NovelAnalyzerOrchestrator` | `agents/novel_analyzer/` | 小说综合分析 |
| `EntityExtractorAgent` | `agents/entity_extractor_agent/` | 实体提取 |
| `ProjectSummaryAgent` | `agents/project_summary_agent/` | 项目概要分析 |
| `SceneExtractorAgent` | `agents/scene_extractor_agent/` | 场景提取 |
| `ShotExtractorAgent` | `agents/shot_extractor_agent/` | 分镜头提取 |
| `StylePromptAgent` | `agents/style_prompt_agent/` | 风格分析 |
| `ScreenplayAgent` | `agents/screenplay_agent/` | 剧本改编 |
| `TTSAgent` | `agents/tts_agent/` | 语音合成 |

### B. 相关文档

- [Agent 开发规范](./agent_development_guide.md)
- [数据库工具设计](./database_tools_design.md)
- [API 开发规则](./api_development_rules.md)
- [启动指南](./启动指南.md)

### C. 版本历史

| 版本 | 日期 | 说明 |
|------|------|------|
| 1.0 | 2026-01-21 | 初始版本 |

---

> 📝 **注意**: 本文档基于 LangChain 0.3+ 和项目当前架构编写。如果 LangChain 版本更新，部分 API 可能会有变化。
