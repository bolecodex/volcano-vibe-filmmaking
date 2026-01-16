#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TTS 音频时长验证脚本

验证：
1. 分句音频时长之和 + gap 是否等于合并音频时长
2. 检查数据库中记录的时长与实际文件时长是否一致
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到 path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from pydub import AudioSegment
from agents.tts_agent.db_service import TTSSessionService


def get_audio_duration_ms(audio_path: str) -> int:
    """获取音频文件的时长（毫秒）"""
    if not os.path.exists(audio_path):
        print(f"  ⚠️ 文件不存在: {audio_path}")
        return 0
    try:
        audio = AudioSegment.from_file(audio_path)
        return len(audio)
    except Exception as e:
        print(f"  ⚠️ 加载音频失败: {audio_path}, 错误: {e}")
        return 0


def verify_session(session_uuid: str, gap_ms: int = 500):
    """
    验证指定会话的音频时长
    
    Args:
        session_uuid: 会话 UUID
        gap_ms: 合并时的间隔（毫秒），默认 500ms
    """
    print(f"\n{'='*60}")
    print(f"验证会话: {session_uuid}")
    print('='*60)
    
    service = TTSSessionService()
    session_data = service.load_session(session_uuid)
    
    if not session_data:
        print("❌ 会话不存在")
        return
    
    dialogue_list = session_data.get("dialogue_list", [])
    merged_audio_path = session_data.get("merged_audio_path")
    db_total_duration_ms = session_data.get("total_duration_ms")
    
    print(f"\n📊 会话信息:")
    print(f"  - 对话条目数: {len(dialogue_list)}")
    print(f"  - 合并音频路径: {merged_audio_path}")
    print(f"  - 数据库记录的总时长: {db_total_duration_ms} ms")
    
    # 计算分句音频时长
    print(f"\n📝 分句音频分析:")
    
    total_segment_duration = 0
    segment_durations = []
    db_durations = []
    
    for i, item in enumerate(dialogue_list):
        audio_path = item.get("audio_path")
        db_duration = item.get("duration_ms")
        
        if audio_path:
            actual_duration = get_audio_duration_ms(audio_path)
        else:
            actual_duration = 0
        
        segment_durations.append(actual_duration)
        db_durations.append(db_duration or 0)
        total_segment_duration += actual_duration
        
        # 显示差异
        diff = ""
        if db_duration and actual_duration:
            diff_ms = actual_duration - db_duration
            if abs(diff_ms) > 10:  # 差异超过 10ms
                diff = f" (差异: {diff_ms:+d} ms)"
        
        print(f"  #{i+1:02d} {item.get('character', '?'):10s}: "
              f"文件={actual_duration:5d} ms, DB={db_duration or '无':>5} ms{diff}")
    
    # 计算理论合并时长
    num_gaps = max(0, len(dialogue_list) - 1)
    total_gap_duration = num_gaps * gap_ms
    expected_merged_duration = total_segment_duration + total_gap_duration
    
    print(f"\n📊 时长统计:")
    print(f"  - 分句音频总时长: {total_segment_duration} ms ({total_segment_duration/1000:.2f} s)")
    print(f"  - gap 数量: {num_gaps}")
    print(f"  - gap 总时长: {total_gap_duration} ms ({total_gap_duration/1000:.2f} s)")
    print(f"  - 理论合并时长: {expected_merged_duration} ms ({expected_merged_duration/1000:.2f} s)")
    
    # 验证合并音频
    if merged_audio_path and os.path.exists(merged_audio_path):
        actual_merged_duration = get_audio_duration_ms(merged_audio_path)
        print(f"  - 实际合并时长: {actual_merged_duration} ms ({actual_merged_duration/1000:.2f} s)")
        
        # 检查差异
        diff = actual_merged_duration - expected_merged_duration
        if abs(diff) <= 50:  # 允许 50ms 误差
            print(f"\n✅ 时长验证通过！差异: {diff} ms (在容忍范围内)")
        else:
            print(f"\n⚠️ 时长存在差异: {diff} ms")
            
            if diff > 0:
                print(f"   可能原因: 合并音频比预期长")
            else:
                print(f"   可能原因: 合并音频比预期短，或 gap 计算有误")
    else:
        print(f"\n⚠️ 合并音频文件不存在，无法验证")
    
    # 输出前端定位公式
    print(f"\n📋 前端定位公式验证:")
    print(f"  gap = {gap_ms} ms = {gap_ms/1000} s")
    current_start = 0
    for i, duration in enumerate(segment_durations):
        end = current_start + duration
        print(f"  #{i+1:02d}: start={current_start/1000:.3f}s, end={end/1000:.3f}s, duration={duration/1000:.3f}s")
        current_start = end
        if i < len(segment_durations) - 1:
            current_start += gap_ms  # 添加 gap


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="验证 TTS 音频时长")
    parser.add_argument("session_uuid", nargs="?", help="会话 UUID（可选，不提供则列出最近的会话）")
    parser.add_argument("--gap", type=int, default=500, help="gap 毫秒数（默认 500）")
    parser.add_argument("--list", "-l", type=int, default=0, help="列出最近 N 个会话")
    
    args = parser.parse_args()
    
    service = TTSSessionService()
    
    if args.list > 0 or not args.session_uuid:
        # 列出最近的会话
        sessions = service.list_sessions(limit=args.list or 10, status="completed")
        
        if not sessions:
            print("没有找到已完成的 TTS 会话")
            return
        
        print(f"\n📋 最近 {len(sessions)} 个已完成会话:")
        for i, s in enumerate(sessions):
            user_input = s.get("user_input", "")[:30] if s.get("user_input") else "无"
            print(f"  {i+1}. {s['session_id'][:36]} - {user_input}...")
        
        if not args.session_uuid and sessions:
            # 默认验证第一个
            print("\n自动验证第一个会话...")
            verify_session(sessions[0]["session_id"], args.gap)
    else:
        verify_session(args.session_uuid, args.gap)


if __name__ == "__main__":
    main()
