# -*- coding: utf-8 -*-
"""
测试 Seedance Video Agent 生成跳舞视频
"""

import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.seedance_video_agent import SeedanceVideoAgent


def main():
    """测试生成跳舞视频"""
    print("=" * 60)
    print("🎬 Seedance Video Agent 跳舞视频测试")
    print("=" * 60)
    
    # 创建 Agent
    agent = SeedanceVideoAgent(verbose=True)
    
    # 跳舞视频的提示词
    dance_prompt = """
    请帮我生成一个跳舞视频，描述如下：
    
    一位穿着红色连衣裙的年轻女性，在一个霓虹灯照亮的舞台上跳舞。
    她的动作优雅流畅，随着节奏旋转和跳跃。
    背景是炫彩的灯光效果，整体氛围充满活力和激情。
    
    请使用快速模式生成，分辨率720p，横屏16:9，时长5秒。
    生成后请等待完成并返回视频链接。
    """
    
    print("\n📝 发送请求...")
    print("-" * 60)
    
    # 调用 Agent
    response = agent.chat(dance_prompt)
    
    print("\n📺 Agent 回复:")
    print("-" * 60)
    print(response)
    print("=" * 60)


if __name__ == "__main__":
    main()

