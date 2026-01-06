# 📦 数据库工具类设计方案 v1.0

> 日期: 2026-01-05  
> 基于: [数据库重构方案 v2.0](./database_refactor_proposal.md)  
> 状态: 待评审

---

## 一、设计概述

本方案定义与数据库重构方案 v2.0 配套的 **LangChain 工具类**，供 AI Agent 调用以完成项目管理、实体操作、素材管理等任务。

### 1.1 设计原则

1. **符合 LangChain 规范**: 使用 `@tool` 装饰器，提供清晰的 docstring
2. **项目上下文绑定**: 工厂函数生成绑定 `project_id` 的工具实例
3. **统一返回格式**: JSON 或 Markdown 格式化的字符串
4. **CRUD 完整性**: 每个实体提供 Create/Read/Update/Delete/Query 操作
5. **批量操作支持**: 高频操作支持批量处理

### 1.2 工具分类

```
┌─────────────────────────────────────────────────────────────────────┐
│                          工具模块架构                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  📁 core/                                                            │
│     └── base_tools.py          # 数据库连接、上下文管理               │
│                                                                      │
│  📁 tools/                                                           │
│     ├── project_tools.py       # 项目管理 (7 个工具)                  │
│     ├── character_tools.py     # 角色管理 (10 个工具)                 │
│     ├── prop_tools.py          # 道具管理 (7 个工具)                  │
│     ├── scene_tools.py         # 场景管理 (8 个工具)                  │
│     ├── shot_tools.py          # 分镜管理 (10 个工具)                 │
│     ├── relation_tools.py      # 关联管理 (8 个工具)                  │
│     ├── asset_tools.py         # 素材管理 (12 个工具)                 │
│     ├── style_tools.py         # 风格管理 (6 个工具)                  │
│     └── public_library_tools.py # 公共库管理 (12 个工具)              │
│                                                                      │
│  📁 factories/                                                       │
│     └── tool_factory.py        # 工具工厂，批量创建绑定工具            │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 二、基础设施层

### 2.1 base_tools.py - 核心基础设施

```python
# -*- coding: utf-8 -*-
"""
🔧 核心基础设施

数据库连接、项目上下文管理
"""

import os
import sqlite3
from typing import Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import uuid

# 数据库路径配置
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "novel_project.db")
DB_PATH = os.path.abspath(DB_PATH)


def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")  # 启用外键约束
    return conn


@dataclass
class ProjectContext:
    """项目上下文"""
    project_id: str       # UUID 字符串
    db_id: int            # 数据库主键 ID
    name: Optional[str] = None


# 模块级别的当前上下文
_current_context: Optional[ProjectContext] = None


def resolve_project_id(project_id: str) -> Optional[Tuple[int, str]]:
    """
    将 project_id (UUID) 解析为数据库 ID
    
    Returns:
        (db_id, name) 元组，不存在返回 None
    """
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT id, name FROM projects WHERE project_id = ?",
            (project_id,)
        )
        row = cursor.fetchone()
        return (row['id'], row['name']) if row else None
    finally:
        conn.close()


def set_project_context(project_id: str) -> bool:
    """设置当前项目上下文"""
    global _current_context
    result = resolve_project_id(project_id)
    if result:
        db_id, name = result
        _current_context = ProjectContext(project_id=project_id, db_id=db_id, name=name)
        return True
    return False


def get_project_context() -> Optional[ProjectContext]:
    """获取当前项目上下文"""
    return _current_context


def get_current_db_id() -> Optional[int]:
    """获取当前项目的数据库 ID"""
    return _current_context.db_id if _current_context else None


def get_current_project_id() -> Optional[str]:
    """获取当前项目的 UUID"""
    return _current_context.project_id if _current_context else None


def generate_uuid() -> str:
    """生成 UUID"""
    return str(uuid.uuid4())


def now_iso() -> str:
    """当前时间 ISO 格式"""
    return datetime.now().isoformat()
```

---

## 三、项目管理工具 (project_tools.py)

### 3.1 工具清单

| 序号 | 工具名称 | 功能 | 参数 |
|------|----------|------|------|
| 1 | `create_project` | 创建新项目 | name, description, source_type, source_file |
| 2 | `get_project_info` | 获取项目基本信息 | project_id (可选) |
| 3 | `update_project` | 更新项目信息 | name, description, status, cover_image_url |
| 4 | `delete_project` | 删除项目 | project_id, confirm |
| 5 | `list_projects` | 列出所有项目 | status, limit |
| 6 | `get_project_stats` | 获取项目统计 | - |
| 7 | `update_project_meta` | 更新项目元数据 | genre, synopsis, themes, era, world_setting |

### 3.2 工具详细设计

```python
# -*- coding: utf-8 -*-
"""
📁 项目管理工具

项目的创建、查询、更新、删除
"""

import json
from typing import Optional, List

from langchain_core.tools import tool

from .base_tools import (
    get_db, get_current_db_id, get_current_project_id,
    set_project_context, generate_uuid, now_iso
)


@tool
def create_project(
    name: str,
    description: str = "",
    source_type: str = "original",
    source_file: str = ""
) -> str:
    """
    创建新项目
    
    Args:
        name: 项目名称
        description: 项目描述/概要
        source_type: 来源类型 (novel/original/import)
        source_file: 源文件路径（仅 novel/import 类型需要）
        
    Returns:
        创建结果（JSON格式）
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        project_id = generate_uuid()
        now = now_iso()
        
        cursor.execute("""
            INSERT INTO projects (
                project_id, name, description, source_type, 
                source_file, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            project_id, name, description, source_type,
            source_file, "draft", now, now
        ))
        
        db_id = cursor.lastrowid
        
        # 创建默认的 project_meta 记录
        cursor.execute("""
            INSERT INTO project_meta (project_id, created_at, updated_at)
            VALUES (?, ?, ?)
        """, (db_id, now, now))
        
        # 创建默认的 style_anchors 记录
        cursor.execute("""
            INSERT INTO style_anchors (project_id, created_at, updated_at)
            VALUES (?, ?, ?)
        """, (db_id, now, now))
        
        conn.commit()
        
        # 设置为当前项目
        set_project_context(project_id)
        
        return json.dumps({
            "success": True,
            "message": f"项目 '{name}' 创建成功",
            "project_id": project_id,
            "db_id": db_id
        }, ensure_ascii=False)
    except Exception as e:
        conn.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        conn.close()


@tool
def get_project_info(project_id: Optional[str] = None) -> str:
    """
    获取项目基本信息
    
    Args:
        project_id: 项目 UUID（可选，默认使用当前项目）
        
    Returns:
        项目信息（Markdown格式）
    """
    # 确定要查询的项目
    if project_id:
        set_project_context(project_id)
    
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未指定项目"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT p.*, pm.genre, pm.synopsis, pm.era, pm.world_setting,
                   sa.base_style, sa.style_prompt
            FROM projects p
            LEFT JOIN project_meta pm ON p.id = pm.project_id
            LEFT JOIN style_anchors sa ON p.id = sa.project_id
            WHERE p.id = ?
        """, (db_id,))
        
        row = cursor.fetchone()
        if not row:
            return "❌ 项目不存在"
        
        output = f"📚 项目信息: {row['name']}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 Project ID: {row['project_id']}\n"
        output += f"📝 描述: {row['description'] or '无'}\n"
        output += f"📂 来源: {row['source_type']}\n"
        output += f"📊 状态: {row['status']}\n"
        output += f"\n📖 元数据:\n"
        output += f"   类型: {row['genre'] or '未设置'}\n"
        output += f"   时代: {row['era'] or '未设置'}\n"
        output += f"   世界观: {(row['world_setting'] or '未设置')[:50]}...\n"
        output += f"\n🎨 风格:\n"
        output += f"   基础风格: {row['base_style'] or '未设置'}\n"
        output += f"\n⏰ 创建时间: {row['created_at']}\n"
        output += f"⏰ 更新时间: {row['updated_at']}\n"
        
        return output
    finally:
        conn.close()


@tool
def update_project(
    name: Optional[str] = None,
    description: Optional[str] = None,
    status: Optional[str] = None,
    cover_image_url: Optional[str] = None,
    cover_image_path: Optional[str] = None
) -> str:
    """
    更新项目信息
    
    Args:
        name: 新名称（可选）
        description: 新描述（可选）
        status: 新状态 draft/active/completed/archived（可选）
        cover_image_url: 封面图URL（可选）
        cover_image_path: 封面图本地路径（可选）
        
    Returns:
        更新结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        updates = []
        params = []
        
        if name is not None:
            updates.append("name = ?")
            params.append(name)
        if description is not None:
            updates.append("description = ?")
            params.append(description)
        if status is not None:
            if status not in ("draft", "active", "completed", "archived"):
                return "❌ status 必须是 draft/active/completed/archived"
            updates.append("status = ?")
            params.append(status)
        if cover_image_url is not None:
            updates.append("cover_image_url = ?")
            params.append(cover_image_url)
        if cover_image_path is not None:
            updates.append("cover_image_path = ?")
            params.append(cover_image_path)
        
        if not updates:
            return "⚠️ 没有提供要更新的字段"
        
        updates.append("updated_at = ?")
        params.append(now_iso())
        params.append(db_id)
        
        sql = f"UPDATE projects SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(sql, params)
        conn.commit()
        
        return "✅ 项目信息更新成功"
    except Exception as e:
        conn.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        conn.close()


@tool
def delete_project(project_id: str, confirm: bool = False) -> str:
    """
    删除项目（会同时删除所有关联数据）
    
    Args:
        project_id: 项目 UUID
        confirm: 确认删除（必须为 True 才能删除）
        
    Returns:
        删除结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute(
            "SELECT id, name FROM projects WHERE project_id = ?",
            (project_id,)
        )
        row = cursor.fetchone()
        if not row:
            return f"❌ 未找到项目: {project_id}"
        
        if not confirm:
            return f"⚠️ 确认删除项目 '{row['name']}'？此操作不可逆！请设置 confirm=True"
        
        # 级联删除会自动处理关联表
        cursor.execute("DELETE FROM projects WHERE id = ?", (row['id'],))
        conn.commit()
        
        return f"✅ 项目 '{row['name']}' 已删除"
    except Exception as e:
        conn.rollback()
        return f"❌ 删除失败: {str(e)}"
    finally:
        conn.close()


@tool
def list_projects(
    status: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    列出所有项目
    
    Args:
        status: 状态筛选 draft/active/completed/archived
        limit: 返回数量限制
        
    Returns:
        项目列表
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        if status:
            cursor.execute("""
                SELECT project_id, name, description, status, 
                       source_type, created_at
                FROM projects 
                WHERE status = ?
                ORDER BY updated_at DESC
                LIMIT ?
            """, (status, limit))
        else:
            cursor.execute("""
                SELECT project_id, name, description, status,
                       source_type, created_at
                FROM projects 
                ORDER BY updated_at DESC
                LIMIT ?
            """, (limit,))
        
        results = cursor.fetchall()
        
        if not results:
            return "📭 暂无项目"
        
        output = f"📚 项目列表 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        status_emoji = {
            "draft": "📝",
            "active": "🚀",
            "completed": "✅",
            "archived": "📦"
        }
        
        for row in results:
            emoji = status_emoji.get(row['status'], "📄")
            output += f"{emoji} **{row['name']}**\n"
            output += f"   ID: {row['project_id'][:8]}...\n"
            output += f"   状态: {row['status']} | 来源: {row['source_type']}\n"
            if row['description']:
                desc = row['description'][:40] + '...' if len(row['description']) > 40 else row['description']
                output += f"   📝 {desc}\n"
            output += "\n"
        
        return output
    finally:
        conn.close()


@tool
def get_project_stats() -> str:
    """
    获取当前项目的统计信息
    
    Returns:
        统计数据
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        stats = {}
        
        # 角色数量
        cursor.execute("SELECT COUNT(*) as c FROM characters WHERE project_id = ?", (db_id,))
        stats['characters'] = cursor.fetchone()['c']
        
        # 道具数量
        cursor.execute("SELECT COUNT(*) as c FROM props WHERE project_id = ?", (db_id,))
        stats['props'] = cursor.fetchone()['c']
        
        # 场景数量
        cursor.execute("SELECT COUNT(*) as c FROM scenes WHERE project_id = ?", (db_id,))
        stats['scenes'] = cursor.fetchone()['c']
        
        # 分镜数量
        cursor.execute("""
            SELECT COUNT(*) as c FROM shots sh
            JOIN scenes sc ON sh.scene_id = sc.id
            WHERE sc.project_id = ?
        """, (db_id,))
        stats['shots'] = cursor.fetchone()['c']
        
        # 素材统计
        cursor.execute("""
            SELECT asset_type, status, COUNT(*) as c 
            FROM assets 
            WHERE project_id = ? AND is_current = 1
            GROUP BY asset_type, status
        """, (db_id,))
        
        asset_stats = {}
        for row in cursor.fetchall():
            key = f"{row['asset_type']}_{row['status']}"
            asset_stats[key] = row['c']
        
        output = "📊 项目统计\n"
        output += "=" * 50 + "\n\n"
        output += f"🎭 角色: {stats['characters']}\n"
        output += f"🔧 道具: {stats['props']}\n"
        output += f"🎬 场景: {stats['scenes']}\n"
        output += f"🎞️ 分镜: {stats['shots']}\n"
        output += f"\n📸 素材统计:\n"
        output += f"   图片 ✅完成: {asset_stats.get('image_completed', 0)}\n"
        output += f"   图片 ⏳生成中: {asset_stats.get('image_generating', 0)}\n"
        output += f"   图片 ⏸待生成: {asset_stats.get('image_pending', 0)}\n"
        output += f"   视频 ✅完成: {asset_stats.get('video_completed', 0)}\n"
        output += f"   音频 ✅完成: {asset_stats.get('audio_completed', 0)}\n"
        
        return output
    finally:
        conn.close()


@tool
def update_project_meta(
    genre: Optional[str] = None,
    target_audience: Optional[str] = None,
    tone: Optional[str] = None,
    era: Optional[str] = None,
    world_setting: Optional[str] = None,
    synopsis: Optional[str] = None,
    themes: Optional[str] = None,
    default_aspect_ratio: Optional[str] = None
) -> str:
    """
    更新项目元数据
    
    Args:
        genre: 题材类型（如：玄幻/武侠/都市/科幻）
        target_audience: 目标受众
        tone: 基调（如：热血/轻松/黑暗/治愈）
        era: 时代背景
        world_setting: 世界观设定
        synopsis: 故事概要
        themes: 主题标签（逗号分隔）
        default_aspect_ratio: 默认画面比例 (16:9/9:16/1:1/4:3/3:4)
        
    Returns:
        更新结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        updates = []
        params = []
        
        if genre is not None:
            updates.append("genre = ?")
            params.append(genre)
        if target_audience is not None:
            updates.append("target_audience = ?")
            params.append(target_audience)
        if tone is not None:
            updates.append("tone = ?")
            params.append(tone)
        if era is not None:
            updates.append("era = ?")
            params.append(era)
        if world_setting is not None:
            updates.append("world_setting = ?")
            params.append(world_setting)
        if synopsis is not None:
            updates.append("synopsis = ?")
            params.append(synopsis)
        if themes is not None:
            # 转换为 JSON 数组
            import json
            themes_list = [t.strip() for t in themes.split(",")]
            updates.append("themes_json = ?")
            params.append(json.dumps(themes_list, ensure_ascii=False))
        if default_aspect_ratio is not None:
            if default_aspect_ratio not in ("16:9", "9:16", "1:1", "4:3", "3:4"):
                return "❌ default_aspect_ratio 必须是 16:9/9:16/1:1/4:3/3:4"
            updates.append("default_aspect_ratio = ?")
            params.append(default_aspect_ratio)
        
        if not updates:
            return "⚠️ 没有提供要更新的字段"
        
        updates.append("updated_at = ?")
        params.append(now_iso())
        params.append(db_id)
        
        sql = f"UPDATE project_meta SET {', '.join(updates)} WHERE project_id = ?"
        cursor.execute(sql, params)
        conn.commit()
        
        return "✅ 项目元数据更新成功"
    except Exception as e:
        conn.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        conn.close()


# 工具列表导出
PROJECT_TOOLS = [
    create_project,
    get_project_info,
    update_project,
    delete_project,
    list_projects,
    get_project_stats,
    update_project_meta,
]
```

---

## 四、角色管理工具 (character_tools.py)

### 4.1 工具清单

| 序号 | 工具名称 | 功能 | 参数 |
|------|----------|------|------|
| 1 | `create_character` | 创建角色 | name, gender, age, role_type, personality, appearance, prompt... |
| 2 | `get_character` | 获取角色详情 | character_id |
| 3 | `update_character` | 更新角色 | character_id, 各字段 |
| 4 | `delete_character` | 删除角色 | character_id, confirm |
| 5 | `query_characters` | 查询角色列表 | name, role_type, gender, limit |
| 6 | `count_characters` | 角色统计 | role_type, gender |
| 7 | `add_character_alias` | 添加角色别名 | character_id, alias |
| 8 | `set_character_voice` | 设置角色语音 | character_id, voice_id, voice_description |
| 9 | `import_from_public` | 从公共库导入角色 | public_character_id |
| 10 | `publish_to_public` | 发布角色到公共库 | character_id |

### 4.2 工具详细设计

```python
# -*- coding: utf-8 -*-
"""
🎭 角色管理工具

角色的增删改查工具
"""

import json
from typing import Optional

from langchain_core.tools import tool

from .base_tools import get_db, get_current_db_id, now_iso


@tool
def create_character(
    name: str,
    gender: str = "未知",
    age: str = "",
    role_type: str = "minor",
    personality: str = "",
    appearance: str = "",
    background: str = "",
    abilities: str = "",
    prompt: str = ""
) -> str:
    """
    创建新角色
    
    Args:
        name: 角色名称（必填）
        gender: 性别（男/女/未知）
        age: 年龄/年龄段（如：18岁/青年/少年）
        role_type: 角色类型 (protagonist/supporting/minor/extra)
        personality: 性格特点
        appearance: 外貌描述
        background: 背景故事
        abilities: 能力/技能
        prompt: 绘画提示词
        
    Returns:
        创建结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 检查是否存在同名角色
        cursor.execute(
            "SELECT id FROM characters WHERE project_id = ? AND name = ?",
            (db_id, name)
        )
        if cursor.fetchone():
            return f"⚠️ 角色 '{name}' 已存在，请使用 update_character 更新"
        
        now = now_iso()
        cursor.execute("""
            INSERT INTO characters (
                project_id, name, gender, age, role_type,
                personality, appearance, background, abilities, prompt,
                sort_order, is_visible, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            db_id, name, gender, age, role_type,
            personality, appearance, background, abilities, prompt,
            0, 1, now, now
        ))
        
        new_id = cursor.lastrowid
        conn.commit()
        
        role_labels = {
            "protagonist": "主角",
            "supporting": "配角",
            "minor": "次要角色",
            "extra": "群演"
        }
        
        return f"""✅ 角色创建成功！

🎭 **{name}**
   ID: {new_id}
   类型: {role_labels.get(role_type, role_type)}
   性别: {gender}
   年龄: {age or '未设置'}

💡 提示: 角色已保存，可以为角色生成形象图。
"""
    except Exception as e:
        conn.rollback()
        return f"❌ 创建失败: {str(e)}"
    finally:
        conn.close()


@tool
def get_character(character_id: int) -> str:
    """
    获取角色详细信息
    
    Args:
        character_id: 角色ID（数据库主键）
        
    Returns:
        角色详情
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT * FROM characters WHERE id = ?", (character_id,))
        row = cursor.fetchone()
        
        if not row:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        output = f"🎭 角色详情: {row['name']}\n"
        output += "=" * 50 + "\n\n"
        output += f"🔑 ID: {row['id']}\n"
        output += f"👤 性别: {row['gender'] or '未设置'}\n"
        output += f"📅 年龄: {row['age'] or '未设置'}\n"
        output += f"🏷️ 类型: {row['role_type'] or '未设置'}\n"
        
        if row['name_aliases_json']:
            aliases = json.loads(row['name_aliases_json'])
            output += f"📛 别名: {', '.join(aliases)}\n"
        
        output += f"\n💬 性格特点:\n{row['personality'] or '未设置'}\n"
        output += f"\n👁️ 外貌描述:\n{row['appearance'] or '未设置'}\n"
        output += f"\n📖 背景故事:\n{row['background'] or '未设置'}\n"
        
        if row['abilities']:
            output += f"\n⚡ 能力/技能:\n{row['abilities']}\n"
        
        if row['prompt']:
            output += f"\n🎨 绘画提示词:\n```\n{row['prompt']}\n```\n"
        
        if row['voice_description']:
            output += f"\n🎤 声音描述: {row['voice_description']}\n"
        if row['voice_id']:
            output += f"🔊 语音ID: {row['voice_id']}\n"
        
        return output
    finally:
        conn.close()


@tool
def update_character(
    character_id: int,
    name: Optional[str] = None,
    gender: Optional[str] = None,
    age: Optional[str] = None,
    role_type: Optional[str] = None,
    personality: Optional[str] = None,
    appearance: Optional[str] = None,
    background: Optional[str] = None,
    abilities: Optional[str] = None,
    prompt: Optional[str] = None
) -> str:
    """
    更新角色信息
    
    Args:
        character_id: 角色ID（数据库主键）
        name: 新名称（可选）
        gender: 新性别（可选）
        age: 新年龄（可选）
        role_type: 新类型 protagonist/supporting/minor/extra（可选）
        personality: 新性格（可选）
        appearance: 新外貌（可选）
        background: 新背景（可选）
        abilities: 新能力（可选）
        prompt: 新提示词（可选）
        
    Returns:
        更新结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT name FROM characters WHERE id = ?", (character_id,))
        existing = cursor.fetchone()
        if not existing:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        updates = []
        params = []
        
        field_map = {
            "name": name, "gender": gender, "age": age,
            "role_type": role_type, "personality": personality,
            "appearance": appearance, "background": background,
            "abilities": abilities, "prompt": prompt
        }
        
        for field, value in field_map.items():
            if value is not None:
                updates.append(f"{field} = ?")
                params.append(value)
        
        if not updates:
            return "⚠️ 没有提供要更新的字段"
        
        updates.append("updated_at = ?")
        params.append(now_iso())
        params.append(character_id)
        
        sql = f"UPDATE characters SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(sql, params)
        conn.commit()
        
        return f"✅ 角色 '{existing['name']}' (ID: {character_id}) 更新成功"
    except Exception as e:
        conn.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        conn.close()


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
        cursor.execute("SELECT name FROM characters WHERE id = ?", (character_id,))
        existing = cursor.fetchone()
        if not existing:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        if not confirm:
            return f"⚠️ 确认删除角色 '{existing['name']}'？请设置 confirm=True"
        
        cursor.execute("DELETE FROM characters WHERE id = ?", (character_id,))
        conn.commit()
        
        return f"✅ 角色 '{existing['name']}' 已删除"
    except Exception as e:
        conn.rollback()
        return f"❌ 删除失败: {str(e)}"
    finally:
        conn.close()


@tool
def query_characters(
    name: Optional[str] = None,
    role_type: Optional[str] = None,
    gender: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    查询角色列表
    
    Args:
        name: 角色名（模糊匹配）
        role_type: 类型筛选 protagonist/supporting/minor/extra
        gender: 性别筛选
        limit: 返回数量限制
        
    Returns:
        角色列表
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        conditions = ["project_id = ?", "is_visible = 1"]
        params = [db_id]
        
        if name:
            conditions.append("name LIKE ?")
            params.append(f"%{name}%")
        if role_type:
            conditions.append("role_type = ?")
            params.append(role_type)
        if gender:
            conditions.append("gender = ?")
            params.append(gender)
        
        where_clause = " AND ".join(conditions)
        
        cursor.execute(f"""
            SELECT id, name, gender, age, role_type, personality
            FROM characters
            WHERE {where_clause}
            ORDER BY sort_order, id
            LIMIT ?
        """, params + [limit])
        
        results = cursor.fetchall()
        
        if not results:
            return "📭 暂无角色数据"
        
        role_emoji = {
            "protagonist": "⭐",
            "supporting": "🌟",
            "minor": "👤",
            "extra": "👥"
        }
        
        output = f"🎭 角色列表 (共 {len(results)} 个)\n"
        output += "=" * 50 + "\n\n"
        
        for row in results:
            emoji = role_emoji.get(row['role_type'], "👤")
            output += f"{emoji} **{row['name']}** (ID: {row['id']})\n"
            output += f"   性别: {row['gender'] or '未知'} | 年龄: {row['age'] or '未知'}\n"
            if row['personality']:
                p = row['personality'][:30] + '...' if len(row['personality']) > 30 else row['personality']
                output += f"   性格: {p}\n"
            output += "\n"
        
        return output
    finally:
        conn.close()


@tool
def count_characters(
    role_type: Optional[str] = None,
    gender: Optional[str] = None
) -> str:
    """
    统计角色数量
    
    Args:
        role_type: 按类型筛选
        gender: 按性别筛选
        
    Returns:
        角色统计
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 按类型统计
        cursor.execute("""
            SELECT role_type, COUNT(*) as count 
            FROM characters 
            WHERE project_id = ?
            GROUP BY role_type
        """, (db_id,))
        type_stats = {row['role_type'] or '未设置': row['count'] for row in cursor.fetchall()}
        
        # 按性别统计
        cursor.execute("""
            SELECT gender, COUNT(*) as count 
            FROM characters 
            WHERE project_id = ?
            GROUP BY gender
        """, (db_id,))
        gender_stats = {row['gender'] or '未设置': row['count'] for row in cursor.fetchall()}
        
        total = sum(type_stats.values())
        
        output = f"📊 角色统计\n"
        output += "=" * 50 + "\n\n"
        output += f"🎭 总数: {total}\n\n"
        
        output += "🏷️ 按类型:\n"
        role_labels = {"protagonist": "主角", "supporting": "配角", "minor": "次要", "extra": "群演"}
        for role, count in type_stats.items():
            label = role_labels.get(role, role)
            output += f"   • {label}: {count}\n"
        
        output += "\n👤 按性别:\n"
        for gender, count in gender_stats.items():
            output += f"   • {gender}: {count}\n"
        
        return output
    finally:
        conn.close()


@tool
def add_character_alias(character_id: int, alias: str) -> str:
    """
    为角色添加别名
    
    Args:
        character_id: 角色ID
        alias: 别名
        
    Returns:
        操作结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute(
            "SELECT name, name_aliases_json FROM characters WHERE id = ?",
            (character_id,)
        )
        row = cursor.fetchone()
        if not row:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        # 解析现有别名
        aliases = json.loads(row['name_aliases_json']) if row['name_aliases_json'] else []
        
        if alias in aliases:
            return f"⚠️ 别名 '{alias}' 已存在"
        
        aliases.append(alias)
        
        cursor.execute(
            "UPDATE characters SET name_aliases_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(aliases, ensure_ascii=False), now_iso(), character_id)
        )
        conn.commit()
        
        return f"✅ 已为角色 '{row['name']}' 添加别名 '{alias}'"
    except Exception as e:
        conn.rollback()
        return f"❌ 添加失败: {str(e)}"
    finally:
        conn.close()


@tool
def set_character_voice(
    character_id: int,
    voice_id: str = "",
    voice_description: str = "",
    voice_sample_url: str = ""
) -> str:
    """
    设置角色语音信息
    
    Args:
        character_id: 角色ID
        voice_id: 语音合成ID
        voice_description: 声音描述（如：低沉沙哑/清脆甜美）
        voice_sample_url: 语音样本URL
        
    Returns:
        操作结果
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT name FROM characters WHERE id = ?", (character_id,))
        row = cursor.fetchone()
        if not row:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        cursor.execute("""
            UPDATE characters 
            SET voice_id = ?, voice_description = ?, voice_sample_url = ?, updated_at = ?
            WHERE id = ?
        """, (voice_id, voice_description, voice_sample_url, now_iso(), character_id))
        conn.commit()
        
        return f"✅ 角色 '{row['name']}' 语音信息已更新"
    except Exception as e:
        conn.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        conn.close()


@tool
def import_from_public_character(public_character_id: int) -> str:
    """
    从公共角色库导入角色到当前项目
    
    Args:
        public_character_id: 公共库角色ID
        
    Returns:
        导入结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 获取公共角色信息
        cursor.execute("SELECT * FROM public_characters WHERE id = ?", (public_character_id,))
        pub = cursor.fetchone()
        if not pub:
            return f"❌ 公共库中未找到ID为 {public_character_id} 的角色"
        
        now = now_iso()
        
        # 导入到项目
        cursor.execute("""
            INSERT INTO characters (
                project_id, source_public_id, name, gender, age,
                personality, appearance, background, abilities, prompt,
                voice_description, is_visible, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            db_id, public_character_id, pub['name'], pub['gender'], pub['age'],
            pub['personality'], pub['appearance'], pub['background'],
            pub['abilities'], pub['prompt'], pub['voice_description'],
            1, now, now
        ))
        
        new_id = cursor.lastrowid
        
        # 更新使用次数
        cursor.execute(
            "UPDATE public_characters SET usage_count = usage_count + 1 WHERE id = ?",
            (public_character_id,)
        )
        
        conn.commit()
        
        return f"✅ 已从公共库导入角色 '{pub['name']}' (新ID: {new_id})"
    except Exception as e:
        conn.rollback()
        return f"❌ 导入失败: {str(e)}"
    finally:
        conn.close()


@tool
def publish_character_to_public(character_id: int, tags: str = "") -> str:
    """
    将项目角色发布到公共库
    
    Args:
        character_id: 角色ID
        tags: 标签（逗号分隔，如：男主,热血,玄幻）
        
    Returns:
        发布结果
    """
    db_id = get_current_db_id()
    project_id = get_current_project_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT * FROM characters WHERE id = ?", (character_id,))
        char = cursor.fetchone()
        if not char:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        # 处理标签
        tags_list = [t.strip() for t in tags.split(",")] if tags else []
        
        now = now_iso()
        
        cursor.execute("""
            INSERT INTO public_characters (
                name, gender, age, personality, appearance, background,
                abilities, prompt, voice_description, tags_json,
                source_project_id, source_character_id,
                is_public, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            char['name'], char['gender'], char['age'],
            char['personality'], char['appearance'], char['background'],
            char['abilities'], char['prompt'], char['voice_description'],
            json.dumps(tags_list, ensure_ascii=False),
            db_id, character_id,
            1, now, now
        ))
        
        new_id = cursor.lastrowid
        conn.commit()
        
        return f"✅ 角色 '{char['name']}' 已发布到公共库 (公共ID: {new_id})"
    except Exception as e:
        conn.rollback()
        return f"❌ 发布失败: {str(e)}"
    finally:
        conn.close()


# 工具列表导出
CHARACTER_TOOLS = [
    create_character,
    get_character,
    update_character,
    delete_character,
    query_characters,
    count_characters,
    add_character_alias,
    set_character_voice,
    import_from_public_character,
    publish_character_to_public,
]
```

---

## 五、道具管理工具 (prop_tools.py)

### 5.1 工具清单

| 序号 | 工具名称 | 功能 |
|------|----------|------|
| 1 | `create_prop` | 创建道具 |
| 2 | `get_prop` | 获取道具详情 |
| 3 | `update_prop` | 更新道具 |
| 4 | `delete_prop` | 删除道具 |
| 5 | `query_props` | 查询道具列表 |
| 6 | `import_from_public_prop` | 从公共库导入 |
| 7 | `publish_prop_to_public` | 发布到公共库 |

### 5.2 核心工具示例

```python
@tool
def create_prop(
    name: str,
    category: str = "item",
    description: str = "",
    significance: str = "normal",
    owner_character_id: Optional[int] = None,
    prompt: str = ""
) -> str:
    """
    创建新道具
    
    Args:
        name: 道具名称
        category: 分类 weapon/equipment/item/vehicle/other
        description: 道具描述
        significance: 重要性 key/important/normal
        owner_character_id: 所属角色ID（可选）
        prompt: 绘画提示词
        
    Returns:
        创建结果
    """
    # 实现略...


@tool
def query_props(
    category: Optional[str] = None,
    significance: Optional[str] = None,
    owner_character_id: Optional[int] = None,
    limit: int = 20
) -> str:
    """
    查询道具列表
    
    Args:
        category: 分类筛选
        significance: 重要性筛选
        owner_character_id: 按所属角色筛选
        limit: 返回数量限制
        
    Returns:
        道具列表
    """
    # 实现略...
```

---

## 六、场景管理工具 (scene_tools.py)

### 6.1 工具清单

| 序号 | 工具名称 | 功能 |
|------|----------|------|
| 1 | `create_scene` | 创建场景 |
| 2 | `get_scene` | 获取场景详情 |
| 3 | `update_scene` | 更新场景 |
| 4 | `delete_scene` | 删除场景 |
| 5 | `query_scenes` | 查询场景列表 |
| 6 | `reorder_scenes` | 重排场景顺序 |
| 7 | `import_from_public_scene` | 从公共库导入 |
| 8 | `publish_scene_to_public` | 发布到公共库 |

### 6.2 核心工具示例

```python
@tool
def create_scene(
    name: str,
    scene_number: int = 0,
    location: str = "",
    time_period: str = "",
    time_of_day: str = "",
    weather: str = "",
    atmosphere: str = "",
    description: str = "",
    prompt: str = ""
) -> str:
    """
    创建新场景
    
    Args:
        name: 场景名称
        scene_number: 场景序号（0表示自动分配）
        location: 地点描述
        time_period: 时代背景
        time_of_day: 时间段 dawn/morning/noon/afternoon/dusk/night
        weather: 天气
        atmosphere: 氛围
        description: 场景描述
        prompt: 绘画提示词
        
    Returns:
        创建结果
    """
    # 实现略...


@tool
def get_scene(scene_id: int, include_shots: bool = True) -> str:
    """
    获取场景详情
    
    Args:
        scene_id: 场景ID
        include_shots: 是否包含分镜列表
        
    Returns:
        场景详情
    """
    # 实现略...
```

---

## 七、分镜管理工具 (shot_tools.py)

### 7.1 工具清单

| 序号 | 工具名称 | 功能 |
|------|----------|------|
| 1 | `create_shot` | 创建分镜 |
| 2 | `get_shot` | 获取分镜详情 |
| 3 | `update_shot` | 更新分镜 |
| 4 | `delete_shot` | 删除分镜 |
| 5 | `query_shots` | 查询分镜列表 |
| 6 | `reorder_shots` | 重排分镜顺序 |
| 7 | `insert_shot_after` | 在指定位置后插入 |
| 8 | `batch_create_shots` | 批量创建分镜 |
| 9 | `set_shot_dialogue` | 设置分镜台词 |
| 10 | `set_shot_audio_hints` | 设置音效/BGM提示 |

### 7.2 核心工具示例

```python
@tool
def create_shot(
    scene_id: int,
    shot_type: str = "medium",
    camera_angle: str = "eye_level",
    camera_movement: str = "static",
    composition: str = "",
    action_description: str = "",
    dialogue: str = "",
    dialogue_speaker: str = "",
    dialogue_type: str = "dialogue",
    image_prompt: str = "",
    video_prompt: str = "",
    duration_seconds: float = 3.0,
    position: Optional[int] = None
) -> str:
    """
    创建新分镜
    
    Args:
        scene_id: 场景ID（必填）
        shot_type: 镜头类型 extreme_wide/wide/full/medium/medium_close/close_up/extreme_close/insert/pov
        camera_angle: 相机角度 eye_level/high_angle/low_angle/dutch_angle/bird_eye/worm_eye
        camera_movement: 相机运动 static/pan/tilt/zoom_in/zoom_out/dolly/tracking/crane/handheld
        composition: 构图描述
        action_description: 动作描述
        dialogue: 台词/旁白
        dialogue_speaker: 说话人
        dialogue_type: 类型 narration/inner/dialogue
        image_prompt: 图片提示词
        video_prompt: 视频提示词
        duration_seconds: 时长（秒）
        position: 插入位置（可选，默认追加到末尾）
        
    Returns:
        创建结果
    """
    # 实现略...


@tool
def batch_create_shots(
    scene_id: int,
    shots_json: str
) -> str:
    """
    批量创建分镜
    
    Args:
        scene_id: 场景ID
        shots_json: 分镜数据JSON数组，每项包含 shot_type, camera_angle, action_description 等
        
    Returns:
        创建结果
    """
    # 实现略...


@tool
def set_shot_dialogue(
    shot_id: int,
    dialogue: str,
    speaker: str = "",
    dialogue_type: str = "dialogue"
) -> str:
    """
    设置分镜台词
    
    Args:
        shot_id: 分镜ID
        dialogue: 台词内容
        speaker: 说话人
        dialogue_type: 类型 narration(旁白)/inner(内心独白)/dialogue(对话)
        
    Returns:
        操作结果
    """
    # 实现略...
```

---

## 八、关联管理工具 (relation_tools.py)

### 8.1 工具清单

| 序号 | 工具名称 | 功能 |
|------|----------|------|
| 1 | `add_shot_character` | 添加分镜角色 |
| 2 | `remove_shot_character` | 移除分镜角色 |
| 3 | `add_shot_prop` | 添加分镜道具 |
| 4 | `remove_shot_prop` | 移除分镜道具 |
| 5 | `add_scene_character` | 添加场景角色 |
| 6 | `remove_scene_character` | 移除场景角色 |
| 7 | `add_character_relation` | 添加角色关系 |
| 8 | `query_character_relations` | 查询角色关系 |

### 8.2 核心工具示例

```python
@tool
def add_shot_character(
    shot_id: int,
    character_id: int,
    position_hint: str = "center",
    action: str = "",
    expression: str = "",
    is_main_focus: bool = False
) -> str:
    """
    添加分镜角色
    
    Args:
        shot_id: 分镜ID
        character_id: 角色ID
        position_hint: 位置提示 left/center/right/background
        action: 角色动作
        expression: 表情
        is_main_focus: 是否为主焦点
        
    Returns:
        操作结果
    """
    # 实现略...


@tool
def add_character_relation(
    character_id_1: int,
    character_id_2: int,
    relation_type: str,
    relation_label: str = "",
    description: str = "",
    is_bidirectional: bool = True
) -> str:
    """
    添加角色关系
    
    Args:
        character_id_1: 角色1 ID
        character_id_2: 角色2 ID
        relation_type: 关系类型 family/friend/lover/rival/enemy/master/student
        relation_label: 关系标签（如：父子/师徒/死敌）
        description: 关系描述
        is_bidirectional: 是否双向
        
    Returns:
        操作结果
    """
    # 实现略...
```

---

## 九、素材管理工具 (asset_tools.py)

### 9.1 工具清单

| 序号 | 工具名称 | 功能 |
|------|----------|------|
| 1 | `create_asset` | 创建素材记录 |
| 2 | `get_asset` | 获取素材详情 |
| 3 | `update_asset` | 更新素材 |
| 4 | `delete_asset` | 删除素材 |
| 5 | `query_assets` | 查询素材列表 |
| 6 | `get_entity_assets` | 获取实体的所有素材 |
| 7 | `set_asset_status` | 设置素材状态 |
| 8 | `create_asset_version` | 创建素材新版本 |
| 9 | `rollback_asset_version` | 回滚到历史版本 |
| 10 | `get_asset_versions` | 获取素材版本历史 |
| 11 | `get_pending_assets` | 获取待生成素材 |
| 12 | `get_asset_stats` | 素材统计 |

### 9.2 核心工具示例

```python
@tool
def create_asset(
    owner_type: str,
    owner_id: int,
    asset_type: str,
    asset_category: str = "",
    view_type: str = "",
    prompt_used: str = "",
    generation_mode: str = "txt2img",
    model_id: str = ""
) -> str:
    """
    创建素材记录（状态为 pending）
    
    Args:
        owner_type: 所属实体类型 character/prop/scene/shot
        owner_id: 所属实体ID
        asset_type: 素材类型 image/video/audio
        asset_category: 素材分类 portrait/full_body/keyframe/dialogue...
        view_type: 视角类型 front/side/back/aerial...
        prompt_used: 生成使用的提示词
        generation_mode: 生成模式 txt2img/img2img/txt2video
        model_id: 使用的模型
        
    Returns:
        创建结果（含素材ID）
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        asset_id = generate_uuid()
        now = now_iso()
        
        cursor.execute("""
            INSERT INTO assets (
                id, project_id, owner_type, owner_id, asset_type,
                asset_category, view_type, prompt_used,
                generation_mode, model_id,
                version, is_current, status,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            asset_id, db_id, owner_type, owner_id, asset_type,
            asset_category, view_type, prompt_used,
            generation_mode, model_id,
            1, 1, "pending",
            now, now
        ))
        
        conn.commit()
        
        return json.dumps({
            "success": True,
            "asset_id": asset_id,
            "message": f"素材记录创建成功，等待生成"
        }, ensure_ascii=False)
    except Exception as e:
        conn.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        conn.close()


@tool
def get_entity_assets(
    owner_type: str,
    owner_id: int,
    asset_type: Optional[str] = None,
    current_only: bool = True
) -> str:
    """
    获取实体的所有素材
    
    Args:
        owner_type: 实体类型 character/prop/scene/shot
        owner_id: 实体ID
        asset_type: 素材类型筛选 image/video/audio（可选）
        current_only: 是否只返回当前版本
        
    Returns:
        素材列表
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        conditions = ["owner_type = ?", "owner_id = ?"]
        params = [owner_type, owner_id]
        
        if asset_type:
            conditions.append("asset_type = ?")
            params.append(asset_type)
        if current_only:
            conditions.append("is_current = 1")
        
        where_clause = " AND ".join(conditions)
        
        cursor.execute(f"""
            SELECT id, asset_type, asset_category, view_type,
                   file_path, file_url, status, version,
                   width, height, duration_ms, created_at
            FROM assets
            WHERE {where_clause}
            ORDER BY asset_type, asset_category, version DESC
        """, params)
        
        results = cursor.fetchall()
        
        if not results:
            return f"📭 {owner_type} #{owner_id} 暂无素材"
        
        type_emoji = {"image": "🖼️", "video": "🎬", "audio": "🔊"}
        status_emoji = {"completed": "✅", "generating": "⏳", "pending": "⏸", "failed": "❌"}
        
        output = f"📦 素材列表 ({owner_type} #{owner_id})\n"
        output += "=" * 50 + "\n\n"
        
        for row in results:
            emoji = type_emoji.get(row['asset_type'], "📄")
            s_emoji = status_emoji.get(row['status'], "❓")
            output += f"{emoji} {s_emoji} [{row['asset_category'] or row['asset_type']}]\n"
            output += f"   ID: {row['id'][:8]}... | v{row['version']}\n"
            if row['view_type']:
                output += f"   视角: {row['view_type']}\n"
            if row['width']:
                output += f"   尺寸: {row['width']}x{row['height']}\n"
            if row['file_path']:
                output += f"   路径: {row['file_path']}\n"
            output += "\n"
        
        return output
    finally:
        conn.close()


@tool
def set_asset_status(
    asset_id: str,
    status: str,
    file_path: str = "",
    file_url: str = "",
    file_format: str = "",
    file_size: int = 0,
    width: int = 0,
    height: int = 0,
    duration_ms: int = 0,
    error_message: str = ""
) -> str:
    """
    更新素材状态（生成完成后调用）
    
    Args:
        asset_id: 素材ID
        status: 新状态 pending/generating/completed/failed
        file_path: 本地文件路径（completed时必填）
        file_url: 远程URL
        file_format: 文件格式 png/jpg/mp4/mp3
        file_size: 文件大小（bytes）
        width: 宽度（图片/视频）
        height: 高度（图片/视频）
        duration_ms: 时长毫秒（视频/音频）
        error_message: 错误信息（failed时填写）
        
    Returns:
        操作结果
    """
    # 实现略...


@tool
def create_asset_version(
    asset_id: str,
    prompt_used: str = "",
    generation_mode: str = "",
    model_id: str = ""
) -> str:
    """
    基于现有素材创建新版本
    
    Args:
        asset_id: 原素材ID
        prompt_used: 新的提示词
        generation_mode: 生成模式
        model_id: 使用的模型
        
    Returns:
        新版本素材ID
    """
    # 实现略...


@tool
def get_pending_assets(
    owner_type: Optional[str] = None,
    limit: int = 50
) -> str:
    """
    获取待生成的素材列表
    
    Args:
        owner_type: 实体类型筛选（可选）
        limit: 返回数量限制
        
    Returns:
        待生成素材列表
    """
    # 实现略...
```

---

## 十、风格管理工具 (style_tools.py)

### 10.1 工具清单

| 序号 | 工具名称 | 功能 |
|------|----------|------|
| 1 | `get_style_anchor` | 获取项目风格锚点 |
| 2 | `update_style_anchor` | 更新风格锚点 |
| 3 | `apply_style_template` | 应用风格模版 |
| 4 | `list_style_templates` | 列出风格模版 |
| 5 | `get_style_template` | 获取模版详情 |
| 6 | `create_style_template` | 创建自定义模版 |

### 10.2 核心工具示例

```python
@tool
def get_style_anchor() -> str:
    """
    获取当前项目的风格锚点
    
    Returns:
        风格锚点信息
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT sa.*, st.name as template_name
            FROM style_anchors sa
            LEFT JOIN style_templates st ON sa.template_id = st.id
            WHERE sa.project_id = ?
        """, (db_id,))
        
        row = cursor.fetchone()
        if not row:
            return "📭 项目暂无风格设置"
        
        output = "🎨 项目风格锚点\n"
        output += "=" * 50 + "\n\n"
        output += f"📌 基础风格: {row['base_style'] or '未设置'}\n"
        output += f"📌 来源模版: {row['template_name'] or '无'}\n"
        output += f"💡 光影风格: {row['lighting_style'] or '未设置'}\n"
        
        if row['style_prompt']:
            output += f"\n🎯 风格提示词:\n```\n{row['style_prompt']}\n```\n"
        if row['negative_prompt']:
            output += f"\n🚫 负向提示词:\n```\n{row['negative_prompt']}\n```\n"
        
        if row['color_palette_json']:
            palette = json.loads(row['color_palette_json'])
            output += f"\n🎨 色彩方案: {', '.join(palette)}\n"
        
        return output
    finally:
        conn.close()


@tool
def update_style_anchor(
    base_style: Optional[str] = None,
    style_prompt: Optional[str] = None,
    negative_prompt: Optional[str] = None,
    lighting_style: Optional[str] = None,
    color_palette: Optional[str] = None
) -> str:
    """
    更新项目风格锚点
    
    Args:
        base_style: 基础画风（如：anime/realistic/comic/watercolor/3d）
        style_prompt: 风格提示词
        negative_prompt: 负向提示词
        lighting_style: 光影风格（如：dramatic/soft/natural/neon）
        color_palette: 色彩方案（逗号分隔的颜色列表）
        
    Returns:
        更新结果
    """
    # 实现略...


@tool
def apply_style_template(template_id: int) -> str:
    """
    应用风格模版到当前项目
    
    Args:
        template_id: 模版ID
        
    Returns:
        操作结果
    """
    # 实现略...


@tool
def list_style_templates(
    category: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    列出可用的风格模版
    
    Args:
        category: 分类筛选 anime/realistic/comic/watercolor/3d/pixel/sketch
        limit: 返回数量限制
        
    Returns:
        模版列表
    """
    # 实现略...
```

---

## 十一、公共库管理工具 (public_library_tools.py)

### 11.1 工具清单

| 序号 | 工具名称 | 功能 |
|------|----------|------|
| 1 | `search_public_characters` | 搜索公共角色 |
| 2 | `get_public_character` | 获取公共角色详情 |
| 3 | `search_public_props` | 搜索公共道具 |
| 4 | `get_public_prop` | 获取公共道具详情 |
| 5 | `search_public_scenes` | 搜索公共场景 |
| 6 | `get_public_scene` | 获取公共场景详情 |
| 7 | `list_popular_resources` | 列出热门资源 |
| 8 | `list_builtin_resources` | 列出内置资源 |

### 11.2 核心工具示例

```python
@tool
def search_public_characters(
    name: Optional[str] = None,
    category: Optional[str] = None,
    tags: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    搜索公共角色库
    
    Args:
        name: 角色名（模糊匹配）
        category: 分类筛选 protagonist/supporting/villain
        tags: 标签筛选（逗号分隔）
        limit: 返回数量限制
        
    Returns:
        角色列表
    """
    # 实现略...


@tool
def list_popular_resources(
    resource_type: str = "character",
    limit: int = 10
) -> str:
    """
    列出热门资源（按使用次数排序）
    
    Args:
        resource_type: 资源类型 character/prop/scene/style
        limit: 返回数量限制
        
    Returns:
        资源列表
    """
    # 实现略...
```

---

## 十二、工具工厂 (tool_factory.py)

### 12.1 工厂函数设计

```python
# -*- coding: utf-8 -*-
"""
🏭 工具工厂

批量创建绑定项目上下文的工具实例
"""

from typing import List
from langchain_core.tools import BaseTool

from .base_tools import set_project_context
from .project_tools import PROJECT_TOOLS
from .character_tools import CHARACTER_TOOLS
from .prop_tools import PROP_TOOLS
from .scene_tools import SCENE_TOOLS
from .shot_tools import SHOT_TOOLS
from .relation_tools import RELATION_TOOLS
from .asset_tools import ASSET_TOOLS
from .style_tools import STYLE_TOOLS
from .public_library_tools import PUBLIC_LIBRARY_TOOLS


def create_all_tools(project_id: str) -> List[BaseTool]:
    """
    创建所有项目相关工具
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        工具列表
    """
    # 设置项目上下文
    if not set_project_context(project_id):
        raise ValueError(f"项目不存在: {project_id}")
    
    # 合并所有工具
    all_tools = (
        PROJECT_TOOLS +
        CHARACTER_TOOLS +
        PROP_TOOLS +
        SCENE_TOOLS +
        SHOT_TOOLS +
        RELATION_TOOLS +
        ASSET_TOOLS +
        STYLE_TOOLS +
        PUBLIC_LIBRARY_TOOLS
    )
    
    return all_tools


def create_entity_tools(project_id: str) -> List[BaseTool]:
    """
    仅创建实体管理工具（角色/道具/场景/分镜）
    
    适用于内容创作 Agent
    """
    if not set_project_context(project_id):
        raise ValueError(f"项目不存在: {project_id}")
    
    return (
        CHARACTER_TOOLS +
        PROP_TOOLS +
        SCENE_TOOLS +
        SHOT_TOOLS +
        RELATION_TOOLS
    )


def create_asset_generation_tools(project_id: str) -> List[BaseTool]:
    """
    仅创建素材生成相关工具
    
    适用于图像/视频生成 Agent
    """
    if not set_project_context(project_id):
        raise ValueError(f"项目不存在: {project_id}")
    
    return (
        ASSET_TOOLS +
        STYLE_TOOLS
    )


def create_query_only_tools(project_id: str) -> List[BaseTool]:
    """
    仅创建只读查询工具
    
    适用于展示/分析 Agent
    """
    # 筛选出只读工具（query_*, get_*, list_*, count_*）
    read_only_prefixes = ("query_", "get_", "list_", "count_", "search_")
    
    if not set_project_context(project_id):
        raise ValueError(f"项目不存在: {project_id}")
    
    all_tools = (
        PROJECT_TOOLS +
        CHARACTER_TOOLS +
        PROP_TOOLS +
        SCENE_TOOLS +
        SHOT_TOOLS +
        ASSET_TOOLS +
        STYLE_TOOLS +
        PUBLIC_LIBRARY_TOOLS
    )
    
    return [t for t in all_tools if t.name.startswith(read_only_prefixes)]
```

---

## 十三、动态 SQL 工具包（兜底方案）

### 13.1 设计思路

除了预定义的专用工具外，我们还提供一个基于 LangChain `SQLDatabaseToolkit` 的动态工具包作为兜底方案。当专用工具无法满足特定查询需求时，Agent 可以使用原生 SQL 能力完成复杂操作。

```
┌─────────────────────────────────────────────────────────────────────┐
│                        工具调用优先级                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   Level 1: 专用工具（推荐）                                           │
│   ├── create_character, query_characters, update_shot...            │
│   └── 优点: 类型安全、有业务校验、返回格式统一                          │
│                                                                      │
│   Level 2: SQL 工具包（兜底）                                         │
│   ├── sql_db_query, sql_db_schema, sql_db_list_tables               │
│   └── 优点: 灵活性高、可处理复杂查询、支持即兴分析                       │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 13.2 工具包初始化

```python
# -*- coding: utf-8 -*-
"""
🔧 动态 SQL 工具包

基于 LangChain SQLDatabaseToolkit 的兜底方案
"""

import os
from typing import List

from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain_core.tools import BaseTool

from .base_tools import DB_PATH


def create_sql_toolkit(llm) -> List[BaseTool]:
    """
    创建动态 SQL 工具包
    
    Args:
        llm: LangChain LLM 实例（如 ChatOpenAI）
        
    Returns:
        SQL 工具列表，包含:
        - sql_db_query: 执行 SQL 查询
        - sql_db_schema: 获取表结构
        - sql_db_list_tables: 列出所有表
        - sql_db_query_checker: SQL 语法检查
    """
    # 创建数据库连接
    db = SQLDatabase.from_uri(
        f"sqlite:///{DB_PATH}",
        sample_rows_in_table_info=3,  # 表结构中显示3行样本数据
        view_support=True              # 支持视图
    )
    
    # 初始化工具包
    toolkit = SQLDatabaseToolkit(db=db, llm=llm)
    tools = toolkit.get_tools()
    
    return tools


def create_readonly_sql_toolkit(llm) -> List[BaseTool]:
    """
    创建只读 SQL 工具包（更安全）
    
    仅包含 SELECT 查询能力，防止误操作
    """
    db = SQLDatabase.from_uri(
        f"sqlite:///{DB_PATH}",
        sample_rows_in_table_info=3,
        view_support=True,
        ignore_tables=[]  # 可配置需要忽略的表
    )
    
    toolkit = SQLDatabaseToolkit(db=db, llm=llm)
    all_tools = toolkit.get_tools()
    
    # 过滤掉可能执行写操作的工具，仅保留查询相关
    readonly_tool_names = ["sql_db_query", "sql_db_schema", "sql_db_list_tables"]
    readonly_tools = [t for t in all_tools if t.name in readonly_tool_names]
    
    return readonly_tools
```

### 13.3 安全配置

```python
# -*- coding: utf-8 -*-
"""
🔒 SQL 工具包安全配置
"""

from langchain_community.utilities import SQLDatabase

# 敏感表列表（不允许直接 SQL 操作）
PROTECTED_TABLES = [
    "api_keys",
    "user_settings",
    "audit_logs"
]

# 危险操作关键词
DANGEROUS_KEYWORDS = [
    "DROP", "TRUNCATE", "ALTER", "CREATE INDEX",
    "ATTACH", "DETACH", "VACUUM"
]


def create_safe_sql_database() -> SQLDatabase:
    """
    创建安全配置的数据库连接
    """
    return SQLDatabase.from_uri(
        f"sqlite:///{DB_PATH}",
        sample_rows_in_table_info=3,
        view_support=True,
        ignore_tables=PROTECTED_TABLES,  # 隐藏敏感表
        custom_table_info={
            # 可为特定表提供自定义描述
            "assets": "存储所有生成的素材（图片/视频/音频）",
            "characters": "项目角色数据表",
            "shots": "分镜数据表"
        }
    )


class SafeSQLQueryTool:
    """
    带安全检查的 SQL 查询工具包装器
    """
    
    def __init__(self, base_tool):
        self.base_tool = base_tool
        
    def __call__(self, query: str) -> str:
        # 检查危险操作
        query_upper = query.upper()
        for keyword in DANGEROUS_KEYWORDS:
            if keyword in query_upper:
                return f"❌ 安全限制: 不允许执行 {keyword} 操作"
        
        # 检查是否访问受保护表
        for table in PROTECTED_TABLES:
            if table.lower() in query.lower():
                return f"❌ 安全限制: 不允许直接访问表 {table}"
        
        return self.base_tool.run(query)
```

### 13.4 集成到工具工厂

```python
# tool_factory.py 补充

from langchain_openai import ChatOpenAI
from .sql_toolkit import create_sql_toolkit, create_readonly_sql_toolkit


def create_all_tools_with_sql(
    project_id: str,
    llm = None,
    include_sql_write: bool = False
) -> List[BaseTool]:
    """
    创建所有工具（包含 SQL 兜底工具包）
    
    Args:
        project_id: 项目 UUID
        llm: LLM 实例（用于 SQL 工具包），为空时自动创建
        include_sql_write: 是否包含 SQL 写入能力
        
    Returns:
        完整工具列表
    """
    # 设置项目上下文
    if not set_project_context(project_id):
        raise ValueError(f"项目不存在: {project_id}")
    
    # 专用工具
    specialized_tools = (
        PROJECT_TOOLS +
        CHARACTER_TOOLS +
        PROP_TOOLS +
        SCENE_TOOLS +
        SHOT_TOOLS +
        RELATION_TOOLS +
        ASSET_TOOLS +
        STYLE_TOOLS +
        PUBLIC_LIBRARY_TOOLS
    )
    
    # SQL 兜底工具
    if llm is None:
        llm = ChatOpenAI(model="gpt-4o", temperature=0)
    
    if include_sql_write:
        sql_tools = create_sql_toolkit(llm)
    else:
        sql_tools = create_readonly_sql_toolkit(llm)
    
    return specialized_tools + sql_tools
```

### 13.5 使用示例

```python
from langchain_openai import ChatOpenAI
from langchain.agents import create_react_agent, AgentExecutor
from langchain import hub

from agents.db_tools import create_all_tools_with_sql

# 初始化
llm = ChatOpenAI(model="gpt-4o", temperature=0)
project_id = "550e8400-e29b-41d4-a716-446655440000"

# 获取工具（专用工具 + SQL 兜底）
tools = create_all_tools_with_sql(
    project_id=project_id,
    llm=llm,
    include_sql_write=False  # 默认只读模式
)

# 创建 Agent
prompt = hub.pull("hwchase17/react")
agent = create_react_agent(llm, tools, prompt)
executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

# 使用示例
# 1. 优先使用专用工具
result = executor.invoke({
    "input": "查询项目中所有主角"
})
# Agent 会调用 query_characters(role_type="protagonist")

# 2. 复杂查询时使用 SQL 兜底
result = executor.invoke({
    "input": "统计每个场景的平均分镜数量"
})
# Agent 可能调用 sql_db_query 执行:
# SELECT scene_id, AVG(shot_count) FROM (
#     SELECT scene_id, COUNT(*) as shot_count 
#     FROM shots GROUP BY scene_id
# ) GROUP BY scene_id
```

### 13.6 SQL 工具包功能清单

| 工具名称 | 功能 | 参数 | 安全级别 |
|----------|------|------|----------|
| `sql_db_list_tables` | 列出所有数据表 | - | 🟢 只读 |
| `sql_db_schema` | 获取表结构定义 | table_names | 🟢 只读 |
| `sql_db_query` | 执行 SQL 查询 | query | 🟡 需审查 |
| `sql_db_query_checker` | SQL 语法检查 | query | 🟢 只读 |

### 13.7 最佳实践

```
✅ 推荐做法:
   1. 优先使用专用工具（类型安全、有校验）
   2. 复杂分析查询时使用 SQL 工具包
   3. 生产环境使用只读 SQL 工具包
   4. 对 sql_db_query 的输入进行安全检查

❌ 避免做法:
   1. 直接用 SQL 工具执行增删改操作
   2. 在 SQL 中硬编码敏感信息
   3. 跳过专用工具直接使用 SQL（失去业务校验）
```

---

## 十四、工具总览

### 14.1 工具统计

| 模块 | 工具数量 | 功能 |
|------|----------|------|
| project_tools | 7 | 项目管理 |
| character_tools | 10 | 角色管理 |
| prop_tools | 7 | 道具管理 |
| scene_tools | 8 | 场景管理 |
| shot_tools | 10 | 分镜管理 |
| relation_tools | 8 | 关联管理 |
| asset_tools | 12 | 素材管理 |
| style_tools | 6 | 风格管理 |
| public_library_tools | 12 | 公共库管理 |
| sql_toolkit | 4 | SQL 兜底工具 |
| **总计** | **84** | - |

### 14.2 工具命名规范

```
操作类型:
  - create_xxx     创建
  - get_xxx        获取单个
  - update_xxx     更新
  - delete_xxx     删除
  - query_xxx      查询列表
  - count_xxx      统计
  - list_xxx       列表（无筛选）
  - search_xxx     搜索
  - add_xxx        添加关联
  - remove_xxx     移除关联
  - set_xxx        设置属性
  - import_xxx     导入
  - publish_xxx    发布
  - reorder_xxx    重排序
  - batch_xxx      批量操作
```

### 14.3 返回格式规范

```python
# 操作类成功
"✅ {操作描述}"

# 操作类失败
"❌ {错误描述}: {详情}"

# 警告/确认
"⚠️ {警告内容}"

# 查询类返回 Markdown 格式
"""
🎭 角色列表 (共 X 个)
==================================================

⭐ **角色名** (ID: 123)
   性别: 男 | 年龄: 18
   性格: xxx

...
"""

# JSON 返回（需要程序解析时）
json.dumps({
    "success": True,
    "data": {...},
    "message": "..."
}, ensure_ascii=False)
```

---

## 十五、实现计划

### 15.1 阶段划分

| 阶段 | 内容 | 优先级 |
|------|------|--------|
| Phase 1 | base_tools + project_tools + character_tools | P0 |
| Phase 2 | scene_tools + shot_tools | P0 |
| Phase 3 | prop_tools + relation_tools | P1 |
| Phase 4 | asset_tools | P1 |
| Phase 5 | style_tools + public_library_tools | P2 |
| Phase 6 | sql_toolkit（SQL 兜底工具包） | P1 |
| Phase 7 | tool_factory + 集成测试 | P2 |

### 15.2 文件结构

```
agents/
├── db_tools/
│   ├── __init__.py
│   ├── base_tools.py
│   ├── project_tools.py
│   ├── character_tools.py
│   ├── prop_tools.py
│   ├── scene_tools.py
│   ├── shot_tools.py
│   ├── relation_tools.py
│   ├── asset_tools.py
│   ├── style_tools.py
│   ├── public_library_tools.py
│   ├── sql_toolkit.py          # SQL 兜底工具包
│   └── tool_factory.py
└── ...
```

---

## 十六、下一步行动

- [ ] 1. 评审本设计方案
- [ ] 2. 实现 Phase 1 工具（base + project + character）
- [ ] 3. 实现 SQL 兜底工具包
- [ ] 4. 编写单元测试
- [ ] 5. 集成到现有 Agent 架构
- [ ] 6. 迭代完善

---

**文档结束**

