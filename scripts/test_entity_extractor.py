# -*- coding: utf-8 -*-
"""
🧪 EntityExtractorAgent 测试脚本

测试从小说中提取角色和道具的功能
"""

import sys
import importlib.util
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def load_module_directly(module_name: str, file_path: str):
    """直接加载模块，避免通过包的 __init__.py"""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


# 预加载模块，避免 agents/__init__.py 的问题
def setup_modules():
    """设置模块，绕过 agents/__init__.py"""
    base_path = project_root
    
    # 先加载 models
    load_module_directly(
        "agents.entity_extractor_agent.models",
        str(base_path / "agents/entity_extractor_agent/models.py")
    )
    
    # 加载 prompts
    load_module_directly(
        "agents.entity_extractor_agent.prompts",
        str(base_path / "agents/entity_extractor_agent/prompts.py")
    )
    
    # 加载 extractor
    load_module_directly(
        "agents.entity_extractor_agent.extractor",
        str(base_path / "agents/entity_extractor_agent/extractor.py")
    )
    
    # 加载 agent
    load_module_directly(
        "agents.entity_extractor_agent.agent",
        str(base_path / "agents/entity_extractor_agent/agent.py")
    )


# ============================================================================
# 测试数据
# ============================================================================

SAMPLE_NOVEL = """
第一章 青云剑宗

青云山巅，云雾缭绕。

李逍遥独自站在悬崖边，手握青玄剑，目光坚定。他不过二十岁年纪，却已是青云剑宗最年轻的内门弟子。一袭白衣如雪，长发束起，眉宇间透着几分倔强。

"师兄，你真的要下山吗？"身后传来一个清脆的声音。

转过身，只见师妹林婉儿快步走来。她年方十八，身着淡蓝色弟子服，容貌秀丽，眼眸明亮如星。

"婉儿，我必须找到传说中的天劫神剑。"李逍遥抚摸着腰间的青玄剑，"青玄剑虽然锋利，但要对付魔族大军，还远远不够。"

青玄剑是他的师父传给他的，通体青色，剑身泛着淡淡的光芒，据说是用千年寒铁打造而成。

林婉儿从怀中取出一枚玉佩，递给李逍遥："这是我娘亲留给我的护心玉，可以抵挡一次致命伤害，你带着吧。"

李逍遥接过玉佩，只见这枚玉佩晶莹剔透，隐隐散发着温润的光芒。据说这是古代仙人炼制的护身宝物。

"还有这个。"林婉儿又取出一个小瓷瓶，"回春丹，能治愈重伤。宗门只剩这三颗了。"

李逍遥郑重收下这些东西，深深看了林婉儿一眼："婉儿，等我回来。"

说罢，他纵身一跃，化作一道白影，消失在云海之中。

林婉儿望着他离去的方向，喃喃道："师兄，一定要平安回来……"

---

第二章 魔族危机

与此同时，魔界深处。

魔尊厉天行端坐在黑色王座上，一身玄黑铠甲，周身环绕着黑色的魔气。他面容冷峻，双眼如深渊般幽暗。

"报告魔尊，青云剑宗的李逍遥已经下山，似乎要去寻找天劫神剑。"一名魔将跪在殿下禀报。

厉天行冷笑一声，从王座旁取下一柄长戟。这正是他的本命法宝——灭世魔戟，据说是用九天神铁和万年魔血铸造，威力足以毁天灭地。

"区区一个人族小子，也想得到天劫神剑？"厉天行站起身来，"传令下去，让影魔去拦截他。顺便把他的青玄剑带回来，那也是件不错的宝物。"

"是，魔尊！"

魔尊厉天行走到窗前，望着远方的人界，眼中闪过一丝贪婪："天劫神剑……等我得到它，人界将彻底沦为魔族的领地！"
"""


def test_basic_extraction():
    """测试基本提取功能"""
    print("=" * 60)
    print("🧪 测试 1: 基本提取功能")
    print("=" * 60)
    
    # 使用预加载的模块
    agent_module = sys.modules.get("agents.entity_extractor_agent.agent")
    if not agent_module:
        setup_modules()
        agent_module = sys.modules["agents.entity_extractor_agent.agent"]
    
    EntityExtractorAgent = agent_module.EntityExtractorAgent
    
    agent = EntityExtractorAgent(
        verbose=True,
        auto_save=False,  # 不保存到数据库
    )
    
    # 设置国风仙侠风格
    agent.set_style(
        style_prompt="chinese xianxia style, wuxia, elegant, flowing robes, mystical, ethereal, masterpiece, best quality",
        negative_prompt="low quality, blurry, western style, modern clothing",
        style_name="国风仙侠"
    )
    
    result = agent.extract_from_content(SAMPLE_NOVEL)
    
    if result.get("success"):
        print("\n✅ 提取成功!")
        print(f"   角色数: {result['statistics']['characters_count']}")
        print(f"   道具数: {result['statistics']['items_count']}")
        
        print("\n📋 提取的角色:")
        for char in result.get("characters", []):
            print(f"   - {char['name']} ({char['gender']}, {char['role_type']})")
            if char.get('prompt'):
                print(f"     提示词: {char['prompt'][:80]}...")
        
        print("\n📋 提取的道具:")
        for item in result.get("items", []):
            print(f"   - {item['name']} ({item['category']}, {item['significance']})")
            if item.get('owner_name'):
                print(f"     持有者: {item['owner_name']}")
        
        print("\n📋 关联关系:")
        for rel in result.get("relationships", []):
            print(f"   - {rel['source_name']} → {rel['relationship']} → {rel['target_name']}")
        
        return True
    else:
        print(f"\n❌ 提取失败: {result.get('error')}")
        return False


def test_with_project():
    """测试与项目绑定的提取"""
    print("\n" + "=" * 60)
    print("🧪 测试 2: 项目绑定 + 数据库保存")
    print("=" * 60)
    
    # 使用预加载的模块
    agent_module = sys.modules.get("agents.entity_extractor_agent.agent")
    if not agent_module:
        setup_modules()
        agent_module = sys.modules["agents.entity_extractor_agent.agent"]
    
    EntityExtractorAgent = agent_module.EntityExtractorAgent
    
    from backend.db_tools.base_tools import set_project_context
    from backend.models.project_db import Project, get_project_database
    
    # 创建测试项目
    db = get_project_database()
    session = db.get_session()
    
    try:
        # 查找或创建测试项目
        project = session.query(Project).filter(
            Project.name == "实体提取测试项目"
        ).first()
        
        if not project:
            from datetime import datetime
            import uuid
            project = Project(
                project_id=str(uuid.uuid4()),
                name="实体提取测试项目",
                description="用于测试 EntityExtractorAgent",
                source_type="original",
                status="draft",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            session.add(project)
            session.commit()
            print(f"   ✅ 创建测试项目: {project.project_id}")
        else:
            print(f"   ℹ️ 使用已有项目: {project.project_id}")
        
        project_id = project.project_id
        
    finally:
        session.close()
    
    # 设置项目上下文
    set_project_context(project_id)
    
    # 创建 Agent
    agent = EntityExtractorAgent(
        project_id=project_id,
        verbose=True,
        auto_save=True,
    )
    
    # 设置风格
    agent.set_style(
        style_prompt="chinese xianxia style, wuxia, mystical, ethereal",
        style_name="国风仙侠"
    )
    
    result = agent.extract_from_content(SAMPLE_NOVEL)
    
    if result.get("success"):
        print("\n✅ 提取并保存成功!")
        print(f"   保存角色: {result['statistics']['saved_characters']}")
        print(f"   保存道具: {result['statistics']['saved_items']}")
        return True
    else:
        print(f"\n❌ 失败: {result.get('error')}")
        return False


def test_formatted_output():
    """测试格式化输出"""
    print("\n" + "=" * 60)
    print("🧪 测试 3: 格式化输出")
    print("=" * 60)
    
    agent_module = sys.modules.get("agents.entity_extractor_agent.agent")
    if not agent_module:
        setup_modules()
        agent_module = sys.modules["agents.entity_extractor_agent.agent"]
    
    EntityExtractorAgent = agent_module.EntityExtractorAgent
    
    agent = EntityExtractorAgent(
        verbose=False,
        auto_save=False,
    )
    
    result = agent.extract_from_content(SAMPLE_NOVEL)
    
    if result.get("success"):
        formatted = agent.get_formatted_output()
        print(formatted)
        return True
    else:
        print(f"❌ 失败: {result.get('error')}")
        return False


def test_convenience_function():
    """测试便捷函数"""
    print("\n" + "=" * 60)
    print("🧪 测试 4: 便捷函数 extract_entities")
    print("=" * 60)
    
    agent_module = sys.modules.get("agents.entity_extractor_agent.agent")
    if not agent_module:
        setup_modules()
        agent_module = sys.modules["agents.entity_extractor_agent.agent"]
    
    extract_entities = agent_module.extract_entities
    
    result = extract_entities(
        content=SAMPLE_NOVEL,
        style_prompt="anime style, vibrant colors, detailed",
        verbose=False,
        auto_save=False,
    )
    
    if result.get("success"):
        print("✅ 便捷函数测试通过!")
        print(f"   角色: {result['statistics']['characters_count']}")
        print(f"   道具: {result['statistics']['items_count']}")
        return True
    else:
        print(f"❌ 失败: {result.get('error')}")
        return False


def test_prop_tools():
    """测试道具数据库工具"""
    print("\n" + "=" * 60)
    print("🧪 测试 5: 道具数据库工具")
    print("=" * 60)
    
    from backend.db_tools.base_tools import set_project_context
    from backend.db_tools.prop_tools import (
        create_prop, get_prop, query_props, count_props, delete_prop
    )
    from backend.models.project_db import Project, get_project_database
    
    # 获取测试项目
    db = get_project_database()
    session = db.get_session()
    
    try:
        project = session.query(Project).filter(
            Project.name == "实体提取测试项目"
        ).first()
        
        if not project:
            print("⚠️ 测试项目不存在，跳过此测试")
            return True
        
        project_id = project.project_id
    finally:
        session.close()
    
    # 设置项目上下文
    set_project_context(project_id)
    
    # 测试创建道具
    print("\n1. 创建道具...")
    result = create_prop.invoke({
        "name": "测试神剑",
        "category": "weapon",
        "description": "一把闪闪发光的神剑",
        "significance": "key",
        "abilities": "可斩断万物",
        "prompt": "a glowing divine sword, masterpiece",
    })
    print(f"   {result[:100]}...")
    
    # 测试查询道具
    print("\n2. 查询道具...")
    result = query_props.invoke({"limit": 5})
    print(f"   {result[:200]}...")
    
    # 测试统计
    print("\n3. 统计道具...")
    result = count_props.invoke({})
    print(f"   {result}")
    
    print("\n✅ 道具工具测试完成!")
    return True


def run_all_tests():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("🚀 EntityExtractorAgent 完整测试")
    print("=" * 60)
    
    # 先设置模块
    setup_modules()
    
    results = []
    
    # 测试 1: 基本提取
    try:
        results.append(("基本提取", test_basic_extraction()))
    except Exception as e:
        print(f"❌ 测试 1 异常: {e}")
        import traceback
        traceback.print_exc()
        results.append(("基本提取", False))
    
    # 测试 2: 项目绑定
    try:
        results.append(("项目绑定", test_with_project()))
    except Exception as e:
        print(f"❌ 测试 2 异常: {e}")
        import traceback
        traceback.print_exc()
        results.append(("项目绑定", False))
    
    # 测试 3: 格式化输出
    try:
        results.append(("格式化输出", test_formatted_output()))
    except Exception as e:
        print(f"❌ 测试 3 异常: {e}")
        results.append(("格式化输出", False))
    
    # 测试 4: 便捷函数
    try:
        results.append(("便捷函数", test_convenience_function()))
    except Exception as e:
        print(f"❌ 测试 4 异常: {e}")
        results.append(("便捷函数", False))
    
    # 测试 5: 道具工具
    try:
        results.append(("道具工具", test_prop_tools()))
    except Exception as e:
        print(f"❌ 测试 5 异常: {e}")
        results.append(("道具工具", False))
    
    # 汇总结果
    print("\n" + "=" * 60)
    print("📊 测试结果汇总")
    print("=" * 60)
    
    passed = 0
    failed = 0
    for name, success in results:
        status = "✅ 通过" if success else "❌ 失败"
        print(f"   {name}: {status}")
        if success:
            passed += 1
        else:
            failed += 1
    
    print(f"\n   总计: {passed} 通过, {failed} 失败")
    
    return failed == 0


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="EntityExtractorAgent 测试")
    parser.add_argument("--test", "-t", type=int, default=0, help="运行指定测试 (1-5)")
    args = parser.parse_args()
    
    # 预加载模块
    setup_modules()
    
    if args.test == 1:
        test_basic_extraction()
    elif args.test == 2:
        test_with_project()
    elif args.test == 3:
        test_formatted_output()
    elif args.test == 4:
        test_convenience_function()
    elif args.test == 5:
        test_prop_tools()
    else:
        success = run_all_tests()
        sys.exit(0 if success else 1)
