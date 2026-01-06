"""
🎨 StylePromptAgent - 小说风格提示词生成 Agent

根据输入的小说内容，分析并生成详细的美术风格提示词。
用于指导 AI 绘画、视频制作等视觉化工作。

使用 LangChain v1 的 create_agent 模式。

功能特性:
- 从数据库风格模版库匹配最佳风格
- 支持将结果保存到项目的 StyleAnchor 表
- 支持流式输出和多种 LLM 模型

使用示例:
    ```python
    from agents.style_prompt_agent import create_style_prompt_agent
    
    # 创建 Agent
    agent = create_style_prompt_agent()
    
    # 使用 Agent
    result = agent.invoke({
        "messages": [{"role": "user", "content": "分析这段小说的风格: ..."}]
    })
    
    # 获取回复
    last_message = result["messages"][-1]
    print(last_message.content)
    
    # 或使用便捷函数
    from agents.style_prompt_agent import analyze_novel_style
    result = analyze_novel_style("小说内容...", project_id="uuid", save_to_db=True)
    ```
"""

from .agent import (
    # Agent 创建函数
    create_style_prompt_agent,
    get_style_prompt_tools,
    
    # 流式输出函数
    run_agent_stream,
    run_agent,
    
    # 便捷函数
    analyze_novel_style,
    analyze_novel_style_from_file,
    analyze_novel_style_stream,
    
    # 上下文管理
    StylePromptContext,
    
    # 工具函数
    load_novel_content,
    load_novel_file,
    analyze_style_lite,
    match_style,
    run_style_matching,
    get_style_result,
    get_style_anchor_data,
    list_style_templates,
    save_style_to_database,
)

from .extractor import (
    StylePromptExtractor,
    StylePromptResult,
    StylePromptState,
    StyleLibrary,
)

from .tools import (
    create_db_tools,
    create_all_tools,
    get_style_template_by_id,
    get_project_style_anchor,
)

__all__ = [
    # Agent 创建函数
    "create_style_prompt_agent",
    "get_style_prompt_tools",
    
    # 流式输出函数
    "run_agent_stream",
    "run_agent",
    
    # 提取器和结果类
    "StylePromptExtractor",
    "StylePromptResult",
    "StylePromptState",
    
    # 风格库
    "StyleLibrary",
    
    # 便捷函数
    "analyze_novel_style",
    "analyze_novel_style_from_file",
    "analyze_novel_style_stream",
    
    # 上下文管理
    "StylePromptContext",
    
    # 工具创建函数
    "create_db_tools",
    "create_all_tools",
    "get_style_prompt_tools",
    
    # 单独导出的工具（可用于其他 Agent）
    "load_novel_content",
    "load_novel_file",
    "analyze_style_lite",
    "match_style",
    "run_style_matching",
    "get_style_result",
    "get_style_anchor_data",
    "list_style_templates",
    "save_style_to_database",
    "get_style_template_by_id",
    "get_project_style_anchor",
]
