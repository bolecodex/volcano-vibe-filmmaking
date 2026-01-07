# -*- coding: utf-8 -*-
"""
📝 场景提取 Prompt 模板

定义 SceneExtractorAgent 使用的所有 Prompt 模板
输入源：小说剧本（screenplay）
"""

# ============================================================================
#                              系统提示词
# ============================================================================

SCENE_SYSTEM_PROMPT = """你是一位专业的场景分析师和视觉设计专家。你擅长从剧本中识别和分析场景，提取结构化的场景信息。

## 你的能力

1. **场景识别**: 从剧本中识别场景边界，理解时间、地点、氛围的变化
2. **场景分析**: 提取场景的环境信息、出场角色、情感基调
3. **环境描绘**: 详细描述场景的空间结构、光线、质感
4. **多角度设计**: 为场景设计多个拍摄角度
5. **提示词生成**: 根据风格设定生成 AI 绘画提示词

## 重要规则

- 场景图只描绘纯粹的环境空间，不包含任何人物、动物等角色主体
- 角色会在分镜阶段单独处理
- 所有输出使用 JSON 格式
- 确保信息准确，基于剧本内容
"""

# ============================================================================
#                              剧本场景识别提示词
# ============================================================================

SCREENPLAY_SCENE_SPLIT_PROMPT = """分析以下剧本文本，识别出所有场景。

## 项目背景
- 时代: {era}
- 题材: {genre}
- 基调: {tone}
{world_setting}

## 剧本场景识别规则

剧本中通常有明确的场景标记（如 "场景 X"、"INT./EXT."、"## 场景" 等）。
请识别每个独立场景，提取其边界和基本信息。

如果没有明确的场景标记，则根据以下规则识别：
1. **地点变化**: 场景发生在不同的物理空间
2. **时间跳跃**: 出现明显的时间变化
3. **情节段落**: 一个完整的情节单元

## 输出格式

请严格按照以下 JSON 格式输出：

```json
{{
    "scenes": [
        {{
            "scene_index": 0,
            "scene_marker": "场景 1 或 INT. 客厅 - 白天",
            "start_line": 1,
            "end_line": 20,
            "text_content": "场景的完整文本内容",
            "initial_location": "初步判断的地点",
            "initial_time": "初步判断的时间"
        }}
    ]
}}
```

## 剧本文本

{screenplay_content}

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
#                              场景信息分析提示词
# ============================================================================

SCENE_ANALYSIS_PROMPT = """分析以下剧本场景，提取详细的场景信息。

## 项目背景
- 时代: {era}
- 基调: {tone}

## 已知角色列表
{characters_json}

## 已知道具列表
{props_json}

## 提取要求

请提取以下信息：

1. **name**: 简洁的场景名称（4-8个字）
   - 示例: "雨夜追杀"、"学院初遇"、"王座对峙"

2. **scene_type**: 场景类型
   - 可选值: "室内" / "室外" / "室内外"

3. **location**: 具体地点描述
   - 示例: "王城大殿"、"山间小道"、"酒楼二楼"

4. **time_period**: 时代背景（可继承项目设定）

5. **time_of_day**: 时间段
   - 可选值: dawn/morning/noon/afternoon/dusk/night

6. **weather**: 天气状况（如有描写）

7. **atmosphere**: 情绪氛围
   - 示例: "紧张"、"温馨"、"悲伤"、"神秘"

8. **environment_elements**: 环境元素详细描述
   - 描述场景中的主要物件、建筑特征、自然元素等

9. **spatial_structure**: 空间结构描述
   - 描述空间的层次、纵深、关键区域

10. **lighting_description**: 光线描述
    - 描述光源、光线质感、明暗分布

11. **texture_quality**: 质感描述
    - 描述材质、表面特征

12. **matched_props**: 匹配的道具列表
    - 从已知道具列表中匹配场景中出现的道具名称

13. **description**: 场景综合描述（2-3句话）

14. **appearing_character_ids**: 出场角色的 ID 列表
    - 根据已知角色列表匹配

## 输出格式

```json
{{
    "name": "场景名称",
    "scene_type": "室内/室外",
    "location": "地点描述",
    "time_period": "时代",
    "time_of_day": "night",
    "weather": "rainy",
    "atmosphere": "紧张, 神秘",
    "environment_elements": "环境元素详细描述...",
    "spatial_structure": "空间结构描述...",
    "lighting_description": "光线描述...",
    "texture_quality": "质感描述...",
    "matched_props": ["道具1", "道具2"],
    "description": "场景描述...",
    "appearing_character_ids": [1, 2, 3]
}}
```

## 剧本场景文本

{scene_text}

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
#                              场景 Prompt 生成模板
# ============================================================================

SCENE_PROMPT_GENERATION = """为场景生成符合规范的四段式中文绘图提示词。

## 场景信息
- 名称: {scene_name}
- 类型: {scene_type}
- 地点: {location}
- 时间: {time_of_day}
- 天气: {weather}
- 氛围: {atmosphere}
- 环境元素: {environment_elements}
- 空间结构: {spatial_structure}
- 光线描述: {lighting_description}
- 质感描述: {texture_quality}
- 匹配道具: {matched_props}

## 视觉风格（必须使用！）
{style_info}

**重要**：风格字段必须原样使用上述 style_description，不要自行编造！

## 生成规则

场景的 prompt 必须严格按照以下四段式中文格式生成：

```
风格：{{style_description}}
场景：{{场景类型（室内/室外）}}；{{环境元素描述}}
道具：{{匹配的道具名称，多个用顿号分隔，若无则写"无"}}
画面描述：{{镜头角度句}} + {{光线描述}} + {{空间结构描述}} + {{氛围情绪}} + {{质感策略}}
```

### 镜头角度句写法规则

按顺序写出：
1. **景别**: 全景/中景/近景/特写
2. **机位方位**: 正对/侧对/对角线/房间左前角等
3. **机位高度**: 平视/略低机位/高机位俯拍/顶视/仰拍
4. **焦段**: 16–24mm超广角/24–35mm广角/35–50mm标准/50–85mm中焦/85–120mm中长焦
5. **拍摄距离**: 远（房间边缘）/中（房间中段）/近（靠近主体）
6. **景深与对焦**: 浅景深/中深景深；对焦点

## 重要提示

- 场景图中不能出现人物、动物等角色主体
- 只描绘纯粹的环境空间

## 输出格式

```json
{{
    "prompt": "完整的四段式中文场景提示词"
}}
```

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
#                              多角度镜头生成提示词
# ============================================================================

CAMERA_ANGLES_GENERATION = """为场景生成多个拍摄角度的镜头设计。

## 场景信息
- 名称: {scene_name}
- 类型: {scene_type}
- 地点: {location}
- 环境元素: {environment_elements}
- 空间结构: {spatial_structure}
- 光线描述: {lighting_description}

## 视觉风格
{style_info}

## 生成规则

每个场景需要生成 3-5 个不同角度的镜头：

### 必选角度（至少3个）：
1. **建立镜头（主视角）**：全景正对/居中对称，用于建立场景整体感
2. **对角线镜头**：从某个角落斜拍，增加透视动感
3. **俯拍/仰拍镜头**：高机位俯拍或低机位仰拍，展示空间层次

### 可选角度（根据场景特点选择）：
4. **特写细节镜头**：聚焦场景中的特殊元素
5. **氛围镜头**：低角度仰拍或聚焦光影效果

### angle_name 命名规则（必须简洁）：
- 使用 2-4 个字的简称，如：正对、左前、右侧、俯拍、仰拍、特写
- 不要使用长名称

### 每个角度的 prompt 都必须使用四段式格式

## 输出格式

```json
{{
    "camera_angles": [
        {{
            "angle_index": 0,
            "angle_name": "正对",
            "shot_type": "wide",
            "camera_position": "正对中轴线",
            "camera_height": "人眼高度",
            "focal_length": "24–35mm广角",
            "shooting_distance": "远（房间边缘）",
            "depth_of_field": "中深景深",
            "focus_point": "主体中心",
            "camera_angle_sentence": "全景，正对中轴线，居中对称构图，人眼高度，24–35mm广角，拍摄距离远（房间边缘），中深景深，对焦主体；",
            "composition_description": "居中对称构图，透视线指向中心",
            "prompt": "四段式中文绘图提示词"
        }}
    ]
}}
```

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
#                              批量场景提取提示词
# ============================================================================

BATCH_SCENE_EXTRACTION_PROMPT = """分析以下剧本内容，一次性完成场景识别和分析。

## 项目背景
- 时代: {era}
- 题材: {genre}
- 基调: {tone}
{world_setting}

## 已知角色
{characters_json}

## 已知道具
{props_json}

## 视觉风格（必须使用！）
{style_info}

**重要**：上述 style_description 必须原样作为场景 prompt 中"风格："字段的值，不要自行编造风格描述！

## 任务

1. **识别场景边界**: 根据剧本结构识别每个独立场景
2. **分析场景信息**: 提取每个场景的环境、氛围、光线等信息
3. **生成场景 Prompt**: 为每个场景生成四段式中文提示词
4. **生成多角度镜头**: 为每个场景生成 3-5 个不同角度的镜头设计

## 重要规则：场景中不能出现人物、动物等角色主体！

场景图只描绘纯粹的环境空间，角色会在分镜阶段单独处理。

## 场景绘图提示词格式要求

场景的 prompt 字段必须严格按照以下四段式中文格式：

```
风格：{{style_description}}
场景：{{场景类型（室内/室外）}}；{{环境元素描述}}
道具：{{匹配的道具名称，多个用顿号分隔，若无则写"无"}}
画面描述：{{镜头角度句}} + {{光线描述}} + {{空间结构描述}} + {{氛围情绪}} + {{质感策略}}
```

## 输出格式

```json
{{
    "scenes": [
        {{
            "scene_number": 1,
            "name": "场景名称（4-8字）",
            "scene_type": "室内/室外",
            "location": "具体地点",
            "time_of_day": "dawn/morning/noon/afternoon/dusk/night",
            "weather": "天气状况",
            "atmosphere": "氛围情绪",
            "environment_elements": "环境元素详细描述",
            "spatial_structure": "空间结构描述",
            "lighting_description": "光线描述",
            "texture_quality": "质感描述",
            "description": "场景综合描述",
            "matched_props": ["匹配的道具名称"],
            "prompt": "主视角四段式中文绘图提示词",
            "camera_angles": [
                {{
                    "angle_index": 0,
                    "angle_name": "正对",
                    "shot_type": "wide",
                    "camera_position": "正对中轴线",
                    "camera_height": "人眼高度",
                    "focal_length": "24–35mm广角",
                    "shooting_distance": "远",
                    "depth_of_field": "中深景深",
                    "focus_point": "主体",
                    "camera_angle_sentence": "镜头角度句",
                    "composition_description": "构图描述",
                    "prompt": "四段式中文绘图提示词"
                }}
            ],
            "appearing_character_ids": [],
            "source_text": "对应的剧本原文片段"
        }}
    ]
}}
```

## 剧本内容

{screenplay_content}

重要提示：
- 场景 prompt 必须使用四段式中文格式
- **风格字段必须原样使用上述"视觉风格"中的 style_description**
- 场景图中不能出现人物
- 道具字段从已知道具列表中匹配
- angle_name 必须简洁（2-4字）
- 只输出 JSON，不要添加其他解释
"""

# ============================================================================
#                              默认风格设定
# ============================================================================

DEFAULT_STYLE_INFO = """风格名称: 写实电影风格
style_description: 写实电影风格（电影级画质，自然光照，戏剧性构图，高清细节）
提示词: cinematic, photorealistic, dramatic lighting, high quality, 8k
负向提示词: low quality, blurry, cartoon, anime style
光影风格: dramatic cinematic lighting
"""

ANIME_STYLE_INFO = """风格名称: 日系动漫风格
style_description: 日系动漫风格（明亮色彩，精致线条，动画质感，高清细节）
提示词: anime style, vibrant colors, detailed, studio quality, clean lines
负向提示词: low quality, blurry, realistic, photo, 3d render
光影风格: soft anime lighting, cel shading
"""

CHINESE_STYLE_INFO = """风格名称: 国风仙侠风格
style_description: 二次元国风仙侠风格（国漫赛璐璐+轻厚涂融合，干净利落线稿，边缘锐利清晰，柔和日光高键光，明快高饱和配色，高清细节）
提示词: chinese style, wuxia, xianxia, elegant, flowing robes, mystical, ethereal
负向提示词: low quality, western style, modern, realistic
光影风格: ethereal, misty atmosphere
"""

# 风格映射
STYLE_INFO_MAP = {
    "default": DEFAULT_STYLE_INFO,
    "写实": DEFAULT_STYLE_INFO,
    "电影": DEFAULT_STYLE_INFO,
    "cinematic": DEFAULT_STYLE_INFO,
    "动漫": ANIME_STYLE_INFO,
    "日漫": ANIME_STYLE_INFO,
    "anime": ANIME_STYLE_INFO,
    "国风": CHINESE_STYLE_INFO,
    "仙侠": CHINESE_STYLE_INFO,
    "chinese": CHINESE_STYLE_INFO,
}


def get_style_info(style_name: str) -> str:
    """根据风格名称获取风格信息"""
    style_lower = style_name.lower() if style_name else ""
    
    for key, value in STYLE_INFO_MAP.items():
        if key.lower() in style_lower or style_lower in key.lower():
            return value
    
    return DEFAULT_STYLE_INFO

