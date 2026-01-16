#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
🧪 TTS Agent 数据库持久化测试脚本

测试 TTSSessionRepository 和 TTSSessionService 的功能。
"""

import os
import sys
import asyncio
import logging

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, os.path.join(project_root, "backend"))

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def test_repository():
    """测试 TTSSessionRepository"""
    print("\n" + "=" * 60)
    print("📦 测试 TTSSessionRepository")
    print("=" * 60)
    
    from agents.tts_agent import TTSSessionRepository
    
    repo = TTSSessionRepository()
    
    # 1. 创建会话
    print("\n1️⃣ 创建会话...")
    session = repo.create(user_input="职场面试场景")
    print(f"   ✅ 会话创建成功")
    print(f"      - session_id: {session.session_id}")
    print(f"      - db_id: {session.id}")
    print(f"      - status: {session.status}")
    
    session_uuid = session.session_id
    session_db_id = session.id
    
    # 2. 保存对话列表
    print("\n2️⃣ 保存对话列表...")
    dialogue_list = [
        {
            "index": 1,
            "character": "面试官",
            "character_desc": "严肃的中年男性",
            "text": "请先做一下自我介绍。",
            "instruction": "[#用专业正式的语气说]",
            "context": "职场面试开场",
        },
        {
            "index": 2,
            "character": "求职者",
            "character_desc": "紧张的年轻女性",
            "text": "好的，我叫小明，毕业于北京大学。",
            "instruction": "[#用略带紧张的语气说]",
            "context": "求职者自我介绍",
        },
    ]
    items = repo.save_dialogue_list(session_db_id, dialogue_list)
    print(f"   ✅ 保存 {len(items)} 条对话")
    
    # 3. 获取对话列表
    print("\n3️⃣ 获取对话列表...")
    loaded_dialogues = repo.get_dialogue_list(session_db_id)
    print(f"   ✅ 获取到 {len(loaded_dialogues)} 条对话")
    for d in loaded_dialogues:
        print(f"      - [{d['index']}] {d['character']}: {d['text'][:20]}...")
    
    # 4. 保存音色映射
    print("\n4️⃣ 保存音色映射...")
    voice_mapping = [
        {
            "character": "面试官",
            "voice_id": "zh_male_zhubo_mars_bigtts",
            "voice_name": "通用男声-沉稳",
            "reason": "适合专业人士",
        },
        {
            "character": "求职者",
            "voice_id": "zh_female_vv_uranus_bigtts",
            "voice_name": "Vivi 2.0",
            "reason": "适合年轻女性",
        },
    ]
    mappings = repo.save_voice_mapping(session_db_id, voice_mapping)
    print(f"   ✅ 保存 {len(mappings)} 个音色映射")
    
    # 5. 获取音色映射
    print("\n5️⃣ 获取音色映射...")
    loaded_mappings = repo.get_voice_mapping(session_db_id)
    print(f"   ✅ 获取到 {len(loaded_mappings)} 个映射")
    for m in loaded_mappings:
        print(f"      - {m['character']} -> {m['voice_name']}")
    
    # 6. 更新状态
    print("\n6️⃣ 更新状态...")
    repo.update_status(session_db_id, "voice_ready")
    session = repo.get_by_id(session_db_id)
    print(f"   ✅ 状态更新为: {session.status}")
    
    # 7. 获取完整会话
    print("\n7️⃣ 获取完整会话...")
    full_session = repo.get_full_session(session_uuid)
    print(f"   ✅ 完整会话数据:")
    print(f"      - status: {full_session['status']}")
    print(f"      - dialogue_list: {len(full_session['dialogue_list'])} 条")
    print(f"      - voice_mapping: {len(full_session['voice_mapping'])} 个")
    
    # 8. 列出会话
    print("\n8️⃣ 列出所有会话...")
    sessions = repo.list_all(limit=5)
    print(f"   ✅ 找到 {len(sessions)} 个会话")
    for s in sessions:
        print(f"      - {s['session_id'][:8]}... [{s['status']}]")
    
    # 9. 删除会话
    print("\n9️⃣ 删除会话...")
    deleted = repo.delete_by_uuid(session_uuid)
    print(f"   ✅ 删除结果: {deleted}")
    
    # 验证删除
    check = repo.get_by_uuid(session_uuid)
    print(f"   ✅ 验证删除: {'会话已不存在' if check is None else '删除失败'}")
    
    print("\n✅ Repository 测试完成!")
    return True


def test_service():
    """测试 TTSSessionService"""
    print("\n" + "=" * 60)
    print("🎯 测试 TTSSessionService")
    print("=" * 60)
    
    from agents.tts_agent import TTSSessionService
    
    service = TTSSessionService()
    
    # 1. 创建会话
    print("\n1️⃣ 创建会话...")
    result = service.create_session(user_input="恋人分手场景")
    session_uuid = result["session_id"]
    print(f"   ✅ 会话创建成功: {session_uuid[:8]}...")
    
    # 2. 保存阶段一结果
    print("\n2️⃣ 保存阶段一结果...")
    dialogue_list = [
        {
            "index": 1,
            "character": "男主",
            "character_desc": "心痛的成年男性",
            "text": "我们还是分开吧。",
            "instruction": "[#用沉重悲伤的语气说]",
        },
        {
            "index": 2,
            "character": "女主",
            "character_desc": "哭泣的年轻女性",
            "text": "为什么？我们不是说好要一起走下去的吗？",
            "instruction": "[#用哽咽哭泣的语气说]",
        },
    ]
    success = service.save_stage1_result(session_uuid, "topic", dialogue_list)
    print(f"   ✅ 保存成功: {success}")
    
    # 3. 保存阶段二结果
    print("\n3️⃣ 保存阶段二结果...")
    voice_mapping = [
        {"character": "男主", "voice_id": "zh_male_m2_emotion", "voice_name": "多情感男声"},
        {"character": "女主", "voice_id": "zh_female_f2_emotion", "voice_name": "多情感女声"},
    ]
    success = service.save_stage2_result(session_uuid, voice_mapping)
    print(f"   ✅ 保存成功: {success}")
    
    # 4. 加载会话
    print("\n4️⃣ 加载会话...")
    loaded = service.load_session(session_uuid)
    print(f"   ✅ 会话状态: {loaded['status']}")
    print(f"   ✅ 对话数量: {len(loaded['dialogue_list'])}")
    print(f"   ✅ 音色映射: {len(loaded['voice_mapping'])}")
    
    # 5. 获取状态
    print("\n5️⃣ 获取状态...")
    status = service.get_session_status(session_uuid)
    print(f"   ✅ 当前状态: {status}")
    
    # 6. 列出会话
    print("\n6️⃣ 列出会话...")
    sessions = service.list_sessions(limit=5)
    print(f"   ✅ 会话列表:")
    for s in sessions:
        print(f"      - {s['session_id'][:8]}... [{s['status']}]")
    
    # 7. 克隆会话
    print("\n7️⃣ 克隆会话...")
    cloned = service.clone_session(session_uuid)
    print(f"   ✅ 克隆成功: {cloned['session_id'][:8]}...")
    print(f"      原会话: {cloned['cloned_from'][:8]}...")
    
    # 8. 删除会话
    print("\n8️⃣ 清理测试会话...")
    service.delete_session(session_uuid)
    service.delete_session(cloned["session_id"])
    print("   ✅ 清理完成")
    
    print("\n✅ Service 测试完成!")
    return True


def test_controller_persistence():
    """测试 Controller 的持久化功能"""
    print("\n" + "=" * 60)
    print("🎮 测试 TTSPipelineController 持久化")
    print("=" * 60)
    
    from agents.tts_agent import create_tts_pipeline, TTSPipelineController
    
    # 1. 创建新控制器
    print("\n1️⃣ 创建新控制器...")
    pipeline = create_tts_pipeline(persist=True)
    session_uuid = pipeline.session_id
    print(f"   ✅ 控制器创建成功")
    print(f"      - session_id: {session_uuid[:8]}...")
    print(f"      - db_id: {pipeline._db_id}")
    print(f"      - persist: {pipeline.persist}")
    
    # 2. 模拟手动更新数据（不调用 Agent）
    print("\n2️⃣ 模拟更新对话列表...")
    dialogue_list = [
        {
            "index": 1,
            "character": "老师",
            "character_desc": "温和的中年女性",
            "text": "同学们，今天我们来学习新课。",
            "instruction": "[#用温和亲切的语气说]",
        },
        {
            "index": 2,
            "character": "学生",
            "character_desc": "活泼的少年",
            "text": "老师好！",
            "instruction": "[#用活泼开朗的语气说]",
        },
    ]
    result = pipeline.stage1_update(dialogue_list)
    print(f"   ✅ 更新成功: {result['success']}")
    print(f"      状态: {pipeline.status.value}")
    
    # 3. 模拟更新音色映射
    print("\n3️⃣ 模拟更新音色映射...")
    voice_mapping = [
        {"character": "老师", "voice_id": "zh_female_f1_emotion", "voice_name": "温和女声"},
        {"character": "学生", "voice_id": "zh_male_m1_emotion", "voice_name": "活泼男声"},
    ]
    result = pipeline.stage2_update(voice_mapping)
    print(f"   ✅ 更新成功: {result['success']}")
    print(f"      状态: {pipeline.status.value}")
    
    # 4. 获取会话信息
    print("\n4️⃣ 获取会话信息...")
    info = pipeline.get_session_info()
    print(f"   ✅ 会话信息:")
    print(f"      - status: {info['status']}")
    print(f"      - dialogue_count: {info['dialogue_count']}")
    print(f"      - voice_mapping_count: {info['voice_mapping_count']}")
    
    # 5. 从数据库恢复
    print("\n5️⃣ 从数据库恢复控制器...")
    pipeline2 = create_tts_pipeline(session_id=session_uuid, persist=True)
    print(f"   ✅ 恢复成功!")
    print(f"      - session_id: {pipeline2.session_id[:8]}...")
    print(f"      - status: {pipeline2.status.value}")
    print(f"      - dialogue_count: {len(pipeline2.dialogue_list)}")
    print(f"      - voice_mapping_count: {len(pipeline2.voice_mapping)}")
    
    # 验证数据一致性
    print("\n6️⃣ 验证数据一致性...")
    assert pipeline2.session_id == session_uuid
    assert len(pipeline2.dialogue_list) == 2
    assert len(pipeline2.voice_mapping) == 2
    assert pipeline2.dialogue_list[0]["character"] == "老师"
    assert pipeline2.voice_mapping[0]["character"] == "老师"
    print("   ✅ 数据一致性验证通过!")
    
    # 7. 列出会话
    print("\n7️⃣ 列出会话...")
    sessions = TTSPipelineController.list_sessions(limit=5)
    print(f"   ✅ 找到 {len(sessions)} 个会话")
    
    # 8. 删除会话
    print("\n8️⃣ 删除会话...")
    deleted = pipeline2.delete()
    print(f"   ✅ 删除结果: {deleted}")
    
    print("\n✅ Controller 持久化测试完成!")
    return True


def test_non_persist_mode():
    """测试非持久化模式"""
    print("\n" + "=" * 60)
    print("🔒 测试非持久化模式")
    print("=" * 60)
    
    from agents.tts_agent import create_tts_pipeline
    
    # 1. 创建非持久化控制器
    print("\n1️⃣ 创建非持久化控制器...")
    pipeline = create_tts_pipeline(persist=False)
    print(f"   ✅ 控制器创建成功")
    print(f"      - session_id: {pipeline.session_id[:8]}...")
    print(f"      - db_id: {pipeline._db_id}")  # 应该是 None
    print(f"      - persist: {pipeline.persist}")
    
    # 2. 更新数据（不会保存到数据库）
    print("\n2️⃣ 更新数据...")
    dialogue_list = [{"index": 1, "character": "测试", "text": "测试内容"}]
    result = pipeline.stage1_update(dialogue_list)
    print(f"   ✅ 更新成功: {result['success']}")
    
    # 3. 验证非持久化
    print("\n3️⃣ 验证非持久化...")
    from agents.tts_agent import TTSSessionService
    service = TTSSessionService()
    loaded = service.load_session(pipeline.session_id)
    if loaded is None:
        print("   ✅ 确认：数据未持久化到数据库")
    else:
        print("   ⚠️ 警告：数据被意外持久化了")
    
    print("\n✅ 非持久化模式测试完成!")
    return True


def main():
    """运行所有测试"""
    print("🧪 TTS Agent 数据库持久化测试")
    print("=" * 60)
    
    try:
        # 测试 Repository
        test_repository()
        
        # 测试 Service
        test_service()
        
        # 测试 Controller 持久化
        test_controller_persistence()
        
        # 测试非持久化模式
        test_non_persist_mode()
        
        print("\n" + "=" * 60)
        print("🎉 所有测试通过!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())
