"""
📖 小说章节分割 Agent (Chapter Splitter Agent)

使用 LangChain DeepAgent 实现的智能小说章节分割工具。

功能：
1. 支持多种输入格式（单txt、多txt、纯文本）
2. 自动识别输入类型
3. 使用正则表达式进行章节切割
4. Agent 智能审核切割结果（检查开头、字数等）
5. 自动修正不合理的切割（合并、拆分、重排序）
6. 输出整理总结

工作流程：
    输入识别 → 章节切割 → Agent审核 → 自动修正 → 保存输出 → 总结报告

模块结构：
    - models.py    数据模型定义 (已迁移至 core/domain/chapter.py)
    - splitter.py  章节切割核心逻辑
    - tools.py     Agent 工具定义
    - agent.py     主 Agent 类
    - cli.py       命令行入口

使用示例:
    from agents.splitter_agent import ChapterSplitterAgent, organize_novel
    
    # 方式1: 使用便捷函数
    result = organize_novel("./novel.txt", output_subdir="my_novel")
    
    # 方式2: 使用 Agent 类
    agent = ChapterSplitterAgent(output_dir="./data/chapters")
    result = agent.process_quick("./novel.txt")
"""

# 领域模型从 core.domain 导入
from core.domain import (
    InputType,
    ChapterStatus,
    ChapterInfo,
    SplitState,
)

from .splitter import ChapterSplitter

from .agent import ChapterSplitterAgent

from .cli import organize_novel, main

__all__ = [
    # 数据模型
    "InputType",
    "ChapterStatus", 
    "ChapterInfo",
    "SplitState",
    # 核心类
    "ChapterSplitter",
    "ChapterSplitterAgent",
    # 便捷函数
    "organize_novel",
    "main",
]
