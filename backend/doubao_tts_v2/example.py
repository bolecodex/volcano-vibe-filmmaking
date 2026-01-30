# -*- coding: utf-8 -*-
"""
豆包语音合成使用示例

运行前请设置环境变量:
    export DOUBAO_TTS_APP_ID="your_app_id"
    export DOUBAO_TTS_ACCESS_TOKEN="your_access_token"

或者在代码中直接传入。
"""

import os
import asyncio
from pathlib import Path

# 添加项目根目录到 path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from backend.doubao_tts_v2 import DoubaoTTSService, TTSConfig, TTSResult
from backend.doubao_tts_v2.models import AudioEncoding, VoicePresets
from backend.doubao_tts_v2.service import quick_synthesize


def example_basic():
    """基础用法示例"""
    print("\n" + "=" * 50)
    print("示例 1: 基础用法")
    print("=" * 50)
    
    # 创建服务实例
    tts = DoubaoTTSService(
        app_id=os.getenv("DOUBAO_TTS_APP_ID"),
        access_token=os.getenv("DOUBAO_TTS_ACCESS_TOKEN"),
    )
    
    # 配置音色 - 使用灿灿音色
    config = TTSConfig(
        voice_type=VoicePresets.CANCAN,  # 灿灿 - 知性女声
    )
    
    # 合成语音
    text = "你好，我是豆包语音助手，很高兴认识你！"
    result = tts.synthesize(text, config)
    
    if result.success:
        print(f"[v] 合成成功！")
        print(f"  - 音频大小: {len(result.audio_data)} bytes")
        print(f"  - 音频时长: {result.duration_ms} ms")
        print(f"  - 请求 ID: {result.request_id}")
    else:
        print(f"✗ 合成失败: {result.error_message}")


def example_save_to_file():
    """保存到文件示例"""
    print("\n" + "=" * 50)
    print("示例 2: 保存到文件")
    print("=" * 50)
    
    tts = DoubaoTTSService()
    
    # 使用 MP3 格式
    config = TTSConfig(
        voice_type=VoicePresets.RUYA_QINGNIAN,  # 儒雅青年 - 适合有声阅读
        encoding=AudioEncoding.MP3,
        speed_ratio=1.0,
    )
    
    text = "春风又绿江南岸，明月何时照我还。"
    
    # 保存到指定目录
    result = tts.synthesize_to_file(
        text,
        config,
        output_dir="./output",
        filename="poem_example",
    )
    
    if result.success:
        print(f"[v] 音频已保存到: {result.audio_path}")
    else:
        print(f"✗ 合成失败: {result.error_message}")


def example_with_emotion():
    """情感音色示例"""
    print("\n" + "=" * 50)
    print("示例 3: 情感音色")
    print("=" * 50)
    
    tts = DoubaoTTSService()
    
    # 使用多情感音色 - 高冷御姐
    config = TTSConfig(
        voice_type=VoicePresets.GAOLENG_EMO,
        emotion="angry",  # 设置情感为生气
        emotion_scale=4,  # 情绪强度 1-5
    )
    
    text = "你怎么又迟到了！这已经是第三次了！"
    result = tts.synthesize(text, config)
    
    if result.success:
        print(f"[v] 合成成功！时长: {result.duration_ms}ms")
    else:
        print(f"✗ 合成失败: {result.error_message}")


def example_quick_synthesize():
    """快捷函数示例"""
    print("\n" + "=" * 50)
    print("示例 4: 快捷函数")
    print("=" * 50)
    
    result = quick_synthesize(
        text="这是一个快速合成的示例。",
        voice_type=VoicePresets.SISI,  # 爽快思思
        output_path="./output/quick_example.mp3",
        speed_ratio=1.2,  # 稍快一点
    )
    
    if result.success:
        print(f"[v] 音频已保存到: {result.audio_path}")
    else:
        print(f"✗ 合成失败: {result.error_message}")


async def example_async():
    """异步合成示例"""
    print("\n" + "=" * 50)
    print("示例 5: 异步合成")
    print("=" * 50)
    
    tts = DoubaoTTSService()
    
    # 并行合成多段文本
    texts = [
        "第一章开始了。",
        "主角走进了森林。",
        "远处传来了奇怪的声音。",
    ]
    
    configs = [
        TTSConfig(voice_type=VoicePresets.XUANYI_JIESHUO),  # 悬疑解说
    ] * 3
    
    # 并行执行
    tasks = [
        tts.synthesize_async(text, config)
        for text, config in zip(texts, configs)
    ]
    
    results = await asyncio.gather(*tasks)
    
    for i, result in enumerate(results):
        if result.success:
            print(f"[v] 第 {i+1} 段合成成功, 时长: {result.duration_ms}ms")
        else:
            print(f"✗ 第 {i+1} 段合成失败: {result.error_message}")


def example_different_voices():
    """不同音色对比示例"""
    print("\n" + "=" * 50)
    print("示例 6: 不同音色对比")
    print("=" * 50)
    
    tts = DoubaoTTSService()
    
    voices = [
        (VoicePresets.VIVI_2, "Vivi 2.0 (通用)"),
        (VoicePresets.CANCAN, "灿灿 (知性)"),
        (VoicePresets.BAQI_QINGSHU, "霸气青叔 (有声阅读)"),
        (VoicePresets.CIXI_JIESHUO, "磁性解说 (视频配音)"),
    ]
    
    text = "人生若只如初见，何事秋风悲画扇。"
    
    for voice_type, name in voices:
        config = TTSConfig(voice_type=voice_type)
        result = tts.synthesize(text, config)
        
        status = "[v]" if result.success else "✗"
        info = f"时长: {result.duration_ms}ms" if result.success else result.error_message
        print(f"{status} {name}: {info}")


def example_long_text():
    """长文本分段合成示例"""
    print("\n" + "=" * 50)
    print("示例 7: 长文本分段合成")
    print("=" * 50)
    
    tts = DoubaoTTSService()
    config = TTSConfig(voice_type=VoicePresets.WENROU_SHUNV)
    
    # 长文本 (超过 300 字符时建议分段)
    long_text = """
    从前有座山，山里有座庙，庙里有个老和尚和一个小和尚。
    有一天，老和尚对小和尚说："我给你讲个故事吧。"
    小和尚说："好啊，师父请讲。"
    老和尚说："从前有座山，山里有座庙……"
    """
    
    # 按句子分段
    sentences = [s.strip() for s in long_text.replace("\n", "").split("。") if s.strip()]
    
    all_audio = []
    total_duration = 0
    
    for i, sentence in enumerate(sentences):
        result = tts.synthesize(sentence + "。", config)
        if result.success:
            all_audio.append(result.audio_data)
            total_duration += result.duration_ms or 0
            print(f"[v] 第 {i+1} 句合成成功")
        else:
            print(f"✗ 第 {i+1} 句合成失败: {result.error_message}")
    
    print(f"\n总共 {len(sentences)} 句，总时长约 {total_duration}ms")


def main():
    """运行所有示例"""
    print("豆包语音合成 (Doubao TTS) 示例")
    print("=" * 50)
    
    # 检查环境变量
    if not os.getenv("DOUBAO_TTS_APP_ID"):
        print("[WARN]️  未设置 DOUBAO_TTS_APP_ID 环境变量")
        print("   请设置后再运行示例:")
        print("   export DOUBAO_TTS_APP_ID='your_app_id'")
        print("   export DOUBAO_TTS_ACCESS_TOKEN='your_access_token'")
        return
    
    # 运行示例
    example_basic()
    example_save_to_file()
    example_with_emotion()
    example_quick_synthesize()
    asyncio.run(example_async())
    example_different_voices()
    example_long_text()
    
    print("\n" + "=" * 50)
    print("所有示例运行完成！")
    print("=" * 50)


if __name__ == "__main__":
    main()
