"""
[QUEUE] ProjectSummaryAgent - 项目概要提取 Agent

功能:
- 从项目的 source_content 分析小说/剧本内容
- 提取项目基本信息（名称、描述）
- 提取元数据（题材、受众、基调、时代、世界观、概要、主题标签）
- 自动更新数据库中的 Project 和 ProjectMeta 表

输入:
- 项目ID（UUID）

输出:
- 项目信息（name, description）
- 元数据（genre, target_audience, tone, era, world_setting, synopsis, themes）

使用示例:
    from agents.project_summary_agent import ProjectSummaryAgent, extract_project_summary
    
    # 方式1: 使用 Agent 类
    agent = ProjectSummaryAgent()
    result = agent.run(project_id="xxx-xxx-xxx")
    print(result["formatted_output"])
    
    # 方式2: 使用便捷函数
    result = extract_project_summary(project_id="xxx-xxx-xxx")
    print(result["meta"]["genre"])
    
    # 方式3: 直接分析内容（不从数据库加载）
    from agents.project_summary_agent import analyze_novel_for_project
    result = analyze_novel_for_project(novel_content)
    print(result["project"]["name"])
    
    # 方式4: 流式输出
    from agents.project_summary_agent import extract_project_summary_stream
    for chunk in extract_project_summary_stream("xxx-xxx-xxx"):
        if chunk["mode"] == "token":
            print(chunk["content"], end="", flush=True)
"""

from .agent import (
    ProjectSummaryAgent,
    extract_project_summary,
    analyze_novel_for_project,
    extract_project_summary_stream,
)
from .extractor import ProjectSummaryExtractor, ProjectSummaryState

__all__ = [
    # Agent
    "ProjectSummaryAgent",
    "extract_project_summary",
    "extract_project_summary_stream",
    "analyze_novel_for_project",
    # Extractor
    "ProjectSummaryExtractor",
    "ProjectSummaryState",
]

