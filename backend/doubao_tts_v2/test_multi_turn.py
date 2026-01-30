# -*- coding: utf-8 -*-
"""
多轮对话TTS测试脚本

测试场景：
1. 有上下文关联 + 情绪：使用 MultiTurnTTSSession，自动维护session_id链
2. 无上下文关联 + 情绪：每句独立合成，不引用上文
"""

import os
import logging
from pathlib import Path

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

# 导入TTS模块
from backend.doubao_tts_v2 import (
    DoubaoTTSService,
    MultiTurnTTSSession,
    TTSConfig,
    detect_voice_version,
)


# 测试对话数据
DIALOGUE_DATA = [
    {
        "role": "女主",
        "text": "今天是我的生日，可是你又忘了。",
        "voice_type": "zh_female_xiaohe_uranus_bigtts",  # 2.0音色
        "emotion_instruction": "请用悲伤失望、心如刀绞的语气说话",
    },
    {
        "role": "男主",
        "text": "对不起，我真的不是故意的，最近工作太忙了。",
        "voice_type": "zh_male_m191_uranus_bigtts",  # 2.0音色
        "emotion_instruction": "请用愧疚道歉、着急解释的语气说话",
    },
    {
        "role": "女主",
        "text": "你每年都这么说，我真的累了。",
        "voice_type": "zh_female_xiaohe_uranus_bigtts",
        "emotion_instruction": "请用委屈哽咽、带着哭腔的语气说话",
    },
    {
        "role": "男主",
        "text": "小晴，我保证以后不会了，我现在就带你去吃你最爱的蛋糕。",
        "voice_type": "zh_male_m191_uranus_bigtts",
        "emotion_instruction": "请用诚恳认错、带着心疼的语气说话",
    },
]


def merge_audio_files(audio_files: list, output_path: str) -> bool:
    """
    合并多个音频文件（简单拼接，需要相同格式）
    """
    try:
        with open(output_path, 'wb') as outfile:
            for audio_file in audio_files:
                if os.path.exists(audio_file):
                    with open(audio_file, 'rb') as infile:
                        outfile.write(infile.read())
        return True
    except Exception as e:
        logger.error(f"合并音频失败: {e}")
        return False


def test_with_context():
    """
    测试1：有上下文关联 + 情绪
    使用 MultiTurnTTSSession 自动维护session_id链
    """
    print("\n" + "=" * 60)
    print("🎭 测试1：有上下文关联 + 情绪")
    print("=" * 60)
    
    # 创建输出目录
    output_dir = Path("backend/doubao_tts_v2/output/test_with_context")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 创建服务和会话
    tts = DoubaoTTSService()
    session = MultiTurnTTSSession(tts, output_dir=str(output_dir))
    
    audio_files = []
    
    for i, item in enumerate(DIALOGUE_DATA, 1):
        print(f"\n[{i}/{len(DIALOGUE_DATA)}] {item['role']}: {item['text'][:30]}...")
        
        result = session.synthesize(
            text=item["text"],
            voice_type=item["voice_type"],
            emotion_instruction=item["emotion_instruction"],
            output_filename=f"turn_{i:02d}_{item['role']}.mp3",
        )
        
        if result.success:
            print(f"  [OK] 成功: {result.audio_path}")
            audio_files.append(result.audio_path)
        else:
            print(f"  ❌ 失败: {result.error_message}")
    
    # 显示会话摘要
    print(f"\n[CHART] 会话摘要: {session.get_summary()}")
    print(f"[CHART] 上下文链深度: {session.v2_context_depth}")
    
    # 合并音频
    if audio_files:
        merged_path = str(output_dir / "merged_with_context.mp3")
        if merge_audio_files(audio_files, merged_path):
            print(f"\n🎵 合并音频: {merged_path}")
    
    return audio_files


def test_without_context():
    """
    测试2：无上下文关联 + 情绪
    每句独立合成，不使用session_id引用
    """
    print("\n" + "=" * 60)
    print("🎭 测试2：无上下文关联 + 仅情绪")
    print("=" * 60)
    
    # 创建输出目录
    output_dir = Path("backend/doubao_tts_v2/output/test_without_context")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 创建服务（不使用 MultiTurnTTSSession）
    tts = DoubaoTTSService()
    
    audio_files = []
    
    for i, item in enumerate(DIALOGUE_DATA, 1):
        print(f"\n[{i}/{len(DIALOGUE_DATA)}] {item['role']}: {item['text'][:30]}...")
        
        # 直接使用 TTSConfig，不设置 section_id
        config = TTSConfig(
            voice_type=item["voice_type"],
            context_texts=[item["emotion_instruction"]],
            # 注意：没有设置 section_id，所以不会引用上文
        )
        
        output_path = str(output_dir / f"turn_{i:02d}_{item['role']}.mp3")
        result = tts.synthesize_auto(item["text"], config, output_path=output_path)
        
        if result.success:
            print(f"  [OK] 成功: {result.audio_path}")
            audio_files.append(result.audio_path)
        else:
            print(f"  ❌ 失败: {result.error_message}")
    
    # 合并音频
    if audio_files:
        merged_path = str(output_dir / "merged_without_context.mp3")
        if merge_audio_files(audio_files, merged_path):
            print(f"\n🎵 合并音频: {merged_path}")
    
    return audio_files


def main():
    """主函数"""
    print("=" * 60)
    print("🎤 多轮对话TTS测试")
    print("=" * 60)
    
    # 测试1：有上下文
    try:
        files1 = test_with_context()
    except Exception as e:
        print(f"❌ 测试1失败: {e}")
        files1 = []
    
    # 测试2：无上下文
    try:
        files2 = test_without_context()
    except Exception as e:
        print(f"❌ 测试2失败: {e}")
        files2 = []
    
    # 总结
    print("\n" + "=" * 60)
    print("[QUEUE] 测试总结")
    print("=" * 60)
    print(f"测试1 (有上下文): {len(files1)} 个音频")
    print(f"测试2 (无上下文): {len(files2)} 个音频")
    
    if files1:
        print(f"\n[FILE] 有上下文输出目录: backend/doubao_tts_v2/output/test_with_context/")
    if files2:
        print(f"[FILE] 无上下文输出目录: backend/doubao_tts_v2/output/test_without_context/")
    
    print("\n[TIP] 对比两个合并后的音频，听听有上下文和无上下文的情感连贯性差异。")


if __name__ == "__main__":
    main()
