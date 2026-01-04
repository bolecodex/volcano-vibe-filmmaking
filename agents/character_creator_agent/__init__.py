# -*- coding: utf-8 -*-
"""
🎭 CharacterCreatorAgent - 角色创建 Agent

功能:
- 根据用户自然语言指令创建和管理角色
- 查询现有角色库
- 自动检查角色信息完整性（名字、风格、职业、服装等）
- 生成模板供用户选择
- 生成完整角色描述
- 保存角色到数据库
- 🆕 生成角色形象图片（头像、全身照）

输入:
- 用户自然语言指令（如"帮我创建一个女剑客"）

输出:
- 角色信息
- 绘画提示词
- 保存到数据库
- 🆕 角色图片（头像/全身照）

使用示例:
    from agents.character_creator_agent import CharacterCreatorAgent
    
    # 方式1: 使用 Agent 类
    agent = CharacterCreatorAgent()
    response = agent.chat("帮我创建一个女剑客")
    print(response)
    
    # 方式2: 使用工厂函数（兼容旧版本）
    from agents.character_creator_agent import create_character_creator_agent
    agent, checkpointer = create_character_creator_agent()
    
    # 方式3: 使用便捷函数
    from agents.character_creator_agent import run_agent, run_agent_stream
    response = run_agent("查看角色库")
    
    # 方式4: 生成角色图片
    response = agent.chat("给ID为42的角色生成头像")
"""

from .agent import (
    CharacterCreatorAgent,
    create_character_creator_agent,
    run_agent,
    run_agent_stream,
)

from .tools import (
    CHARACTER_TOOLS,
    query_characters,
    get_character_detail,
    count_characters,
    get_style_templates,
    get_occupation_templates,
    get_personality_templates,
    get_all_templates,
    generate_character_description,
    save_character,
    update_character,
    delete_character,
    # 绘图工具
    generate_character_portrait,
    generate_character_full_body,
    regenerate_character_image,
    get_character_image_status,
    preview_character_prompt,
)

from .image_tools import CHARACTER_IMAGE_TOOLS

from .templates import (
    STYLE_TEMPLATES,
    OCCUPATION_TEMPLATES,
    GENDER_TEMPLATES,
    AGE_GROUP_TEMPLATES,
    PERSONALITY_TEMPLATES,
    GENDER_MAP,
    AGE_MAP,
    STYLE_MAP,
    format_style_templates,
    format_occupation_templates,
    format_personality_templates,
    format_all_templates,
)

from .prompts import SYSTEM_PROMPT

__all__ = [
    # Agent
    "CharacterCreatorAgent",
    "create_character_creator_agent",
    "run_agent",
    "run_agent_stream",
    # Tools
    "CHARACTER_TOOLS",
    "query_characters",
    "get_character_detail",
    "count_characters",
    "get_style_templates",
    "get_occupation_templates",
    "get_personality_templates",
    "get_all_templates",
    "generate_character_description",
    "save_character",
    "update_character",
    "delete_character",
    # Image Tools
    "CHARACTER_IMAGE_TOOLS",
    "generate_character_portrait",
    "generate_character_full_body",
    "regenerate_character_image",
    "get_character_image_status",
    "preview_character_prompt",
    # Templates
    "STYLE_TEMPLATES",
    "OCCUPATION_TEMPLATES",
    "GENDER_TEMPLATES",
    "AGE_GROUP_TEMPLATES",
    "PERSONALITY_TEMPLATES",
    "GENDER_MAP",
    "AGE_MAP",
    "STYLE_MAP",
    "format_style_templates",
    "format_occupation_templates",
    "format_personality_templates",
    "format_all_templates",
    # Prompts
    "SYSTEM_PROMPT",
]

