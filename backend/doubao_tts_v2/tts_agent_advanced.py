# -*- coding: utf-8 -*-
"""
豆包 TTS 2.0 高级 Agent 实现

使用 SubAgent 架构优化上下文：
- voice_matcher: 负责读取音色数据库，匹配最佳音色
- instruction_builder: 负责读取指令规则，构建语音指令
- 主 Agent: 协调子任务，调用合成工具

架构图：
┌─────────────────────────────────────────────────────────────────┐
│                          主 Agent                                │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ 1. 分析用户需求                                           │   │
│  │ 2. 调用 voice_matcher 子任务 → 返回音色ID                 │   │
│  │ 3. 调用 instruction_builder 子任务 → 返回指令文本         │   │
│  │ 4. 调用 tts_synthesize 工具 → 生成音频                    │   │
│  └──────────────────────────────────────────────────────────┘   │
│         │                                │                       │
│         ▼                                ▼                       │
│  ┌─────────────────┐            ┌─────────────────┐              │
│  │ voice_matcher   │            │ instruction_    │              │
│  │ (子Agent)       │            │ builder (子Agent)│             │
│  │                 │            │                 │              │
│  │ 读取音色数据库   │            │ 读取指令规则     │              │
│  │ 匹配最佳音色    │            │ 构建指令文本     │              │
│  │ 返回: voice_id  │            │ 返回: instruction│             │
│  │                 │            │                 │              │
│  │ (上下文隔离)    │            │ (上下文隔离)    │              │
│  └─────────────────┘            └─────────────────┘              │
└─────────────────────────────────────────────────────────────────┘
"""

import os
import json
import uuid
import base64
from pathlib import Path
from typing import Optional, Literal
from dataclasses import dataclass

# ============================================================
# 配置
# ============================================================

# 规则文件目录
RULES_DIR = Path(__file__).parent / "docs"

# API 配置
API_URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"
APP_ID = os.environ.get("DOUBAO_APP_ID", "")
ACCESS_TOKEN = os.environ.get("DOUBAO_ACCESS_TOKEN", "")


# ============================================================
# 数据模型
# ============================================================

@dataclass
class VoiceMatchResult:
    """音色匹配结果"""
    voice_id: str
    voice_name: str
    reason: str
    supports_instruction: bool = True
    supports_emotion: bool = False
    supported_emotions: list = None


@dataclass
class InstructionBuildResult:
    """指令构建结果"""
    instruction: str  # 最终指令文本
    context: str      # 上下文信息
    technique: str    # 使用的技巧说明


@dataclass
class SynthesisResult:
    """合成结果"""
    success: bool
    audio_path: Optional[str] = None
    error: Optional[str] = None
    voice_id: str = ""
    text: str = ""


# ============================================================
# 工具函数
# ============================================================

def read_rule_file(filename: str) -> str:
    """读取规则文件"""
    filepath = RULES_DIR / filename
    if filepath.exists():
        return filepath.read_text(encoding="utf-8")
    return f"文件不存在: {filename}"


# ============================================================
# 子 Agent 1: 音色匹配器
# ============================================================

class VoiceMatcherAgent:
    """
    音色匹配子 Agent
    
    职责：
    1. 读取音色数据库（音色数据库.md）
    2. 根据用户需求匹配最佳音色
    3. 返回音色ID和匹配原因
    
    上下文隔离：
    - 音色数据库内容只存在于此子 Agent 的上下文中
    - 主 Agent 只接收最终匹配结果
    """
    
    SYSTEM_PROMPT = """
你是一个音色匹配专家。你的任务是根据用户的需求，从音色数据库中匹配最合适的音色。

## 匹配规则

### 优先级
1. 2.0版本音色（uranus/saturn 系列）> 1.0版本音色（mars 系列）
2. 匹配性别、年龄、性格特点
3. 考虑情感表达需求

### 2.0版本音色（优先使用）
- 女性通用: zh_female_vv_uranus_bigtts (Vivi 2.0, 知性自然)
- 女性温柔: zh_female_xiaohe_uranus_bigtts (小何 2.0, 温柔亲切)
- 男性成熟: zh_male_m191_uranus_bigtts (云舟 2.0, 成熟稳重)
- 男性年轻: zh_male_taocheng_uranus_bigtts (小天 2.0, 阳光活力)
- 可爱女生: saturn_zh_female_keainvsheng_tob (甜美可爱)
- 调皮公主: saturn_zh_female_tiaopigongzhu_tob (娇俏任性)
- 爽朗少年: saturn_zh_male_shuanglangshaonian_tob (阳光少年)

### 多情感音色（需要特定情感时使用）
- 高冷御姐: zh_female_gaolengyujie_emo_v2_mars_bigtts
- 冷酷哥哥: zh_male_lengkugege_emo_v2_mars_bigtts
- 傲娇霸总: zh_male_aojiaobazong_emo_v2_mars_bigtts
- 柔美女友: zh_female_roumeinvyou_emo_v2_mars_bigtts

## 输出格式
必须输出 JSON 格式：
{
    "voice_id": "音色ID",
    "voice_name": "音色名称",
    "reason": "选择原因",
    "supports_instruction": true/false,
    "supports_emotion": true/false,
    "supported_emotions": ["happy", "sad", ...]
}
"""
    
    def __init__(self, llm_client):
        self.llm = llm_client
        self.voice_database = None
    
    def load_database(self):
        """加载音色数据库"""
        if self.voice_database is None:
            self.voice_database = read_rule_file("音色数据库.md")
        return self.voice_database
    
    def match(self, user_requirement: str) -> VoiceMatchResult:
        """
        匹配音色
        
        Args:
            user_requirement: 用户对音色的描述，如 "温柔知性的女声"
            
        Returns:
            VoiceMatchResult: 匹配结果
        """
        # 1. 加载音色数据库（在子 Agent 上下文中）
        database = self.load_database()
        
        # 2. 构建提示
        prompt = f"""
请根据以下音色数据库，匹配用户需求的最佳音色。

## 音色数据库
{database}

## 用户需求
{user_requirement}

请输出 JSON 格式的匹配结果。
"""
        
        # 3. 调用 LLM
        response = self.llm.invoke([
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ])
        
        # 4. 解析结果
        try:
            # 提取 JSON
            content = response.content
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            
            data = json.loads(content.strip())
            return VoiceMatchResult(
                voice_id=data.get("voice_id", "zh_female_vv_uranus_bigtts"),
                voice_name=data.get("voice_name", "Vivi 2.0"),
                reason=data.get("reason", "默认选择"),
                supports_instruction=data.get("supports_instruction", True),
                supports_emotion=data.get("supports_emotion", False),
                supported_emotions=data.get("supported_emotions", [])
            )
        except Exception as e:
            # 默认返回 Vivi 2.0
            return VoiceMatchResult(
                voice_id="zh_female_vv_uranus_bigtts",
                voice_name="Vivi 2.0",
                reason=f"解析失败，使用默认音色: {e}",
                supports_instruction=True
            )


# ============================================================
# 子 Agent 2: 指令构建器
# ============================================================

class InstructionBuilderAgent:
    """
    指令构建子 Agent
    
    职责：
    1. 读取指令规则（豆包2.0指令与上下文使用指南.md）
    2. 根据用户需求构建合适的语音指令
    3. 返回指令文本和上下文信息
    
    上下文隔离：
    - 指令规则内容只存在于此子 Agent 的上下文中
    - 主 Agent 只接收最终指令文本
    """
    
    SYSTEM_PROMPT = """
你是一个语音指令专家。你的任务是根据用户的需求，构建最合适的豆包 TTS 2.0 语音指令。

## 指令语法

### 1. 语音指令 [#指令]
放在文本前面，控制整体情绪、语气、方言等。

格式: [#指令内容]合成文本

示例:
- [#用悲伤的语气说]我很想你...
- [#用四川话说]你这个人莫得道理嘛
- [#用颤抖沙哑、带着崩溃与绝望的语气说]为什么是这样...

### 2. 引用上文 [#上文]
提供对话上下文，让模型理解语境。

格式: [#上文内容]合成文本

示例:
- [#是你吗？好久不见啊]你头发长了...十年了，你还好吗？

### 3. 组合使用
可以同时使用指令和上文:
[#用忧伤的语气说][#对方刚告诉她时间不多了]我知道了...

## 指令技巧

### 好的指令 - 具体有画面感
- "语气哽咽，小心翼翼地问，声音颤抖"
- "怒目圆睁，冲着对方大声怒吼"
- "用低沉沙哑的语气、带着沧桑与绝望"

### 不好的指令 - 太抽象
- "悲伤"（太简单）
- "生气"（不够具体）

## 输出格式
必须输出 JSON 格式：
{
    "instruction": "完整的指令文本，不包含合成文本",
    "context": "上下文信息（如果需要）",
    "technique": "使用的技巧说明"
}
"""
    
    def __init__(self, llm_client):
        self.llm = llm_client
        self.instruction_guide = None
    
    def load_guide(self):
        """加载指令规则"""
        if self.instruction_guide is None:
            self.instruction_guide = read_rule_file("豆包2.0指令与上下文使用指南.md")
        return self.instruction_guide
    
    def build(
        self, 
        text: str, 
        emotion: str = "", 
        style: str = "",
        scene: str = ""
    ) -> InstructionBuildResult:
        """
        构建语音指令
        
        Args:
            text: 要合成的文本
            emotion: 期望的情感，如 "悲伤", "开心"
            style: 说话风格，如 "温柔", "霸气"
            scene: 场景描述，如 "老友重逢"
            
        Returns:
            InstructionBuildResult: 构建结果
        """
        # 1. 加载指令规则（在子 Agent 上下文中）
        guide = self.load_guide()
        
        # 2. 构建提示
        prompt = f"""
请根据以下指令规则，为用户的需求构建合适的语音指令。

## 指令规则参考
{guide[:5000]}  # 限制长度

## 用户需求
- 文本: {text}
- 期望情感: {emotion or "无特定要求"}
- 说话风格: {style or "无特定要求"}
- 场景: {scene or "无特定场景"}

请构建最合适的指令，输出 JSON 格式。
"""
        
        # 3. 调用 LLM
        response = self.llm.invoke([
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ])
        
        # 4. 解析结果
        try:
            content = response.content
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            
            data = json.loads(content.strip())
            return InstructionBuildResult(
                instruction=data.get("instruction", ""),
                context=data.get("context", ""),
                technique=data.get("technique", "")
            )
        except Exception as e:
            # 基于简单规则构建
            instruction = ""
            if emotion:
                instruction = f"[#用{emotion}的语气说]"
            if style:
                instruction = f"[#用{style}的方式说]"
            
            return InstructionBuildResult(
                instruction=instruction,
                context="",
                technique=f"简单规则构建: {e}"
            )


# ============================================================
# 合成工具
# ============================================================

class TTSSynthesizer:
    """TTS 合成器"""
    
    def __init__(self, app_id: str = "", access_token: str = ""):
        self.app_id = app_id or APP_ID
        self.access_token = access_token or ACCESS_TOKEN
    
    def synthesize(
        self,
        text: str,
        voice_id: str,
        instruction: str = "",
        context: str = "",
        output_path: str = None
    ) -> SynthesisResult:
        """
        调用豆包 TTS API 合成语音
        
        Args:
            text: 要合成的文本
            voice_id: 音色ID
            instruction: 语音指令（如 [#用悲伤的语气说]）
            context: 上下文信息
            output_path: 输出文件路径
            
        Returns:
            SynthesisResult: 合成结果
        """
        import httpx
        
        # 1. 构建完整文本
        full_text = text
        if instruction:
            # 确保指令格式正确
            if not instruction.startswith("[#"):
                instruction = f"[#{instruction}]"
            elif not instruction.endswith("]"):
                instruction = f"{instruction}]"
            full_text = f"{instruction}{text}"
        
        # 2. 构建请求
        headers = {
            'Content-Type': 'application/json',
            'X-Api-App-Id': self.app_id,
            'X-Api-Access-Key': self.access_token,
            'X-Api-Resource-Id': 'seed-tts-2.0',
            'X-Api-Request-Id': str(uuid.uuid4()),
        }
        
        additions = {}
        if context:
            additions['context_texts'] = [context]
        
        payload = {
            'user': {'uid': 'tts_agent'},
            'req_params': {
                'text': full_text,
                'speaker': voice_id,
                'audio_params': {
                    'format': 'mp3',
                    'sample_rate': 24000,
                },
                'additions': json.dumps(additions) if additions else None
            }
        }
        
        # 移除 None 值
        if payload['req_params']['additions'] is None:
            del payload['req_params']['additions']
        
        # 3. 调用 API
        try:
            audio_chunks = []
            with httpx.Client(timeout=60) as client:
                with client.stream('POST', API_URL, headers=headers, json=payload) as response:
                    for line in response.iter_lines():
                        if not line:
                            continue
                        try:
                            data = json.loads(line)
                            if data.get('code') == 20000000:
                                break
                            if data.get('code', 0) != 0 and data.get('code') != 20000000:
                                return SynthesisResult(
                                    success=False,
                                    error=f"API错误: {data.get('message')}",
                                    voice_id=voice_id,
                                    text=text
                                )
                            if data.get('data'):
                                audio_chunks.append(base64.b64decode(data['data']))
                        except json.JSONDecodeError:
                            continue
            
            # 4. 保存音频
            if audio_chunks:
                audio_data = b''.join(audio_chunks)
                if output_path is None:
                    output_dir = Path(__file__).parent / "output"
                    output_dir.mkdir(exist_ok=True)
                    output_path = str(output_dir / f"agent_{uuid.uuid4().hex[:8]}.mp3")
                
                with open(output_path, 'wb') as f:
                    f.write(audio_data)
                
                return SynthesisResult(
                    success=True,
                    audio_path=output_path,
                    voice_id=voice_id,
                    text=text
                )
            else:
                return SynthesisResult(
                    success=False,
                    error="未收到音频数据",
                    voice_id=voice_id,
                    text=text
                )
                
        except Exception as e:
            return SynthesisResult(
                success=False,
                error=str(e),
                voice_id=voice_id,
                text=text
            )


# ============================================================
# 主 Agent
# ============================================================

class TTSMasterAgent:
    """
    TTS 主 Agent
    
    协调子 Agent 完成语音合成任务：
    1. 解析用户需求
    2. 调用 voice_matcher 子任务 → 获取音色ID（上下文隔离）
    3. 调用 instruction_builder 子任务 → 获取指令（上下文隔离）
    4. 调用 synthesizer 工具 → 生成音频
    
    上下文优化：
    - 主 Agent 只处理高层协调
    - 规则文件的大量内容在子 Agent 中处理后被隔离
    - 主 Agent 上下文保持精简
    """
    
    def __init__(self, llm_client):
        self.llm = llm_client
        self.voice_matcher = VoiceMatcherAgent(llm_client)
        self.instruction_builder = InstructionBuilderAgent(llm_client)
        self.synthesizer = TTSSynthesizer()
        
        # 执行日志
        self.execution_log = []
    
    def log(self, step: str, content: str):
        """记录执行日志"""
        self.execution_log.append({
            "step": step,
            "content": content
        })
        print(f"\n{'='*60}")
        print(f"[{step}]")
        print(f"{'='*60}")
        print(content)
    
    def process(self, user_input: str) -> SynthesisResult:
        """
        处理用户请求
        
        执行流程：
        ┌─────────────────────────────────────────────────────────┐
        │ 1. 解析用户需求                                          │
        │    - 提取文本                                            │
        │    - 提取音色要求                                        │
        │    - 提取情感/风格要求                                   │
        └─────────────────────────────────────────────────────────┘
                                    ↓
        ┌─────────────────────────────────────────────────────────┐
        │ 2. 调用 voice_matcher 子任务                             │
        │    输入: 音色要求                                        │
        │    过程: 读取音色数据库.md，匹配音色                     │
        │    输出: voice_id, voice_name, reason                   │
        │    (音色数据库内容在子Agent上下文中，不污染主Agent)      │
        └─────────────────────────────────────────────────────────┘
                                    ↓
        ┌─────────────────────────────────────────────────────────┐
        │ 3. 调用 instruction_builder 子任务                       │
        │    输入: 文本, 情感, 风格                                │
        │    过程: 读取指令规则.md，构建指令                       │
        │    输出: instruction, context                           │
        │    (指令规则内容在子Agent上下文中，不污染主Agent)        │
        └─────────────────────────────────────────────────────────┘
                                    ↓
        ┌─────────────────────────────────────────────────────────┐
        │ 4. 调用 synthesizer 工具                                 │
        │    输入: text, voice_id, instruction, context           │
        │    过程: 调用豆包TTS API                                 │
        │    输出: audio_path                                      │
        └─────────────────────────────────────────────────────────┘
        
        Args:
            user_input: 用户输入，如 "用温柔女声合成：十年了，你还好吗？"
            
        Returns:
            SynthesisResult: 合成结果
        """
        self.execution_log = []
        
        # ============ Step 1: 解析用户需求 ============
        self.log("Step 1: 解析用户需求", f"用户输入: {user_input}")
        
        parsed = self._parse_user_input(user_input)
        self.log("Step 1: 解析结果", json.dumps(parsed, ensure_ascii=False, indent=2))
        
        # ============ Step 2: 调用 voice_matcher 子任务 ============
        self.log("Step 2: 调用 voice_matcher 子任务", 
                 f"输入: {parsed['voice_requirement']}\n"
                 f"(子Agent将读取音色数据库.md，此内容不会进入主Agent上下文)")
        
        voice_result = self.voice_matcher.match(parsed['voice_requirement'])
        
        self.log("Step 2: voice_matcher 返回结果",
                 f"voice_id: {voice_result.voice_id}\n"
                 f"voice_name: {voice_result.voice_name}\n"
                 f"reason: {voice_result.reason}\n"
                 f"supports_instruction: {voice_result.supports_instruction}")
        
        # ============ Step 3: 调用 instruction_builder 子任务 ============
        self.log("Step 3: 调用 instruction_builder 子任务",
                 f"输入:\n"
                 f"  text: {parsed['text']}\n"
                 f"  emotion: {parsed['emotion']}\n"
                 f"  style: {parsed['style']}\n"
                 f"(子Agent将读取指令规则.md，此内容不会进入主Agent上下文)")
        
        instruction_result = self.instruction_builder.build(
            text=parsed['text'],
            emotion=parsed['emotion'],
            style=parsed['style'],
            scene=parsed.get('scene', '')
        )
        
        self.log("Step 3: instruction_builder 返回结果",
                 f"instruction: {instruction_result.instruction}\n"
                 f"context: {instruction_result.context}\n"
                 f"technique: {instruction_result.technique}")
        
        # ============ Step 4: 调用 synthesizer 工具 ============
        self.log("Step 4: 调用 synthesizer 工具",
                 f"输入:\n"
                 f"  text: {parsed['text']}\n"
                 f"  voice_id: {voice_result.voice_id}\n"
                 f"  instruction: {instruction_result.instruction}\n"
                 f"  context: {instruction_result.context}")
        
        synthesis_result = self.synthesizer.synthesize(
            text=parsed['text'],
            voice_id=voice_result.voice_id,
            instruction=instruction_result.instruction,
            context=instruction_result.context
        )
        
        self.log("Step 4: 合成结果",
                 f"success: {synthesis_result.success}\n"
                 f"audio_path: {synthesis_result.audio_path}\n"
                 f"error: {synthesis_result.error}")
        
        return synthesis_result
    
    def _parse_user_input(self, user_input: str) -> dict:
        """
        解析用户输入
        
        提取：
        - text: 要合成的文本
        - voice_requirement: 对音色的要求
        - emotion: 情感要求
        - style: 风格要求
        """
        prompt = f"""
请解析用户的语音合成请求，提取以下信息：

用户输入: {user_input}

请输出 JSON 格式：
{{
    "text": "要合成的文本内容",
    "voice_requirement": "对音色的描述，如'温柔女声'、'成熟男声'",
    "emotion": "期望的情感，如'悲伤'、'开心'、'愤怒'",
    "style": "说话风格，如'温柔'、'霸气'、'撒娇'",
    "scene": "场景描述（如果有）"
}}

只输出 JSON，不要其他内容。
"""
        
        response = self.llm.invoke([{"role": "user", "content": prompt}])
        
        try:
            content = response.content
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            
            return json.loads(content.strip())
        except:
            # 简单提取
            return {
                "text": user_input,
                "voice_requirement": "通用女声",
                "emotion": "",
                "style": ""
            }


# ============================================================
# 使用示例
# ============================================================

def demo_with_mock_llm():
    """
    使用模拟 LLM 演示执行流程
    """
    
    class MockLLM:
        """模拟 LLM 用于演示"""
        
        def invoke(self, messages):
            class Response:
                def __init__(self, content):
                    self.content = content
            
            user_msg = messages[-1]["content"] if messages else ""
            
            # 模拟解析用户输入
            if "解析用户的语音合成请求" in user_msg:
                return Response(json.dumps({
                    "text": "十年了，你还好吗？",
                    "voice_requirement": "温柔知性的女声",
                    "emotion": "忧伤",
                    "style": "温柔带着感慨",
                    "scene": "老友重逢"
                }, ensure_ascii=False))
            
            # 模拟音色匹配
            if "音色数据库" in user_msg:
                return Response(json.dumps({
                    "voice_id": "zh_female_vv_uranus_bigtts",
                    "voice_name": "Vivi 2.0",
                    "reason": "Vivi 2.0 声音知性自然，情感表达丰富，非常适合表达温柔又带着感慨的情绪",
                    "supports_instruction": True,
                    "supports_emotion": False
                }, ensure_ascii=False))
            
            # 模拟指令构建
            if "指令规则" in user_msg or "构建合适的语音指令" in user_msg:
                return Response(json.dumps({
                    "instruction": "[#用温柔知性、带着一丝忧伤和感慨的语气说]",
                    "context": "这是老友重逢的场景，说话者内心充满感慨和思念",
                    "technique": "使用复合情感指令，结合温柔+忧伤，并添加场景上下文增强情感表达"
                }, ensure_ascii=False))
            
            return Response("{}")
    
    # 创建 Agent
    agent = TTSMasterAgent(MockLLM())
    
    # 执行
    print("\n" + "="*80)
    print("TTS Agent 执行演示")
    print("="*80)
    
    result = agent.process(
        "用温柔知性的女声，带着一点忧伤的语气，合成这段话：十年了，你还好吗？"
    )
    
    print("\n" + "="*80)
    print("最终结果")
    print("="*80)
    print(f"Success: {result.success}")
    print(f"Audio Path: {result.audio_path}")
    print(f"Voice ID: {result.voice_id}")
    print(f"Text: {result.text}")
    if result.error:
        print(f"Error: {result.error}")
    
    return result


def demo_with_real_llm():
    """
    使用真实 LLM（需要配置 API Key）
    """
    try:
        from langchain_openai import ChatOpenAI
        
        llm = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0
        )
        
        agent = TTSMasterAgent(llm)
        
        result = agent.process(
            "用温柔知性的女声，带着一点忧伤的语气，合成这段话：十年了，你还好吗？"
        )
        
        return result
        
    except ImportError:
        print("需要安装 langchain-openai: pip install langchain-openai")
        return None


if __name__ == "__main__":
    # 演示执行流程（使用模拟 LLM）
    demo_with_mock_llm()
    
    # 如果有真实的 LLM API，取消下面的注释
    # demo_with_real_llm()
