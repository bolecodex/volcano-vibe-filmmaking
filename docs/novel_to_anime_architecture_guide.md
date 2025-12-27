# 🎬 小说改编动漫剧本系统 - 开发指南

> 基于 LangGraph + DeepAgents 的多智能体架构

## 目录

- [1. 系统概述](#1-系统概述)
- [2. 架构设计](#2-架构设计)
- [3. 环境配置](#3-环境配置)
- [4. 核心模块](#4-核心模块)
- [5. 工具开发](#5-工具开发)
- [6. 工作流设计](#6-工作流设计)
- [7. 人机交互](#7-人机交互)
- [8. 数据模型](#8-数据模型)
- [9. 最佳实践](#9-最佳实践)
- [10. 部署指南](#10-部署指南)

---

## 1. 系统概述

### 1.1 项目目标

将小说文本自动改编为动漫剧本，包括：
- 📖 文本分析与结构化
- ✍️ 剧本创作与优化
- 🎨 视觉设计生成
- 🔄 支持多轮人工审核与修改

### 1.2 核心特性

| 特性 | 说明 |
|------|------|
| **多输入支持** | 单文件、多文件、文件夹、文本、URL、压缩包 |
| **多Agent协作** | 专业化Agent分工处理不同任务 |
| **人机交互** | 关键节点暂停等待人工审核 |
| **状态持久化** | 支持中断恢复、多轮修改 |
| **可视化输出** | 集成图像生成，输出角色/场景设计 |

### 1.3 技术栈

```
┌─────────────────────────────────────────────────────────┐
│                    应用层                               │
│  小说改编动漫系统 (Novel to Anime System)               │
├─────────────────────────────────────────────────────────┤
│                    Agent 层                             │
│  DeepAgents + LangChain Agents                         │
├─────────────────────────────────────────────────────────┤
│                    编排层                               │
│  LangGraph (状态图、检查点、中断)                        │
├─────────────────────────────────────────────────────────┤
│                    模型层                               │
│  Claude / GPT-4 / 豆包 / 本地模型                       │
├─────────────────────────────────────────────────────────┤
│                    工具层                               │
│  文本处理 | 图像生成(Replicate) | 文件操作              │
├─────────────────────────────────────────────────────────┤
│                    存储层                               │
│  Checkpointer | Memory Store | Filesystem              │
└─────────────────────────────────────────────────────────┘
```

---

## 2. 架构设计

### 2.1 整体架构图

```
                    ┌─────────────────────────────────────┐
                    │      🎯 总导演 Agent                 │
                    │   (Director / Orchestrator)         │
                    │   负责流程协调、质量把控 [规划中]      │
                    └─────────────────┬───────────────────┘
                                      │
          ┌───────────────────────────┼───────────────────────────┐
          │                           │                           │
          ▼                           ▼                           ▼
┌─────────────────────┐   ┌─────────────────────┐   ┌─────────────────────┐
│  📖 Phase 1         │   │  ✍️ Phase 2         │   │  🎨 Phase 3         │
│  文本分析阶段        │   │  剧本创作阶段        │   │  视觉/配音阶段       │
├─────────────────────┤   ├─────────────────────┤   ├─────────────────────┤
│ ✅ ChapterSplitter  │   │ ✅ ScreenplayAgent  │   │ ✅ VoiceAgent       │
│    (章节切割)        │   │   (剧本编剧)         │   │    (配音描述)        │
│ ✅ CharacterAgent   │   │   • 场景提取         │   │ ✅ StyleAnchorAgent │
│    (人物提取)        │   │   • 对白优化         │   │    (风格锚点)        │
│ ✅ NarrativeAgent   │   │   • 节奏控制         │   │ ⏳ 分镜设计Agent    │
│    (叙事结构)        │   │   • 集数划分         │   │ ⏳ 角色设计Agent    │
│ ✅ SummaryAgent     │   │                     │   │ ⏳ 场景绘制Agent    │
│    (章节概要)        │   │                     │   │ ⏳ 动态生成Agent    │
│ ✅ WorldbuildingAgent│   │                     │   │                     │
│    (世界观构建)       │   │                     │   │                     │
└─────────────────────┘   └─────────────────────┘   └─────────────────────┘
          │                           │                           │
          ▼                           ▼                           ▼
    ┌───────────┐             ┌───────────┐             ┌───────────┐
    │ 🔴 审核点1 │             │ 🔴 审核点2 │             │ 🔴 审核点3 │
    │ 分析审核   │             │ 剧本审核   │             │ 最终审核   │
    └───────────┘             └───────────┘             └───────────┘

图例: ✅ 已实现  ⏳ 规划中
```

### 2.2 数据流向

```
输入 (多种形式)
    │
    ▼
┌─────────────────────────────────────────────────────────────────┐
│                        输入处理层                                │
│  detect_input_type → load_novel_content → validate_novel_input  │
└─────────────────────────────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────────────────────────────┐
│                        文本分析层                                │
│  chapters.json ← characters.json ← plot_structure.json          │
│                 ← worldbuilding.json                            │
└─────────────────────────────────────────────────────────────────┘
    │
    │ [人工审核点 1]
    ▼
┌─────────────────────────────────────────────────────────────────┐
│                        剧本创作层                                │
│  screenplay.json ← dialogues.json ← episode_structure.json      │
└─────────────────────────────────────────────────────────────────┘
    │
    │ [人工审核点 2]
    ▼
┌─────────────────────────────────────────────────────────────────┐
│                        视觉制作层                                │
│  storyboards/ ← character_designs/ ← scene_renders/             │
└─────────────────────────────────────────────────────────────────┘
    │
    │ [人工审核点 3]
    ▼
最终输出
```

### 2.3 Multi-Agent 协作模式

本系统采用三种 LangGraph 多Agent模式的组合：

#### 模式1: Subagents (子Agent委托)

```python
# 主Agent通过 task() 工具委托子Agent
Director Agent
    ├── task("chapter_analysis", input) → Chapter Agent
    ├── task("character_extraction", input) → Character Agent
    └── task("narrative_analysis", input) → Narrative Agent
```

**适用场景**: 独立任务、上下文隔离

#### 模式2: Orchestrator-Worker (编排器-工作者)

```python
# 使用 Send API 并行处理
from langgraph.constants import Send

def orchestrator(state):
    # 并行处理多个章节
    return [
        Send("screenplay_worker", {"chapter": ch})
        for ch in state["chapters"]
    ]
```

**适用场景**: 并行处理、批量任务

#### 模式3: Handoffs (状态切换)

```python
# 根据状态条件切换处理流程
def route_after_review(state):
    if state["user_feedback"] == "approve":
        return "next_phase"
    else:
        return "revise_current"
```

**适用场景**: 条件分支、人工干预后的流程控制

---

## 3. 环境配置

### 3.1 依赖安装

```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or: venv\Scripts\activate  # Windows

# 安装核心依赖
pip install langchain langgraph deepagents
pip install langchain-openai langchain-anthropic

# 安装图像生成支持
pip install replicate

# 安装其他工具
pip install python-dotenv requests beautifulsoup4
```

### 3.2 requirements.txt

```txt
# Core
langchain>=0.3.0
langgraph>=0.2.0
deepagents>=0.1.0

# LLM Providers
langchain-openai>=0.2.0
langchain-anthropic>=0.2.0

# Image Generation
replicate>=0.25.0

# Utilities
python-dotenv>=1.0.0
requests>=2.31.0
beautifulsoup4>=4.12.0
pydantic>=2.0.0

# Optional: Database checkpointer
# psycopg[binary]>=3.1.0
# langgraph-checkpoint-postgres>=0.1.0
```

### 3.3 环境变量配置 (.env)

```bash
# ============ LLM 配置 ============

# 方式1: OpenAI
OPENAI_API_KEY=sk-xxx

# 方式2: Anthropic
ANTHROPIC_API_KEY=sk-ant-xxx

# 方式3: 豆包 (Doubao)
DOUBAO_API_KEY=xxx
DOUBAO_BASE_URL=https://ark.cn-beijing.volces.com/api/v3
DOUBAO_MODEL=doubao-1-5-pro-32k

# ============ 图像生成配置 ============

# Replicate (用于角色/场景设计)
REPLICATE_API_TOKEN=r8_xxx

# ============ 存储配置 ============

# PostgreSQL (生产环境检查点存储)
# DATABASE_URL=postgresql://user:pass@localhost:5432/novel_anime

# ============ 其他配置 ============

# 输出目录
OUTPUT_DIR=./output

# 日志级别
LOG_LEVEL=INFO
```

---

## 4. 核心模块

### 4.1 项目结构

```
novel_split/                         # 实际项目目录
│
├── agents/                          # Agent 定义
│   ├── __init__.py
│   ├── llm_config.py                # LLM 配置管理
│   ├── demo_agents.py               # Agent 演示脚本
│   │
│   ├── splitter_agent/              # ✅ 章节分割 Agent
│   │   ├── agent.py                 # ChapterSplitterAgent
│   │   ├── splitter.py              # 章节切割器
│   │   ├── models.py                # 数据模型
│   │   ├── prompts.py               # 提示词
│   │   └── tools.py                 # 工具函数
│   │
│   ├── character_agent/             # ✅ 人物提取 Agent
│   │   ├── agent.py                 # CharacterAgent
│   │   ├── extractor.py             # 人物提取器
│   │   ├── concurrent_extractor.py  # 并发提取器
│   │   ├── models.py
│   │   ├── prompts.py
│   │   └── tools.py
│   │
│   ├── narrative_agent/             # ✅ 叙事结构 Agent
│   │   ├── agent.py                 # NarrativeAgent
│   │   ├── extractor.py
│   │   ├── models.py
│   │   ├── prompts.py
│   │   └── tools.py
│   │
│   ├── summary_agent/               # ✅ 章节概要 Agent
│   │   ├── agent.py                 # SummaryAgent
│   │   ├── summarizer.py
│   │   ├── graph_agent.py
│   │   ├── models.py
│   │   ├── prompts.py
│   │   └── tools.py
│   │
│   ├── worldbuilding_agent/         # ✅ 世界观构建 Agent
│   │   ├── agent.py                 # WorldbuildingAgent
│   │   ├── extractor.py
│   │   ├── models.py
│   │   ├── prompts.py
│   │   └── tools.py
│   │
│   ├── screenplay_agent/            # ✅ 剧本编剧 Agent (整合版)
│   │   ├── agent.py                 # ScreenplayAgent
│   │   ├── extractor.py             # 场景提取+对白优化+节奏控制
│   │   ├── formatters.py            # 格式化输出
│   │   ├── models.py
│   │   ├── prompts.py
│   │   └── tools.py
│   │
│   ├── voice_agent/                 # ✅ 配音描述 Agent
│   │   ├── agent.py                 # VoiceAgent
│   │   ├── extractor.py
│   │   ├── models.py
│   │   ├── prompts.py
│   │   └── tools.py
│   │
│   └── style_anchor_agent/          # ✅ 风格锚点 Agent
│       ├── agent.py                 # StyleAnchorAgent
│       ├── extractor.py
│       ├── models.py
│       ├── prompts.py
│       └── tools.py
│
├── backend/                         # 后端服务
│   ├── server.py                    # FastAPI 服务
│   ├── api/
│   │   └── projects.py              # 项目 API
│   ├── services/
│   │   └── agent_runner.py          # Agent 运行器
│   └── models/
│       └── schemas.py               # 请求/响应模型
│
├── frontend/                        # Electron 前端
│   ├── electron/                    # Electron 主进程
│   ├── src/                         # React 应用
│   └── package.json
│
├── schemas/                         # 共享数据模型
│   ├── __init__.py
│   ├── state.py                     # 状态定义
│   └── output_manager.py            # 输出管理器
│
├── docs/                            # 文档
│   └── *.md
│
├── test_novels/                     # 测试小说
├── scripts/                         # 工具脚本
├── requirements.txt
└── README.md

图例: ✅ 已实现  ⏳ 规划中
```

> **注意**: Phase 2 原规划的对白优化Agent、场景描述Agent、节奏控制Agent 已整合到 `ScreenplayAgent` 中，
> 通过 `extractor.py` 统一处理场景提取、对白优化和节奏控制。

### 4.2 状态定义 (schemas/state.py)

```python
"""
全局状态定义
使用 TypedDict 定义工作流状态
"""
from typing import TypedDict, List, Dict, Optional, Annotated
from enum import Enum
import operator


class WorkflowPhase(Enum):
    """工作流阶段"""
    INPUT = "input"
    ANALYSIS = "analysis"
    SCREENPLAY = "screenplay"
    VISUAL = "visual"
    REVIEW = "review"
    COMPLETE = "complete"


class ReviewStatus(Enum):
    """审核状态"""
    PENDING = "pending"
    APPROVED = "approved"
    REVISION_REQUESTED = "revision_requested"
    REJECTED = "rejected"


class NovelToAnimeState(TypedDict):
    """
    主工作流状态
    
    所有Agent共享此状态，通过状态传递数据
    """
    # ========== 输入相关 ==========
    input_source: str                    # 原始输入源
    input_type: str                      # 输入类型
    novel_content: str                   # 加载后的小说内容
    input_metadata: Dict                 # 输入元数据
    
    # ========== 阶段一: 分析结果 ==========
    chapters: List[Dict]                 # 章节列表
    characters: List[Dict]               # 角色列表
    narrative_structure: Dict            # 叙事结构（情节+故事线）
    worldbuilding: Dict                  # 世界观设定
    analysis_report: Dict                # 分析报告
    
    # ========== 阶段二: 剧本结果 ==========
    screenplay: List[Dict]               # 剧本场景列表
    dialogues: List[Dict]                # 对白列表
    episode_structure: List[Dict]        # 集数结构
    screenplay_report: Dict              # 剧本报告
    
    # ========== 阶段三: 视觉结果 ==========
    storyboards: List[Dict]              # 分镜列表
    character_designs: List[str]         # 角色设计图路径
    scene_renders: List[str]             # 场景渲染图路径
    visual_report: Dict                  # 视觉报告
    
    # ========== 流程控制 ==========
    current_phase: str                   # 当前阶段
    review_status: str                   # 审核状态
    revision_count: int                  # 修改次数
    
    # ========== 人机交互 ==========
    user_feedback: str                   # 用户反馈
    pending_review: bool                 # 是否等待审核
    review_history: List[Dict]           # 审核历史
    
    # ========== 消息历史 (累加) ==========
    messages: Annotated[List[Dict], operator.add]
    
    # ========== 错误处理 ==========
    errors: List[str]                    # 错误列表
    warnings: List[str]                  # 警告列表


class ChapterState(TypedDict):
    """章节处理子状态"""
    chapter_index: int
    chapter_title: str
    chapter_content: str
    char_count: int
    scenes: List[Dict]
    characters_mentioned: List[str]


class CharacterState(TypedDict):
    """角色信息状态"""
    name: str
    aliases: List[str]                   # 别名
    description: str                     # 外貌描述
    personality: str                     # 性格特点
    relationships: List[Dict]            # 人物关系
    first_appearance: int                # 首次出场章节
    key_dialogues: List[str]             # 关键台词
    design_prompt: str                   # 设计提示词
    design_image: Optional[str]          # 设计图路径


class SceneState(TypedDict):
    """场景状态"""
    scene_number: int
    location: str                        # INT/EXT. 地点
    time: str                            # 时间
    description: str                     # 场景描述
    characters: List[str]                # 出场角色
    actions: List[str]                   # 动作描述
    dialogues: List[Dict]                # 对白
    mood: str                            # 氛围
    camera_notes: str                    # 镜头备注
```

---

## 5. 工具开发

### 5.1 输入处理工具 (tools/input_tools.py)

```python
"""
输入处理工具
支持多种输入形式：单文件、多文件、文件夹、文本、URL、压缩包
"""
import os
import re
import zipfile
import tempfile
from pathlib import Path
from typing import List, Dict, Union
from enum import Enum
from langchain.tools import tool


class InputType(Enum):
    """输入类型枚举"""
    SINGLE_FILE = "single_file"
    MULTIPLE_FILES = "multiple_files"
    DIRECTORY = "directory"
    RAW_TEXT = "raw_text"
    URL = "url"
    ZIP_ARCHIVE = "zip_archive"


@tool
def detect_input_type(input_path: str) -> Dict:
    """
    自动检测输入类型
    
    Args:
        input_path: 输入路径或文本内容
        
    Returns:
        包含输入类型和详细信息的字典
        
    Examples:
        >>> detect_input_type("novel.txt")
        {"type": "single_file", "path": "/abs/path/novel.txt", ...}
        
        >>> detect_input_type("./chapters/")
        {"type": "directory", "file_count": 10, ...}
    """
    # 检查是否是URL
    if input_path.startswith(('http://', 'https://')):
        return {
            "type": InputType.URL.value,
            "description": "网络链接",
            "path": input_path
        }
    
    path = Path(input_path)
    
    if path.exists():
        if path.is_file():
            if path.suffix.lower() in ['.zip', '.rar', '.7z']:
                return {
                    "type": InputType.ZIP_ARCHIVE.value,
                    "description": "压缩文件",
                    "path": str(path.absolute()),
                    "size": path.stat().st_size
                }
            else:
                return {
                    "type": InputType.SINGLE_FILE.value,
                    "description": "单个文本文件",
                    "path": str(path.absolute()),
                    "size": path.stat().st_size
                }
        
        elif path.is_dir():
            txt_files = list(path.glob("*.txt")) + list(path.glob("*.md"))
            return {
                "type": InputType.DIRECTORY.value,
                "description": f"文件夹 (包含 {len(txt_files)} 个文本文件)",
                "path": str(path.absolute()),
                "file_count": len(txt_files),
                "files": [f.name for f in sorted(txt_files)]
            }
    
    # 检查多文件（逗号分隔）
    if ',' in input_path:
        paths = [p.strip() for p in input_path.split(',')]
        existing = [p for p in paths if Path(p).exists()]
        if existing:
            return {
                "type": InputType.MULTIPLE_FILES.value,
                "description": f"多个文件 ({len(existing)} 个)",
                "paths": existing,
                "file_count": len(existing)
            }
    
    # 默认为原始文本
    return {
        "type": InputType.RAW_TEXT.value,
        "description": "直接输入的文本内容",
        "char_count": len(input_path),
        "preview": input_path[:200] + "..." if len(input_path) > 200 else input_path
    }


@tool
def load_novel_content(
    input_source: str,
    encoding: str = "utf-8",
    merge_files: bool = True,
    file_separator: str = "\n\n---\n\n"
) -> Dict:
    """
    加载小说内容，支持多种输入形式
    
    Args:
        input_source: 输入源（文件路径/文件夹/文本/URL）
        encoding: 文件编码，默认 utf-8
        merge_files: 多文件时是否合并
        file_separator: 文件间分隔符
        
    Returns:
        {
            "success": True,
            "content": "小说内容...",
            "total_chars": 50000,
            "sources": [...],
            "metadata": {...}
        }
    """
    input_info = detect_input_type.invoke({"input_path": input_source})
    input_type = input_info["type"]
    
    try:
        if input_type == InputType.SINGLE_FILE.value:
            return _load_single_file(input_info["path"], encoding)
            
        elif input_type == InputType.MULTIPLE_FILES.value:
            return _load_multiple_files(
                input_info["paths"], encoding, merge_files, file_separator
            )
            
        elif input_type == InputType.DIRECTORY.value:
            return _load_directory(
                input_info["path"], encoding, merge_files, file_separator
            )
            
        elif input_type == InputType.RAW_TEXT.value:
            return _load_raw_text(input_source)
            
        elif input_type == InputType.URL.value:
            return _load_from_url(input_info["path"])
            
        elif input_type == InputType.ZIP_ARCHIVE.value:
            return _load_zip_archive(
                input_info["path"], encoding, merge_files, file_separator
            )
            
    except Exception as e:
        return {"success": False, "error": str(e), "input_type": input_type}


def _load_single_file(filepath: str, encoding: str) -> Dict:
    """加载单个文件，自动检测编码"""
    path = Path(filepath)
    content = None
    used_encoding = encoding
    
    # 尝试多种编码
    for enc in [encoding, 'utf-8', 'gbk', 'gb2312', 'utf-16', 'latin-1']:
        try:
            with open(path, 'r', encoding=enc) as f:
                content = f.read()
            used_encoding = enc
            break
        except UnicodeDecodeError:
            continue
    
    if content is None:
        raise ValueError(f"无法解码文件 {filepath}")
    
    return {
        "success": True,
        "content": content,
        "total_chars": len(content),
        "sources": [{
            "filename": path.name,
            "filepath": str(path.absolute()),
            "char_count": len(content),
            "start_position": 0,
            "end_position": len(content)
        }],
        "metadata": {
            "encoding": used_encoding,
            "file_size": path.stat().st_size,
            "file_count": 1
        }
    }


def _load_multiple_files(
    filepaths: List[str], 
    encoding: str, 
    merge: bool,
    separator: str
) -> Dict:
    """加载多个文件"""
    contents = []
    sources = []
    current_pos = 0
    
    for filepath in sorted(filepaths):
        result = _load_single_file(filepath, encoding)
        if result["success"]:
            content = result["content"]
            sources.append({
                "filename": Path(filepath).name,
                "filepath": filepath,
                "char_count": len(content),
                "start_position": current_pos,
                "end_position": current_pos + len(content)
            })
            contents.append(content)
            current_pos += len(content) + len(separator)
    
    merged = separator.join(contents) if merge else None
    
    return {
        "success": True,
        "content": merged if merge else contents,
        "total_chars": sum(s["char_count"] for s in sources),
        "sources": sources,
        "metadata": {"file_count": len(sources), "merged": merge}
    }


def _load_directory(dirpath: str, encoding: str, merge: bool, separator: str) -> Dict:
    """加载文件夹"""
    path = Path(dirpath)
    txt_files = list(path.glob("*.txt")) + list(path.glob("*.md"))
    
    # 智能排序
    def sort_key(f):
        numbers = re.findall(r'\d+', f.stem)
        return (0, int(numbers[0]), f.name) if numbers else (1, 0, f.name)
    
    txt_files = sorted(txt_files, key=sort_key)
    
    if not txt_files:
        return {"success": False, "error": f"目录 {dirpath} 中没有文本文件"}
    
    return _load_multiple_files([str(f) for f in txt_files], encoding, merge, separator)


def _load_raw_text(text: str) -> Dict:
    """处理直接输入的文本"""
    return {
        "success": True,
        "content": text,
        "total_chars": len(text),
        "sources": [{"filename": "直接输入", "char_count": len(text)}],
        "metadata": {"input_method": "raw_text"}
    }


def _load_from_url(url: str) -> Dict:
    """从URL加载"""
    try:
        import requests
        from bs4 import BeautifulSoup
        
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        for script in soup(["script", "style"]):
            script.decompose()
        
        text = soup.get_text(separator='\n')
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        content = '\n'.join(lines)
        
        return {
            "success": True,
            "content": content,
            "total_chars": len(content),
            "sources": [{"filename": url, "char_count": len(content)}],
            "metadata": {"source_url": url}
        }
    except ImportError:
        return {"success": False, "error": "需要安装 requests 和 beautifulsoup4"}
    except Exception as e:
        return {"success": False, "error": f"URL加载失败: {e}"}


def _load_zip_archive(zippath: str, encoding: str, merge: bool, separator: str) -> Dict:
    """加载压缩包"""
    with tempfile.TemporaryDirectory() as tmpdir:
        with zipfile.ZipFile(zippath, 'r') as zf:
            zf.extractall(tmpdir)
        return _load_directory(tmpdir, encoding, merge, separator)


@tool
def validate_novel_input(content: str) -> Dict:
    """
    验证小说输入的有效性
    
    Args:
        content: 小说内容
        
    Returns:
        验证结果，包含问题列表和建议
    """
    issues = []
    warnings = []
    
    # 长度检查
    if len(content) < 1000:
        issues.append("内容过短（少于1000字）")
    elif len(content) < 5000:
        warnings.append("内容较短（少于5000字）")
    
    # 章节检测
    chapter_patterns = [
        (r'^第[一二三四五六七八九十百千万零〇\d]+章', '中文章节'),
        (r'^Chapter\s+\d+', '英文章节'),
    ]
    
    chapter_count = 0
    pattern_name = None
    for pattern, name in chapter_patterns:
        matches = re.findall(pattern, content, re.MULTILINE)
        if matches:
            chapter_count = len(matches)
            pattern_name = name
            break
    
    if not pattern_name:
        warnings.append("未检测到章节结构")
    
    # 乱码检查
    if re.search(r'[�□■]', content):
        issues.append("检测到乱码字符")
    
    return {
        "valid": len(issues) == 0,
        "issues": issues,
        "warnings": warnings,
        "detected_chapters": chapter_count,
        "chapter_pattern": pattern_name
    }


@tool
def process_novel_input(
    input_source: str,
    encoding: str = "utf-8",
    validate: bool = True
) -> Dict:
    """
    一站式输入处理：检测 → 加载 → 验证
    
    这是推荐使用的主要工具，自动完成所有输入处理步骤。
    
    Args:
        input_source: 输入源
        encoding: 编码
        validate: 是否验证
        
    Returns:
        完整的处理结果
    """
    # 检测类型
    input_info = detect_input_type.invoke({"input_path": input_source})
    
    # 加载内容
    load_result = load_novel_content.invoke({
        "input_source": input_source,
        "encoding": encoding
    })
    
    if not load_result.get("success"):
        return {"success": False, "error": load_result.get("error")}
    
    content = load_result["content"]
    
    # 验证
    validation = validate_novel_input.invoke({"content": content}) if validate else None
    
    return {
        "success": True,
        "input_type": input_info["type"],
        "content": content,
        "total_chars": load_result["total_chars"],
        "sources": load_result["sources"],
        "validation": validation,
        "ready": validation["valid"] if validation else True
    }
```

### 5.2 章节处理工具 (tools/chapter_tools.py)

```python
"""
章节处理工具
用于章节切割、合并、重排序等操作
"""
import os
import re
from pathlib import Path
from typing import List, Dict
from langchain.tools import tool


@tool
def analyze_chapter_patterns(content: str) -> Dict:
    """
    分析小说中的章节模式
    
    Args:
        content: 小说文本
        
    Returns:
        章节分析结果
    """
    patterns = [
        (r'^第[一二三四五六七八九十百千万零〇\d]+章[：:]\s*[^\n]+', '带冒号'),
        (r'^第[一二三四五六七八九十百千万零〇\d]+章\s+[^\n]+', '空格分隔'),
        (r'^第[一二三四五六七八九十百千万零〇\d]+章[^\n：:]+', '无分隔'),
        (r'^第[一二三四五六七八九十百千万零〇\d]+章\s*$', '纯章节号'),
        (r'^Chapter\s+\d+[：:]\s*[^\n]+', '英文带冒号'),
        (r'^Chapter\s+\d+\s*$', '纯英文章节号'),
    ]
    
    chapters = []
    seen_positions = set()
    
    for pattern, pattern_name in patterns:
        for match in re.finditer(pattern, content, re.MULTILINE):
            pos = match.start()
            # 去重
            if not any(abs(pos - p) < 10 for p in seen_positions):
                seen_positions.add(pos)
                chapters.append({
                    'title': match.group(0).strip(),
                    'position': pos,
                    'pattern': pattern_name
                })
    
    chapters.sort(key=lambda x: x['position'])
    
    return {
        'total_chapters': len(chapters),
        'chapters': chapters,
        'patterns_found': list(set(c['pattern'] for c in chapters))
    }


@tool
def split_novel_into_chapters(
    content: str,
    output_dir: str,
    filename_prefix: str = "chapter"
) -> Dict:
    """
    将小说按章节切割并保存
    
    Args:
        content: 小说内容
        output_dir: 输出目录
        filename_prefix: 文件名前缀
        
    Returns:
        切割结果
    """
    # 分析章节
    analysis = analyze_chapter_patterns.invoke({"content": content})
    chapters_info = analysis['chapters']
    
    if not chapters_info:
        return {'success': False, 'error': '未找到章节分割点'}
    
    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)
    
    results = []
    for i, chapter_info in enumerate(chapters_info):
        start = chapter_info['position']
        end = chapters_info[i + 1]['position'] if i + 1 < len(chapters_info) else len(content)
        
        chapter_content = content[start:end].strip()
        filename = f"{filename_prefix}_{i+1:02d}.txt"
        filepath = os.path.join(output_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(chapter_content)
        
        results.append({
            'index': i + 1,
            'filename': filename,
            'title': chapter_info['title'][:50],
            'char_count': len(chapter_content)
        })
    
    return {
        'success': True,
        'total_chapters': len(results),
        'chapters': results,
        'output_dir': output_dir
    }


@tool
def list_chapter_files(output_dir: str) -> List[Dict]:
    """列出章节文件"""
    files = []
    for f in sorted(os.listdir(output_dir)):
        if f.startswith('chapter_') and f.endswith('.txt'):
            filepath = os.path.join(output_dir, f)
            with open(filepath, 'r', encoding='utf-8') as file:
                content = file.read()
            files.append({
                'filename': f,
                'filepath': filepath,
                'char_count': len(content),
                'first_line': content.split('\n')[0][:100],
                'last_line': content.strip().split('\n')[-1][:100]
            })
    return files


@tool
def read_chapter_file(filepath: str) -> str:
    """读取章节文件内容"""
    with open(filepath, 'r', encoding='utf-8') as f:
        return f.read()


@tool
def merge_chapters(output_dir: str, chapter_indices: List[int], new_index: int) -> Dict:
    """
    合并多个章节
    
    Args:
        output_dir: 章节目录
        chapter_indices: 要合并的章节索引
        new_index: 合并后的索引
    """
    contents = []
    for idx in sorted(chapter_indices):
        filepath = os.path.join(output_dir, f"chapter_{idx:02d}.txt")
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                contents.append(f.read())
    
    if not contents:
        return {'success': False, 'error': '未找到要合并的章节'}
    
    merged = '\n\n'.join(contents)
    new_filepath = os.path.join(output_dir, f"chapter_{new_index:02d}.txt")
    
    with open(new_filepath, 'w', encoding='utf-8') as f:
        f.write(merged)
    
    # 删除原文件
    for idx in chapter_indices:
        if idx != new_index:
            old_path = os.path.join(output_dir, f"chapter_{idx:02d}.txt")
            if os.path.exists(old_path):
                os.remove(old_path)
    
    return {
        'success': True,
        'merged_indices': chapter_indices,
        'new_filepath': new_filepath,
        'char_count': len(merged)
    }


@tool
def split_chapter(output_dir: str, chapter_index: int, split_position: int) -> Dict:
    """
    拆分章节
    
    Args:
        output_dir: 章节目录
        chapter_index: 要拆分的章节索引
        split_position: 拆分位置（字符偏移）
    """
    filepath = os.path.join(output_dir, f"chapter_{chapter_index:02d}.txt")
    
    if not os.path.exists(filepath):
        return {'success': False, 'error': f'章节文件不存在: {filepath}'}
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    if split_position <= 0 or split_position >= len(content):
        return {'success': False, 'error': '无效的拆分位置'}
    
    part1 = content[:split_position].strip()
    part2 = content[split_position:].strip()
    
    # 保存
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(part1)
    
    new_filepath = os.path.join(output_dir, f"chapter_{chapter_index:02d}_split.txt")
    with open(new_filepath, 'w', encoding='utf-8') as f:
        f.write(part2)
    
    return {
        'success': True,
        'part1_chars': len(part1),
        'part2_chars': len(part2),
        'part2_filepath': new_filepath
    }


@tool
def reorder_chapters(output_dir: str) -> Dict:
    """重新排序章节文件，确保编号连续"""
    files = sorted([f for f in os.listdir(output_dir) 
                   if f.startswith('chapter_') and f.endswith('.txt')])
    
    # 临时重命名
    temp_files = []
    for i, f in enumerate(files):
        old_path = os.path.join(output_dir, f)
        temp_path = os.path.join(output_dir, f"_temp_{i:02d}.txt")
        os.rename(old_path, temp_path)
        temp_files.append(temp_path)
    
    # 最终重命名
    final_files = []
    for i, temp_path in enumerate(temp_files):
        final_path = os.path.join(output_dir, f"chapter_{i+1:02d}.txt")
        os.rename(temp_path, final_path)
        final_files.append(os.path.basename(final_path))
    
    return {
        'success': True,
        'total_files': len(final_files),
        'files': final_files
    }
```

### 5.3 图像生成工具 (tools/image_tools.py)

```python
"""
图像生成工具
集成 Replicate API 用于角色设计和场景渲染
"""
import os
import replicate
from typing import Dict, Optional
from langchain.tools import tool


@tool
def generate_character_design(
    character_name: str,
    description: str,
    style: str = "anime",
    output_path: Optional[str] = None
) -> Dict:
    """
    生成角色设计图
    
    Args:
        character_name: 角色名称
        description: 角色描述（外貌、服装、特征等）
        style: 风格 (anime/realistic/cartoon)
        output_path: 保存路径
        
    Returns:
        生成结果，包含图像URL或本地路径
    """
    # 构建提示词
    style_prompts = {
        "anime": "anime style, detailed character design, full body, high quality",
        "realistic": "realistic style, detailed portrait, professional illustration",
        "cartoon": "cartoon style, vibrant colors, character sheet"
    }
    
    prompt = f"{description}, {style_prompts.get(style, style_prompts['anime'])}"
    negative_prompt = "blurry, low quality, distorted, deformed"
    
    try:
        # 使用 Replicate SDXL 模型
        output = replicate.run(
            "stability-ai/sdxl:39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",
            input={
                "prompt": prompt,
                "negative_prompt": negative_prompt,
                "width": 1024,
                "height": 1024,
                "num_outputs": 1
            }
        )
        
        image_url = output[0] if output else None
        
        # 保存到本地
        local_path = None
        if image_url and output_path:
            import requests
            response = requests.get(image_url)
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            with open(output_path, 'wb') as f:
                f.write(response.content)
            local_path = output_path
        
        return {
            "success": True,
            "character_name": character_name,
            "image_url": image_url,
            "local_path": local_path,
            "prompt_used": prompt
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "character_name": character_name
        }


@tool
def generate_scene_background(
    scene_description: str,
    mood: str = "neutral",
    time_of_day: str = "day",
    style: str = "anime",
    output_path: Optional[str] = None
) -> Dict:
    """
    生成场景背景图
    
    Args:
        scene_description: 场景描述
        mood: 氛围 (neutral/tense/romantic/mysterious)
        time_of_day: 时间 (day/night/sunset/dawn)
        style: 风格
        output_path: 保存路径
    """
    mood_modifiers = {
        "neutral": "",
        "tense": "dramatic lighting, intense atmosphere",
        "romantic": "soft lighting, warm colors, dreamy",
        "mysterious": "dark atmosphere, fog, shadows"
    }
    
    time_modifiers = {
        "day": "bright daylight, clear sky",
        "night": "night scene, moonlight, stars",
        "sunset": "sunset, orange sky, golden hour",
        "dawn": "early morning, soft light, mist"
    }
    
    prompt = f"{scene_description}, {mood_modifiers.get(mood, '')}, {time_modifiers.get(time_of_day, '')}, anime background art, detailed environment, no characters"
    
    try:
        output = replicate.run(
            "stability-ai/sdxl:39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",
            input={
                "prompt": prompt,
                "negative_prompt": "people, characters, text, watermark",
                "width": 1344,
                "height": 768,
                "num_outputs": 1
            }
        )
        
        image_url = output[0] if output else None
        
        local_path = None
        if image_url and output_path:
            import requests
            response = requests.get(image_url)
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            with open(output_path, 'wb') as f:
                f.write(response.content)
            local_path = output_path
        
        return {
            "success": True,
            "image_url": image_url,
            "local_path": local_path,
            "prompt_used": prompt
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def generate_storyboard_frame(
    scene_description: str,
    camera_angle: str = "medium shot",
    characters: str = "",
    action: str = "",
    output_path: Optional[str] = None
) -> Dict:
    """
    生成分镜帧
    
    Args:
        scene_description: 场景描述
        camera_angle: 镜头角度 (close-up/medium shot/wide shot/bird's eye)
        characters: 角色描述
        action: 动作描述
        output_path: 保存路径
    """
    camera_prompts = {
        "close-up": "close-up shot, face focus",
        "medium shot": "medium shot, waist up",
        "wide shot": "wide shot, full scene",
        "bird's eye": "bird's eye view, top-down angle"
    }
    
    prompt_parts = [
        scene_description,
        camera_prompts.get(camera_angle, camera_angle),
        f"characters: {characters}" if characters else "",
        f"action: {action}" if action else "",
        "storyboard frame, anime style, cinematic composition"
    ]
    
    prompt = ", ".join([p for p in prompt_parts if p])
    
    try:
        output = replicate.run(
            "stability-ai/sdxl:39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",
            input={
                "prompt": prompt,
                "width": 1344,
                "height": 768,
                "num_outputs": 1
            }
        )
        
        image_url = output[0] if output else None
        
        local_path = None
        if image_url and output_path:
            import requests
            response = requests.get(image_url)
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            with open(output_path, 'wb') as f:
                f.write(response.content)
            local_path = output_path
        
        return {
            "success": True,
            "image_url": image_url,
            "local_path": local_path
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}
```

---

## 6. 工作流设计

### 6.1 主工作流 (workflows/main_workflow.py)

```python
"""
主工作流定义
使用 LangGraph 构建支持多轮交互的工作流
"""
from typing import Literal
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt, Command

from schemas.state import NovelToAnimeState, WorkflowPhase
from agents.analysis import (
    input_agent, chapter_agent, character_agent, narrative_agent
)
from agents.screenplay import script_agent, dialogue_agent, pacing_agent
from agents.visual import storyboard_agent, character_design_agent


def create_main_workflow():
    """
    创建主工作流
    
    工作流结构:
    START → input → analysis → [review_1] → screenplay → [review_2] → visual → [review_3] → END
    """
    
    workflow = StateGraph(NovelToAnimeState)
    
    # ========== 添加节点 ==========
    
    # 输入处理
    workflow.add_node("process_input", process_input_node)
    
    # 阶段一：分析
    workflow.add_node("analyze_chapters", analyze_chapters_node)
    workflow.add_node("extract_characters", extract_characters_node)
    workflow.add_node("analyze_narrative", analyze_narrative_node)
    workflow.add_node("review_analysis", review_analysis_node)
    
    # 阶段二：剧本
    workflow.add_node("write_screenplay", write_screenplay_node)
    workflow.add_node("optimize_dialogue", optimize_dialogue_node)
    workflow.add_node("review_screenplay", review_screenplay_node)
    
    # 阶段三：视觉
    workflow.add_node("create_storyboard", create_storyboard_node)
    workflow.add_node("generate_designs", generate_designs_node)
    workflow.add_node("final_review", final_review_node)
    
    # ========== 定义边 ==========
    
    # 输入 → 分析
    workflow.add_edge(START, "process_input")
    workflow.add_edge("process_input", "analyze_chapters")
    workflow.add_edge("analyze_chapters", "extract_characters")
    workflow.add_edge("extract_characters", "analyze_narrative")
    workflow.add_edge("analyze_narrative", "review_analysis")
    
    # 分析审核后的条件路由
    workflow.add_conditional_edges(
        "review_analysis",
        route_after_analysis,
        {
            "revise": "analyze_chapters",
            "continue": "write_screenplay"
        }
    )
    
    # 剧本流程
    workflow.add_edge("write_screenplay", "optimize_dialogue")
    workflow.add_edge("optimize_dialogue", "review_screenplay")
    
    workflow.add_conditional_edges(
        "review_screenplay",
        route_after_screenplay,
        {
            "revise": "write_screenplay",
            "continue": "create_storyboard"
        }
    )
    
    # 视觉流程
    workflow.add_edge("create_storyboard", "generate_designs")
    workflow.add_edge("generate_designs", "final_review")
    
    workflow.add_conditional_edges(
        "final_review",
        route_after_final,
        {
            "revise": "write_screenplay",
            "complete": END
        }
    )
    
    # ========== 编译（带检查点） ==========
    checkpointer = MemorySaver()
    
    return workflow.compile(checkpointer=checkpointer)


# ========== 节点实现 ==========

def process_input_node(state: NovelToAnimeState) -> dict:
    """处理输入"""
    from tools.input_tools import process_novel_input
    
    result = process_novel_input.invoke({
        "input_source": state["input_source"]
    })
    
    if not result["success"]:
        return {
            "errors": [result.get("error", "输入处理失败")],
            "current_phase": WorkflowPhase.INPUT.value
        }
    
    return {
        "novel_content": result["content"],
        "input_type": result["input_type"],
        "input_metadata": result.get("metadata", {}),
        "current_phase": WorkflowPhase.ANALYSIS.value,
        "messages": [{"role": "system", "content": f"已加载小说内容，共 {result['total_chars']} 字"}]
    }


def analyze_chapters_node(state: NovelToAnimeState) -> dict:
    """章节分析"""
    from tools.chapter_tools import analyze_chapter_patterns, split_novel_into_chapters
    
    content = state["novel_content"]
    output_dir = state.get("output_dir", "./output/chapters")
    
    result = split_novel_into_chapters.invoke({
        "content": content,
        "output_dir": output_dir
    })
    
    return {
        "chapters": result.get("chapters", []),
        "messages": [{"role": "system", "content": f"已切割 {result.get('total_chapters', 0)} 个章节"}]
    }


def extract_characters_node(state: NovelToAnimeState) -> dict:
    """人物提取"""
    # 这里调用人物提取Agent
    # 简化示例，实际应使用专门的Agent
    
    characters = []  # 从分析中提取
    
    return {
        "characters": characters,
        "messages": [{"role": "system", "content": f"已提取 {len(characters)} 个角色"}]
    }


def analyze_narrative_node(state: NovelToAnimeState) -> dict:
    """叙事结构分析（合并情节分析+故事线分析）"""
    narrative_structure = {
        # 情节分析部分
        "acts": [],
        "conflicts": [],
        "plot_points": [],
        "climax": None,
        "resolution": None,
        # 故事线分析部分
        "main_storyline": None,
        "sub_storylines": [],
        "character_arcs": [],
        "timeline": [],
        "pov_structure": "single"  # single/multiple
    }
    
    return {
        "narrative_structure": narrative_structure,
        "messages": [{"role": "system", "content": "叙事结构分析完成（情节+故事线）"}]
    }


def review_analysis_node(state: NovelToAnimeState) -> dict:
    """
    分析结果审核 - 人工审核点
    使用 interrupt() 暂停等待用户输入
    """
    review_data = {
        "phase": "文本分析",
        "chapters_count": len(state.get("chapters", [])),
        "characters_count": len(state.get("characters", [])),
        "narrative_summary": state.get("narrative_structure", {})
    }
    
    # 🔴 关键：暂停并等待用户输入
    user_response = interrupt({
        "type": "analysis_review",
        "message": "📊 文本分析已完成，请审核：",
        "data": review_data,
        "options": ["approve", "revise"]
    })
    
    return {
        "user_feedback": user_response,
        "review_status": "reviewed",
        "review_history": state.get("review_history", []) + [{
            "phase": "analysis",
            "feedback": user_response
        }]
    }


def write_screenplay_node(state: NovelToAnimeState) -> dict:
    """编写剧本"""
    screenplay = []
    
    for chapter in state.get("chapters", []):
        # 每章转换为场景
        scenes = []  # 实际应由Agent生成
        screenplay.extend(scenes)
    
    return {
        "screenplay": screenplay,
        "current_phase": WorkflowPhase.SCREENPLAY.value,
        "messages": [{"role": "system", "content": f"已生成 {len(screenplay)} 个场景"}]
    }


def optimize_dialogue_node(state: NovelToAnimeState) -> dict:
    """优化对白"""
    dialogues = []
    
    return {
        "dialogues": dialogues,
        "messages": [{"role": "system", "content": "对白优化完成"}]
    }


def review_screenplay_node(state: NovelToAnimeState) -> dict:
    """剧本审核"""
    user_response = interrupt({
        "type": "screenplay_review",
        "message": "✍️ 剧本初稿已完成，请审核：",
        "data": {
            "scenes_count": len(state.get("screenplay", [])),
            "preview": state.get("screenplay", [])[:3]
        },
        "options": ["approve", "revise_dialogue", "revise_pacing", "revise_all"]
    })
    
    return {
        "user_feedback": user_response,
        "revision_count": state.get("revision_count", 0) + 1
    }


def create_storyboard_node(state: NovelToAnimeState) -> dict:
    """创建分镜"""
    storyboards = []
    
    return {
        "storyboards": storyboards,
        "current_phase": WorkflowPhase.VISUAL.value
    }


def generate_designs_node(state: NovelToAnimeState) -> dict:
    """生成设计图"""
    character_designs = []
    scene_renders = []
    
    return {
        "character_designs": character_designs,
        "scene_renders": scene_renders
    }


def final_review_node(state: NovelToAnimeState) -> dict:
    """最终审核"""
    user_response = interrupt({
        "type": "final_review",
        "message": "🎬 所有制作已完成，请进行最终审核：",
        "data": {
            "chapters": len(state.get("chapters", [])),
            "scenes": len(state.get("screenplay", [])),
            "storyboards": len(state.get("storyboards", [])),
            "designs": len(state.get("character_designs", []))
        },
        "options": ["approve", "revise"]
    })
    
    return {
        "user_feedback": user_response,
        "current_phase": WorkflowPhase.REVIEW.value
    }


# ========== 路由函数 ==========

def route_after_analysis(state: NovelToAnimeState) -> Literal["revise", "continue"]:
    """分析审核后的路由"""
    feedback = state.get("user_feedback", "")
    return "continue" if "approve" in feedback.lower() else "revise"


def route_after_screenplay(state: NovelToAnimeState) -> Literal["revise", "continue"]:
    """剧本审核后的路由"""
    feedback = state.get("user_feedback", "")
    return "continue" if "approve" in feedback.lower() else "revise"


def route_after_final(state: NovelToAnimeState) -> Literal["revise", "complete"]:
    """最终审核后的路由"""
    feedback = state.get("user_feedback", "")
    return "complete" if "approve" in feedback.lower() else "revise"
```

### 6.2 使用示例

```python
"""
使用示例
展示如何运行工作流并处理人工交互
"""
import asyncio
from langgraph.types import Command
from workflows.main_workflow import create_main_workflow


async def run_novel_to_anime(input_source: str, thread_id: str = "default"):
    """
    运行小说改编动漫工作流
    
    Args:
        input_source: 输入源（文件/文件夹/文本）
        thread_id: 会话ID，用于恢复中断的会话
    """
    # 创建工作流
    workflow = create_main_workflow()
    
    # 配置（thread_id 用于持久化和恢复）
    config = {"configurable": {"thread_id": thread_id}}
    
    # 初始输入
    initial_state = {
        "input_source": input_source,
        "output_dir": "./output",
        "messages": [],
        "errors": [],
        "warnings": [],
        "revision_count": 0
    }
    
    print("🚀 开始处理小说...")
    
    # 运行工作流
    result = await workflow.ainvoke(initial_state, config=config)
    
    # 处理中断（人工审核点）
    while "__interrupt__" in result:
        interrupt_info = result["__interrupt__"][0]
        
        print("\n" + "=" * 50)
        print(f"⏸️  {interrupt_info.value['message']}")
        print("=" * 50)
        
        # 显示数据
        if "data" in interrupt_info.value:
            import json
            print("\n📋 当前数据:")
            print(json.dumps(interrupt_info.value["data"], ensure_ascii=False, indent=2))
        
        # 显示选项
        if "options" in interrupt_info.value:
            print("\n📝 可选操作:")
            for opt in interrupt_info.value["options"]:
                print(f"   - {opt}")
        
        # 获取用户输入
        user_input = input("\n请输入您的选择: ").strip()
        
        # 恢复执行
        result = await workflow.ainvoke(
            Command(resume=user_input),
            config=config
        )
    
    print("\n" + "=" * 50)
    print("✅ 处理完成!")
    print("=" * 50)
    
    return result


async def resume_session(thread_id: str, user_input: str):
    """
    恢复已中断的会话
    
    用于从之前中断的位置继续处理
    """
    workflow = create_main_workflow()
    config = {"configurable": {"thread_id": thread_id}}
    
    result = await workflow.ainvoke(
        Command(resume=user_input),
        config=config
    )
    
    return result


# ========== 命令行入口 ==========

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("用法: python main.py <小说文件或文件夹>")
        print("示例:")
        print("  python main.py novel.txt")
        print("  python main.py ./chapters/")
        print("  python main.py 'chapter1.txt, chapter2.txt'")
        sys.exit(1)
    
    input_source = sys.argv[1]
    thread_id = sys.argv[2] if len(sys.argv) > 2 else "session_001"
    
    asyncio.run(run_novel_to_anime(input_source, thread_id))
```

---

## 7. 人机交互

### 7.1 交互模式

系统支持三种人机交互模式：

#### 模式1: 同步交互（命令行）

```python
# 用户在命令行直接输入
user_input = input("请输入您的选择: ")
result = await workflow.ainvoke(Command(resume=user_input), config)
```

#### 模式2: 异步交互（API）

```python
# 保存会话状态，稍后恢复
# 第一次调用，遇到中断后返回
result = await workflow.ainvoke(initial_state, config)
# 返回 interrupt 信息给前端

# 用户通过API提交反馈
# 后端恢复执行
result = await workflow.ainvoke(Command(resume=user_feedback), config)
```

#### 模式3: 工具级审批

```python
from deepagents import create_deep_agent

agent = create_deep_agent(
    model=model,
    tools=[merge_chapters, split_chapter, write_file],
    checkpointer=MemorySaver(),
    interrupt_on={
        "merge_chapters": True,    # 合并操作需要审批
        "split_chapter": True,     # 拆分操作需要审批
        "write_file": True         # 写文件需要审批
    }
)
```

### 7.2 审核点设计

```
┌─────────────────────────────────────────────────────────────────┐
│                        审核点设计原则                            │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  1. 阶段完成后审核                                               │
│     • 分析完成 → 审核分析结果                                    │
│     • 剧本完成 → 审核剧本内容                                    │
│     • 视觉完成 → 审核设计成果                                    │
│                                                                 │
│  2. 关键操作前审核                                               │
│     • 合并章节前                                                 │
│     • 删除内容前                                                 │
│     • 生成图像前（消耗API额度）                                  │
│                                                                 │
│  3. 审核选项设计                                                 │
│     • approve - 确认继续                                         │
│     • revise - 返回修改                                          │
│     • edit - 直接编辑数据                                        │
│     • reject - 拒绝并提供反馈                                    │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 7.3 反馈处理

```python
def process_user_feedback(state: NovelToAnimeState, feedback: str) -> dict:
    """
    处理用户反馈
    
    支持的反馈格式:
    - "approve" - 直接通过
    - "revise: 具体修改意见" - 返回修改并附带意见
    - "edit: {json数据}" - 直接编辑数据
    """
    
    if feedback.lower().startswith("approve"):
        return {"user_feedback": "approve", "should_continue": True}
    
    elif feedback.lower().startswith("revise:"):
        revision_notes = feedback[7:].strip()
        return {
            "user_feedback": "revise",
            "revision_notes": revision_notes,
            "should_continue": False
        }
    
    elif feedback.lower().startswith("edit:"):
        import json
        try:
            edit_data = json.loads(feedback[5:].strip())
            return {
                "user_feedback": "edit",
                "edit_data": edit_data,
                "should_continue": True
            }
        except json.JSONDecodeError:
            return {"error": "无效的JSON格式"}
    
    else:
        return {"user_feedback": feedback, "should_continue": False}
```

---

## 8. 数据模型

### 8.1 章节模型 (schemas/chapter.py)

```python
from pydantic import BaseModel, Field
from typing import List, Optional


class Chapter(BaseModel):
    """章节数据模型"""
    index: int = Field(..., description="章节序号")
    title: str = Field(..., description="章节标题")
    content: str = Field(..., description="章节内容")
    char_count: int = Field(..., description="字符数")
    
    # 分析结果
    summary: Optional[str] = Field(None, description="章节摘要")
    characters_mentioned: List[str] = Field(default_factory=list, description="出场角色")
    locations: List[str] = Field(default_factory=list, description="场景地点")
    key_events: List[str] = Field(default_factory=list, description="关键事件")
    
    # 元数据
    source_file: Optional[str] = Field(None, description="来源文件")
    start_position: Optional[int] = Field(None, description="在原文中的起始位置")
    end_position: Optional[int] = Field(None, description="在原文中的结束位置")


class ChapterAnalysis(BaseModel):
    """章节分析结果"""
    total_chapters: int
    chapters: List[Chapter]
    patterns_found: List[str]
    avg_char_count: int
    issues: List[str] = Field(default_factory=list)
```

### 8.2 角色模型 (schemas/character.py)

```python
from pydantic import BaseModel, Field
from typing import List, Optional


class Relationship(BaseModel):
    """人物关系"""
    target: str = Field(..., description="关系对象")
    relation_type: str = Field(..., description="关系类型")
    description: Optional[str] = Field(None, description="关系描述")


class Character(BaseModel):
    """角色数据模型"""
    name: str = Field(..., description="角色名称")
    aliases: List[str] = Field(default_factory=list, description="别名/称呼")
    
    # 基本信息
    gender: Optional[str] = Field(None, description="性别")
    age: Optional[str] = Field(None, description="年龄")
    occupation: Optional[str] = Field(None, description="职业/身份")
    
    # 外貌描述
    appearance: Optional[str] = Field(None, description="外貌描述")
    distinctive_features: List[str] = Field(default_factory=list, description="显著特征")
    
    # 性格特点
    personality: Optional[str] = Field(None, description="性格描述")
    traits: List[str] = Field(default_factory=list, description="性格标签")
    
    # 人物关系
    relationships: List[Relationship] = Field(default_factory=list)
    
    # 出场信息
    first_appearance: Optional[int] = Field(None, description="首次出场章节")
    importance: str = Field("secondary", description="重要程度: main/secondary/minor")
    
    # 关键台词
    key_dialogues: List[str] = Field(default_factory=list, description="代表性台词")
    
    # 设计相关
    design_prompt: Optional[str] = Field(None, description="角色设计提示词")
    design_image_path: Optional[str] = Field(None, description="设计图路径")
```

### 8.3 剧本模型 (schemas/screenplay.py)

```python
from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum


class SceneType(Enum):
    INT = "INT"  # 室内
    EXT = "EXT"  # 室外


class DialogueLine(BaseModel):
    """对白行"""
    character: str = Field(..., description="角色名")
    parenthetical: Optional[str] = Field(None, description="表演指示")
    line: str = Field(..., description="对白内容")
    emotion: Optional[str] = Field(None, description="情感标签")


class Scene(BaseModel):
    """场景"""
    scene_number: int = Field(..., description="场景号")
    scene_type: SceneType = Field(..., description="场景类型")
    location: str = Field(..., description="地点")
    time: str = Field(..., description="时间")
    
    # 内容
    description: str = Field(..., description="场景描述")
    action: List[str] = Field(default_factory=list, description="动作描述")
    dialogues: List[DialogueLine] = Field(default_factory=list, description="对白")
    
    # 技术指示
    camera_notes: Optional[str] = Field(None, description="镜头备注")
    sound_notes: Optional[str] = Field(None, description="音效备注")
    music_notes: Optional[str] = Field(None, description="配乐备注")
    
    # 元数据
    source_chapter: Optional[int] = Field(None, description="来源章节")
    estimated_duration: Optional[float] = Field(None, description="预估时长(分钟)")


class Episode(BaseModel):
    """单集"""
    episode_number: int
    title: str
    scenes: List[Scene]
    total_duration: float  # 分钟
    summary: str


class Screenplay(BaseModel):
    """完整剧本"""
    title: str
    episodes: List[Episode]
    total_scenes: int
    total_duration: float
```

### 8.4 分镜模型 (schemas/storyboard.py)

```python
from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum


class ShotType(Enum):
    """镜头类型"""
    EXTREME_CLOSE_UP = "ECU"  # 大特写
    CLOSE_UP = "CU"          # 特写
    MEDIUM_CLOSE_UP = "MCU"  # 中近景
    MEDIUM_SHOT = "MS"       # 中景
    MEDIUM_LONG_SHOT = "MLS" # 中远景
    LONG_SHOT = "LS"         # 远景
    EXTREME_LONG_SHOT = "ELS" # 大远景


class CameraMovement(Enum):
    """镜头运动"""
    STATIC = "静止"
    PAN = "摇"
    TILT = "俯仰"
    DOLLY = "推拉"
    TRACK = "跟"
    CRANE = "升降"
    ZOOM = "变焦"


class StoryboardFrame(BaseModel):
    """分镜帧"""
    frame_number: int = Field(..., description="帧号")
    scene_number: int = Field(..., description="所属场景号")
    
    # 画面描述
    shot_type: ShotType = Field(..., description="景别")
    camera_movement: CameraMovement = Field(CameraMovement.STATIC, description="镜头运动")
    camera_angle: Optional[str] = Field(None, description="机位角度")
    
    # 内容
    visual_description: str = Field(..., description="画面描述")
    characters_in_frame: List[str] = Field(default_factory=list, description="画面中的角色")
    action_description: Optional[str] = Field(None, description="动作描述")
    
    # 声音
    dialogue: Optional[str] = Field(None, description="对白")
    sound_effects: Optional[str] = Field(None, description="音效")
    music: Optional[str] = Field(None, description="配乐")
    
    # 时间
    duration: float = Field(..., description="时长(秒)")
    
    # 生成的图像
    image_path: Optional[str] = Field(None, description="分镜图路径")
    image_prompt: Optional[str] = Field(None, description="图像生成提示词")


class Storyboard(BaseModel):
    """分镜脚本"""
    episode_number: int
    scene_number: int
    frames: List[StoryboardFrame]
    total_duration: float
```

---

## 9. 最佳实践

### 9.1 Agent 设计原则

```
┌─────────────────────────────────────────────────────────────────┐
│                     Agent 设计原则                               │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  1. 单一职责                                                     │
│     • 每个Agent专注于一个特定任务                                │
│     • 避免创建"万能"Agent                                       │
│     • 通过组合实现复杂功能                                       │
│                                                                 │
│  2. 明确的输入输出                                               │
│     • 使用 TypedDict 定义状态                                    │
│     • 工具返回结构化数据                                         │
│     • 避免模糊的字符串传递                                       │
│                                                                 │
│  3. 可测试性                                                     │
│     • 工具函数可独立测试                                         │
│     • Agent 行为可预测                                           │
│     • 提供 mock 数据用于测试                                     │
│                                                                 │
│  4. 错误处理                                                     │
│     • 工具返回 success/error 状态                                │
│     • Agent 能够处理工具失败                                     │
│     • 提供有意义的错误信息                                       │
│                                                                 │
│  5. 上下文管理                                                   │
│     • 使用 subagents 隔离上下文                                  │
│     • 避免上下文窗口溢出                                         │
│     • 关键信息持久化到文件                                       │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 9.2 提示词工程

```yaml
# config/prompts/analysis_prompts.yaml

chapter_agent:
  system_prompt: |
    你是专业的小说章节分析师。
    
    ## 任务
    分析小说文本结构，识别章节边界，进行智能切割。
    
    ## 工具使用
    1. 使用 analyze_chapter_patterns 分析章节模式
    2. 使用 split_novel_into_chapters 执行切割
    3. 使用 list_chapter_files 验证结果
    
    ## 输出要求
    - 章节标题清晰
    - 内容完整不截断
    - 编号连续无遗漏
    
    ## 注意事项
    - 前言、目录、大纲等非正文内容单独处理
    - 章节字数应相对均衡
    - 保留原文格式

character_agent:
  system_prompt: |
    你是专业的角色分析师。
    
    ## 任务
    从小说中提取所有角色信息，建立完整的人物档案。
    
    ## 提取内容
    1. 角色名称和别名
    2. 外貌描述（详细）
    3. 性格特点
    4. 人物关系网络
    5. 代表性台词
    6. 出场章节
    
    ## 输出格式
    每个角色输出为结构化JSON，包含上述所有字段。
    
    ## 重要性判断
    - main: 主角，贯穿全文
    - secondary: 重要配角，多次出场
    - minor: 次要角色，偶尔出场
```

### 9.3 性能优化

```python
# 1. 并行处理多个章节
from langgraph.constants import Send

def orchestrate_chapters(state):
    """并行处理多个章节"""
    return [
        Send("process_chapter", {"chapter": ch, "index": i})
        for i, ch in enumerate(state["chapters"])
    ]

# 2. 流式输出
async def stream_workflow(workflow, input_state, config):
    """流式输出工作流结果"""
    async for event in workflow.astream(input_state, config):
        if "messages" in event:
            yield event["messages"][-1]

# 3. 缓存中间结果
from functools import lru_cache

@lru_cache(maxsize=100)
def cached_analysis(content_hash: str):
    """缓存分析结果"""
    # ...

# 4. 批量图像生成
async def batch_generate_images(prompts: List[str]):
    """批量生成图像"""
    import asyncio
    tasks = [generate_single_image(p) for p in prompts]
    return await asyncio.gather(*tasks)
```

### 9.4 调试技巧

```python
# 1. 启用详细日志
import logging
logging.basicConfig(level=logging.DEBUG)

# 2. 使用 LangSmith 追踪
import os
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_API_KEY"] = "your-api-key"

# 3. 检查状态
def debug_node(state):
    """调试节点"""
    import json
    print("Current State:")
    print(json.dumps(state, indent=2, ensure_ascii=False, default=str))
    return {}

# 4. 可视化工作流
from IPython.display import Image, display

workflow = create_main_workflow()
display(Image(workflow.get_graph().draw_mermaid_png()))
```

---

## 10. 部署指南

### 10.1 本地开发

```bash
# 1. 克隆项目
git clone <repo-url>
cd novel_to_anime

# 2. 创建环境
python -m venv venv
source venv/bin/activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置环境变量
cp .env.example .env
# 编辑 .env 填入 API Keys

# 5. 运行
python main.py novel.txt
```

### 10.2 Docker 部署

```dockerfile
# Dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONUNBUFFERED=1

CMD ["python", "server.py"]
```

```yaml
# docker-compose.yml
version: '3.8'

services:
  app:
    build: .
    ports:
      - "8000:8000"
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - REPLICATE_API_TOKEN=${REPLICATE_API_TOKEN}
    volumes:
      - ./output:/app/output
```

### 10.3 LangGraph Cloud 部署

```json
// langgraph.json
{
  "dependencies": ["."],
  "graphs": {
    "novel_to_anime": "./workflows/main_workflow.py:create_main_workflow"
  },
  "env": ".env"
}
```

```bash
# 部署到 LangGraph Cloud
langgraph build
langgraph deploy
```

### 10.4 API 服务

```python
# server.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from workflows.main_workflow import create_main_workflow
from langgraph.types import Command
import uuid

app = FastAPI(title="Novel to Anime API")
workflow = create_main_workflow()

# 存储会话
sessions = {}


class StartRequest(BaseModel):
    input_source: str
    thread_id: str = None


class ResumeRequest(BaseModel):
    thread_id: str
    user_input: str


@app.post("/start")
async def start_processing(request: StartRequest):
    """开始处理"""
    thread_id = request.thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    
    initial_state = {
        "input_source": request.input_source,
        "messages": [],
        "errors": []
    }
    
    result = await workflow.ainvoke(initial_state, config)
    
    return {
        "thread_id": thread_id,
        "status": "interrupted" if "__interrupt__" in result else "completed",
        "interrupt": result.get("__interrupt__", [{}])[0].value if "__interrupt__" in result else None,
        "result": result if "__interrupt__" not in result else None
    }


@app.post("/resume")
async def resume_processing(request: ResumeRequest):
    """恢复处理"""
    config = {"configurable": {"thread_id": request.thread_id}}
    
    result = await workflow.ainvoke(
        Command(resume=request.user_input),
        config
    )
    
    return {
        "thread_id": request.thread_id,
        "status": "interrupted" if "__interrupt__" in result else "completed",
        "interrupt": result.get("__interrupt__", [{}])[0].value if "__interrupt__" in result else None,
        "result": result if "__interrupt__" not in result else None
    }


@app.get("/status/{thread_id}")
async def get_status(thread_id: str):
    """获取处理状态"""
    config = {"configurable": {"thread_id": thread_id}}
    state = await workflow.aget_state(config)
    return {"thread_id": thread_id, "state": state.values}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

---

## 附录

### A. 常见问题

**Q: 如何处理超长小说？**
A: 使用流式处理，分批加载章节，利用 subagents 隔离上下文。

**Q: 如何自定义章节切割规则？**
A: 修改 `analyze_chapter_patterns` 中的正则表达式，或添加自定义模式。

**Q: 图像生成失败怎么办？**
A: 检查 Replicate API 额度，优化提示词，添加重试机制。

**Q: 如何恢复中断的会话？**
A: 使用相同的 `thread_id` 调用 `Command(resume=...)` 恢复。

### B. 参考资源

- [LangGraph 文档](https://docs.langchain.com/oss/python/langgraph/overview)
- [DeepAgents 指南](https://docs.langchain.com/oss/python/deepagents/overview)
- [Replicate API](https://replicate.com/docs)
- [LangSmith 监控](https://docs.langchain.com/langsmith)

### C. 更新日志

| 版本 | 日期 | 更新内容 |
|------|------|---------|
| 1.0.0 | 2024-12 | 初始版本 |

---

*本文档由 AI 辅助生成，持续更新中*

