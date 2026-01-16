# -*- coding: utf-8 -*-
"""
🎤 TTS Agent 工具包

提供 LangChain Tool 格式的 TTS 工具，用于语音预览、合成和音频处理
"""

import os
import json
import uuid
import tempfile
from pathlib import Path
from typing import Optional, List, Dict, Any

# 禁用 LangSmith 追踪
os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")
os.environ.setdefault("LANGSMITH_TRACING", "false")

try:
    from langchain_core.tools import tool
except ImportError:
    def tool(func=None, **_kwargs):
        def decorator(f):
            return f
        return decorator if func is None else decorator(func)

# 加载环境变量
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


# ============================================================================
# 配置
# ============================================================================

# 默认输出目录
DEFAULT_OUTPUT_DIR = os.path.join(tempfile.gettempdir(), "tts_agent_output")
os.makedirs(DEFAULT_OUTPUT_DIR, exist_ok=True)


# ============================================================================
# TTS 服务导入
# ============================================================================

def _get_resource_id(voice_id: str) -> str:
    """
    根据音色 ID 自动选择正确的资源 ID
    
    资源 ID 映射规则（根据豆包文档）:
    - seed-tts-2.0: 
        - 2.0 通用音色（含 uranus）
        - saturn_ 前缀的角色扮演音色
        - _saturn_bigtts 后缀的音色
    - seed-icl-1.0: 声音复刻音色（以 ICL_ 开头）
    - seed-tts-1.0: 1.0 音色、多情感音色（含 _emo_）
    """
    voice_lower = voice_id.lower()
    
    # ICL 声音复刻（以 ICL_ 开头，注意大小写）
    # 例如: ICL_zh_female_chunzhenshaonv_e588402fb8ad_tob
    if voice_lower.startswith("icl_"):
        return "seed-icl-1.0"
    
    # 2.0 通用音色（含 uranus 关键字）
    # 例如: zh_female_vv_uranus_bigtts, zh_male_m191_uranus_bigtts
    if "uranus" in voice_lower:
        return "seed-tts-2.0"
    
    # saturn_ 前缀的角色扮演音色使用 2.0 模型
    # 例如: saturn_zh_female_keainvsheng_tob, saturn_zh_male_shuanglangshaonian_tob
    if voice_lower.startswith("saturn_"):
        return "seed-tts-2.0"
    
    # _saturn_bigtts 后缀的音色使用 2.0 模型
    # 例如: zh_female_xueayi_saturn_bigtts, zh_male_dayi_saturn_bigtts
    if "_saturn_bigtts" in voice_lower:
        return "seed-tts-2.0"
    
    # 多情感音色（含 _emo_）使用 1.0 模型
    # 例如: zh_female_gaolengyujie_emo_v2_mars_bigtts
    # 注意：多情感音色虽然有 _bigtts 后缀，但需要使用 1.0 模型
    
    # 默认使用 1.0
    return "seed-tts-1.0"


def _get_tts_service(voice_id: str = None):
    """
    延迟导入 TTS 服务，避免循环导入
    
    Args:
        voice_id: 音色 ID，用于自动选择资源 ID
    """
    from backend.doubao_tts_v2.service import DoubaoTTSService
    from backend.doubao_tts_v2.models import TTSConfig
    
    resource_id = _get_resource_id(voice_id) if voice_id else "seed-tts-1.0"
    return DoubaoTTSService(resource_id=resource_id), TTSConfig


# ============================================================================
# 预览工具
# ============================================================================

@tool
def tts_preview(
    text: str,
    voice_id: str,
    output_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """
    TTS 试听工具 - 生成单句语音试听音频
    
    用于在音色匹配阶段为角色生成试听音频，验证音色效果。
    
    Args:
        text: 要合成的文本（可包含 [#指令] 格式的语音指令）
              例如: "[#用温柔的语气说]你好，很高兴认识你。"
        voice_id: 音色ID，如 "zh_female_vv_uranus_bigtts"
        output_dir: 输出目录，默认使用临时目录
    
    Returns:
        包含以下字段的字典：
        - success: 是否成功
        - audio_path: 音频文件路径
        - duration_ms: 音频时长（毫秒）
        - error: 错误信息（失败时）
    
    Example:
        >>> tts_preview("[#用温柔的语气说]你好，很高兴认识你。", "zh_female_vv_uranus_bigtts")
    
    Note:
        情绪控制请直接使用 [#指令] 格式放在 text 前面
    """
    try:
        service, TTSConfig = _get_tts_service(voice_id)
        
        # 创建配置
        config = TTSConfig(voice_type=voice_id)
        
        # 确定输出目录
        out_dir = output_dir or DEFAULT_OUTPUT_DIR
        os.makedirs(out_dir, exist_ok=True)
        
        # 生成唯一文件名
        filename = f"preview_{uuid.uuid4().hex[:8]}.mp3"
        output_path = os.path.join(out_dir, filename)
        
        # 合成音频
        result = service.synthesize(text=text, config=config, output_path=output_path)
        
        if result.success:
            return {
                "success": True,
                "audio_path": result.audio_path or output_path,
                "duration_ms": result.duration_ms,
            }
        else:
            return {
                "success": False,
                "error": result.error_message or "合成失败",
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
        }


# ============================================================================
# 合成工具
# ============================================================================

@tool
def tts_synthesize(
    text: str,
    voice_id: str,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    TTS 合成工具 - 合成单句语音音频
    
    用于批量合成阶段，为每一句对话生成完整的语音文件。
    
    Args:
        text: 要合成的文本（可包含 [#指令] 格式的语音指令）
              例如: "[#用悲伤的语气说]我真的很难过。"
        voice_id: 音色ID
        output_path: 输出文件路径，如果不指定则自动生成
    
    Returns:
        包含以下字段的字典：
        - success: 是否成功
        - audio_path: 音频文件路径
        - duration_ms: 音频时长（毫秒）
        - error: 错误信息（失败时）
    
    Example:
        >>> tts_synthesize("[#用悲伤的语气说]我真的很难过。", "zh_female_vv_uranus_bigtts")
    
    Note:
        情绪控制请直接使用 [#指令] 格式放在 text 前面，无需额外的 context 参数
    """
    try:
        service, TTSConfig = _get_tts_service(voice_id)
        
        config = TTSConfig(voice_type=voice_id)
        
        # 确定输出路径
        if not output_path:
            os.makedirs(DEFAULT_OUTPUT_DIR, exist_ok=True)
            filename = f"synth_{uuid.uuid4().hex[:8]}.mp3"
            output_path = os.path.join(DEFAULT_OUTPUT_DIR, filename)
        
        # 不再传递 context_texts，[#指令] 格式已足够控制情绪
        result = service.synthesize(
            text=text,
            config=config,
            output_path=output_path,
        )
        
        if result.success:
            return {
                "success": True,
                "audio_path": result.audio_path or output_path,
                "duration_ms": result.duration_ms,
            }
        else:
            return {
                "success": False,
                "error": result.error_message or "合成失败",
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
        }


@tool
def tts_synthesize_batch(
    items: List[Dict[str, Any]],
    output_dir: Optional[str] = None,
    context_window: int = 3,
) -> Dict[str, Any]:
    """
    TTS 批量合成工具 - 批量合成多句语音音频
    
    一次性合成多个对话条目的音频，适用于批量合成阶段。
    自动提取最近 N 条对话作为上下文，帮助 TTS 理解对话连贯性。
    
    Args:
        items: 合成项列表，每项包含：
            - text: 要合成的文本
            - voice_id: 音色ID
            - character: 角色名（用于构建上下文）
            - instruction: 语音指令（可选）
            - filename: 输出文件名（可选）
        output_dir: 输出目录
        context_window: 上下文窗口大小，自动提取最近 N 条对话（默认 3）
    
    Returns:
        包含以下字段的字典：
        - success: 是否全部成功
        - results: 每个项目的合成结果列表
        - total: 总数
        - succeeded: 成功数
        - failed: 失败数
    
    Example:
        >>> items = [
        ...     {"text": "请介绍一下自己。", "voice_id": "zh_male_m191_uranus_bigtts", "character": "面试官", "instruction": "[#正式语气]"},
        ...     {"text": "好的，我叫...", "voice_id": "zh_female_vv_uranus_bigtts", "character": "应聘者", "instruction": "[#紧张语气]"},
        ... ]
        >>> tts_synthesize_batch(items)
    """
    try:
        from backend.doubao_tts_v2.service import DoubaoTTSService
        from backend.doubao_tts_v2.models import TTSConfig
        
        out_dir = output_dir or DEFAULT_OUTPUT_DIR
        os.makedirs(out_dir, exist_ok=True)
        
        results = []
        succeeded = 0
        failed = 0
        
        # 缓存不同资源 ID 的服务实例
        service_cache = {}
        
        def _normalize_instruction(instruction: str) -> str:
            """
            标准化语音指令为 [#指令] 格式
            
            符合豆包文档格式：[#用xxx的语气说]
            """
            instruction = instruction.strip()
            if not instruction:
                return ""
            
            # 移除可能存在的错误格式前后缀
            # 先清理，再统一添加
            clean = instruction
            
            # 移除开头的 [# 或 [ 
            if clean.startswith("[#"):
                clean = clean[2:]
            elif clean.startswith("["):
                clean = clean[1:]
            
            # 移除结尾的 ]
            if clean.endswith("]"):
                clean = clean[:-1]
            
            clean = clean.strip()
            if not clean:
                return ""
            
            # 统一添加 [#...] 格式
            return f"[#{clean}]"
        
        def _build_context(
            instruction: str,
        ) -> Optional[list]:
            """
            构建 context_texts 参数
            
            根据豆包 API 文档，context_texts 应该是**指令性语句**，例如：
            - "你可以用特别特别痛心的语气说话吗?"
            - "你能用骄傲的语气来说话吗？"
            
            我们将 instruction 字段转换为 context_texts 格式。
            
            注意：
            - [#指令] 格式放在 text 中会被当作内容念出来！
            - 必须使用 context_texts 参数来传递情绪控制
            """
            if not instruction:
                return None
            
            # 清理 instruction，去掉 [# 和 ] 等符号
            clean = instruction.strip()
            clean = clean.lstrip('[').lstrip('#').lstrip('＃')
            clean = clean.rstrip(']')
            clean = clean.strip()
            
            if not clean:
                return None
            
            # 转换为指令式语句格式（API 文档推荐的格式）
            # 例如: "用正式专业的语气说" -> "请用正式专业的语气说话"
            if not clean.endswith('话') and not clean.endswith('?') and not clean.endswith('？'):
                clean = clean.rstrip('说')  # 去掉结尾的"说"
                clean = f"请{clean}说话"
            
            return [clean]

        for i, item in enumerate(items):
            text = item.get("text", "")
            instruction = item.get("instruction", "")
            voice_id = item.get("voice_id", "")
            original_context = item.get("context", "")  # 🆕 获取原始上下文
            filename = item.get("filename", f"dialogue_{i+1:03d}.mp3")
            output_path = os.path.join(out_dir, filename)
            
            if not text or not voice_id:
                results.append({
                    "index": i,
                    "success": False,
                    "error": "缺少必要参数 text 或 voice_id",
                })
                failed += 1
                continue
            
            # 合成文本就是原始文本（不再把指令放在前面）
            # 指令通过 context_texts 参数传递
            final_text = text

            # 根据音色获取或创建服务
            resource_id = _get_resource_id(voice_id)
            if resource_id not in service_cache:
                service_cache[resource_id] = DoubaoTTSService(resource_id=resource_id)
            service = service_cache[resource_id]
            
            config = TTSConfig(voice_type=voice_id)
            
            # 构建 context_texts：将 instruction 转换为情绪控制指令
            context_texts = _build_context(instruction)
            
            result = service.synthesize(
                text=final_text,
                config=config,
                output_path=output_path,
                context_texts=context_texts,
            )
            
            if result.success:
                results.append({
                    "index": i,
                    "success": True,
                    "audio_path": result.audio_path or output_path,
                    "duration_ms": result.duration_ms,
                })
                succeeded += 1
            else:
                results.append({
                    "index": i,
                    "success": False,
                    "error": result.error_message or "合成失败",
                })
                failed += 1
        
        return {
            "success": failed == 0,
            "results": results,
            "total": len(items),
            "succeeded": succeeded,
            "failed": failed,
            "output_dir": out_dir,
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "total": len(items),
            "succeeded": 0,
            "failed": len(items),
        }


# ============================================================================
# 音频处理工具
# ============================================================================

@tool
def audio_merge(
    audio_paths: List[str],
    output_path: str,
    gap_ms: int = 500,
) -> Dict[str, Any]:
    """
    音频合并工具 - 将多个音频文件合并为一个
    
    将多个单独的音频片段按顺序合并，可以在片段之间添加间隔。
    
    Args:
        audio_paths: 要合并的音频文件路径列表（按顺序）
        output_path: 合并后的输出文件路径
        gap_ms: 片段之间的间隔时长（毫秒），默认 500ms
    
    Returns:
        包含以下字段的字典：
        - success: 是否成功
        - merged_audio_path: 合并后的音频文件路径
        - total_duration_ms: 总时长（毫秒）
        - error: 错误信息（失败时）
    
    Example:
        >>> audio_merge(["a.mp3", "b.mp3", "c.mp3"], "merged.mp3")
    """
    try:
        from pydub import AudioSegment
        
        if not audio_paths:
            return {
                "success": False,
                "error": "音频路径列表为空",
            }
        
        # 检查文件是否存在
        for path in audio_paths:
            if not os.path.exists(path):
                return {
                    "success": False,
                    "error": f"音频文件不存在: {path}",
                }
        
        # 加载第一个音频
        merged = AudioSegment.from_file(audio_paths[0])
        
        # 创建间隔静音
        gap = AudioSegment.silent(duration=gap_ms)
        
        # 依次合并其他音频
        for path in audio_paths[1:]:
            audio = AudioSegment.from_file(path)
            merged = merged + gap + audio
        
        # 确保输出目录存在
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        
        # 导出合并后的音频
        merged.export(output_path, format="mp3")
        
        return {
            "success": True,
            "merged_audio_path": output_path,
            "total_duration_ms": len(merged),
        }
    except ImportError:
        return {
            "success": False,
            "error": "需要安装 pydub 库：pip install pydub",
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
        }


# ============================================================================
# 音色查询工具
# ============================================================================

@tool
def get_voice_list(
    gender: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 20,
) -> Dict[str, Any]:
    """
    获取可用音色列表
    
    查询豆包 TTS 可用的音色列表，支持按性别和类别过滤。
    
    Args:
        gender: 性别过滤，"male" 或 "female"
        category: 类别过滤，如 "2.0通用", "多情感", "角色扮演" 等
        limit: 返回的最大数量
    
    Returns:
        包含以下字段的字典：
        - success: 是否成功
        - voices: 音色列表
        - total: 总数
    """
    # 常用音色精简列表（基于音色数据库）
    voices = [
        # 2.0 通用女声
        {"voice_id": "zh_female_vv_uranus_bigtts", "name": "Vivi 2.0", "gender": "female", "category": "2.0通用", "desc": "年轻女性，清晰自然，情感丰富"},
        {"voice_id": "zh_female_xiaohe_uranus_bigtts", "name": "小何 2.0", "gender": "female", "category": "2.0通用", "desc": "温柔亲切，自然流畅"},
        # 2.0 通用男声
        {"voice_id": "zh_male_m191_uranus_bigtts", "name": "云舟 2.0", "gender": "male", "category": "2.0通用", "desc": "成熟男性，磁性低沉"},
        {"voice_id": "zh_male_taocheng_uranus_bigtts", "name": "小天 2.0", "gender": "male", "category": "2.0通用", "desc": "年轻男性，阳光清朗"},
        # 多情感女声
        {"voice_id": "zh_female_gaolengyujie_emo_v2_mars_bigtts", "name": "高冷御姐", "gender": "female", "category": "多情感", "desc": "冷艳高傲，御姐气质"},
        {"voice_id": "zh_female_tianxinxiaomei_emo_v2_mars_bigtts", "name": "甜心小美", "gender": "female", "category": "多情感", "desc": "甜美可爱，少女感"},
        {"voice_id": "zh_female_roumeinvyou_emo_v2_mars_bigtts", "name": "柔美女友", "gender": "female", "category": "多情感", "desc": "温柔体贴，柔情似水"},
        # 多情感男声
        {"voice_id": "zh_male_lengkugege_emo_v2_mars_bigtts", "name": "冷酷哥哥", "gender": "male", "category": "多情感", "desc": "冷酷帅气，霸道"},
        {"voice_id": "zh_male_aojiaobazong_emo_v2_mars_bigtts", "name": "傲娇霸总", "gender": "male", "category": "多情感", "desc": "傲娇霸气，总裁气质"},
        {"voice_id": "zh_male_junlangnanyou_emo_v2_mars_bigtts", "name": "俊朗男友", "gender": "male", "category": "多情感", "desc": "阳光俊朗，暖男"},
        # 角色扮演
        {"voice_id": "saturn_zh_female_keainvsheng_tob", "name": "可爱女生", "gender": "female", "category": "角色扮演", "desc": "可爱甜美，少女感"},
        {"voice_id": "saturn_zh_male_shuanglangshaonian_tob", "name": "爽朗少年", "gender": "male", "category": "角色扮演", "desc": "阳光爽朗，青春活力"},
        {"voice_id": "ICL_zh_male_badaozongcai_v1_tob", "name": "霸道总裁", "gender": "male", "category": "角色扮演", "desc": "霸道专横，总裁气场"},
        # 视频配音
        {"voice_id": "zh_male_changtianyi_mars_bigtts", "name": "悬疑解说", "gender": "male", "category": "视频配音", "desc": "神秘悬疑，引人入胜"},
        {"voice_id": "zh_female_jitangmeimei_mars_bigtts", "name": "鸡汤妹妹", "gender": "female", "category": "视频配音", "desc": "温暖治愈，鸡汤感"},
    ]
    
    # 过滤
    result = voices
    if gender:
        result = [v for v in result if v["gender"] == gender]
    if category:
        result = [v for v in result if v["category"] == category]
    
    return {
        "success": True,
        "voices": result[:limit],
        "total": len(result),
    }


# ============================================================================
# 工具集合
# ============================================================================

# 预览工具集
PREVIEW_TOOLS = [
    tts_preview,
    get_voice_list,
]

# 合成工具集
SYNTHESIS_TOOLS = [
    tts_synthesize,
    tts_synthesize_batch,
    audio_merge,
]

# 所有工具
TTS_TOOLS = PREVIEW_TOOLS + SYNTHESIS_TOOLS
