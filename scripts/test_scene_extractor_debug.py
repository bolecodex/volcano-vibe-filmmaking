# -*- coding: utf-8 -*-
"""
调试 scene_extractor_agent - 从项目加载剧本测试
"""

import sys
sys.path.insert(0, "/Users/m007/codes/novel_split")

import json
import time
from langchain_core.messages import HumanMessage, SystemMessage

from agents.scene_extractor_agent import init_context, get_context
from agents.scene_extractor_agent.prompts import BATCH_SCENE_EXTRACTION_PROMPT, SCENE_SYSTEM_PROMPT
from backend.models.project_db import Project, get_project_database
from backend.db_tools.base_tools import resolve_project_id, set_project_context


def test_with_project_screenplay():
    """使用项目剧本进行测试"""
    project_id = 'fe79d6ce-ff26-43f7-b708-a5a9c1805d37'
    
    print("=" * 60)
    print("🎬 从项目加载剧本测试")
    print("=" * 60)
    
    # 1. 加载剧本内容
    print("\n📖 1. 加载剧本内容...")
    db = get_project_database()
    session = db.get_session()
    
    result = resolve_project_id(project_id)
    if not result:
        print(f"❌ 项目不存在: {project_id}")
        return
    
    db_id = result[0]
    project = session.query(Project).filter(Project.id == db_id).first()
    
    if not project or not project.screenplay:
        print("❌ 项目没有剧本")
        session.close()
        return
    
    screenplay = project.screenplay
    print(f"✅ 剧本长度: {len(screenplay)} 字符")
    print(f"📝 剧本预览:\n{screenplay[:500]}...")
    
    session.close()
    
    # 2. 初始化提取器
    print("\n🔧 2. 初始化提取器...")
    ctx = init_context(project_id=project_id, verbose=True)
    ctx.extractor.load_screenplay(screenplay)
    
    # 加载项目配置
    from agents.scene_extractor_agent.agent import (
        _load_characters_from_db,
        _load_style_from_db,
        _load_project_meta_from_db,
        _load_props_from_db,
    )
    
    characters = _load_characters_from_db(db_id)
    if characters:
        ctx.extractor.set_characters(characters)
        print(f"✅ 加载了 {len(characters)} 个角色")
    
    style = _load_style_from_db(db_id)
    if style:
        ctx.extractor.set_style(style)
        print(f"✅ 加载了风格: {style.base_style}")
    
    meta = _load_project_meta_from_db(db_id)
    if meta:
        ctx.extractor.set_project_meta(meta)
        print(f"✅ 加载了项目元数据")
    
    props = _load_props_from_db(db_id)
    if props:
        ctx.extractor.set_props(props)
        print(f"✅ 加载了 {len(props)} 个道具")
    
    # 3. 构建 prompt
    print("\n📝 3. 构建 Prompt...")
    extractor = ctx.extractor
    context = extractor._get_project_context()
    characters_json = extractor._get_characters_json()
    props_json = extractor._get_props_json()
    style_info = extractor._get_style_context()
    
    # 截取较短的剧本进行测试
    # 只取前 2000 字符进行测试
    short_screenplay = screenplay[:2000]
    
    prompt = BATCH_SCENE_EXTRACTION_PROMPT.format(
        era=context['era'],
        genre=context['genre'],
        tone=context['tone'],
        world_setting=context['world_setting'],
        characters_json=characters_json,
        props_json=props_json,
        style_info=style_info,
        screenplay_content=short_screenplay,
    )
    
    print(f"✅ Prompt 总长度: {len(prompt)} 字符")
    
    # 4. 调用 LLM
    print("\n🤖 4. 调用 LLM...")
    print("⏳ 预计需要 30-60 秒...")
    
    messages = [
        SystemMessage(content=SCENE_SYSTEM_PROMPT),
        HumanMessage(content=prompt),
    ]
    
    start_time = time.time()
    response = extractor.llm.invoke(messages)
    elapsed = time.time() - start_time
    
    response_text = response.content
    print(f"✅ LLM 响应完成，耗时: {elapsed:.1f} 秒")
    print(f"📦 响应长度: {len(response_text)} 字符")
    
    # 5. 显示响应内容
    print("\n📄 5. LLM 响应内容:")
    print("-" * 40)
    print(response_text[:3000] if len(response_text) > 3000 else response_text)
    if len(response_text) > 3000:
        print(f"\n... (还有 {len(response_text) - 3000} 字符)")
    print("-" * 40)
    
    # 6. 尝试解析 JSON
    print("\n🔍 6. 解析 JSON...")
    result = extractor._parse_json_response(response_text)
    
    if result:
        scenes = result.get("scenes", [])
        print(f"✅ 解析成功! 场景数: {len(scenes)}")
        
        for scene in scenes:
            print(f"\n  🎬 场景 {scene.get('scene_number', '?')}: {scene.get('name', '未命名')}")
            print(f"     📍 地点: {scene.get('location', '未设置')}")
            angles = scene.get('camera_angles', [])
            print(f"     📷 镜头角度: {len(angles)} 个")
    else:
        print("❌ JSON 解析失败!")
        print("📋 尝试提取 JSON 块...")
        
        import re
        json_match = re.search(r'```json\s*(.*?)\s*```', response_text, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
            print(f"找到 JSON 块，长度: {len(json_str)}")
            print(f"JSON 块预览:\n{json_str[:500]}...")
        else:
            print("未找到 ```json``` 块")


if __name__ == "__main__":
    test_with_project_screenplay()
    print("\n✅ 测试完成!")

