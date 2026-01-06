# -*- coding: utf-8 -*-
"""
🎭 EntityExtractorAgent - 实体提取 Agent

从小说内容中提取角色和道具，并根据风格设定生成绘图提示词。

使用示例:
    from agents.entity_extractor_agent import EntityExtractorAgent
    
    agent = EntityExtractorAgent(project_id="your-project-uuid")
    result = agent.extract_from_file("novel.md")
    
    # 查看结果
    print(f"角色: {len(result['characters'])} 个")
    print(f"道具: {len(result['items'])} 个")

流式提取示例:
    from agents.entity_extractor_agent import stream_extract_entities
    
    # 流式输出 token
    for chunk in stream_extract_entities(content=novel_text):
        if chunk["mode"] == "token":
            print(chunk["content"], end="", flush=True)
        elif chunk["mode"] == "complete":
            result = chunk["result"]
            print(f"\\n提取完成: {result['characters_count']} 角色")
"""

from agents.entity_extractor_agent.agent import (
    EntityExtractorAgent,
    extract_entities,
    stream_extract_entities,
)
from agents.entity_extractor_agent.models import (
    ExtractedCharacter,
    ExtractedItem,
    EntityRelationship,
    ExtractionResult,
)

__all__ = [
    'EntityExtractorAgent',
    'extract_entities',
    'stream_extract_entities',
    'ExtractedCharacter',
    'ExtractedItem',
    'EntityRelationship',
    'ExtractionResult',
]

