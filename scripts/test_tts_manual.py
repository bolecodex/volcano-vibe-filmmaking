#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TTS 手动测试脚本

使用指定的 dialogue_list 和 voice_mapping 进行语音合成测试。
"""

import sys
import os
import logging

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 设置日志级别
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

from agents.tts_agent.tools import tts_synthesize_batch


def main():
    # 用户提供的测试数据
    dialogue_list = [
        {
            "index": 1,
            "character": "面试官张主管",
            "character_desc": "男性，35岁，互联网公司产品部主管，性格严谨沉稳，声音低沉专业",
            "text": "请先简单介绍一下你自己吧",
            "instruction": "[#用正式专业、略带审视的语气说]",
            "context": "这是一场互联网大厂产品经理岗位的面试，面试官刚拿到求职者的简历，正以专业的态度开启面试流程，试图快速了解求职者的基本情况"
        },
        {
            "index": 2,
            "character": "求职者林晓",
            "character_desc": "女性，25岁，毕业两年，有中型互联网公司运营经验，略带紧张但努力展现专业度",
            "text": "面试官您好，我叫林晓，毕业于浙大传播学专业，之前在一家中型互联网公司做了两年的用户运营，主要负责社群搭建和活动策划，有过三次十万级曝光的活动落地经验",
            "instruction": "[#用略带紧张、努力吐字清晰展现专业度的语气说]",
            "context": "林晓第一次面试大厂核心岗位，内心有些紧绷，希望通过清晰的自我介绍快速展现自己的匹配度，给面试官留下初步的好印象"
        },
        {
            "index": 3,
            "character": "面试官张主管",
            "character_desc": "男性，35岁，互联网公司产品部主管，性格严谨沉稳，声音低沉专业",
            "text": "你之前做的是运营岗，为什么想要转产品经理呢？",
            "instruction": "[#用带着疑问和考量的语气追问]",
            "context": "面试官注意到求职者的过往岗位和投递岗位不匹配，希望了解求职者转岗的真实动机和职业规划，判断其转岗的合理性"
        },
        {
            "index": 4,
            "character": "求职者林晓",
            "character_desc": "女性，25岁，毕业两年，有中型互联网公司运营经验，逐渐放松开始展现自信",
            "text": "这两年的运营工作让我能够近距离接触用户，我发现自己比起执行更擅长挖掘用户真实需求，之前我负责的社群里用户多次反馈课程打卡功能不合理，我整理了需求文档提交给产品团队，后续优化的版本让打卡率提升了30%，这让我坚定了转产品的想法",
            "instruction": "[#用带着自信、结合真实案例有理有据的语气说]",
            "context": "林晓提前准备过这个高频问题，不再紧张，希望通过真实的工作案例证明自己转岗的合理性和岗位匹配度"
        },
        {
            "index": 5,
            "character": "面试官张主管",
            "character_desc": "男性，35岁，互联网公司产品部主管，性格严谨沉稳，声音低沉专业",
            "text": "那你认为产品经理最核心的能力是什么？",
            "instruction": "[#用进一步试探、想要考察求职者岗位认知深度的语气说]",
            "context": "面试官对林晓的转岗动机比较满意，接下来想要考察求职者对产品经理岗位的理解深度，判断其是否真正适合这个岗位"
        },
        {
            "index": 6,
            "character": "求职者林晓",
            "character_desc": "女性，25岁，毕业两年，有中型互联网公司运营经验，已经完全放松下来",
            "text": "我认为是同理心和逻辑能力，同理心能够让我们准确抓住用户的真实诉求，而逻辑能力可以帮助我们把零散的需求梳理成可落地的产品方案，这也是我在运营工作中最深刻的体会",
            "instruction": "[#用沉稳笃定、结合自身感悟真诚表达的语气说]",
            "context": "林晓结合自身运营经验对这个问题有深刻的理解，能够从容表达自己的见解，展现出对岗位清晰的认知"
        }
    ]
    
    voice_mapping = {
        "面试官张主管": "zh_male_m191_uranus_bigtts",  # 云舟 2.0
        "求职者林晓": "zh_female_vv_uranus_bigtts",   # Vivi 2.0
    }
    
    # 构建合成项
    output_dir = "/tmp/tts_manual_test"
    os.makedirs(output_dir, exist_ok=True)
    
    items = []
    for item in dialogue_list:
        char = item.get("character", "")
        items.append({
            "text": item.get("text", ""),
            "instruction": item.get("instruction", ""),
            "context": item.get("context", ""),
            "voice_id": voice_mapping.get(char, ""),
            "character": char,
            "filename": f"dialogue_{item.get('index', 0):03d}_{char}.mp3",
        })
    
    print("=" * 70)
    print("TTS 手动测试")
    print("=" * 70)
    print(f"\n📁 输出目录: {output_dir}")
    print(f"📝 对话数量: {len(items)}")
    print()
    
    # 打印每条对话的信息
    print("📋 待合成内容:")
    for i, item in enumerate(items):
        print(f"\n  [{i+1}] {item['character']}")
        print(f"      text: {item['text'][:40]}...")
        print(f"      instruction: {item['instruction']}")
        print(f"      context: {item['context'][:50]}...")
        print(f"      voice_id: {item['voice_id']}")
    
    print("\n" + "=" * 70)
    print("🔊 开始合成...")
    print("=" * 70)
    
    # 调用合成
    result = tts_synthesize_batch.invoke({
        "items": items,
        "output_dir": output_dir,
        "context_window": 3,
    })
    
    print(f"\n📊 合成结果:")
    print(f"  success: {result.get('success')}")
    print(f"  total: {result.get('total')}")
    print(f"  succeeded: {result.get('succeeded')}")
    print(f"  failed: {result.get('failed')}")
    
    if result.get("results"):
        print("\n  详细结果:")
        for r in result.get("results", []):
            idx = r.get("index", 0) + 1
            if r.get("success"):
                path = r.get("audio_path", "")
                size = os.path.getsize(path) if os.path.exists(path) else 0
                print(f"    ✅ [{idx}] {os.path.basename(path)}: {size:,} bytes")
            else:
                print(f"    ❌ [{idx}] 失败: {r.get('error')}")
    
    print("\n" + "=" * 70)
    print("🎧 生成的音频文件:")
    print("=" * 70)
    
    for f in sorted(os.listdir(output_dir)):
        if f.endswith(".mp3"):
            path = os.path.join(output_dir, f)
            size = os.path.getsize(path)
            print(f"  {path} ({size:,} bytes)")
    
    print("\n请使用音频播放器检查这些文件。")
    

if __name__ == "__main__":
    main()
