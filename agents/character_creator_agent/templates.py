# -*- coding: utf-8 -*-
"""
🎨 角色模板定义

定义角色创建所需的各种模板：
- 风格模板
- 职业模板
- 性别模板
- 年龄段模板
- 性格模板
"""

from typing import List, Dict, Any, Optional


# ============================================================================
# 风格模板
# ============================================================================

STYLE_TEMPLATES: List[Dict[str, str]] = [
    {
        "id": "anime_1",
        "name": "日系动漫风",
        "description": "日本动漫典型画风，大眼睛，精致五官，细腻的发丝表现"
    },
    {
        "id": "anime_2",
        "name": "国风仙侠",
        "description": "中国风仙侠画风，飘逸长袍，水墨质感，古典气质"
    },
    {
        "id": "realistic",
        "name": "写实风格",
        "description": "接近真实的人物比例和细节，电影级质感"
    },
    {
        "id": "chibi",
        "name": "Q版萌系",
        "description": "大头小身体，可爱圆润，表情夸张"
    },
    {
        "id": "cyberpunk",
        "name": "赛博朋克",
        "description": "未来科幻风格，霓虹灯效果，金属质感"
    },
    {
        "id": "fantasy",
        "name": "欧美奇幻",
        "description": "西方奇幻风格，精致盔甲，魔法元素"
    },
]


# ============================================================================
# 职业模板
# ============================================================================

OCCUPATION_TEMPLATES: List[Dict[str, str]] = [
    {
        "id": "warrior",
        "name": "战士/武者",
        "description": "精通武艺，战斗力强",
        "typical_outfit": "铠甲、武器"
    },
    {
        "id": "mage",
        "name": "法师/术士",
        "description": "精通魔法/法术",
        "typical_outfit": "法袍、法杖"
    },
    {
        "id": "assassin",
        "name": "刺客/暗杀者",
        "description": "隐秘行动，暗杀技巧",
        "typical_outfit": "黑色紧身衣、匕首"
    },
    {
        "id": "healer",
        "name": "治愈师/医者",
        "description": "治愈能力，温和性格",
        "typical_outfit": "白色长袍、药箱"
    },
    {
        "id": "noble",
        "name": "贵族/皇族",
        "description": "尊贵身份，优雅气质",
        "typical_outfit": "华丽服饰、珠宝"
    },
    {
        "id": "merchant",
        "name": "商人",
        "description": "精明商业头脑",
        "typical_outfit": "商人服饰、钱袋"
    },
    {
        "id": "scholar",
        "name": "学者/书生",
        "description": "博学多才，文雅气质",
        "typical_outfit": "书生袍、书卷"
    },
    {
        "id": "adventurer",
        "name": "冒险者",
        "description": "探险精神，多才多艺",
        "typical_outfit": "旅行装、背包"
    },
    {
        "id": "cultivator",
        "name": "修仙者/修炼者",
        "description": "修炼成仙，超凡脱俗",
        "typical_outfit": "道袍、飞剑"
    },
    {
        "id": "student",
        "name": "学生",
        "description": "年轻学子，朝气蓬勃",
        "typical_outfit": "校服"
    },
]


# ============================================================================
# 性别模板
# ============================================================================

GENDER_TEMPLATES: List[Dict[str, str]] = [
    {"id": "male", "name": "男性", "description": "男性角色"},
    {"id": "female", "name": "女性", "description": "女性角色"},
    {"id": "unknown", "name": "未知/中性", "description": "性别不明或中性角色"},
]


# ============================================================================
# 年龄段模板
# ============================================================================

AGE_GROUP_TEMPLATES: List[Dict[str, str]] = [
    {"id": "child", "name": "儿童", "description": "0-12岁", "appearance": "稚嫩，天真"},
    {"id": "teen", "name": "青少年", "description": "13-17岁", "appearance": "青涩，活力"},
    {"id": "young_adult", "name": "青年", "description": "18-30岁", "appearance": "成熟，朝气"},
    {"id": "adult", "name": "中年", "description": "31-50岁", "appearance": "稳重，干练"},
    {"id": "elder", "name": "老年", "description": "50岁以上", "appearance": "睿智，沧桑"},
]


# ============================================================================
# 性格模板
# ============================================================================

PERSONALITY_TEMPLATES: List[Dict[str, str]] = [
    {"id": "cold", "name": "冷酷", "description": "表面冷淡，不善表达情感"},
    {"id": "warm", "name": "温暖", "description": "亲切友善，容易亲近"},
    {"id": "arrogant", "name": "傲娇", "description": "嘴硬心软，外冷内热"},
    {"id": "cheerful", "name": "开朗", "description": "阳光积极，乐观向上"},
    {"id": "mysterious", "name": "神秘", "description": "深不可测，行踪莫测"},
    {"id": "cunning", "name": "狡黠", "description": "聪明机智，心思缜密"},
    {"id": "innocent", "name": "天真", "description": "单纯善良，不谙世事"},
    {"id": "brave", "name": "勇敢", "description": "无所畏惧，敢于冒险"},
]


# ============================================================================
# 映射表（用于生成提示词）
# ============================================================================

GENDER_MAP = {
    "男性": "male",
    "女性": "female",
    "未知": "androgynous"
}

AGE_MAP = {
    "儿童": "child",
    "青少年": "teenager",
    "青年": "young adult",
    "中年": "middle-aged",
    "老年": "elderly"
}

STYLE_MAP = {
    "日系动漫风": "anime style, detailed anime art",
    "国风仙侠": "chinese fantasy style, xianxia, ink painting style",
    "写实风格": "realistic, photorealistic, detailed",
    "Q版萌系": "chibi style, cute, kawaii",
    "赛博朋克": "cyberpunk style, neon lights, futuristic",
    "欧美奇幻": "western fantasy style, detailed armor"
}


# ============================================================================
# 辅助函数
# ============================================================================

def get_style_by_id(style_id: str) -> Optional[Dict[str, str]]:
    """根据 ID 获取风格模板"""
    for style in STYLE_TEMPLATES:
        if style["id"] == style_id:
            return style
    return None


def get_style_by_name(name: str) -> Optional[Dict[str, str]]:
    """根据名称获取风格模板"""
    for style in STYLE_TEMPLATES:
        if style["name"] == name:
            return style
    return None


def get_occupation_by_id(occupation_id: str) -> Optional[Dict[str, str]]:
    """根据 ID 获取职业模板"""
    for occ in OCCUPATION_TEMPLATES:
        if occ["id"] == occupation_id:
            return occ
    return None


def get_personality_by_id(personality_id: str) -> Optional[Dict[str, str]]:
    """根据 ID 获取性格模板"""
    for p in PERSONALITY_TEMPLATES:
        if p["id"] == personality_id:
            return p
    return None


def format_style_templates() -> str:
    """格式化风格模板为可读文本"""
    output = "🎨 可用风格模板:\n\n"
    for i, style in enumerate(STYLE_TEMPLATES, 1):
        output += f"  {i}. **{style['name']}** (ID: {style['id']})\n"
        output += f"     {style['description']}\n\n"
    return output


def format_occupation_templates() -> str:
    """格式化职业模板为可读文本"""
    output = "💼 可用职业模板:\n\n"
    for i, occ in enumerate(OCCUPATION_TEMPLATES, 1):
        output += f"  {i}. **{occ['name']}** (ID: {occ['id']})\n"
        output += f"     {occ['description']}\n"
        output += f"     典型服装: {occ['typical_outfit']}\n\n"
    return output


def format_personality_templates() -> str:
    """格式化性格模板为可读文本"""
    output = "💫 可用性格模板:\n\n"
    for i, p in enumerate(PERSONALITY_TEMPLATES, 1):
        output += f"  {i}. **{p['name']}** (ID: {p['id']})\n"
        output += f"     {p['description']}\n\n"
    return output


def format_all_templates() -> str:
    """格式化所有模板概览"""
    output = "[QUEUE] 可用模板概览:\n\n"
    
    output += "🎨 **风格**: "
    output += ", ".join([s['name'] for s in STYLE_TEMPLATES]) + "\n\n"
    
    output += "💼 **职业**: "
    output += ", ".join([o['name'] for o in OCCUPATION_TEMPLATES]) + "\n\n"
    
    output += "👤 **性别**: "
    output += ", ".join([g['name'] for g in GENDER_TEMPLATES]) + "\n\n"
    
    output += "📅 **年龄段**: "
    output += ", ".join([a['name'] for a in AGE_GROUP_TEMPLATES]) + "\n\n"
    
    output += "💫 **性格**: "
    output += ", ".join([p['name'] for p in PERSONALITY_TEMPLATES]) + "\n"
    
    return output

