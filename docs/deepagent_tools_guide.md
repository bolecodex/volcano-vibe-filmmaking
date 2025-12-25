# LangChain Deep Agents 工具使用指南

## 概述

LangChain Deep Agents 是一个用于构建能够处理复杂多步骤任务的代理库。当你使用 `create_deep_agent` 创建代理时，它会自动获得一系列内置工具。

## 默认工具列表

Deep Agents 默认提供以下工具：

1. **`ls`** - 列出文件系统中的所有文件
2. **`read_file`** - 从文件系统读取文件
3. **`write_file`** - 在文件系统中写入新文件
4. **`edit_file`** - 编辑文件系统中的现有文件
5. **`write_todos`** - 更新代理的待办事项列表
6. **`task`** - 创建子代理来处理特定任务

## 基本使用

### Python 示例

```python
from deepagents import create_deep_agent

# 创建 deep agent（自动包含所有默认工具）
agent = create_deep_agent(
    model="claude-sonnet-4-5-20250929",
    # 可以添加自定义工具
    tools=[your_custom_tool]
)

# 代理会自动使用这些工具
# 例如，代理可以调用：
# - ls() 来列出文件
# - read_file(path) 来读取文件
# - write_file(path, content) 来写入文件
# - edit_file(path, edits) 来编辑文件
```

### JavaScript/TypeScript 示例

```typescript
import { createDeepAgent } from "deepagents";

// 创建 deep agent（自动包含所有默认工具）
const agent = createDeepAgent({
  model: "claude-sonnet-4-5-20250929",
  // 可以添加自定义工具
  tools: [yourCustomTool]
});

// 代理会自动使用这些工具
```

## 文件系统工具详解

### 1. `ls` - 列出文件

代理可以使用 `ls` 工具来查看文件系统中的文件列表：

```python
# 代理会自动调用 ls 工具
# 例如：查看当前目录下的所有文件
# ls()
```

### 2. `read_file` - 读取文件

代理可以使用 `read_file` 来读取文件内容：

```python
# 读取整个文件
# read_file(path="path/to/file.txt")

# 读取指定行数
# read_file(path="path/to/file.txt", lines=100)
```

### 3. `write_file` - 写入文件

代理可以使用 `write_file` 创建新文件：

```python
# write_file(path="path/to/new_file.txt", content="文件内容")
```

### 4. `edit_file` - 编辑文件

代理可以使用 `edit_file` 修改现有文件：

```python
# edit_file(path="path/to/file.txt", edits=[...])
```

## 自定义文件系统后端

你可以配置不同的后端来存储文件：

### 默认后端（临时存储）

```python
from deepagents import create_deep_agent

# 默认存储在 LangGraph state 中，仅在单个线程中持久化
agent = create_deep_agent()
```

### 本地文件系统后端

```python
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

# 访问本地文件系统
agent = create_deep_agent(
    backend=FilesystemBackend(root_dir="/Users/yourname/Desktop/")
)
```

### 持久化存储后端

```python
from deepagents import create_deep_agent
from deepagents.backends import StoreBackend
from langgraph.store.memory import InMemoryStore

store = InMemoryStore()

# 跨线程持久化存储
agent = create_deep_agent(
    backend=lambda rt: StoreBackend(rt),
    store=store
)
```

### 复合后端（推荐）

```python
from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, StateBackend, StoreBackend
from langgraph.store.memory import InMemoryStore

store = InMemoryStore()

# 默认临时存储，/memories/ 路径持久化
agent = create_deep_agent(
    backend=lambda rt: CompositeBackend(
        default=StateBackend(rt),
        routes={"/memories/": StoreBackend(rt)}
    ),
    store=store
)
```

## 自定义工具描述

你可以自定义工具的描述，让代理更好地理解何时使用它们：

```python
from langchain.agents import create_agent
from deepagents.middleware.filesystem import FilesystemMiddleware

agent = create_agent(
    model="claude-sonnet-4-5-20250929",
    middleware=[
        FilesystemMiddleware(
            custom_tool_descriptions={
                "ls": "使用 ls 工具来查看文件系统中的所有文件",
                "read_file": "使用 read_file 工具来读取文件内容",
                "write_file": "使用 write_file 工具来保存重要信息到文件",
            }
        ),
    ],
)
```

## 完整示例

```python
from deepagents import create_deep_agent
from langchain.tools import tool

# 定义自定义工具
@tool
def internet_search(query: str) -> str:
    """执行网络搜索"""
    # 实现搜索逻辑
    return f"搜索结果: {query}"

# 创建 deep agent
agent = create_deep_agent(
    model="claude-sonnet-4-5-20250929",
    system_prompt="你是一个研究助手，擅长收集信息和整理报告。",
    tools=[internet_search]
)

# 现在代理可以：
# 1. 使用 write_todos 来规划任务
# 2. 使用 internet_search 进行搜索
# 3. 使用 write_file 保存搜索结果
# 4. 使用 read_file 读取之前保存的内容
# 5. 使用 ls 查看文件列表
# 6. 使用 task 创建子代理处理复杂任务
```

## 工具使用场景

- **`ls`**: 当需要查看文件系统中有什么文件时
- **`read_file`**: 当需要读取之前保存的内容或查看文件内容时
- **`write_file`**: 当需要保存大量信息（如搜索结果）以避免上下文窗口溢出时
- **`edit_file`**: 当需要修改现有文件时
- **`write_todos`**: 当需要将复杂任务分解为多个步骤时
- **`task`**: 当需要将任务委托给专门的子代理时

## 注意事项

1. 默认情况下，文件系统存储在 LangGraph state 中，只在单个线程中持久化
2. 如果需要跨线程持久化，请使用 `StoreBackend` 或 `CompositeBackend`
3. 使用 `FilesystemBackend` 时，`root_dir` 必须是绝对路径
4. 代理会自动决定何时使用这些工具，你不需要手动调用它们

## 参考资源

- [Deep Agents 概述](https://docs.langchain.com/oss/python/deepagents/overview)
- [Deep Agents 快速开始](https://docs.langchain.com/oss/python/deepagents/quickstart)
- [Deep Agents 中间件](https://docs.langchain.com/oss/python/deepagents/middleware)
- [Deep Agents 后端配置](https://docs.langchain.com/oss/python/deepagents/backends)

