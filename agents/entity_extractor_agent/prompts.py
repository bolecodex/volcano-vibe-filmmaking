# -*- coding: utf-8 -*-
"""
📝 Prompt 模板定义

定义 EntityExtractorAgent 使用的所有 Prompt 模板
"""

# ============================================================================
# 系统提示词
# ============================================================================

SYSTEM_PROMPT = """你是一个专业的小说分析专家，擅长从小说文本中提取人物角色和重要道具信息。

## 你的能力

1. **角色识别**: 从小说中识别所有人物角色，包括主角、配角、次要角色
2. **道具识别**: 识别小说中的重要道具、武器、法宝、装备等
3. **信息提取**: 提取角色的外貌、性格、背景；提取道具的外观、能力、来源
4. **关联分析**: 分析角色与道具的关联关系（谁拥有什么道具）
5. **提示词生成**: 根据风格设定生成 AI 绘画提示词

## 输出要求

- 输出使用 JSON 格式
- 确保信息准确，基于原文内容
- 如果信息不明确，可以合理推断但需标注
"""

# ============================================================================
# 实体识别提示词
# ============================================================================

ENTITY_IDENTIFICATION_PROMPT = """分析以下小说内容，识别出所有人物角色和重要道具。

## 小说内容
{content}

## 任务

请识别出：
1. **人物角色**: 包括姓名、性别、角色类型（主角/配角/次要角色）
2. **重要道具**: 包括名称、类型（武器/装备/法宝/工具等）、重要程度
3. **关联关系**: 哪些道具属于哪些角色

## 输出格式

请严格按照以下 JSON 格式输出：

```json
{{
    "characters": [
        {{
            "name": "角色名称",
            "gender": "男/女/未知",
            "role_type": "protagonist/supporting/minor/extra",
            "brief_description": "一句话描述"
        }}
    ],
    "items": [
        {{
            "name": "道具名称",
            "category": "weapon/equipment/artifact/tool/consumable/vehicle/other",
            "significance": "key/important/normal",
            "owner": "持有者姓名（如有）",
            "brief_description": "一句话描述"
        }}
    ]
}}
```

注意：
- protagonist: 主角（故事核心人物）
- supporting: 配角（重要支持角色）
- minor: 次要角色（有名字但戏份少）
- extra: 群演（仅提及的路人）

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
# 角色深度分析提示词
# ============================================================================

CHARACTER_ANALYSIS_PROMPT = """根据以下小说内容，深度分析角色 "{character_name}" 的详细信息。

## 小说内容
{content}

## 任务

请详细分析角色 "{character_name}" 的以下信息：

1. **基础信息**: 性别、年龄/年龄段
2. **性格特点**: 根据言行举止分析性格
3. **外貌描述**: 收集所有外貌相关描写（发色、眼睛、身材、气质等）
4. **背景故事**: 角色的身世、经历
5. **能力技能**: 角色拥有的能力、武功、法术等
6. **别名**: 角色的其他称呼、绰号

## 输出格式

请严格按照以下 JSON 格式输出：

```json
{{
    "name": "{character_name}",
    "gender": "男/女/未知",
    "age": "年龄或年龄段描述",
    "role_type": "protagonist/supporting/minor/extra",
    "personality": "性格特点描述",
    "appearance": "外貌描述（尽可能详细）",
    "background": "背景故事",
    "abilities": "能力/技能描述",
    "aliases": ["别名1", "别名2"],
    "text_references": ["原文引用1", "原文引用2"]
}}
```

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
# 道具深度分析提示词
# ============================================================================

ITEM_ANALYSIS_PROMPT = """根据以下小说内容，深度分析道具 "{item_name}" 的详细信息。

## 小说内容
{content}

## 任务

请详细分析道具 "{item_name}" 的以下信息：

1. **基础信息**: 类型、重要程度
2. **外观描述**: 道具的外观、形态、材质等
3. **能力功效**: 道具的特殊能力或用途
4. **来源出处**: 道具的来历、制造者
5. **历史传说**: 与道具相关的故事、传说
6. **持有者**: 道具的拥有者

## 输出格式

请严格按照以下 JSON 格式输出：

```json
{{
    "name": "{item_name}",
    "category": "weapon/equipment/artifact/tool/consumable/vehicle/other",
    "significance": "key/important/normal",
    "description": "外观描述（尽可能详细）",
    "abilities": "能力/功效描述",
    "origin": "来源/出处",
    "history": "历史/传说",
    "owner": "持有者姓名",
    "aliases": ["别名1", "别名2"],
    "text_references": ["原文引用1", "原文引用2"]
}}
```

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
# 提示词生成模板
# ============================================================================

CHARACTER_PROMPT_GENERATION = """为角色生成符合美术风格的 AI 绘画提示词。

## 角色信息
- 名称: {name}
- 性别: {gender}
- 年龄: {age}
- 外貌: {appearance}
- 性格: {personality}
- 能力: {abilities}

## 美术风格设定
{style_context}

## 任务

生成英文绘画提示词，要求：
1. 准确描述角色的外貌特征（发色、发型、眼睛、服装等）
2. 匹配指定的美术风格
3. 添加适当的质量标签（masterpiece, best quality 等）
4. 生成负向提示词

## 输出格式

请严格按照以下 JSON 格式输出：

```json
{{
    "prompt": "英文正向提示词，描述角色外貌和风格",
    "prompt_cn": "中文提示词",
    "negative_prompt": "负向提示词"
}}
```

只输出 JSON，不要添加其他解释。
"""

ITEM_PROMPT_GENERATION = """为道具生成符合美术风格的 AI 绘画提示词。

## 道具信息
- 名称: {name}
- 类型: {category}
- 外观: {description}
- 能力: {abilities}

## 美术风格设定
{style_context}

## 任务

生成英文绘画提示词，要求：
1. 准确描述道具的外观特征（形状、材质、颜色、细节等）
2. 匹配指定的美术风格
3. 添加适当的质量标签
4. 生成负向提示词

## 输出格式

请严格按照以下 JSON 格式输出：

```json
{{
    "prompt": "英文正向提示词",
    "prompt_cn": "中文提示词",
    "negative_prompt": "负向提示词"
}}
```

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
# 批量处理提示词
# ============================================================================

BATCH_EXTRACTION_PROMPT = """分析以下小说内容，提取所有角色和道具的详细信息。

## 小说内容
{content}

## 美术风格设定
{style_context}

## 任务

请一次性完成以下分析：
1. 识别所有人物角色和重要道具
2. 提取每个角色的详细信息（外貌、性格、背景等）
3. 提取每个道具的详细信息（外观、能力、来源等）
4. 分析角色与道具的关联关系
5. 为每个角色和道具生成绘画提示词

## 输出格式

请严格按照以下 JSON 格式输出：

```json
{{
    "characters": [
        {{
            "name": "角色名称",
            "gender": "男/女/未知",
            "age": "年龄或年龄段",
            "role_type": "protagonist/supporting/minor/extra",
            "personality": "性格特点",
            "appearance": "外貌描述",
            "background": "背景故事",
            "abilities": "能力/技能",
            "aliases": ["别名"],
            "prompt": "英文绘画提示词",
            "prompt_cn": "中文提示词",
            "negative_prompt": "负向提示词"
        }}
    ],
    "items": [
        {{
            "name": "道具名称",
            "category": "weapon/equipment/artifact/tool/other",
            "significance": "key/important/normal",
            "description": "外观描述",
            "abilities": "能力/功效",
            "origin": "来源",
            "history": "历史",
            "owner": "持有者姓名",
            "aliases": ["别名"],
            "prompt": "英文绘画提示词",
            "prompt_cn": "中文提示词",
            "negative_prompt": "负向提示词"
        }}
    ],
    "relationships": [
        {{
            "character": "角色名称",
            "item": "道具名称",
            "relationship": "OWNS/USES",
            "description": "关系描述"
        }}
    ]
}}
```

重要提示：
- 确保所有信息基于原文内容
- 如果信息不明确可以合理推断
- 提示词需要匹配指定的美术风格
- 只输出 JSON，不要添加其他解释
"""

# ============================================================================
# 默认风格设定
# ============================================================================

DEFAULT_STYLE_CONTEXT = """风格: 写实风格
描述: 逼真纹理，自然光照，细节丰富，高清画质
提示词: realistic, detailed, high quality, natural lighting, intricate details
负向提示词: low quality, blurry, distorted, cartoon, anime style
"""

ANIME_STYLE_CONTEXT = """风格: 日系动漫
描述: 日本动漫风格，明亮色彩，精致线条，大眼睛
提示词: anime style, vibrant colors, detailed, studio quality, clean lines
负向提示词: low quality, blurry, realistic, photo, 3d render
"""

CHINESE_STYLE_CONTEXT = """风格: 国风仙侠
描述: 中国古典风格，水墨意境，飘逸唯美，仙气十足
提示词: chinese style, wuxia, xianxia, elegant, flowing robes, mystical, ethereal
负向提示词: low quality, blurry, western style, modern clothing
"""

