# -*- coding: utf-8 -*-
"""
[TOOL] JSON 工具函数

提供用于处理 LLM 生成的 JSON 的工具函数。
LLM 生成的 JSON 常常存在格式问题，本模块提供修复功能。

修复策略（按优先级）：
1. 直接解析
2. 使用 json-repair 库修复
3. 使用内置正则修复
4. 部分解析（提取有效子串）
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple, Union

# 尝试导入 json-repair 库
try:
    from json_repair import repair_json as json_repair_lib
    HAS_JSON_REPAIR = True
except ImportError:
    HAS_JSON_REPAIR = False
    json_repair_lib = None


def repair_json(json_string: str) -> str:
    """
    修复 LLM 生成的常见 JSON 错误
    
    常见问题:
    1. 对象/数组之间缺少逗号
    2. 多余的尾部逗号
    3. 单引号代替双引号
    4. 未转义的换行符
    5. 注释 (// 或 /* */)
    6. 数字前导零
    7. 缺少引号的键名
    8. 数组元素之间缺少逗号（尤其是长数组）
    
    Args:
        json_string: 可能有问题的 JSON 字符串
        
    Returns:
        修复后的 JSON 字符串
    """
    if not json_string:
        return json_string
    
    text = json_string
    
    # 1. 移除 JavaScript 风格的注释
    # 移除单行注释 // ...
    text = re.sub(r'//[^\n]*', '', text)
    # 移除多行注释 /* ... */
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.DOTALL)
    
    # 2. 处理字符串内容前，先保护已有的字符串
    # 提取所有字符串，用占位符替换
    strings = []
    string_pattern = r'"(?:[^"\\]|\\.)*"'
    
    def save_string(match):
        strings.append(match.group(0))
        return f'__STRING_{len(strings) - 1}__'
    
    text = re.sub(string_pattern, save_string, text)
    
    # 3. 修复常见的结构问题（在字符串已被保护的情况下）
    
    # 修复对象之间缺少逗号: }{ -> },{
    text = re.sub(r'}\s*{', '},{', text)
    
    # 修复数组之间缺少逗号: ][ -> ],[
    text = re.sub(r']\s*\[', '],[', text)
    
    # 修复对象和数组之间缺少逗号: }[ -> },[  和 ]{ -> ],{
    text = re.sub(r'}\s*\[', '},[', text)
    text = re.sub(r']\s*{', '],{', text)
    
    # 修复值之后缺少逗号（针对占位符）
    # __STRING_X__  __STRING_Y__ -> __STRING_X__, __STRING_Y__
    text = re.sub(r'(__STRING_\d+__)\s+(__STRING_\d+__)', r'\1, \2', text)
    
    # [TOOL] 关键修复：修复键值对之间缺少逗号
    # 场景: "value"\n    "key": -> "value",\n    "key":
    # 匹配: 字符串占位符(值) + 空白 + 字符串占位符(键) + 冒号
    text = re.sub(r'(__STRING_\d+__)\s*\n(\s*)(__STRING_\d+__)\s*:', r'\1,\n\2\3:', text)
    
    # 修复同一行的情况: "value" "key": -> "value", "key":
    text = re.sub(r'(__STRING_\d+__)\s+(__STRING_\d+__)\s*:', r'\1, \2:', text)
    
    # 修复数字/布尔值后跟新键的情况
    # 123\n    "key": -> 123,\n    "key":
    text = re.sub(r'(\d+)\s*\n(\s*)(__STRING_\d+__)\s*:', r'\1,\n\2\3:', text)
    text = re.sub(r'(true|false|null)\s*\n(\s*)(__STRING_\d+__)\s*:', r'\1,\n\2\3:', text)
    
    # 修复对象/数组结束后跟新键的情况
    # }\n    "key": -> },\n    "key":
    text = re.sub(r'(}|])\s*\n(\s*)(__STRING_\d+__)\s*:', r'\1,\n\2\3:', text)
    
    # 修复字符串后跟对象/数组缺少逗号
    text = re.sub(r'(__STRING_\d+__)\s*({|\[)', r'\1, \2', text)
    
    # 修复对象/数组后跟字符串缺少逗号
    text = re.sub(r'(}|])\s*(__STRING_\d+__)', r'\1, \2', text)
    
    # 修复数字后跟字符串/对象/数组缺少逗号
    text = re.sub(r'(\d)\s+(__STRING_\d+__|{|\[)', r'\1, \2', text)
    
    # 修复 true/false/null 后缺少逗号
    text = re.sub(r'(true|false|null)\s+(__STRING_\d+__|{|\[|\d)', r'\1, \2', text)
    
    # [TOOL] 新增：修复数组元素之间缺少逗号的情况（针对长数组）
    # 场景：数组中的对象之间换行但缺少逗号
    # }\n        { -> },\n        {
    text = re.sub(r'}\s*\n(\s*){', r'},\n\1{', text)
    
    # 修复数组中字符串元素之间缺少逗号
    # __STRING_X__\n        __STRING_Y__ -> __STRING_X__,\n        __STRING_Y__
    text = re.sub(r'(__STRING_\d+__)\s*\n(\s*)(__STRING_\d+__)(?!\s*:)', r'\1,\n\2\3', text)
    
    # 修复数字元素之间缺少逗号
    text = re.sub(r'(\d+)\s*\n(\s*)(\d+)', r'\1,\n\2\3', text)
    
    # [TOOL] 新增：修复嵌套对象中的逗号问题
    # 场景：]  "key": -> ], "key":
    text = re.sub(r']\s+(__STRING_\d+__)\s*:', r'], \1:', text)
    
    # 4. 移除尾部逗号
    # 对象末尾的逗号: ,} -> }
    text = re.sub(r',\s*}', '}', text)
    # 数组末尾的逗号: ,] -> ]
    text = re.sub(r',\s*]', ']', text)
    
    # 5. 恢复字符串
    for i, s in enumerate(strings):
        text = text.replace(f'__STRING_{i}__', s)
    
    # 6. 修复单引号（需要小心处理，可能在字符串值内部）
    # 只修复键名的单引号
    text = re.sub(r"'(\w+)'\s*:", r'"\1":', text)
    
    # 7. 修复字符串值中未转义的换行符
    # 这个比较危险，谨慎处理
    def escape_newlines_in_strings(match):
        content = match.group(0)
        # 替换未转义的换行符
        content = content.replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t')
        return content
    
    # 只在恢复字符串后尝试修复
    text = re.sub(r'"[^"]*(?:\\.[^"]*)*"', escape_newlines_in_strings, text)
    
    return text


def extract_json_block(text: str) -> str:
    """
    从文本中提取 JSON 代码块
    
    支持格式:
    - ```json ... ```
    - ``` ... ```
    - 裸 JSON（以 { 或 [ 开头）
    
    Args:
        text: 包含 JSON 的文本
        
    Returns:
        提取的 JSON 字符串
    """
    if not text:
        return text
    
    text = text.strip()
    
    # 尝试提取 ```json ... ``` 块
    json_block_match = re.search(r'```json\s*(.*?)\s*```', text, re.DOTALL)
    if json_block_match:
        return json_block_match.group(1).strip()
    
    # 尝试提取 ``` ... ``` 块
    code_block_match = re.search(r'```\s*(.*?)\s*```', text, re.DOTALL)
    if code_block_match:
        content = code_block_match.group(1).strip()
        # 检查是否看起来像 JSON
        if content.startswith('{') or content.startswith('['):
            return content
    
    # 尝试找到裸 JSON
    # 找到第一个 { 或 [ 和最后一个匹配的 } 或 ]
    if '{' in text:
        start = text.index('{')
        # 从后往前找最后一个 }
        end = text.rfind('}')
        if end > start:
            return text[start:end + 1]
    
    if '[' in text:
        start = text.index('[')
        end = text.rfind(']')
        if end > start:
            return text[start:end + 1]
    
    return text


def parse_json_safely(
    text: str,
    default: Any = None,
    repair: bool = True,
    verbose: bool = False,
) -> Tuple[Optional[Any], Optional[str]]:
    """
    安全地解析 JSON，返回结果和错误信息
    
    修复策略（按优先级尝试）：
    1. 直接解析
    2. 使用 json-repair 库修复（如果安装）
    3. 使用内置正则修复
    4. 激进清理后修复
    5. 部分解析（提取有效子串）
    
    Args:
        text: JSON 文本（可能被包裹在代码块中）
        default: 解析失败时返回的默认值
        repair: 是否尝试修复 JSON
        verbose: 是否输出详细日志
        
    Returns:
        (解析结果, 错误信息) - 成功时错误信息为 None
    """
    if not text:
        return default, "输入为空"
    
    # 1. 提取 JSON 块
    json_str = extract_json_block(text)
    
    if not json_str:
        return default, "无法提取 JSON 内容"
    
    first_error = None
    
    # 2. 第一次尝试直接解析
    try:
        return json.loads(json_str), None
    except json.JSONDecodeError as e:
        first_error = str(e)
        if verbose:
            print(f"[1/5] 直接解析失败: {first_error}")
    
    if not repair:
        return default, f"JSON 解析失败: {first_error}"
    
    # 3. 使用 json-repair 库修复（如果安装）
    if HAS_JSON_REPAIR:
        try:
            # json-repair 库返回修复后的字符串
            repaired = json_repair_lib(json_str)
            if isinstance(repaired, str):
                return json.loads(repaired), None
            else:
                # 某些版本直接返回解析后的对象
                return repaired, None
        except Exception as e:
            if verbose:
                print(f"[2/5] json-repair 修复失败: {e}")
    
    # 4. 使用内置正则修复
    try:
        repaired = repair_json(json_str)
        return json.loads(repaired), None
    except json.JSONDecodeError as e:
        if verbose:
            print(f"[3/5] 内置修复失败: {e}")
    
    # 5. 激进清理后修复
    try:
        # 移除所有控制字符
        cleaned = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', json_str)
        # 修复可能截断的字符串（以未闭合的引号结尾）
        cleaned = _fix_truncated_json(cleaned)
        cleaned = repair_json(cleaned)
        return json.loads(cleaned), None
    except json.JSONDecodeError as e:
        if verbose:
            print(f"[4/5] 激进清理失败: {e}")
    
    # 6. 部分解析（提取有效子串）
    try:
        result = _try_partial_parse(json_str)
        if result is not None:
            if verbose:
                print("[5/5] 部分解析成功")
            return result, "部分解析成功（数据可能不完整）"
    except Exception as e:
        if verbose:
            print(f"[5/5] 部分解析失败: {e}")
    
    return default, f"JSON 解析失败: {first_error}"


def _fix_truncated_json(json_str: str) -> str:
    """
    修复可能被截断的 JSON
    
    常见截断情况：
    - 字符串未闭合
    - 对象/数组未闭合
    """
    # 移除末尾可能的垃圾字符
    json_str = json_str.rstrip()
    
    # 检查并修复未闭合的字符串
    # 统计引号数量（考虑转义）
    in_string = False
    escaped = False
    for char in json_str:
        if escaped:
            escaped = False
            continue
        if char == '\\':
            escaped = True
            continue
        if char == '"':
            in_string = not in_string
    
    # 如果以未闭合的字符串结尾，添加引号
    if in_string:
        json_str += '"'
    
    # 统计括号
    open_braces = json_str.count('{') - json_str.count('}')
    open_brackets = json_str.count('[') - json_str.count(']')
    
    # 添加缺失的闭合括号
    json_str += ']' * open_brackets
    json_str += '}' * open_braces
    
    return json_str


def _try_partial_parse(json_str: str) -> Optional[Any]:
    """
    尝试部分解析 JSON
    
    当完整 JSON 无法解析时，尝试找到可解析的有效子串
    """
    # 找到所有 { 和 } 的位置
    if json_str.strip().startswith('{'):
        stack = 0
        last_valid_end = -1
        
        for i, char in enumerate(json_str):
            if char == '{':
                stack += 1
            elif char == '}':
                stack -= 1
                if stack == 0:
                    last_valid_end = i
        
        if last_valid_end > 0:
            try:
                return json.loads(repair_json(json_str[:last_valid_end + 1]))
            except:
                pass
    
    # 类似处理数组
    if json_str.strip().startswith('['):
        stack = 0
        last_valid_end = -1
        
        for i, char in enumerate(json_str):
            if char == '[':
                stack += 1
            elif char == ']':
                stack -= 1
                if stack == 0:
                    last_valid_end = i
        
        if last_valid_end > 0:
            try:
                return json.loads(repair_json(json_str[:last_valid_end + 1]))
            except:
                pass
    
    return None


def parse_llm_json(
    response: str,
    expected_key: Optional[str] = None,
    default: Any = None,
) -> Optional[Any]:
    """
    解析 LLM 响应中的 JSON
    
    这是一个便捷函数，整合了提取、修复和解析流程。
    
    Args:
        response: LLM 的响应文本
        expected_key: 期望的顶级键（如 "scenes"），如果存在则返回该键的值
        default: 解析失败时的默认值
        
    Returns:
        解析后的数据，或默认值
        
    Usage:
        ```python
        # 解析场景列表
        scenes = parse_llm_json(llm_response, expected_key="scenes", default=[])
        
        # 解析完整对象
        data = parse_llm_json(llm_response)
        ```
    """
    result, error = parse_json_safely(response, default=default, repair=True)
    
    if result is None:
        return default
    
    if expected_key and isinstance(result, dict):
        return result.get(expected_key, default)
    
    return result


# =============================================================================
#                              测试代码
# =============================================================================

if __name__ == "__main__":
    # 测试用例
    test_cases = [
        # 缺少逗号
        ('{"a": 1 "b": 2}', "缺少逗号"),
        # 尾部逗号
        ('{"a": 1, "b": 2,}', "尾部逗号"),
        # 对象之间缺少逗号
        ('{"scenes": [{"id": 1}{"id": 2}]}', "对象间缺少逗号"),
        # 带代码块
        ('```json\n{"a": 1}\n```', "代码块"),
        # 单引号键名
        ("{'key': 'value'}", "单引号"),
        # 注释
        ('{"a": 1, // comment\n"b": 2}', "带注释"),
    ]
    
    print("=" * 60)
    print("JSON 修复工具测试")
    print("=" * 60)
    
    for test_input, description in test_cases:
        result, error = parse_json_safely(test_input)
        status = "[OK]" if result is not None else "❌"
        print(f"\n{status} {description}")
        print(f"   输入: {test_input[:50]}...")
        print(f"   结果: {result}")
        if error:
            print(f"   错误: {error}")

