# -*- coding: utf-8 -*-
"""
🎤 VoiceMatcherAgent - 音色匹配 Agent

负责为每个角色匹配最佳音色，并生成试听音频。

基于 DeepAgent 模式，支持对话记忆和流式输出。

支持双模式：
- match 模式：首次匹配
- rematch 模式：对话式重新匹配
"""

import os
import re
import json
import uuid
import logging
from typing import List, Dict, Any, Optional, Callable

# 禁用 LangSmith
os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")
os.environ.setdefault("LANGSMITH_TRACING", "false")

from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.tools import tool

from .prompts import VOICE_MATCHER_SYSTEM_PROMPT
from .models import VoiceMapping, parse_voice_mapping
from .voice_database import (
    VoiceDatabase,
    VoiceGender,
    VoiceVersion,
    get_database,
    get_voices_json,
    get_voices_markdown,
)

logger = logging.getLogger(__name__)


# ============================================================================
# JSON 提取工具
# ============================================================================

def extract_json_from_text(text: str) -> Optional[Dict[str, Any]]:
    """
    从文本中提取 JSON 对象
    
    Args:
        text: 包含 JSON 的文本
        
    Returns:
        解析后的 JSON 对象，失败返回 None
    """
    if not text:
        return None
    
    # 尝试直接解析
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass
    
    # 尝试从 markdown 代码块提取
    code_block_pattern = r'```(?:json)?\s*\n?([\s\S]*?)\n?```'
    matches = re.findall(code_block_pattern, text)
    for match in matches:
        try:
            return json.loads(match.strip())
        except json.JSONDecodeError:
            continue
    
    # 尝试找到第一个 { 和最后一个 } 之间的内容
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass
    
    # 尝试找数组
    start = text.find('[')
    end = text.rfind(']')
    if start != -1 and end != -1 and end > start:
        try:
            return {"voice_mapping": json.loads(text[start:end + 1])}
        except json.JSONDecodeError:
            pass
    
    return None


# ============================================================================
# 工具定义（用于 Agent）
# ============================================================================

@tool
def save_voice_mapping_result(voice_mapping_json: str) -> str:
    """
    保存音色匹配结果
    
    当完成音色匹配后，调用此工具保存结果。输入必须是有效的 JSON 格式。
    
    Args:
        voice_mapping_json: JSON 格式的音色映射，格式如下：
            {
                "voice_mapping": [
                    {
                        "character": "角色名",
                        "voice_id": "音色ID",
                        "voice_name": "音色名称",
                        "reason": "匹配理由",
                        "preview_text": "试听文本"
                    }
                ]
            }
    
    Returns:
        保存结果确认
    """
    try:
        data = json.loads(voice_mapping_json)
        
        if isinstance(data, dict) and "voice_mapping" in data:
            mapping_list = data["voice_mapping"]
            
            # 验证每个条目
            valid_items = []
            for item in mapping_list:
                if isinstance(item, dict) and "character" in item and "voice_id" in item:
                    valid_items.append(item)
            
            if valid_items:
                return json.dumps({
                    "success": True,
                    "message": f"[OK] 已保存 {len(valid_items)} 个角色的音色映射",
                    "count": len(valid_items),
                    "data": {"voice_mapping": valid_items},
                }, ensure_ascii=False)
            else:
                return json.dumps({
                    "success": False,
                    "error": "映射列表中没有有效的条目",
                }, ensure_ascii=False)
        
        elif isinstance(data, list):
            return json.dumps({
                "success": True,
                "message": f"[OK] 已保存 {len(data)} 个角色的音色映射",
                "count": len(data),
                "data": {"voice_mapping": data},
            }, ensure_ascii=False)
        
        else:
            return json.dumps({
                "success": False,
                "error": "格式不正确，请确保包含 voice_mapping 字段",
            }, ensure_ascii=False)
            
    except json.JSONDecodeError as e:
        return json.dumps({
            "success": False,
            "error": f"JSON 解析失败: {e}",
        }, ensure_ascii=False)


@tool
def get_available_voices(
    gender: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 20,
) -> str:
    """
    获取可用音色列表
    
    查询豆包 TTS 可用的音色列表，支持按性别和类别过滤。
    
    Args:
        gender: 性别过滤，"male" 或 "female"
        category: 类别过滤，如 "通用高质量", "多情感", "角色扮演" 等
        limit: 返回的最大数量
    
    Returns:
        音色列表
    """
    db = get_database()
    
    # 按性别筛选
    if gender:
        voices = db.get_voices_by_gender(gender)
    else:
        voices = db.get_all_voices_json()
    
    # 按类别筛选
    if category:
        voices = [v for v in voices if v.get("category") == category]
    
    voices = voices[:limit]
    
    result = {
        "success": True,
        "count": len(voices),
        "voices": [
            {
                "voice_id": v.get("voice_type", ""),
                "name": v.get("name", ""),
                "gender": v.get("gender", ""),
                "category": v.get("category", ""),
                "description": v.get("description", ""),
            }
            for v in voices
        ],
    }
    
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def generate_voice_preview(text: str, voice_id: str, character: str = "") -> str:
    """
    为角色生成音色试听
    
    Args:
        text: 要合成的文本（包含语音指令）
        voice_id: 音色 ID
        character: 角色名称（用于显示）
    
    Returns:
        试听结果
    """
    try:
        from .tools import tts_preview
        
        result = tts_preview.invoke({
            "text": text,
            "voice_id": voice_id,
        })
        
        if result.get("success"):
            audio_path = result.get("audio_path", "")
            char_info = f"[{character}] " if character else ""
            return json.dumps({
                "success": True,
                "message": f"[OK] {char_info}试听已生成",
                "audio_path": audio_path,
                "duration_ms": result.get("duration_ms"),
            }, ensure_ascii=False)
        else:
            return json.dumps({
                "success": False,
                "error": result.get("error", "试听生成失败"),
            }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e),
        }, ensure_ascii=False)


@tool
def recommend_voice_for_character(
    gender: str,
    age_group: Optional[str] = None,
    personality: Optional[str] = None,
) -> str:
    """
    根据角色特征推荐音色
    
    Args:
        gender: 性别 ("male" 或 "female")
        age_group: 年龄段（儿童/青少年/青年/中年/老年）
        personality: 性格特征（温柔/冷酷/阳光/霸道等）
        
    Returns:
        推荐的音色列表
    """
    db = get_database()
    
    # 转换性别
    gender_map = {"男性": "male", "女性": "female", "男": "male", "女": "female"}
    gender = gender_map.get(gender, gender)
    
    # 按性别获取音色
    voices = db.get_voices_by_gender(gender)
    
    # 根据性格和年龄段关键词筛选
    recommendations = []
    for v in voices:
        score = 0
        desc = v.get("description", "").lower()
        scenarios = v.get("scenarios", "").lower()
        category = v.get("category", "").lower()
        
        # 性格匹配
        if personality:
            personality_lower = personality.lower()
            if personality_lower in desc or personality_lower in scenarios:
                score += 2
        
        # 年龄段匹配
        if age_group:
            age_keywords = {
                "儿童": ["儿童", "小孩", "童"],
                "青少年": ["少年", "少女", "青春", "学生"],
                "青年": ["青年", "年轻", "活力"],
                "中年": ["成熟", "稳重", "中年"],
                "老年": ["老年", "老人", "慈祥", "沉稳"],
            }
            keywords = age_keywords.get(age_group, [age_group])
            for kw in keywords:
                if kw in desc or kw in scenarios or kw in category:
                    score += 1
                    break
        
        if score > 0 or (not personality and not age_group):
            recommendations.append((score, v))
    
    # 按匹配度排序，取前10个
    recommendations.sort(key=lambda x: x[0], reverse=True)
    recommendations = [v for _, v in recommendations[:10]]
    
    # 如果没有匹配的，返回该性别的前5个2.0版本音色
    if not recommendations:
        v2_voices = [v for v in voices if v.get("version") == "2.0"]
        recommendations = v2_voices[:5] if v2_voices else voices[:5]
    
    result = {
        "success": True,
        "query": {
            "gender": gender,
            "age_group": age_group,
            "personality": personality,
        },
        "recommendations": [
            {
                "voice_id": v.get("voice_type", ""),
                "name": v.get("name", ""),
                "description": v.get("description", ""),
                "category": v.get("category", ""),
            }
            for v in recommendations
        ],
    }
    
    return json.dumps(result, ensure_ascii=False, indent=2)


# 音色匹配工具列表
VOICE_MATCHER_TOOLS = [
    save_voice_mapping_result,
    get_available_voices,
    generate_voice_preview,
    recommend_voice_for_character,
]


# ============================================================================
# VoiceMatcherAgent
# ============================================================================

class VoiceMatcherAgent:
    """
    音色匹配 Agent
    
    基于 DeepAgent 模式，使用工具调用完成音色匹配任务。
    
    职责：
    1. 分析角色特征
    2. 从音色数据库中匹配最佳音色
    3. 为每个角色生成试听音频
    4. 支持对话式重新匹配（rematch）
    
    使用示例:
        agent = VoiceMatcherAgent()
        
        # 方式1: 使用 chat 获取原始回复
        response = agent.chat("请为以下角色匹配音色：面试官（严肃中年男性）、求职者（紧张女青年）")
        print(response)
        
        # 方式2: 使用 match 获取结构化结果
        result = await agent.match(dialogue_list)
        if result["success"]:
            for mapping in result["voice_mapping"]:
                print(f"{mapping['character']} -> {mapping['voice_name']}")
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        checkpointer=None,
        verbose: bool = True,
    ):
        """
        初始化音色匹配 Agent
        
        Args:
            model: 模型名称（可选，使用全局配置）
            checkpointer: LangGraph checkpointer 用于持久化对话状态
            verbose: 是否输出详细日志
        """
        self.verbose = verbose
        self.model_name = model
        
        # 创建 LLM（启用流式输出）
        from core.config import LLMConfig, get_llm_config
        base_config = get_llm_config()
        streaming_config = LLMConfig(
            provider=base_config.provider,
            model=model or base_config.model,
            api_key=base_config.api_key,
            base_url=base_config.base_url,
            temperature=0.3,  # 音色匹配需要稳定性
            max_tokens=base_config.max_tokens,
            streaming=True,
            extra_params=base_config.extra_params,
        )
        self.llm = streaming_config.create_llm()
        
        # Checkpointer（用于对话记忆）
        if checkpointer is None:
            checkpointer = InMemorySaver()
        self.checkpointer = checkpointer
        
        # 创建 Agent
        self._agent = None
        self._create_agent()
        
        # 当前线程 ID
        self._thread_id = f"voice_session_{uuid.uuid4().hex[:8]}"
        
        # 缓存最后的解析结果
        self._last_result: Optional[Dict[str, Any]] = None
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
    
    def _build_system_prompt(self) -> str:
        """构建系统提示词"""
        prompt = VOICE_MATCHER_SYSTEM_PROMPT
        
        # 使用 voice_database 模块生成的 Markdown 格式音色列表
        prompt += "\n\n"
        prompt += get_voices_markdown()
        
        return prompt
    
    def _create_agent(self):
        """创建 DeepAgent"""
        try:
            from deepagents import create_deep_agent
            
            self._agent = create_deep_agent(
                model=self.llm,
                tools=VOICE_MATCHER_TOOLS,
                system_prompt=self._build_system_prompt(),
                checkpointer=self.checkpointer,
            )
            self._log("[START] 音色匹配 Agent 已启动")
        except ImportError as e:
            self._log(f"[WARN]️ 无法导入 deepagents: {e}")
            self._agent = None
    
    @property
    def agent(self):
        """获取内部 agent 实例"""
        return self._agent
    
    @property
    def thread_id(self) -> str:
        """获取当前线程 ID"""
        return self._thread_id
    
    @thread_id.setter
    def thread_id(self, value: str):
        """设置线程 ID"""
        self._thread_id = value
    
    def new_session(self) -> str:
        """
        开启新会话
        
        Returns:
            新的会话 ID
        """
        self._thread_id = f"voice_session_{uuid.uuid4().hex[:8]}"
        self._last_result = None
        self._log(f"🗑️ 已开启新对话! ID: {self._thread_id}")
        return self._thread_id
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    def chat(self, message: str, thread_id: Optional[str] = None) -> str:
        """
        与 Agent 对话（非流式）
        
        Args:
            message: 用户消息
            thread_id: 对话线程 ID（可选）
            
        Returns:
            Agent 回复
        """
        if self._agent is None:
            return "❌ Agent 未初始化"
        
        if thread_id:
            self._thread_id = thread_id
        
        config = {"configurable": {"thread_id": self._thread_id}}
        
        result = self._agent.invoke(
            {"messages": [{"role": "user", "content": message}]},
            config=config
        )
        
        if "messages" in result:
            return result["messages"][-1].content
        return str(result)
    
    def chat_stream(self, message: str, thread_id: Optional[str] = None):
        """
        与 Agent 流式对话
        
        Args:
            message: 用户消息
            thread_id: 对话线程 ID（可选）
            
        Yields:
            流式输出的内容块
        """
        if self._agent is None:
            yield "❌ Agent 未初始化"
            return
        
        if thread_id:
            self._thread_id = thread_id
        
        config = {"configurable": {"thread_id": self._thread_id}}
        
        for chunk, metadata in self._agent.stream(
            {"messages": [{"role": "user", "content": message}]},
            config=config,
            stream_mode="messages",
        ):
            if hasattr(chunk, 'content') and chunk.content:
                if metadata.get("langgraph_node") in ["agent", "model"]:
                    yield chunk.content
    
    def _stream_direct(self, prompt: str, system_prompt: Optional[str] = None):
        """
        直接调用 LLM 流式输出（不经过 Agent 工具调用）
        
        这是真正的流式输出，每个 token 都会立即 yield。
        
        Args:
            prompt: 用户提示词
            system_prompt: 系统提示词（可选，使用默认）
            
        Yields:
            流式输出的内容块
        """
        from langchain_core.messages import HumanMessage, SystemMessage
        
        messages = []
        
        # 添加系统提示词
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        else:
            messages.append(SystemMessage(content=self._build_system_prompt()))
        
        # 添加用户消息
        messages.append(HumanMessage(content=prompt))
        
        # 直接调用 LLM 流式输出
        for chunk in self.llm.stream(messages):
            if hasattr(chunk, 'content') and chunk.content:
                yield chunk.content
    
    def get_state(self) -> Optional[Dict[str, Any]]:
        """
        获取当前对话状态
        
        Returns:
            对话状态
        """
        if self._agent is None:
            return None
        
        config = {"configurable": {"thread_id": self._thread_id}}
        try:
            state = self._agent.get_state(config)
            if state and state.values:
                return state.values
        except Exception:
            pass
        return None
    
    # ========================================================================
    # 结构化接口
    # ========================================================================
    
    async def match(
        self,
        dialogue_list: List[Dict[str, Any]],
        output_dir: Optional[str] = None,
        generate_preview: bool = True,
        on_chunk: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """
        匹配音色，返回结构化结果（非流式）
        
        Args:
            dialogue_list: 对话列表
            output_dir: 试听音频输出目录
            generate_preview: 是否生成试听
            on_chunk: 流式内容回调（可选）
        
        Returns:
            包含以下字段的字典：
            - success: 是否成功
            - voice_mapping: 音色映射列表
            - error: 错误信息（失败时）
        """
        return await self.match_stream(dialogue_list, output_dir, generate_preview, on_chunk)
    
    async def match_stream(
        self,
        dialogue_list: List[Dict[str, Any]],
        output_dir: Optional[str] = None,
        generate_preview: bool = True,
        on_chunk: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """
        匹配音色（流式输出）
        
        使用直接 LLM 调用模式，真正的流式输出，每个 token 都会立即回调。
        
        Args:
            dialogue_list: 对话列表
            output_dir: 试听音频输出目录
            generate_preview: 是否生成试听
            on_chunk: 流式内容回调
        
        Returns:
            包含以下字段的字典：
            - success: 是否成功
            - voice_mapping: 音色映射列表
            - error: 错误信息（失败时）
        """
        # 提取角色信息
        characters = {}
        for item in dialogue_list:
            char = item.get("character", "")
            if char and char not in characters:
                characters[char] = {
                    "desc": item.get("character_desc", ""),
                    "first_text": f"{item.get('instruction', '')}{item.get('text', '')}",
                }
        
        if not characters:
            return {
                "success": False,
                "error": "对话列表中没有找到角色信息",
            }
        
        # 构建角色信息描述
        char_info = "\n".join([
            f"- **{char}**: {info['desc']}"
            for char, info in characters.items()
        ])
        
        # 构建直接输出 JSON 的 prompt（不使用工具）
        prompt = f"""请为以下角色匹配最合适的音色：

## 角色列表
{char_info}

## 输出要求
请按照系统提示词的要求，分析每个角色的性别、年龄段和性格特点，然后直接输出以下 JSON 格式：

```json
{{
  "voice_mapping": [
    {{
      "character": "角色名",
      "voice_id": "音色ID（从可用音色库中选择）",
      "voice_name": "音色名称",
      "reason": "选择理由",
      "preview_text": "试听文本（角色的第一句台词）"
    }}
  ]
}}
```

请直接输出 JSON 内容，不要调用任何工具。"""
        
        # 开启新会话 ID（用于日志追踪）
        self.new_session()
        
        # 使用直接 LLM 流式输出（真正的流式，每个 token 立即返回）
        response_parts: List[str] = []
        for chunk in self._stream_direct(prompt):
            response_parts.append(chunk)
            if on_chunk:
                on_chunk(chunk)
        
        response_text = "".join(response_parts)
        return self._parse_json_result(response_text)
    
    def _parse_json_result(self, response_text: str) -> Dict[str, Any]:
        """
        从 LLM 响应中解析 JSON 结果
        
        Args:
            response_text: LLM 的响应文本
            
        Returns:
            解析后的结构化结果
        """
        extracted = extract_json_from_text(response_text)
        if extracted:
            voice_mapping = extracted.get("voice_mapping", [])
            if isinstance(extracted, list):
                voice_mapping = extracted
            
            self._last_result = {
                "success": True,
                "voice_mapping": voice_mapping,
            }
            return self._last_result
        
        return {
            "success": False,
            "error": "无法从响应中提取音色映射",
            "raw_response": response[:500],
        }
    
    async def rematch(
        self,
        voice_mapping: List[Dict[str, Any]],
        dialogue_list: List[Dict[str, Any]],
        instruction: str,
        target_characters: Optional[List[str]] = None,
        output_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        对话式重新匹配
        
        Args:
            voice_mapping: 当前音色映射
            dialogue_list: 对话列表
            instruction: 用户的修改指令
            target_characters: 目标角色列表（可选）
            output_dir: 试听音频输出目录
        
        Returns:
            更新后的音色映射
        """
        # 构建角色信息
        chars_info = ""
        if target_characters:
            chars_info = f"请重点调整以下角色的音色：{', '.join(target_characters)}"
        
        prompt = f"""请根据以下指令调整音色匹配：

## 当前音色映射
```json
{json.dumps(voice_mapping, ensure_ascii=False, indent=2)}
```

## 角色对话信息
```json
{json.dumps(dialogue_list[:3], ensure_ascii=False, indent=2)}
```

## 修改指令
{instruction}

{chars_info}

调整完成后，输出更新后的完整 JSON 音色映射，并调用 save_voice_mapping_result 工具保存。
如果有音色变更，请使用 generate_voice_preview 重新生成试听。"""
        
        # 使用当前会话
        response = self.chat(prompt)
        
        # 尝试提取结果
        state = self.get_state()
        if state and "messages" in state:
            for msg in reversed(state["messages"]):
                if hasattr(msg, 'content') and msg.content:
                    try:
                        tool_result = json.loads(msg.content)
                        if isinstance(tool_result, dict) and tool_result.get("success"):
                            data = tool_result.get("data", {})
                            new_mapping = data.get("voice_mapping", [])
                            
                            self._last_result = {
                                "success": True,
                                "voice_mapping": new_mapping,
                            }
                            return self._last_result
                    except (json.JSONDecodeError, TypeError):
                        continue
        
        # 从响应文本中提取
        extracted = extract_json_from_text(response)
        if extracted:
            new_mapping = extracted.get("voice_mapping", [])
            if isinstance(extracted, list):
                new_mapping = extracted
            
            self._last_result = {
                "success": True,
                "voice_mapping": new_mapping,
            }
            return self._last_result
        
        return {
            "success": False,
            "error": "无法从响应中提取修改后的音色映射",
        }


# ============================================================================
# 工厂函数
# ============================================================================

def create_voice_matcher(
    model: Optional[str] = None,
    checkpointer=None,
    verbose: bool = True,
) -> VoiceMatcherAgent:
    """
    创建音色匹配 Agent
    
    Args:
        model: 模型名称
        checkpointer: LangGraph checkpointer
        verbose: 是否输出日志
    
    Returns:
        VoiceMatcherAgent 实例
    """
    return VoiceMatcherAgent(
        model=model,
        checkpointer=checkpointer,
        verbose=verbose,
    )


__all__ = [
    "VoiceMatcherAgent",
    "create_voice_matcher",
    "VOICE_MATCHER_TOOLS",
    "extract_json_from_text",
]
