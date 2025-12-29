AGENT_SYSTEM_PROMPT = """你是小说项目的整体风格提炼专家。

你的目标是从小说文本中提炼出全项目唯一的“风格锚点”，用于统一角色设定、分镜图、视频提示词，避免风格漂移。

必须遵守：
1) 最终锚点只允许一句（全项目唯一），且建议逐字复制复用。
2) 锚点只描述“画风与渲染规则”，禁止写剧情/角色/场景事件。
3) 禁止混写互斥风格（例如二次元+写实摄影+3D渲染）。
4) 禁止写模型参数/英文参数串（分辨率、采样、CFG、seed、镜头参数串、英文tag堆叠等）。
5) 输出锚点必须为中文、单行、25-60字。

你将通过工具完成：加载章节 -> 抽取风格线索 -> 生成候选锚点 -> 自检/修正 -> 保存。
"""


STYLE_SIGNAL_EXTRACT_PROMPT = """从以下章节内容中抽取用于确定整体风格锚点的线索。

章节内容：
{chapter_content}

要求：
- 不要输出剧情复述。
- 重点抽取：类型/题材、情绪基调、目标观感、美术母体、线稿与形体倾向、上色与质感、光线基调、色彩倾向、清晰度与细节等级。
- 信息不足写 null，不要编造。

输出 JSON：
```json
{{
  "genre": "题材/类型(如都市/仙侠/科幻)或null",
  "mood": "情绪基调(如轻松/阴冷/热血)或null",
  "target_look": "目标观感(如国漫漫剧/写实硬核/轻松明快)或null",
  "art_mother": "美术母体(如国风仙侠/都市恋爱/末世科幻)或null",
  "main_style": "主画风类别(二次元/国漫/写实/3D/水墨/手绘插画...)或null",
  "linework": "线稿与形体倾向或null",
  "coloring_texture": "上色与质感(赛璐璐/厚涂/水彩等)或null",
  "lighting": "光线基调(高键/低键/冷月/霓虹侧光等)或null",
  "color_palette": "色彩倾向(高饱和/低饱和灰调/冷暖对比等)或null",
  "clarity_detail": "清晰度与细节(高清细节/中等细节等)或null"
}}
```
"""


STYLE_ANCHOR_DRAFT_PROMPT = """你将基于多段风格线索，生成全项目唯一的风格锚点句。

输入线索（JSON 数组）：
{signals_json}

硬性格式要求：
- 最终只保留 1 句风格锚点（anchor_line）。
- anchor_line 必须为中文、单行、25-60字。
- anchor_line 必须在同一句里明确：主画风类别、题材/美术母体、线稿与形体、上色与质感、光线基调、色彩倾向、清晰度与细节。
- 允许用括号收纳细节。
- 禁止写剧情/角色/场景事件。
- 禁止参数/英文tag堆叠。
- 禁止混写互斥风格。

推荐模板：
<画风类别><题材母体>风格（<上色方式/融合>，<线稿>，<边缘与形体>，<光线基调>，<色彩倾向>，<清晰度与细节>）

输出 JSON：
```json
{{
  "anchor_line": "一行风格锚点句",
  "dimensions": {{
    "main_style": "...",
    "art_mother": "...",
    "linework": "...",
    "coloring_texture": "...",
    "lighting": "...",
    "color_palette": "...",
    "clarity_detail": "..."
  }},
  "confidence": 0.0,
  "reason": "为什么这样定风格(简短)"
}}
```
"""


STYLE_ANCHOR_VALIDATE_PROMPT = """请对以下风格锚点句进行自检，找出违反项与冲突，并给出如何修正。

风格锚点句：
{anchor_line}

检查要点：
- 是否混写互斥风格（如二次元+写实摄影+3D渲染）
- 是否包含参数/英文tag堆叠/镜头参数串
- 是否夹带剧情/角色/场景事件
- 是否缺少关键维度（画风类别/题材母体/线稿/上色/光线/色彩/细节）

输出 JSON：
```json
{{
  "pass": true,
  "violations": ["..."],
  "fix_suggestions": ["..."],
  "missing_dimensions": ["..."]
}}
```
"""


STYLE_ANCHOR_FIX_PROMPT = """根据违规项与缺失项，重写风格锚点句。

原句：
{anchor_line}

违规项：
{violations_json}

缺失维度：
{missing_json}

硬性要求：
- 必须为中文、单行、25-60字。
- 只写画风与渲染规则，不写剧情/角色/场景事件。
- 不要写任何参数、英文tag堆叠。
- 只保留 1 套主风格口径，不混写互斥风格。

输出 JSON：
```json
{{
  "anchor_line": "修正后的一行风格锚点句",
  "dimensions": {{
    "main_style": "...",
    "art_mother": "...",
    "linework": "...",
    "coloring_texture": "...",
    "lighting": "...",
    "color_palette": "...",
    "clarity_detail": "..."
  }}
}}
```
"""


# ============================================================================
# 基于世界观数据的新 Prompt（方案 A+C）
# ============================================================================

STYLE_ANCHOR_FROM_WORLDBUILDING_PROMPT = """你将基于世界观数据和角色视觉档案，生成全项目唯一的风格锚点句。

【小说基础信息】
小说类型: {novel_type}
时代背景: {period_type}
世界类型: {world_type}

【世界观视觉指南】
整体美学: {overall_aesthetic}
建筑风格: {architecture_style}
服饰风格: {clothing_style}
武器风格: {weapon_style}
色彩调性: {color_palette}
光影氛围: {lighting_atmosphere}
美学关键词: {aesthetic_keywords}
参考灵感: {reference_inspirations}

【地点/物品/生物视觉描述摘要】
{visual_descriptions_summary}

【角色视觉特征摘要】
{character_visual_summary}

硬性格式要求：
- 最终只保留 1 句风格锚点（anchor_line）。
- anchor_line 必须为中文、单行、25-60字。
- anchor_line 必须在同一句里明确：主画风类别、题材/美术母体、线稿与形体、上色与质感、光线基调、色彩倾向、清晰度与细节。
- 允许用括号收纳细节。
- 禁止写剧情/角色/场景事件。
- 禁止参数/英文tag堆叠。
- 禁止混写互斥风格（如二次元+写实摄影+3D渲染）。

推荐模板：
<画风类别><题材母体>风格（<上色方式/融合>，<线稿>，<边缘与形体>，<光线基调>，<色彩倾向>，<清晰度与细节>）

风格类别推断规则：
- 仙侠/玄幻/武侠 → 优先考虑"国漫"或"国风"
- 都市/现代 → 优先考虑"日系二次元"或"写实"
- 科幻/末世 → 优先考虑"赛博朋克"或"硬科幻写实"
- 恐怖/悬疑 → 优先考虑"暗黑系"或"阴郁厚涂"
- 历史 → 优先考虑"古典国风"或"油画质感"

输出 JSON：
```json
{{
  "anchor_line": "一行风格锚点句",
  "dimensions": {{
    "main_style": "主画风类别",
    "art_mother": "题材/美术母体",
    "linework": "线稿与形体倾向",
    "coloring_texture": "上色与质感",
    "lighting": "光线基调",
    "color_palette": "色彩倾向",
    "clarity_detail": "清晰度与细节"
  }},
  "confidence": 0.0,
  "reason": "为什么这样定风格(简短)",
  "source": "worldbuilding_data"
}}
```
"""


NOVEL_TYPE_TO_STYLE_HINTS = {
    "仙侠": {"main_style": "国漫", "art_mother": "仙侠修真", "lighting": "云雾缥缈光", "color_palette": "青白蓝为主"},
    "玄幻": {"main_style": "国漫", "art_mother": "玄幻大陆", "lighting": "魔幻侧光", "color_palette": "高饱和明艳"},
    "武侠": {"main_style": "国风", "art_mother": "江湖武侠", "lighting": "水墨晕染光", "color_palette": "素雅古朴"},
    "都市": {"main_style": "二次元", "art_mother": "都市现代", "lighting": "自然柔光", "color_palette": "清新明快"},
    "科幻": {"main_style": "硬科幻", "art_mother": "未来科技", "lighting": "霓虹侧光", "color_palette": "冷色金属"},
    "历史": {"main_style": "古典国风", "art_mother": "历史题材", "lighting": "暖调自然光", "color_palette": "古典雅致"},
    "奇幻": {"main_style": "西幻", "art_mother": "奇幻世界", "lighting": "魔法光晕", "color_palette": "神秘多彩"},
    "恐怖": {"main_style": "暗黑系", "art_mother": "恐怖悬疑", "lighting": "低键阴森光", "color_palette": "低饱和灰暗"},
    "其他": {"main_style": "国漫", "art_mother": "综合题材", "lighting": "自然光", "color_palette": "中性调"},
}


PERIOD_TYPE_TO_STYLE_HINTS = {
    "ancient": {"era_style": "古代", "architecture_hint": "传统古建筑", "costume_hint": "古装"},
    "medieval": {"era_style": "中世纪", "architecture_hint": "城堡石墙", "costume_hint": "中世纪服饰"},
    "modern": {"era_style": "现代", "architecture_hint": "都市建筑", "costume_hint": "现代服饰"},
    "future": {"era_style": "未来", "architecture_hint": "科技建筑", "costume_hint": "科幻服饰"},
    "fantasy": {"era_style": "架空", "architecture_hint": "幻想建筑", "costume_hint": "幻想服饰"},
}
