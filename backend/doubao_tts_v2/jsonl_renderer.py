# -*- coding: utf-8 -*-
"""
🎨 JSONL 组件渲染器 (json-render 兼容)

用于生成 json-render 兼容的 JSONL Patch 流式输出。
每行一个 JSON patch 操作，前端使用 @json-render/react 的 useUIStream 消费。

Patch 操作格式：
- {"op": "set", "path": "/root", "value": {...}}  - 初始化根节点
- {"op": "add", "path": "/root/children/-", "value": {...}}  - 添加子组件

输出格式示例：
{"op": "set", "path": "/root", "value": {"key": "root", "type": "Container", "children": []}}
{"op": "add", "path": "/root/children/-", "value": {"key": "status-0", "type": "StatusMessage", "props": {"type": "info", "message": "..."}}}
"""

import json
from typing import Any, Dict, List, Optional, Union
import uuid


# ============================================================================
# 全局计数器（用于生成唯一 key）
# ============================================================================

class KeyGenerator:
    """线程安全的 key 生成器"""
    def __init__(self):
        self._counters: Dict[str, int] = {}
    
    def next(self, prefix: str) -> str:
        """生成下一个唯一 key"""
        if prefix not in self._counters:
            self._counters[prefix] = 0
        key = f"{prefix}-{self._counters[prefix]}"
        self._counters[prefix] += 1
        return key
    
    def reset(self):
        """重置所有计数器"""
        self._counters.clear()


# 全局实例
_key_gen = KeyGenerator()


def reset_key_generator():
    """重置 key 生成器（每次新的流式会话开始时调用）"""
    _key_gen.reset()


# ============================================================================
# JSONL Patch 操作
# ============================================================================

def _json_line(data: Dict[str, Any]) -> str:
    """生成一行 JSONL（末尾带换行符）"""
    return json.dumps(data, ensure_ascii=False) + "\n"


def patch_set(path: str, value: Any) -> str:
    """
    生成 set patch 操作
    
    Args:
        path: JSON Pointer 路径
        value: 要设置的值
    """
    return _json_line({
        "op": "set",
        "path": path,
        "value": value
    })


def patch_add(path: str, value: Any) -> str:
    """
    生成 add patch 操作
    
    Args:
        path: JSON Pointer 路径（使用 /- 表示追加到数组末尾）
        value: 要添加的值
    """
    return _json_line({
        "op": "add",
        "path": path,
        "value": value
    })


def patch_replace(path: str, value: Any) -> str:
    """
    生成 replace patch 操作
    
    Args:
        path: JSON Pointer 路径
        value: 新值
    """
    return _json_line({
        "op": "replace",
        "path": path,
        "value": value
    })


def patch_remove(path: str) -> str:
    """
    生成 remove patch 操作
    
    Args:
        path: JSON Pointer 路径
    """
    return _json_line({
        "op": "remove",
        "path": path
    })


# ============================================================================
# 初始化根节点
# ============================================================================

def render_root() -> str:
    """
    渲染根容器节点（每个流式会话开始时调用）
    
    Returns:
        初始化根节点的 patch
    """
    reset_key_generator()
    return patch_set("/root", {
        "key": "root",
        "type": "Container",
        "children": []
    })


# ============================================================================
# 通用组件渲染
# ============================================================================

def render_component(component_type: str, props: Dict[str, Any], key: Optional[str] = None) -> str:
    """
    渲染通用组件（添加到根节点的 children）
    
    Args:
        component_type: 组件类型名称
        props: 组件属性
        key: 可选的唯一标识，不提供则自动生成
        
    Returns:
        添加组件的 patch
    """
    if key is None:
        key = _key_gen.next(component_type.lower())
    
    return patch_add("/root/children/-", {
        "key": key,
        "type": component_type,
        "props": props
    })


# ============================================================================
# 状态消息
# ============================================================================

def render_status(type_: str, message: str) -> str:
    """
    渲染状态消息
    
    Args:
        type_: 消息类型 (info/success/warning/error)
        message: 消息内容
    """
    return render_component("StatusMessage", {
        "type": type_,
        "message": message
    })


def render_info(message: str) -> str:
    """渲染信息消息"""
    return render_status("info", message)


def render_success(message: str) -> str:
    """渲染成功消息"""
    return render_status("success", message)


def render_warning(message: str) -> str:
    """渲染警告消息"""
    return render_status("warning", message)


def render_error(message: str, code: Optional[str] = None) -> str:
    """渲染错误消息"""
    props = {"type": "error", "message": message}
    if code:
        props["code"] = code
    return render_component("StatusMessage", props)


# ============================================================================
# 思考过程
# ============================================================================

def render_thinking(content: str) -> str:
    """
    渲染思考/推理过程
    
    Args:
        content: 思考内容
    """
    return render_component("ThinkingBlock", {
        "content": content
    })


# ============================================================================
# 对话相关
# ============================================================================

def render_dialogue(
    index: int,
    character: str,
    text: str,
    instruction: str = "",
    character_desc: str = "",
    context: str = ""
) -> str:
    """
    渲染对话条目
    
    Args:
        index: 对话序号（从0开始）
        character: 角色名称
        text: 台词内容
        instruction: 语音指令
        character_desc: 角色描述
        context: 上下文
    """
    props = {
        "index": index,
        "character": character,
        "text": text,
    }
    if instruction:
        props["instruction"] = instruction
    if character_desc:
        props["characterDesc"] = character_desc
    if context:
        props["context"] = context
    
    # 使用 index 作为 key 的一部分确保唯一性
    return render_component("DialogueItem", props, key=f"dialogue-{index}")


def render_dialogue_list(
    items: List[Dict[str, Any]],
    input_type: Optional[str] = None
) -> str:
    """
    渲染对话列表容器
    
    Args:
        items: 对话列表
        input_type: 输入类型 (topic/article/dialogue)
    """
    props = {"items": items}
    if input_type:
        props["inputType"] = input_type
    return render_component("DialogueList", props)


# ============================================================================
# 音色相关
# ============================================================================

def render_voice_mapping(
    character: str,
    voice_id: str,
    voice_name: str = "",
    reason: str = "",
    preview_audio: str = ""
) -> str:
    """
    渲染音色匹配结果
    
    Args:
        character: 角色名称
        voice_id: 音色ID
        voice_name: 音色名称
        reason: 匹配理由
        preview_audio: 试听音频路径
    """
    props = {
        "character": character,
        "voiceId": voice_id,
    }
    if voice_name:
        props["voiceName"] = voice_name
    if reason:
        props["reason"] = reason
    if preview_audio:
        props["previewAudio"] = preview_audio
        
    return render_component("VoiceMapping", props, key=f"voice-{character}")


# ============================================================================
# 音频相关
# ============================================================================

def render_audio(
    index: int,
    path: str,
    duration: float = 0,
    character: str = "",
    text: str = ""
) -> str:
    """
    渲染音频播放器
    
    Args:
        index: 音频序号
        path: 音频文件路径
        duration: 时长（秒）
        character: 角色名称
        text: 对应文本
    """
    props = {
        "index": index,
        "path": path,
    }
    if duration > 0:
        props["duration"] = duration
    if character:
        props["character"] = character
    if text:
        props["text"] = text
        
    return render_component("AudioPlayer", props, key=f"audio-{index}")


# ============================================================================
# 进度相关
# ============================================================================

def render_progress(
    current: int,
    total: int,
    message: str = ""
) -> str:
    """
    渲染进度
    
    Args:
        current: 当前进度
        total: 总数
        message: 进度消息
    """
    percent = int(current / total * 100) if total > 0 else 0
    props = {
        "current": current,
        "total": total,
        "percent": percent,
    }
    if message:
        props["message"] = message
        
    return render_component("Progress", props)


# ============================================================================
# 流式文本
# ============================================================================

def render_chunk(content: str) -> str:
    """
    渲染流式文本片段
    
    Args:
        content: 文本内容
    """
    return render_component("TextChunk", {
        "content": content
    })


# ============================================================================
# 完成标记
# ============================================================================

def render_done(summary: Optional[Dict[str, Any]] = None) -> str:
    """
    渲染完成标记
    
    Args:
        summary: 完成摘要信息
    """
    data = {"done": True}
    if summary:
        data["summary"] = summary
    return _json_line(data)


# ============================================================================
# 辅助函数
# ============================================================================

def parse_jsonl_line(line: str) -> Optional[Dict[str, Any]]:
    """
    解析 JSONL 行
    
    Args:
        line: JSONL 行字符串
        
    Returns:
        解析后的字典，解析失败返回 None
    """
    line = line.strip()
    if not line:
        return None
    try:
        return json.loads(line)
    except json.JSONDecodeError:
        return None


def is_done_event(data: Dict[str, Any]) -> bool:
    """判断是否是完成事件"""
    return data.get("done", False) is True


def is_patch_event(data: Dict[str, Any]) -> bool:
    """判断是否是 patch 事件"""
    return "op" in data and "path" in data


def get_patch_op(data: Dict[str, Any]) -> Optional[str]:
    """获取 patch 操作类型"""
    return data.get("op")


def get_patch_path(data: Dict[str, Any]) -> Optional[str]:
    """获取 patch 路径"""
    return data.get("path")


def get_patch_value(data: Dict[str, Any]) -> Any:
    """获取 patch 值"""
    return data.get("value")
