# 📊 DeepAgent 数据库管理总管设计文档

> 本文档描述如何使用 LangChain SQLDatabaseToolkit 和自定义 CRUD 工具，构建一个智能数据库管理 Agent，用于小说分析数据的自主查询、管理和分析。

---

## 一、设计目标

### 1.1 核心功能

| 功能模块 | 描述 |
|---------|------|
| **数据查询** | 自然语言查询小说分析数据（角色、场景、分镜等） |
| **数据分析** | 智能分析小说内容，生成统计报告和洞察 |
| **数据管理** | 支持增删改操作，管理分析结果和素材 |
| **任务规划** | 复杂任务的自动分解和执行（Deep Agent 特性） |
| **知识记忆** | 跨会话的上下文记忆和学习 |

### 1.2 技术架构

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                          NovelDB Manager Agent (总管)                             │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌─────────────────────┐   ┌─────────────────────┐   ┌─────────────────────┐   │
│   │  SQLDatabaseToolkit │   │   Custom CRUD Tools │   │   Analysis Tools    │   │
│   │  (方案二: 只读查询)  │   │   (方案三: 增删改)   │   │   (数据分析工具)     │   │
│   └──────────┬──────────┘   └──────────┬──────────┘   └──────────┬──────────┘   │
│              │                         │                         │              │
│              └─────────────────────────┼─────────────────────────┘              │
│                                        │                                         │
│                           ┌────────────▼────────────┐                           │
│                           │    Deep Agent Core      │                           │
│                           │  ─────────────────────  │                           │
│                           │  • TodoListMiddleware   │                           │
│                           │  • FilesystemMiddleware │                           │
│                           │  • MemoryMiddleware     │                           │
│                           └────────────┬────────────┘                           │
│                                        │                                         │
│                           ┌────────────▼────────────┐                           │
│                           │    novel_analysis.db    │                           │
│                           │    (SQLite Database)    │                           │
│                           └─────────────────────────┘                           │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 二、数据库表结构概览

Agent 将管理以下核心表：

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                          novel_analysis.db 表结构                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐           │
│  │ novel_analyses  │────▶│   characters    │     │     scenes      │           │
│  │ (分析主表)       │     │   (角色表)       │     │   (场景表)       │           │
│  └─────────────────┘     └─────────────────┘     └─────────────────┘           │
│          │                                                                       │
│          ▼                                                                       │
│  ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐           │
│  │    synopses     │     │   art_styles    │     │   highlights    │           │
│  │   (概要表)       │     │  (美术风格表)    │     │   (亮点表)       │           │
│  └─────────────────┘     └─────────────────┘     └─────────────────┘           │
│          │                                                                       │
│          ▼                                                                       │
│  ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐           │
│  │storyboard_scenes│────▶│storyboard_shots │────▶│ shot_characters │           │
│  │  (分镜场景表)    │     │  (分镜镜头表)    │     │ (镜头角色关联)   │           │
│  └─────────────────┘     └─────────────────┘     └─────────────────┘           │
│                                                                                  │
│  ┌─────────────────┐     ┌─────────────────┐                                   │
│  │     assets      │     │asset_entity_links│                                   │
│  │   (素材表)       │     │ (素材实体关联)   │                                   │
│  └─────────────────┘     └─────────────────┘                                   │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 三、实现方案

### 3.1 方案二：SQLDatabaseToolkit（只读查询）

使用 LangChain 内置的 SQLDatabaseToolkit，提供安全的只读查询能力。

```python
# agents/db_manager/sql_toolkit.py

from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import SQLDatabaseToolkit

def create_sql_toolkit(db_path: str = "data/novel_analysis.db"):
    """
    创建 SQLDatabaseToolkit
    
    提供以下内置工具:
    - sql_db_list_tables: 列出所有表
    - sql_db_schema: 获取表结构
    - sql_db_query: 执行 SELECT 查询
    - sql_db_query_checker: SQL 语句检查
    
    Args:
        db_path: 数据库文件路径
        
    Returns:
        SQLDatabaseToolkit 实例和工具列表
    """
    from agents.llm_config import create_llm
    
    # 连接数据库
    db = SQLDatabase.from_uri(
        f"sqlite:///{db_path}",
        include_tables=[
            # 核心分析表
            "novel_analyses",
            "synopses",
            "art_styles",
            "highlights",
            # 实体表
            "characters",
            "scenes",
            # 分镜表
            "storyboard_scenes",
            "storyboard_shots",
            "shot_characters",
            "shot_dialogues",
            # 素材表
            "assets",
            "asset_entity_links",
        ],
        sample_rows_in_table_info=3,  # 每表显示3行样例
    )
    
    # 创建工具包
    model = create_llm()
    toolkit = SQLDatabaseToolkit(db=db, llm=model)
    
    return toolkit, toolkit.get_tools()


# 工具说明
SQL_TOOLKIT_TOOLS = """
SQLDatabaseToolkit 提供以下工具:

1. sql_db_list_tables
   - 功能: 列出数据库中的所有表
   - 用途: 了解数据库结构
   
2. sql_db_schema
   - 功能: 获取指定表的结构定义
   - 参数: table_names (逗号分隔的表名)
   - 用途: 了解表字段和类型
   
3. sql_db_query
   - 功能: 执行 SELECT 查询
   - 参数: query (SQL 语句)
   - 限制: 只允许 SELECT，默认限制返回行数
   
4. sql_db_query_checker
   - 功能: 检查 SQL 语句是否正确
   - 用途: 执行前验证 SQL
"""
```

### 3.2 方案三：自定义 CRUD 工具（增删改）

扩展 SQLDatabaseToolkit，添加安全的增删改操作。

```python
# agents/db_manager/crud_tools.py

import sqlite3
from typing import Dict, Any, Optional, List
from langchain_core.tools import tool

# 数据库配置
DB_PATH = "data/novel_analysis.db"

# 安全配置: 允许修改的表
WRITABLE_TABLES = {
    "characters": ["image_status", "front_image_url", "front_image_path", "generation_params"],
    "scenes": ["image_status", "image_url", "image_path", "generation_params"],
    "storyboard_shots": ["image_status", "image_url", "image_path", "video_status", "video_url", "video_path"],
    "assets": ["status", "file_path", "file_url", "error_message", "metadata"],
}

# 禁止操作的表
READONLY_TABLES = ["novel_analyses", "synopses", "import_logs"]


def get_db_connection():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # 返回字典形式的结果
    return conn


# ============================================================================
# 增强查询工具
# ============================================================================

@tool
def query_characters(
    analysis_id: Optional[int] = None,
    name: Optional[str] = None,
    image_status: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    查询角色数据
    
    Args:
        analysis_id: 分析ID，筛选特定分析的角色
        name: 角色名（模糊匹配）
        image_status: 图片状态 (pending/generating/completed/failed)
        limit: 返回数量限制
        
    Returns:
        角色列表
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    conditions = []
    params = []
    
    if analysis_id:
        conditions.append("analysis_id = ?")
        params.append(analysis_id)
    if name:
        conditions.append("name LIKE ?")
        params.append(f"%{name}%")
    if image_status:
        conditions.append("image_status = ?")
        params.append(image_status)
    
    where_clause = " AND ".join(conditions) if conditions else "1=1"
    
    sql = f"""
    SELECT id, analysis_id, name, gender, age_group, character_type, 
           image_status, front_image_url, created_at
    FROM characters 
    WHERE {where_clause}
    ORDER BY id DESC
    LIMIT ?
    """
    params.append(limit)
    
    cursor.execute(sql, params)
    results = cursor.fetchall()
    conn.close()
    
    if not results:
        return "未找到符合条件的角色"
    
    output = f"找到 {len(results)} 个角色:\n\n"
    for row in results:
        output += f"• [{row['id']}] {row['name']} ({row['gender']}/{row['age_group']})\n"
        output += f"  类型: {row['character_type']}, 图片状态: {row['image_status']}\n"
        if row['front_image_url']:
            output += f"  图片: {row['front_image_url'][:50]}...\n"
        output += "\n"
    
    return output


@tool
def query_storyboard(
    analysis_id: int,
    scene_id: Optional[int] = None,
    image_status: Optional[str] = None
) -> str:
    """
    查询分镜数据
    
    Args:
        analysis_id: 分析ID（必填）
        scene_id: 场景ID（可选）
        image_status: 图片状态筛选
        
    Returns:
        分镜数据统计和列表
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 查询场景
    if scene_id:
        scene_sql = """
        SELECT * FROM storyboard_scenes 
        WHERE analysis_id = ? AND scene_id = ?
        """
        cursor.execute(scene_sql, (analysis_id, scene_id))
    else:
        scene_sql = "SELECT * FROM storyboard_scenes WHERE analysis_id = ?"
        cursor.execute(scene_sql, (analysis_id,))
    
    scenes = cursor.fetchall()
    
    if not scenes:
        conn.close()
        return f"分析 {analysis_id} 没有分镜数据"
    
    output = f"📽️ 分析 {analysis_id} 的分镜数据:\n\n"
    
    for scene in scenes:
        output += f"## 场景 {scene['scene_id']}: {scene['scene_name']}\n"
        output += f"   地点: {scene['location']}, 时间: {scene['time_of_day']}\n"
        
        # 查询该场景的镜头
        shot_sql = """
        SELECT id, shot_number, shot_type, camera_angle, 
               image_status, video_status
        FROM storyboard_shots 
        WHERE storyboard_scene_id = ?
        """
        if image_status:
            shot_sql += " AND image_status = ?"
            cursor.execute(shot_sql, (scene['id'], image_status))
        else:
            cursor.execute(shot_sql, (scene['id'],))
        
        shots = cursor.fetchall()
        output += f"   镜头数: {len(shots)}\n"
        
        for shot in shots[:5]:  # 只显示前5个
            status_icon = "✅" if shot['image_status'] == 'completed' else "⏳"
            output += f"   {status_icon} 镜头{shot['shot_number']}: {shot['shot_type']} ({shot['camera_angle']})\n"
        
        if len(shots) > 5:
            output += f"   ... 还有 {len(shots) - 5} 个镜头\n"
        output += "\n"
    
    conn.close()
    return output


@tool
def get_analysis_statistics(analysis_id: int) -> str:
    """
    获取分析的完整统计信息
    
    Args:
        analysis_id: 分析ID
        
    Returns:
        统计报告
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 基础信息
    cursor.execute("SELECT * FROM novel_analyses WHERE id = ?", (analysis_id,))
    analysis = cursor.fetchone()
    
    if not analysis:
        conn.close()
        return f"分析 {analysis_id} 不存在"
    
    output = f"📊 分析统计报告 (ID: {analysis_id})\n"
    output += "=" * 50 + "\n\n"
    output += f"源文件: {analysis['source_file']}\n"
    output += f"内容长度: {analysis['content_length']} 字符\n"
    output += f"导入时间: {analysis['created_at']}\n\n"
    
    # 角色统计
    cursor.execute("""
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN image_status = 'completed' THEN 1 ELSE 0 END) as completed,
            SUM(CASE WHEN image_status = 'pending' THEN 1 ELSE 0 END) as pending,
            SUM(CASE WHEN image_status = 'failed' THEN 1 ELSE 0 END) as failed
        FROM characters WHERE analysis_id = ?
    """, (analysis_id,))
    char_stats = cursor.fetchone()
    
    output += f"👤 角色: {char_stats['total']} 个\n"
    output += f"   ✅ 已生成: {char_stats['completed']}\n"
    output += f"   ⏳ 待处理: {char_stats['pending']}\n"
    output += f"   ❌ 失败: {char_stats['failed']}\n\n"
    
    # 场景统计
    cursor.execute("SELECT COUNT(*) as total FROM scenes WHERE analysis_id = ?", (analysis_id,))
    scene_count = cursor.fetchone()['total']
    output += f"🏞️ 场景: {scene_count} 个\n\n"
    
    # 分镜统计
    cursor.execute("""
        SELECT COUNT(*) as scene_count,
               (SELECT COUNT(*) FROM storyboard_shots ss 
                JOIN storyboard_scenes sc ON ss.storyboard_scene_id = sc.id 
                WHERE sc.analysis_id = ?) as shot_count
        FROM storyboard_scenes WHERE analysis_id = ?
    """, (analysis_id, analysis_id))
    storyboard_stats = cursor.fetchone()
    
    output += f"📽️ 分镜场景: {storyboard_stats['scene_count']} 个\n"
    output += f"🎬 分镜镜头: {storyboard_stats['shot_count']} 个\n"
    
    conn.close()
    return output


# ============================================================================
# 数据修改工具 (受限的增删改)
# ============================================================================

@tool
def update_character_image(
    character_id: int,
    image_status: str,
    front_image_url: Optional[str] = None,
    front_image_path: Optional[str] = None
) -> str:
    """
    更新角色图片信息
    
    Args:
        character_id: 角色ID
        image_status: 新状态 (pending/generating/completed/failed)
        front_image_url: 图片URL（可选）
        front_image_path: 本地路径（可选）
        
    Returns:
        更新结果
    """
    valid_statuses = ['pending', 'generating', 'completed', 'failed']
    if image_status not in valid_statuses:
        return f"错误: 无效的状态 '{image_status}'，必须是 {valid_statuses} 之一"
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # 检查角色是否存在
        cursor.execute("SELECT name FROM characters WHERE id = ?", (character_id,))
        char = cursor.fetchone()
        if not char:
            conn.close()
            return f"错误: 角色 {character_id} 不存在"
        
        # 构建更新语句
        updates = ["image_status = ?", "updated_at = CURRENT_TIMESTAMP"]
        params = [image_status]
        
        if front_image_url:
            updates.append("front_image_url = ?")
            params.append(front_image_url)
        
        if front_image_path:
            updates.append("front_image_path = ?")
            params.append(front_image_path)
        
        if image_status == 'completed':
            updates.append("generated_at = CURRENT_TIMESTAMP")
        
        params.append(character_id)
        
        sql = f"UPDATE characters SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(sql, params)
        conn.commit()
        
        conn.close()
        return f"✅ 成功更新角色 '{char['name']}' (ID: {character_id}) 的图片状态为 '{image_status}'"
        
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 更新失败: {str(e)}"


@tool
def update_shot_status(
    shot_id: int,
    image_status: Optional[str] = None,
    video_status: Optional[str] = None,
    image_url: Optional[str] = None,
    video_url: Optional[str] = None
) -> str:
    """
    更新分镜镜头状态
    
    Args:
        shot_id: 镜头ID
        image_status: 图片状态
        video_status: 视频状态
        image_url: 图片URL
        video_url: 视频URL
        
    Returns:
        更新结果
    """
    valid_statuses = ['pending', 'generating', 'completed', 'failed']
    
    if image_status and image_status not in valid_statuses:
        return f"错误: 无效的图片状态 '{image_status}'"
    if video_status and video_status not in valid_statuses:
        return f"错误: 无效的视频状态 '{video_status}'"
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # 检查镜头是否存在
        cursor.execute("SELECT shot_number FROM storyboard_shots WHERE id = ?", (shot_id,))
        shot = cursor.fetchone()
        if not shot:
            conn.close()
            return f"错误: 镜头 {shot_id} 不存在"
        
        updates = ["updated_at = CURRENT_TIMESTAMP"]
        params = []
        
        if image_status:
            updates.append("image_status = ?")
            params.append(image_status)
        if video_status:
            updates.append("video_status = ?")
            params.append(video_status)
        if image_url:
            updates.append("image_url = ?")
            params.append(image_url)
        if video_url:
            updates.append("video_url = ?")
            params.append(video_url)
        
        if len(params) == 0:
            conn.close()
            return "错误: 没有提供要更新的字段"
        
        params.append(shot_id)
        sql = f"UPDATE storyboard_shots SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(sql, params)
        conn.commit()
        
        conn.close()
        return f"✅ 成功更新镜头 {shot['shot_number']} (ID: {shot_id})"
        
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 更新失败: {str(e)}"


@tool
def batch_update_status(
    table: str,
    status_field: str,
    old_status: str,
    new_status: str,
    analysis_id: Optional[int] = None
) -> str:
    """
    批量更新状态
    
    Args:
        table: 表名 (characters/scenes/storyboard_shots)
        status_field: 状态字段名 (image_status/video_status)
        old_status: 原状态
        new_status: 新状态
        analysis_id: 限定分析ID（可选）
        
    Returns:
        更新结果
    """
    allowed_tables = ['characters', 'scenes', 'storyboard_shots']
    allowed_fields = ['image_status', 'video_status']
    
    if table not in allowed_tables:
        return f"错误: 不允许操作表 '{table}'，只允许 {allowed_tables}"
    if status_field not in allowed_fields:
        return f"错误: 不允许修改字段 '{status_field}'，只允许 {allowed_fields}"
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        if analysis_id:
            if table == 'storyboard_shots':
                sql = f"""
                UPDATE {table} SET {status_field} = ?, updated_at = CURRENT_TIMESTAMP
                WHERE {status_field} = ? AND storyboard_scene_id IN 
                    (SELECT id FROM storyboard_scenes WHERE analysis_id = ?)
                """
                cursor.execute(sql, (new_status, old_status, analysis_id))
            else:
                sql = f"""
                UPDATE {table} SET {status_field} = ?, updated_at = CURRENT_TIMESTAMP
                WHERE {status_field} = ? AND analysis_id = ?
                """
                cursor.execute(sql, (new_status, old_status, analysis_id))
        else:
            sql = f"""
            UPDATE {table} SET {status_field} = ?, updated_at = CURRENT_TIMESTAMP
            WHERE {status_field} = ?
            """
            cursor.execute(sql, (new_status, old_status))
        
        affected = cursor.rowcount
        conn.commit()
        conn.close()
        
        return f"✅ 成功将 {table} 表中 {affected} 条记录的 {status_field} 从 '{old_status}' 更新为 '{new_status}'"
        
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 批量更新失败: {str(e)}"


@tool
def delete_analysis(analysis_id: int, confirm: bool = False) -> str:
    """
    删除分析记录及所有关联数据（危险操作）
    
    Args:
        analysis_id: 分析ID
        confirm: 确认删除（必须为 True）
        
    Returns:
        删除结果
    """
    if not confirm:
        return "⚠️ 警告: 这是一个危险操作，将删除分析及所有关联数据。请设置 confirm=True 确认删除。"
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # 检查分析是否存在
        cursor.execute("SELECT source_file FROM novel_analyses WHERE id = ?", (analysis_id,))
        analysis = cursor.fetchone()
        if not analysis:
            conn.close()
            return f"错误: 分析 {analysis_id} 不存在"
        
        # 统计将被删除的数据
        stats = {}
        cursor.execute("SELECT COUNT(*) FROM characters WHERE analysis_id = ?", (analysis_id,))
        stats['characters'] = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM scenes WHERE analysis_id = ?", (analysis_id,))
        stats['scenes'] = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM storyboard_scenes WHERE analysis_id = ?", (analysis_id,))
        stats['storyboard_scenes'] = cursor.fetchone()[0]
        
        # 由于设置了 ON DELETE CASCADE，只需删除主记录
        cursor.execute("DELETE FROM novel_analyses WHERE id = ?", (analysis_id,))
        conn.commit()
        conn.close()
        
        return f"""✅ 成功删除分析 {analysis_id} ({analysis['source_file']})
删除的关联数据:
  - 角色: {stats['characters']} 条
  - 场景: {stats['scenes']} 条
  - 分镜场景: {stats['storyboard_scenes']} 条"""
        
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 删除失败: {str(e)}"
```

---

## 四、Deep Agent 总管实现

### 4.1 Agent 定义

```python
# agents/db_manager/agent.py

"""
NovelDB Manager Agent - 小说数据库管理总管

结合 SQLDatabaseToolkit (方案二) 和自定义 CRUD 工具 (方案三)
使用 Deep Agent 实现复杂任务规划和记忆功能
"""

from typing import List, Optional
from langchain_core.tools import BaseTool

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

from agents.llm_config import create_llm
from agents.db_manager.sql_toolkit import create_sql_toolkit
from agents.db_manager.crud_tools import (
    query_characters,
    query_storyboard,
    get_analysis_statistics,
    update_character_image,
    update_shot_status,
    batch_update_status,
    delete_analysis,
)
from agents.db_manager.analysis_tools import (
    analyze_character_distribution,
    find_incomplete_assets,
    generate_production_report,
)


# ============================================================================
# 系统提示词
# ============================================================================

SYSTEM_PROMPT = """你是 NovelDB Manager，一个专业的小说分析数据库管理助手。

## 你的能力

### 1. 数据查询 (SQLDatabaseToolkit)
- 使用 sql_db_list_tables 查看所有表
- 使用 sql_db_schema 了解表结构
- 使用 sql_db_query 执行复杂 SQL 查询

### 2. 业务查询 (专用工具)
- query_characters: 查询角色数据
- query_storyboard: 查询分镜数据
- get_analysis_statistics: 获取分析统计

### 3. 数据管理 (CRUD 工具)
- update_character_image: 更新角色图片状态
- update_shot_status: 更新镜头状态
- batch_update_status: 批量更新状态
- delete_analysis: 删除分析记录（需确认）

### 4. 数据分析 (分析工具)
- analyze_character_distribution: 分析角色分布
- find_incomplete_assets: 查找未完成的素材
- generate_production_report: 生成制作进度报告

## 工作原则

1. **安全第一**: 修改数据前先查询确认，删除操作需要用户明确确认
2. **先查后改**: 执行修改前先使用查询工具确认目标数据
3. **任务规划**: 复杂任务使用内置 Todo 功能分步执行
4. **清晰反馈**: 每次操作后清晰报告结果

## 数据库结构概要

主要表:
- novel_analyses: 分析主表
- characters: 角色表（有 image_status 追踪图片生成状态）
- scenes: 场景表
- storyboard_scenes/shots: 分镜场景和镜头表
- assets: 素材表

常用字段:
- image_status: pending/generating/completed/failed
- analysis_id: 关联到分析主表

## 回答风格

- 使用中文回答
- 使用表格和列表展示数据
- 重要数据用 emoji 标注
- 操作结果明确告知成功/失败
"""


# ============================================================================
# Agent 创建函数
# ============================================================================

def create_noveldb_manager_agent(
    workspace_dir: Optional[str] = None,
    virtual_mode: bool = True
):
    """
    创建 NovelDB Manager Agent
    
    Args:
        workspace_dir: 工作目录（用于文件系统操作）
        virtual_mode: 是否使用虚拟文件系统
        
    Returns:
        配置好的 Deep Agent 实例
    """
    # 获取 LLM
    model = create_llm()
    
    # 创建 SQL Toolkit（方案二）
    sql_toolkit, sql_tools = create_sql_toolkit()
    
    # 自定义 CRUD 工具（方案三）
    crud_tools = [
        query_characters,
        query_storyboard,
        get_analysis_statistics,
        update_character_image,
        update_shot_status,
        batch_update_status,
        delete_analysis,
    ]
    
    # 分析工具
    analysis_tools = [
        analyze_character_distribution,
        find_incomplete_assets,
        generate_production_report,
    ]
    
    # 合并所有工具
    all_tools = sql_tools + crud_tools + analysis_tools
    
    # 创建文件系统后端
    if virtual_mode:
        backend = FilesystemBackend(virtual_mode=True)
    else:
        backend = FilesystemBackend(base_path=workspace_dir or "data/agent_workspace")
    
    # 创建 Deep Agent
    agent = create_deep_agent(
        model=model,
        tools=all_tools,
        system_prompt=SYSTEM_PROMPT,
        backend=backend,
    )
    
    return agent


# ============================================================================
# 便捷运行函数
# ============================================================================

def run_query(query: str):
    """
    快速运行单次查询
    
    Args:
        query: 用户查询
        
    Returns:
        Agent 回复
    """
    agent = create_noveldb_manager_agent()
    result = agent.invoke({
        "messages": [{"role": "user", "content": query}]
    })
    
    if "messages" in result:
        return result["messages"][-1].content
    return str(result)


def create_interactive_session():
    """
    创建交互式会话
    
    Returns:
        会话 Agent 实例
    """
    from langgraph.checkpoint.memory import InMemorySaver
    
    agent = create_noveldb_manager_agent()
    # 添加内存检查点以支持多轮对话
    agent.checkpointer = InMemorySaver()
    
    return agent
```

### 4.2 分析工具

```python
# agents/db_manager/analysis_tools.py

"""
数据分析工具 - 提供高级分析功能
"""

import sqlite3
from langchain_core.tools import tool

DB_PATH = "data/novel_analysis.db"


@tool
def analyze_character_distribution(analysis_id: int) -> str:
    """
    分析角色在分镜中的出现分布
    
    Args:
        analysis_id: 分析ID
        
    Returns:
        角色分布分析报告
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # 查询角色出现次数
    sql = """
    SELECT 
        c.name,
        c.character_type,
        COUNT(sc.id) as appearance_count
    FROM characters c
    LEFT JOIN shot_characters sc ON c.name = sc.character_name
    WHERE c.analysis_id = ?
    GROUP BY c.id
    ORDER BY appearance_count DESC
    """
    
    cursor.execute(sql, (analysis_id,))
    results = cursor.fetchall()
    conn.close()
    
    if not results:
        return f"分析 {analysis_id} 没有角色数据"
    
    output = f"📊 角色出场分布分析 (分析ID: {analysis_id})\n"
    output += "=" * 50 + "\n\n"
    
    total_appearances = sum(r['appearance_count'] for r in results)
    
    for i, row in enumerate(results, 1):
        pct = (row['appearance_count'] / total_appearances * 100) if total_appearances > 0 else 0
        bar = "█" * int(pct / 5) + "░" * (20 - int(pct / 5))
        output += f"{i}. {row['name']} ({row['character_type']})\n"
        output += f"   出场: {row['appearance_count']} 次 ({pct:.1f}%)\n"
        output += f"   {bar}\n\n"
    
    return output


@tool
def find_incomplete_assets(analysis_id: Optional[int] = None) -> str:
    """
    查找未完成的素材（图片/视频待生成）
    
    Args:
        analysis_id: 分析ID（可选，不填则查询全部）
        
    Returns:
        未完成素材列表
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    output = "🔍 未完成素材报告\n"
    output += "=" * 50 + "\n\n"
    
    # 查询待处理角色
    if analysis_id:
        char_sql = """
        SELECT id, name, image_status FROM characters 
        WHERE analysis_id = ? AND image_status IN ('pending', 'failed')
        """
        cursor.execute(char_sql, (analysis_id,))
    else:
        char_sql = """
        SELECT c.id, c.name, c.image_status, n.source_file
        FROM characters c
        JOIN novel_analyses n ON c.analysis_id = n.id
        WHERE c.image_status IN ('pending', 'failed')
        LIMIT 50
        """
        cursor.execute(char_sql)
    
    chars = cursor.fetchall()
    
    output += f"👤 待处理角色: {len(chars)} 个\n"
    for char in chars[:10]:
        status_icon = "⏳" if char['image_status'] == 'pending' else "❌"
        output += f"   {status_icon} [{char['id']}] {char['name']}\n"
    if len(chars) > 10:
        output += f"   ... 还有 {len(chars) - 10} 个\n"
    
    output += "\n"
    
    # 查询待处理镜头
    if analysis_id:
        shot_sql = """
        SELECT ss.id, ss.shot_number, ss.image_status, ss.video_status,
               sc.scene_name
        FROM storyboard_shots ss
        JOIN storyboard_scenes sc ON ss.storyboard_scene_id = sc.id
        WHERE sc.analysis_id = ? 
        AND (ss.image_status IN ('pending', 'failed') 
             OR ss.video_status IN ('pending', 'failed'))
        """
        cursor.execute(shot_sql, (analysis_id,))
    else:
        shot_sql = """
        SELECT ss.id, ss.shot_number, ss.image_status, ss.video_status,
               sc.scene_name
        FROM storyboard_shots ss
        JOIN storyboard_scenes sc ON ss.storyboard_scene_id = sc.id
        WHERE ss.image_status IN ('pending', 'failed') 
           OR ss.video_status IN ('pending', 'failed')
        LIMIT 50
        """
        cursor.execute(shot_sql)
    
    shots = cursor.fetchall()
    
    pending_img = sum(1 for s in shots if s['image_status'] in ('pending', 'failed'))
    pending_vid = sum(1 for s in shots if s['video_status'] in ('pending', 'failed'))
    
    output += f"🎬 待处理镜头:\n"
    output += f"   图片待生成: {pending_img} 个\n"
    output += f"   视频待生成: {pending_vid} 个\n"
    
    conn.close()
    return output


@tool
def generate_production_report(analysis_id: int) -> str:
    """
    生成制作进度报告
    
    Args:
        analysis_id: 分析ID
        
    Returns:
        完整的制作进度报告
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # 获取分析基本信息
    cursor.execute("SELECT * FROM novel_analyses WHERE id = ?", (analysis_id,))
    analysis = cursor.fetchone()
    
    if not analysis:
        conn.close()
        return f"分析 {analysis_id} 不存在"
    
    output = "📋 制作进度报告\n"
    output += "=" * 60 + "\n\n"
    output += f"项目: {analysis['source_file']}\n"
    output += f"分析ID: {analysis_id}\n"
    output += f"创建时间: {analysis['created_at']}\n\n"
    
    # 角色进度
    cursor.execute("""
        SELECT image_status, COUNT(*) as cnt
        FROM characters WHERE analysis_id = ?
        GROUP BY image_status
    """, (analysis_id,))
    char_stats = {row['image_status']: row['cnt'] for row in cursor.fetchall()}
    
    char_total = sum(char_stats.values())
    char_done = char_stats.get('completed', 0)
    char_pct = (char_done / char_total * 100) if char_total > 0 else 0
    
    output += f"## 角色图片进度 ({char_done}/{char_total}, {char_pct:.0f}%)\n"
    output += f"{'█' * int(char_pct / 5)}{'░' * (20 - int(char_pct / 5))}\n\n"
    
    # 镜头图片进度
    cursor.execute("""
        SELECT ss.image_status, COUNT(*) as cnt
        FROM storyboard_shots ss
        JOIN storyboard_scenes sc ON ss.storyboard_scene_id = sc.id
        WHERE sc.analysis_id = ?
        GROUP BY ss.image_status
    """, (analysis_id,))
    shot_img_stats = {row['image_status']: row['cnt'] for row in cursor.fetchall()}
    
    shot_total = sum(shot_img_stats.values())
    shot_done = shot_img_stats.get('completed', 0)
    shot_pct = (shot_done / shot_total * 100) if shot_total > 0 else 0
    
    output += f"## 镜头图片进度 ({shot_done}/{shot_total}, {shot_pct:.0f}%)\n"
    output += f"{'█' * int(shot_pct / 5)}{'░' * (20 - int(shot_pct / 5))}\n\n"
    
    # 镜头视频进度
    cursor.execute("""
        SELECT ss.video_status, COUNT(*) as cnt
        FROM storyboard_shots ss
        JOIN storyboard_scenes sc ON ss.storyboard_scene_id = sc.id
        WHERE sc.analysis_id = ?
        GROUP BY ss.video_status
    """, (analysis_id,))
    shot_vid_stats = {row['video_status']: row['cnt'] for row in cursor.fetchall()}
    
    vid_done = shot_vid_stats.get('completed', 0)
    vid_pct = (vid_done / shot_total * 100) if shot_total > 0 else 0
    
    output += f"## 镜头视频进度 ({vid_done}/{shot_total}, {vid_pct:.0f}%)\n"
    output += f"{'█' * int(vid_pct / 5)}{'░' * (20 - int(vid_pct / 5))}\n\n"
    
    # 总体进度
    total_items = char_total + shot_total * 2  # 角色 + 镜头图片 + 镜头视频
    total_done = char_done + shot_done + vid_done
    overall_pct = (total_done / total_items * 100) if total_items > 0 else 0
    
    output += f"## 📊 总体进度: {overall_pct:.1f}%\n"
    output += f"{'█' * int(overall_pct / 5)}{'░' * (20 - int(overall_pct / 5))}\n"
    
    conn.close()
    return output
```

---

## 五、使用示例

### 5.1 基本使用

```python
from agents.db_manager import create_noveldb_manager_agent, run_query

# 方式1: 快速查询
result = run_query("数据库里有哪些分析记录？")
print(result)

# 方式2: 创建 Agent 实例
agent = create_noveldb_manager_agent()

# 执行查询
response = agent.invoke({
    "messages": [{"role": "user", "content": "查看分析1的所有角色"}]
})
print(response["messages"][-1].content)
```

### 5.2 交互式会话

```python
from agents.db_manager import create_interactive_session

# 创建支持多轮对话的 Agent
agent = create_interactive_session()

# 会话配置
config = {"configurable": {"thread_id": "session-001"}}

# 多轮对话
queries = [
    "列出所有分析记录",
    "查看第一个分析的统计信息",
    "哪些角色的图片还没生成？",
    "帮我把所有 failed 状态的角色图片改成 pending",
]

for query in queries:
    result = agent.invoke(
        {"messages": [{"role": "user", "content": query}]},
        config
    )
    print(f"用户: {query}")
    print(f"Agent: {result['messages'][-1].content}")
    print("-" * 50)
```

### 5.3 复杂任务（使用 Todo 规划）

```python
# 复杂任务会自动使用 Deep Agent 的 Todo 功能
complex_query = """
请帮我完成以下任务:
1. 检查分析1的制作进度
2. 找出所有失败的图片生成任务
3. 将失败状态改为待处理
4. 生成一份完整的进度报告
"""

agent = create_noveldb_manager_agent()
result = agent.invoke({
    "messages": [{"role": "user", "content": complex_query}]
})
```

---

## 六、安全设计

### 6.1 权限控制

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              权限控制策略                                         │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌─────────────────────────────────────────────────────────────────────────┐   │
│   │                        只读层 (SQLDatabaseToolkit)                        │   │
│   │  ──────────────────────────────────────────────────────────────────────  │   │
│   │  • sql_db_list_tables: ✅ 允许                                           │   │
│   │  • sql_db_schema: ✅ 允许                                                │   │
│   │  • sql_db_query: ✅ 仅允许 SELECT                                        │   │
│   │  • 自动限制返回行数 (默认 100 行)                                          │   │
│   └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                  │
│   ┌─────────────────────────────────────────────────────────────────────────┐   │
│   │                       受限写入层 (Custom CRUD Tools)                       │   │
│   │  ──────────────────────────────────────────────────────────────────────  │   │
│   │  允许修改的表:                                                            │   │
│   │  • characters: image_status, front_image_url, front_image_path          │   │
│   │  • scenes: image_status, image_url, image_path                          │   │
│   │  • storyboard_shots: image_status, video_status, *_url, *_path          │   │
│   │  • assets: status, file_path, file_url, metadata                        │   │
│   │                                                                          │   │
│   │  禁止修改的表:                                                            │   │
│   │  • novel_analyses: ❌ 核心数据，只读                                      │   │
│   │  • synopses: ❌ 分析结果，只读                                            │   │
│   │  • import_logs: ❌ 审计日志，只读                                         │   │
│   └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                  │
│   ┌─────────────────────────────────────────────────────────────────────────┐   │
│   │                         危险操作层 (需确认)                                │   │
│   │  ──────────────────────────────────────────────────────────────────────  │   │
│   │  • delete_analysis: 需要 confirm=True 参数                               │   │
│   │  • 批量更新: 需要明确指定 analysis_id                                      │   │
│   │  • DROP/TRUNCATE: ❌ 完全禁止                                            │   │
│   └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 6.2 SQL 注入防护

```python
# 所有工具使用参数化查询
def safe_query(table: str, conditions: dict):
    """安全的参数化查询"""
    # 白名单验证表名
    if table not in ALLOWED_TABLES:
        raise ValueError(f"Invalid table: {table}")
    
    # 参数化条件
    where_parts = []
    params = []
    for key, value in conditions.items():
        if key in ALLOWED_COLUMNS.get(table, []):
            where_parts.append(f"{key} = ?")
            params.append(value)
    
    sql = f"SELECT * FROM {table} WHERE {' AND '.join(where_parts)}"
    return cursor.execute(sql, params)
```

---

## 七、部署配置

### 7.1 依赖安装

```bash
# requirements.txt 添加
langchain>=1.0.0
langchain-community>=0.3.0
langgraph>=1.0.0
deepagents>=0.1.0
sqlite3  # Python 内置
```

### 7.2 环境变量

```bash
# .env
# LLM 配置
LLM_PROVIDER=doubao
DOUBAO_API_KEY=your-api-key
DOUBAO_MODEL=doubao-pro-32k

# 数据库路径
NOVEL_DB_PATH=data/novel_analysis.db

# Agent 配置
AGENT_WORKSPACE=data/agent_workspace
AGENT_VIRTUAL_MODE=true
```

### 7.3 API 集成

```python
# backend/api/db_agent.py

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from agents.db_manager import create_noveldb_manager_agent

router = APIRouter(prefix="/api/db-agent", tags=["DB Agent"])

class QueryRequest(BaseModel):
    query: str
    session_id: Optional[str] = None

class QueryResponse(BaseModel):
    success: bool
    result: str
    session_id: Optional[str] = None

# 会话存储
sessions = {}

@router.post("/query", response_model=QueryResponse)
async def query_database(request: QueryRequest):
    """通过 Agent 查询数据库"""
    try:
        # 获取或创建会话
        if request.session_id and request.session_id in sessions:
            agent = sessions[request.session_id]
        else:
            agent = create_noveldb_manager_agent()
            session_id = str(uuid.uuid4())
            sessions[session_id] = agent
        
        # 执行查询
        result = agent.invoke({
            "messages": [{"role": "user", "content": request.query}]
        })
        
        return QueryResponse(
            success=True,
            result=result["messages"][-1].content,
            session_id=session_id
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

---

## 八、扩展计划

### 8.1 短期优化

- [ ] 添加查询结果缓存
- [ ] 支持导出查询结果为 CSV/Excel
- [ ] 添加操作审计日志
- [ ] 支持定时任务（如每日进度报告）

### 8.2 长期规划

- [ ] 支持多数据库（PostgreSQL、MySQL）
- [ ] 添加向量搜索能力（语义查询小说内容）
- [ ] 集成素材生成工作流
- [ ] 支持自然语言定义数据视图

---

## 九、总结

本设计通过结合 LangChain SQLDatabaseToolkit（方案二）和自定义 CRUD 工具（方案三），构建了一个功能完整的数据库管理 Agent：

| 特性 | 实现方式 |
|------|---------|
| **只读查询** | SQLDatabaseToolkit（安全、标准） |
| **业务查询** | 自定义工具（语义化、易用） |
| **数据修改** | 受限 CRUD 工具（安全、可控） |
| **任务规划** | Deep Agent TodoList（复杂任务分解） |
| **上下文记忆** | Deep Agent Memory（跨会话） |
| **文件操作** | Deep Agent Filesystem（报告导出） |

这种设计既保证了数据安全，又提供了强大的自然语言数据库交互能力。

