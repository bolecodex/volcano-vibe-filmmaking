# -*- coding: utf-8 -*-
"""
豆包语音合成数据模型
"""

from dataclasses import dataclass, field
from typing import Optional, Literal
from enum import Enum


class AudioEncoding(str, Enum):
    """音频编码格式"""
    MP3 = "mp3"
    WAV = "wav"
    PCM = "pcm"
    OGG_OPUS = "ogg_opus"


class EmotionType(str, Enum):
    """情感类型"""
    # 中文音色情感
    HAPPY = "happy"
    SAD = "sad"
    ANGRY = "angry"
    SURPRISED = "surprised"
    FEAR = "fear"
    HATE = "hate"
    EXCITED = "excited"
    COLDNESS = "coldness"
    NEUTRAL = "neutral"
    DEPRESSED = "depressed"
    LOVEY_DOVEY = "lovey-dovey"
    SHY = "shy"
    COMFORT = "comfort"
    TENSION = "tension"
    TENDER = "tender"
    STORYTELLING = "storytelling"
    RADIO = "radio"
    MAGNETIC = "magnetic"
    ADVERTISING = "advertising"
    VOCAL_FRY = "vocal-fry"
    ASMR = "ASMR"
    NEWS = "news"
    ENTERTAINMENT = "entertainment"
    DIALECT = "dialect"
    # 英文音色情感
    CHAT = "chat"
    WARM = "warm"
    AFFECTIONATE = "affectionate"
    AUTHORITATIVE = "authoritative"


@dataclass
class TTSConfig:
    """
    TTS 配置
    
    Attributes:
        voice_type: 音色类型 (必填)，如 "zh_female_cancan_mars_bigtts"
        encoding: 音频编码格式，默认 mp3
        speed_ratio: 语速，范围 0.1-2.0，默认 1.0
        sample_rate: 采样率，可选 8000/16000/24000，默认 24000
        bitrate: 比特率 (仅 mp3 有效)，单位 kb/s，默认 160
        loudness_ratio: 音量，范围 0.5-2.0，默认 1.0
        emotion: 情感类型 (仅1.0多情感音色支持)
        enable_emotion: 是否启用情感，设置 emotion 时需设为 True
        emotion_scale: 情绪值，范围 1-5，默认 4
        model: 模型版本，传 "seed-tts-1.1" 可获得更好音质
        explicit_language: 明确语种，如 "zh-cn", "en" 等
        context_texts: 2.0情绪指令，如 ["请用悲伤的语气说话"]
        section_id: 2.0跨会话上下文引用 (WebSocket接口专用)
        api_version: 强制指定API版本 "1.0" | "2.0" | None(自动检测)
    """
    voice_type: str
    encoding: AudioEncoding = AudioEncoding.MP3
    speed_ratio: float = 1.0
    sample_rate: int = 24000
    bitrate: int = 160
    loudness_ratio: float = 1.0
    emotion: Optional[str] = None
    enable_emotion: bool = False
    emotion_scale: Optional[float] = None
    model: Optional[str] = None
    explicit_language: Optional[str] = None
    # === 豆包2.0专属字段 ===
    context_texts: Optional[list[str]] = None  # 2.0情绪指令
    section_id: Optional[str] = None           # 2.0跨会话上下文
    api_version: Optional[str] = None          # 强制指定版本
    
    def __post_init__(self):
        """参数验证"""
        # 速度验证
        if not 0.1 <= self.speed_ratio <= 2.0:
            raise ValueError(f"speed_ratio 必须在 0.1-2.0 之间，当前值: {self.speed_ratio}")
        
        # 音量验证
        if not 0.5 <= self.loudness_ratio <= 2.0:
            raise ValueError(f"loudness_ratio 必须在 0.5-2.0 之间，当前值: {self.loudness_ratio}")
        
        # 采样率验证
        if self.sample_rate not in (8000, 16000, 24000):
            raise ValueError(f"sample_rate 必须是 8000/16000/24000 之一，当前值: {self.sample_rate}")
        
        # 情绪值验证
        if self.emotion_scale is not None and not 1 <= self.emotion_scale <= 5:
            raise ValueError(f"emotion_scale 必须在 1-5 之间，当前值: {self.emotion_scale}")
        
        # 如果设置了 emotion，自动启用 enable_emotion
        if self.emotion:
            self.enable_emotion = True
    
    def to_audio_params(self) -> dict:
        """转换为 API 请求的 audio 参数"""
        params = {
            "voice_type": self.voice_type,
            "encoding": self.encoding.value if isinstance(self.encoding, AudioEncoding) else self.encoding,
            "speed_ratio": self.speed_ratio,
            "rate": self.sample_rate,
            "loudness_ratio": self.loudness_ratio,
        }
        
        # MP3 格式添加比特率
        if self.encoding == AudioEncoding.MP3:
            params["bitrate"] = self.bitrate
        
        # 情感设置
        if self.enable_emotion and self.emotion:
            params["enable_emotion"] = True
            params["emotion"] = self.emotion
            if self.emotion_scale:
                params["emotion_scale"] = self.emotion_scale
        
        # 语种设置
        if self.explicit_language:
            params["explicit_language"] = self.explicit_language
        
        return params


@dataclass
class TTSResult:
    """
    TTS 合成结果
    
    Attributes:
        success: 是否成功
        audio_data: 原始音频二进制数据 (成功时)
        audio_path: 保存的音频文件路径 (如果保存了)
        duration_ms: 音频时长 (毫秒)
        error_code: 错误码 (失败时)
        error_message: 错误信息 (失败时)
        request_id: 请求 ID
    """
    success: bool
    audio_data: Optional[bytes] = None
    audio_path: Optional[str] = None
    duration_ms: Optional[int] = None
    error_code: Optional[int] = None
    error_message: Optional[str] = None
    request_id: Optional[str] = None
    
    @classmethod
    def from_error(cls, code: int, message: str, request_id: str = None) -> "TTSResult":
        """创建错误结果"""
        return cls(
            success=False,
            error_code=code,
            error_message=message,
            request_id=request_id,
        )
    
    @classmethod
    def from_success(
        cls,
        audio_data: bytes,
        duration_ms: int = None,
        request_id: str = None,
        audio_path: str = None,
    ) -> "TTSResult":
        """创建成功结果"""
        return cls(
            success=True,
            audio_data=audio_data,
            duration_ms=duration_ms,
            request_id=request_id,
            audio_path=audio_path,
        )


# 常用音色预设
class VoicePresets:
    """常用音色预设"""
    
    # ========== 豆包 2.0 通用音色 ==========
    VIVI_2 = "zh_female_vv_uranus_bigtts"  # Vivi 2.0
    XIAOHE_2 = "zh_female_xiaohe_uranus_bigtts"  # 小何 2.0
    YUNZHOU_2 = "zh_male_m191_uranus_bigtts"  # 云舟 2.0
    XIAOTIAN_2 = "zh_male_taocheng_uranus_bigtts"  # 小天 2.0
    
    # ========== 豆包 1.0 通用音色 ==========
    VIVI = "zh_female_vv_mars_bigtts"  # Vivi
    CANCAN = "zh_female_cancan_mars_bigtts"  # 灿灿/Shiny
    SISI = "zh_female_shuangkuaisisi_moon_bigtts"  # 爽快思思/Skye
    XIAODONG = "zh_male_xudong_conversation_wvae_bigtts"  # 快乐小东
    
    # ========== 情感音色 ==========
    LENGKU_EMO = "zh_male_lengkugege_emo_v2_mars_bigtts"  # 冷酷哥哥（多情感）
    TIANXIN_EMO = "zh_female_tianxinxiaomei_emo_v2_mars_bigtts"  # 甜心小美（多情感）
    GAOLENG_EMO = "zh_female_gaolengyujie_emo_v2_mars_bigtts"  # 高冷御姐（多情感）
    
    # ========== 角色扮演音色 ==========
    KEAI_NV = "ICL_zh_female_keainvsheng_tob"  # 可爱女生
    SHUANGLANG = "ICL_zh_male_shuanglangshaonian_tob"  # 爽朗少年
    BADAO_ZONGCAI = "ICL_zh_male_badaozongcai_v1_tob"  # 霸道总裁
    
    # ========== 有声阅读音色 ==========
    RUYA_QINGNIAN = "zh_male_ruyaqingnian_mars_bigtts"  # 儒雅青年
    BAQI_QINGSHU = "zh_male_baqiqingshu_mars_bigtts"  # 霸气青叔
    WENROU_SHUNV = "zh_female_wenroushunv_mars_bigtts"  # 温柔淑女
    QINGCANG = "zh_male_qingcang_mars_bigtts"  # 擎苍
    
    # ========== 视频配音音色 ==========
    JITANG_MEIMEI = "zh_female_jitangmeimei_mars_bigtts"  # 鸡汤妹妹
    CIXI_JIESHUO = "zh_male_jieshuonansheng_mars_bigtts"  # 磁性解说男声
    XUANYI_JIESHUO = "zh_male_changtianyi_mars_bigtts"  # 悬疑解说
    
    # ========== 英文音色 ==========
    LAUREN = "en_female_lauren_moon_bigtts"  # Lauren (美式)
    ADAM = "en_male_adam_mars_bigtts"  # Adam (美式)
    EMILY = "en_female_emily_mars_bigtts"  # Emily (英式)


# ============================================================================
# 工具函数
# ============================================================================

def detect_voice_version(voice_type: str) -> str:
    """
    根据音色ID自动检测API版本
    
    Args:
        voice_type: 音色ID
        
    Returns:
        "1.0" 或 "2.0"
        
    规则:
        - 含 uranus: 豆包2.0音色
        - saturn_ 前缀: 2.0 角色扮演音色
        - 含 _saturn_bigtts: 2.0 音色
        - 其他: 豆包1.0音色
    """
    voice_lower = (voice_type or "").lower()
    if "uranus" in voice_lower:
        return "2.0"
    if voice_lower.startswith("saturn_"):
        return "2.0"
    if "_saturn_bigtts" in voice_lower:
        return "2.0"
    return "1.0"


def get_resource_id(version: str, is_clone: bool = False) -> str:
    """
    根据版本获取对应的 Resource ID
    
    Args:
        version: API版本 "1.0" 或 "2.0"
        is_clone: 是否为声音复刻
        
    Returns:
        对应的 Resource ID
    """
    if is_clone:
        return "seed-icl-2.0" if version == "2.0" else "seed-icl-1.0"
    else:
        return "seed-tts-2.0" if version == "2.0" else "seed-tts-1.0"


def get_resource_id_for_voice(voice_type: str) -> str:
    """
    根据音色 ID 自动选择正确的资源 ID

    规则:
        - ICL_ 前缀: seed-icl-1.0
        - 含 uranus / saturn 前缀 / _saturn_bigtts: seed-tts-2.0
        - 其他: seed-tts-1.0
    """
    voice_lower = (voice_type or "").lower()

    if voice_lower.startswith("icl_"):
        return "seed-icl-1.0"
    if "uranus" in voice_lower:
        return "seed-tts-2.0"
    if voice_lower.startswith("saturn_"):
        return "seed-tts-2.0"
    if "_saturn_bigtts" in voice_lower:
        return "seed-tts-2.0"
    return "seed-tts-1.0"
