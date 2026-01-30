# -*- coding: utf-8 -*-
"""
🎤 DialogueAnalyzerAgent - 对话分析 Agent

负责分析用户输入，识别输入类型（主题/长文/对话），
生成标准化的对话列表和语音指令。

基于 DeepAgent 模式，支持对话记忆和流式输出。

支持双模式：
- analyze 模式：首次分析输入
- refine 模式：对话式修改
"""

import os
import re
import json
import uuid
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable

# 禁用 LangSmith
os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")
os.environ.setdefault("LANGSMITH_TRACING", "false")

from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.tools import tool

from .prompts import DIALOGUE_ANALYZER_SYSTEM_PROMPT
from .models import DialogueItem, InputType, parse_dialogue_list

logger = logging.getLogger(__name__)


# ============================================================================
# JSON 提取工具
# ============================================================================

def extract_json_from_text(text: str) -> Optional[Dict[str, Any]]:
    """
    从文本中提取 JSON 对象
    
    支持：
    - 纯 JSON 文本
    - Markdown 代码块中的 JSON
    - 混合文本中的 JSON
    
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
            return {"dialogue_list": json.loads(text[start:end + 1])}
        except json.JSONDecodeError:
            pass
    
    return None


# ============================================================================
# 工具定义（用于 Agent）
# ============================================================================

@tool
def save_dialogue_result(dialogue_list_json: str) -> str:
    """
    保存对话分析结果
    
    当完成对话分析后，调用此工具保存结果。输入必须是有效的 JSON 格式。
    
    Args:
        dialogue_list_json: JSON 格式的对话列表，格式如下：
            {
                "input_type": "topic|article|dialogue",
                "dialogue_list": [
                    {
                        "index": 1,
                        "character": "角色名",
                        "character_desc": "角色描述",
                        "text": "台词",
                        "instruction": "[#语音指令]",
                        "context": "上下文描述"
                    }
                ]
            }
    
    Returns:
        保存结果确认
    """
    try:
        data = json.loads(dialogue_list_json)
        
        # 验证格式
        if isinstance(data, dict) and "dialogue_list" in data:
            dialogue_list = data["dialogue_list"]
            input_type = data.get("input_type", "unknown")
            
            # 验证每个条目
            valid_items = []
            for item in dialogue_list:
                if isinstance(item, dict) and "character" in item and "text" in item:
                    valid_items.append(item)
            
            if valid_items:
                return json.dumps({
                    "success": True,
                    "message": f"[OK] 已保存 {len(valid_items)} 条对话记录",
                    "input_type": input_type,
                    "count": len(valid_items),
                    "data": data,
                }, ensure_ascii=False)
            else:
                return json.dumps({
                    "success": False,
                    "error": "对话列表中没有有效的条目",
                }, ensure_ascii=False)
        
        elif isinstance(data, list):
            return json.dumps({
                "success": True,
                "message": f"[OK] 已保存 {len(data)} 条对话记录",
                "input_type": "unknown",
                "count": len(data),
                "data": {"dialogue_list": data},
            }, ensure_ascii=False)
        
        else:
            return json.dumps({
                "success": False,
                "error": "格式不正确，请确保包含 dialogue_list 字段",
            }, ensure_ascii=False)
            
    except json.JSONDecodeError as e:
        return json.dumps({
            "success": False,
            "error": f"JSON 解析失败: {e}",
        }, ensure_ascii=False)


# 对话分析工具列表
DIALOGUE_ANALYZER_TOOLS = [
    save_dialogue_result,
]


# ============================================================================
# DialogueAnalyzerAgent
# ============================================================================

class DialogueAnalyzerAgent:
    """
    对话分析 Agent
    
    基于 DeepAgent 模式，使用工具调用完成对话分析任务。
    
    职责：
    1. 识别输入类型（主题/长文/对话）
    2. 生成/提取/解析对话列表
    3. 为每句台词生成语音指令和上下文描述
    4. 支持对话式修改（refine）
    
    使用示例:
        agent = DialogueAnalyzerAgent()
        
        # 方式1: 使用 chat 获取原始回复
        response = agent.chat("帮我生成一段职场面试的对话")
        print(response)
        
        # 方式2: 使用 analyze 获取结构化结果
        result = await agent.analyze("职场面试")
        if result["success"]:
            for item in result["dialogue_list"]:
                print(f"{item['character']}: {item['text']}")
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        checkpointer=None,
        verbose: bool = True,
        context_file: Optional[str] = None,
    ):
        """
        初始化对话分析 Agent
        
        Args:
            model: 模型名称（可选，使用全局配置）
            checkpointer: LangGraph checkpointer 用于持久化对话状态
            verbose: 是否输出详细日志
            context_file: 上下文文件路径（豆包2.0指令与上下文使用指南）
        """
        self.verbose = verbose
        self.model_name = model
        
        # 加载上下文文件
        self.context_content = ""
        if context_file is None:
            default_path = Path(__file__).parent.parent.parent / "backend" / "doubao_tts_v2" / "docs" / "豆包2.0指令与上下文使用指南.md"
            if default_path.exists():
                context_file = str(default_path)
        
        if context_file and os.path.exists(context_file):
            with open(context_file, "r", encoding="utf-8") as f:
                self.context_content = f.read()
        
        # 创建 LLM（启用流式输出）
        from core.config import LLMConfig, get_llm_config
        base_config = get_llm_config()
        
        # 对话分析需要较大的输出 token 限制，因为可能需要生成大量对话条目
        # 默认 max_tokens 可能不足以处理长文本输入（如完整剧本、小说章节等）
        # 模型最大支持 65536 tokens，设置为最大值以确保能完整输出大规模对话列表
        dialogue_max_tokens = 65536
        
        streaming_config = LLMConfig(
            provider=base_config.provider,
            model=model or base_config.model,
            api_key=base_config.api_key,
            base_url=base_config.base_url,
            temperature=0.7,  # 对话生成需要一定创造性
            max_tokens=dialogue_max_tokens,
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
        self._thread_id = f"dialogue_session_{uuid.uuid4().hex[:8]}"
        
        # 缓存最后的解析结果
        self._last_result: Optional[Dict[str, Any]] = None
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
    
    def _build_system_prompt(self) -> str:
        """构建系统提示词"""
        prompt = DIALOGUE_ANALYZER_SYSTEM_PROMPT
        if self.context_content:
            # 只添加关键部分，避免过长
            prompt += "\n\n## 参考：豆包2.0指令格式\n\n"
            prompt += self.context_content[:3000] + "\n..."
        return prompt
    
    def _create_agent(self):
        """创建 DeepAgent"""
        try:
            from deepagents import create_deep_agent
            
            self._agent = create_deep_agent(
                model=self.llm,
                tools=DIALOGUE_ANALYZER_TOOLS,
                system_prompt=self._build_system_prompt(),
                checkpointer=self.checkpointer,
            )
            self._log("[START] 对话分析 Agent 已启动")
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
        self._thread_id = f"dialogue_session_{uuid.uuid4().hex[:8]}"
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
    
    def _parse_result_from_state_or_text(self, response_text: str) -> Dict[str, Any]:
        """
        从 Agent 状态或响应文本解析对话结果
        """
        state = self.get_state()
        if state and "messages" in state:
            for msg in reversed(state["messages"]):
                if hasattr(msg, 'content') and msg.content:
                    try:
                        tool_result = json.loads(msg.content)
                        if isinstance(tool_result, dict) and tool_result.get("success"):
                            data = tool_result.get("data", {})
                            dialogue_list = data.get("dialogue_list", [])
                            input_type = tool_result.get("input_type", "unknown")
                            
                            self._last_result = {
                                "success": True,
                                "input_type": input_type,
                                "dialogue_list": dialogue_list,
                            }
                            return self._last_result
                    except (json.JSONDecodeError, TypeError):
                        continue
        
        extracted = extract_json_from_text(response_text)
        if extracted:
            dialogue_list = extracted.get("dialogue_list", [])
            if isinstance(extracted, list):
                dialogue_list = extracted
            
            input_type = extracted.get("input_type", "unknown")
            
            self._last_result = {
                "success": True,
                "input_type": input_type,
                "dialogue_list": dialogue_list,
            }
            return self._last_result
        
        return {
            "success": False,
            "error": "无法从响应中提取对话列表",
            "raw_response": response_text[:500],
        }
    
    async def analyze(self, user_input: str) -> Dict[str, Any]:
        """
        分析用户输入，返回结构化结果（非流式）
        
        Args:
            user_input: 用户输入的文本
        
        Returns:
            包含以下字段的字典：
            - success: 是否成功
            - input_type: 输入类型 (topic/article/dialogue)
            - dialogue_list: 对话列表
            - error: 错误信息（失败时）
        """
        # 直接调用流式版本，收集所有输出
        return await self.analyze_stream(user_input, on_chunk=None)
    
    async def analyze_stream(
        self,
        user_input: str,
        on_chunk: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """
        分析用户输入（流式输出）
        
        使用直接 LLM 调用模式，真正的流式输出，每个 token 都会立即回调。
        不使用 Agent 工具调用模式，避免等待完整 JSON 生成后才输出的问题。
        
        Args:
            user_input: 用户输入的文本
            on_chunk: 流式内容回调
        
        Returns:
            结构化结果
        """
        # 构建直接输出 JSON 的 prompt（不使用工具）
        prompt = f"""请分析以下输入，生成对话列表。

## 输入内容
{user_input}

## 输出要求
请按照系统提示词的要求，识别输入类型并直接输出以下 JSON 格式：

```json
{{
  "input_type": "topic|article|dialogue",
  "dialogue_list": [
    {{
      "index": 1,
      "character": "角色名",
      "character_desc": "角色描述（性别、年龄、身份等）",
      "text": "台词内容",
      "instruction": "[#语音指令]",
      "context": "场景上下文描述"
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

    async def analyze_stream_jsonl(
        self,
        user_input: str,
        on_dialogue: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_thinking: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """
        分析用户输入（真正的流式输出，逐条对话）
        
        使用 JSONL 格式让 LLM 逐条输出对话，每识别出一条就立即回调。
        实现真正的流式渲染效果。
        
        Args:
            user_input: 用户输入的文本
            on_dialogue: 每条对话的回调，接收 DialogueItem 字典
            on_thinking: 思考过程的回调（用于流式展示推理过程）
        
        Returns:
            结构化结果（包含完整的 dialogue_list）
        """
        # 使用 JSONL 格式的 prompt，让 LLM 逐行输出
        prompt = f"""请分析以下输入，逐条生成对话。

## 输入内容
{user_input}

## 输出要求
请按照以下 JSONL 格式输出，**每行一个 JSON 对象**，便于流式处理：

1. 首先输出一行元信息：
{{"type": "meta", "input_type": "topic|article|dialogue"}}

2. 然后逐条输出对话，每条一行：
{{"type": "dialogue", "index": 1, "character": "角色名", "character_desc": "角色描述", "text": "台词内容", "instruction": "[#语音指令]", "context": "场景上下文"}}
{{"type": "dialogue", "index": 2, "character": "角色名", "character_desc": "角色描述", "text": "台词内容", "instruction": "[#语音指令]", "context": "场景上下文"}}
...

3. 最后输出完成标记：
{{"type": "done", "total": 对话总数}}

注意：
- 每行必须是完整的 JSON 对象
- 不要输出多余的文字、解释或代码块标记
- 识别出一条对话就立即输出一行，不要等到最后一起输出
- 确保每条对话的 instruction 字段包含合适的语音指令"""
        
        # 开启新会话 ID（用于日志追踪）
        self.new_session()
        
        dialogue_list: List[Dict[str, Any]] = []
        input_type: str = "unknown"
        buffer = ""
        
        # 使用直接 LLM 流式输出
        for chunk in self._stream_direct(prompt):
            buffer += chunk
            
            # 尝试逐行解析
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                line = line.strip()
                
                if not line:
                    continue
                
                # 尝试解析 JSON
                try:
                    data = json.loads(line)
                    item_type = data.get("type")
                    
                    if item_type == "meta":
                        input_type = data.get("input_type", "unknown")
                        logger.info(f"[QUEUE] 识别输入类型: {input_type}")
                    elif item_type == "dialogue":
                        dialogue_item = {
                            "index": data.get("index", len(dialogue_list) + 1),
                            "character": data.get("character", ""),
                            "character_desc": data.get("character_desc", ""),
                            "text": data.get("text", ""),
                            "instruction": data.get("instruction", ""),
                            "context": data.get("context", ""),
                        }
                        dialogue_list.append(dialogue_item)
                        logger.info(f"[LOG] 识别对话 #{dialogue_item['index']}: {dialogue_item['character']}")
                        
                        # 立即回调
                        if on_dialogue:
                            on_dialogue(dialogue_item)
                    elif item_type == "done":
                        logger.info(f"[OK] 分析完成，共 {len(dialogue_list)} 条对话")
                except json.JSONDecodeError:
                    # 可能是思考过程或其他文本
                    if on_thinking and line:
                        on_thinking(line)
        
        # 处理缓冲区中剩余的内容
        if buffer.strip():
            try:
                data = json.loads(buffer.strip())
                if data.get("type") == "dialogue":
                    dialogue_item = {
                        "index": data.get("index", len(dialogue_list) + 1),
                        "character": data.get("character", ""),
                        "character_desc": data.get("character_desc", ""),
                        "text": data.get("text", ""),
                        "instruction": data.get("instruction", ""),
                        "context": data.get("context", ""),
                    }
                    dialogue_list.append(dialogue_item)
                    if on_dialogue:
                        on_dialogue(dialogue_item)
            except json.JSONDecodeError:
                pass
        
        if dialogue_list:
            self._last_result = {
                "success": True,
                "input_type": input_type,
                "dialogue_list": dialogue_list,
            }
            return self._last_result
        else:
            logger.error("❌ 未能解析出任何对话")
            return {
                "success": False,
                "error": "未能解析出任何对话",
            }
    
    def _parse_json_result(self, response_text: str) -> Dict[str, Any]:
        """
        从 LLM 响应中解析 JSON 结果
        
        Args:
            response_text: LLM 的响应文本
            
        Returns:
            解析后的结构化结果
        """
        # 调试日志
        logger.info(f"[LOG] LLM 响应长度: {len(response_text)} 字符")
        if len(response_text) < 500:
            logger.warning(f"[WARN]️ 响应内容较短，可能被截断: {response_text}")
        else:
            logger.debug(f"[LOG] 响应前500字符: {response_text[:500]}")
        
        extracted = extract_json_from_text(response_text)
        if extracted:
            dialogue_list = extracted.get("dialogue_list", [])
            if isinstance(extracted, list):
                dialogue_list = extracted
            
            input_type = extracted.get("input_type", "unknown")
            
            logger.info(f"[OK] 成功解析 {len(dialogue_list)} 条对话, 输入类型: {input_type}")
            
            self._last_result = {
                "success": True,
                "input_type": input_type,
                "dialogue_list": dialogue_list,
            }
            return self._last_result
        
        logger.error(f"❌ JSON 解析失败，响应内容: {response_text[:1000] if response_text else '(空)'}")
        return {
            "success": False,
            "error": "无法从响应中提取对话列表",
            "raw_response": response_text[:1000] if response_text else "(空响应)",
        }
    
    async def refine(
        self,
        dialogue_list: List[Dict[str, Any]],
        instruction: str,
        target_indices: Optional[List[int]] = None,
    ) -> Dict[str, Any]:
        """
        对话式修改
        
        Args:
            dialogue_list: 当前对话列表
            instruction: 用户的修改指令
            target_indices: 目标索引列表（可选）
        
        Returns:
            更新后的对话列表
        """
        # 构建修改请求
        indices_info = ""
        if target_indices:
            indices_info = f"请重点修改第 {', '.join(map(str, target_indices))} 条对话。"
        
        prompt = f"""请根据以下指令修改对话列表：

## 当前对话列表
```json
{json.dumps(dialogue_list, ensure_ascii=False, indent=2)}
```

## 修改指令
{instruction}

{indices_info}

修改完成后，输出完整的 JSON 对话列表，并调用 save_dialogue_result 工具保存结果。"""
        
        # 使用当前会话（保持对话历史）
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
                            new_list = data.get("dialogue_list", [])
                            
                            self._last_result = {
                                "success": True,
                                "dialogue_list": new_list,
                            }
                            return self._last_result
                    except (json.JSONDecodeError, TypeError):
                        continue
        
        # 从响应文本中提取
        extracted = extract_json_from_text(response)
        if extracted:
            new_list = extracted.get("dialogue_list", [])
            if isinstance(extracted, list):
                new_list = extracted
            
            self._last_result = {
                "success": True,
                "dialogue_list": new_list,
            }
            return self._last_result
        
        return {
            "success": False,
            "error": "无法从响应中提取修改后的对话列表",
        }


# ============================================================================
# 工厂函数
# ============================================================================

def create_dialogue_analyzer(
    model: Optional[str] = None,
    checkpointer=None,
    verbose: bool = True,
    context_file: Optional[str] = None,
) -> DialogueAnalyzerAgent:
    """
    创建对话分析 Agent
    
    Args:
        model: 模型名称
        checkpointer: LangGraph checkpointer
        verbose: 是否输出日志
        context_file: 上下文文件路径
    
    Returns:
        DialogueAnalyzerAgent 实例
    """
    return DialogueAnalyzerAgent(
        model=model,
        checkpointer=checkpointer,
        verbose=verbose,
        context_file=context_file,
    )


__all__ = [
    "DialogueAnalyzerAgent",
    "create_dialogue_analyzer",
    "DIALOGUE_ANALYZER_TOOLS",
    "extract_json_from_text",
]
