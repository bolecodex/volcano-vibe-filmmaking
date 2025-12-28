"""
🎨 角色视觉提示词生成器

提供便捷的角色肖像绘画提示词生成功能：
- 支持中英文提示词
- 支持多种风格（动漫、写实、插画等）
- 支持肖像和全身两种模式
"""

from typing import Dict, List, Optional, Any
from core.domain import Character, VisualProfile


# 风格模板
STYLE_TEMPLATES = {
    "anime": {
        "cn": "动漫风格，精致的线条，鲜明的色彩",
        "en": "anime style, clean lineart, vibrant colors",
    },
    "realistic": {
        "cn": "写实风格，细腻的光影，高清细节",
        "en": "realistic style, detailed lighting, high definition",
    },
    "illustration": {
        "cn": "插画风格，艺术感，柔和色调",
        "en": "illustration style, artistic, soft colors",
    },
    "manga": {
        "cn": "日漫风格，黑白线稿，表情丰富",
        "en": "manga style, black and white, expressive",
    },
    "novel_cover": {
        "cn": "小说封面风格，大气磅礴，氛围感强",
        "en": "novel cover style, epic, atmospheric",
    },
    "game_art": {
        "cn": "游戏美术风格，精致立绘，人物设定",
        "en": "game art style, detailed character design, concept art",
    },
}

# 构图模板
COMPOSITION_TEMPLATES = {
    "portrait": {
        "cn": "半身肖像，正面或3/4侧面，柔和光线",
        "en": "portrait, front or 3/4 view, soft lighting",
    },
    "full_body": {
        "cn": "全身立绘，展示服装和姿态",
        "en": "full body, showing outfit and posture",
    },
    "bust": {
        "cn": "胸像，聚焦面部特征",
        "en": "bust shot, focus on facial features",
    },
    "action": {
        "cn": "动态姿势，展示角色能力",
        "en": "action pose, showcasing abilities",
    },
}


def generate_prompt_for_character(
    character: Character,
    style: str = "anime",
    composition: str = "portrait",
    additional_tags: List[str] = None,
    negative_prompt: bool = True,
) -> Dict[str, str]:
    """
    为角色生成完整的绘画提示词
    
    Args:
        character: 角色对象
        style: 风格（anime/realistic/illustration/manga/novel_cover/game_art）
        composition: 构图（portrait/full_body/bust/action）
        additional_tags: 额外的标签
        negative_prompt: 是否生成反向提示词
        
    Returns:
        包含中英文提示词的字典
    """
    result = {}
    
    # 获取基础提示词
    if character.visual_profile and not character.visual_profile.is_empty():
        base_cn = character.visual_profile.generate_portrait_prompt(
            character.name, character.gender
        )
        base_en = character.visual_profile.generate_portrait_prompt_en(
            character.name, character.gender
        )
    else:
        prompts = character.generate_visual_prompts()
        base_cn = prompts.get("portrait_cn", "")
        base_en = prompts.get("portrait_en", "")
    
    # 添加风格
    style_template = STYLE_TEMPLATES.get(style, STYLE_TEMPLATES["anime"])
    comp_template = COMPOSITION_TEMPLATES.get(composition, COMPOSITION_TEMPLATES["portrait"])
    
    # 组合提示词
    parts_cn = [base_cn, style_template["cn"], comp_template["cn"]]
    parts_en = [base_en, style_template["en"], comp_template["en"]]
    
    # 添加额外标签
    if additional_tags:
        parts_cn.extend(additional_tags)
        parts_en.extend(additional_tags)
    
    result["prompt_cn"] = "，".join(filter(None, parts_cn))
    result["prompt_en"] = ", ".join(filter(None, parts_en))
    
    # 生成反向提示词
    if negative_prompt:
        result["negative_prompt_cn"] = "低质量，模糊，变形，多余的手指，解剖错误，丑陋，水印"
        result["negative_prompt_en"] = (
            "low quality, blurry, deformed, extra fingers, bad anatomy, "
            "ugly, watermark, signature, text"
        )
    
    return result


def generate_character_sheet_prompt(
    character: Character,
    style: str = "game_art",
) -> Dict[str, str]:
    """
    生成角色设定表风格的提示词（展示多个角度和表情）
    
    Args:
        character: 角色对象
        style: 风格
        
    Returns:
        提示词字典
    """
    base_prompt = generate_prompt_for_character(
        character,
        style=style,
        composition="full_body",
    )
    
    # 添加角色设定表特有元素
    sheet_cn = (
        f"{base_prompt['prompt_cn']}，"
        "角色设定表，多视图（正面、侧面、背面），"
        "表情变化，服装细节，白色背景"
    )
    sheet_en = (
        f"{base_prompt['prompt_en']}, "
        "character sheet, multiple views (front, side, back), "
        "expression variations, outfit details, white background"
    )
    
    return {
        "prompt_cn": sheet_cn,
        "prompt_en": sheet_en,
        "negative_prompt_cn": base_prompt.get("negative_prompt_cn", ""),
        "negative_prompt_en": base_prompt.get("negative_prompt_en", ""),
    }


def batch_generate_prompts(
    characters: List[Character],
    style: str = "anime",
    composition: str = "portrait",
) -> List[Dict[str, Any]]:
    """
    批量生成多个角色的提示词
    
    Args:
        characters: 角色列表
        style: 风格
        composition: 构图
        
    Returns:
        包含角色名和提示词的列表
    """
    results = []
    for char in characters:
        prompts = generate_prompt_for_character(char, style, composition)
        results.append({
            "name": char.name,
            "gender": char.gender,
            "type": char.character_type.value,
            **prompts
        })
    return results


def generate_prompt_from_visual_profile(
    visual_profile: VisualProfile,
    name: str,
    gender: str = None,
    style: str = "anime",
) -> Dict[str, str]:
    """
    从 VisualProfile 对象直接生成提示词
    
    Args:
        visual_profile: 视觉档案
        name: 角色名
        gender: 性别
        style: 风格
        
    Returns:
        提示词字典
    """
    base_cn = visual_profile.generate_portrait_prompt(name, gender)
    base_en = visual_profile.generate_portrait_prompt_en(name, gender)
    
    style_template = STYLE_TEMPLATES.get(style, STYLE_TEMPLATES["anime"])
    
    return {
        "prompt_cn": f"{base_cn}，{style_template['cn']}",
        "prompt_en": f"{base_en}, {style_template['en']}",
        "negative_prompt_cn": "低质量，模糊，变形，多余的手指，解剖错误",
        "negative_prompt_en": "low quality, blurry, deformed, extra fingers, bad anatomy",
    }


# 便捷函数：创建空白视觉档案并手动填充
def create_visual_profile_template() -> Dict[str, Any]:
    """
    创建一个视觉档案模板，方便手动填写
    
    Returns:
        视觉档案字典模板
    """
    return {
        "age_range": None,           # 年龄段: "20-25", "30-35", "中年", "老年"
        "height": None,              # 身高: "高挑", "中等", "娇小"
        "build": None,               # 体型: "纤细", "匀称", "魁梧", "肥胖"
        "skin_tone": None,           # 肤色: "白皙", "小麦色", "古铜色"
        "face_shape": None,          # 脸型: "瓜子脸", "圆脸", "方脸", "鹅蛋脸"
        "eyes": None,                # 眼睛特征: "明亮有神", "狭长锐利", "圆润天真"
        "eye_color": None,           # 眼睛颜色: "黑色", "棕色", "蓝色"
        "nose": None,                # 鼻子: "挺拔", "圆润", "高鼻梁"
        "lips": None,                # 嘴唇: "薄唇", "饱满", "樱桃小口"
        "distinguishing_marks": [],  # 特殊标记: 疤痕、痣、纹身
        "hair_length": None,         # 发长: "长发", "中长发", "短发", "光头"
        "hair_style": None,          # 发型: "马尾", "披肩", "丸子头", "寸头"
        "hair_color": None,          # 发色: "黑色", "棕色", "白发", "挑染"
        "default_outfit": None,      # 默认服装: "白大褂", "西装", "便装"
        "outfit_style": None,        # 穿衣风格: "职业", "休闲", "战斗装"
        "accessories": [],           # 配饰: "眼镜", "耳环", "项链"
        "aura": None,                # 气质: "温柔", "冷峻", "阳光", "阴郁"
        "typical_expression": None,  # 典型表情: "微笑", "严肃", "忧郁"
        "posture": None,             # 体态: "挺拔", "慵懒", "战斗姿态"
    }

