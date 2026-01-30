# -*- coding: utf-8 -*-
"""
🎯 Skills 按需加载系统

实现 Progressive Disclosure 模式，让 Agent 按需加载工具，而不是一次性加载全部。

核心概念:
- Skill: 一组相关工具的集合，包含工具列表和专属提示词
- 初始只加载核心工具（查询类）
- 需要操作时通过 load_skill() 加载对应技能

使用方式:
    from backend.db_tools.skills import (
        SKILL_REGISTRY,
        CORE_TOOLS,
        load_skill,
        list_available_skills,
        get_loaded_skills,
        reset_skills,
        create_skills_agent_tools,
    )
"""

from typing import Dict, List, Optional, Set, Any, Union, Annotated
from dataclasses import dataclass, field
from langchain_core.tools import tool, BaseTool, InjectedToolCallId
from langchain_core.messages import ToolMessage
from langgraph.types import Command

# 导入所有工具分类
from .project_tools import PROJECT_TOOLS
from .character_tools import CHARACTER_TOOLS
from .prop_tools import PROP_TOOLS
from .scene_tools import SCENE_TOOLS
from .shot_tools import SHOT_TOOLS
from .relation_tools import RELATION_TOOLS
from .asset_tools import ASSET_TOOLS
from .style_tools import STYLE_TOOLS
from .public_library_tools import PUBLIC_LIBRARY_TOOLS
from .image_generation_tools import IMAGE_GENERATION_TOOLS
from .screenplay_tools import SCREENPLAY_TOOLS


# ============================================================================
#                              技能状态管理
# ============================================================================

@dataclass
class SkillState:
    """技能状态管理器"""
    loaded_skills: Set[str] = field(default_factory=set)
    active_tools: Dict[str, BaseTool] = field(default_factory=dict)
    
    def is_loaded(self, skill_name: str) -> bool:
        return skill_name in self.loaded_skills
    
    def mark_loaded(self, skill_name: str):
        self.loaded_skills.add(skill_name)
    
    def reset(self):
        self.loaded_skills.clear()
        self.active_tools.clear()
    
    def get_loaded_list(self) -> List[str]:
        return list(self.loaded_skills)


# 全局技能状态（线程安全版本可以使用 contextvars）
_skill_state = SkillState()


def get_skill_state() -> SkillState:
    """获取当前技能状态"""
    return _skill_state


def reset_skills():
    """重置所有技能状态（新会话时调用）"""
    _skill_state.reset()


def get_loaded_skills() -> List[str]:
    """获取已加载的技能列表"""
    return _skill_state.get_loaded_list()


# ============================================================================
#                              技能定义
# ============================================================================

@dataclass
class SkillDefinition:
    """技能定义"""
    name: str                      # 技能名称（中文）
    description: str               # 简短描述
    tools: List[BaseTool]          # 包含的工具列表
    prompt: str                    # 加载后显示的提示词
    keywords: List[str] = field(default_factory=list)  # 触发关键词


# 从各工具列表中提取需要的工具
def _get_tool_by_name(tools: List[BaseTool], name: str) -> Optional[BaseTool]:
    """根据名称获取工具"""
    for t in tools:
        if t.name == name:
            return t
    return None


# 提取关系工具中的角色相关部分
_relation_character_tools = [
    t for t in RELATION_TOOLS 
    if t.name in ['add_character_relation', 'query_character_relations']
]

# 提取关系工具中的分镜相关部分
_relation_shot_tools = [
    t for t in RELATION_TOOLS 
    if t.name in [
        'add_shot_character', 'remove_shot_character',
        'add_shot_prop', 'remove_shot_prop',
        'add_scene_character', 'remove_scene_character'
    ]
]


# 技能注册表
SKILL_REGISTRY: Dict[str, SkillDefinition] = {
    "project_info": SkillDefinition(
        name="项目管理",
        description="项目创建、更新、删除等操作",
        keywords=["项目", "project", "创建项目", "删除项目", "更新项目"],
        tools=PROJECT_TOOLS,
        prompt="""## [FILE] 项目管理工具已加载

可用操作:
- `create_project`: 创建新项目
- `get_project_info`: 获取项目信息
- `update_project`: 更新项目信息
- `delete_project`: 删除项目 (需要 confirm=True)
- `list_projects`: 列出所有项目
- `get_project_stats`: 获取项目统计
- `update_project_meta`: 更新项目元数据

[WARN]️ 删除项目会同时删除所有关联数据，请谨慎操作！
""",
    ),
    
    "character_management": SkillDefinition(
        name="角色管理",
        description="角色创建、编辑、关系管理、语音设置",
        keywords=["角色", "人物", "character", "关系", "别名", "语音"],
        tools=CHARACTER_TOOLS + _relation_character_tools,
        prompt="""## 🎭 角色管理工具已加载

**创建/编辑:**
- `create_character`: 创建角色
- `update_character`: 更新角色
- `delete_character`: 删除角色 (需要 confirm=True)
- `query_characters`: 查询角色列表
- `count_characters`: 统计角色数量

**扩展功能:**
- `add_character_alias`: 添加角色别名
- `set_character_voice`: 设置角色语音
- `add_character_relation`: 创建角色关系（如：师徒、兄弟）
- `query_character_relations`: 查询角色关系

**公共库:**
- `import_from_public_character`: 从公共库导入角色
- `publish_character_to_public`: 发布角色到公共库

### 创建角色示例:
```
create_character(
    name="李白",
    gender="male",
    age="25岁",
    role_type="protagonist",
    personality="豪放不羁，才华横溢",
    appearance="白衣飘飘，手持折扇"
)
```
""",
    ),
    
    "scene_storyboard": SkillDefinition(
        name="场景分镜",
        description="场景和分镜的创建、编辑、排序，以及场景多角度镜头管理",
        keywords=["场景", "分镜", "scene", "shot", "镜头", "台词", "画面", "角度", "camera", "angle", "机位"],
        tools=SCENE_TOOLS + SHOT_TOOLS + _relation_shot_tools,
        prompt="""## 🎬 场景分镜工具已加载

### 场景管理:
- `create_scene`: 创建场景
- `update_scene`: 更新场景
- `delete_scene`: 删除场景 (会同时删除关联分镜!)
- `query_scenes`: 查询场景列表
- `reorder_scenes`: 重排场景顺序
- `import_from_public_scene`: 从公共库导入
- `publish_scene_to_public`: 发布到公共库

### 📐 场景镜头角度（多角度支持）:
- `get_scene_camera_angles`: 获取场景所有镜头角度
- `create_scene_camera_angle`: 创建单个镜头角度
- `update_scene_camera_angle`: 更新镜头角度
- `delete_scene_camera_angle`: 删除镜头角度
- `batch_create_scene_camera_angles`: 批量创建（会先删除旧角度）

**角度字段说明**:
- `angle_index`: 角度序号（0为主视角）
- `angle_name`: 角度名称（如"主视角"、"侧面特写"）
- `shot_type`: 景别（wide/medium/close_up 等）
- `camera_position`: 机位方位
- `camera_height`: 机位高度
- `focal_length`: 焦段
- `composition_description`: 构图描述
- `prompt`: 绘图提示词

### 分镜管理:
- `create_shot`: 创建分镜
- `update_shot`: 更新分镜
- `delete_shot`: 删除分镜
- `query_shots`: 查询分镜列表 (需要 scene_id)
- `reorder_shots`: 重排分镜顺序
- `insert_shot_after`: 在指定分镜后插入
- `batch_create_shots`: 批量创建分镜
- `set_shot_dialogue`: 设置台词
- `set_shot_audio_hints`: 设置音效/BGM提示

### 关联管理:
- `add_shot_character`: 为分镜添加角色
- `remove_shot_character`: 移除分镜角色
- `add_shot_prop`: 为分镜添加道具
- `add_scene_character`: 为场景添加角色

### 镜头类型:
extreme_wide(远景), wide(全景), full(全身), medium(中景), 
close_up(特写), extreme_close(极特写), insert(插入镜头), pov(主观镜头)
""",
    ),
    
    "prop_management": SkillDefinition(
        name="道具管理",
        description="道具的创建、编辑、分配给角色",
        keywords=["道具", "物品", "prop", "武器", "装备"],
        tools=PROP_TOOLS,
        prompt="""## [TOOL] 道具管理工具已加载

可用操作:
- `create_prop`: 创建道具
- `get_prop`: 获取道具详情
- `update_prop`: 更新道具
- `delete_prop`: 删除道具
- `query_props`: 查询道具列表
- `count_props`: 统计道具数量
- `set_prop_owner`: 设置道具持有者（分配给角色）
- `get_character_props`: 获取角色拥有的道具
- `import_from_public_prop`: 从公共库导入
- `publish_prop_to_public`: 发布道具到公共库

### 创建道具示例:
```
create_prop(
    name="青龙偃月刀",
    prop_type="weapon",
    description="关羽的标志性武器",
    appearance="长柄大刀，刀身镶有青龙图案"
)
```
""",
    ),
    
    "asset_generation": SkillDefinition(
        name="素材生成",
        description="图像生成、素材版本管理",
        keywords=["图片", "生图", "image", "素材", "生成", "图像", "版本"],
        tools=ASSET_TOOLS + IMAGE_GENERATION_TOOLS,
        prompt="""## 🎨 素材生成工具已加载

### 图像生成:
- `generate_character_image`: 生成角色图片
- `generate_scene_image`: 生成场景图片
- `generate_shot_image`: 生成分镜图片
- `generate_prop_image`: 生成道具图片
- `regenerate_image`: 重新生成图片
- `get_entity_image_status`: 查询生成状态

### 批量生成:
- `batch_generate_character_images`: 批量生成角色图
- `batch_generate_scene_images`: 批量生成场景图
- `batch_generate_shot_images`: 批量生成分镜图
- `batch_generate_prop_images`: 批量生成道具图

### 素材管理:
- `create_asset`: 创建素材记录
- `get_asset`: 获取素材详情
- `update_asset`: 更新素材
- `delete_asset`: 删除素材
- `query_assets`: 查询素材列表
- `get_entity_assets`: 获取实体的所有素材
- `set_asset_status`: 设置素材状态
- `create_asset_version`: 创建新版本
- `rollback_asset_version`: 回滚到历史版本
- `get_asset_versions`: 获取版本历史
- `get_pending_assets`: 获取待处理素材
- `get_asset_stats`: 素材统计

### 生成图片示例:
```
generate_character_image(
    character_id=1,
    prompt="白衣少年，手持长剑，飘逸长发",
    model="seedream-4.5",
    size="2K"
)
```
""",
    ),
    
    "style_library": SkillDefinition(
        name="风格公共库",
        description="风格设置、公共资源库搜索",
        keywords=["风格", "style", "模板", "锚点", "公共库", "导入"],
        tools=STYLE_TOOLS + PUBLIC_LIBRARY_TOOLS,
        prompt="""## 🎨 风格和公共库工具已加载

### 风格管理:
- `get_style_anchor`: 获取项目风格锚点
- `update_style_anchor`: 更新风格锚点（设置全局风格）
- `apply_style_template`: 应用风格模板
- `list_style_templates`: 列出可用模板
- `get_style_template`: 获取模板详情
- `create_style_template`: 创建自定义模板

### 公共资源库:
- `search_public_characters`: 搜索公共角色
- `get_public_character`: 获取公共角色详情
- `search_public_props`: 搜索公共道具
- `get_public_prop`: 获取公共道具详情
- `search_public_scenes`: 搜索公共场景
- `get_public_scene`: 获取公共场景详情
- `list_popular_resources`: 热门资源
- `list_builtin_resources`: 内置资源

### 风格类别:
anime(动漫), realistic(写实), comic(漫画), watercolor(水彩), 
3d(3D渲染), pixel(像素), sketch(素描)
""",
    ),
    
    "screenplay_management": SkillDefinition(
        name="剧本管理",
        description="剧本读取、编辑、改写，小说原文查看",
        keywords=["剧本", "screenplay", "原文", "source", "改写", "rewrite", "source_text"],
        tools=SCREENPLAY_TOOLS,
        prompt="""## 📜 剧本管理工具已加载

### 读取操作:
- `get_screenplay`: 获取剧本内容（全部或按场景）
- `get_source_content`: 获取小说原文
- `get_screenplay_stats`: 剧本统计信息

### 编辑操作:
- `update_screenplay`: 更新整体剧本内容
- `update_scene_source_text`: 更新场景剧本片段

### 改写操作:
- `rewrite_screenplay`: AI 智能改写剧本（可参考原文）

### 同步操作:
- `batch_sync_scene_source_text`: 从总剧本同步到各场景

### 数据结构说明:
- **Project.screenplay**: 完整的剧本文本
- **Scene.source_text**: 每个场景对应的剧本片段  
- **Project.source_content**: 原始的小说文本

### 使用示例:
```python
# 查看完整剧本
get_screenplay()

# 查看指定场景剧本
get_screenplay(scene_id=3)

# 查看小说原文
get_source_content(max_length=5000)

# AI 改写剧本（参考原文）
rewrite_screenplay(
    scene_id=3,
    instruction="增加更多对话，让场景更生动",
    reference_original=True
)

# 更新场景剧本
update_scene_source_text(scene_id=3, source_text="新的剧本内容...")
```
""",
    ),
}


# ============================================================================
#                              核心工具（始终可用）
# ============================================================================

# 从各模块提取核心查询工具
_core_query_tools: List[BaseTool] = []

# 从 PROJECT_TOOLS 提取
for t in PROJECT_TOOLS:
    if t.name in ['get_project_info', 'get_project_stats']:
        _core_query_tools.append(t)

# 从 CHARACTER_TOOLS 提取（包含常用的增删改查操作）
for t in CHARACTER_TOOLS:
    if t.name in ['query_characters', 'count_characters', 'get_character', 'create_character', 'update_character', 'delete_character']:
        _core_query_tools.append(t)

# 从 SCENE_TOOLS 提取（包含常用的增删改查操作）
for t in SCENE_TOOLS:
    if t.name in ['query_scenes', 'get_scene', 'create_scene', 'update_scene', 'delete_scene']:
        _core_query_tools.append(t)

# 从 SHOT_TOOLS 提取（包含常用的增删改查操作）
for t in SHOT_TOOLS:
    if t.name in ['query_shots', 'get_shot', 'create_shot', 'update_shot', 'delete_shot']:
        _core_query_tools.append(t)

# 从 RELATION_TOOLS 提取（分镜角色关联，创建分镜时需要）
for t in RELATION_TOOLS:
    if t.name in ['add_shot_character', 'remove_shot_character']:
        _core_query_tools.append(t)


# ============================================================================
#                              Skills 工具
# ============================================================================

@tool
def load_skill(
    skill_name: str,
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> Command:
    """
    加载指定技能的工具集。
    
    在需要执行特定领域操作前调用此工具加载对应技能。
    加载后该技能的所有工具将可用。
    
    Args:
        skill_name: 技能名称，可选值:
            - project_info: 项目管理（创建/更新/删除项目）
            - character_management: 角色管理（创建角色、设置关系）
            - scene_storyboard: 场景分镜（创建场景、添加分镜）
            - prop_management: 道具管理（创建/编辑道具）
            - asset_generation: 素材生成（生成图片、管理版本）
            - style_library: 风格公共库（设置风格、导入资源）
    
    Returns:
        Command 更新 state.loaded_skills，并返回加载结果
    """
    local_state = get_skill_state()
    
    if skill_name not in SKILL_REGISTRY:
        available = ", ".join(SKILL_REGISTRY.keys())
        # 返回错误消息，不更新 state
        return Command(
            update={
                "messages": [
                    ToolMessage(
                        content=f"❌ 未知技能: {skill_name}\n\n可用技能: {available}",
                        tool_call_id=tool_call_id
                    )
                ]
            }
        )
    
    skill = SKILL_REGISTRY[skill_name]
    
    # 检查是否已加载（本地状态）
    if local_state.is_loaded(skill_name):
        tool_names = [t.name for t in skill.tools]
        message = f"""[INFO] 技能 [{skill.name}] 已加载，无需重复加载。

已包含 {len(tool_names)} 个工具，可直接使用。

{skill.prompt}"""
        return Command(
            update={
                "messages": [
                    ToolMessage(content=message, tool_call_id=tool_call_id)
                ]
            }
        )
    
    # 标记为已加载（本地状态备份）
    local_state.mark_loaded(skill_name)
    
    # 注册工具到本地状态
    for t in skill.tools:
        local_state.active_tools[t.name] = t
    
    tool_names = [t.name for t in skill.tools]
    
    message = f"""[OK] 技能 [{skill.name}] 加载成功！

包含 {len(tool_names)} 个工具:
{', '.join(tool_names)}

{skill.prompt}"""
    
    # 返回 Command 更新 LangGraph state
    return Command(
        update={
            # 更新 loaded_skills 列表
            "loaded_skills": [skill_name],
            # 添加工具返回消息
            "messages": [
                ToolMessage(content=message, tool_call_id=tool_call_id)
            ]
        }
    )


@tool
def list_available_skills() -> str:
    """
    列出所有可用的技能及其加载状态。
    
    Returns:
        技能列表，包含名称、描述和加载状态
    """
    state = get_skill_state()
    
    output = "## 🎯 可用技能列表\n\n"
    output += "| 技能 | 名称 | 说明 | 工具数 | 状态 |\n"
    output += "|------|------|------|--------|------|\n"
    
    for skill_name, skill in SKILL_REGISTRY.items():
        status = "[OK] 已加载" if state.is_loaded(skill_name) else "⬜ 未加载"
        tool_count = len(skill.tools)
        output += f"| `{skill_name}` | {skill.name} | {skill.description} | {tool_count} | {status} |\n"
    
    loaded = state.get_loaded_list()
    if loaded:
        output += f"\n**已加载的技能**: {', '.join(loaded)}\n"
    else:
        output += "\n[TIP] **提示**: 使用 `load_skill(\"技能名\")` 加载需要的技能。\n"
    
    return output


@tool
def get_skill_info(skill_name: str) -> str:
    """
    获取指定技能的详细信息（不加载）。
    
    Args:
        skill_name: 技能名称
        
    Returns:
        技能的详细说明和包含的工具列表
    """
    if skill_name not in SKILL_REGISTRY:
        available = ", ".join(SKILL_REGISTRY.keys())
        return f"❌ 未知技能: {skill_name}\n可用技能: {available}"
    
    skill = SKILL_REGISTRY[skill_name]
    state = get_skill_state()
    
    status = "[OK] 已加载" if state.is_loaded(skill_name) else "⬜ 未加载"
    tool_names = [t.name for t in skill.tools]
    
    return f"""## {skill.name} ({skill_name}) {status}

**描述**: {skill.description}
**关键词**: {', '.join(skill.keywords)}
**工具数量**: {len(tool_names)}

**包含的工具**:
{chr(10).join(f'- {name}' for name in tool_names)}

{skill.prompt}"""


# Skills 相关的核心工具
SKILLS_TOOLS: List[BaseTool] = [
    load_skill,
    list_available_skills,
    get_skill_info,
]


# ============================================================================
#                              工具创建函数
# ============================================================================

def create_skills_agent_tools(project_id: str) -> List[BaseTool]:
    """
    创建 Skills 模式的 Agent 工具集。
    
    初始只包含:
    - Skills 管理工具 (load_skill, list_available_skills, get_skill_info)
    - 核心查询工具 (get_project_info, query_characters, query_scenes 等)
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        初始工具列表
    """
    from .base_tools import set_project_context
    
    # 设置项目上下文
    if not set_project_context(project_id):
        raise ValueError(f"项目不存在: {project_id}")
    
    # 重置技能状态（新会话）
    reset_skills()
    
    # 合并 Skills 工具 + 核心查询工具
    return SKILLS_TOOLS + _core_query_tools


def get_all_active_tools() -> List[BaseTool]:
    """
    获取当前所有活跃的工具（核心工具 + 已加载技能的工具）。
    
    Returns:
        当前可用的所有工具列表
    """
    state = get_skill_state()
    
    # 基础工具
    tools = list(SKILLS_TOOLS) + list(_core_query_tools)
    
    # 添加已加载技能的工具
    for skill_name in state.loaded_skills:
        if skill_name in SKILL_REGISTRY:
            skill = SKILL_REGISTRY[skill_name]
            for t in skill.tools:
                if t.name not in [existing.name for existing in tools]:
                    tools.append(t)
    
    return tools


def get_skill_tools(skill_name: str) -> List[BaseTool]:
    """
    获取指定技能的工具列表。
    
    Args:
        skill_name: 技能名称
        
    Returns:
        工具列表
    """
    if skill_name not in SKILL_REGISTRY:
        return []
    return SKILL_REGISTRY[skill_name].tools


def get_core_tools() -> List[BaseTool]:
    """获取核心工具列表（始终可用）"""
    return SKILLS_TOOLS + _core_query_tools


# ============================================================================
#                              统计函数
# ============================================================================

def get_skills_stats() -> Dict[str, Any]:
    """
    获取 Skills 系统统计信息。
    
    Returns:
        统计字典
    """
    state = get_skill_state()
    
    total_tools = sum(len(s.tools) for s in SKILL_REGISTRY.values())
    core_tools_count = len(_core_query_tools) + len(SKILLS_TOOLS)
    
    return {
        "total_skills": len(SKILL_REGISTRY),
        "loaded_skills": len(state.loaded_skills),
        "loaded_skill_names": state.get_loaded_list(),
        "total_tools_available": total_tools,
        "core_tools_count": core_tools_count,
        "active_tools_count": len(get_all_active_tools()),
        "skills_detail": {
            name: {
                "name": skill.name,
                "tools_count": len(skill.tools),
                "loaded": state.is_loaded(name),
            }
            for name, skill in SKILL_REGISTRY.items()
        }
    }


# ============================================================================
#                              导出
# ============================================================================

__all__ = [
    # 技能注册表
    'SKILL_REGISTRY',
    'SkillDefinition',
    
    # 状态管理
    'SkillState',
    'get_skill_state',
    'reset_skills',
    'get_loaded_skills',
    
    # 工具
    'SKILLS_TOOLS',
    'load_skill',
    'list_available_skills',
    'get_skill_info',
    
    # 核心工具
    'CORE_TOOLS',
    
    # 创建函数
    'create_skills_agent_tools',
    'get_all_active_tools',
    'get_skill_tools',
    'get_core_tools',
    
    # 统计
    'get_skills_stats',
]

# 别名
CORE_TOOLS = _core_query_tools

