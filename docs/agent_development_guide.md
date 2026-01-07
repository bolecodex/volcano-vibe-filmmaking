# Agent 开发规范

## 📋 概述

本文档规定了 **LangChain Agent** 的开发规范，适用于 `agents/` 目录下的所有 Agent 模块。

---

## 🏗️ 架构原则

```
┌─────────────────────────────────────────────────────────────────┐
│                     用户输入 (CLI/API/UI)                        │
└───────────────────────────────────┬─────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Agent 模块 (agents/xxx_agent/)                 │
│  - agent.py: 主 Agent 类                                        │
│  - tools.py: 工具函数定义                                         │
│  - prompts.py: 提示词模板                                         │
│  - models.py: 数据模型                                           │
└───────────────────────────────────┬─────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    │                               │
                    ▼                               ▼
┌───────────────────────────────┐   ┌───────────────────────────────┐
│       LLM (create_llm)        │   │    db_tools / 外部服务         │
│   统一通过 llm_config 管理     │   │   数据库操作 / API 调用        │
└───────────────────────────────┘   └───────────────────────────────┘
```

---

## 📁 目录结构规范

### 标准 Agent 模块结构

```
agents/
├── llm_config.py          # LLM 配置（从 core.config 导入）
├── my_agent/              # Agent 模块目录
│   ├── __init__.py        # 模块导出
│   ├── __main__.py        # CLI 入口（可选）
│   ├── agent.py           # 主 Agent 类
│   ├── tools.py           # 工具函数
│   ├── prompts.py         # 提示词模板
│   ├── models.py          # Pydantic 数据模型（可选）
│   └── checkpoint.py      # 检查点管理（可选）
└── demo_agents.py         # 演示文件
```

### 文件职责说明

| 文件 | 职责 | 必需 |
|------|------|------|
| `__init__.py` | 模块导出，定义 `__all__` | ✅ |
| `agent.py` | Agent 主类，包含核心逻辑 | ✅ |
| `tools.py` | 使用 `@tool` 装饰器定义工具 | ✅ |
| `prompts.py` | System Prompt 和模板 | ✅ |
| `models.py` | Pydantic 数据模型 | 可选 |
| `__main__.py` | CLI 入口，支持 `python -m agents.xxx` | 可选 |

---

## 🛠️ 工具定义规范

### 基本工具定义

```python
# tools.py
from langchain_core.tools import tool
from typing import Optional

@tool
def my_tool(
    required_param: str,
    optional_param: Optional[int] = 10
) -> str:
    """
    工具描述（会被 AI Agent 读取）
    
    Args:
        required_param: 必填参数说明
        optional_param: 可选参数说明（默认10）
        
    Returns:
        操作结果描述
    """
    try:
        # 执行操作
        result = do_something(required_param, optional_param)
        return f"✅ 操作成功: {result}"
    except Exception as e:
        return f"❌ 操作失败: {str(e)}"
```

### 返回值格式

**推荐两种格式：**

#### 1. JSON 格式（便于程序解析）

```python
import json

@tool
def create_entity(name: str, type: str) -> str:
    """创建实体"""
    try:
        entity_id = do_create(name, type)
        return json.dumps({
            "success": True,
            "message": f"创建成功",
            "data": {"id": entity_id, "name": name}
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)
```

#### 2. Markdown 格式（便于 AI 阅读）

```python
@tool  
def get_entity_info(entity_id: str) -> str:
    """获取实体信息"""
    entity = fetch_entity(entity_id)
    
    output = f"📋 实体信息: {entity.name}\n"
    output += f"  - 类型: {entity.type}\n"
    output += f"  - 描述: {entity.description}\n"
    return output
```

### 工具命名规范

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

### 工具导出列表

```python
# tools.py 末尾
AGENT_TOOLS = [
    create_entity,
    get_entity,
    update_entity,
    delete_entity,
    list_entities,
    analyze_content,
]
```

---

## 🤖 Agent 创建规范

### 方法1: create_agent（推荐，适合大多数场景）

```python
# agent.py
from langchain.agents import create_agent
from langchain_core.tools import tool

from agents.llm_config import create_llm, get_llm_config
from .tools import AGENT_TOOLS
from .prompts import SYSTEM_PROMPT


class MyAgent:
    """
    Agent 类文档字符串
    
    功能描述:
    - 功能1
    - 功能2
    
    使用示例:
        agent = MyAgent()
        result = agent.run("用户输入")
    """
    
    def __init__(
        self,
        model: str = None,
        verbose: bool = True,
        streaming: bool = False,
    ):
        """
        初始化 Agent
        
        Args:
            model: 模型名称（可选，默认使用全局配置）
            verbose: 是否输出详细日志
            streaming: 是否启用流式输出
        """
        self.verbose = verbose
        self.streaming = streaming
        
        # 获取 LLM 配置
        config = get_llm_config()
        if model:
            config.model = model
        config.streaming = streaming
        
        # 创建 LLM
        self.llm = config.create_llm()
        
        # 创建 Agent
        self.agent = create_agent(
            model=self.llm,
            tools=AGENT_TOOLS,
            system_prompt=SYSTEM_PROMPT,
        )
        
        if verbose:
            print(f"✅ Agent 初始化完成 (模型: {config.get_model_name()})")
    
    def run(self, query: str) -> str:
        """
        执行 Agent
        
        Args:
            query: 用户查询
            
        Returns:
            Agent 响应
        """
        result = self.agent.invoke({
            "messages": [{"role": "user", "content": query}]
        })
        
        # 提取最后一条消息
        if "messages" in result:
            last_message = result["messages"][-1]
            return last_message.content if hasattr(last_message, "content") else str(last_message)
        return str(result)
```

### 方法2: create_deep_agent（适合复杂任务）

```python
# agent.py
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

from agents.llm_config import create_llm
from .tools import AGENT_TOOLS
from .prompts import SYSTEM_PROMPT


class ComplexAgent:
    """
    复杂任务 Agent
    
    特点:
    - 内置任务规划 (TodoList)
    - 内置文件系统管理
    - 支持子 Agent 生成
    """
    
    def __init__(
        self,
        workspace: str = "./workspace",
        virtual_mode: bool = True,
    ):
        self.llm = create_llm()
        
        # 配置后端
        if virtual_mode:
            backend = FilesystemBackend(virtual_mode=True)
        else:
            backend = FilesystemBackend(root_dir=workspace)
        
        # 创建 Deep Agent
        self.agent = create_deep_agent(
            model=self.llm,
            tools=AGENT_TOOLS,
            system_prompt=SYSTEM_PROMPT,
            backend=backend,
        )
    
    def run(self, task: str) -> str:
        """执行复杂任务"""
        result = self.agent.invoke({
            "messages": [{"role": "user", "content": task}]
        })
        
        if "messages" in result:
            last_message = result["messages"][-1]
            return last_message.content if hasattr(last_message, "content") else str(last_message)
        return str(result)
```

### 方法3: 自定义 Orchestrator（适合多 Agent 协作）

```python
# agent.py
from typing import Any, Callable, Dict, Optional
from langsmith import traceable

from core.config import LLMConfig, get_llm_config


class OrchestratorAgent:
    """
    编排 Agent - 协调多个子 Agent 完成复杂任务
    
    工作流程:
    1. Phase 1: SubAgent1 - 任务描述
    2. Phase 2: SubAgent2 - 任务描述
    3. Phase 3: 聚合结果
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
        streaming: bool = False,
        # 回调函数
        on_progress: Optional[Callable[[str, str, int], None]] = None,
        on_phase_start: Optional[Callable[[str, str], None]] = None,
        on_phase_complete: Optional[Callable[[str, Dict[str, Any]], None]] = None,
    ):
        """
        初始化编排器
        
        Args:
            model: 模型名称
            llm_config: LLM 配置
            verbose: 详细日志
            streaming: 流式输出
            on_progress: 进度回调 (phase, message, progress_percent)
            on_phase_start: 阶段开始回调 (phase, description)
            on_phase_complete: 阶段完成回调 (phase, result)
        """
        self.verbose = verbose
        self.streaming = streaming
        
        # 回调函数
        self.on_progress = on_progress
        self.on_phase_start = on_phase_start
        self.on_phase_complete = on_phase_complete
        
        # LLM 配置
        if llm_config:
            self.llm_config = llm_config
        else:
            self.llm_config = get_llm_config()
            if model:
                self.llm_config.model = model
        
        # 初始化子 Agent
        self._init_sub_agents()
    
    def _init_sub_agents(self):
        """初始化子 Agent"""
        # 延迟导入，避免循环依赖
        from .sub_agent1 import SubAgent1
        from .sub_agent2 import SubAgent2
        
        self.sub_agent1 = SubAgent1(llm_config=self.llm_config)
        self.sub_agent2 = SubAgent2(llm_config=self.llm_config)
    
    def _emit_progress(self, phase: str, message: str, progress: int):
        """发送进度事件"""
        if self.on_progress:
            self.on_progress(phase, message, progress)
        if self.verbose:
            print(f"[{phase}] {progress}% - {message}")
    
    @traceable(name="orchestrator.run")
    def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行编排流程
        
        Args:
            input_data: 输入数据
            
        Returns:
            聚合后的结果
        """
        results = {}
        
        # Phase 1
        self._emit_progress("phase1", "开始处理...", 0)
        if self.on_phase_start:
            self.on_phase_start("phase1", "执行子任务1")
        
        result1 = self.sub_agent1.run(input_data)
        results["phase1"] = result1
        
        if self.on_phase_complete:
            self.on_phase_complete("phase1", result1)
        self._emit_progress("phase1", "完成", 50)
        
        # Phase 2
        self._emit_progress("phase2", "开始处理...", 50)
        result2 = self.sub_agent2.run({**input_data, **result1})
        results["phase2"] = result2
        self._emit_progress("phase2", "完成", 100)
        
        return self._aggregate_results(results)
    
    def _aggregate_results(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """聚合所有阶段的结果"""
        return {
            "success": True,
            "phases": results,
        }
```

---

## 📝 Prompt 编写规范

### 基本结构

```python
# prompts.py

SYSTEM_PROMPT = """你是一个专业的 {角色描述}。

## 你的能力
1. 能力描述1
2. 能力描述2
3. 能力描述3

## 可用工具
{tools}

## 工作流程
1. 步骤1
2. 步骤2
3. 步骤3

## 输出要求
- 要求1
- 要求2

## 注意事项
- 注意1
- 注意2
"""

# 任务模板
TASK_TEMPLATE = """
## 任务
{task}

## 输入数据
{input_data}

## 要求
请根据上述输入完成任务，输出格式要求：
{output_format}
"""
```

### Prompt 最佳实践

1. **明确角色定位**：在开头明确 Agent 的角色和职责
2. **列出可用工具**：让 Agent 知道可以使用哪些工具
3. **定义工作流程**：明确步骤和顺序
4. **规定输出格式**：使用 JSON Schema 或示例
5. **添加约束条件**：防止产生无效输出

---

## ⚙️ LLM 配置规范

### 获取配置

```python
from agents.llm_config import (
    get_llm_config,      # 获取全局配置
    create_llm,          # 创建 LLM 实例
    use_model,           # 切换模型
    use_model_context,   # 临时切换模型
)

# 使用全局配置
llm = create_llm()

# 切换模型
use_model("gpt-5-nano")
llm = create_llm()

# 临时使用某个模型
with use_model_context("claude-sonnet"):
    llm = create_llm()
    result = llm.invoke("Hello")
# 退出后恢复原模型
```

### 可用模型

| 预设名称 | 模型 | 说明 |
|---------|------|------|
| `gpt-5-nano` / `nano` | gpt-5-nano | 轻量级，速度快 |
| `gpt-5-mini` / `mini` | gpt-5-mini | 小型模型 |
| `claude` / `claude-sonnet` / `sonnet` | claude-sonnet-4-5-20250929 | 推荐，综合能力强 |
| `doubao` / `doubao-seed` | doubao-seed-1-8-251215 | 豆包模型 |

### 自定义配置

```python
from agents.llm_config import LLMConfig, set_llm_config

config = LLMConfig(
    model="gpt-5-nano",
    temperature=0.7,
    max_tokens=4096,
    streaming=True,
)
set_llm_config(config)
```

---

## 🧪 测试规范

### 单元测试

```python
# tests/test_my_agent.py
import pytest
from agents.my_agent import MyAgent

class TestMyAgent:
    
    @pytest.fixture
    def agent(self):
        return MyAgent(verbose=False)
    
    def test_basic_query(self, agent):
        result = agent.run("测试查询")
        assert result is not None
        assert isinstance(result, str)
    
    def test_tool_usage(self, agent):
        result = agent.run("需要使用工具的查询")
        assert "预期关键词" in result
```

### CLI 入口

```python
# __main__.py
"""
Agent CLI 入口

运行方式:
    python -m agents.my_agent
    python -m agents.my_agent --query "用户问题"
    python -m agents.my_agent --model gpt-5-nano
"""

import argparse
from .agent import MyAgent


def main():
    parser = argparse.ArgumentParser(description="My Agent CLI")
    parser.add_argument("--query", "-q", type=str, help="用户查询")
    parser.add_argument("--model", "-m", type=str, help="模型名称")
    parser.add_argument("--verbose", "-v", action="store_true", help="详细输出")
    
    args = parser.parse_args()
    
    # 创建 Agent
    agent = MyAgent(
        model=args.model,
        verbose=args.verbose,
    )
    
    if args.query:
        result = agent.run(args.query)
        print(result)
    else:
        # 交互模式
        print("进入交互模式，输入 'exit' 退出")
        while True:
            query = input("\n> ").strip()
            if query.lower() in ["exit", "quit", "q"]:
                break
            if query:
                result = agent.run(query)
                print(f"\n{result}")


if __name__ == "__main__":
    main()
```

---

## 📦 模块导出规范

### __init__.py 模板

```python
# __init__.py
"""
My Agent 模块

功能描述...
"""

from .agent import MyAgent
from .tools import AGENT_TOOLS

__all__ = [
    "MyAgent",
    "AGENT_TOOLS",
]
```

---

## 🔗 数据库操作规范

Agent 中的数据库操作 **必须** 通过 `backend/db_tools/` 工具进行。

```python
# ✅ 正确方式
from backend.db_tools.character_tools import (
    create_character,
    get_character,
    list_characters,
)
from backend.db_tools.base_tools import set_project_context

# 设置项目上下文
set_project_context(project_id)

# 调用工具
result = create_character.invoke({
    "name": "角色名称",
    "description": "角色描述",
})

# ❌ 禁止在 Agent 中直接操作数据库
from backend.models.project_db import Character, get_db_session
session = get_db_session()
character = Character(name="xxx")  # ❌ 禁止
```

---

## 📊 日志与监控

### 使用 LangSmith 追踪

```python
from langsmith import traceable

class MyAgent:
    
    @traceable(name="my_agent.run")
    def run(self, query: str) -> str:
        """执行 Agent"""
        # 方法体会被自动追踪
        pass
    
    @traceable(name="my_agent.analyze")
    def analyze(self, data: dict) -> dict:
        """分析数据"""
        pass
```

### 日志输出

```python
class MyAgent:
    
    def __init__(self, verbose: bool = True):
        self.verbose = verbose
    
    def _log(self, message: str, level: str = "INFO"):
        """输出日志"""
        if self.verbose:
            emoji = {"INFO": "ℹ️", "WARN": "⚠️", "ERROR": "❌", "OK": "✅"}
            print(f"{emoji.get(level, '•')} {message}")
    
    def run(self, query: str):
        self._log("开始处理...", "INFO")
        try:
            result = self._process(query)
            self._log("处理完成", "OK")
            return result
        except Exception as e:
            self._log(f"处理失败: {e}", "ERROR")
            raise
```

---

## ✅ 检查清单

开发新 Agent 时，请确保：

- [ ] 创建标准目录结构（`agent.py`, `tools.py`, `prompts.py`）
- [ ] 所有工具使用 `@tool` 装饰器
- [ ] 工具有完整的文档字符串（Args + Returns）
- [ ] 工具返回值为字符串（JSON 或 Markdown）
- [ ] 使用 `llm_config` 管理 LLM 配置
- [ ] Agent 类有完整的文档字符串
- [ ] 数据库操作通过 `db_tools` 进行
- [ ] 添加错误处理和日志输出
- [ ] 创建 `__init__.py` 导出
- [ ] 可选：创建 `__main__.py` CLI 入口
- [ ] 可选：添加单元测试

---

## 📚 参考示例

| 场景 | 参考文件 |
|------|---------|
| 简单 Agent | `agents/demo_agents.py` |
| 完整 Agent 模块 | `agents/novel_analyzer/` |
| 编排 Agent | `agents/novel_analyzer/agent.py` |
| 工具定义 | `agents/novel_analyzer/tools.py` |
| 数据库工具 | `backend/db_tools/character_tools.py` |

---

## 🔄 更新日志

| 日期 | 版本 | 说明 |
|------|------|------|
| 2026-01-07 | 1.0 | 初始版本 |

