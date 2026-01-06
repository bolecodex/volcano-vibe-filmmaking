# -*- coding: utf-8 -*-
"""
🎬 场景与分镜头提取 Agent

从小说内容中提取场景和分镜头，并生成绘画提示词。

使用 create_deep_agent 实现复杂多步骤任务。

主要组件:
- create_scene_shot_agent: 创建 Deep Agent
- SceneShotExtractor: 核心提取器
- 数据模型: 场景、分镜、角色关联等

使用示例:

    from agents.scene_shot_extractor_agent import create_scene_shot_agent
    
    # 创建 Deep Agent
    agent = create_scene_shot_agent(project_id="your-project-uuid")
    
    # 执行提取任务
    result = agent.invoke({
        "messages": [{"role": "user", "content": "提取文件 novel.md 的场景和分镜"}]
    })
    
    # 获取回复
    if "messages" in result:
        print(result["messages"][-1].content)
    
    # 也可以不指定项目，手动设置配置
    agent = create_scene_shot_agent()
    result = agent.invoke({
        "messages": [{"role": "user", "content": '''
            1. 加载文件 novel.md
            2. 设置风格为动漫风格
            3. 执行场景提取
            4. 显示结果摘要
        '''}]
    })
"""

# Agent - Deep Agent 创建函数
from agents.scene_shot_extractor_agent.agent import (
    create_scene_shot_agent,
    SCENE_SHOT_TOOLS,
    AGENT_SYSTEM_PROMPT,
)

# 上下文管理（用于工具间共享状态）
from agents.scene_shot_extractor_agent.agent import (
    ExtractorContext,
    get_context,
    init_context,
)

# 单独工具（可用于自定义 Agent）
from agents.scene_shot_extractor_agent.agent import (
    load_novel_content,
    load_novel_file,
    load_project_config,
    set_extraction_style,
    set_characters,
    extract_scenes_batch,
    extract_scenes_stepwise,
    save_extraction_results,
    get_extraction_summary,
    get_extraction_json,
)

# 流式输出函数
from agents.scene_shot_extractor_agent.agent import (
    run_agent_stream,
    run_agent,
    extract_scenes_stream,
    extract_scenes_from_file_stream,
)

# 便捷函数（非流式）
from agents.scene_shot_extractor_agent.agent import (
    extract_scenes,
    extract_scenes_from_file,
)

# Extractor
from agents.scene_shot_extractor_agent.extractor import SceneShotExtractor

# Models - 输入
from agents.scene_shot_extractor_agent.models import (
    # 输入数据结构
    CharacterInfo,
    StyleAnchorInfo,
    ProjectMetaInfo,
    PropInfo,
    ExtractionOptions,
    
    # 输出数据结构
    SceneSegment,
    ExtractedScene,
    ExtractedShot,
    ShotCharacterInfo,
    ShotPropInfo,
    ExtractionMetadata,
    SceneExtractionResult,
    ExtractionState,
    
    # 枚举类型
    TimeOfDay,
    ShotType,
    CameraAngle,
    CameraMovement,
    DialogueType,
    TransitionType,
)

# Prompts
from agents.scene_shot_extractor_agent.prompts import (
    SYSTEM_PROMPT,
    SCENE_SPLIT_PROMPT,
    SCENE_ANALYSIS_PROMPT,
    SHOT_GENERATION_PROMPT,
    SCENE_PROMPT_GENERATION,
    SHOT_PROMPT_GENERATION,
    BATCH_SCENE_SHOT_EXTRACTION_PROMPT,
    get_style_info,
)


__all__ = [
    # Deep Agent 创建
    "create_scene_shot_agent",
    "SCENE_SHOT_TOOLS",
    "AGENT_SYSTEM_PROMPT",
    
    # 上下文管理
    "ExtractorContext",
    "get_context",
    "init_context",
    
    # 单独工具
    "load_novel_content",
    "load_novel_file",
    "load_project_config",
    "set_extraction_style",
    "set_characters",
    "extract_scenes_batch",
    "extract_scenes_stepwise",
    "save_extraction_results",
    "get_extraction_summary",
    "get_extraction_json",
    
    # 流式输出函数
    "run_agent_stream",
    "run_agent",
    "extract_scenes_stream",
    "extract_scenes_from_file_stream",
    
    # 便捷函数（非流式）
    "extract_scenes",
    "extract_scenes_from_file",
    
    # Extractor
    "SceneShotExtractor",
    
    # 输入数据结构
    "CharacterInfo",
    "StyleAnchorInfo",
    "ProjectMetaInfo",
    "PropInfo",
    "ExtractionOptions",
    
    # 输出数据结构
    "SceneSegment",
    "ExtractedScene",
    "ExtractedShot",
    "ShotCharacterInfo",
    "ShotPropInfo",
    "ExtractionMetadata",
    "SceneExtractionResult",
    "ExtractionState",
    
    # 枚举类型
    "TimeOfDay",
    "ShotType",
    "CameraAngle",
    "CameraMovement",
    "DialogueType",
    "TransitionType",
    
    # Prompts
    "SYSTEM_PROMPT",
    "SCENE_SPLIT_PROMPT",
    "SCENE_ANALYSIS_PROMPT",
    "SHOT_GENERATION_PROMPT",
    "SCENE_PROMPT_GENERATION",
    "SHOT_PROMPT_GENERATION",
    "BATCH_SCENE_SHOT_EXTRACTION_PROMPT",
    "get_style_info",
]
