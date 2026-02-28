# -*- coding: utf-8 -*-
"""
🎭 EntityExtractorAgent - 实体提取 Agent

使用 LangChain Agent 框架从小说内容中提取角色和道具。

支持两种模式:
1. 简单模式 (create_agent) - 单次快速提取
2. 深度模式 (create_deep_agent) - 多步骤详细分析

使用示例:
    # 简单模式
    agent = EntityExtractorAgent(project_id="xxx", mode="simple")
    result = agent.extract_from_file("novel.md")
    
    # 深度模式（多步骤分析）
    agent = EntityExtractorAgent(project_id="xxx", mode="deep")
    result = agent.extract_from_file("novel.md")
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from langchain_core.tools import tool
from langsmith import traceable

from core.config import LLMConfig, get_llm_config

from agents.entity_extractor_agent.models import (
    ExtractedCharacter,
    ExtractedItem,
    EntityRelationship,
    ExtractionResult,
)
from agents.entity_extractor_agent.prompts import (
    SYSTEM_PROMPT,
    BATCH_EXTRACTION_PROMPT,
    DEFAULT_STYLE_CONTEXT,
)


# ============================================================================
# 工具定义 - 供 Agent 使用
# ============================================================================

# 全局状态（用于工具间共享数据）
_agent_state: Dict[str, Any] = {
    "content": "",
    "style_context": "",
    "characters": [],
    "items": [],
    "relationships": [],
    "project_id": None,
    "db_id": None,
}


@tool
def load_novel_content(content: str) -> str:
    """
    加载小说内容到内存中准备分析
    
    Args:
        content: 小说文本内容
        
    Returns:
        加载结果
    """
    _agent_state["content"] = content
    return f"[OK] 已加载小说内容，共 {len(content)} 字符"


@tool
def set_style_context(style_prompt: str, negative_prompt: str = "", style_name: str = "") -> str:
    """
    设置美术风格上下文
    
    Args:
        style_prompt: 风格提示词（英文）
        negative_prompt: 负向提示词
        style_name: 风格名称
        
    Returns:
        设置结果
    """
    context = f"风格: {style_name or '自定义风格'}\n"
    context += f"提示词: {style_prompt}\n"
    if negative_prompt:
        context += f"负向提示词: {negative_prompt}\n"
    _agent_state["style_context"] = context
    return f"[OK] 已设置风格: {style_name or '自定义风格'}"


@tool
def extract_all_entities() -> str:
    """
    从已加载的小说内容中批量提取所有角色和道具
    
    Returns:
        提取的实体列表（JSON 格式）
    """
    content = _agent_state.get("content", "")
    if not content:
        return "❌ 请先使用 load_novel_content 加载小说内容"
    
    # 返回提示让 LLM 进行分析
    style_context = _agent_state.get("style_context") or DEFAULT_STYLE_CONTEXT
    
    return f"""请分析以下小说内容，提取角色和道具信息：

{content[:10000]}  # 截取前10000字符

风格设定：
{style_context}

请按以下 JSON 格式返回结果：
{{
    "characters": [...],
    "items": [...],
    "relationships": [...]
}}"""


@tool
def save_extracted_character(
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
    保存提取的角色信息
    
    Args:
        name: 角色名称（必填）
        gender: 性别
        age: 年龄
        role_type: 角色类型 (protagonist/supporting/minor/extra)
        personality: 性格特点
        appearance: 外貌描述
        background: 背景故事
        abilities: 能力/技能
        prompt: 绘画提示词
        
    Returns:
        保存结果
    """
    char = ExtractedCharacter(
        name=name,
        gender=gender,
        age=age,
        role_type=role_type,
        personality=personality,
        appearance=appearance,
        background=background,
        abilities=abilities,
        prompt=prompt,
    )
    _agent_state["characters"].append(char)
    return f"[OK] 已保存角色: {name}"


@tool
def save_extracted_item(
    name: str,
    category: str = "other",
    significance: str = "normal",
    description: str = "",
    abilities: str = "",
    owner_name: str = "",
    prompt: str = ""
) -> str:
    """
    保存提取的道具信息
    
    Args:
        name: 道具名称（必填）
        category: 类型 (weapon/equipment/artifact/tool/consumable/vehicle/other)
        significance: 重要程度 (key/important/normal)
        description: 描述
        abilities: 能力/功效
        owner_name: 持有者姓名
        prompt: 绘画提示词
        
    Returns:
        保存结果
    """
    item = ExtractedItem(
        name=name,
        category=category,
        significance=significance,
        description=description,
        abilities=abilities,
        owner_name=owner_name if owner_name else None,
        prompt=prompt,
    )
    _agent_state["items"].append(item)
    
    # 同时保存关联关系
    if owner_name:
        rel = EntityRelationship(
            source_type="character",
            source_name=owner_name,
            target_type="item",
            target_name=name,
            relationship="OWNS",
        )
        _agent_state["relationships"].append(rel)
    
    return f"[OK] 已保存道具: {name}" + (f" (持有者: {owner_name})" if owner_name else "")


@tool
def save_to_database() -> str:
    """
    将提取的角色和道具保存到项目数据库
    
    Returns:
        保存结果
    """
    project_id = _agent_state.get("project_id")
    if not project_id:
        return "[WARN]️ 未设置项目ID，跳过数据库保存"
    
    try:
        from backend.db_tools.base_tools import set_project_context
        from backend.db_tools.character_tools import create_character
        from backend.db_tools.prop_tools import create_prop
        
        set_project_context(project_id)
        
        saved_chars = 0
        saved_items = 0
        
        # 保存角色
        for char in _agent_state.get("characters", []):
            try:
                result = create_character.invoke({
                    "name": char.name,
                    "gender": char.gender,
                    "age": char.age,
                    "role_type": char.role_type,
                    "personality": char.personality,
                    "appearance": char.appearance,
                    "background": char.background,
                    "abilities": char.abilities,
                    "prompt": char.prompt,
                })
                if "创建成功" in result:
                    saved_chars += 1
                    # 解析 ID
                    id_match = re.search(r'ID:\s*(\d+)', result)
                    if id_match:
                        char.db_character_id = int(id_match.group(1))
            except Exception as e:
                pass
        
        # 保存道具
        for item in _agent_state.get("items", []):
            try:
                # 查找持有者 ID
                owner_id = None
                if item.owner_name:
                    for char in _agent_state.get("characters", []):
                        if char.name == item.owner_name and char.db_character_id:
                            owner_id = char.db_character_id
                            break
                
                # 获取别名（如果有）
                aliases_json = None
                if hasattr(item, 'aliases') and item.aliases:
                    aliases_json = json.dumps(item.aliases, ensure_ascii=False)
                
                result = create_prop.invoke({
                    "name": item.name,
                    "category": item.category,
                    "description": item.description,
                    "significance": item.significance,
                    "abilities": item.abilities,
                    "prompt": item.prompt,
                    "owner_character_id": owner_id,
                    "name_aliases": aliases_json,
                })
                if "创建成功" in result:
                    saved_items += 1
            except Exception as e:
                pass
        
        return f"[OK] 数据库保存完成: {saved_chars} 个角色, {saved_items} 个道具"
        
    except ImportError as e:
        return f"❌ 导入失败: {str(e)}"
    except Exception as e:
        return f"❌ 保存失败: {str(e)}"


@tool
def get_extraction_summary() -> str:
    """
    获取当前提取结果的摘要
    
    Returns:
        提取结果摘要
    """
    chars = _agent_state.get("characters", [])
    items = _agent_state.get("items", [])
    rels = _agent_state.get("relationships", [])
    
    summary = f"[CHART] 提取结果摘要\n"
    summary += "=" * 50 + "\n\n"
    
    summary += f"🎭 角色 ({len(chars)} 个):\n"
    for char in chars:
        summary += f"   • {char.name} ({char.gender}, {char.role_type})\n"
    
    summary += f"\n🗡️ 道具 ({len(items)} 个):\n"
    for item in items:
        owner = f" → {item.owner_name}" if item.owner_name else ""
        summary += f"   • {item.name} ({item.category}){owner}\n"
    
    if rels:
        summary += f"\n🔗 关联关系 ({len(rels)} 条):\n"
        for rel in rels:
            summary += f"   • {rel.source_name} → {rel.relationship} → {rel.target_name}\n"
    
    return summary


# 工具集合
SIMPLE_TOOLS = [
    extract_all_entities,
    get_extraction_summary,
]

DEEP_TOOLS = [
    load_novel_content,
    set_style_context,
    save_extracted_character,
    save_extracted_item,
    save_to_database,
    get_extraction_summary,
]


# ============================================================================
# Agent 创建
# ============================================================================

def create_simple_agent(llm):
    """
    创建简单模式 Agent (create_agent)
    
    适用于: 快速批量提取，单次推理
    """
    try:
        from langchain.agents import create_agent
        
        system_prompt = """你是一个专业的小说分析专家，擅长从小说文本中提取人物角色和重要道具信息。

你的任务是：
1. 仔细阅读小说内容
2. 识别所有人物角色（主角、配角、次要角色）
3. 识别所有重要道具（武器、装备、法宝、工具等）
4. 分析角色与道具的关联关系
5. 为每个角色和道具生成 AI 绘画提示词

输出要求：
- 使用 JSON 格式
- 确保信息准确，基于原文内容
- 提示词需要详细描述外貌/外观特征"""

        agent = create_agent(
            model=llm,
            tools=SIMPLE_TOOLS,
            system_prompt=system_prompt,
        )
        return agent, "simple"
        
    except ImportError as e:
        raise ImportError(f"需要安装 langchain >= 1.0: {e}")


def create_deep_agent(llm):
    """
    创建深度模式 Agent (create_deep_agent)
    
    适用于: 复杂多步骤分析，需要规划和持久记忆
    """
    try:
        from deepagents import create_deep_agent as _create_deep_agent
        from deepagents.backends import FilesystemBackend
        
        system_prompt = """你是一个专业的小说分析专家，擅长进行深度文本分析。

你的工作流程：
1. 使用 load_novel_content 加载小说内容
2. 使用 set_style_context 设置美术风格
3. 仔细分析小说，逐个提取角色信息，使用 save_extracted_character 保存
4. 仔细分析小说，逐个提取道具信息，使用 save_extracted_item 保存
5. 使用 save_to_database 保存到数据库
6. 使用 get_extraction_summary 生成摘要

注意事项：
- 对于复杂任务，请先制定计划
- 仔细阅读每个角色的描写，提取详细信息
- 分析道具与角色的所属关系
- 为每个实体生成符合风格的绘画提示词"""

        # 使用虚拟文件系统后端
        backend = FilesystemBackend(virtual_mode=True)
        
        agent = _create_deep_agent(
            model=llm,
            tools=DEEP_TOOLS,
            system_prompt=system_prompt,
            backend=backend,
        )
        return agent, "deep"
        
    except ImportError as e:
        raise ImportError(f"需要安装 deepagents: {e}")


# ============================================================================
# EntityExtractorAgent 主类
# ============================================================================

class EntityExtractorAgent:
    """
    实体提取 Agent
    
    支持两种模式:
    - simple: 使用 create_agent，快速批量提取
    - deep: 使用 create_deep_agent，多步骤详细分析
    
    使用示例:
        # 简单模式（默认）
        agent = EntityExtractorAgent(mode="simple")
        result = agent.extract_from_content(novel_text)
        
        # 深度模式
        agent = EntityExtractorAgent(mode="deep")
        result = agent.extract_from_file("novel.md")
    """
    
    def __init__(
        self,
        project_id: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        mode: str = "simple",  # "simple" 或 "deep"
        verbose: bool = True,
        streaming: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
        auto_save: bool = True,
    ):
        """
        初始化 Agent
        
        Args:
            project_id: 项目 UUID
            model: 模型名称
            llm_config: LLM 配置对象
            mode: Agent 模式 ("simple" 或 "deep")
            verbose: 是否输出详细日志
            streaming: 是否启用流式输出
            on_token: 流式输出回调函数
            auto_save: 是否自动保存到数据库
        """
        self.project_id = project_id
        self._db_id: Optional[int] = None
        self.mode = mode
        self.verbose = verbose
        self.streaming = streaming
        self.on_token = on_token
        self.auto_save = auto_save
        
        # 配置 LLM
        if llm_config:
            if model:
                llm_config.model = model
            self.llm = llm_config.create_llm()
        elif model:
            config = get_llm_config()
            config.model = model
            self.llm = config.create_llm()
        else:
            config = get_llm_config()
            self.llm = config.create_llm()
        
        # 初始化全局状态
        self._reset_state()
        
        # 设置项目 ID
        _agent_state["project_id"] = project_id
        
        # 创建 Agent
        self._agent = None
        self._agent_type = None
        
        # 消息日志
        self.messages: List[str] = []
        
        # 结果
        self._result: Optional[ExtractionResult] = None
    
    def _reset_state(self):
        """重置全局状态"""
        global _agent_state
        _agent_state = {
            "content": "",
            "style_context": "",
            "characters": [],
            "items": [],
            "relationships": [],
            "project_id": self.project_id,
            "db_id": None,
        }
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    def _create_agent(self):
        """创建 Agent（延迟初始化）"""
        if self._agent is not None or self._agent_type is not None:
            return
        
        self._log(f"\n[TOOL] 创建 Agent (模式: {self.mode})...")
        
        if self.mode == "deep":
            try:
                self._agent, self._agent_type = create_deep_agent(self.llm)
                self._log(f"   [OK] 使用 create_deep_agent (复杂多步骤任务)")
                return
            except ImportError:
                self._log(f"   [WARN]️ deepagents 不可用，回退到 simple 模式")
        
        if self.mode in ("simple", "deep"):
            try:
                self._agent, self._agent_type = create_simple_agent(self.llm)
                self._log(f"   [OK] 使用 create_agent (快速批量提取)")
                return
            except ImportError as e:
                self._log(f"   [WARN]️ create_agent 不可用: {e}")
        
        # 回退到直接 LLM 调用（最可靠的模式）
        self._agent = None
        self._agent_type = "direct"
        self._log(f"   [OK] 使用直接 LLM 调用模式（direct）")
    
    def _resolve_project_id(self) -> Optional[int]:
        """解析项目 UUID 为数据库 ID"""
        if self._db_id:
            return self._db_id
        
        if not self.project_id:
            return None
        
        try:
            from backend.db_tools.base_tools import resolve_project_id
            result = resolve_project_id(self.project_id)
            if result:
                self._db_id = result[0]
                _agent_state["db_id"] = self._db_id
                return self._db_id
        except ImportError:
            pass
        
        return None
    
    def set_project(self, project_id: str) -> bool:
        """设置项目上下文"""
        self.project_id = project_id
        self._db_id = None
        _agent_state["project_id"] = project_id
        
        db_id = self._resolve_project_id()
        if db_id:
            self._log(f"[OK] 项目上下文已设置: {project_id}")
            try:
                from backend.db_tools.base_tools import set_project_context
                set_project_context(project_id)
            except ImportError:
                pass
            return True
        else:
            self._log(f"❌ 项目不存在: {project_id}")
            return False
    
    def _load_style_from_db(self) -> Dict[str, Any]:
        """从数据库加载项目风格设定（包含详细描述）"""
        if not self._db_id:
            return {}
        
        try:
            from backend.models.project_db import StyleAnchor, StyleTemplate, get_project_database
            
            db = get_project_database()
            session = db.get_session()
            
            try:
                anchor = session.query(StyleAnchor).filter(
                    StyleAnchor.project_id == self._db_id
                ).first()
                
                if anchor:
                    result = {
                        "base_style": anchor.base_style or "",
                        "style_prompt": anchor.style_prompt or "",
                        "negative_prompt": anchor.negative_prompt or "",
                        "art_style": anchor.art_style or "",
                        "style_description": "",  # 详细风格描述
                    }
                    
                    # 尝试从关联的 StyleTemplate 获取详细描述
                    if anchor.template_id:
                        template = session.query(StyleTemplate).filter(
                            StyleTemplate.id == anchor.template_id
                        ).first()
                        if template and template.description:
                            result["style_description"] = template.description
                    
                    # 如果没有从模板获取到，尝试用 art_style 或构建默认描述
                    if not result["style_description"]:
                        if anchor.art_style:
                            result["style_description"] = anchor.art_style
                        elif anchor.base_style:
                            result["style_description"] = f"{anchor.base_style}风格"
                    
                    return result
            finally:
                session.close()
        except ImportError:
            pass
        
        return {}
    
    def set_style(
        self,
        style_prompt: str = "",
        negative_prompt: str = "",
        style_name: str = "",
        style_description: str = "",
    ):
        """手动设置风格"""
        # style_description 是详细的风格描述，用于角色 prompt 的"风格："字段
        # 如果没有提供，则使用 style_name 作为简单描述
        desc = style_description or style_name or "自定义风格"
        
        context = f"风格名称: {style_name or '自定义风格'}\n"
        context += f"style_description: {desc}\n"
        context += f"提示词: {style_prompt}\n"
        if negative_prompt:
            context += f"负向提示词: {negative_prompt}\n"
        _agent_state["style_context"] = context
        self._log(f"🎨 风格已设置: {style_name or '自定义风格'}")
    
    @traceable(name="EntityExtractorAgent.extract_from_content", run_type="chain")
    def extract_from_content(
        self,
        content: str,
        style_prompt: Optional[str] = None,
        negative_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        从内容中提取实体
        
        Args:
            content: 小说文本内容
            style_prompt: 风格提示词（可选）
            negative_prompt: 负向提示词（可选）
            
        Returns:
            提取结果
        """
        self._log("\n" + "=" * 60)
        self._log("🎭 实体提取 Agent 启动")
        self._log("=" * 60)
        
        self._reset_state()
        self.messages = []
        self._result = None
        
        try:
            # Step 1: 加载内容
            self._log("\n📖 Step 1: 加载小说内容...")
            _agent_state["content"] = content
            self._log(f"   [OK] 已加载 {len(content)} 字符")
            
            # Step 2: 加载风格
            self._log("\n🎨 Step 2: 加载风格设定...")
            if style_prompt:
                self.set_style(style_prompt, negative_prompt or "", "自定义风格", "")
            elif self.project_id:
                self._resolve_project_id()
                style_data = self._load_style_from_db()
                if style_data.get("style_prompt") or style_data.get("style_description"):
                    self.set_style(
                        style_data.get("style_prompt", ""),
                        style_data.get("negative_prompt", ""),
                        style_data.get("base_style", ""),
                        style_data.get("style_description", ""),
                    )
                else:
                    self._log(f"   [WARN]️ 项目未设置风格，使用默认风格")
                    _agent_state["style_context"] = DEFAULT_STYLE_CONTEXT
            else:
                self._log(f"   [WARN]️ 未设置项目，使用默认风格")
                _agent_state["style_context"] = DEFAULT_STYLE_CONTEXT
            
            # Step 3: 创建并运行 Agent
            self._log("\n🔍 Step 3: 提取角色和道具...")
            self._create_agent()
            
            # 构建提取任务
            style_context = _agent_state.get("style_context", DEFAULT_STYLE_CONTEXT)
            task_prompt = BATCH_EXTRACTION_PROMPT.format(
                content=content[:15000],  # 截取前15000字符
                style_context=style_context,
            )
            
            # 执行 LLM 调用并获取响应
            response_text = self._invoke_llm(task_prompt)
            
            # 解析 JSON 结果
            parse_success = self._parse_extraction_result(response_text)
            
            # 如果第一次解析失败，使用更简洁的 prompt 重试
            if not parse_success or (len(_agent_state['characters']) == 0 and len(_agent_state['items']) == 0):
                self._log(f"\n   🔄 首次提取未获取到结果，使用简化 prompt 重试...")
                self._retry_with_simple_prompt(content, style_context)
            
            self._log(f"   [OK] 提取到 {len(_agent_state['characters'])} 个角色")
            self._log(f"   [OK] 提取到 {len(_agent_state['items'])} 个道具")
            self._log(f"   [OK] 识别到 {len(_agent_state['relationships'])} 条关联关系")
            
            # Step 4: 保存到数据库
            saved_chars = 0
            saved_items = 0
            
            if self.auto_save and self.project_id:
                self._log("\n[SAVE] Step 4: 保存到数据库...")
                save_result = self._save_to_database_internal()
                saved_chars = save_result.get("saved_characters", 0)
                saved_items = save_result.get("saved_items", 0)
                self._log(f"   [OK] 保存了 {saved_chars} 个角色")
                self._log(f"   [OK] 保存了 {saved_items} 个道具")
            else:
                self._log("\n[SAVE] Step 4: 跳过保存（auto_save=False 或未设置项目）")
            
            # 构建结果
            self._result = ExtractionResult(
                success=True,
                characters=_agent_state["characters"],
                items=_agent_state["items"],
                relationships=_agent_state["relationships"],
                characters_count=len(_agent_state["characters"]),
                items_count=len(_agent_state["items"]),
                saved_characters=saved_chars,
                saved_items=saved_items,
                formatted_output=self._format_output(),
            )
            
            self._log("\n" + "=" * 60)
            self._log("[OK] 提取完成!")
            self._log("=" * 60)
            
            return self._result.to_dict()
            
        except Exception as e:
            self._log(f"\n❌ 提取失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return {"success": False, "error": str(e)}
    
    def _invoke_llm(self, task_prompt: str) -> str:
        """统一的 LLM 调用方法"""
        response_text = ""
        
        if self._agent and self._agent_type in ("simple", "deep"):
            self._log(f"   [SSE] 使用 {self._agent_type} Agent 执行提取...")
            
            input_messages = {"messages": [("user", task_prompt)]}
            
            if self.streaming:
                self._log(f"   🌊 启用流式输出...")
                for message_chunk, metadata in self._agent.stream(
                    input_messages,
                    stream_mode="messages",
                ):
                    if hasattr(message_chunk, "content") and message_chunk.content:
                        response_text += message_chunk.content
                        if self.on_token:
                            self.on_token(message_chunk.content)
            else:
                result = self._agent.invoke(input_messages)
                if "messages" in result:
                    last_message = result["messages"][-1]
                    if hasattr(last_message, "content"):
                        response_text = last_message.content
                    else:
                        response_text = str(last_message)
                else:
                    response_text = str(result)
        else:
            # 直接 LLM 调用（回退模式）
            self._log(f"   [SSE] 使用直接 LLM 调用...")
            from langchain_core.messages import HumanMessage, SystemMessage
            
            messages = [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=task_prompt),
            ]
            
            if self.streaming:
                for chunk in self.llm.stream(messages):
                    if hasattr(chunk, "content") and chunk.content:
                        response_text += chunk.content
                        if self.on_token:
                            self.on_token(chunk.content)
            else:
                response = self.llm.invoke(messages)
                response_text = response.content
        
        return response_text

    def _retry_with_simple_prompt(self, content: str, style_context: str):
        """使用简化的 prompt 重试提取"""
        # 使用更短更聚焦的 prompt，要求 LLM 只输出 JSON
        simple_prompt = f"""请分析以下小说内容，提取角色和道具信息。只输出 JSON，不要有其他文字。

## 小说内容（前8000字）
{content[:8000]}

## 输出要求
严格输出以下 JSON 格式（只输出 JSON，不要 markdown 代码块标记）：

{{
    "characters": [
        {{
            "name": "角色名",
            "gender": "男/女/未知",
            "age": "年龄描述",
            "role_type": "protagonist/supporting/minor",
            "personality": "性格",
            "appearance": "外貌",
            "background": "背景",
            "abilities": "能力",
            "prompt": "风格：写实风格\\n形象：角色名；外貌描述\\n视图：白底全身设定图"
        }}
    ],
    "items": [
        {{
            "name": "道具名",
            "category": "weapon/equipment/artifact/tool/other",
            "significance": "key/important/normal",
            "description": "描述",
            "abilities": "能力",
            "owner": "持有者",
            "prompt": "风格：写实风格\\n道具：道具名；外观描述\\n视图：白底单品设定图"
        }}
    ],
    "relationships": []
}}

注意：至少提取3个角色和2个道具。请直接输出 JSON。"""
        
        self._log(f"   [RETRY] 使用简化 prompt (内容截取前8000字)...")
        
        try:
            from langchain_core.messages import HumanMessage, SystemMessage
            
            messages = [
                SystemMessage(content="你是一个小说分析助手，擅长提取角色和道具。请只输出 JSON 格式的结果。"),
                HumanMessage(content=simple_prompt),
            ]
            
            if self.streaming:
                response_text = ""
                for chunk in self.llm.stream(messages):
                    if hasattr(chunk, "content") and chunk.content:
                        response_text += chunk.content
                        if self.on_token:
                            self.on_token(chunk.content)
            else:
                response = self.llm.invoke(messages)
                response_text = response.content
            
            # 解析重试结果
            retry_success = self._parse_extraction_result(response_text)
            if retry_success and (len(_agent_state['characters']) > 0 or len(_agent_state['items']) > 0):
                self._log(f"   [RETRY] ✅ 重试成功!")
            else:
                self._log(f"   [RETRY] ⚠️ 重试后仍未提取到实体")
                self._log(f"   [RETRY] 响应前300字符: {response_text[:300]}")
        except Exception as e:
            self._log(f"   [RETRY] ❌ 重试失败: {e}")

    def _parse_extraction_result(self, response_text: str) -> bool:
        """
        解析 LLM 返回的提取结果
        
        Returns:
            bool: 解析是否成功
        """
        if not response_text or not response_text.strip():
            self._log("   ⚠️ LLM 返回了空响应，无法解析")
            return False
        
        self._log(f"   [DEBUG] LLM 响应长度: {len(response_text)} 字符")
        
        # 尝试多种方式提取 JSON
        json_str = None
        
        # 方式1: ```json ... ``` 代码块
        json_match = re.search(r'```json\s*(.*?)\s*```', response_text, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
            self._log(f"   [DEBUG] 从 ```json 代码块提取 JSON ({len(json_str)} 字符)")
        
        # 方式2: ``` ... ``` 代码块（无语言标记）
        if not json_str:
            json_match = re.search(r'```\s*(\{[\s\S]*?\})\s*```', response_text, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
                self._log(f"   [DEBUG] 从 ``` 代码块提取 JSON ({len(json_str)} 字符)")
        
        # 方式3: 直接寻找最外层 JSON 对象（贪婪匹配最大的 {}）
        if not json_str:
            # 找到第一个 { 的位置
            first_brace = response_text.find('{')
            if first_brace >= 0:
                # 从第一个 { 开始，找到匹配的 }
                depth = 0
                last_brace = -1
                for i in range(first_brace, len(response_text)):
                    if response_text[i] == '{':
                        depth += 1
                    elif response_text[i] == '}':
                        depth -= 1
                        if depth == 0:
                            last_brace = i
                            # 不要 break，继续寻找可能存在的更大的 JSON（最后一个完整匹配）
                
                if last_brace > first_brace:
                    json_str = response_text[first_brace:last_brace + 1]
                    self._log(f"   [DEBUG] 从原始文本提取 JSON ({len(json_str)} 字符)")
        
        if not json_str:
            self._log(f"   ⚠️ 无法从 LLM 响应中提取 JSON")
            self._log(f"   [DEBUG] 响应前500字符: {response_text[:500]}")
            return False
        
        try:
            # 清理 JSON（移除注释和尾逗号）
            json_str = re.sub(r'//.*$', '', json_str, flags=re.MULTILINE)
            json_str = re.sub(r',\s*([}\]])', r'\1', json_str)
            
            data = json.loads(json_str)
            
            # 验证数据结构
            if not isinstance(data, dict):
                self._log(f"   ⚠️ JSON 顶层不是对象: {type(data)}")
                return False
            
            # 解析角色
            characters_data = data.get("characters", [])
            for char_data in characters_data:
                try:
                    char = ExtractedCharacter.from_dict(char_data)
                    if char.name:  # 确保角色有名字
                        _agent_state["characters"].append(char)
                except Exception as e:
                    self._log(f"   ⚠️ 解析角色失败: {e}, 数据: {str(char_data)[:200]}")
            
            # 解析道具
            items_data = data.get("items", [])
            for item_data in items_data:
                try:
                    item = ExtractedItem.from_dict(item_data)
                    if item.name:  # 确保道具有名字
                        _agent_state["items"].append(item)
                except Exception as e:
                    self._log(f"   ⚠️ 解析道具失败: {e}, 数据: {str(item_data)[:200]}")
            
            # 解析关联关系
            for rel_data in data.get("relationships", []):
                char_name = rel_data.get("character", "")
                item_name = rel_data.get("item", "")
                
                if char_name and item_name:
                    rel = EntityRelationship(
                        source_type="character",
                        source_name=char_name,
                        target_type="item",
                        target_name=item_name,
                        relationship=rel_data.get("relationship", "OWNS"),
                        description=rel_data.get("description", ""),
                    )
                    _agent_state["relationships"].append(rel)
                    
                    # 更新道具的 owner
                    for item in _agent_state["items"]:
                        if item.name == item_name and not item.owner_name:
                            item.owner_name = char_name
            
            self._log(f"   [DEBUG] JSON 解析成功: {len(_agent_state['characters'])} 角色, {len(_agent_state['items'])} 道具")
            
            # ====== 后处理：强制统一所有 prompt 中的风格字段 ======
            self._enforce_style_consistency()
            
            return True
                            
        except json.JSONDecodeError as e:
            self._log(f"   ⚠️ JSON 解析失败: {e}")
            self._log(f"   [DEBUG] 待解析 JSON 前500字符: {json_str[:500]}")
            return False
        except Exception as e:
            self._log(f"   ⚠️ 解析过程异常: {e}")
            return False
    
    def _enforce_style_consistency(self):
        """
        强制统一所有角色和道具 prompt 中的风格字段
        
        LLM 有时不遵守"原样复制 style_description"的指令，
        会自行编造不同的风格描述。此方法在解析后强制替换，
        确保所有实体与场景使用完全一致的风格。
        """
        # 从 style_context 中提取正确的 style_description
        style_context = _agent_state.get("style_context", "")
        if not style_context:
            return
        
        # 解析 style_description 字段
        correct_style = ""
        for line in style_context.split("\n"):
            if line.startswith("style_description:"):
                correct_style = line.replace("style_description:", "").strip()
                break
        
        if not correct_style:
            return
        
        fixed_count = 0
        
        # 修复角色 prompt
        for char in _agent_state.get("characters", []):
            if char.prompt:
                original = char.prompt
                # 替换 "风格：xxx" 行（匹配到换行或字符串末尾）
                new_prompt = re.sub(
                    r'风格[：:]\s*[^\n]+',
                    f'风格：{correct_style}',
                    char.prompt,
                    count=1
                )
                if new_prompt != original:
                    char.prompt = new_prompt
                    fixed_count += 1
        
        # 修复道具 prompt
        for item in _agent_state.get("items", []):
            if item.prompt:
                original = item.prompt
                new_prompt = re.sub(
                    r'风格[：:]\s*[^\n]+',
                    f'风格：{correct_style}',
                    item.prompt,
                    count=1
                )
                if new_prompt != original:
                    item.prompt = new_prompt
                    fixed_count += 1
        
        if fixed_count > 0:
            self._log(f"   🎨 [风格统一] 已修正 {fixed_count} 个实体的风格描述 → {correct_style[:30]}...")
        else:
            self._log(f"   🎨 [风格统一] 所有实体风格已一致")
    
    def _save_to_database_internal(self) -> Dict[str, Any]:
        """保存到数据库（内部方法）"""
        if not self.project_id:
            return {"saved_characters": 0, "saved_items": 0}
        
        try:
            from backend.db_tools.base_tools import set_project_context
            from backend.db_tools.character_tools import create_character
            from backend.db_tools.prop_tools import create_prop
            
            set_project_context(self.project_id)
            
            saved_chars = 0
            saved_items = 0
            
            # 保存角色
            for char in _agent_state.get("characters", []):
                try:
                    result = create_character.invoke({
                        "name": char.name,
                        "gender": char.gender,
                        "age": char.age,
                        "role_type": char.role_type,
                        "personality": char.personality,
                        "appearance": char.appearance,
                        "background": char.background,
                        "abilities": char.abilities,
                        "prompt": char.prompt,
                    })
                    if "创建成功" in result:
                        saved_chars += 1
                        id_match = re.search(r'ID:\s*(\d+)', result)
                        if id_match:
                            char.db_character_id = int(id_match.group(1))
                except:
                    pass
            
            # 保存道具
            for item in _agent_state.get("items", []):
                try:
                    owner_id = None
                    if item.owner_name:
                        for char in _agent_state.get("characters", []):
                            if char.name == item.owner_name and char.db_character_id:
                                owner_id = char.db_character_id
                                break
                    
                    # 获取别名（如果有）
                    aliases_json = None
                    if hasattr(item, 'aliases') and item.aliases:
                        aliases_json = json.dumps(item.aliases, ensure_ascii=False)
                    
                    result = create_prop.invoke({
                        "name": item.name,
                        "category": item.category,
                        "description": item.description,
                        "significance": item.significance,
                        "abilities": item.abilities,
                        "prompt": item.prompt,
                        "owner_character_id": owner_id,
                        "name_aliases": aliases_json,
                    })
                    if "创建成功" in result:
                        saved_items += 1
                except:
                    pass
            
            return {"saved_characters": saved_chars, "saved_items": saved_items}
            
        except ImportError:
            return {"saved_characters": 0, "saved_items": 0}
    
    def _format_output(self) -> str:
        """格式化输出"""
        lines = []
        lines.append("=" * 60)
        lines.append("📚 实体提取结果")
        lines.append("=" * 60)
        
        chars = _agent_state.get("characters", [])
        items = _agent_state.get("items", [])
        rels = _agent_state.get("relationships", [])
        
        # 角色
        role_emoji = {"protagonist": "⭐", "supporting": "🌟", "minor": "👤", "extra": "👥"}
        lines.append(f"\n🎭 角色 ({len(chars)} 个)")
        lines.append("-" * 40)
        
        for char in chars:
            emoji = role_emoji.get(char.role_type, "👤")
            lines.append(f"\n{emoji} **{char.name}** ({char.gender}, {char.age or '年龄未知'})")
            lines.append(f"   类型: {char.role_type}")
            if char.personality:
                p = char.personality[:50] + "..." if len(char.personality) > 50 else char.personality
                lines.append(f"   性格: {p}")
            if char.appearance:
                a = char.appearance[:50] + "..." if len(char.appearance) > 50 else char.appearance
                lines.append(f"   外貌: {a}")
            if char.prompt:
                lines.append(f"   提示词: {char.prompt[:60]}...")
        
        # 道具
        cat_emoji = {"weapon": "⚔️", "equipment": "🛡️", "artifact": "💎", "tool": "[TOOL]", "other": "📦"}
        lines.append(f"\n\n🗡️ 道具 ({len(items)} 个)")
        lines.append("-" * 40)
        
        for item in items:
            emoji = cat_emoji.get(item.category, "📦")
            lines.append(f"\n{emoji} **{item.name}** ({item.category})")
            lines.append(f"   重要程度: {item.significance}")
            if item.owner_name:
                lines.append(f"   持有者: {item.owner_name}")
            if item.description:
                d = item.description[:50] + "..." if len(item.description) > 50 else item.description
                lines.append(f"   描述: {d}")
            if item.prompt:
                lines.append(f"   提示词: {item.prompt[:60]}...")
        
        # 关联关系
        if rels:
            lines.append(f"\n\n🔗 关联关系 ({len(rels)} 条)")
            lines.append("-" * 40)
            for rel in rels:
                lines.append(f"   {rel.source_name} → {rel.relationship} → {rel.target_name}")
        
        return "\n".join(lines)
    
    @traceable(name="EntityExtractorAgent.extract_from_file", run_type="chain")
    def extract_from_file(
        self,
        file_path: str,
        style_prompt: Optional[str] = None,
        negative_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        """从文件中提取实体"""
        path = Path(file_path)
        if not path.exists():
            return {"success": False, "error": f"文件不存在: {file_path}"}
        
        try:
            content = path.read_text(encoding="utf-8")
            result = self.extract_from_content(content, style_prompt, negative_prompt)
            result["source_file"] = str(path)
            return result
        except Exception as e:
            return {"success": False, "error": f"读取文件失败: {str(e)}"}
    
    def get_result(self) -> Optional[ExtractionResult]:
        """获取提取结果"""
        return self._result
    
    def get_characters(self) -> List[ExtractedCharacter]:
        """获取提取的角色列表"""
        return _agent_state.get("characters", [])
    
    def get_items(self) -> List[ExtractedItem]:
        """获取提取的道具列表"""
        return _agent_state.get("items", [])
    
    def get_relationships(self) -> List[EntityRelationship]:
        """获取关联关系列表"""
        return _agent_state.get("relationships", [])
    
    def get_formatted_output(self) -> str:
        """获取格式化输出"""
        return self._format_output()
    
    def stream_extract(
        self,
        content: str,
        style_prompt: Optional[str] = None,
        negative_prompt: Optional[str] = None,
        stream_mode: str = "messages",
        on_token: Optional[Callable[[str], None]] = None,
        on_update: Optional[Callable[[Dict[str, Any]], None]] = None,
    ):
        """
        流式提取实体（生成器模式）
        
        支持实时获取 Agent 的 token 输出和状态更新。
        
        Args:
            content: 小说文本内容
            style_prompt: 风格提示词（可选）
            negative_prompt: 负向提示词（可选）
            stream_mode: 流式模式
                - "messages": 实时获取文本 token
                - "updates": 获取状态更新（工具调用等）
                - "all": 同时获取 messages 和 updates
            on_token: Token 回调函数
            on_update: 状态更新回调函数
            
        Yields:
            Dict 包含 mode 和 chunk
        """
        self._log("\n" + "=" * 60)
        self._log("🎭 实体提取 Agent 启动 (流式模式)")
        self._log("=" * 60)
        
        self._reset_state()
        self.messages = []
        self._result = None
        
        # Step 1: 加载内容
        self._log("\n📖 Step 1: 加载小说内容...")
        _agent_state["content"] = content
        self._log(f"   [OK] 已加载 {len(content)} 字符")
        
        # Step 2: 加载风格
        self._log("\n🎨 Step 2: 加载风格设定...")
        if style_prompt:
            self.set_style(style_prompt, negative_prompt or "", "自定义风格", "")
        elif self.project_id:
            self._resolve_project_id()
            style_data = self._load_style_from_db()
            if style_data.get("style_prompt") or style_data.get("style_description"):
                self.set_style(
                    style_data.get("style_prompt", ""),
                    style_data.get("negative_prompt", ""),
                    style_data.get("base_style", ""),
                    style_data.get("style_description", ""),
                )
            else:
                self._log(f"   [WARN]️ 项目未设置风格，使用默认风格")
                _agent_state["style_context"] = DEFAULT_STYLE_CONTEXT
        else:
            self._log(f"   [WARN]️ 未设置项目，使用默认风格")
            _agent_state["style_context"] = DEFAULT_STYLE_CONTEXT
        
        # Step 3: 创建 Agent
        self._log("\n🔍 Step 3: 流式提取角色和道具...")
        self._create_agent()
        
        # 构建提取任务
        style_context = _agent_state.get("style_context", DEFAULT_STYLE_CONTEXT)
        task_prompt = BATCH_EXTRACTION_PROMPT.format(
            content=content[:15000],
            style_context=style_context,
        )
        
        input_messages = {"messages": [("user", task_prompt)]}
        response_text = ""
        
        if self._agent and self._agent_type in ("simple", "deep"):
            self._log(f"   🌊 使用 {self._agent_type} Agent 流式执行...")
            
            # 根据 stream_mode 配置流式模式
            if stream_mode == "all":
                modes = ["messages", "updates"]
            else:
                modes = stream_mode
            
            for chunk_data in self._agent.stream(input_messages, stream_mode=modes):
                if stream_mode == "all" or isinstance(modes, list):
                    # 多模式返回 (mode, chunk) 元组
                    mode, chunk = chunk_data
                    
                    if mode == "messages":
                        if hasattr(chunk, "content") and chunk.content:
                            response_text += chunk.content
                            if on_token:
                                on_token(chunk.content)
                            yield {"mode": "token", "content": chunk.content}
                    
                    elif mode == "updates":
                        if on_update:
                            on_update(chunk)
                        yield {"mode": "update", "data": chunk}
                else:
                    # 单模式
                    message_chunk, metadata = chunk_data
                    if hasattr(message_chunk, "content") and message_chunk.content:
                        response_text += message_chunk.content
                        if on_token:
                            on_token(message_chunk.content)
                        yield {"mode": "token", "content": message_chunk.content}
        else:
            # 直接 LLM 调用（回退模式）
            self._log(f"   🌊 使用直接 LLM 流式调用...")
            from langchain_core.messages import HumanMessage, SystemMessage
            
            messages = [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=task_prompt),
            ]
            
            for chunk in self.llm.stream(messages):
                if hasattr(chunk, "content") and chunk.content:
                    response_text += chunk.content
                    if on_token:
                        on_token(chunk.content)
                    yield {"mode": "token", "content": chunk.content}
        
        # 解析结果
        parse_success = self._parse_extraction_result(response_text)
        
        # 如果第一次解析失败，重试
        if not parse_success or (len(_agent_state['characters']) == 0 and len(_agent_state['items']) == 0):
            self._log(f"\n   🔄 首次提取未获取到结果，使用简化 prompt 重试...")
            self._retry_with_simple_prompt(content, style_context)
        
        self._log(f"\n   [OK] 提取到 {len(_agent_state['characters'])} 个角色")
        self._log(f"   [OK] 提取到 {len(_agent_state['items'])} 个道具")
        
        # Step 4: 保存到数据库
        saved_chars = 0
        saved_items = 0
        
        if self.auto_save and self.project_id:
            self._log("\n[SAVE] Step 4: 保存到数据库...")
            save_result = self._save_to_database_internal()
            saved_chars = save_result.get("saved_characters", 0)
            saved_items = save_result.get("saved_items", 0)
        
        # 构建最终结果
        self._result = ExtractionResult(
            success=True,
            characters=_agent_state["characters"],
            items=_agent_state["items"],
            relationships=_agent_state["relationships"],
            characters_count=len(_agent_state["characters"]),
            items_count=len(_agent_state["items"]),
            saved_characters=saved_chars,
            saved_items=saved_items,
            formatted_output=self._format_output(),
        )
        
        self._log("\n[OK] 流式提取完成!")
        
        # 最后 yield 完整结果
        yield {"mode": "complete", "result": self._result.to_dict()}


# ============================================================================
# 便捷函数
# ============================================================================

def extract_entities(
    content: str = None,
    file_path: str = None,
    project_id: str = None,
    style_prompt: str = None,
    model: str = None,
    mode: str = "simple",
    verbose: bool = True,
    auto_save: bool = True,
    streaming: bool = False,
    on_token: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """
    便捷函数：提取实体
    
    Args:
        content: 小说文本内容（与 file_path 二选一）
        file_path: 小说文件路径（与 content 二选一）
        project_id: 项目 UUID
        style_prompt: 风格提示词
        model: 模型名称
        mode: Agent 模式 ("simple" 或 "deep")
        verbose: 是否输出日志
        auto_save: 是否自动保存到数据库
        streaming: 是否启用流式输出
        on_token: 流式输出时的 token 回调函数
        
    Returns:
        提取结果
    """
    agent = EntityExtractorAgent(
        project_id=project_id,
        model=model,
        mode=mode,
        verbose=verbose,
        auto_save=auto_save,
        streaming=streaming,
        on_token=on_token,
    )
    
    if file_path:
        return agent.extract_from_file(file_path, style_prompt=style_prompt)
    elif content:
        return agent.extract_from_content(content, style_prompt=style_prompt)
    else:
        return {"success": False, "error": "请提供 content 或 file_path"}


def stream_extract_entities(
    content: str = None,
    file_path: str = None,
    project_id: str = None,
    style_prompt: str = None,
    model: str = None,
    mode: str = "deep",
    verbose: bool = True,
    auto_save: bool = True,
    stream_mode: str = "messages",
    on_token: Optional[Callable[[str], None]] = None,
    on_update: Optional[Callable[[Dict[str, Any]], None]] = None,
):
    """
    便捷函数：流式提取实体（生成器模式）
    
    使用示例:
        # 基本使用
        for chunk in stream_extract_entities(content=novel_text):
            if chunk["mode"] == "token":
                print(chunk["content"], end="", flush=True)
            elif chunk["mode"] == "complete":
                result = chunk["result"]
        
        # 使用回调
        def on_token(token):
            print(token, end="", flush=True)
        
        for chunk in stream_extract_entities(
            content=novel_text,
            on_token=on_token,
            stream_mode="all"
        ):
            if chunk["mode"] == "update":
                print(f"\\n[状态更新]: {chunk['data']}")
    
    Args:
        content: 小说文本内容（与 file_path 二选一）
        file_path: 小说文件路径（与 content 二选一）
        project_id: 项目 UUID
        style_prompt: 风格提示词
        model: 模型名称
        mode: Agent 模式（默认 "deep" 以获得更好的流式体验）
        verbose: 是否输出日志
        auto_save: 是否自动保存到数据库
        stream_mode: 流式模式
            - "messages": 实时获取文本 token
            - "updates": 获取状态更新
            - "all": 同时获取两者
        on_token: Token 回调函数
        on_update: 状态更新回调函数
        
    Yields:
        Dict 包含:
            - mode="token": {"mode": "token", "content": "..."}
            - mode="update": {"mode": "update", "data": {...}}
            - mode="complete": {"mode": "complete", "result": {...}}
    """
    # 如果提供的是文件路径，先读取内容
    if file_path and not content:
        path = Path(file_path)
        if not path.exists():
            yield {"mode": "error", "error": f"文件不存在: {file_path}"}
            return
        try:
            content = path.read_text(encoding="utf-8")
        except Exception as e:
            yield {"mode": "error", "error": f"读取文件失败: {str(e)}"}
            return
    
    if not content:
        yield {"mode": "error", "error": "请提供 content 或 file_path"}
        return
    
    agent = EntityExtractorAgent(
        project_id=project_id,
        model=model,
        mode=mode,
        verbose=verbose,
        auto_save=auto_save,
        streaming=True,
    )
    
    yield from agent.stream_extract(
        content=content,
        style_prompt=style_prompt,
        stream_mode=stream_mode,
        on_token=on_token,
        on_update=on_update,
    )
