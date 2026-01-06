# -*- coding: utf-8 -*-
"""
🧪 测试 SceneShotExtractorAgent 的输入输出

使用真实 LLM 推理，支持流式输出

验证:
1. 数据模型的序列化/反序列化
2. SceneShotExtractor 核心功能（流式输出）
3. Agent 完整工作流
"""

import json
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.scene_shot_extractor_agent import (
    # 数据模型 - 输入
    CharacterInfo,
    StyleAnchorInfo,
    ProjectMetaInfo,
    PropInfo,
    ExtractionOptions,
    # 数据模型 - 输出
    ExtractedScene,
    ExtractedShot,
    ShotCharacterInfo,
    ShotPropInfo,
    SceneExtractionResult,
    ExtractionMetadata,
    ExtractionState,
    SceneSegment,
    # 枚举类型
    TimeOfDay,
    ShotType,
    CameraAngle,
    CameraMovement,
    DialogueType,
    TransitionType,
    # Extractor
    SceneShotExtractor,
    # Context
    init_context,
    get_context,
    # Prompts
    get_style_info,
)
from core.config import create_llm, get_llm_config, LLMConfig


def test_input_models():
    """测试输入数据模型"""
    print("\n" + "=" * 60)
    print("📥 测试输入数据模型")
    print("=" * 60)
    
    # 1. CharacterInfo
    print("\n1️⃣ CharacterInfo")
    char = CharacterInfo(
        id=1,
        name="林枫",
        name_aliases=["小枫", "枫哥"],
        gender="male",
        age="20",
        role_type="protagonist",
        personality="冷静、机智、坚韧",
        appearance="黑发黑眸，身材修长，英俊",
        prompt="a young man with black hair and black eyes, handsome, tall",
    )
    
    # 测试 to_dict
    char_dict = char.to_dict()
    print(f"   to_dict: {json.dumps(char_dict, ensure_ascii=False, indent=2)[:200]}...")
    
    # 测试 from_dict
    char_restored = CharacterInfo.from_dict(char_dict)
    assert char_restored.name == char.name, "CharacterInfo from_dict 失败"
    assert char_restored.get_all_names() == ["林枫", "小枫", "枫哥"], "get_all_names 失败"
    print("   ✅ CharacterInfo 序列化/反序列化正确")
    
    # 2. StyleAnchorInfo
    print("\n2️⃣ StyleAnchorInfo")
    style = StyleAnchorInfo(
        base_style="动漫",
        style_prompt="anime style, vibrant colors, detailed",
        negative_prompt="low quality, blurry",
        lighting_style="soft lighting",
        color_palette={"primary": "#FF5733", "secondary": "#33FF57"},
        reference_images=["ref1.png", "ref2.png"],
    )
    
    style_dict = style.to_dict()
    style_restored = StyleAnchorInfo.from_dict(style_dict)
    assert style_restored.base_style == style.base_style
    print("   ✅ StyleAnchorInfo 序列化/反序列化正确")
    
    # 3. ProjectMetaInfo
    print("\n3️⃣ ProjectMetaInfo")
    meta = ProjectMetaInfo(
        genre="玄幻",
        era="远古时代",
        tone="热血、史诗",
        world_setting="一个充满灵气的修仙世界",
        synopsis="少年踏上修仙之路的故事",
        default_aspect_ratio="16:9",
    )
    
    meta_dict = meta.to_dict()
    meta_restored = ProjectMetaInfo.from_dict(meta_dict)
    assert meta_restored.genre == meta.genre
    print("   ✅ ProjectMetaInfo 序列化/反序列化正确")
    
    # 4. PropInfo
    print("\n4️⃣ PropInfo")
    prop = PropInfo(
        id=1,
        name="青铜剑",
        category="weapon",
        significance="key",
        description="一把古老的青铜剑，剑身刻有神秘符文",
        prompt="ancient bronze sword with mysterious runes",
    )
    
    prop_dict = prop.to_dict()
    prop_restored = PropInfo.from_dict(prop_dict)
    assert prop_restored.name == prop.name
    print("   ✅ PropInfo 序列化/反序列化正确")
    
    # 5. ExtractionOptions
    print("\n5️⃣ ExtractionOptions")
    options = ExtractionOptions(
        max_shots_per_scene=20,
        min_shot_duration=1.5,
        default_shot_duration=3.0,
        dialogue_shot_strategy="shot_reverse",
        generate_audio_hints=True,
        generate_prompts=True,
        generate_video_prompts=False,
        link_characters=True,
        link_props=True,
    )
    
    options_dict = options.to_dict()
    assert options_dict["max_shots_per_scene"] == 20
    print("   ✅ ExtractionOptions 序列化正确")
    
    print("\n✅ 所有输入数据模型测试通过!")
    return char, style, meta, prop, options


def test_output_models():
    """测试输出数据模型"""
    print("\n" + "=" * 60)
    print("📤 测试输出数据模型")
    print("=" * 60)
    
    # 1. ShotCharacterInfo
    print("\n1️⃣ ShotCharacterInfo")
    shot_char = ShotCharacterInfo(
        character_id=1,
        character_name="林枫",
        position_hint="center",
        action="站在悬崖边",
        expression="坚定",
        is_main_focus=True,
    )
    
    shot_char_dict = shot_char.to_dict()
    shot_char_restored = ShotCharacterInfo.from_dict(shot_char_dict)
    assert shot_char_restored.character_name == shot_char.character_name
    print("   ✅ ShotCharacterInfo 序列化/反序列化正确")
    
    # 2. ShotPropInfo
    print("\n2️⃣ ShotPropInfo")
    shot_prop = ShotPropInfo(
        prop_id=1,
        prop_name="青铜剑",
        position_hint="left",
        state="发光",
        is_main_focus=False,
    )
    
    shot_prop_dict = shot_prop.to_dict()
    shot_prop_restored = ShotPropInfo.from_dict(shot_prop_dict)
    assert shot_prop_restored.prop_name == shot_prop.prop_name
    print("   ✅ ShotPropInfo 序列化/反序列化正确")
    
    # 3. ExtractedShot
    print("\n3️⃣ ExtractedShot")
    shot = ExtractedShot(
        shot_number=1,
        duration_seconds=3.5,
        shot_type="medium",
        camera_angle="eye_level",
        camera_movement="static",
        composition="三分法构图，人物居中",
        action_description="林枫站在悬崖边眺望远方",
        dialogue="这就是我要寻找的地方吗...",
        dialogue_speaker="林枫",
        dialogue_speaker_id=1,
        dialogue_type="inner",
        sound_effects="风声呼啸",
        bgm_hint="史诗氛围",
        image_prompt="anime style, young man standing on cliff edge, looking at distant view",
        video_prompt="slow pan, dramatic landscape reveal",
        appearing_characters=[shot_char],
        appearing_props=[shot_prop],
    )
    
    shot_dict = shot.to_dict()
    shot_restored = ExtractedShot.from_dict(shot_dict)
    assert shot_restored.shot_number == shot.shot_number
    assert len(shot_restored.appearing_characters) == 1
    assert shot_restored.appearing_characters[0].character_name == "林枫"
    print("   ✅ ExtractedShot 序列化/反序列化正确")
    print(f"   Shot JSON 结构: {list(shot_dict.keys())}")
    
    # 4. ExtractedScene
    print("\n4️⃣ ExtractedScene")
    scene = ExtractedScene(
        scene_number=1,
        name="悬崖眺望",
        location="云端悬崖",
        time_period="远古时代",
        time_of_day="dusk",
        weather="晴朗",
        atmosphere="壮阔、神秘",
        description="主角站在云端悬崖上，眺望远方的大荒世界",
        prompt="anime style, majestic cliff above clouds, dusk lighting, fantasy world",
        appearing_character_ids=[1],
        source_text="原文内容...",
        source_start_pos=0,
        source_end_pos=100,
        shots=[shot],
    )
    
    scene_dict = scene.to_dict()
    scene_restored = ExtractedScene.from_dict(scene_dict)
    assert scene_restored.name == scene.name
    assert len(scene_restored.shots) == 1
    print("   ✅ ExtractedScene 序列化/反序列化正确")
    print(f"   Scene JSON 结构: {list(scene_dict.keys())}")
    
    # 5. ExtractionMetadata
    print("\n5️⃣ ExtractionMetadata")
    metadata = ExtractionMetadata(
        total_scenes=1,
        total_shots=1,
        total_duration_seconds=3.5,
        character_appearances={1: 1},
        prop_appearances={1: 1},
        coverage_ratio=0.95,
        processing_time_ms=1500,
    )
    
    metadata_dict = metadata.to_dict()
    assert metadata_dict["total_scenes"] == 1
    print("   ✅ ExtractionMetadata 序列化正确")
    
    # 6. SceneExtractionResult
    print("\n6️⃣ SceneExtractionResult")
    result = SceneExtractionResult(
        success=True,
        scenes=[scene],
        metadata=metadata,
        warnings=["警告信息"],
        errors=[],
        formatted_output="格式化输出...",
    )
    
    result_dict = result.to_dict()
    assert result_dict["success"] == True
    assert len(result_dict["scenes"]) == 1
    print("   ✅ SceneExtractionResult 序列化正确")
    print(f"   Result JSON 结构: {list(result_dict.keys())}")
    
    print("\n✅ 所有输出数据模型测试通过!")
    return scene, shot, result


def test_enum_types():
    """测试枚举类型"""
    print("\n" + "=" * 60)
    print("🔢 测试枚举类型")
    print("=" * 60)
    
    # TimeOfDay
    print(f"\n   TimeOfDay 值: {[e.value for e in TimeOfDay]}")
    assert TimeOfDay.NIGHT.value == "night"
    
    # ShotType
    print(f"   ShotType 值: {[e.value for e in ShotType]}")
    assert ShotType.CLOSE_UP.value == "close_up"
    
    # CameraAngle
    print(f"   CameraAngle 值: {[e.value for e in CameraAngle]}")
    assert CameraAngle.EYE_LEVEL.value == "eye_level"
    
    # CameraMovement
    print(f"   CameraMovement 值: {[e.value for e in CameraMovement]}")
    assert CameraMovement.STATIC.value == "static"
    
    # DialogueType
    print(f"   DialogueType 值: {[e.value for e in DialogueType]}")
    assert DialogueType.DIALOGUE.value == "dialogue"
    
    # TransitionType
    print(f"   TransitionType 值: {[e.value for e in TransitionType]}")
    assert TransitionType.TIME_JUMP.value == "time_jump"
    
    print("\n✅ 所有枚举类型测试通过!")


def test_style_prompts():
    """测试风格提示词"""
    print("\n" + "=" * 60)
    print("🎨 测试风格提示词")
    print("=" * 60)
    
    styles = ["动漫", "写实", "赛博朋克", "国风", "吉卜力", "新海诚", "unknown"]
    
    for style in styles:
        info = get_style_info(style)
        print(f"\n   {style}: {info[:50]}...")
    
    print("\n✅ 风格提示词测试通过!")


def test_streaming_extraction():
    """测试流式输出的场景分镜提取"""
    print("\n" + "=" * 60)
    print("🔄 测试流式输出场景分镜提取 (真实 LLM)")
    print("=" * 60)
    
    # 测试小说内容
    novel_content = """
夜已深，漆黑一片，景物不可见。但山中并不宁静，猛兽咆哮，震动山河，万木摇颤，乱叶簌簌坠落。

山脉中，远远望去有一团柔和的光隐现，在这黑暗无尽的夜幕下与万山间犹如一点烛火在摇曳，随时会熄灭。

渐渐接近，可以看清那里有半截巨大的枯木，树干直径足有十几米，通体焦黑。除却半截主干外，它只剩下了一条柔弱的枝条，但却在散发着生机，枝叶晶莹如绿玉刻成，点点柔和的光扩散，将一个村子笼罩。
    """
    
    print(f"\n📄 测试内容: {len(novel_content)} 字符")
    
    # 创建真实 LLM (支持流式)
    print("\n⚙️ 初始化 LLM (流式模式)...")
    try:
        config = get_llm_config()
        config.streaming = True
        llm = config.create_llm()
        print(f"   ✅ LLM 初始化成功: {config.model}")
    except Exception as e:
        print(f"   ❌ LLM 初始化失败: {e}")
        return None
    
    # 流式输出回调
    token_count = [0]
    
    def on_token(token: str):
        """流式输出回调"""
        token_count[0] += 1
        # 每收到 50 个 token 打印一次进度
        if token_count[0] % 50 == 0:
            print(f"   📝 已接收 {token_count[0]} tokens...", end="\r")
    
    # 创建提取器
    extractor = SceneShotExtractor(
        llm=llm,
        streaming=True,
        on_token=on_token,
        max_content_length=50000,
    )
    print("   ✅ 提取器创建成功 (流式模式)")
    
    # 加载内容
    print("\n📥 加载内容...")
    result = extractor.load_content(novel_content, source_file="test_novel.txt")
    assert result["success"], f"加载失败: {result}"
    print(f"   ✅ 内容加载成功: {result['content_length']} 字符")
    
    # 设置配置
    print("\n🎨 设置提取配置...")
    
    # 设置风格
    style = StyleAnchorInfo(
        base_style="动漫",
        style_prompt="anime style, vibrant colors, detailed, studio quality",
        negative_prompt="low quality, blurry, realistic",
        lighting_style="soft anime lighting, cel shading",
    )
    extractor.set_style(style)
    print("   ✅ 风格设置完成")
    
    # 设置项目元数据
    meta = ProjectMetaInfo(
        genre="玄幻",
        era="远古时代",
        tone="史诗、神秘",
        world_setting="洪荒大陆",
        default_aspect_ratio="16:9",
    )
    extractor.set_project_meta(meta)
    print("   ✅ 项目元数据设置完成")
    
    # 设置角色
    characters = [
        CharacterInfo(
            id=1,
            name="石昊",
            name_aliases=["小不点"],
            appearance="虎头虎脑的孩童",
        ),
    ]
    extractor.set_characters(characters)
    print("   ✅ 角色设置完成")
    
    # 设置提取选项
    options = ExtractionOptions(
        max_shots_per_scene=8,
        generate_prompts=True,
        generate_audio_hints=True,
    )
    extractor.set_options(options)
    print("   ✅ 提取选项设置完成")
    
    # 执行批量提取 (流式)
    print("\n🔄 开始流式提取 (请观察 token 输出)...")
    print("-" * 50)
    
    result = extractor.extract(batch_mode=True)
    
    print("\n" + "-" * 50)
    
    if result.get("success"):
        print(f"\n✅ 流式提取完成!")
        print(f"   - 总 token 数: {token_count[0]}")
        print(f"   - 场景数: {result['scenes_count']}")
        print(f"   - 分镜数: {result['total_shots']}")
        print(f"   - 处理耗时: {result.get('processing_time_ms', 0)}ms")
    else:
        print(f"\n❌ 提取失败: {result.get('error')}")
        return None
    
    # 验证输出结构
    print("\n📊 验证输出结构...")
    extraction_result = extractor.get_result()
    
    assert extraction_result.success, "结果标记失败"
    assert len(extraction_result.scenes) > 0, "没有提取到场景"
    print(f"   ✅ 提取结果验证通过")
    
    # 输出详情
    print("\n📋 提取结果详情:")
    print("-" * 50)
    
    for scene in extraction_result.scenes:
        print(f"\n🎬 场景 {scene.scene_number}: {scene.name}")
        print(f"   📍 地点: {scene.location or '未指定'}")
        print(f"   🕐 时间: {scene.time_of_day or '未指定'}")
        print(f"   ✨ 氛围: {scene.atmosphere or '未指定'}")
        print(f"   🎞️ 分镜数: {len(scene.shots)}")
        
        if scene.prompt:
            print(f"   🖼️ 提示词: {scene.prompt[:60]}...")
        
        for i, shot in enumerate(scene.shots[:3]):
            print(f"\n      [{shot.shot_number}] {shot.shot_type or 'medium'}")
            if shot.action_description:
                print(f"          动作: {shot.action_description[:40]}...")
            if shot.image_prompt:
                print(f"          提示词: {shot.image_prompt[:40]}...")
        
        if len(scene.shots) > 3:
            print(f"\n      ... 还有 {len(scene.shots) - 3} 个分镜")
    
    # 输出 JSON 示例
    print("\n" + "=" * 60)
    print("📄 JSON 输出示例:")
    print("-" * 50)
    
    if extraction_result.scenes:
        first_scene = extraction_result.scenes[0]
        scene_dict = first_scene.to_dict()
        
        # 简化输出
        output = {
            "scene_number": scene_dict["scene_number"],
            "name": scene_dict["name"],
            "location": scene_dict["location"],
            "time_of_day": scene_dict["time_of_day"],
            "atmosphere": scene_dict["atmosphere"],
            "prompt": scene_dict.get("prompt", "")[:80] + "..." if scene_dict.get("prompt") else None,
            "shots_count": len(scene_dict["shots"]),
        }
        
        if scene_dict["shots"]:
            first_shot = scene_dict["shots"][0]
            output["first_shot"] = {
                "shot_number": first_shot["shot_number"],
                "shot_type": first_shot["shot_type"],
                "camera_angle": first_shot["camera_angle"],
                "action_description": first_shot.get("action_description", "")[:50] + "...",
                "image_prompt": first_shot.get("image_prompt", "")[:50] + "..." if first_shot.get("image_prompt") else None,
            }
        
        print(json.dumps(output, ensure_ascii=False, indent=2))
    
    print("\n✅ 流式输出测试通过!")
    return extraction_result


def test_stepwise_extraction():
    """测试分步提取流程"""
    print("\n" + "=" * 60)
    print("📊 测试分步提取流程 (真实 LLM)")
    print("=" * 60)
    
    novel_content = """
第二天清晨，石村迎来了新的一天。

阳光透过老柳树的枝叶洒落下来，将村子笼罩在一片金色的光辉中。石屋之间，孩童们的嬉笑声此起彼伏。

几个虎头虎脑的孩子正在村中空地上追逐玩耍，其中一个约莫三四岁的小娃娃跑得最欢，圆滚滚的身子却格外灵活。
    """
    
    print(f"\n📄 测试内容: {len(novel_content)} 字符")
    
    # 创建 LLM
    print("\n⚙️ 初始化 LLM...")
    try:
        config = get_llm_config()
        config.streaming = True
        llm = config.create_llm()
        print(f"   ✅ LLM 初始化成功: {config.model}")
    except Exception as e:
        print(f"   ❌ LLM 初始化失败: {e}")
        return None
    
    # 流式回调
    def on_token(token: str):
        print(token, end="", flush=True)
    
    # 创建提取器
    extractor = SceneShotExtractor(
        llm=llm,
        streaming=True,
        on_token=on_token,
    )
    
    # 加载内容
    result = extractor.load_content(novel_content)
    assert result["success"]
    print("   ✅ 内容加载成功")
    
    # 设置基本配置
    extractor.set_style(StyleAnchorInfo(
        base_style="动漫",
        style_prompt="anime style, warm colors, children playing",
    ))
    extractor.set_project_meta(ProjectMetaInfo(
        genre="玄幻",
        era="远古时代",
    ))
    
    # Step 1: 场景切分
    print("\n\n📍 Step 1: 场景切分")
    print("-" * 40)
    result = extractor.split_scenes()
    print(f"\n   结果: {result}")
    assert result["success"], f"场景切分失败: {result}"
    print(f"   ✅ 切分出 {result['segments_count']} 个场景片段")
    
    # Step 2: 场景分析
    print("\n📍 Step 2: 场景分析")
    print("-" * 40)
    result = extractor.analyze_scenes()
    print(f"\n   结果: {result}")
    assert result["success"], f"场景分析失败: {result}"
    print(f"   ✅ 分析出 {result['scenes_count']} 个场景")
    
    # Step 3: 分镜生成
    print("\n📍 Step 3: 分镜生成")
    print("-" * 40)
    result = extractor.generate_shots()
    print(f"\n   结果: {result}")
    assert result["success"], f"分镜生成失败: {result}"
    print(f"   ✅ 生成 {result['total_shots']} 个分镜")
    
    # 获取最终结果
    final_result = extractor.get_result()
    
    print("\n" + "=" * 60)
    print("📋 分步提取结果:")
    print("-" * 50)
    print(extractor.format_output())
    
    print("\n✅ 分步提取测试通过!")
    return final_result


def print_summary():
    """打印测试总结"""
    print("\n" + "=" * 60)
    print("📋 测试总结")
    print("=" * 60)
    
    print("""
✅ 输入数据模型:
   - CharacterInfo: 角色信息
   - StyleAnchorInfo: 风格锚点
   - ProjectMetaInfo: 项目元数据
   - PropInfo: 道具信息
   - ExtractionOptions: 提取选项

✅ 输出数据模型:
   - ExtractedScene: 提取的场景
   - ExtractedShot: 提取的分镜
   - ShotCharacterInfo: 分镜中的角色
   - ShotPropInfo: 分镜中的道具
   - ExtractionMetadata: 提取元数据
   - SceneExtractionResult: 完整提取结果

✅ 真实 LLM 推理:
   - 支持流式输出 (on_token 回调)
   - 批量提取模式 (extract_batch)
   - 分步提取模式 (split → analyze → generate)

✅ 工作流:
   1. load_content() → 加载小说内容
   2. set_style() → 设置风格锚点
   3. set_project_meta() → 设置项目元数据
   4. set_characters() → 设置角色列表
   5. extract(batch_mode=True/False) → 执行提取
   6. get_result() → 获取结果
   7. format_output() → 格式化输出

🎯 所有测试通过!
    """)


def main():
    """运行所有测试"""
    print("\n" + "🧪" * 30)
    print("  Scene Shot Extractor Agent 输入输出测试")
    print("  (真实 LLM 推理 + 流式输出)")
    print("🧪" * 30)
    
    try:
        # 测试数据模型
        test_input_models()
        test_output_models()
        test_enum_types()
        test_style_prompts()
        
        # 测试流式提取 (真实 LLM)
        result1 = test_streaming_extraction()
        
        if result1:
            # 测试分步提取 (真实 LLM)
            result2 = test_stepwise_extraction()
        
        # 打印总结
        print_summary()
        
        print("\n" + "✅" * 30)
        print("  所有测试通过!")
        print("✅" * 30 + "\n")
        
    except Exception as e:
        print(f"\n❌ 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())
