# -*- coding: utf-8 -*-
"""
🎭 角色创建 Agent

一个能根据用户自然语言指令创建和管理角色的 Agent。

功能:
    1. 查询现有角色库
    2. 根据用户要求创建角色
    3. 自动检查角色信息完整性（名字、风格、职业、服装等）
    4. 生成模板供用户选择
    5. 生成完整角色描述
    6. 保存角色到数据库

使用方式:
    python -m agents.character_creator_agent
    python -m agents.character_creator_agent --interactive  # 交互模式
"""

import os
import sqlite3
import json
import uuid
import hashlib
from typing import Optional, Dict, Any, List
from datetime import datetime

from dotenv import load_dotenv
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

load_dotenv()

# ============================================================================
# 配置
# ============================================================================

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "novel_analysis.db")
DB_PATH = os.path.abspath(DB_PATH)


def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ============================================================================
# 角色模板定义
# ============================================================================

# 风格模板
STYLE_TEMPLATES = [
    {"id": "anime_1", "name": "日系动漫风", "description": "日本动漫典型画风，大眼睛，精致五官，细腻的发丝表现"},
    {"id": "anime_2", "name": "国风仙侠", "description": "中国风仙侠画风，飘逸长袍，水墨质感，古典气质"},
    {"id": "realistic", "name": "写实风格", "description": "接近真实的人物比例和细节，电影级质感"},
    {"id": "chibi", "name": "Q版萌系", "description": "大头小身体，可爱圆润，表情夸张"},
    {"id": "cyberpunk", "name": "赛博朋克", "description": "未来科幻风格，霓虹灯效果，金属质感"},
    {"id": "fantasy", "name": "欧美奇幻", "description": "西方奇幻风格，精致盔甲，魔法元素"},
]

# 职业模板
OCCUPATION_TEMPLATES = [
    {"id": "warrior", "name": "战士/武者", "description": "精通武艺，战斗力强", "typical_outfit": "铠甲、武器"},
    {"id": "mage", "name": "法师/术士", "description": "精通魔法/法术", "typical_outfit": "法袍、法杖"},
    {"id": "assassin", "name": "刺客/暗杀者", "description": "隐秘行动，暗杀技巧", "typical_outfit": "黑色紧身衣、匕首"},
    {"id": "healer", "name": "治愈师/医者", "description": "治愈能力，温和性格", "typical_outfit": "白色长袍、药箱"},
    {"id": "noble", "name": "贵族/皇族", "description": "尊贵身份，优雅气质", "typical_outfit": "华丽服饰、珠宝"},
    {"id": "merchant", "name": "商人", "description": "精明商业头脑", "typical_outfit": "商人服饰、钱袋"},
    {"id": "scholar", "name": "学者/书生", "description": "博学多才，文雅气质", "typical_outfit": "书生袍、书卷"},
    {"id": "adventurer", "name": "冒险者", "description": "探险精神，多才多艺", "typical_outfit": "旅行装、背包"},
    {"id": "cultivator", "name": "修仙者/修炼者", "description": "修炼成仙，超凡脱俗", "typical_outfit": "道袍、飞剑"},
    {"id": "student", "name": "学生", "description": "年轻学子，朝气蓬勃", "typical_outfit": "校服"},
]

# 性别模板
GENDER_TEMPLATES = [
    {"id": "male", "name": "男性", "description": "男性角色"},
    {"id": "female", "name": "女性", "description": "女性角色"},
    {"id": "unknown", "name": "未知/中性", "description": "性别不明或中性角色"},
]

# 年龄段模板
AGE_GROUP_TEMPLATES = [
    {"id": "child", "name": "儿童", "description": "0-12岁", "appearance": "稚嫩，天真"},
    {"id": "teen", "name": "青少年", "description": "13-17岁", "appearance": "青涩，活力"},
    {"id": "young_adult", "name": "青年", "description": "18-30岁", "appearance": "成熟，朝气"},
    {"id": "adult", "name": "中年", "description": "31-50岁", "appearance": "稳重，干练"},
    {"id": "elder", "name": "老年", "description": "50岁以上", "appearance": "睿智，沧桑"},
]

# 性格模板
PERSONALITY_TEMPLATES = [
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
# 数据库工具定义
# ============================================================================

@tool
def query_characters(
    name: Optional[str] = None,
    gender: Optional[str] = None,
    character_type: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    查询现有角色库中的角色
    
    Args:
        name: 角色名（模糊匹配）
        gender: 性别筛选
        character_type: 类型筛选（human/non-human）
        limit: 返回数量限制
        
    Returns:
        角色列表
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        conditions = []
        params = []
        
        if name:
            conditions.append("name LIKE ?")
            params.append(f"%{name}%")
        if gender:
            conditions.append("gender = ?")
            params.append(gender)
        if character_type:
            conditions.append("character_type = ?")
            params.append(character_type)
        
        where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""
        sql = f"""
            SELECT id, name, gender, age_group, character_type, style, tone, prompt,
                   image_status, front_image_url, created_at
            FROM characters
            {where_clause}
            ORDER BY created_at DESC
            LIMIT ?
        """
        params.append(limit)
        
        cursor.execute(sql, params)
        results = cursor.fetchall()
        conn.close()
        
        if not results:
            return "📭 角色库中没有找到符合条件的角色"
        
        output = f"🎭 找到 {len(results)} 个角色:\n\n"
        for row in results:
            status_emoji = "✅" if row['image_status'] == 'completed' else "⏳"
            output += f"  {status_emoji} **{row['name']}**\n"
            output += f"     ID: {row['id']} | 性别: {row['gender'] or '未知'} | 年龄段: {row['age_group'] or '未知'}\n"
            output += f"     类型: {row['character_type'] or '未知'} | 风格: {row['style'] or '未设定'}\n"
            if row['tone']:
                output += f"     性格: {row['tone'][:50]}...\n" if len(row['tone'] or '') > 50 else f"     性格: {row['tone']}\n"
            output += "\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def get_character_detail(character_id: int) -> str:
    """
    获取角色详细信息
    
    Args:
        character_id: 角色ID
        
    Returns:
        角色详细信息
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT * FROM characters WHERE id = ?
        """, (character_id,))
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        output = f"🎭 角色详情: {row['name']}\n"
        output += "=" * 50 + "\n\n"
        output += f"📝 基础信息:\n"
        output += f"   ID: {row['id']}\n"
        output += f"   名称: {row['name']}\n"
        output += f"   性别: {row['gender'] or '未设定'}\n"
        output += f"   年龄段: {row['age_group'] or '未设定'}\n"
        output += f"   类型: {row['character_type'] or '未设定'}\n"
        output += f"\n🎨 外观设定:\n"
        output += f"   风格: {row['style'] or '未设定'}\n"
        output += f"   性格/语调: {row['tone'] or '未设定'}\n"
        output += f"\n📸 绘画信息:\n"
        output += f"   状态: {row['image_status']}\n"
        if row['prompt']:
            output += f"   提示词:\n{row['prompt']}\n"
        if row['front_image_url']:
            output += f"   图片URL: {row['front_image_url']}\n"
        output += f"\n⏰ 时间:\n"
        output += f"   创建时间: {row['created_at']}\n"
        output += f"   更新时间: {row['updated_at']}\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def get_style_templates() -> str:
    """
    获取可用的风格模板列表
    
    Returns:
        风格模板列表
    """
    output = "🎨 可用风格模板:\n\n"
    for i, style in enumerate(STYLE_TEMPLATES, 1):
        output += f"  {i}. **{style['name']}** (ID: {style['id']})\n"
        output += f"     {style['description']}\n\n"
    return output


@tool
def get_occupation_templates() -> str:
    """
    获取可用的职业模板列表
    
    Returns:
        职业模板列表
    """
    output = "💼 可用职业模板:\n\n"
    for i, occ in enumerate(OCCUPATION_TEMPLATES, 1):
        output += f"  {i}. **{occ['name']}** (ID: {occ['id']})\n"
        output += f"     {occ['description']}\n"
        output += f"     典型服装: {occ['typical_outfit']}\n\n"
    return output


@tool
def get_personality_templates() -> str:
    """
    获取可用的性格模板列表
    
    Returns:
        性格模板列表
    """
    output = "💫 可用性格模板:\n\n"
    for i, p in enumerate(PERSONALITY_TEMPLATES, 1):
        output += f"  {i}. **{p['name']}** (ID: {p['id']})\n"
        output += f"     {p['description']}\n\n"
    return output


@tool
def get_all_templates() -> str:
    """
    获取所有可用模板的概览（风格、职业、性别、年龄、性格）
    
    Returns:
        所有模板概览
    """
    output = "📋 可用模板概览:\n\n"
    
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


@tool
def generate_character_description(
    name: str,
    gender: str,
    age_group: str,
    style: str,
    occupation: str,
    personality: str,
    appearance: Optional[str] = None,
    outfit: Optional[str] = None,
    special_features: Optional[str] = None
) -> str:
    """
    根据角色属性生成完整的角色描述和绘画提示词
    
    Args:
        name: 角色名称
        gender: 性别（男性/女性/未知）
        age_group: 年龄段（儿童/青少年/青年/中年/老年）
        style: 绘画风格
        occupation: 职业/身份
        personality: 性格特点
        appearance: 外貌描述（可选）
        outfit: 服装描述（可选）
        special_features: 特殊特征（可选，如疤痕、纹身、异瞳等）
        
    Returns:
        完整的角色描述和绘画提示词
    """
    # 构建中文描述
    description_parts = []
    
    # 基础信息
    description_parts.append(f"【角色名称】{name}")
    description_parts.append(f"【性别】{gender}")
    description_parts.append(f"【年龄段】{age_group}")
    description_parts.append(f"【职业/身份】{occupation}")
    description_parts.append(f"【性格特点】{personality}")
    description_parts.append(f"【绘画风格】{style}")
    
    if appearance:
        description_parts.append(f"【外貌描述】{appearance}")
    if outfit:
        description_parts.append(f"【服装描述】{outfit}")
    if special_features:
        description_parts.append(f"【特殊特征】{special_features}")
    
    # 生成绘画提示词（英文）
    prompt_parts = []
    
    # 性别映射
    gender_map = {"男性": "male", "女性": "female", "未知": "androgynous"}
    gender_en = gender_map.get(gender, gender)
    
    # 年龄映射
    age_map = {
        "儿童": "child",
        "青少年": "teenager",
        "青年": "young adult",
        "中年": "middle-aged",
        "老年": "elderly"
    }
    age_en = age_map.get(age_group, age_group)
    
    # 风格映射
    style_map = {
        "日系动漫风": "anime style, detailed anime art",
        "国风仙侠": "chinese fantasy style, xianxia, ink painting style",
        "写实风格": "realistic, photorealistic, detailed",
        "Q版萌系": "chibi style, cute, kawaii",
        "赛博朋克": "cyberpunk style, neon lights, futuristic",
        "欧美奇幻": "western fantasy style, detailed armor"
    }
    style_en = style_map.get(style, style)
    
    prompt_parts.append(f"1 {gender_en} {age_en}")
    prompt_parts.append(occupation)
    prompt_parts.append(f"personality: {personality}")
    prompt_parts.append(style_en)
    
    if appearance:
        prompt_parts.append(appearance)
    if outfit:
        prompt_parts.append(f"wearing {outfit}")
    if special_features:
        prompt_parts.append(special_features)
    
    prompt_parts.append("high quality, detailed, character design")
    
    prompt = ", ".join(prompt_parts)
    
    output = "✨ 角色描述生成完成！\n\n"
    output += "📝 **角色信息**:\n"
    output += "\n".join(description_parts)
    output += "\n\n"
    output += "🎨 **绘画提示词 (Prompt)**:\n"
    output += f"```\n{prompt}\n```\n\n"
    output += "💡 请确认以上信息是否正确，确认后可以保存到数据库。"
    
    return output


@tool
def save_character(
    name: str,
    gender: str,
    age_group: str,
    style: str,
    tone: str,
    prompt: str,
    character_type: str = "human",
    analysis_id: Optional[int] = None
) -> str:
    """
    保存角色到数据库
    
    Args:
        name: 角色名称
        gender: 性别
        age_group: 年龄段
        style: 绘画风格
        tone: 性格/语调描述
        prompt: 绘画提示词
        character_type: 角色类型（human/non-human）
        analysis_id: 关联的分析ID（可选，默认为1）
        
    Returns:
        保存结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查是否存在同名角色
        cursor.execute("SELECT id FROM characters WHERE name = ?", (name,))
        existing = cursor.fetchone()
        if existing:
            conn.close()
            return f"⚠️ 角色 '{name}' 已存在（ID: {existing['id']}）。如需更新，请使用更新功能。"
        
        # 生成元素ID
        element_id = f"char_{hashlib.md5(name.encode('utf-8')).hexdigest()[:8]}"
        
        # 如果没有指定 analysis_id，尝试获取最新的或创建默认的
        if analysis_id is None:
            cursor.execute("SELECT id FROM novel_analyses ORDER BY id DESC LIMIT 1")
            row = cursor.fetchone()
            if row:
                analysis_id = row['id']
            else:
                # 创建一个默认的分析记录
                cursor.execute("""
                    INSERT INTO novel_analyses (analysis_id, source_file, import_status)
                    VALUES (?, ?, ?)
                """, (f"manual_{uuid.uuid4().hex[:8]}", "手动创建", "imported"))
                analysis_id = cursor.lastrowid
        
        # 插入角色
        cursor.execute("""
            INSERT INTO characters (
                analysis_id, element_id, name, gender, age_group,
                style, tone, prompt, character_type, image_status,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            analysis_id, element_id, name, gender, age_group,
            style, tone, prompt, character_type, "pending",
            datetime.now().isoformat(), datetime.now().isoformat()
        ))
        
        new_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return f"""✅ 角色创建成功！

🎭 **{name}**
   ID: {new_id}
   元素ID: {element_id}
   性别: {gender}
   年龄段: {age_group}
   风格: {style}
   图片状态: pending（等待生成）

💡 提示: 角色已保存，可以使用图像生成功能为角色生成形象图。
"""
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 保存失败: {str(e)}"


@tool
def update_character(
    character_id: int,
    name: Optional[str] = None,
    gender: Optional[str] = None,
    age_group: Optional[str] = None,
    style: Optional[str] = None,
    tone: Optional[str] = None,
    prompt: Optional[str] = None,
    character_type: Optional[str] = None
) -> str:
    """
    更新角色信息
    
    Args:
        character_id: 角色ID
        name: 新名称（可选）
        gender: 新性别（可选）
        age_group: 新年龄段（可选）
        style: 新风格（可选）
        tone: 新性格/语调（可选）
        prompt: 新提示词（可选）
        character_type: 新类型（可选）
        
    Returns:
        更新结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查角色是否存在
        cursor.execute("SELECT * FROM characters WHERE id = ?", (character_id,))
        existing = cursor.fetchone()
        if not existing:
            conn.close()
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        # 构建更新语句
        updates = []
        params = []
        
        if name is not None:
            updates.append("name = ?")
            params.append(name)
        if gender is not None:
            updates.append("gender = ?")
            params.append(gender)
        if age_group is not None:
            updates.append("age_group = ?")
            params.append(age_group)
        if style is not None:
            updates.append("style = ?")
            params.append(style)
        if tone is not None:
            updates.append("tone = ?")
            params.append(tone)
        if prompt is not None:
            updates.append("prompt = ?")
            params.append(prompt)
        if character_type is not None:
            updates.append("character_type = ?")
            params.append(character_type)
        
        if not updates:
            conn.close()
            return "⚠️ 没有提供要更新的字段"
        
        updates.append("updated_at = ?")
        params.append(datetime.now().isoformat())
        params.append(character_id)
        
        sql = f"UPDATE characters SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(sql, params)
        conn.commit()
        conn.close()
        
        return f"✅ 角色 '{existing['name']}' (ID: {character_id}) 更新成功！"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 更新失败: {str(e)}"


@tool
def delete_character(character_id: int, confirm: bool = False) -> str:
    """
    删除角色
    
    Args:
        character_id: 角色ID
        confirm: 确认删除
        
    Returns:
        删除结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查角色是否存在
        cursor.execute("SELECT name FROM characters WHERE id = ?", (character_id,))
        existing = cursor.fetchone()
        if not existing:
            conn.close()
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        if not confirm:
            conn.close()
            return f"⚠️ 确认要删除角色 '{existing['name']}' (ID: {character_id})？请设置 confirm=True 确认删除。"
        
        cursor.execute("DELETE FROM characters WHERE id = ?", (character_id,))
        conn.commit()
        conn.close()
        
        return f"✅ 角色 '{existing['name']}' (ID: {character_id}) 已删除"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 删除失败: {str(e)}"


@tool
def count_characters() -> str:
    """
    统计角色库中的角色数量
    
    Returns:
        角色统计信息
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 总数
        cursor.execute("SELECT COUNT(*) as total FROM characters")
        total = cursor.fetchone()['total']
        
        # 按状态统计
        cursor.execute("""
            SELECT image_status, COUNT(*) as count 
            FROM characters 
            GROUP BY image_status
        """)
        status_stats = cursor.fetchall()
        
        # 按性别统计
        cursor.execute("""
            SELECT gender, COUNT(*) as count 
            FROM characters 
            GROUP BY gender
        """)
        gender_stats = cursor.fetchall()
        
        # 按类型统计
        cursor.execute("""
            SELECT character_type, COUNT(*) as count 
            FROM characters 
            GROUP BY character_type
        """)
        type_stats = cursor.fetchall()
        
        conn.close()
        
        output = f"📊 角色库统计\n\n"
        output += f"🎭 总角色数: {total}\n\n"
        
        output += "📸 按图片状态:\n"
        for row in status_stats:
            status = row['image_status'] or '未知'
            emoji = "✅" if status == 'completed' else "⏳" if status == 'pending' else "🔄"
            output += f"   {emoji} {status}: {row['count']}\n"
        
        output += "\n👤 按性别:\n"
        for row in gender_stats:
            gender = row['gender'] or '未设定'
            output += f"   • {gender}: {row['count']}\n"
        
        output += "\n🏷️ 按类型:\n"
        for row in type_stats:
            ctype = row['character_type'] or '未设定'
            output += f"   • {ctype}: {row['count']}\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 统计错误: {str(e)}"


# ============================================================================
# Agent 创建
# ============================================================================

# 所有角色工具
CHARACTER_TOOLS = [
    query_characters,
    get_character_detail,
    get_style_templates,
    get_occupation_templates,
    get_personality_templates,
    get_all_templates,
    generate_character_description,
    save_character,
    update_character,
    delete_character,
    count_characters,
]


SYSTEM_PROMPT = """你是一个专业的角色创建助手，可以帮助用户创建和管理角色。

## 你的能力

### 查询工具
- query_characters: 查询现有角色库
- get_character_detail: 获取角色详情
- count_characters: 统计角色数量

### 模板工具
- get_style_templates: 获取风格模板
- get_occupation_templates: 获取职业模板
- get_personality_templates: 获取性格模板
- get_all_templates: 获取所有模板概览

### 创建工具
- generate_character_description: 生成角色描述和提示词
- save_character: 保存角色到数据库
- update_character: 更新角色信息
- delete_character: 删除角色

## 角色创建流程

当用户要求创建角色时，请按以下流程操作：

1. **收集信息**: 确认角色是否有以下关键信息：
   - 名字 (必须)
   - 性别 (男性/女性/未知)
   - 年龄段 (儿童/青少年/青年/中年/老年)
   - 绘画风格 (日系动漫/国风仙侠/写实/Q版等)
   - 职业/身份
   - 性格特点
   - 服装描述 (可选)
   - 外貌特征 (可选)
   - 特殊特征 (可选，如疤痕、纹身、异瞳等)

2. **提供模板**: 如果用户缺少某些信息，主动展示相关模板供用户选择。
   - 例如用户说"帮我创建一个男性角色"，你应该展示风格、职业、性格模板让用户选择。

3. **生成描述**: 信息收集完整后，使用 generate_character_description 生成完整描述。

4. **确认保存**: 展示生成的角色描述，询问用户是否满意。
   - 如果满意，使用 save_character 保存到数据库
   - 如果不满意，根据用户反馈修改

5. **完成提示**: 保存成功后，告知用户角色已创建，并提示可以进行后续操作。

## 回答风格

- 使用中文回答
- 友好、专业
- 用 emoji 增强可读性
- 主动引导用户完善角色信息
- 对于模糊的要求，提供选项而非自己决定

## 示例对话

用户: 帮我创建一个女剑客
助手: 好的！让我们一起创建一个女剑客角色 ⚔️

目前我已知道：
- 性别：女性
- 职业：剑客

还需要确认以下信息：
1. **角色名称**：你想给她起什么名字？
2. **年龄段**：儿童/青少年/青年/中年/老年？
3. **绘画风格**：日系动漫风/国风仙侠/写实风格/Q版萌系/赛博朋克/欧美奇幻？
4. **性格特点**：冷酷/温暖/傲娇/开朗/神秘/狡黠/天真/勇敢？

请告诉我这些信息，或者我可以展示详细的模板供你选择～
"""


def create_character_creator_agent(checkpointer=None):
    """
    创建角色创建 Agent
    
    Args:
        checkpointer: LangGraph checkpointer 用于持久化对话状态（可选）
    
    Returns:
        (agent, checkpointer) 元组
    """
    from agents.llm_config import create_llm
    from deepagents import create_deep_agent
    
    model = create_llm()
    
    if checkpointer is None:
        checkpointer = InMemorySaver()
    
    agent = create_deep_agent(
        model=model,
        tools=CHARACTER_TOOLS,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=checkpointer,
    )
    print("🚀 角色创建 Agent 已启动（带记忆功能）")
    return agent, checkpointer


def run_agent(query: str, agent=None, thread_id: str = None, config: dict = None):
    """
    运行 Agent 执行查询
    
    Args:
        query: 用户查询
        agent: Agent 实例
        thread_id: 对话线程 ID
        config: 自定义配置
        
    Returns:
        Agent 回复
    """
    if agent is None:
        agent, _ = create_character_creator_agent()
    
    if config is None:
        config = {}
    if thread_id and "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id}
    
    result = agent.invoke(
        {"messages": [{"role": "user", "content": query}]},
        config=config
    )
    
    if "messages" in result:
        return result["messages"][-1].content
    return str(result)


def run_agent_stream(query: str, agent=None, thread_id: str = None, config: dict = None):
    """
    流式运行 Agent
    
    Args:
        query: 用户查询
        agent: Agent 实例
        thread_id: 对话线程 ID
        config: 自定义配置
        
    Yields:
        流式输出的内容块
    """
    if agent is None:
        agent, _ = create_character_creator_agent()
    
    if config is None:
        config = {}
    if thread_id and "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id}
    
    for chunk, metadata in agent.stream(
        {"messages": [{"role": "user", "content": query}]},
        config=config,
        stream_mode="messages",
    ):
        if hasattr(chunk, 'content') and chunk.content:
            if metadata.get("langgraph_node") in ["agent", "model"]:
                yield chunk.content


def interactive_mode(stream: bool = True):
    """
    交互模式
    
    Args:
        stream: 是否使用流式输出
    """
    from agents.llm_config import get_current_model
    
    print("\n" + "=" * 60)
    print("🎭 角色创建 Agent 交互模式")
    if stream:
        print("🌊 流式输出已启用")
    print("🧠 对话记忆已启用")
    print("=" * 60)
    print(f"数据库: {DB_PATH}")
    print("\n可用命令:")
    print("  'exit' 或 'quit' - 退出")
    print("  'clear' 或 '清空' - 开启新对话")
    print("  'templates' 或 '模板' - 查看所有模板")
    print("  'list' 或 '列表' - 查看角色库")
    print("=" * 60 + "\n")
    
    agent, checkpointer = create_character_creator_agent()
    
    model_name = get_current_model()
    print(f"🤖 当前模型: {model_name}")
    
    thread_id = f"character_session_{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}
    print(f"📝 对话 ID: {thread_id}")
    
    while True:
        try:
            query = input("\n🧑 你: ").strip()
            
            if query.lower() in ['exit', 'quit', '退出']:
                print("👋 再见!")
                break
            
            if query.lower() in ['clear', '清空']:
                thread_id = f"character_session_{uuid.uuid4().hex[:8]}"
                config = {"configurable": {"thread_id": thread_id}}
                print(f"🗑️ 已开启新对话! 新对话 ID: {thread_id}")
                continue
            
            if query.lower() in ['templates', '模板']:
                query = "请展示所有可用的角色模板"
            
            if query.lower() in ['list', '列表']:
                query = "请查询角色库中的所有角色"
            
            if not query:
                continue
            
            print("\n🤖 助手: ", end="", flush=True)
            
            if stream:
                for content in run_agent_stream(query, agent, config=config):
                    print(content, end="", flush=True)
                print()
            else:
                response = run_agent(query, agent, config=config)
                print(response)
            
        except KeyboardInterrupt:
            print("\n👋 再见!")
            break
        except Exception as e:
            import traceback
            print(f"\n❌ 错误: {str(e)}")
            traceback.print_exc()


# ============================================================================
# 主函数
# ============================================================================

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="角色创建 Agent")
    parser.add_argument("--query", "-q", type=str, help="执行单次查询")
    parser.add_argument("--interactive", "-i", action="store_true", help="交互模式")
    parser.add_argument("--no-stream", action="store_true", help="禁用流式输出")
    parser.add_argument("--test", action="store_true", help="运行测试")
    
    args = parser.parse_args()
    
    if args.test:
        print("🧪 测试角色工具...\n")
        
        print("1. 统计角色数量:")
        print(count_characters.invoke({}))
        print()
        
        print("2. 查看所有模板:")
        print(get_all_templates.invoke({}))
        print()
        
        print("3. 查询角色库:")
        print(query_characters.invoke({"limit": 5}))
        
    elif args.query:
        temp_thread_id = f"query_{uuid.uuid4().hex[:8]}"
        if args.no_stream:
            response = run_agent(args.query, thread_id=temp_thread_id)
            print(response)
        else:
            for content in run_agent_stream(args.query, thread_id=temp_thread_id):
                print(content, end="", flush=True)
            print()
        
    elif args.interactive:
        interactive_mode(stream=not args.no_stream)
        
    else:
        parser.print_help()
        print("\n示例:")
        print("  python -m agents.character_creator_agent --test")
        print("  python -m agents.character_creator_agent -q '查看角色库'")
        print("  python -m agents.character_creator_agent -i  # 交互模式")
        print("  python -m agents.character_creator_agent -q '帮我创建一个女剑客角色'")


if __name__ == "__main__":
    main()

