"""
🎭 CharacterExtractionAgent 模块

小说章节角色信息提取与绘画提示词生成专家

功能：
1. 从小说章节中精准识别并提取角色信息
2. 生成结构化JSON数据
3. 为每个角色生成专业的AI绘画提示词

工作流程：
    步骤1：模式A - 角色信息提取 → 输出JSON
    步骤2：模式B - 绘画提示词生成 → 输出格式化提示词

模块结构：
    - prompts.py   Agent提示词定义
    - agent.py     主 Agent 类
"""

from .agent import CharacterExtractionAgent
from .prompts import AGENT_SYSTEM_PROMPT

__all__ = [
    "CharacterExtractionAgent",
    "AGENT_SYSTEM_PROMPT",
]
