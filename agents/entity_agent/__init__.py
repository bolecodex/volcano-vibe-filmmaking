"""
📦 EntityAgent - 小说实体提取 Agent

功能:
- 从小说内容中提取角色（Character）和场景（Scene）
- 为每个实体生成 AI 绘画提示词
- 输出标准格式的 JSON

输入:
- 小说文本内容或文件路径
- 画风设定（可选，默认：写实）

输出:
- 角色列表（包含绘画提示词）
- 场景列表（包含绘画提示词）

使用示例:
    from agents.entity_agent import EntityAgent, extract_entities
    
    # 方式1: 使用 Agent 类
    agent = EntityAgent()
    result = agent.extract_from_file("novel.md")
    characters = agent.get_characters_json()
    scenes = agent.get_scenes_json()
    
    # 方式2: 使用便捷函数
    result = extract_entities(file_path="novel.md")
    print(result["characters_json"])
    print(result["scenes_json"])

输出格式参考:
    # 角色格式 (char.json)
    {
        "code": 200,
        "msg": "操作成功",
        "data": [
            {
                "elementId": "xxx",
                "elementType": "CHARACTER",
                "elementUrl": "",  # 图片链接，先留空
                "elementCtx": {
                    "name": "角色名",
                    "prompt": "绘画提示词",
                    "gender": "male/female",
                    "ageGroup": "young_adult",
                    ...
                }
            }
        ]
    }
    
    # 场景格式 (scece.json)
    {
        "code": 200,
        "msg": "操作成功",
        "data": [
            {
                "elementId": "xxx",
                "elementType": "SCENE",
                "elementUrl": "",  # 图片链接，先留空
                "elementCtx": {
                    "name": "场景名",
                    "prompt": "绘画提示词",
                    "style": "画风描述",
                    ...
                }
            }
        ]
    }
"""

from .agent import EntityAgent, extract_entities
from .extractor import EntityExtractor

# 领域模型从 core.domain 导入
from core.domain.entity import (
    EntityType,
    GenderType,
    AgeGroup,
    CharacterEntityType,
    CharacterImages,
    CharacterContext,
    CharacterEntity,
    SceneContext,
    SceneEntity,
    EntityExtractionResult,
    EntityState,
)

__all__ = [
    # Agent
    "EntityAgent",
    "extract_entities",
    "EntityExtractor",
    # 领域模型
    "EntityType",
    "GenderType",
    "AgeGroup",
    "CharacterEntityType",
    "CharacterImages",
    "CharacterContext",
    "CharacterEntity",
    "SceneContext",
    "SceneEntity",
    "EntityExtractionResult",
    "EntityState",
]

