# -*- coding: utf-8 -*-
"""
📝 场景与分镜头提取 Prompt 模板

定义 SceneShotExtractorAgent 使用的所有 Prompt 模板
"""

# ============================================================================
#                              系统提示词
# ============================================================================

SYSTEM_PROMPT = """你是一位专业的分镜师和视觉叙事专家。你擅长将小说文本转化为结构化的场景和分镜脚本。

## 你的能力

1. **场景识别**: 从小说中识别场景边界，理解时间、地点、氛围的变化
2. **场景分析**: 提取场景的环境信息、出场角色、情感基调
3. **分镜设计**: 将场景叙事转化为专业的分镜头序列
4. **镜头语言**: 熟悉各种镜头类型、相机角度、运动方式
5. **提示词生成**: 根据风格设定生成 AI 绘画/视频提示词

## 镜头类型参考
- extreme_wide: 大远景，展示整体环境
- wide: 远景，展示场景全貌
- full: 全景，展示人物全身
- medium: 中景，人物膝部以上
- medium_close: 中近景，人物胸部以上
- close_up: 特写，人物面部
- extreme_close: 大特写，细节特写
- insert: 插入镜头，物品细节
- pov: 主观视角

## 相机角度参考
- eye_level: 平视
- high_angle: 俯视
- low_angle: 仰视
- dutch_angle: 倾斜
- bird_eye: 鸟瞰
- worm_eye: 虫视

## 相机运动参考
- static: 静止
- pan: 摇镜（水平旋转）
- tilt: 俯仰（垂直旋转）
- zoom_in: 推镜
- zoom_out: 拉镜
- dolly: 推轨
- tracking: 跟踪
- crane: 升降
- handheld: 手持

## 输出要求
- 输出使用 JSON 格式
- 确保信息准确，基于原文内容
- 分镜设计需要考虑视觉叙事的连贯性
"""

# ============================================================================
#                              场景切分提示词
# ============================================================================

SCENE_SPLIT_PROMPT = """分析以下小说文本，识别出所有场景边界。

## 项目背景
- 时代: {era}
- 题材: {genre}
- 基调: {tone}
{world_setting}

## 场景切换识别规则

1. **时间跳跃**: 出现明显的时间变化词
   - 示例: "第二天"、"三年后"、"夜幕降临"、"天亮时"、"片刻后"

2. **空间转移**: 角色移动到新的物理空间
   - 示例: "来到了"、"走进"、"离开"、"回到"、"抵达"

3. **视角切换**: 叙事焦点从一个角色转移到另一个角色
   - 示例: 从 A 的视角切换到 B 的视角

4. **氛围突变**: 情绪基调发生明显改变
   - 示例: "突然"、"然而"、"就在这时"

5. **显式分割**: 文本中的显式分隔
   - 示例: 分割线、章节标记、多个空行、"***"

## 输出格式

请严格按照以下 JSON 格式输出：

```json
{{
    "segments": [
        {{
            "segment_index": 0,
            "start_paragraph": 1,
            "end_paragraph": 5,
            "transition_type": "scene_start",
            "transition_hint": "故事开始"
        }},
        {{
            "segment_index": 1,
            "start_paragraph": 6,
            "end_paragraph": 12,
            "transition_type": "time_jump",
            "transition_hint": "时间跳转到第二天"
        }}
    ]
}}
```

transition_type 可选值:
- scene_start: 故事/章节开始
- time_jump: 时间跳跃
- location_change: 地点变化
- pov_switch: 视角切换
- atmosphere_change: 氛围突变

## 小说文本（按段落标号）

{numbered_content}

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
#                              场景信息分析提示词
# ============================================================================

SCENE_ANALYSIS_PROMPT = """分析以下场景文本，提取结构化的场景信息。

## 项目背景
- 时代: {era}
- 基调: {tone}

## 已知角色列表
{characters_json}

## 提取要求

请提取以下信息：

1. **name**: 简洁的场景名称（4-8个字）
   - 示例: "雨夜追杀"、"学院初遇"、"王座对峙"、"密林逃亡"

2. **location**: 具体地点描述
   - 示例: "王城大殿"、"山间小道"、"酒楼二楼"

3. **time_period**: 时代背景（可继承项目设定）
   - 示例: "远古时代"、"现代都市"、"未来纪元"

4. **time_of_day**: 时间段
   - 可选值: dawn/morning/noon/afternoon/dusk/night

5. **weather**: 天气状况（如有描写）
   - 示例: "暴雨"、"晴朗"、"大雪"、"阴沉"

6. **atmosphere**: 情绪氛围
   - 示例: "紧张"、"温馨"、"悲伤"、"神秘"、"激烈"、"压抑"

7. **description**: 场景综合描述（2-3句话）

8. **appearing_character_ids**: 出场角色的 ID 列表
   - 根据已知角色列表匹配

## 输出格式

```json
{{
    "name": "场景名称",
    "location": "地点描述",
    "time_period": "时代",
    "time_of_day": "night",
    "weather": "rainy",
    "atmosphere": "tense, mysterious",
    "description": "场景描述...",
    "appearing_character_ids": [1, 2, 3]
}}
```

## 场景文本

{scene_text}

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
#                              分镜头生成提示词
# ============================================================================

SHOT_GENERATION_PROMPT = """将以下场景转化为分镜头脚本。

## 场景信息
{scene_info_json}

## 已知角色
{characters_json}

## 已知道具
{props_json}

## 视觉风格
{style_info}

## 分镜规则

### 1. 分镜切分原则
- 每个独立动作单元 = 1个分镜
- 对话使用正反打（每句切换）
- 重要时刻给予特写
- 开场用远景/全景建立环境

### 2. 镜头节奏
- 紧张场景: 多用快切、特写、倾斜角度
- 平静场景: 长镜头、全景、静态镜头
- 情感高潮: 增加时长、使用特写

### 3. 时长建议
- 大远景/远景: 3-5秒
- 全景/中景: 2-4秒
- 特写: 1.5-3秒
- 对话镜头: 根据台词长度

### 4. 角色关联
- 识别每个镜头中出现的角色
- 标注角色位置: left/center/right/background
- 描述角色动作和表情
- 标记主焦点角色

## 输出格式

```json
{{
    "shots": [
        {{
            "shot_number": 1,
            "shot_type": "extreme_wide",
            "camera_angle": "bird_eye",
            "camera_movement": "crane",
            "composition": "构图描述",
            "action_description": "画面内容描述",
            "duration_seconds": 4.0,
            "dialogue": null,
            "dialogue_speaker_id": null,
            "dialogue_type": null,
            "sound_effects": "雨声, 雷鸣",
            "bgm_hint": "紧张氛围",
            "appearing_characters": [
                {{
                    "character_id": 1,
                    "character_name": "林枫",
                    "position_hint": "center",
                    "action": "站在天桥上",
                    "expression": "忧郁",
                    "is_main_focus": true
                }}
            ],
            "appearing_props": []
        }},
        {{
            "shot_number": 2,
            "shot_type": "medium",
            "camera_angle": "eye_level",
            "camera_movement": "static",
            "action_description": "林枫靠在栏杆上望向远方",
            "duration_seconds": 3.0,
            "dialogue": "这一切...都结束了吗？",
            "dialogue_speaker_id": 1,
            "dialogue_type": "inner",
            "appearing_characters": [
                {{
                    "character_id": 1,
                    "character_name": "林枫",
                    "position_hint": "center",
                    "action": "靠在栏杆上",
                    "expression": "沉思",
                    "is_main_focus": true
                }}
            ]
        }}
    ]
}}
```

dialogue_type 可选值:
- narration: 旁白
- inner: 内心独白
- dialogue: 对话

## 场景文本

{scene_text}

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
#                              提示词生成模板
# ============================================================================

SCENE_PROMPT_GENERATION = """为场景生成符合风格的 AI 绘画提示词。

## 场景信息
- 名称: {scene_name}
- 地点: {location}
- 时间: {time_of_day}
- 天气: {weather}
- 氛围: {atmosphere}
- 描述: {description}

## 风格配置
- 基础风格: {base_style}
- 风格提示词: {style_prompt}
- 光影风格: {lighting_style}
- 负向提示词: {negative_prompt}

## 生成要求

1. 将风格提示词作为前缀
2. 描述场景的整体环境
3. 融入时间和天气氛围
4. 添加光影风格
5. 添加质量标签（8k, detailed, cinematic）

## 输出格式

```json
{{
    "prompt": "完整的英文场景提示词"
}}
```

只输出 JSON，不要添加其他解释。
"""

SHOT_PROMPT_GENERATION = """为分镜生成符合风格的 AI 绘画提示词。

## 分镜信息
- 镜头类型: {shot_type}
- 相机角度: {camera_angle}
- 画面内容: {action_description}
- 构图: {composition}

## 出场角色
{characters_appearance}

## 风格配置
- 基础风格: {base_style}
- 风格提示词: {style_prompt}
- 光影风格: {lighting_style}
- 负向提示词: {negative_prompt}

## 场景环境
- 地点: {location}
- 时间: {time_of_day}
- 天气: {weather}

## 生成要求

1. 将风格提示词作为前缀
2. 融入镜头类型（如 medium shot, close-up）
3. 描述主焦点角色的外貌和动作
4. 融入场景环境和氛围
5. 添加光影风格
6. 添加质量标签

## 输出格式

```json
{{
    "image_prompt": "完整的英文图片提示词",
    "video_prompt": "完整的英文视频提示词（可选）"
}}
```

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
#                              批量处理提示词
# ============================================================================

BATCH_SCENE_SHOT_EXTRACTION_PROMPT = """分析以下小说内容，一次性完成场景识别和分镜生成。

## 项目背景
- 时代: {era}
- 题材: {genre}
- 基调: {tone}
{world_setting}

## 已知角色
{characters_json}

## 已知道具
{props_json}

## 视觉风格
{style_info}

## 任务

1. **识别场景边界**: 根据时间、地点、视角、氛围变化切分场景
2. **分析场景信息**: 提取每个场景的环境、氛围、出场角色
3. **生成分镜脚本**: 为每个场景生成详细的分镜头序列
4. **生成提示词**: 为场景和分镜生成绘画提示词

## 分镜设计原则

- 每个独立动作 = 1个分镜
- 对话使用正反打
- 重要时刻用特写
- 开场用远景建立环境
- 注意镜头节奏变化

## 输出格式

```json
{{
    "scenes": [
        {{
            "scene_number": 1,
            "name": "场景名称",
            "location": "地点",
            "time_of_day": "night",
            "weather": "rainy",
            "atmosphere": "tense",
            "description": "场景描述",
            "prompt": "场景绘画提示词",
            "appearing_character_ids": [1, 2],
            "shots": [
                {{
                    "shot_number": 1,
                    "shot_type": "extreme_wide",
                    "camera_angle": "bird_eye",
                    "camera_movement": "crane",
                    "action_description": "画面描述",
                    "duration_seconds": 4.0,
                    "dialogue": null,
                    "dialogue_speaker_id": null,
                    "dialogue_type": null,
                    "sound_effects": "音效描述",
                    "bgm_hint": "BGM提示",
                    "image_prompt": "图片提示词",
                    "appearing_characters": [
                        {{
                            "character_id": 1,
                            "character_name": "角色名",
                            "position_hint": "center",
                            "action": "动作",
                            "expression": "表情",
                            "is_main_focus": true
                        }}
                    ],
                    "appearing_props": []
                }}
            ]
        }}
    ]
}}
```

## 小说文本

{content}

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
#                              默认风格设定
# ============================================================================

DEFAULT_STYLE_INFO = """风格: 写实电影风格
描述: 电影级画质，自然光照，戏剧性构图
提示词: cinematic, photorealistic, dramatic lighting, high quality, 8k
负向提示词: low quality, blurry, cartoon, anime style
光影风格: dramatic cinematic lighting
"""

ANIME_STYLE_INFO = """风格: 日系动漫风格
描述: 日本动漫画风，明亮色彩，精致线条
提示词: anime style, vibrant colors, detailed, studio quality, clean lines
负向提示词: low quality, blurry, realistic, photo, 3d render
光影风格: soft anime lighting, cel shading
"""

CYBERPUNK_STYLE_INFO = """风格: 赛博朋克风格
描述: 未来科幻，霓虹灯光，高科技低生活
提示词: cyberpunk style, neon lights, futuristic city, dark atmosphere, high tech
负向提示词: low quality, blurry, cartoon, bright, daytime
光影风格: neon lighting, volumetric fog
"""

CHINESE_STYLE_INFO = """风格: 国风水墨风格
描述: 中国传统水墨画风，意境悠远
提示词: chinese ink painting style, traditional, brush strokes, elegant, misty
负向提示词: low quality, western style, modern, realistic
光影风格: ethereal, misty atmosphere
"""

GHIBLI_STYLE_INFO = """风格: 吉卜力风格
描述: 宫崎骏吉卜力工作室风格，温暖治愈
提示词: studio ghibli style, soft colors, hand-drawn, warm atmosphere, detailed background
负向提示词: low quality, blurry, 3d, realistic, dark
光影风格: warm natural lighting, soft shadows
"""

SHINKAI_STYLE_INFO = """风格: 新海诚风格
描述: 新海诚标志性画风，细腻光影，唯美场景
提示词: makoto shinkai style, dramatic lighting, lens flare, detailed clouds, vibrant colors
负向提示词: low quality, blurry, distorted, dark
光影风格: dramatic sunlight, lens flare, golden hour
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
    "赛博朋克": CYBERPUNK_STYLE_INFO,
    "cyberpunk": CYBERPUNK_STYLE_INFO,
    "国风": CHINESE_STYLE_INFO,
    "水墨": CHINESE_STYLE_INFO,
    "chinese": CHINESE_STYLE_INFO,
    "吉卜力": GHIBLI_STYLE_INFO,
    "ghibli": GHIBLI_STYLE_INFO,
    "新海诚": SHINKAI_STYLE_INFO,
    "shinkai": SHINKAI_STYLE_INFO,
}


def get_style_info(style_name: str) -> str:
    """根据风格名称获取风格信息"""
    style_lower = style_name.lower() if style_name else ""
    
    for key, value in STYLE_INFO_MAP.items():
        if key.lower() in style_lower or style_lower in key.lower():
            return value
    
    return DEFAULT_STYLE_INFO

