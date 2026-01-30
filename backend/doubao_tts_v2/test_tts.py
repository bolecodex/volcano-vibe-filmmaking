#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
豆包 TTS 测试脚本

测试语音合成功能是否正常工作。
"""

import sys
import logging
from pathlib import Path

# 添加项目根目录到 path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from backend.doubao_tts_v2 import DoubaoTTSService, TTSConfig
from backend.doubao_tts_v2.models import VoicePresets, AudioEncoding

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)


def test_basic_synthesis():
    """测试基本的语音合成功能"""
    print("\n" + "=" * 60)
    print("测试: 基本语音合成")
    print("=" * 60)
    
    # 创建服务实例 (使用 config.py 中的硬编码凭据)
    tts = DoubaoTTSService()
    
    # 检查凭据
    if not tts.app_id:
        print("❌ 错误: 未设置 APP ID")
        print("   请在 backend/doubao_tts_v2/config.py 中设置 DOUBAO_TTS_APP_ID")
        return False
    
    if not tts.access_token:
        print("❌ 错误: 未设置 Access Token")
        return False
    
    print(f"[v] APP ID: {tts.app_id[:8]}...")
    print(f"[v] Access Token: {tts.access_token[:8]}...")
    
    # 配置音色 - 使用灿灿
    config = TTSConfig(
        voice_type=VoicePresets.CANCAN,
        encoding=AudioEncoding.MP3,
        speed_ratio=1.0,
    )
    
    # 要合成的文本
    text = "你好，这是豆包语音合成测试。如果你能听到这段话，说明配置正确。"
    
    print(f"\n[LOG] 测试文本: {text}")
    print(f"🎤 音色: {config.voice_type}")
    print(f"🔊 格式: {config.encoding.value}")
    
    # 合成
    print("\n⏳ 正在合成...")
    result = tts.synthesize(text, config)
    
    if result.success:
        print(f"\n[OK] 合成成功!")
        print(f"   - 音频大小: {len(result.audio_data):,} bytes")
        print(f"   - 音频时长: {result.duration_ms} ms")
        print(f"   - 请求 ID: {result.request_id}")
        
        # 保存到文件
        output_dir = Path(__file__).parent / "output"
        output_dir.mkdir(exist_ok=True)
        output_path = output_dir / "test_output.mp3"
        
        with open(output_path, "wb") as f:
            f.write(result.audio_data)
        
        print(f"\n[SAVE] 音频已保存到: {output_path}")
        return True
    else:
        print(f"\n❌ 合成失败!")
        print(f"   - 错误码: {result.error_code}")
        print(f"   - 错误信息: {result.error_message}")
        
        # 常见错误提示
        if result.error_code == 3050:
            print("\n[TIP] 提示: 音色不存在，请检查 voice_type 是否正确")
        elif "authenticate" in str(result.error_message).lower():
            print("\n[TIP] 提示: 认证失败，请检查 APP ID 和 Access Token 是否正确")
        elif "quota" in str(result.error_message).lower():
            print("\n[TIP] 提示: 配额不足，可能需要开通正式版或检查并发限制")
        
        return False


def test_different_voices():
    """测试不同音色"""
    print("\n" + "=" * 60)
    print("测试: 多种音色")
    print("=" * 60)
    
    tts = DoubaoTTSService()
    
    if not tts.app_id:
        print("❌ 跳过: 未设置 APP ID")
        return
    
    voices = [
        (VoicePresets.CANCAN, "灿灿 (知性女声)"),
        (VoicePresets.RUYA_QINGNIAN, "儒雅青年 (男声)"),
        (VoicePresets.SISI, "爽快思思 (活泼女声)"),
    ]
    
    text = "春眠不觉晓，处处闻啼鸟。"
    
    for voice_type, name in voices:
        config = TTSConfig(voice_type=voice_type)
        result = tts.synthesize(text, config)
        
        if result.success:
            print(f"[v] {name}: 成功, 时长 {result.duration_ms}ms")
        else:
            print(f"✗ {name}: 失败 - {result.error_message}")


def main():
    print("=" * 60)
    print("豆包语音合成 (Doubao TTS) 测试")
    print("=" * 60)
    
    # 运行基础测试
    success = test_basic_synthesis()
    
    if success:
        # 如果基础测试通过，运行更多测试
        test_different_voices()
    
    print("\n" + "=" * 60)
    print("测试完成!")
    print("=" * 60)


if __name__ == "__main__":
    main()
