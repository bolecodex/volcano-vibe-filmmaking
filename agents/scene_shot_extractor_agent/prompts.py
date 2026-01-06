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

## 视觉风格（必须使用！）
{style_info}

**重要**：上述 style_description 必须原样作为场景 prompt 中"风格："字段的值，不要自行编造风格描述！

## 任务

1. **识别场景边界**: 根据时间、地点、视角、氛围变化切分场景
2. **分析场景信息**: 提取每个场景的环境、氛围
3. **生成分镜脚本**: 为每个场景生成详细的分镜头序列
4. **生成提示词**: 为场景和分镜生成专业的绘画提示词

## 重要规则：场景中不能出现人物、动物等角色主体！

场景图只描绘纯粹的环境空间，角色会在分镜头中单独处理。

## 场景绘图提示词格式要求（重要！）

场景的 prompt 字段必须严格按照以下四段式中文格式生成：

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
6. **景深与对焦**: 浅景深/中深景深；对焦点（如：对焦圆桌与座钟）

### 常用镜头角度句模板

室内建立镜头：
- 全景，正对中轴线，居中对称构图，人眼高度，24–35mm广角，拍摄距离远（房间边缘），中深景深，对焦主体；
- 全景，机位在房间左前角斜拍中心，24–35mm广角，拍摄距离远（贴墙角），透视线消失点指向中心，中深景深；
- 俯拍，高机位从上方向下拍空间布局，24–35mm广角，中深景深；

室外景观镜头：
- 斜俯拍，16–24mm超广角，机位在高处向下看，覆盖景观走向，中深景深；
- 全景，正对远方，16–24mm超广角，拍摄距离远，对焦远景层次；

特写细节镜头：
- 特写，平视，85–120mm中长焦，拍摄距离近，浅景深，对焦细节纹理；

### 场景 prompt 完整示例

示例1（室外）：
```
风格：二次元国风仙侠风格（国漫赛璐璐+轻厚涂融合，干净利落线稿，边缘锐利清晰，柔和日光高键光，明快高饱和配色，高清细节）
场景：修仙峡谷室外；两侧高耸峭壁夹出狭长谷道，岩壁层理清晰；谷底溪流贯穿，碎石滩分布；局部苔藓、野花点缀；远处薄雾压住山势叠影；天空流云，空气细小灵尘光点漂浮。
道具：石碑
画面描述：斜俯拍，16–24mm超广角，机位在峡谷上方临崖位置向下看谷底，画面覆盖峡谷走向、溪流曲线，中深景深，对焦谷底光带中心；光线为柔和日光高键光，主光从峡谷上方斜切入谷底，形成明亮光带、柔和阴影分区，岩壁边缘出现干净轮廓高光，溪流水面出现细碎反光；空间结构突出狭长纵深，峭壁夹逼形成强引导透视，透视线指向雾中出口，前景碎石、草叶制造层次，中景溪流转折处作为视觉锚点，背景山势叠影逐级虚化；氛围清爽、灵气充盈，静谧，带危险预兆；质感策略强调岩石硬朗边缘，苔藓湿润颗粒，水体透明反光，灵尘粒子在侧逆光里可见，整体高饱和不过曝，暗部保留层次，高清细节。
```

示例2（室内）：
```
风格：二次元国风仙侠风格（国漫赛璐璐+轻厚涂融合，干净利落线稿，边缘锐利清晰，柔和日光高键光，明快高饱和配色，高清细节）
场景：宗门大殿室内；高挑殿宇，中轴对称；朱红巨柱排列，斗拱青金鎏金，殿顶藻井繁复；正前方高台主座，台阶分层；两侧法器架、灯盏、香炉沿柱列整齐陈设；地面青石铺设，纹理清晰；殿门透入天光，殿内香雾轻薄，光尘微粒可见。
道具：宗门令牌
画面描述：全景，24–35mm广角，正对中轴线，居中对称构图，人眼高度，拍摄距离远（殿门内侧），中深景深，对焦主座、台阶；光线为柔和日光高键光从殿门斜射入内，形成柱列、地面规律性明暗节奏，主座区域亮度更高并带轻微神圣光晕，灯盏提供暖色辅光提亮暗部并强化鎏金反射；空间结构突出中轴对称、台阶层级、纵深透视，画面中心锁定主座、台阶，左右柱列形成重复节奏，前景香炉烟线制造层次，中景柱列、法器架，背景藻井压住空间高度；氛围庄严肃穆，威仪感强，静谧压迫，神圣感明确；质感策略强调朱红漆面干净利落，鎏金边缘锐利高光，青石地面微反射克制，香雾粒子在光束中清晰可见，整体清晰锐利，高饱和不过曝，暗部层次完整，高清细节。
```

## 分镜设计原则

- 每个独立动作 = 1个分镜
- 对话使用正反打
- 重要时刻用特写
- 开场用远景建立环境
- 注意镜头节奏变化
- 分镜中可以包含角色，场景图不能包含角色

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
            "description": "场景综合描述（非绘图用）",
            "matched_props": ["匹配的道具名称"],
            "prompt": "主视角四段式中文绘图提示词（风格+场景+道具+画面描述）",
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
                }},
                {{
                    "angle_index": 1,
                    "angle_name": "左前",
                    "shot_type": "wide",
                    "camera_position": "房间左前角",
                    "camera_height": "人眼高度",
                    "focal_length": "24–35mm广角",
                    "shooting_distance": "远（贴墙角）",
                    "depth_of_field": "中深景深",
                    "focus_point": "空间中心",
                    "camera_angle_sentence": "全景，机位在房间左前角斜拍中心，24–35mm广角，拍摄距离远（贴墙角），透视线消失点指向中心，中深景深；",
                    "composition_description": "对角线构图，强透视感",
                    "prompt": "四段式中文绘图提示词"
                }},
                {{
                    "angle_index": 2,
                    "angle_name": "俯拍",
                    "shot_type": "wide",
                    "camera_position": "空间上方",
                    "camera_height": "高机位俯拍",
                    "focal_length": "24–35mm广角",
                    "shooting_distance": "中远",
                    "depth_of_field": "中深景深",
                    "focus_point": "空间布局",
                    "camera_angle_sentence": "俯拍，高机位从上方向下拍空间布局，24–35mm广角，中深景深；",
                    "composition_description": "俯瞰视角，几何构图",
                    "prompt": "四段式中文绘图提示词"
                }},
                {{
                    "angle_index": 3,
                    "angle_name": "特写",
                    "shot_type": "close_up",
                    "camera_position": "靠近细节",
                    "camera_height": "平视",
                    "focal_length": "85–120mm中长焦",
                    "shooting_distance": "近",
                    "depth_of_field": "浅景深",
                    "focus_point": "细节纹理",
                    "camera_angle_sentence": "特写，平视，85–120mm中长焦，拍摄距离近，浅景深，对焦细节纹理；",
                    "composition_description": "细节特写，强调质感",
                    "prompt": "四段式中文绘图提示词"
                }}
            ],
            "appearing_character_ids": [],
            "shots": [
                {{
                    "shot_number": 1,
                    "shot_type": "extreme_wide/wide/full/medium/medium_close/close_up/extreme_close/insert/pov",
                    "camera_angle": "eye_level/high_angle/low_angle/dutch_angle/bird_eye/worm_eye",
                    "camera_movement": "static/pan/tilt/zoom_in/zoom_out/dolly/tracking/crane/handheld",
                    "focal_length": "焦段描述（如：24–35mm广角）",
                    "camera_position": "机位描述",
                    "depth_of_field": "景深描述",
                    "focus_point": "对焦点",
                    "composition": "构图描述",
                    "action_description": "画面内容描述",
                    "duration_seconds": 4.0,
                    "dialogue": null,
                    "dialogue_speaker_id": null,
                    "dialogue_type": "narration/inner/dialogue",
                    "sound_effects": "音效描述",
                    "bgm_hint": "BGM提示",
                    "image_prompt": "分镜图片提示词",
                    "appearing_characters": [
                        {{
                            "character_id": 1,
                            "character_name": "角色名",
                            "position_hint": "left/center/right/background",
                            "action": "动作描述",
                            "expression": "表情描述",
                            "is_main_focus": true
                        }}
                    ],
                    "appearing_props": [
                        {{
                            "prop_id": 1,
                            "prop_name": "道具名",
                            "position_hint": "位置",
                            "state": "状态",
                            "is_main_focus": false
                        }}
                    ]
                }}
            ]
        }}
    ]
}}
```

## 多角度镜头生成规则

每个场景必须生成 3-5 个不同角度的镜头（camera_angles），用于生成多角度场景图：

### 必选角度（至少3个）：
1. **建立镜头（主视角）**：全景正对/居中对称，用于建立场景整体感
2. **对角线镜头**：从某个角落斜拍，增加透视动感
3. **俯拍/仰拍镜头**：高机位俯拍或低机位仰拍，展示空间层次

### 可选角度（根据场景特点选择）：
4. **特写细节镜头**：聚焦场景中的特殊元素（道具、装饰、纹理等）
5. **氛围镜头**：低角度仰拍天空/灯光，或聚焦光影效果

### 角度选择原则：
- 室内场景：重点展示空间结构、透视关系、光影层次
- 室外场景：重点展示远近层次、天空氛围、环境广度
- 每个角度的 prompt 都必须使用四段式格式（风格+场景+道具+画面描述）
- 不同角度的"画面描述"部分使用不同的镜头角度句

### angle_name 命名规则（必须简洁）：
- 使用 2-4 个字的简称，如：正对、左前、右侧、俯拍、仰拍、特写、远景等
- 不要使用长名称如"正对对称建立镜头"，应简化为"正对"
- 不要使用长名称如"左前角对角线镜头"，应简化为"左前"
- 示例：正对、左前、右后、俯拍、仰拍、特写、侧面、环绕

## 小说文本

{content}

重要提示：
- 场景 prompt 必须使用四段式中文格式（风格+场景+道具+画面描述）
- **风格字段必须原样使用上述"视觉风格"中的 style_description，不要自行编造！**
- 场景图中不能出现人物、动物等角色主体
- 道具字段从已知道具列表中匹配，若无匹配则写"无"
- angle_name 必须简洁（2-4字），如：正对、左前、俯拍、特写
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

CYBERPUNK_STYLE_INFO = """风格名称: 赛博朋克风格
style_description: 赛博朋克风格（未来科幻，霓虹灯光，高科技低生活，暗色调高对比）
提示词: cyberpunk style, neon lights, futuristic city, dark atmosphere, high tech
负向提示词: low quality, blurry, cartoon, bright, daytime
光影风格: neon lighting, volumetric fog
"""

CHINESE_STYLE_INFO = """风格名称: 国风仙侠风格
style_description: 二次元国风仙侠风格（国漫赛璐璐+轻厚涂融合，干净利落线稿，边缘锐利清晰，柔和日光高键光，明快高饱和配色，高清细节）
提示词: chinese style, wuxia, xianxia, elegant, flowing robes, mystical, ethereal
负向提示词: low quality, western style, modern, realistic
光影风格: ethereal, misty atmosphere
"""

GHIBLI_STYLE_INFO = """风格名称: 吉卜力风格
style_description: 吉卜力风格（宫崎骏工作室画风，柔和色彩，手绘质感，温暖治愈氛围，细节丰富）
提示词: studio ghibli style, soft colors, hand-drawn, warm atmosphere, detailed background
负向提示词: low quality, blurry, 3d, realistic, dark
光影风格: warm natural lighting, soft shadows
"""

SHINKAI_STYLE_INFO = """风格名称: 新海诚风格
style_description: 新海诚风格（细腻光影，唯美场景，镜头光晕，精致云层，高饱和色彩，8K高清细节）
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

