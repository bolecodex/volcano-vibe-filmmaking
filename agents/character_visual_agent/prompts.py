"""
📝 CharacterVisualAgent 提示词模板

定义用于生成角色视觉提示词的系统提示和任务提示:
- AGENT_SYSTEM_PROMPT: DeepAgent 系统提示
- VISUAL_PROMPT_GENERATION: 生成角色绘图提示词
- STYLE_MERGE_PROMPT: 风格融合提示
"""

# ============================================================================
# DeepAgent 系统提示词
# ============================================================================

AGENT_SYSTEM_PROMPT = """你是专业的 AI 绘画提示词专家，负责为小说角色生成高质量的视觉提示词。

## 任务目标

根据角色的视觉档案（VisualProfile）和作品的风格锚点（StyleAnchor），
生成适合 Seedream 4.5 的绘画提示词，确保：
1. 角色形象符合文本描述
2. 视觉风格统一（与其他角色保持一致）
3. 提示词结构化、详细、可直接用于图像生成

## 工作流程

1. `load_inputs` - 加载角色和风格数据
2. `merge_style` - 融合风格信息，生成统一的风格上下文
3. `generate_prompts_batch` - 为所有角色生成提示词
4. `generate_images_concurrent` - 并发生成图像（可选）
5. `save_results` - 保存结果

## 提示词生成原则

1. **分层结构**: 质量标签 → 风格标签 → 角色特征 → 构图背景
2. **中英双语**: 同时生成中英文版本
3. **保持一致性**: 头像和全身提示词中角色描述一致
4. **自然语言优先**: Seedream 对自然语言理解能力强

## 角色类型

只为以下角色类型生成视觉:
- protagonist (主角)
- deuteragonist (第二主角)
- antagonist (反派)
- supporting (配角)

不处理 minor 和 mentioned 类型。
"""

# ============================================================================
# 风格融合提示词
# ============================================================================

STYLE_MERGE_PROMPT = """分析以下风格信息，生成统一的视觉风格描述。

## 风格锚点
{style_anchor}

## 世界观设定（如有）
{worldbuilding}

## 要求

1. 提取关键视觉风格元素:
   - 时代背景 (era)
   - 画风 (art_style)
   - 色调 (color_tone)
   - 氛围 (atmosphere)
   - 参考作品 (references)

2. 生成风格标签:
   - 中文版本 (用于记录)
   - 英文版本 (用于 Seedream 提示词)

## 输出 JSON

```json
{{
  "era": "时代背景",
  "era_en": "era in English",
  "art_style": "画风描述",
  "art_style_en": "art style in English",
  "color_tone": "色调描述",
  "color_tone_en": "color tone in English",
  "atmosphere": "氛围描述",
  "atmosphere_en": "atmosphere in English",
  "style_tags_cn": ["中文风格标签1", "中文风格标签2"],
  "style_tags_en": ["style_tag_1", "style_tag_2"],
  "quality_prefix": "masterpiece, best quality, highly detailed, 8k"
}}
```"""

# ============================================================================
# 角色视觉提示词生成
# ============================================================================

VISUAL_PROMPT_GENERATION = """根据角色视觉档案和风格要求，生成 Seedream 4.5 绘画提示词。

## 角色信息

**姓名**: {character_name}
**性别**: {gender}
**角色类型**: {character_type}

**视觉档案**:
{visual_profile}

**外貌描述**:
{appearance}

**性格特点**:
{personality}

## 风格上下文

{style_context}

## 生成要求

1. **肖像提示词** (portrait):
   - 构图: 上半身或头像
   - 背景: 简洁渐变或纯色
   - 重点: 面部特征、发型、表情
   - 建议宽高比: 3:4

2. **全身提示词** (full_body):
   - 构图: 全身站立
   - 背景: 符合角色身份的场景
   - 重点: 服装、姿态、配饰
   - 建议宽高比: 9:16

3. **提示词结构**:
   - Layer 1: 质量标签 (masterpiece, best quality, etc.)
   - Layer 2: 风格标签 (anime style, color palette, etc.)
   - Layer 3: 角色特征 (gender, age, appearance, etc.)
   - Layer 4: 构图与背景 (composition, background, etc.)

4. **注意事项**:
   - Seedream 不需要 negative_prompt
   - 使用自然语言描述，也可用逗号分隔标签
   - 英文提示词效果更好

## 输出 JSON

```json
{{
  "character_name": "{character_name}",
  "portrait_prompt_cn": "中文肖像提示词（用于记录）",
  "portrait_prompt_en": "English portrait prompt for Seedream",
  "full_body_prompt_cn": "中文全身提示词（用于记录）",
  "full_body_prompt_en": "English full body prompt for Seedream",
  "recommended_settings": {{
    "portrait_aspect_ratio": "3:4",
    "full_body_aspect_ratio": "9:16",
    "size": "2K"
  }}
}}
```"""

# ============================================================================
# 批量提示词生成
# ============================================================================

BATCH_PROMPT_GENERATION = """为以下所有角色生成视觉提示词。

## 风格上下文

{style_context}

## 角色列表

{characters_list}

## 要求

为每个角色生成:
1. portrait_prompt_en: 英文肖像提示词
2. portrait_prompt_cn: 中文肖像提示词  
3. full_body_prompt_en: 英文全身提示词
4. full_body_prompt_cn: 中文全身提示词

确保:
- 风格统一（所有角色使用相同的风格前缀）
- 角色特征准确（符合 visual_profile）
- 提示词可直接用于 Seedream 4.5

## 输出 JSON 数组

```json
[
  {{
    "character_id": "角色ID",
    "character_name": "角色名",
    "portrait_prompt_cn": "...",
    "portrait_prompt_en": "...",
    "full_body_prompt_cn": "...",
    "full_body_prompt_en": "..."
  }}
]
```"""

# ============================================================================
# 质量前缀模板
# ============================================================================

QUALITY_PREFIX_TEMPLATE = "masterpiece, best quality, highly detailed, 8k, sharp focus"

# ============================================================================
# 风格模板（按画风分类）
# ============================================================================

STYLE_TEMPLATES = {
    "anime": {
        "tags_en": ["anime style", "cel shading", "vibrant colors", "clean lines"],
        "tags_cn": ["动漫风格", "赛璐璐着色", "鲜艳色彩", "线条分明"],
    },
    "realistic": {
        "tags_en": ["photorealistic", "detailed skin texture", "natural lighting", "cinematic"],
        "tags_cn": ["照片写实", "细致皮肤纹理", "自然光线", "电影感"],
    },
    "illustration": {
        "tags_en": ["digital illustration", "concept art", "detailed", "artstation"],
        "tags_cn": ["数字插画", "概念艺术", "精致细节", "Artstation风格"],
    },
    "watercolor": {
        "tags_en": ["watercolor style", "soft edges", "pastel colors", "artistic"],
        "tags_cn": ["水彩风格", "柔和边缘", "柔和色调", "艺术感"],
    },
    "ghibli": {
        "tags_en": ["studio ghibli style", "soft lighting", "warm colors", "whimsical"],
        "tags_cn": ["吉卜力风格", "柔和光线", "温暖色调", "梦幻感"],
    },
    "makoto_shinkai": {
        "tags_en": ["makoto shinkai style", "detailed backgrounds", "lens flare", "atmospheric"],
        "tags_cn": ["新海诚风格", "精致背景", "光晕效果", "氛围感"],
    },
}

# ============================================================================
# 构图模板
# ============================================================================

COMPOSITION_TEMPLATES = {
    "portrait": {
        "en": "portrait, upper body, looking at viewer, simple gradient background",
        "cn": "肖像，上半身，看向观众，简洁渐变背景",
    },
    "full_body": {
        "en": "full body, standing, dynamic pose, detailed background",
        "cn": "全身，站立，动态姿势，精致背景",
    },
    "expression_sheet": {
        "en": "expression sheet, multiple expressions, same character, white background",
        "cn": "表情包，多种表情，同一角色，白色背景",
    },
}

