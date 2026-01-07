"""
🎬 ScreenplayAgent - 小说剧本改编 Agent

输入项目 ID 和改编要求，从数据库读取小说原文，
改编为标准 Markdown 格式剧本并保存到 screenplay 字段。

使用示例:
    ```python
    from agents.screenplay_agent import convert_novel_to_screenplay
    
    # 改编剧本（非流式）
    result = convert_novel_to_screenplay(
        project_id="your-project-uuid",
        adaptation_requirements="按照电影剧本风格改编，突出悬疑氛围",
    )
    
    if result["success"]:
        print(result["screenplay"])
    else:
        print(f"错误: {result['error']}")
    ```
    
    ```python
    # 流式输出
    from agents.screenplay_agent import convert_content_to_screenplay_stream
    
    for chunk in convert_content_to_screenplay_stream("小说内容..."):
        print(chunk, end="", flush=True)
    ```
"""

from .agent import (
    # 便捷函数
    convert_novel_to_screenplay,
    get_project_screenplay,
    # 流式函数
    convert_novel_to_screenplay_stream,
    convert_content_to_screenplay_stream,
    # Agent 函数
    create_screenplay_agent,
    run_agent,
    run_agent_stream,
    get_screenplay_tools,
)

__all__ = [
    # 便捷函数
    "convert_novel_to_screenplay",
    "get_project_screenplay",
    # 流式函数
    "convert_novel_to_screenplay_stream",
    "convert_content_to_screenplay_stream",
    # Agent 函数
    "create_screenplay_agent",
    "run_agent",
    "run_agent_stream",
    "get_screenplay_tools",
]
