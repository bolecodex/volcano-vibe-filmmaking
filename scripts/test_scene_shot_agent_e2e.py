# -*- coding: utf-8 -*-
"""
🧪 端到端测试 SceneShotExtractorAgent

使用真实 LLM 测试完整的场景和分镜提取流程
"""

import json
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.scene_shot_extractor_agent import (
    SceneShotExtractor,
    CharacterInfo,
    StyleAnchorInfo,
    ProjectMetaInfo,
    ExtractionOptions,
)
from core.config import create_llm


def test_e2e_extraction():
    """端到端测试场景分镜提取"""
    print("\n" + "=" * 60)
    print("🎬 端到端测试：场景与分镜提取")
    print("=" * 60)
    
    # 测试小说内容 (完美世界片段)
    novel_content = """
夜已深，漆黑一片，景物不可见。但山中并不宁静，猛兽咆哮，震动山河，万木摇颤，乱叶簌簌坠落。群山万壑间，洪荒猛兽横行，太古遗种出没，各种可怕的声音在黑暗中此起彼伏，直欲裂开这天地。

山脉中，远远望去有一团柔和的光隐现，在这黑暗无尽的夜幕下与万山间犹如一点烛火在摇曳，随时会熄灭。

渐渐接近，可以看清那里有半截巨大的枯木，树干直径足有十几米，通体焦黑。除却半截主干外，它只剩下了一条柔弱的枝条，但却在散发着生机，枝叶晶莹如绿玉刻成，点点柔和的光扩散，将一个村子笼罩。

确切的说，这是一株雷击木，在很多年前曾经遭遇过通天的闪电，老柳树巨大的树冠与旺盛的生机被摧毁了。如今地表上只剩下八九米高的一段树桩，粗的惊人，而那仅有的一条柳枝如绿霞神链般，光晕弥漫，笼罩与守护住了整个村子，令这片栖居地朦朦胧胧，犹若一片仙乡，在这大荒中显得很神秘。

村中各户都是石屋，夜深人静，这里祥和而安谧，像是与外界的黑暗还有兽吼隔绝了。
    """
    
    print(f"\n📄 测试内容长度: {len(novel_content)} 字符")
    
    # 创建 LLM
    print("\n⚙️ 初始化 LLM...")
    try:
        llm = create_llm()
        print("   ✅ LLM 初始化成功")
    except Exception as e:
        print(f"   ❌ LLM 初始化失败: {e}")
        print("   跳过端到端测试")
        return None
    
    # 创建提取器
    extractor = SceneShotExtractor(
        llm=llm,
        streaming=False,
        max_content_length=50000,
    )
    print("   ✅ 提取器创建成功")
    
    # 加载内容
    print("\n📥 加载内容...")
    result = extractor.load_content(novel_content, source_file="完美世界_序章.txt")
    print(f"   加载结果: {result}")
    
    # 设置风格
    print("\n🎨 设置风格...")
    style = StyleAnchorInfo(
        base_style="动漫",
        style_prompt="anime style, vibrant colors, detailed, studio quality",
        negative_prompt="low quality, blurry, realistic",
        lighting_style="soft anime lighting, cel shading",
    )
    extractor.set_style(style)
    print("   ✅ 风格设置完成")
    
    # 设置项目元数据
    print("\n📋 设置项目元数据...")
    meta = ProjectMetaInfo(
        genre="玄幻",
        era="远古时代",
        tone="史诗、神秘",
        world_setting="洪荒大陆，万族林立，修仙问道的世界",
        synopsis="一个少年在大荒中成长的故事",
        default_aspect_ratio="16:9",
    )
    extractor.set_project_meta(meta)
    print("   ✅ 项目元数据设置完成")
    
    # 设置提取选项
    print("\n⚙️ 设置提取选项...")
    options = ExtractionOptions(
        max_shots_per_scene=10,
        generate_prompts=True,
        generate_audio_hints=True,
    )
    extractor.set_options(options)
    print("   ✅ 提取选项设置完成")
    
    # 执行批量提取
    print("\n🔄 执行批量提取（这可能需要一些时间）...")
    result = extractor.extract(batch_mode=True)
    
    if result.get("success"):
        print(f"\n✅ 提取成功!")
        print(f"   - 场景数: {result['scenes_count']}")
        print(f"   - 分镜数: {result['total_shots']}")
        print(f"   - 耗时: {result.get('processing_time_ms', 0)}ms")
    else:
        print(f"\n❌ 提取失败: {result.get('error')}")
        return None
    
    # 获取完整结果
    print("\n📊 提取结果详情:")
    print("-" * 50)
    
    extraction_result = extractor.get_result()
    
    for scene in extraction_result.scenes:
        print(f"\n🎬 场景 {scene.scene_number}: {scene.name}")
        print(f"   📍 地点: {scene.location or '未指定'}")
        print(f"   🕐 时间: {scene.time_of_day or '未指定'}")
        print(f"   🌤️ 天气: {scene.weather or '未指定'}")
        print(f"   ✨ 氛围: {scene.atmosphere or '未指定'}")
        
        if scene.description:
            print(f"   📝 描述: {scene.description[:100]}...")
        
        if scene.prompt:
            print(f"   🖼️ 场景提示词: {scene.prompt[:80]}...")
        
        print(f"\n   🎞️ 分镜列表 ({len(scene.shots)} 个):")
        for shot in scene.shots[:5]:  # 只显示前5个分镜
            print(f"      [{shot.shot_number}] {shot.shot_type or 'medium'} - {shot.action_description or '无描述'}")
            if shot.dialogue:
                print(f"          💬 {shot.dialogue_speaker or '?'}: \"{shot.dialogue[:30]}...\"")
            if shot.image_prompt:
                print(f"          🖼️ prompt: {shot.image_prompt[:50]}...")
        
        if len(scene.shots) > 5:
            print(f"      ... 还有 {len(scene.shots) - 5} 个分镜")
    
    # 输出 JSON 结果
    print("\n" + "=" * 60)
    print("📄 JSON 输出示例（第一个场景）:")
    print("-" * 50)
    
    if extraction_result.scenes:
        first_scene = extraction_result.scenes[0]
        scene_json = first_scene.to_dict()
        # 简化输出
        scene_json_simplified = {
            "scene_number": scene_json["scene_number"],
            "name": scene_json["name"],
            "location": scene_json["location"],
            "time_of_day": scene_json["time_of_day"],
            "atmosphere": scene_json["atmosphere"],
            "shots_count": len(scene_json["shots"]),
            "first_shot": scene_json["shots"][0] if scene_json["shots"] else None,
        }
        print(json.dumps(scene_json_simplified, ensure_ascii=False, indent=2))
    
    # 格式化输出
    print("\n" + "=" * 60)
    print("📋 格式化输出:")
    print("-" * 50)
    print(extractor.format_output())
    
    # 元数据
    print("\n" + "=" * 60)
    print("📊 提取元数据:")
    print("-" * 50)
    if extraction_result.metadata:
        meta_dict = extraction_result.metadata.to_dict()
        print(json.dumps(meta_dict, ensure_ascii=False, indent=2))
    
    print("\n" + "=" * 60)
    print("✅ 端到端测试完成!")
    print("=" * 60)
    
    return extraction_result


def main():
    """运行端到端测试"""
    print("\n" + "🎬" * 20)
    print("  Scene Shot Extractor - 端到端测试")
    print("🎬" * 20)
    
    try:
        result = test_e2e_extraction()
        
        if result:
            print("\n✅ 测试成功完成!")
            print(f"   提取了 {len(result.scenes)} 个场景")
            total_shots = sum(len(s.shots) for s in result.scenes)
            print(f"   共 {total_shots} 个分镜")
        else:
            print("\n⚠️ 测试未完成（可能是 LLM 配置问题）")
        
    except Exception as e:
        print(f"\n❌ 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())

